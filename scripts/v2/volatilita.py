"""Esperimento 1: volatilità di BTC/USD a 1, 7 e 30 giorni. Persistenza, media storica, EWMA, HAR, GARCH(1,1).

Decisione alla chiusura UTC t. Bersaglio: V(t,h) = (365/h) * somma dei quadrati dei rendimenti logaritmici
close-to-close da t+1 a t+h. Tutte le previsioni sono varianze annualizzate, note a t.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import statistica as st

ORIZZONTI = (1, 7, 30)
ADDESTRA_DA = pd.Timestamp("2014-01-01", tz="UTC")
MIN_TRAIN, REFIT = 365, 30
LAMBDA = 0.94
PAVIMENTO = 0.01 ** 2                  # volatilità annua dell'1%: evita divisioni per zero, uguale per tutti
CANDIDATI = ("EWMA", "HAR", "GARCH")
BENCHMARK = ("PERS", "PERS30")
A_GRID = np.round(np.arange(0.01, 0.31, 0.01), 2)
PHI_GRID = 1 - np.geomspace(0.2, 0.001, 30)


def rv(r2: pd.Series, n: int) -> pd.Series:
    return 365 / n * r2.rolling(n, min_periods=n).sum()


def bersaglio(r2: pd.Series, h: int) -> pd.Series:
    return rv(r2, h).shift(-h)


def ewma(r2: pd.Series, lam: float = LAMBDA) -> pd.Series:
    x = r2.to_numpy()
    out = np.full(len(x), np.nan)
    s = np.nanmean(x[1:31])
    for i in range(1, len(x)):
        s = lam * s + (1 - lam) * x[i]
        out[i] = s
    out[:31] = np.nan
    return pd.Series(365 * out, index=r2.index)


def _griglia():
    a, phi = (x.ravel() for x in np.meshgrid(A_GRID, PHI_GRID, indexing="ij"))
    return a, phi


def garch_stati(r2: np.ndarray):
    """Varianza di r[i] dato il passato = s2 * A[i] + B[i], per ogni (alfa, alfa+beta) della griglia."""
    a, phi = _griglia()
    b = phi - a
    A, S = np.empty((len(r2) + 1, len(a))), np.empty((len(r2) + 1, len(a)))
    A[0], S[0] = 1, 0
    for i, x in enumerate(r2):
        A[i + 1] = (1 - phi) + b * A[i]
        S[i + 1] = a * x + b * S[i]
    return A, S


def garch_stima(r2, A, S, n):
    """Quasi-verosimiglianza gaussiana sulle prime n osservazioni; omega fissata dalla varianza media."""
    s2 = r2[:n].mean()
    v = s2 * A[:n] + S[:n]
    return int(np.argmin((np.log(v) + r2[:n, None] / v).sum(0))), s2


def garch_h(v1, s2, phi, h):
    """Media dei prossimi h passi, annualizzata."""
    k = np.arange(h)
    return 365 * (s2 + (v1 - s2) * np.mean(phi ** k))


def previsioni(close: pd.Series, min_train: int = MIN_TRAIN) -> dict[int, pd.DataFrame]:
    r2 = np.log(close).diff() ** 2
    x = pd.DataFrame({"v1": rv(r2, 1), "v7": rv(r2, 7), "v30": rv(r2, 30)}).clip(lower=PAVIMENTO)
    e = ewma(r2)
    sel = close.index >= ADDESTRA_DA
    t, X = close.index[sel], np.c_[np.ones(sel.sum()), np.log(x[sel].to_numpy())]
    q = r2[sel].to_numpy()
    n = len(t)
    A, S = garch_stati(q)
    phi_all = _griglia()[1]
    out = {}
    for h in ORIZZONTI:
        y = bersaglio(r2, h)[sel]
        Y = y.to_numpy()
        ly = np.log(np.maximum(Y, PAVIMENTO))
        har, gar = np.full(n, np.nan), np.full(n, np.nan)
        for i in range(min_train + h, n):
            if (i - min_train - h) % REFIT == 0:
                m = i - h + 1                                 # bersagli maturati: s + h <= t
                beta = np.linalg.lstsq(X[:m], ly[:m], rcond=None)[0]
                scala = np.mean(Y[:m] / np.exp(X[:m] @ beta))      # riporta dalla media dei log alla media
                g, s2 = garch_stima(q, A, S, i + 1)
            har[i] = np.exp(X[i] @ beta) * scala
            gar[i] = garch_h(s2 * A[i + 1, g] + S[i + 1, g], s2, phi_all[g], h)
        f = pd.DataFrame({"y": Y, "PERS": x["v1"][sel] if h == 1 else rv(r2, h)[sel], "PERS30": x["v30"][sel],
                          "MEDIA": y.shift(h).expanding(min_periods=min_train).mean(), "EWMA": e[sel], "HAR": har, "GARCH": gar}, index=t)
        f.iloc[:, 1:] = f.iloc[:, 1:].clip(lower=PAVIMENTO)
        out[h] = f
    return out


def qlike(v, f):
    return np.log(f) + v / f


def eleggibili(f: pd.DataFrame) -> pd.DataFrame:
    """Date di valutazione comuni a tutti i modelli."""
    return f[f.index >= st.VALUTAZIONE].dropna()


def metriche(f: pd.DataFrame, h: int) -> pd.DataFrame:
    tot = int((f.index >= st.VALUTAZIONE).sum())
    g = eleggibili(f)
    y, ly = g["y"], 0.5 * np.log(g["y"].clip(lower=PAVIMENTO))
    rows = []
    for m in f.columns[1:]:
        e, l = np.sqrt(y) - np.sqrt(g[m]), ly - 0.5 * np.log(g[m])
        r2 = {f"r2_log_vs_{b}": 1 - (l ** 2).sum() / ((ly - 0.5 * np.log(g[b])) ** 2).sum() for b in (*BENCHMARK, "MEDIA")}
        rows.append({"h": h, "modello": m, "n": len(g), "date_previste": int(f.loc[f.index >= st.VALUTAZIONE, m].notna().sum()),
                     "date_totali": tot, "dal": g.index[0].date().isoformat(), "al": g.index[-1].date().isoformat(),
                     "qlike": qlike(y, g[m]).mean(), "mae_vol": e.abs().mean(), "rmse_vol": np.sqrt((e ** 2).mean()),
                     "mse_logvol": (l ** 2).mean(), **r2, "vol_media_prevista": np.sqrt(g[m]).mean(), "vol_media_reale": np.sqrt(y).mean()})
    return pd.DataFrame(rows)


def confronti(prev: dict[int, pd.DataFrame], B: int = st.REPLICHE) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Famiglia: 3 candidati x 3 orizzonti x 2 persistenze (a 30 giorni le due coincidono: contata una volta)."""
    righe, spa = [], []
    for h, f in prev.items():
        g = eleggibili(f)
        L = {m: qlike(g["y"], g[m]) for m in g.columns[1:]}
        for b in BENCHMARK:
            if b == "PERS30" and h == 30:
                continue
            D = pd.DataFrame({m: L[b] - L[m] for m in CANDIDATI})
            righe.append(st.tabella(D, h, B).rename_axis("modello").reset_index().assign(h=h, benchmark=b))
            spa.append({"h": h, "benchmark": b, "p_spa": st.spa(D, st.blocco(h), B)})
    t = pd.concat(righe, ignore_index=True)
    t["p_holm"] = st.holm(t["p"])
    t["supera"] = st.promosso(t)
    t["promosso"] = t.groupby(["h", "modello"])["supera"].transform("all")      # deve battere ENTRAMBE le persistenze
    return t, pd.DataFrame(spa)


