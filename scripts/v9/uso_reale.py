"""Backtest V9: l'uso reale. Dal 2023, ogni quattro settimane si sceglie il metodo con la sua regola di budget migliore del passato, e lo si segue per le quattro settimane dopo.

    python scripts/v9/uso_reale.py --v8 CARTELLA --lavoro CARTELLA

Passato: ultimi 3, 6, 12, 24 mesi, o tutto. Migliore: per guadagno o per abilità. Se ne segue uno solo, i primi 10 o i primi 50, senza sosia (correlazione oltre 0,70 nel periodo guardato). Entrare in un metodo e uscirne costa 0,10% della posizione che ha.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import multiprocessing
import pickle
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import conto as M
import giorni as G
import numpy as np
import pandas as pd
import tutti_i_budget as E

B, F = G.B, np.float32
FONTI = ("semplici", "combinazioni", "modelli", "indicatori", "notizie", "incroci", "ore", "scommesse", "giudice", "portafogli")
QUANTI, SOSIA = (1, 10, 50), 0.70
MEMORIE = {13: "3 mesi", 26: "6 mesi", 52: "12 mesi", 104: "24 mesi", None: "tutto il passato"}
CRITERI = ("guadagno", "abilità")
_d: dict = {}


def _settimane(arg) -> tuple[np.ndarray, ...]:
    """arg: posto in cui scrivere, numeri dei metodi, e per ogni coppia posto del metodo e regola."""
    quali, i, dove, regola = arg
    g, f = _d["g"], _d["fonte"]
    f.prepara(i)
    d, lato = f.blocco(i)
    A, Be, K, _ = M.corri(d, g["R"], g["contesto"], g["calendario"], g["climi"], E.COSTO, lato, g["tratto"])
    return quali, A[regola, :, dove], Be[regola, :, dove], K[regola, :, dove]


def settimane(coppie: np.ndarray, b, v8: Path, lavoro: Path, g: dict, processi: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Guadagno netto, esposizione e cambi, settimana per settimana, di ogni tripla (fonte, metodo, regola)."""
    out = tuple(np.zeros((len(coppie), B.SETTIMANE), F) for _ in range(3))
    M.libreria()
    for k, n in enumerate(FONTI):
        p = np.flatnonzero(coppie[:, 0] == k)
        if not len(p):
            continue
        _d.update(g=g, fonte=E.apri(n, b, v8, lavoro))
        metodi, posto = np.unique(coppie[p, 1], return_inverse=True)
        lavori = [(p[m], metodi[a:a + 256], posto[m] - a, coppie[p[m], 2]) for a in range(0, len(metodi), 256) for m in [np.flatnonzero((posto >= a) & (posto < a + 256))]]
        with ProcessPoolExecutor(processi, mp_context=multiprocessing.get_context("fork")) as ex:
            for j, *x in ex.map(_settimane, lavori):
                for o, y in zip(out, x):
                    o[j] = y
        print(n, len(metodi), "metodi", flush=True)
    return out


def raccogli(b, v8: Path, lavoro: Path, chiave: str, processi: int):
    """I 400 migliori di ogni giro tra tutte le fonti, con le loro settimane."""
    chi, v, fonte = [], [], []
    for k, n in enumerate(FONTI):
        with open(lavoro / "conti" / f"{n}.pkl", "rb") as f:
            c, x = pickle.load(f)[chiave]
        chi.append(c)
        v.append(x)
        fonte.append(np.full(len(x), k))
    chi, v, fonte = np.concatenate(chi), np.concatenate(v), np.concatenate(fonte)
    gruppo = chi[:, 0] * 2 + chi[:, 1]
    o = np.lexsort((-v, gruppo))
    chi, v, fonte, gruppo = chi[o], v[o], fonte[o], gruppo[o]
    inizio = np.r_[0, np.flatnonzero(np.diff(gruppo)) + 1]
    posto = np.arange(len(v)) - np.repeat(inizio, np.diff(np.r_[inizio, len(v)]))
    q = posto < E.IN_TESTA
    chi, v, fonte, gruppo = chi[q], v[q], fonte[q], gruppo[q]
    coppie, dove = np.unique(np.column_stack([fonte, chi[:, 3], chi[:, 2]]), axis=0, return_inverse=True)      # fonte, metodo, regola
    g = E.impianto(b, lavoro)
    A, Be, _ = settimane(coppie, b, v8, lavoro, g, processi)
    return coppie, dove.ravel(), v, gruppo, A, Be, g


