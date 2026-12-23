"""Esperimento 2B: quale barriera viene toccata per prima entro h giorni?

Stati: 0 superiore prima, 1 inferiore prima, 2 nessuna, 3 ordine ambiguo (entrambe nella stessa candela
giornaliera). Barriere a distanza fissa in unità della volatilità EWMA nota a t, oppure sul supporto e
sulla resistenza swing più vicini. Una finestra senza tutte le h candele è censurata, qualunque sia l'esito.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import backtest_signals as S
import statistica as st
import volatilita as V

COPPIE = ((1.0, 1.0), (1.0, 2.0), (2.0, 1.0))      # (sopra, sotto) in deviazioni standard dell'orizzonte
STATI = ("sopra", "sotto", "nessuna", "ambigua")
CANDIDATI = ("RW", "TREND")
PESO = 50                                          # osservazioni fittizie che tirano TREND verso FREQ
LIV_MIN, LIV_MAX, LIV_GIORNI, SWING = 0.25, 3.0, 90, 5


def percorsi(d: pd.DataFrame, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Massimo e minimo cumulati di log(prezzo / C_t) nelle h candele dopo t. NaN se la finestra è incompleta."""
    lc, H, L = (np.log(d[k].to_numpy()) for k in ("close", "high", "low"))
    n = len(d)
    up, dn = np.full((n, h), np.nan), np.full((n, h), np.nan)
    for j in range(1, h + 1):
        up[:n - j, j - 1] = H[j:] - lc[:n - j]
        dn[:n - j, j - 1] = L[j:] - lc[:n - j]
    up[n - h:], dn[n - h:] = np.nan, np.nan
    return np.maximum.accumulate(up, axis=1), np.minimum.accumulate(dn, axis=1)


def stato(up, dn, a, b) -> np.ndarray:
    """Primo tocco di +a o -b (vettori o scalari). -1 = finestra censurata."""
    A, B_ = up >= np.reshape(a, (-1, 1)), dn <= -np.reshape(b, (-1, 1))
    h = up.shape[1]
    ia, ib = np.where(A.any(1), A.argmax(1), h), np.where(B_.any(1), B_.argmax(1), h)
    s = np.select([ia < ib, ib < ia, ia == h], [0, 1, 2], 3)
    return np.where(np.isfinite(up[:, -1]), s, -1)


def prob_rw(a, b, serie: int = 200) -> np.ndarray:
    """Moto browniano senza deriva, varianza 1 sull'orizzonte: P(+a prima), P(-b prima), P(nessuna). Forma chiusa."""
    a, b = np.atleast_1d(np.asarray(a, float)), np.atleast_1d(np.asarray(b, float))
    L = (a + b)[:, None]
    k = np.arange(1, serie + 1)
    e = np.exp(-(k * np.pi / L) ** 2 / 2) * np.sin(k * np.pi * b[:, None] / L) / k
    su = b / (a + b) + 2 / np.pi * (e * (-1.0) ** k).sum(1)
    giu = a / (a + b) - 2 / np.pi * e.sum(1)
    p = np.clip(np.c_[su, giu, 1 - su - giu], 0, 1)
    return p / p.sum(1, keepdims=True)


def _freq(cont):
    return cont / cont.sum(-1, keepdims=True)


def probabilita(s: np.ndarray, trend: np.ndarray, a: float, b: float, h: int) -> dict[str, np.ndarray]:
    """Probabilità delle tre classi osservabili note a t, con soli esiti maturati (partenza + h <= t)."""
    n = len(s)
    y = np.array([s == k for k in range(3)], float).T
    cum = np.vstack([np.zeros(3), y.cumsum(0)])
    m = np.maximum(np.arange(n) - h + 1, 0)            # numero di partenze maturate alla data i
    with np.errstate(invalid="ignore", divide="ignore"):
        F = _freq(cum[m])
        T = np.full((n, 3), np.nan)
        for g in (0.0, 1.0):
            c = np.vstack([np.zeros(3), (y * (trend == g)[:, None]).cumsum(0)])[m]
            w = trend == g
            T[w] = ((c + PESO * F) / (c.sum(1, keepdims=True) + PESO))[w]
    return {"FREQ": F, "RW": np.repeat(prob_rw(a, b), n, axis=0), "TREND": T, "_maturate": cum[m].sum(1)}


