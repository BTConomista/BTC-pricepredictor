"""Esperimento B: modelli che combinano tutte le caratteristiche insieme e parlano solo quando sono sicuri.

Riaddestrati ogni trimestre su esiti già maturi. Nessun iperparametro scelto sui risultati.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

import condizioni as K
import ricerca as R
import statistica as st

warnings.filterwarnings("ignore", category=UserWarning)
SOGLIE = (0.5, 0.6, 0.7)
NOMI = ("LOGIT", "BOOST", "FORESTA", "VICINI", "MEDIA4")
DA = pd.Timestamp("2013-01-01", tz="UTC")


def _stimatori():
    from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
    from forecast_integrity import logistic_regression
    from sklearn.neighbors import KNeighborsClassifier
    return {"LOGIT": logistic_regression(alpha=100.0, max_iter=500, solver="lbfgs"),
            "BOOST": HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=120, min_samples_leaf=100, l2_regularization=1.0, early_stopping=False, random_state=0),
            "FORESTA": RandomForestClassifier(n_estimators=200, min_samples_leaf=50, max_features="sqrt", random_state=0, n_jobs=1),
            "VICINI": KNeighborsClassifier(n_neighbors=100)}


def probabilita(X: np.ndarray, y: np.ndarray, t: pd.DatetimeIndex, h: int, giorni: int | None) -> np.ndarray:
    """P(rialzo) per ogni giorno di valutazione. Colonne nell'ordine di NOMI."""
    n, Q, a0 = len(t), R.trimestri(t), t.searchsorted(DA)
    out = np.full((n, len(NOMI)), np.nan)
    for q, qf in zip(Q[:-1], Q[1:]):
        f, s = q - h + 1, a0 if giorni is None else max(a0, q - giorni)
        if f - s < 365 or not 0 < y[s:f].mean() < 1:
            continue
        A, B = X[s:f], X[q:qf]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            m, d = np.nanmean(A, 0), np.nanstd(A, 0)
        m, d = np.nan_to_num(m), np.where(np.nan_to_num(d) > 0, d, 1)
        a, b = (np.clip(np.nan_to_num((z - m) / d), -5, 5) for z in (A, B))
        for i, (k, e) in enumerate(_stimatori().items()):
            out[q:qf, i] = e.fit(a, y[s:f]).predict_proba(b)[:, 1]
        out[q:qf, 4] = out[q:qf, :4].mean(1)
    return out


def lavoro(arg):
    X, c, t, h, nome, giorni = arg
    y = K.esito(c, h)
    return h, nome, y, probabilita(X, np.nan_to_num(y), t, h, giorni)


def valuta(P: dict, t: pd.DatetimeIndex, B: int = st.REPLICHE) -> pd.DataFrame:
    """P[(h, finestra, insieme)] = (y, probabilità). p corretto: massimo sulle celle dello stesso orizzonte, poi per 7 orizzonti."""
    righe = []
    for h in sorted({k[0] for k in P}):
        D, blocco = {}, []
        for (hh, fin, ins), (y, p) in P.items():
            if hh != h:
                continue
            m = (t >= R.VALUTAZIONE) & np.isfinite(y)
            for i, nome in enumerate(NOMI):
                for s in SOGLIE:
                    x = p[:, i]
                    pred = np.where(x >= max(s, 0.5), 1, np.where(1 - x >= max(s, 0.5), -1, 0)) * np.isfinite(x)
                    r = {"modello": nome, "ingressi": ins, "finestra": fin, "soglia": s, "h": h, **R.punteggio(pred, y, t, h)}
                    r |= {f"dal2022_{k}": v for k, v in R.punteggio(pred, y, t, h, R.DAL_2022).items() if k in ("n", "n_indip", "azzeccate", "vantaggio", "sempre_su")}
                    for n, a, b in R.PERIODI:
                        z = R.punteggio(pred, y, t, h, pd.Timestamp(a, tz="UTC"), pd.Timestamp(b, tz="UTC"))
                        r |= {f"azz_{n}": z["azzeccate"], f"vant_{n}": z["vantaggio"], f"nind_{n}": z["n_indip"]}
                    blocco.append(r)
                    b = y[m].mean()
                    D[len(D)] = np.where(pred[m] > 0, (y[m] > 0) - b, np.where(pred[m] < 0, (y[m] == 0) - (1 - b), 0.0))
        D = pd.DataFrame(D)
        M = st.medie_bootstrap(D, st.blocco(h), B)
        v, s = D.mean().to_numpy(), M.std(0)
        s = np.where(s > 0, s, np.inf)
        massimo = ((M - v) / s).max(1)
        for i, r in enumerate(blocco):
            r["p"] = (1 + (M[:, i] - v[i] >= v[i]).sum()) / (B + 1) if r["n"] else 1.0
            r["p_corretto"] = min(1.0, 7 * (1 + (massimo >= v[i] / s[i]).sum()) / (B + 1)) if r["n"] else 1.0
        righe += blocco
    r = pd.DataFrame(righe)
    per = [n for n, *_ in R.PERIODI]
    stabile = np.all([(r[f"vant_{n}"] > 0) | (r[f"nind_{n}"] < 10) for n in per], axis=0)
    al60 = np.all([(r[f"azz_{n}"] >= 0.6) | (r[f"nind_{n}"] < 10) for n in per], axis=0)
    r["informativa"] = (r["p_corretto"] < 0.05) & stabile & (r["n_indip"] >= 30)
    r["obiettivo_70"] = r["informativa"] & (r["azzeccate"] >= R.SOGLIA) & al60
    return r


def calibrazione(P: dict, t: pd.DatetimeIndex) -> pd.DataFrame:
    """Quando il modello dice 70%, quante volte ha ragione?"""
    righe = []
    for (h, fin, ins), (y, p) in P.items():
        m = (t >= R.VALUTAZIONE) & np.isfinite(y)
        for i, nome in enumerate(NOMI):
            x, o = p[m, i], y[m]
            s = np.maximum(x, 1 - x)
            ok = (x >= 0.5) == (o > 0)
            for a, b in ((0.5, 0.55), (0.55, 0.6), (0.6, 0.65), (0.65, 0.7), (0.7, 0.8), (0.8, 1.01)):
                k = (s >= a) & (s < b)
                if k.any():
                    righe.append({"modello": nome, "ingressi": ins, "finestra": fin, "h": h, "da": a, "a": min(b, 1), "n": int(k.sum()), "promesso": s[k].mean(), "azzeccate": ok[k].mean()})
    return pd.DataFrame(righe)
