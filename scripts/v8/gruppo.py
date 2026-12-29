"""Backtest V8, aggiunto dopo aver visto i risultati: scegliere i metodi migliori con i soli anni passati e seguirli tutti insieme l'anno dopo.

    python scripts/v8/gruppo.py --lavoro CARTELLA --out analysis/backtest-v8/risultati

All'inizio di ogni anno dal 2021 si guardano tutte le settimane dal 2018 in poi, si prendono i primi N metodi (uno per gruppo di sosia) nel verso in cui avevano funzionato e si divide il capitale in parti uguali. Lo stesso conto con tutti i metodi, con le sole regole semplici, senza le serie riviste, con altri costi e decidendo un giorno dopo.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import multiprocessing
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import banco as B
import combinazioni as K
import giudizio as J
import numpy as np
import pandas as pd

F = np.float32
ANNI = {2021: slice(157, 209), 2022: slice(209, 261), 2023: slice(261, 313), 2024: B.ANNO24, 2025: B.ANNO25}
QUANTI, CANDIDATI, GIRI = (10, 20, 50, 100, 200, 500), 8000, 9999
_g: dict = {}


def _punteggi(a: tuple):
    P, chi = K.stati(a)
    m = B.Magazzino.da(_g["b"], P, "1d", pd.DataFrame({"i": np.arange(P.shape[1])}))
    v = np.column_stack([chi[m.S["i"]], m.S["versione"].map({k: i for i, k in enumerate(B.VERSIONI)})]).astype(np.int16)
    return {y: tuple(q.astype(F) for q in m.punteggi(slice(0, d.start))) for y, d in ANNI.items()}, v


class Tutti:
    """Punteggi di tutti i metodi sulle finestre che finiscono all'inizio di ogni anno."""

    def __init__(self, lavoro: Path, processi: int = 4):
        b = B.Banco(B.C.orario())
        self.base, stati, basi = J.carica(lavoro, b)
        rap = K.rappresentanti(stati, basi, K.COPPIE)
        self.s = np.sign(np.where(np.abs(stati[:, rap]) >= 5, stati[:, rap], 0)).astype(np.int8)
        self.nomi = [f"{basi['nome'].iloc[k]}, {basi['passo'].iloc[k]}" for k in rap]
        self.stati, self.basi, riv = stati, basi, basi["rivista"].to_numpy(bool)[rap]
        _g["b"], pezzi = b, K.prepara(self.s)
        T, V = [{y: self.base.punteggi(slice(0, d.start)) for y, d in ANNI.items()}], []
        with ProcessPoolExecutor(processi, mp_context=multiprocessing.get_context("fork")) as ex:
            for t, v in ex.map(_punteggi, pezzi, chunksize=4):
                T.append(t)
                V.append(v)
        self.v = np.concatenate(V)
        self.t = {y: np.concatenate([x[y][0] for x in T]).astype(F) for y in ANNI}
        self.c = {y: np.concatenate([x[y][1] for x in T]).astype(F) for y in ANNI}
        v = self.v
        self.rivista = np.r_[self.base.S["rivista"].to_numpy(bool), riv[v[:, 0]] | riv[v[:, 1]] | ((v[:, 2] >= 0) & riv[np.maximum(v[:, 2], 0)])]

    __len__ = lambda self: len(self.t[2021])  # noqa: E731
    chi, nome, famiglia, versione, magazzino = J.Piscina.chi, J.Piscina.nome, J.Piscina.famiglia, J.Piscina.versione, J.Piscina.magazzino

    def scelti(self, anno: int, quanti: int, buoni: np.ndarray, candidati: int = CANDIDATI) -> tuple[np.ndarray, np.ndarray]:
        """I primi N gruppi con i soli dati precedenti all'anno, e il verso in cui avevano funzionato."""
        z = np.where(buoni, np.nan_to_num(np.abs(self.t[anno]) - self.c[anno], nan=-np.inf), -np.inf)
        i = np.argpartition(-z, candidati)[:candidati]
        i = i[np.argsort(-z[i])]
        i = i[np.isfinite(z[i])]
        g = B.sosia(B.normali(self.magazzino(i).eccesso(slice(0, ANNI[anno].start))))
        i = i[np.unique(g, return_index=True)[1]][:quanti]
        return i, np.sign(self.t[anno][i])


