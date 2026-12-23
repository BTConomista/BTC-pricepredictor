"""Statistica comune: bootstrap stazionario, Holm, test SPA di Hansen, sottoperiodi, finestre non sovrapposte."""

from __future__ import annotations

import numpy as np
import pandas as pd

REPLICHE, SEME = 10_000, 20261223
BLOCCHI = (7, 14, 30, 60, 90)          # lunghezze medie in giorni riportate come sensibilità
VALUTAZIONE = pd.Timestamp("2017-01-01", tz="UTC")
PERIODI = {"2017-19": ("2017-01-01", "2020-01-01"), "2020-22": ("2020-01-01", "2023-01-01"),
           "2023-25": ("2023-01-01", "2025-12-09")}


def blocco(h: int) -> int:
    """Lunghezza media principale: almeno due orizzonti e mai sotto 14 giorni."""
    return max(14, 2 * h)


def medie_bootstrap(D, media: float, B: int = REPLICHE, seme: int = SEME) -> np.ndarray:
    """Medie di B ricampionamenti stazionari (Politis e Romano) di D (n x K): blocchi comuni a tutte le colonne."""
    D = np.asarray(D, float)
    D = D[:, None] if D.ndim == 1 else D
    if not np.isfinite(D).all():
        raise ValueError("Valori mancanti: allineare le date prima del bootstrap.")
    n, K = D.shape
    g = np.random.default_rng(seme)
    cs = np.vstack([np.zeros(K), np.cumsum(np.vstack([D, D]), axis=0)])     # serie resa circolare
    m, out = int(1.4 * n / media) + 60, []
    for k in range(0, B, 500):
        b = min(500, B - k)
        L = np.minimum(g.geometric(1 / media, (b, m)), n)
        c = L.cumsum(1)
        while (c[:, -1] < n).any():
            L = np.hstack([L, np.minimum(g.geometric(1 / media, (b, m)), n)])
            c = L.cumsum(1)
        L = np.clip(n - (c - L), 0, L)          # l'ultimo blocco si ferma a n osservazioni
        s = g.integers(0, n, L.shape)
        out.append((cs[s + L] - cs[s]).sum(1) / n)
    return np.vstack(out)


def confronto(D: pd.DataFrame, media: float, B: int = REPLICHE, due_code: bool = False) -> pd.DataFrame:
    """D = loss benchmark - loss modello (positivo: il modello è migliore). Media, IC 95% e p."""
    M, m = medie_bootstrap(D, media, B), D.to_numpy(float).mean(0)
    c = M - m
    p = (1 + ((np.abs(c) >= np.abs(m)) if due_code else (c >= m)).sum(0)) / (B + 1)
    lo, hi = np.quantile(M, [0.025, 0.975], axis=0)
    return pd.DataFrame({"diff": m, "ic_basso": lo, "ic_alto": hi, "p": p}, index=D.columns)


def holm(p) -> np.ndarray:
    p = np.asarray(p, float)
    o, n = np.argsort(p), len(p)
    q = np.maximum.accumulate(p[o] * (n - np.arange(n)))
    out = np.empty(n)
    out[o] = np.minimum(q, 1)
    return out


def spa(D, media: float, B: int = REPLICHE, seme: int = SEME) -> float:
    """Hansen (2005), versione 'consistent'. H0: nessun candidato batte il benchmark."""
    D = np.asarray(D, float)
    n, m = len(D), D.mean(0)
    M = medie_bootstrap(D, media, B, seme)
    w = np.sqrt(n) * M.std(0)
    w = np.where(w > 0, w, np.inf)
    z = np.sqrt(n) * m / w
    T = max(0.0, z.max())
    centro = np.where(z >= -np.sqrt(2 * np.log(np.log(n))), m, 0.0)
    Z = np.maximum((np.sqrt(n) * (M - centro) / w).max(1), 0)
    return float((1 + (Z >= T).sum()) / (B + 1)) if T > 0 else 1.0


def per_periodo(x: pd.DataFrame | pd.Series) -> pd.DataFrame:
    return pd.DataFrame({k: x[(x.index >= pd.Timestamp(a, tz="UTC")) & (x.index < pd.Timestamp(b, tz="UTC"))].mean()
                         for k, (a, b) in PERIODI.items()})


def non_sovrapposte(x: pd.DataFrame, h: int) -> pd.DataFrame:
    """Media su una finestra ogni h giorni, per ognuna delle h partenze possibili: minima, massima, quota > 0."""
    m = np.array([x.to_numpy(float)[k::h].mean(0) for k in range(h)])
    return pd.DataFrame({"nonsovr_min": m.min(0), "nonsovr_max": m.max(0), "nonsovr_quota_pos": (m > 0).mean(0)}, index=x.columns)


def tabella(D: pd.DataFrame, h: int, B: int = REPLICHE) -> pd.DataFrame:
    """Confronto completo di un orizzonte: IC, p, sottoperiodi, finestre non sovrapposte, sensibilità ai blocchi."""
    t = confronto(D, blocco(h), B).join(per_periodo(D).add_prefix("diff_")).join(non_sovrapposte(D, h))
    for b in BLOCCHI:
        if b >= h:
            t[f"p_blocco{b}"] = confronto(D, b, B)["p"]
    return t.assign(n=len(D), dal=D.index[0].date().isoformat(), al=D.index[-1].date().isoformat())


def promosso(t: pd.DataFrame) -> pd.Series:
    """Regola fissata nel protocollo: p di Holm sotto 0,05, segno positivo in tutti i sottoperiodi
    e nella maggioranza (>= 90%) delle partenze non sovrapposte."""
    per = [f"diff_{k}" for k in PERIODI]
    return (t["p_holm"] < 0.05) & (t["diff"] > 0) & (t[per] > 0).all(axis=1) & (t["nonsovr_quota_pos"] >= 0.9)