def brier(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    return ((p - np.eye(3)[y]) ** 2).sum(1)


def tavola(d: pd.DataFrame, h: int) -> tuple[pd.DataFrame, pd.Series]:
    """Dati comuni: partenze dal 2014 con volatilità EWMA e trend (SMA200) noti a t."""
    r2 = np.log(d["close"]).diff() ** 2
    s = np.sqrt(V.ewma(r2) * h / 365)
    sma = S.sma(d["close"], 200)
    tr = (d["close"] > sma).astype(float).where(sma.notna())
    return pd.DataFrame({"s": s, "trend": tr})[d.index >= V.ADDESTRA_DA], s


def previsioni(d: pd.DataFrame) -> dict[tuple, pd.DataFrame]:
    """Per (h, sopra, sotto): stato realizzato e probabilità di ogni modello, a ogni data."""
    out = {}
    sel = d.index >= V.ADDESTRA_DA
    for h in V.ORIZZONTI:
        up, dn = (x[sel] for x in percorsi(d, h))
        x, _ = tavola(d, h)
        for a, b in COPPIE:
            s = stato(up / x["s"].to_numpy()[:, None], dn / x["s"].to_numpy()[:, None], a, b)
            p = probabilita(s, x["trend"].to_numpy(), a, b, h)
            f = pd.DataFrame({"stato": s}, index=x.index)
            for m in ("FREQ", *CANDIDATI):
                f[[f"{m}_{k}" for k in STATI[:3]]] = p[m]
            out[(h, a, b)] = f[f.index >= st.VALUTAZIONE]
    return out


def blocco_eventi(h: int) -> float:
    """14 giorni o due orizzonti, espressi in numero di finestre non sovrapposte (minimo 2)."""
    return max(2, st.blocco(h) / h)


def _colonne(f, m):
    return f[[f"{m}_{k}" for k in STATI[:3]]].to_numpy()


def valuta(prev: dict[tuple, pd.DataFrame], B: int = st.REPLICHE) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Principale: una finestra ogni h giorni, senza sovrapposizioni. Famiglia: 2 candidati x 9 configurazioni."""
    met, conf, cal = [], [], []
    for (h, a, b), f in prev.items():
        base = {"h": h, "sopra": a, "sotto": b}
        e = f.iloc[::h]
        cens, amb = int((e["stato"] < 0).sum()), int((e["stato"] == 3).sum())
        g = e[e["stato"].between(0, 2)]
        y = g["stato"].to_numpy()
        L = pd.DataFrame({m: brier(_colonne(g, m), y) for m in ("FREQ", *CANDIDATI)}, index=g.index)
        for m in L:
            r = {**base, "modello": m, "finestre": len(e), "censurate": cens, "ambigue": amb, "n": len(g), "brier": L[m].mean()}
            for k, nome in enumerate(STATI[:3]):
                r |= {f"prev_{nome}": _colonne(g, m)[:, k].mean(), f"reale_{nome}": (y == k).mean()}
            for nome, k in (("ambigue_sopra", 0), ("ambigue_sotto", 1)):       # sensibilità, non dati osservati
                z = e[e["stato"] >= 0]
                r[f"brier_{nome}"] = brier(_colonne(z, m), z["stato"].replace(3, k).to_numpy()).mean()
            met.append(r)
            for k, nome in enumerate(STATI[:3]):
                p = _colonne(g, m)[:, k]
                cal.append(pd.DataFrame({**base, "modello": m, "classe": nome, "p": p, "y": (y == k).astype(float)}))
        D = pd.DataFrame({m: L["FREQ"] - L[m] for m in CANDIDATI})
        c = st.confronto(D, blocco_eventi(h), B).join(st.per_periodo(D).add_prefix("diff_"))
        tutte = f[f["stato"].between(0, 2)]
        DD = pd.DataFrame({m: brier(_colonne(tutte, "FREQ"), tutte["stato"].to_numpy()) - brier(_colonne(tutte, m), tutte["stato"].to_numpy())
                           for m in CANDIDATI}, index=tutte.index)
        # partenze alternative: ogni h giorni di calendario a partire da k
        off = np.array([[DD[m].reindex(f.index[k::h]).mean() for m in CANDIDATI] for k in range(h)])
        c["nonsovr_min"], c["nonsovr_max"], c["nonsovr_quota_pos"] = off.min(0), off.max(0), (off > 0).mean(0)
        conf.append(c.rename_axis("modello").reset_index().assign(**base, n=len(g), benchmark="FREQ"))
    conf = pd.concat(conf, ignore_index=True)
    conf["p_holm"] = st.holm(conf["p"])
    conf["promosso"] = st.promosso(conf)
    return pd.DataFrame(met), conf, calibrazione(pd.concat(cal, ignore_index=True))


def calibrazione(c: pd.DataFrame) -> pd.DataFrame:
    c = c.assign(fascia=pd.cut(c["p"], np.arange(0, 1.01, 0.1), include_lowest=True, labels=False))
    return c.groupby(["h", "modello", "fascia"]).agg(p_media=("p", "mean"), freq=("y", "mean"), n=("y", "size")).reset_index()


# ------------------------------------------------------------------ supporti e resistenze
def livelli(d: pd.DataFrame) -> pd.DataFrame:
    """Distanza logaritmica dalla resistenza e dal supporto swing più vicini (ultimi 90 giorni), noti a t."""
    hi, lo = (np.log(x.to_numpy()) for x in S.swings(d, SWING))
    c = np.log(d["close"].to_numpy())
    out = np.full((len(d), 2), np.nan)
    for i in range(LIV_GIORNI, len(d)):
        w = np.r_[hi[i - LIV_GIORNI + 1:i + 1], lo[i - LIV_GIORNI + 1:i + 1]]
        w = w[np.isfinite(w)]
        up, dn = w[w > c[i]], w[w < c[i]]
        if len(up) and len(dn):
            out[i] = up.min() - c[i], c[i] - dn.max()
    return pd.DataFrame(out, index=d.index, columns=["a", "b"])


def supporti_resistenze(d: pd.DataFrame, orizzonti=(7, 30)) -> pd.DataFrame:
    """Stato realizzato sui livelli veri contro la frequenza storica di barriere QUALSIASI alle stesse distanze."""
    sel = d.index >= V.ADDESTRA_DA
    lv = livelli(d)[sel]
    righe = []
    for h in orizzonti:
        up, dn = (x[sel] for x in percorsi(d, h))
        x, _ = tavola(d, h)
        s = x["s"].to_numpy()
        U, W = up / s[:, None], dn / s[:, None]
        a, b = lv["a"].to_numpy() / s, lv["b"].to_numpy() / s
        ok = (np.minimum(a, b) >= LIV_MIN) & (np.maximum(a, b) <= LIV_MAX)
        z = stato(U, W, np.where(ok, a, 1e9), np.where(ok, b, 1e9))
        i0 = int((x.index < st.VALUTAZIONE).sum())
        for i in range(i0, len(x), h):
            r = {"t": x.index[i], "h": h, "a": a[i], "b": b[i], "stato": z[i] if ok[i] else -2}
            if ok[i] and z[i] >= 0:
                m = i - h + 1
                q = stato(U[:m], W[:m], np.full(m, a[i]), np.full(m, b[i]))
                q = np.bincount(q[(q >= 0) & (q < 3)], minlength=3)
                r |= dict(zip(("p_sopra", "p_sotto", "p_nessuna"), q / q.sum()))
                r |= dict(zip(("rw_sopra", "rw_sotto", "rw_nessuna"), prob_rw(a[i], b[i])[0]))
            righe.append(r)
    return pd.DataFrame(righe).set_index("t")


def valuta_livelli(e: pd.DataFrame, B: int = st.REPLICHE) -> pd.DataFrame:
    """Due code. diff = frequenza reale del tocco sul livello meno quella attesa per distanza. Famiglia: 2 lati x 2 orizzonti."""
    out = []
    for h, g in e.groupby("h"):
        k = g[g["stato"].between(0, 2)]
        y = k["stato"].to_numpy()
        D = pd.DataFrame({"resistenza": (y == 0) - k["p_sopra"], "supporto": (y == 1) - k["p_sotto"]})
        t = st.confronto(D, blocco_eventi(h), B, due_code=True).join(st.per_periodo(D).add_prefix("diff_"))
        t["reale"], t["attesa"] = [(y == 0).mean(), (y == 1).mean()], [k["p_sopra"].mean(), k["p_sotto"].mean()]
        gen, rw = (brier(k[[f"{c}_{n}" for n in STATI[:3]]].to_numpy(), y).mean() for c in ("p", "rw"))
        out.append(t.rename_axis("lato").reset_index().assign(h=h, n=len(k), finestre=len(g), senza_livelli=int((g["stato"] == -2).sum()),
                                                              censurate=int((g["stato"] == -1).sum()), ambigue=int((g["stato"] == 3).sum()),
                                                              brier_frequenze=gen, brier_rw=rw))
    t = pd.concat(out, ignore_index=True)
    t["p_holm"] = st.holm(t["p"])
    return t
