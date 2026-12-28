"""Backtest V7, E: un solo simulatore di percorsi per tocchi, gare, direzione e intervalli.

La volatilità di domani: h' = (1 - f) L + a x + (f - a) h, con x la misura di oggi (riscalata sul livello medio L delle ultime 200 candele).
Ogni giorno simulato usa la forma (massimo, minimo, chiusura) di un giorno vero del passato, divisa per la volatilità prevista allora.
"""

from __future__ import annotations

import comune as C  # noqa: F401  (percorsi)
import numpy as np
import pandas as pd

LUNGO = 200
A = np.round(np.arange(0.02, 0.401, 0.02), 2)
F = 1 - np.geomspace(0.3, 0.005, 15)
GRIGLIA_A, GRIGLIA_F = (x.ravel() for x in np.meshgrid(A, F, indexing="ij"))
RISTIMA = 91
MISURE = ("chiusura", "escursione", "orario")
SPINTE = ("nessuna", "storica", "ciclo", "power law", "media")
GENESI = pd.Timestamp("2009-01-03", tz="UTC")
ANNI4, LARGHEZZA = 1461, 45                                      # il ciclo in giorni; quanto si guarda attorno alla stessa fase


def misura(d: pd.DataFrame, quale: str, ore: pd.DataFrame | None = None) -> np.ndarray:
    """Varianza osservata in ogni giornata, con tre strumenti sempre più fini."""
    if quale == "chiusura":
        return (np.log(d["close"]).diff() ** 2).to_numpy()
    if quale == "escursione":
        return (np.log(d["high"] / d["low"]) ** 2 / (4 * np.log(2))).to_numpy()
    r2 = np.log(ore["close"]).diff() ** 2
    x = r2.groupby(ore.index.ceil("D")).agg(["sum", "size"])
    return x["sum"].where(x["size"] == 24).reindex(d.index).to_numpy()


def spinta_ciclo(fase: np.ndarray, r: np.ndarray, h: np.ndarray, futuri: np.ndarray, storica: float) -> np.ndarray:
    """Metà spinta storica e metà quella dei giorni passati nella stessa fase del ciclo di 4 anni (peso gaussiano di 45 giorni). `fase` e `futuri`: giorni dalla nascita di Bitcoin."""
    out = np.full(len(futuri), storica)
    if len(r) > 200:
        v = (fase[None, :] - futuri[:, None] + ANNI4 / 2) % ANNI4 - ANNI4 / 2
        w = np.exp(-0.5 * (v / LARGHEZZA) ** 2)
        peso = w @ h
        ok = peso > 1e-3 * h.mean()
        out[ok] = (w @ r)[ok] / peso[ok]
    return (storica + out) / 2


