"""Backtest V8, F: come si gestisce la posizione. Stop e obiettivo sopra a segnali noti, comprare i ribassi a scalini, volatilità costante, voti tra metodi."""

from __future__ import annotations

import banco as B
import numpy as np
import pandas as pd
import talib

import prezzi as P

STOP, OBIETTIVI = (0.01, 0.02, 0.03, 0.05, 0.08, 0.12, None), (0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 0.20, None)


def segnali_noti(b: B.Banco) -> dict[str, np.ndarray]:
    """I segnali più citati, fissati prima di vedere i risultati. Stati sulle ore."""
    from esegui_v8 import candele
    X = {}
    for passo in ("1h", "4h", "1d"):
        d = candele(b.ore, passo).loc["2016-01-01":]
        h, l, c, v = (d[k].to_numpy(float) for k in ("high", "low", "close", "volume"))
        rsi, z = talib.RSI(c, 14), (c - talib.SMA(c, 20)) / pd.Series(c).rolling(20).std().to_numpy()
        A, Z = P.estremi(d, 20, 1)
        Y = {"incrocio EMA 9-21": P.segno(talib.EMA(c, 9) - talib.EMA(c, 21)), "incrocio SMA 20-50": P.segno(talib.SMA(c, 20) - talib.SMA(c, 50)), "MACD": P.segno(talib.MACD(c)[2]),
             "RSI 14 a 30/70": -P.fino_a_meta(rsi, 70, 30, 50), "Bollinger 20/2 al rientro": -P.fino_a_meta(z, 2, -2, 0), "Donchian 20": P.fino_all_opposto(c > A, c < Z),
             "Supertrend 10/3": P.supertrend(h, l, c, talib.ATR(h, l, c, 10), 3), "prezzo sopra SMA 200": P.segno(c - talib.SMA(c, 200))}
        X |= {f"{k}, {passo}": b.su(np.asarray(s, np.int8), d.index, "1h") for k, s in Y.items()}
    return X


def con_stop(s: np.ndarray, h: np.ndarray, l: np.ndarray, c: np.ndarray, stop: float | None, obiettivo: float | None) -> np.ndarray:
    """Si entra quando il segnale cambia; se il prezzo tocca lo stop o l'obiettivo si esce alla chiusura di quell'ora e si aspetta il segnale nuovo. h, l, c: candela che chiude all'istante della decisione."""
    out, inizi = s.copy(), np.flatnonzero(np.diff(s, prepend=0) != 0)
    for a, z in zip(inizi, np.r_[inizi[1:], len(s)]):
        v = s[a]
        if v == 0 or z - a < 2:
            continue
        su, giu = h[a + 1:z] / c[a] - 1, l[a + 1:z] / c[a] - 1
        bene, male = (su, -giu) if v > 0 else (-giu, su)
        fuori = np.zeros(z - a - 1, bool)
        if stop is not None:
            fuori |= male >= stop
        if obiettivo is not None:
            fuori |= bene >= obiettivo
        k = fuori.argmax()
        if fuori[k]:
            out[a + 1 + k:z] = 0
    return out


def tutte(b: B.Banco):
    t = b.t["1h"]
    q = b.ore.reindex(t)
    h, l, c = (q[k].to_numpy(float) for k in ("high", "low", "close"))
    N, X = segnali_noti(b), {}
    for k, s in N.items():
        for v, S in (("segui", s), ("contrario", -s)):
            for a in STOP:
                for o in OBIETTIVI:
                    if a or o:
                        X[f"{k}, {v}, {f'stop {a:.0%}' if a else 'senza stop'}, {f'obiettivo {o:.0%}' if o else 'senza obiettivo'}"] = con_stop(S, h, l, c, a, o)
    yield "stop e obiettivi", list(X), np.column_stack(list(X.values())), "1h"
    X, ora = {}, t.hour.to_numpy()
    for k, s in N.items():
        for da in range(0, 24, 2):
            for n in (4, 8, 12, 16):
                X[f"{k}, solo dalle {da:02d} alle {(da + n) % 24:02d} UTC"] = np.where((ora - da) % 24 < n, s, 0).astype(np.int8)
    yield "segnali a orari", list(X), np.column_stack(list(X.values())), "1h"
    lc, X = pd.Series(np.log(b.ore["close"])), {}
    for g in (1, 3, 7, 14, 30, 90, 180):
        n = 24 * g
        a, z = lc.rolling(n).max(), lc.rolling(n).min()
        pos = ((lc - z) / (a - z)).reindex(t).to_numpy()
        for gradini in (1, 5, 10):                                               # griglia: si vende salendo e si compra scendendo, a scalini (il contrario è l'inseguimento)
            X[f"griglia di {g} giorni, {gradini} gradini"] = (2 * np.round(pos * gradini) / gradini - 1).astype(np.float32)
    vol = np.log(b.ore["close"]).diff().rolling(720).std().reindex(t).to_numpy() * np.sqrt(8766)
    for o in (0.3, 0.5, 0.8):
        x = np.clip(o / vol, 0, 1)
        X[f"volatilità costante al {o:.0%}"] = np.round(np.where(np.arange(len(x)) % 24 == 0, x, np.nan), 2)
        X[f"volatilità costante al {o:.0%}"] = pd.Series(X[f"volatilità costante al {o:.0%}"]).ffill().to_numpy(np.float32)
    yield "griglie e volatilità costante", list(X), np.column_stack(list(X.values())), "1h"
    X = {}
    nomi, S = list(N), np.column_stack(list(N.values())).astype(np.float32)
    for passo in ("1h", "4h", "1d"):
        m = S[:, [i for i, k in enumerate(nomi) if k.endswith(passo) and "RSI" not in k and "Bollinger" not in k]].mean(1)
        for q in (0.0, 0.5, 0.99):
            X[f"voto dei segnali di tendenza a {passo}, oltre {q:.0%}"] = P.zona(m, q, -q)
    m = S[:, [i for i, k in enumerate(nomi) if "RSI" not in k and "Bollinger" not in k]].mean(1)
    for q in (0.0, 0.3, 0.6, 0.9):
        X[f"voto di tutte le tendenze, oltre {q:.0%}"] = P.zona(m, q, -q)
    yield "voti", list(X), np.column_stack(list(X.values())), "1h"
