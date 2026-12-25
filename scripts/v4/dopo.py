"""Backtest V4: controlli aggiunti dopo i risultati, etichettati così nel rapporto. Solo prezzi fino al 07/12/2025."""

from __future__ import annotations

import tocchi as T  # noqa: I001  (imposta i percorsi)
import numpy as np
import pandas as pd

import quattro as Q
import verifiche as W
import volatilita as V

ORIZZONTI, VICINO = (1, 3, 7, 14, 30, 60, 90), 0.04


def una_distanza(d: pd.DataFrame, h: int, S: dict, x: float) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Come tocchi.probabilita, per un solo livello scelto liberamente."""
    prima = T.DISTANZE
    try:
        T.DISTANZE = (x,)
        y, P = T.probabilita(d, h, S)
    finally:
        T.DISTANZE = prima
    return y[:, 0], {m: p[:, 0] for m, p in P.items()}


def simili(d: pd.DataFrame, metodo: dict[int, str], x: float, dichiarate: dict[int, float]) -> pd.DataFrame:
    """La stima per il livello a distanza x è giusta nei giorni simili a oggi, e quando ha detto circa lo stesso numero?"""
    S, t, righe = T.scale(d), d.index, []
    vol, dd = np.sqrt(V.ewma(np.log(d["close"]).diff() ** 2)).to_numpy(), Q.zone(d)["dd"].to_numpy()
    for h in ORIZZONTI:
        y, P = una_distanza(d, h, S, x)
        p = P[metodo[h]]
        v = (t >= T.VALUTAZIONE) & np.isfinite(y) & np.isfinite(p)
        alta, basso = (vol >= 0.60) & (vol <= 1.00), dd < -0.50
        for nome, w in (("tutti i giorni", v), ("volatilità tra 60 e 100%", v & alta), ("oltre 50% sotto il massimo storico", v & basso), ("entrambe", v & alta & basso),
                        ("stima entro 4 punti da quella di oggi", v & (np.abs(p - dichiarate[h]) < VICINO))):
            n, u = 0, -h
            for i in np.flatnonzero(w):
                if i - u >= h:
                    n, u = n + 1, i
            righe.append({"h": h, "metodo": metodo[h], "giorni_scelti": nome, "stima_di_oggi": dichiarate[h], "previsto": p[w].mean() if w.any() else np.nan, "vero": y[w].mean() if w.any() else np.nan, "giorni": int(w.sum()), "finestre_indipendenti": n})
    return pd.DataFrame(righe)


def minimi(d: pd.DataFrame, rapporto: float, attesa: int = 19, soglia: float = 0.75) -> pd.DataFrame:
    """Dopo i minimi dei cicli chiusi (crollo oltre `soglia`, definizione di V3): il prezzo è tornato a `rapporto` volte il minimo?

    Un minimo di ciclo si riconosce solo a cose fatte: chi viveva quei giorni non sapeva di averlo già visto."""
    c, low, high, g, righe = d["close"].to_numpy(), d["low"].to_numpy(), d["high"].to_numpy(), d.index - pd.Timedelta(days=1), []
    for a, b, *_ in W.crolli(np.log(c), soglia)[0]:
        if g[a] < pd.Timestamp("2013-06-01", tz="UTC"):
            continue
        a, b = a - 5 + int(np.argmax(high[a - 5:a + 6])), b - 5 + int(np.argmin(low[b - 5:b + 6]))
        k = b + attesa
        if k + 365 >= len(d):
            continue
        L, dopo = low[b] * rapporto, low[k + 1:k + 366]
        q = np.flatnonzero(dopo <= L)
        righe.append({"massimo_il": g[a].date().isoformat(), "massimo_usd": high[a], "minimo_il": g[b].date().isoformat(), "minimo_usd": low[b], "giorni_dal_massimo": b - a, "calo_pct": 100 * (low[b] / high[a] - 1), "rimbalzo_dopo_19_giorni_pct": 100 * (c[k] / low[b] - 1),
                      "livello_equivalente_usd": L, "toccato_dopo_giorni": q[0] + 1 if len(q) else np.nan, "giorni_sotto_nei_90_dopo": int((dopo[:90] <= L).sum())})
    return pd.DataFrame(righe)