class Stato:
    """Tutto quello che si sa a ogni chiusura: volatilità prevista, livello medio, forme dei giorni passati, spinte."""

    def __init__(self, d: pd.DataFrame, quale: str, ore: pd.DataFrame | None = None):
        c, self.t = np.log(d["close"].to_numpy(float)), d.index
        n, p = len(c), np.r_[np.nan, c[:-1]]
        self.r, r2 = c - p, pd.Series((c - p) ** 2)
        M = pd.Series(misura(d, quale, ore)).ffill(limit=2)
        self.L = r2.rolling(LUNGO).mean().to_numpy()
        self.x = (M * self.L / M.rolling(LUNGO).mean()).to_numpy()
        self.forma = np.column_stack([np.log(d["high"].to_numpy(float)) - p, np.log(d["low"].to_numpy(float)) - p, self.r])
        self.i0 = int(np.flatnonzero(np.isfinite(self.L) & np.isfinite(self.x))[0])
        h = np.full((n + 1, len(GRIGLIA_A)), np.nan)
        h[self.i0 + 1] = self.L[self.i0]
        for i in range(self.i0 + 1, n):
            h[i + 1] = (1 - GRIGLIA_F) * self.L[i] + GRIGLIA_A * self.x[i] + (GRIGLIA_F - GRIGLIA_A) * h[i]
        self.h, self.inizio = h, self.i0 + 31                    # un mese perché il filtro dimentichi la partenza
        q = np.zeros((n, len(GRIGLIA_A)))
        q[self.inizio:] = np.log(h[self.inizio:n]) + r2.to_numpy()[self.inizio:, None] / h[self.inizio:n]
        self.perdita = q.cumsum(0)
        self.pl = self._power_law(c)

    def _power_law(self, c: np.ndarray) -> np.ndarray:
        """Distanza (log) dalla retta log-log su prezzo ed età di Bitcoin, stimata ogni giorno sul solo passato."""
        x = np.log((self.t - GENESI).days.to_numpy(float))
        k = np.arange(1, len(c) + 1)
        sx, sy, sxx, sxy = x.cumsum(), c.cumsum(), (x * x).cumsum(), (x * c).cumsum()
        with np.errstate(divide="ignore", invalid="ignore"):
            b = (k * sxy - sx * sy) / (k * sxx - sx ** 2)
        return np.where(k > 200, c - (sy - b * sx) / k - b * x, np.nan)

    def scelta(self, i: int) -> int:
        """Parametri che finora hanno descritto meglio la volatilità (quasi-verosimiglianza), rivisti ogni 91 giorni."""
        k = self.inizio + (i - self.inizio) // RISTIMA * RISTIMA
        return int(self.perdita[max(k, self.inizio + 60)].argmin())

    def passato(self, i: int) -> dict:
        """Stato alla chiusura i: usa solo le righe fino a i."""
        g = self.scelta(i)
        s = slice(self.inizio, i + 1)
        h = self.h[s, g]
        Z = self.forma[s] / np.sqrt(h)[:, None]
        m = self.x[s] / h
        return {"h": self.h[i + 1, g], "L": self.L[i], "a": GRIGLIA_A[g], "f": GRIGLIA_F[g], "Z": Z - Z[:, 2].mean(), "m": m / m.mean(), "g": g}

    def spinte(self, i: int, giorni: int, g: int) -> dict[str, np.ndarray]:
        """Salita attesa per unità di varianza, per ognuno dei prossimi `giorni`."""
        s = np.arange(self.inizio, i + 1)
        r, h, u = self.r[s], self.h[s, g], np.ones(giorni)
        storica = r.sum() / h.sum()
        vecchi = s <= i - 365                                   # lo stesso anno non è un ciclo passato
        fase = (self.t[s] - GENESI).days.to_numpy()
        oggi = (self.t[i] - GENESI).days
        nodi = np.unique(np.r_[np.arange(0, giorni, 10), giorni - 1])
        ciclo = np.interp(np.arange(giorni), nodi, spinta_ciclo(fase[vecchi], r[vecchi], h[vecchi], oggi + 1 + nodi, storica))
        x = self.pl[s - 1]
        q = np.isfinite(x)
        N = np.array([[h[q].sum(), (h[q] * x[q]).sum()], [(h[q] * x[q]).sum(), (h[q] * x[q] ** 2).sum()]])
        b = np.linalg.solve(N, [r[q].sum(), (r[q] * x[q]).sum()])
        pl = (storica + b[0] + b[1] * self.pl[i]) / 2
        return {"nessuna": 0 * u, "storica": storica * u, "ciclo": ciclo, "power law": pl * u, "media": (storica + ciclo + pl) / 3}


def percorsi(p: dict, giorni: int, quanti: int, g: np.random.Generator, scala: float = 1.0) -> tuple[np.ndarray, ...]:
    """Varianza, massimo, minimo e rendimento di ogni giorno simulato (giorni x percorsi), senza spinta."""
    k = g.integers(0, len(p["Z"]), (giorni, quanti))
    h, m = np.empty((giorni, quanti)), p["m"][k]
    h[0] = p["h"] * scala
    for i in range(1, giorni):
        h[i] = (1 - p["f"]) * p["L"] * scala + (p["a"] * m[i - 1] + p["f"] - p["a"]) * h[i - 1]
    s, Z = np.sqrt(h), p["Z"]
    return h, s * Z[k, 0], s * Z[k, 1], s * Z[k, 2]


def con_spinta(x: tuple[np.ndarray, ...], theta: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Logaritmo di chiusura, massimo, minimo e prezzo di partenza di ogni giorno, rispetto all'inizio."""
    h, su, giu, r = x
    q = theta[:, None] * h
    r = r + q
    c = r.cumsum(0)
    prima = c - r
    return c, prima + np.maximum(su + q, np.maximum(r, 0)), prima + np.minimum(giu + q, np.minimum(r, 0)), prima


def tocchi(alto: np.ndarray, basso: np.ndarray, distanze, orizzonti) -> np.ndarray:
    """P(tocco) per orizzonte x distanza (frazione con segno rispetto alla partenza)."""
    M, m = np.maximum.accumulate(alto, 0), np.minimum.accumulate(basso, 0)
    return np.array([[(M[h - 1] >= np.log1p(x)).mean() if x > 0 else (m[h - 1] <= np.log1p(x)).mean() for x in distanze] for h in orizzonti])


def primo(q: np.ndarray) -> np.ndarray:
    """Primo giorno in cui succede; se non succede mai, il numero di giorni."""
    return np.where(q.any(0), q.argmax(0), len(q))


def gara(alto: np.ndarray, basso: np.ndarray, prima: np.ndarray, giu: float, su: float) -> np.ndarray:
    """P(prima sopra), P(prima sotto), P(nessuno). Tutti e due nello stesso giorno: quello più vicino alla partenza di quel giorno."""
    a, b, n = np.log1p(giu), np.log1p(su), len(alto)
    s, z = primo(alto >= b), primo(basso <= a)
    pari = (s == z) & (s < n)
    via = prima[np.minimum(s, n - 1), np.arange(alto.shape[1])]
    sopra = np.where(pari, b - via < via - a, s < z)
    return np.array([sopra.mean(), ((z < n) & ~sopra).mean(), ((s == n) & (z == n)).mean()])