def diversi(X: np.ndarray, quanti: int) -> list[int]:
    """I primi `quanti` dell'elenco, saltando chi somiglia troppo a uno già preso. X: candidati x settimane guardate."""
    Z = X - X.mean(1, keepdims=True)
    Z /= np.sqrt((Z ** 2).sum(1, keepdims=True)) + 1e-9
    presi: list[int] = []
    for k in range(len(Z)):
        if not presi or (Z[presi] @ Z[k]).max() <= SOSIA:
            presi.append(k)
            if len(presi) == quanti:
                break
    return presi


def segui(coppie, dove, v, gruppo, A, Be, fin) -> tuple[pd.DataFrame, dict]:
    """Guadagno settimanale di ogni modo di scegliere, dalla settimana 261."""
    righe, conti = [], {}
    n0 = E.GIRI[0]
    for j, w in enumerate(E.PASSATI):
        for c, criterio in enumerate(CRITERI):
            prima = {k: {} for k in QUANTI}                                    # chi c'era nel giro prima, con il suo peso
            y = {k: np.zeros(B.SETTIMANE - n0) for k in QUANTI}
            for i, t in enumerate(E.GIRI):
                f = i * len(E.PASSATI) + j
                q = np.flatnonzero(gruppo == f * 2 + c)
                chi = dove[q]
                a, z = fin[f]
                s = slice(t, min(t + E.OGNI, B.SETTIMANE))
                ordine = diversi(A[chi, a:z], max(QUANTI)) if len(chi) else []
                for k in QUANTI:
                    presi = chi[ordine[:k]] if len(ordine) else np.zeros(0, int)
                    ora = {int(p): 1 / len(presi) for p in presi}      # se i metodi diversi sono meno di k, ci si divide tra quelli
                    x = A[presi][:, s].mean(0) if len(presi) else np.zeros(s.stop - s.start)
                    entra = sum(h * abs(Be[p, t]) / 7 for p, h in ora.items() if p not in prima[k])
                    esce = sum(h * abs(Be[p, t - 1]) / 7 for p, h in prima[k].items() if p not in ora)
                    x = x.copy()
                    x[0] -= E.COSTO * (entra + esce)
                    y[k][s.start - n0:s.stop - n0] = x
                    prima[k] = ora
                    if k == 1 and len(presi):
                        righe.append({"settimana": int(t), "guarda": MEMORIE[w], "criterio": criterio, "coppia": int(presi[0]), "valore": float(v[q[ordine[0]]]), "dopo": float(np.prod(1 + x) - 1)})
            for k in QUANTI:
                conti[MEMORIE[w], criterio, k] = y[k]
    return pd.DataFrame(righe), conti


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--processi", type=int, default=4)
    x = a.parse_args()
    b = B.Banco(B.C.orario())
    out = {}
    for chiave in ("testa", "testa fissa"):
        coppie, dove, v, gruppo, A, Be, g = raccogli(b, x.v8, x.lavoro, chiave, x.processi)
        righe, conti = segui(coppie, dove, v, gruppo, A, Be, g["fin"])
        # i nomi di chi è stato seguito da solo
        nomi = {}
        for k, n in enumerate(FONTI):
            p = [q for q in righe["coppia"].unique() if coppie[q, 0] == k]
            if p:
                f = E.apri(n, b, x.v8, x.lavoro)
                nomi |= {q: f.nome(int(coppie[q, 1])) for q in p}
        righe["metodo"], righe["regola"] = righe["coppia"].map(nomi), [g["R"]["nome"].iloc[coppie[q, 2]] for q in righe["coppia"]]
        righe["fonte"] = [FONTI[coppie[q, 0]] for q in righe["coppia"]]
        out[chiave] = {"scelti": righe.drop(columns="coppia"), "settimane": conti}
        print(chiave, len(coppie), "coppie", flush=True)
    with open(x.lavoro / "uso_reale.pkl", "wb") as f:
        pickle.dump(out, f)


if __name__ == "__main__":
    main()