def convenzione_storica(close: pd.Series) -> pd.DataFrame:
    """Esperimento separato: HAR a 7 giorni con bersaglio che parte una candela dopo, come nel protocollo V1 corretto."""
    import backtest_model as M
    f, p = M.standalone_har(close)
    return pd.DataFrame([{"bersaglio": "log vol 7 giorni, rendimenti da t+2 a t+8", **M.score(f, 7), **p}]).drop(columns=["hit", "up_share"])


def aggiunte_dopo_i_risultati(prev: dict[int, pd.DataFrame], B: int = st.REPLICHE) -> pd.DataFrame:
    """FUORI PROTOCOLLO, aggiunto dopo aver visto i risultati. La QLIKE punisce chi sottostima: anche la media
    storica batte la persistenza. Qui i candidati si misurano contro la media storica. Famiglia a parte: 9 test."""
    righe = []
    for h, f in prev.items():
        g = eleggibili(f)
        L = {m: qlike(g["y"], g[m]) for m in g.columns[1:]}
        D = pd.DataFrame({m: L["MEDIA"] - L[m] for m in CANDIDATI})
        righe.append(st.tabella(D, h, B).rename_axis("modello").reset_index().assign(h=h, benchmark="MEDIA", media_batte_pers30=(L["PERS30"] - L["MEDIA"]).mean()))
    t = pd.concat(righe, ignore_index=True)
    t["p_holm"] = st.holm(t["p"])
    return t.assign(supererebbe=st.promosso(t))
