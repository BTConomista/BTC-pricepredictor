"""Backtest V9: dividere il budget tra tanti metodi. Ogni quattro settimane si rifanno i pesi sul solo passato; gli ordini opposti si compensano, quindi si paga solo quello che cambia in totale.

    python scripts/v9/portafogli.py --v8 CARTELLA --lavoro CARTELLA

Pesi: uguali; in base al rischio; al rendimento passato; minima varianza; massimo Sharpe; parità gerarchica del rischio; Hedge (pesi esponenziali); gradiente esponenziale; i primi 1, 10, 50. Quattro gruppi di metodi, tre memorie.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import fonti as FO
import giorni as G
import numpy as np
import pandas as pd
import pronostici as Q

import combinazioni as K

B, T, F = G.B, G.T, np.float32
OGNI, PRIMA, CENTO = 28, 52 * 7, 100
MEMORIE = {"90 giorni": 90, "un anno": 365, "tutto il passato": None}


def gruppi(b: B.Banco, v8: Path, lavoro: Path) -> dict[str, np.ndarray]:
    """Posizioni alle 00:00, giorni x metodi, da −1 a +1."""
    L = G.Libreria(v8, lavoro / "giorni", b)
    o = {"metodi di V8": L.S0[:, K.rappresentanti(L.S0, L.base, 500)].astype(F) / 100}
    f = FO.Probabilita(lavoro / "p", ["ml", "ml_notizie", "insiemi", "scelte", "regole3", "modelli3", "logistiche4", "oracoli"], b, varianti=[(0, 0)])
    i = np.arange(len(f.scheda)) * len(Q.MODI) + Q.MODI.index("in proporzione allo scostamento dal solito, tutto a 10 punti")
    f.prepara(i)
    o["modelli"] = np.concatenate([f.blocco(j)[0]["s"] for j in np.array_split(i, max(1, len(i) // 256))], axis=1)
    z, s = np.load(lavoro / "notizie_stati.npy", mmap_mode="r"), pd.read_pickle(lavoro / "notizie_scheda.pkl")
    o["notizie e sentiment"] = np.asarray(z[:, K.rappresentanti(np.asarray(z), s, 300)], F) / 100
    o["tutti insieme"] = np.concatenate(list(o.values()), axis=1)
    return o


def netti(S: np.ndarray, r: np.ndarray, costo: float = B.COSTO) -> np.ndarray:
    return S * r[:, None] - costo * np.abs(np.diff(S, axis=0, prepend=np.zeros((1, S.shape[1]), F)))


def covarianza(X: np.ndarray) -> np.ndarray:
    from sklearn.covariance import ledoit_wolf
    return ledoit_wolf(X)[0] + 1e-10 * np.eye(X.shape[1])


def positivi(A: np.ndarray, y: np.ndarray) -> np.ndarray:
    from scipy.optimize import nnls
    try:
        w = nnls(A, y)[0]
    except RuntimeError:
        return np.ones(A.shape[1])
    return w


def gerarchica(C: np.ndarray) -> np.ndarray:
    """Parità gerarchica del rischio (López de Prado): si raggruppano i metodi simili, poi si divide il budget a metà lungo l'albero, meno a chi oscilla di più."""
    from scipy.cluster.hierarchy import leaves_list, linkage
    from scipy.spatial.distance import squareform
    s = np.sqrt(np.diag(C))
    R = np.clip(C / np.outer(s, s), -1, 1)
    D = np.sqrt((1 - R) / 2)
    np.fill_diagonal(D, 0)
    o = leaves_list(linkage(squareform(D, checks=False), "single"))
    w, code = np.ones(len(C)), [o]
    while code:
        x = code.pop()
        if len(x) < 2:
            continue
        m = [x[:len(x) // 2], x[len(x) // 2:]]
        v = []
        for y in m:
            q = 1 / np.diag(C)[y]
            q /= q.sum()
            v.append(q @ C[np.ix_(y, y)] @ q)
        a = 1 - v[0] / (v[0] + v[1])
        w[m[0]] *= a
        w[m[1]] *= 1 - a
        code += m
    return w


def pesi(X: np.ndarray) -> dict[str, np.ndarray]:
    """X: guadagni netti giornalieri del passato (giorni x metodi, compresi i contrari). Somma dei pesi: 1, oppure 0 se nessuno merita."""
    n, M = X.shape
    media, s = X.mean(0), X.std(0) + 1e-6
    vivo = np.abs(X).sum(0) > 0
    t = np.where(vivo, media / s * np.sqrt(n), -9)
    ordine = np.argsort(-t, kind="stable")
    buoni = ordine[:CENTO]
    o = {"in base al rischio": np.where(vivo, 1 / s, 0), "in base al rendimento passato": np.maximum(media, 0) * vivo, "Hedge": np.exp(np.clip(t, -9, 9)) * vivo}
    C = covarianza(X[:, buoni])
    radice = np.linalg.cholesky(C).T * 100
    grande = 100 * np.sqrt(np.trace(C) / len(C)) * 100
    z = {"minima varianza tra i 100 migliori": positivi(np.vstack([radice, grande * np.ones((1, len(C)))]), np.r_[np.zeros(len(C)), grande]),
         "massimo Sharpe tra i 100 migliori": positivi(radice, np.linalg.solve(radice.T, np.maximum(media[buoni], 0) * 1e4)), "parità gerarchica tra i 100 migliori": gerarchica(C)}
    for k, w in z.items():
        o[k] = np.zeros(M)
        o[k][buoni] = w
    for k in (1, 10, 50):
        o[f"i primi {k}"] = np.zeros(M)
        o[f"i primi {k}"][ordine[:k]] = t[ordine[:k]] > 0
    return {k: w / w.sum() if w.sum() > 0 else w for k, w in o.items()}


def _portafogli(arg):
    nome, S, r = arg
    N1 = netti(S, r)
    S2 = np.concatenate([S, -S], axis=1)                                        # ogni metodo si può anche fare al contrario
    N2 = np.concatenate([N1, netti(-S, r)], axis=1)
    out = {"in parti uguali": S.mean(1)}
    for m, giorni in MEMORIE.items():
        P: dict[str, np.ndarray] = {}
        for a in range(PRIMA, T, OGNI):
            for k, w in pesi(N2[max(0, a - giorni) if giorni else 0:a].astype(float)).items():
                P.setdefault(k, np.zeros(T, F))[a:a + OGNI] = S2[a:a + OGNI] @ w.astype(F)
        out |= {f"{k}, {m}": v for k, v in P.items()}
    # gradiente esponenziale (Helmbold e altri): i pesi si aggiornano ogni giorno, poco alla volta, e si applicano da quattro settimane in quattro settimane
    w, x = np.ones(S2.shape[1]) / S2.shape[1], np.zeros(T, F)
    usa = w.copy()
    for t in range(T):
        if t >= PRIMA and (t - PRIMA) % OGNI == 0:
            usa = w.copy()
        if t >= PRIMA:
            x[t] = S2[t] @ usa
        g = 1 + N2[t]
        w = w * np.exp(2.0 * g / max(0.05, w @ g))
        w /= w.sum()
    out["gradiente esponenziale"] = x
    return nome, out


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--processi", type=int, default=4)
    x = a.parse_args()
    b = B.Banco(B.C.orario())
    r = b.r["1d"].astype(F)
    S, scheda = [], []
    with ProcessPoolExecutor(x.processi) as ex:
        for nome, o in ex.map(_portafogli, [(k, v, r) for k, v in gruppi(b, x.v8, x.lavoro).items()]):
            S += list(o.values())
            scheda += [{"famiglia": "budget diviso tra più metodi", "nome": f"{nome}: {k}", "gruppo": nome, "pesi": k} for k in o]
    S = np.clip(np.column_stack(S), -1, 1)
    np.save(x.lavoro / "portafogli_stati.npy", S.astype(F))
    pd.DataFrame(scheda).to_pickle(x.lavoro / "portafogli_scheda.pkl")
    print("portafogli", S.shape, flush=True)


if __name__ == "__main__":
    main()