def portafoglio(m: B.Magazzino, v: np.ndarray, d: slice, costo: float = B.COSTO) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Settimana per settimana: guadagno netto, abilità lorda, costi. Parti uguali."""
    k = m.k[d].mean(1) * costo / B.COSTO
    return (m.g[d] * v).mean(1) - k, (m.eccesso(d) * v).mean(1), k


def numeri(x: np.ndarray, e: np.ndarray, k: np.ndarray, r: np.ndarray, E: np.ndarray) -> dict[str, float]:
    c = np.cumprod(1 + x)
    return {"guadagno": c[-1] - 1, "sharpe": x.mean() / x.std() * 52.1775 ** 0.5, "caduta": (c / np.maximum.accumulate(np.r_[1.0, c])[1:] - 1).min(), "tenere": np.prod(1 + r) - 1, "sharpe_tenere": r.mean() / r.std() * 52.1775 ** 0.5,
            "abilita_lorda_anno": e.mean() * 52.1775, "costi_anno": k.mean() * 52.1775, "p": (1 + (E[:, :len(e)] @ e >= e.sum() - 1e-9).sum()) / (len(E) + 1), "legame_con_bitcoin": np.corrcoef(x, r)[0, 1]}


def main(lavoro: Path, out: Path) -> None:
    ora = time.time()
    T = Tutti(lavoro)
    n, b, E = len(T.base), T.base.b, B.segni(GIRI, 257, B.SEME + 7)
    print(f"[{time.time() - ora:.0f}s]", len(T), "metodi", flush=True)
    semplice = np.arange(len(T)) < n
    insiemi = {"tutti": np.ones(len(T), bool), "senza serie riviste": ~T.rivista, "solo regole semplici": semplice, "regole semplici senza serie riviste": semplice & ~T.rivista}
    righe, scelte = [], []
    for nome, buoni in insiemi.items():
        X = {(q, c): [[], [], [], []] for q in QUANTI for c in (0.0, 0.0005, 0.001, 0.002)}
        for anno, d in ANNI.items():
            i, v = T.scelti(anno, max(QUANTI), buoni)
            m = T.magazzino(i)
            ok = (m.x[slice(0, d.start)] != 0).any(0)
            for q in QUANTI:
                j = np.flatnonzero(ok[:q])
                for c in (0.0, 0.0005, 0.001, 0.002):
                    x, e, k = portafoglio(m.scegli(j), v[j], d, c)
                    r = b.r["1w"][d]
                    for l, y in zip(X[q, c], (x, e, k, r)):
                        l.append(y)
                    righe.append({"insieme": nome, "quanti": q, "costo": c, "periodo": str(anno)} | numeri(x, e, k, r, E))
            if nome == "senza serie riviste":
                scelte += [{"anno": anno, "posto": h + 1, "metodo": T.nome(i[h]), "famiglia": T.famiglia(i[h]), "versione": T.versione(i[h]), "verso": B.VERSI[0] if v[h] > 0 else B.VERSI[1]} for h in range(50)]
        for (q, c), l in X.items():
            for periodo, a in (("2021-25", 0), ("2024-25", 3)):
                x, e, k, r = (np.concatenate(y[a:]) for y in l)
                righe.append({"insieme": nome, "quanti": q, "costo": c, "periodo": periodo} | numeri(x, e, k, r, E))
        print(f"[{time.time() - ora:.0f}s]", nome, flush=True)
    q = pd.DataFrame(righe)
    q.to_csv(out / "gruppo.csv", index=False)
    pd.DataFrame(scelte).to_csv(out / "gruppo_scelti.csv", index=False)
    print(q[(q["costo"] == 0.001)].round(3).to_string())


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    x = a.parse_args()
    x.out.mkdir(parents=True, exist_ok=True)
    main(x.lavoro, x.out)
