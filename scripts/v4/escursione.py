"""Backtest V4, F: la volatilità letta da massimi e minimi di giornata migliora la probabilità di toccare un livello?"""

from __future__ import annotations

import tocchi as T  # noqa: I001  (imposta i percorsi)
import numpy as np
import pandas as pd

import statistica as st
import volatilita as V

ORIZZONTI, NUOVI = (1, 3, 7, 14, 30, 60, 90), ("ESCURSIONE", "HAR_ESC")
MINIMO, RISTIMA = 365, 91


def garman_klass(d: pd.DataFrame) -> pd.Series:
    """Varianza di giornata da apertura, massimo, minimo e chiusura (Garman e Klass, 1980)."""
    hl, co = np.log(d["high"] / d["low"]), np.log(d["close"] / d["open"])
    return (0.5 * hl ** 2 - (2 * np.log(2) - 1) * co ** 2).clip(lower=V.PAVIMENTO / 365)


def har(g: pd.Series, h: int) -> np.ndarray:
    """Varianza media dei prossimi h giorni da quella di 1, 7 e 30 giorni (in log). A t si stima solo su esiti finiti entro t."""
    X = np.column_stack([np.ones(len(g))] + [np.log(g.rolling(n, min_periods=n).mean()) for n in (1, 7, 30)])
    y = np.log(g.rolling(h, min_periods=h).mean().shift(-h)).to_numpy()
    out, a = np.full(len(g), np.nan), g.index.searchsorted(T.DA)
    for i in range(a + MINIMO + h, len(g), RISTIMA):
        w = slice(a, i - h + 1)
        b, *_ = np.linalg.lstsq(X[w], y[w], rcond=None)
        q = slice(i, i + RISTIMA)
        out[q] = np.exp(X[q] @ b + np.var(y[w] - X[w] @ b) / 2)
    return out


def scale(d: pd.DataFrame) -> dict[str, dict[int, np.ndarray]]:
    """Deviazione standard a h giorni prevista a t. Le distorsioni di livello non contano: i quantili si contano sulla stessa scala."""
    g = garman_klass(d)
    e = np.sqrt(V.ewma(g, V.LAMBDA) / 365).to_numpy()
    return {"ESCURSIONE": {h: e * np.sqrt(h) for h in ORIZZONTI}, "HAR_ESC": {h: np.sqrt(har(g, h) * h) for h in ORIZZONTI}}


def con_scala(d: pd.DataFrame, h: int, s: np.ndarray) -> np.ndarray:
    """Le probabilità di tocchi.probabilita con una scala qualsiasi."""
    return T.probabilita(d, h, {m: {h: s} for m in ("FREQ", "EWMA", "GARCH")})[1]["EWMA"]


def valuta(d: pd.DataFrame, metodo: dict[int, str], B: int = st.REPLICHE) -> pd.DataFrame:
    """Nuove scale contro il metodo ufficiale di A, sugli stessi giorni e con la stessa regola di promozione."""
    S, N, t, tab = T.scale(d), scale(d), d.index, []
    for h in ORIZZONTI:
        y, P = T.probabilita(d, h, S)
        P = {"ufficiale": P[metodo[h]], **{m: con_scala(d, h, N[m][h]) for m in NUOVI}}
        v = (t >= T.VALUTAZIONE) & np.isfinite(y).all(1) & np.all([np.isfinite(p).all(1) for p in P.values()], axis=0)
        L = pd.DataFrame({m: ((p[v] - y[v]) ** 2).mean(1) for m, p in P.items()}, index=t[v])
        x = st.tabella(L.drop(columns="ufficiale").rsub(L["ufficiale"], axis=0), h, B).rename_axis("scala").reset_index()
        x.insert(0, "h", h)
        x["ufficiale"], x["n"], x["brier"], x["brier_ufficiale"] = metodo[h], int(v.sum()), L[x["scala"]].mean().to_numpy(), L["ufficiale"].mean()
        x["scarto"], x["scarto_ufficiale"] = [T.calibrazione(P[m][v], y[v]) for m in x["scala"]], T.calibrazione(P["ufficiale"][v], y[v])
        for nome, (a, b) in st.PERIODI.items():
            q = v & (t >= pd.Timestamp(a, tz="UTC")) & (t < pd.Timestamp(b, tz="UTC"))
            x[f"scarto_{nome}"] = [T.calibrazione(P[m][q], y[q]) for m in x["scala"]]
        tab.append(x)
    R = pd.concat(tab, ignore_index=True)
    R["p_holm"] = st.holm(R["p"])
    R["promosso"] = st.promosso(R)
    return R
