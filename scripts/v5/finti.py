"""Backtest V5: mercati finti in cui la direzione è imprevedibile, e confronto della ricerca vera con la stessa ricerca lì dentro."""

from __future__ import annotations

import numpy as np
import pandas as pd

BLOCCO, SEME = 30, 20261225


def indici(n: int, tagli: list[int], quanti: int, seme: int = SEME, media: int = BLOCCO) -> np.ndarray:
    """Per ogni rendimento finto (righe da tagli[0]), la riga del rendimento vero da cui viene. Blocchi lunghi in media `media` giorni, sempre dentro lo stesso tratto."""
    g, K = np.random.default_rng(seme), np.repeat(np.arange(n - 1)[:, None], quanti, 1)
    for a, b in zip(tagli[:-1], tagli[1:]):
        m = b - a
        q = np.arange(m)[:, None]
        nuovo = g.random((m, quanti)) < 1 / media
        nuovo[0] = True
        k = np.maximum.accumulate(np.where(nuovo, q, 0), axis=0)
        K[a:b] = a + (np.take_along_axis(g.integers(0, m, (m, quanti)), k, 0) + q - k) % m
    return K


def spinta(r: np.ndarray, K: np.ndarray, tagli: list[int]) -> np.ndarray:
    """Quanto aggiungere a ogni rendimento finto perché ogni tratto salga in tutto quanto quello vero."""
    s = np.zeros(K.shape)
    for a, b in zip(tagli[:-1], tagli[1:]):
        s[a:b] = r[a:b].mean() - r[K[a:b]].mean(0)
    return s


def mercati(c: np.ndarray, tagli: list[int], quanti: int, seme: int = SEME, media: int = BLOCCO) -> np.ndarray:
    """Logaritmo delle chiusure di `quanti` mercati finti (colonne): stessa salita in ogni tratto, stessi grappoli di volatilità, direzione tirata a sorte.
    Gli indicatori restano quelli veri: qualunque accordo con questi prezzi è un caso."""
    lc = np.log(c)
    r, K = np.diff(lc), indici(len(c), tagli, quanti, seme, media)
    return lc[0] + np.vstack([np.zeros(quanti), (r[K] + spinta(r, K, tagli)).cumsum(0)])


def candele(d: pd.DataFrame, tagli: list[int], quanti: int, quale: int, seme: int = SEME, media: int = BLOCCO) -> pd.DataFrame:
    """Il mercato finto numero `quale` di `mercati`, con apertura, massimo e minimo: ogni giorno porta con sé la sua candela."""
    x = np.log(d[["open", "high", "low", "close"]].to_numpy(float))
    K = indici(len(d), tagli, quanti, seme, media)[:, [quale]]
    r = np.diff(x[:, 3])
    s = spinta(r, K, tagli)[:, 0]
    c = x[0, 3] + np.r_[0, (r[K[:, 0]] + s).cumsum()]
    f = x[1:][K[:, 0]] - x[:-1, 3][K[:, 0]][:, None] + s[:, None] + c[:-1, None]
    return pd.DataFrame(np.exp(np.vstack([x[0], f])), d.index, ["open", "high", "low", "close"])


def contro_il_caso(punti: np.ndarray, minimo: float) -> dict:
    """punti: insiemi x mondi, il vero in colonna 0. z: distanza dalla media dei mondi finti in unità della loro dispersione, che non scende mai sotto `minimo`."""
    F = punti[:, 1:]
    m, s = F.mean(1, dtype=float), np.maximum(F.std(1, dtype=float), minimo)
    return {"z": (punti[:, 0] - m) / s, "p": (1 + (F >= punti[:, :1]).sum(1)) / (F.shape[1] + 1), "z_max": ((F - m[:, None]) / s[:, None]).max(0), "migliore_per_caso": F.max(0)}


def corretto(z, massimo: np.ndarray) -> np.ndarray:
    """p contro la migliore di tutte: quota di mondi in cui la più fortunata, in qualunque cella, arriva almeno a z."""
    massimo = np.sort(massimo)
    return (1 + len(massimo) - np.searchsorted(massimo, np.asarray(z, float) - 1e-6, side="left")) / (len(massimo) + 1)
