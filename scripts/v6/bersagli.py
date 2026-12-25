"""Backtest V6: che cosa si prova a prevedere, nel mercato vero (colonna 0) e in quelli finti (le altre).

Domanda principale: quale livello arriva prima? Poi la direzione, e la correzione della probabilità ufficiale di toccare un livello.
"""

from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI.parent / "v5"), str(QUI.parent / "v4"), str(QUI.parent / "v3"), str(QUI.parent / "v2"), str(QUI.parent)]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import finti as F  # noqa: E402
import tocchi as T  # noqa: E402

FINTI = 207                                                                    # con quello vero fanno 208: il p più piccolo possibile è 1/208
# distanze dalla chiusura del 24/12/2026 (49.186,63 $): 45.000, 40.000, 55.000, 60.000
GARE = {"45k o 55k": (-0.0851, 0.1182), "40k o 55k": (-0.1868, 0.1182), "45k o 60k": (-0.0851, 0.2198), "40k o 60k": (-0.1868, 0.2198)}
TEMPO = 90                                                                     # giorni di tempo per arrivare a uno dei due livelli
ORIZZONTI = (7, 14, 30, 60, 90)
TOCCO, LIVELLI = (7, 30, 90), (-0.10, 0.10, -0.20, 0.20)
DA = "2012-01-01"
ARENE = {"dal 2014": ("2014-01-01", "2013-04-01"), "dal 2017": ("2017-01-01", "2015-01-01"), "dal 2021": ("2021-01-01", "2019-10-01")}      # inizio della valutazione, inizio della pista


def riga(t: pd.DatetimeIndex, giorno: str) -> int:
    return int(t.searchsorted(pd.Timestamp(giorno, tz="UTC")))


def tagli(t: pd.DatetimeIndex) -> list[int]:
    """Tratti dentro cui si rimescolano i rendimenti: ognuno sale in tutto quanto quello vero."""
    return [riga(t, DA), *(riga(t, a) for a, _ in ARENE.values()), len(t) - 1]


def mondi(d: pd.DataFrame, quanti: int = FINTI, seme: int = F.SEME, media: int = F.BLOCCO) -> dict[str, np.ndarray]:
    """Logaritmo di apertura, massimo, minimo e chiusura: giorni x (1 + quanti). Gli stessi mercati di finti.candele, tutti insieme."""
    x = np.log(d[["open", "high", "low", "close"]].to_numpy(float))
    g, r = tagli(d.index), np.diff(x[:, 3])
    K = F.indici(len(d), g, quanti, seme, media)
    s = F.spinta(r, K, g)
    c = x[0, 3] + np.vstack([np.zeros(quanti), (r[K] + s).cumsum(0)])
    out = {"close": np.column_stack([x[:, 3], c])}
    for j, k in enumerate(("open", "high", "low")):
        f = (x[1:, j] - x[:-1, 3])[K] + s + c[:-1]
        out[k] = np.column_stack([x[:, j], np.vstack([np.full(quanti, x[0, j]), f])])
    return out


def gara_proxy_legacy(m: dict[str, np.ndarray], giu: float, su: float, giorni: int = TEMPO) -> tuple[np.ndarray, np.ndarray]:
    """PROXY STORICA NON VALIDA PER FIRST PASSAGE. 1 se il livello sopra arriva prima di quello sotto. Tutti e due nello stesso giorno: quello più vicino all'apertura. Nessuno dei due in tempo: il più vicino alla fine.
    Ritorna anche quanti giorni ci vogliono (0 = nessuno dei due). Le ultime `giorni` righe, senza esito, valgono 0."""
    c, n = m["close"], len(m["close"])
    a, b = np.log1p(giu), np.log1p(su)
    y, quando = np.zeros(c.shape, np.float32), np.zeros(c.shape, np.int16)
    for k in range(1, giorni + 1):
        base = c[:n - giorni]
        s = slice(k, n - giorni + k)
        alto, basso, libero = m["high"][s] - base >= b - 1e-12, m["low"][s] - base <= a + 1e-12, quando[:n - giorni] == 0
        o = m["open"][s] - base
        prima_su = alto & (~basso | (b - o < o - a))
        ora = libero & (alto | basso)
        y[:n - giorni][ora] = prima_su[ora]
        quando[:n - giorni][ora] = k
    fine = c[giorni:] - c[:n - giorni] > (a + b) / 2
    resta = quando[:n - giorni] == 0
    y[:n - giorni][resta] = fine[resta]
    return y, quando


def direzione(m: dict[str, np.ndarray], h: int) -> np.ndarray:
    """1 se tra h giorni il prezzo è più alto."""
    c = m["close"]
    y = np.zeros(c.shape, np.float32)
    y[:-h] = c[h:] > c[:-h]
    return y


def _errori(arg) -> np.ndarray:
    """Tocco avvenuto (0/1) meno probabilità ufficiale di V4: giorni x (orizzonti x livelli)."""
    x, indice, metodo = arg
    d = pd.DataFrame(np.exp(x), indice, ["open", "high", "low", "close"])
    S, out, j = T.scale(d), [], [T.DISTANZE.index(v) for v in LIVELLI]
    for h in TOCCO:
        y, p = T.probabilita(d, h, S)
        out.append(y[:, j] - p[metodo[h]][:, j])
    return np.stack(out, 1).astype(np.float32)


def tocchi(m: dict[str, np.ndarray], indice: pd.DatetimeIndex, processi: int = 4) -> np.ndarray:
    """Errori della probabilità ufficiale: giorni x orizzonti x livelli x mercati. NaN dove manca la probabilità o l'esito."""
    metodo = T.ufficiale(pd.read_csv(T.BASE / "risultati" / "tocchi.csv"))
    W = m["close"].shape[1]
    with ProcessPoolExecutor(processi) as e:
        r = list(e.map(_errori, [(np.column_stack([m[k][:, w] for k in ("open", "high", "low", "close")]), indice, metodo) for w in range(W)], chunksize=2))
    return np.stack(r, 3)


def gara(m: dict[str, np.ndarray], giu: float, su: float, giorni: int = TEMPO):
    """Classi osservabili: 0=neither, 1=upper first, 2=lower first,
    3=ambiguous same-day, -1=censored. Returns label and first event day.
    Incomplete future windows are censored unless an event is known.
    """
    if not (-1 < giu < 0 < su) or giorni <= 0:
        raise ValueError("Invalid barriers")
    c = np.asarray(m["close"], float)
    label = np.full(c.shape, -1, np.int8)
    when = np.zeros(c.shape, np.int16)
    a, b = np.log1p(giu), np.log1p(su)
    for k in range(1, giorni + 1):
        if k >= len(c):
            break
        n = len(c) - k
        base = c[:n]
        hi, lo = m["high"][k:], m["low"][k:]
        valid = np.isfinite(base) & np.isfinite(hi) & np.isfinite(lo) & (hi >= lo)
        free = (label[:n] == -1) & (when[:n] == 0)
        broken = free & ~valid
        when[:n][broken] = -1  # missing earlier day censors later ordering
        up, dn = hi - base >= b - 1e-12, lo - base <= a + 1e-12
        z = free & valid & (up | dn)
        label[:n][z] = np.where(up[z] & dn[z], 3, np.where(up[z], 1, 2))
        when[:n][z] = k
        if k == giorni:
            label[:n][free & valid & ~z] = 0
    return label, when
