"""Backtest V4, A: probabilità che il prezzo tocchi un livello entro h giorni."""

from __future__ import annotations

import sys
from math import erfc, sqrt
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI.parent / "v3"), str(QUI.parent / "v2"), str(QUI.parent)]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import statistica as st  # noqa: E402
import volatilita as V  # noqa: E402

BASE = QUI.parent.parent / "analysis" / "backtest-v4"
ORIZZONTI = (1, 3, 7, 14, 30, 60, 90, 180, 365)
DISTANZE = (-0.02, -0.05, -0.10, -0.15, -0.20, -0.30, 0.02, 0.05, 0.10, 0.15, 0.20, 0.30)
METODI = ("FREQ", "EWMA", "GARCH", "BROWN", "MEDIA")
DA, VALUTAZIONE = pd.Timestamp("2014-01-01", tz="UTC"), pd.Timestamp("2017-01-01", tz="UTC")
PASSO, RISTIMA = 7, 91


def estremi(d: pd.DataFrame, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Quanto scende e quanto sale al massimo (in log, >= 0) nelle h candele dopo t. NaN se la finestra è incompleta."""
    lc = np.log(d["close"])
    giu = lc - np.log(d["low"])[::-1].rolling(h, min_periods=h).min()[::-1].shift(-1)
    su = np.log(d["high"])[::-1].rolling(h, min_periods=h).max()[::-1].shift(-1) - lc
    return giu.to_numpy(), su.to_numpy()


def scale(d: pd.DataFrame) -> dict[str, dict[int, np.ndarray]]:
    """Deviazione standard del rendimento a h giorni prevista a t, con i soli dati fino a t."""
    r2 = np.log(d["close"]).diff() ** 2
    e = np.sqrt(V.ewma(r2, V.LAMBDA).clip(lower=V.PAVIMENTO) / 365).to_numpy()
    n, a = len(d), d.index.searchsorted(DA)
    q = r2.to_numpy()[a:]
    A, S = V.garch_stati(q)
    phi, g = V._griglia()[1], {h: np.full(n, np.nan) for h in ORIZZONTI}
    par = None
    for i in range(365, len(q)):
        if par is None or i % RISTIMA == 0:
            par = V.garch_stima(q, A, S, i + 1)
        k, s2 = par
        v1 = s2 * A[i + 1, k] + S[i + 1, k]
        for h in ORIZZONTI:
            g[h][a + i] = np.sqrt(max(V.garch_h(v1, s2, phi[k], h), V.PAVIMENTO) / 365 * h)
    return {"FREQ": {h: np.ones(n) for h in ORIZZONTI}, "EWMA": {h: e * np.sqrt(h) for h in ORIZZONTI}, "GARCH": g}


def quota(z: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Quota dei valori passati (ordinati) che arrivano almeno a k."""
    return 1 - np.searchsorted(z, k - 1e-12, side="left") / len(z)


def brown(k) -> np.ndarray:
    """P(tocco) per un moto browniano senza deriva a k deviazioni standard di distanza."""
    return np.vectorize(lambda x: erfc(x / sqrt(2)))(np.asarray(k, float))


def probabilita(d: pd.DataFrame, h: int, S: dict) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Esiti (n x 12, NaN se non maturi) e probabilità per metodo. A t si usano solo finestre finite entro t."""
    giu, su = estremi(d, h)
    n, a = len(d), d.index.searchsorted(DA)
    soglie = np.abs(np.log1p(DISTANZE))
    lato = np.array(DISTANZE) < 0
    Y = np.where(lato, giu[:, None], su[:, None])
    y = np.where(np.isfinite(Y), Y >= soglie - 1e-12, np.nan)
    P = {}
    for m in ("FREQ", "EWMA", "GARCH"):
        s, p = S[m][h], np.full((n, len(DISTANZE)), np.nan)
        zg, zs = giu / s, su / s
        for i in range(a + h + 2 * 365, n, PASSO):
            b = slice(i, min(i + PASSO, n))
            for L, z in ((lato, zg), (~lato, zs)):
                w = z[a:i - h + 1]
                p[np.ix_(range(b.start, b.stop), np.flatnonzero(L))] = quota(np.sort(w[np.isfinite(w)]), soglie[L] / s[b, None])
        P[m] = np.where(np.isfinite(s)[:, None], p, np.nan)
    P["BROWN"] = brown(soglie / S["EWMA"][h][:, None])
    P["MEDIA"] = (P["FREQ"] + P["EWMA"] + P["GARCH"]) / 3
    return y, P


def calibrazione(p: np.ndarray, y: np.ndarray) -> float:
    """Scarto assoluto medio tra probabilità dichiarata e frequenza reale, in classi di 10 punti."""
    p, y = p.ravel(), y.ravel()
    c = np.minimum((p * 10).astype(int), 9)
    return float(sum(abs(p[c == k].mean() - y[c == k].mean()) * (c == k).sum() for k in np.unique(c)) / len(p))


def valuta(d: pd.DataFrame, B: int = st.REPLICHE) -> tuple[pd.DataFrame, pd.DataFrame]:
    S, t, tab, cal = scale(d), d.index, [], []
    for h in ORIZZONTI:
        y, P = probabilita(d, h, S)
        v = (t >= VALUTAZIONE) & np.isfinite(y).all(1) & np.all([np.isfinite(P[m]).all(1) for m in METODI], axis=0)
        L = pd.DataFrame({m: ((P[m][v] - y[v]) ** 2).mean(1) for m in METODI}, index=t[v])
        D = L.drop(columns="FREQ").rsub(L["FREQ"], axis=0)
        x = st.tabella(D, h, B).rename_axis("metodo").reset_index().assign(h=h)
        x["brier"], x["brier_freq"] = L[x["metodo"]].mean().to_numpy(), L["FREQ"].mean()
        tab.append(x)
        for m in METODI:
            r = {"h": h, "metodo": m, "n": int(v.sum()), "brier": L[m].mean(), "scarto": calibrazione(P[m][v], y[v])}
            for nome, (a, b) in st.PERIODI.items():
                q = v & (t >= pd.Timestamp(a, tz="UTC")) & (t < pd.Timestamp(b, tz="UTC"))
                r[f"scarto_{nome}"] = calibrazione(P[m][q], y[q])
            for j, x in enumerate(DISTANZE):
                r[f"p_{x:+.0%}"], r[f"vero_{x:+.0%}"] = P[m][v][:, j].mean(), y[v][:, j].mean()
            cal.append(r)
    T, C = pd.concat(tab, ignore_index=True), pd.DataFrame(cal)
    corti = T["h"] <= 90
    T["p_holm"] = np.nan
    T.loc[corti, "p_holm"] = st.holm(T.loc[corti, "p"])
    T["promosso"] = False
    T.loc[corti, "promosso"] = st.promosso(T[corti])
    C["affidabile"] = (C["scarto"] <= 0.05) & (C[[f"scarto_{k}" for k in st.PERIODI]] <= 0.10).all(axis=1)
    return T, C


def ufficiale(T: pd.DataFrame) -> dict[int, str]:
    """Regola del protocollo: il promosso con Brier più basso, altrimenti FREQ."""
    out = {}
    for h in ORIZZONTI:
        x = T[(T["h"] == h) & T["promosso"]]
        out[h] = "FREQ" if x.empty else x.loc[x["brier"].idxmin(), "metodo"]
    return out
