"""Backtest V8, aggiunto dopo aver visto i risultati: gli stessi metodi su tutte le 414 settimane dal 2018 al 07/12/2025, con quattro livelli di costo. Con 8 anni invece di 2 un metodo vero si vede molto meglio.

    python scripts/v8/otto_anni.py --lavoro CARTELLA --out analysis/backtest-v8/risultati

Stesso conto di `giudizio.py`: il migliore di tutti i metodi contro il migliore di mercati a segni casuali. Un metodo deve avere almeno 312 settimane di dati.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import json
import multiprocessing
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import banco as B
import combinazioni as K
import giudizio as J
import numpy as np
import pandas as pd

GIRI, MINIMO, F = 999, 312, np.float32
LIVELLI, GIRI_GRUPPI = np.round(np.arange(3.0, 7.01, 0.5), 1), 200
TUTTO = slice(0, B.SETTIMANE)
_g: dict = {}


def conti(m: B.Magazzino, E: np.ndarray) -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray], np.ndarray]:
    """t lordo e costo su 8 anni (NaN se i dati sono pochi), massimo per giro a ogni livello di costo, e t e costo nei due pezzi: (2 periodi, 2, metodi)."""
    e = m.eccesso(TUTTO)
    t, c = B.t_e_costo(e, m.k)
    vivo = ((e != 0).sum(0) >= MINIMO) & np.isfinite(t)
    t = np.where(vivo, t, np.nan)
    M, q = {k: np.full(len(E), -np.inf, F) for k in J.COSTI}, np.flatnonzero(vivo)
    for a in range(0, len(q), 4000):
        i = q[a:a + 4000]
        A, ci = np.abs(E @ B.normali(e[:, i])), c[i].astype(F)
        for k, f in J.COSTI.items():
            np.maximum(M[k], (A - f * ci).max(1), out=M[k])
    return t, c, M, np.stack([m.punteggi(B.PASSATO), m.punteggi(B.PROVA)])


def migliori(t, c, pezzi, quanti: int):
    """Per ogni costo i primi metodi: (costo, posizione, verso, punteggio, punteggio 2018-23, punteggio 2024-25)."""
    for k, f in J.COSTI.items():
        z = np.nan_to_num(np.abs(t) - f * c, nan=-np.inf)
        for i in np.argsort(-z)[:quanti]:
            if np.isfinite(z[i]):
                v = float(np.sign(t[i]))
                yield k, int(i), v, float(z[i]), *(float(v * pezzi[d, 0, i] - f * pezzi[d, 1, i]) for d in (0, 1))


def _trovati(e: np.ndarray) -> np.ndarray:
    """Gruppi di sosia oltre ogni livello, per ogni costo, in un mercato coi segni dati: (costi, livelli)."""
    T, out = np.abs(e @ _g["Z"]), []
    for f in J.COSTI.values():
        z = T - f * _g["c"]
        i = np.flatnonzero(z >= LIVELLI[0])
        i = i[np.argsort(-z[i])]
        out.append((B.Gruppi(B.sosia(_g["Z"][:, i])).massimo(z[i])[:, None] >= LIVELLI).sum(0) if len(i) else np.zeros(len(LIVELLI), int))
    return np.array(out)


def quota(base: B.Magazzino, t: np.ndarray, c: np.ndarray, processi: int = 4) -> pd.DataFrame:
    """Quanti metodi diversi (solo regole semplici) oltre ogni livello, contro quanti per caso, a ogni costo."""
    i = np.flatnonzero(np.isfinite(t))
    _g.update(Z=B.normali(base.scegli(i).eccesso(TUTTO)), c=c[i].astype(F))
    veri = _trovati(np.ones(B.SETTIMANE, F))
    with ProcessPoolExecutor(processi, mp_context=multiprocessing.get_context("fork")) as ex:
        caso = np.array(list(ex.map(_trovati, B.segni(GIRI_GRUPPI, B.SETTIMANE, B.SEME + 6), chunksize=5)))
    return pd.DataFrame([{"costo": k, "livello": l, "trovati": veri[a, j], "attesi_per_caso": caso[:, a, j].mean(), "caso_95": np.quantile(caso[:, a, j], 0.95), "p": (1 + (caso[:, a, j] >= veri[a, j]).sum()) / (GIRI_GRUPPI + 1),
                          "probabilita_vero": max(0.0, 1 - caso[:, a, j].mean() / veri[a, j]) if veri[a, j] else np.nan} for a, k in enumerate(J.COSTI) for j, l in enumerate(LIVELLI)])


def _combina(a: tuple):
    P, chi = K.stati(a)
    m = B.Magazzino.da(_g["b"], P, "1d", pd.DataFrame({"i": np.arange(P.shape[1])}))
    t, c, M, pezzi = conti(m, _g["E"])
    chi = [tuple(int(x) for x in r if x >= 0) for r in chi]
    return a[0], int(np.isfinite(t).sum()), M, [(k, z, v, chi[m.S["i"].iloc[i]], m.S["versione"].iloc[i], p0, p1) for k, i, v, z, p0, p1 in migliori(t, c, pezzi, 10)]


def main(lavoro: Path, out: Path) -> None:
    ora, b = time.time(), B.Banco(B.C.orario())
    base, stati, basi = J.carica(lavoro, b)
    rap = K.rappresentanti(stati, basi, K.COPPIE)
    s = np.sign(np.where(np.abs(stati[:, rap]) >= 5, stati[:, rap], 0)).astype(np.int8)
    nomi = [f"{basi['nome'].iloc[k]}, {basi['passo'].iloc[k]}" for k in rap]
    E, S = B.segni(GIRI, B.SETTIMANE, B.SEME + 5), base.S
    t, c, M0, pezzi = conti(base, E)
    print(f"[{time.time() - ora:.0f}s] regole semplici", int(np.isfinite(t).sum()), flush=True)
    M = {"regole semplici": M0} | {k: {q: np.full(GIRI, -np.inf, F) for q in J.COSTI} for k in ("coppie", "terne")}
    quanti, righe = {"regole semplici": int(np.isfinite(t).sum()), "coppie": 0, "terne": 0}, []
    for k, i, v, z, p0, p1 in migliori(t, c, pezzi, 300):
        righe.append({"costo": k, "tipo": "regole semplici", "famiglia": S["famiglia"].iloc[i], "metodo": S["nome"].iloc[i], "passo": S["passo"].iloc[i], "versione": S["versione"].iloc[i], "verso": B.VERSI[0] if v > 0 else B.VERSI[1], "punteggio": z, "punteggio_2018_23": p0, "punteggio_2024_25": p1, "rivista": bool(S["rivista"].iloc[i])})
    _g.update(b=b, E=E)
    trovati = []
    with ProcessPoolExecutor(4, mp_context=multiprocessing.get_context("fork")) as ex:
        for tipo, n, m, p in ex.map(_combina, K.prepara(s), chunksize=2):
            for q in J.COSTI:
                np.maximum(M[tipo][q], m[q], out=M[tipo][q])
            quanti[tipo] += n
            trovati += [(tipo, *x) for x in p]
    for k in J.COSTI:
        for tipo in ("coppie", "terne"):
            for _, _, z, v, chi, vers, p0, p1 in sorted((x for x in trovati if x[0] == tipo and x[1] == k), key=lambda x: -x[2])[:100]:
                righe.append({"costo": k, "tipo": tipo, "famiglia": tipo, "metodo": K.nome(chi, nomi), "passo": "1d", "versione": vers, "verso": B.VERSI[0] if v > 0 else B.VERSI[1], "punteggio": z, "punteggio_2018_23": p0, "punteggio_2024_25": p1, "rivista": False})
    print(f"[{time.time() - ora:.0f}s] combinazioni", quanti, flush=True)
    np.savez(lavoro / "otto_anni_massimi.npz", **{k: np.max([M[x][k] for x in M], axis=0) for k in J.COSTI})      # serve a superstiti.py probabilita
    q, sintesi = pd.DataFrame(righe), []
    for k in J.COSTI:
        tutti = np.max([M[x][k] for x in M], axis=0)
        i = q["costo"] == k
        q.loc[i, "p_tutti"] = B.p_tutti(tutti, q.loc[i, "punteggio"])
        for tipo in M:
            j = i & (q["tipo"] == tipo)
            q.loc[j, "p_tipo"] = B.p_tutti(M[tipo][k], q.loc[j, "punteggio"])
            sintesi.append({"costo": k, "metodi": tipo, "quanti": 2 * quanti[tipo], "migliore": q.loc[j, "punteggio"].max(), "caso_mediana": np.median(M[tipo][k]), "caso_95": np.quantile(M[tipo][k], 0.95), "p": q.loc[j, "p_tipo"].min(), "sopra_soglia": int((q.loc[j, "p_tipo"] < 0.05).sum())})
        sintesi.append({"costo": k, "metodi": "tutti", "quanti": 2 * sum(quanti.values()), "migliore": q.loc[i, "punteggio"].max(), "caso_mediana": np.median(tutti), "caso_95": np.quantile(tutti, 0.95), "p": q.loc[i, "p_tutti"].min(), "sopra_soglia": int((q.loc[i, "p_tutti"] < 0.05).sum())})
    q = q.sort_values(["costo", "punteggio"], ascending=[True, False]).reset_index(drop=True)
    q.to_csv(out / "otto_anni_primi.csv", index=False)
    sintesi = pd.DataFrame(sintesi)
    sintesi.to_csv(out / "otto_anni.csv", index=False)
    qf = quota(base, t, c)
    qf.to_csv(out / "otto_anni_quota_falsi.csv", index=False)
    print(f"[{time.time() - ora:.0f}s] quota di falsi\n", qf.round(3).to_string(), flush=True)
    fam, f0 = [], S["famiglia"].to_numpy()
    for f in pd.unique(f0):                                                      # per famiglia: il migliore, contando i tentativi della sola famiglia
        i = np.flatnonzero((f0 == f) & np.isfinite(t))
        if not len(i):
            continue
        ti, ci, Mi, pi = conti(base.scegli(i), E)
        for k, j, v, z, p0, p1 in migliori(ti, ci, pi, 1):
            fam.append({"costo": k, "famiglia": f, "metodi": 2 * len(i), "migliore": S["nome"].iloc[i[j]], "passo": S["passo"].iloc[i[j]], "versione": S["versione"].iloc[i[j]], "verso": B.VERSI[0] if v > 0 else B.VERSI[1], "punteggio": z, "punteggio_2018_23": p0, "punteggio_2024_25": p1, "p_famiglia": float(B.p_tutti(Mi[k], z))})
    fam = pd.DataFrame(fam)
    fam["p_holm"] = fam.groupby("costo")["p_famiglia"].transform(lambda x: J.st.holm(x.to_numpy()))
    fam = fam.sort_values(["costo", "p_famiglia"])
    fam.to_csv(out / "otto_anni_famiglie.csv", index=False)
    print(sintesi.round(3).to_string())
    for k in J.COSTI:
        print("== costo", k)
        print(q[q["costo"] == k].head(12).drop(columns=["costo", "famiglia"]).round(3).to_string())
        print(fam[fam["costo"] == k].head(8).drop(columns="costo").round(3).to_string())
    json.dump({"giri": GIRI, "settimane_minime": MINIMO}, open(out / "otto_anni.json", "w"))
    print(f"[{time.time() - ora:.0f}s] fine")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    x = a.parse_args()
    x.out.mkdir(parents=True, exist_ok=True)
    main(x.lavoro, x.out)
