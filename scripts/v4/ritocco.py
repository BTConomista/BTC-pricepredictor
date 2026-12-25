"""Backtest V4, D: un livello toccato di recente si tocca più spesso degli altri? E com'è andata dopo crolli simili."""

from __future__ import annotations

import tocchi as T  # noqa: I001  (imposta i percorsi)
import numpy as np
import pandas as pd

import statistica as st

ORIZZONTI, DISTANZE, FINESTRA = (7, 14, 30, 60, 90), (-0.05, -0.10, -0.15, -0.20), 30


def differenza(e: np.ndarray, g: np.ndarray, media: float, B: int) -> tuple[float, float, float, float]:
    """Media di e nel gruppo g meno media negli altri: valore, IC 95%, p a due code."""
    o = e[g].mean() - e[~g].mean()
    M = st.medie_bootstrap(np.c_[e * g, g, e * ~g, ~g], media, B)
    with np.errstate(invalid="ignore", divide="ignore"):
        b = M[:, 0] / M[:, 1] - M[:, 2] / M[:, 3]
    b = b[np.isfinite(b)]
    return o, *np.quantile(b, [0.025, 0.975]), (1 + (np.abs(b - o) >= abs(o)).sum()) / (len(b) + 1)


def visitati(d: pd.DataFrame, metodo: dict[int, str], B: int = st.REPLICHE) -> pd.DataFrame:
    S, t, righe = T.scale(d), d.index, []
    basso = d["low"].rolling(FINESTRA).min().to_numpy()
    for h in ORIZZONTI:
        y, P = T.probabilita(d, h, S)
        for x in DISTANZE:
            j, p = T.DISTANZE.index(x), P[metodo[h]]
            v = (t >= T.VALUTAZIONE) & np.isfinite(y[:, j]) & np.isfinite(p[:, j]) & np.isfinite(basso)
            g, e = basso[v] <= d["close"].to_numpy()[v] * (1 + x), y[v, j] - p[v, j]
            o, lo, hi, pv = differenza(e, g, st.blocco(h), B)
            r = {"h": h, "distanza": x, "metodo": metodo[h], "giorni_visitati": int(g.sum()), "giorni_altri": int((~g).sum()), "tocco_visitati": y[v, j][g].mean(), "previsto_visitati": p[v, j][g].mean(),
                 "tocco_altri": y[v, j][~g].mean(), "previsto_altri": p[v, j][~g].mean(), "differenza": o, "ic_basso": lo, "ic_alto": hi, "p": pv}
            for n, (a, b) in st.PERIODI.items():
                w = (t[v] >= pd.Timestamp(a, tz="UTC")) & (t[v] < pd.Timestamp(b, tz="UTC"))
                r[f"diff_{n}"] = e[w & g].mean() - e[w & ~g].mean() if (w & g).any() and (w & ~g).any() else np.nan
            righe.append(r)
    r = pd.DataFrame(righe)
    r["p_holm"] = st.holm(r["p"])
    per = r[[f"diff_{n}" for n in st.PERIODI]]
    r["promosso"] = (r["p_holm"] < 0.05) & ((per > 0).all(axis=1) | (per < 0).all(axis=1))
    return r


def crolli(d: pd.DataFrame, distanza: float, soglia: float = 0.25, attesa: int = 19) -> pd.DataFrame:
    """Un episodio per riga. Partenza `attesa` giorni dopo il minimo; il livello sta a `distanza` da quella chiusura."""
    c, low, g = d["close"].to_numpy(), d["low"].to_numpy(), d.index - pd.Timedelta(days=1)
    prima = d["close"].rolling(7).max().shift(1).to_numpy()
    righe, ultimo = [], -10**9
    for i in np.flatnonzero(low <= (1 - soglia) * prima):
        if i - ultimo <= 60:
            continue
        ultimo = i
        m = i + int(np.argmin(low[i:i + 15]))
        k = m + attesa
        if k >= len(d):
            continue
        r = {"crollo": g[i].date().isoformat(), "minimo_il": g[m].date().isoformat(), "calo_pct": 100 * (low[m] / prima[i] - 1), "partenza": g[k].date().isoformat(), "rimbalzo_pct": 100 * (c[k] / low[m] - 1)}
        for h in ORIZZONTI:
            w = low[k + 1:k + h + 1]
            pieno = len(w) == h
            r |= {f"tocca_{h}": float(w.min() <= c[k] * (1 + distanza)) if pieno else np.nan, f"sotto_il_minimo_{h}": float(w.min() < low[m]) if pieno else np.nan,
                  f"rendimento_{h}_pct": 100 * (c[k + h] / c[k] - 1) if pieno else np.nan}
        righe.append(r)
    return pd.DataFrame(righe)
