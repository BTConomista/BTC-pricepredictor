"""Backtest V9: che cosa dicono adesso sei metodi conosciuti, tra quelli rimasti in guadagno in ogni periodo. Si leggono dalle sole candele, con il codice di V8.

    python scripts/v9/lettura.py --v8 CARTELLA --lavoro CARTELLA               # controllo: a date passate deve ridare le decisioni del backtest

Le candele vive cominciano dopo i prezzi messi da parte, la storia finisce prima: in mezzo c'è un buco, e nessuna finestra lo attraversa. Con la stessa finestra corta e lo stesso buco, su 150 giorni a caso del passato quattro metodi ridanno sempre la decisione del backtest, la Power Law 94 volte su 100, le 25 situazioni simili 97 (dentro o fuori).
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from pathlib import Path

import giorni as G  # noqa: F401  (imposta i percorsi)
import numpy as np
import pandas as pd

B, G1 = G.B, pd.Timedelta(days=1)
GENESI = pd.Timestamp("2009-01-03", tz="UTC")
HALVING = pd.DatetimeIndex(["2012-11-28", "2016-07-09", "2020-05-11", "2024-04-20"], tz="UTC")
NUVOLA, MOMENTO, STRUTTURA, POWER_LAW, FASE, SIMILI = NOMI = ("Ichimoku giornaliero: prezzo sopra la nuvola", "Momento: Bitcoin su negli ultimi 30 giorni", "Struttura del mercato a 4 ore (Smart Money)",
                                                              "Prezzo sotto la Power Law", "Stessa fase dei cicli dell'halving, 90 giorni", "Le 25 situazioni passate più simili, a 7 giorni")


def storia() -> pd.Series:
    """I prezzi a mezzanotte, dall'inizio fino al 07/12/2025."""
    o = B.C.orario()["close"]
    return o[o.index.hour == 0]


def finestre(x: np.ndarray, w: int) -> np.ndarray:
    V = np.lib.stride_tricks.sliding_window_view(x, w)
    V = V - V.mean(1, keepdims=True)
    return V / np.maximum(V.std(1, keepdims=True), 1e-9) / np.sqrt(w)


def simili(vivo: np.ndarray, prima: np.ndarray, w: int = 30, h: int = 7, k: int = 25) -> float:
    """Logaritmi dei prezzi a mezzanotte. Come in V8: dopo le k finestre di w giorni più simili alle ultime, in h giorni è salito più del solito? Media delle ultime h decisioni, solo compra."""
    segni = []
    for f in range(h):
        v = vivo[:len(vivo) - f]
        q, somiglia, dopo = finestre(v[-w:], w)[0], [], []
        for s in (prima, v):
            m = len(s) - w + 1 - h                                              # finestre di cui si conosce già l'esito
            if m > 0:
                somiglia.append(finestre(s, w)[:m] @ q)
                dopo.append((s[h:] - s[:-h])[w - 1:w - 1 + m])
        somiglia, dopo = np.concatenate(somiglia), np.concatenate(dopo)
        segni.append(np.sign(dopo[np.argsort(-somiglia)[:k]].mean() - dopo.mean()))
    return max(0.0, float(np.mean(segni)))


def power_law(c: pd.Series) -> float:
    """Quanto l'ultimo prezzo sta sopra la retta tra prezzo e giorni dal primo blocco (tutto in logaritmi), stimata su tutte le chiusure che ci sono."""
    x, y = np.log((c.index - GENESI).days.to_numpy(float)), np.log(c.to_numpy(float))
    a, b = np.polyfit(x, y, 1)
    return float(y[-1] - (a * x[-1] + b))


def stessa_fase(c: pd.Series, h: int = 90) -> float:
    """Quanto è salito, in tutto, nei h giorni dopo lo stesso punto dei cicli passati."""
    oggi, l = c.index[-1], np.log(c)
    k = HALVING.searchsorted(oggi, side="right") - 1
    punti = [a + (oggi - HALVING[k]).days * G1 for a in HALVING[:k]]
    return float(sum(l.get(p + h * G1, np.nan) - l.get(p, np.nan) for p in punti))


def leggi(h: pd.DataFrame, prima: pd.Series) -> dict[str, float]:
    """h: candele orarie vive, fino a una mezzanotte. prima: `storia()`. Quanta parte del capitale terrebbe in Bitcoin ogni metodo, da 0 a 1, dalla mezzanotte dell'ultima candela."""
    import prezzi
    from esegui_v8 import candele
    d, q = candele(h, "1d"), candele(h, "4h")
    c = d["close"]
    nuvola = next(f for f in prezzi.direzionali(d, len(d)) if f[0] == "Ichimoku")
    furbi = next(prezzi.soldi_furbi(q, len(q)))
    stato = lambda f, n: float(f[2][-1, f[1].index(n)] > 0)  # noqa: E731
    tutto = pd.concat([prima, c])
    return {NUVOLA: stato(nuvola, "Ichimoku 9-26-52 nuvola"), MOMENTO: float(c.iloc[-1] > c.iloc[-31]), STRUTTURA: stato(furbi, "struttura 10"), POWER_LAW: float(power_law(tutto) < 0),
            FASE: float(stessa_fase(tutto) > 0), SIMILI: simili(np.log(c.to_numpy(float)), np.log(prima.to_numpy(float)))}


def controlla(v8: Path, lavoro: Path, quanti: int = 150, vivi: int = 231, buco: int = 152) -> pd.DataFrame:
    import famosi
    b = B.Banco(B.C.orario())
    T, d = famosi.metodi(b, v8, lavoro)
    dove, prima, righe = [T["metodo"].tolist().index(n) for n in NOMI], storia(), []
    for g in np.sort(np.random.default_rng(1).choice(np.arange(200, G.T), quanti, replace=False)):
        t = B.DA + g * G1
        letto = leggi(b.ore.loc[t - vivi * G1 + pd.Timedelta(hours=1):t], prima.loc[:t - (vivi + buco) * G1])
        righe += [{"metodo": n, "letto": letto[n], "backtest": float(d["s"][g, j])} for n, j in zip(NOMI, dove)]
    o = pd.DataFrame(righe)
    o["uguali"], o["stesso lato"] = (o["letto"] - o["backtest"]).abs() < 1e-6, (o["letto"] > 0.5) == (o["backtest"] > 0.5)
    return o.groupby("metodo", sort=False)[["uguali", "stesso lato", "letto", "backtest"]].mean()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    x = a.parse_args()
    print(controlla(x.v8, x.lavoro).round(3).to_string())
