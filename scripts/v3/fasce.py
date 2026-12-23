"""Esperimento D: il 70% che si può ottenere davvero. Fasce di prezzo e livelli che tengono 7 volte su 10.

Quantili dei rendimenti passati, fissi (EMP) o scalati sulla volatilità EWMA, stimati ogni giorno solo su esiti già maturi.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import ricerca as R
import volatilita as V

ORIZZONTI = (1, 7, 14, 30, 60, 90)
LIVELLI = (0.10, 0.15, 0.30, 0.70, 0.85, 0.90)
DA = pd.Timestamp("2014-01-01", tz="UTC")


def bersagli(d: pd.DataFrame, h: int) -> pd.DataFrame:
    """Rendimento logaritmico a h giorni, minimo toccato e massimo toccato nel frattempo."""
    lc = np.log(d["close"])
    giu = np.log(d["low"])[::-1].rolling(h, min_periods=h).min()[::-1].shift(-1) - lc
    su = np.log(d["high"])[::-1].rolling(h, min_periods=h).max()[::-1].shift(-1) - lc
    return pd.DataFrame({"chiusura": lc.shift(-h) - lc, "minimo": giu, "massimo": su})


def quantili_passati(z: np.ndarray, h: int, inizio: int) -> np.ndarray:
    """Quantili a t dei valori maturi (indice <= t-h), aggiornati ogni 7 giorni."""
    out = np.full((len(z), len(LIVELLI)), np.nan)
    for i in range(inizio + h + 365, len(z), 7):
        out[i:i + 7] = np.nanquantile(z[inizio:i - h + 1], LIVELLI)
    return out


def previsioni(d: pd.DataFrame) -> dict:
    r2 = np.log(d["close"]).diff() ** 2
    s = np.sqrt(V.ewma(r2, V.LAMBDA).clip(lower=V.PAVIMENTO) / 365).to_numpy()
    a, out = d.index.searchsorted(DA), {}
    for h in ORIZZONTI:
        y = bersagli(d, h)
        for k in y:
            for m, w in (("EMP", np.ones(len(d))), ("EWMA", s * np.sqrt(h))):
                out[h, k, m] = (y[k].to_numpy(), quantili_passati(y[k].to_numpy() / w, h, a) * w[:, None])
    return out


def valuta(P: dict, t: pd.DatetimeIndex) -> pd.DataFrame:
    """Quota di volte in cui l'affermazione al 70% era vera."""
    L, righe = {p: i for i, p in enumerate(LIVELLI)}, []
    cosa = {"chiude dentro la fascia": ("chiusura", lambda y, q: (y >= q[:, L[0.15]]) & (y <= q[:, L[0.85]]), 0.15),
            "chiude sopra il livello": ("chiusura", lambda y, q: y >= q[:, L[0.30]], 0.30), "chiude sotto il livello": ("chiusura", lambda y, q: y <= q[:, L[0.70]], 0.70),
            "non tocca mai il livello sotto": ("minimo", lambda y, q: y > q[:, L[0.30]], 0.30), "non tocca mai il livello sopra": ("massimo", lambda y, q: y < q[:, L[0.70]], 0.70)}
    for h in ORIZZONTI:
        for m in ("EMP", "EWMA"):
            for nome, (k, f, liv) in cosa.items():
                y, q = P[h, k, m]
                v = (t >= R.VALUTAZIONE) & np.isfinite(y) & np.isfinite(q[:, 0])
                ok = f(y[v], q[v])
                r = {"affermazione": nome, "h": h, "metodo": m, "n": int(v.sum()), "vera": ok.mean(), "livello_mediano_pct": 100 * np.median(np.expm1(q[v][:, L[liv]]))}
                if liv == 0.15:
                    r["livello_alto_mediano_pct"] = 100 * np.median(np.expm1(q[v][:, L[0.85]]))
                tv = t[v]
                for n, a, b in R.PERIODI:
                    z = (tv >= pd.Timestamp(a, tz="UTC")) & (tv < pd.Timestamp(b, tz="UTC"))
                    r[f"vera_{n}"] = ok[z].mean()
                righe.append(r)
    return pd.DataFrame(righe)
