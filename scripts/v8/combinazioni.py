"""Backtest V8, G: combinazioni. Coppie (uno conferma l'altro, o uno va contro l'altro) e voti a maggioranza di tre, sulle decisioni prese alle 00:00 UTC. I metodi da combinare si scelgono senza guardare i risultati: solo perché diversi tra loro."""

from __future__ import annotations

import itertools

import banco as B
import numpy as np
import pandas as pd

COPPIE, TERNE, DIVERSI, VIVO = 500, 100, 0.70, 0.20
SEGNI3 = ((1, 1), (1, -1), (-1, 1), (-1, -1))


def rappresentanti(stati: np.ndarray, base: pd.DataFrame, quanti: int, soglia: float = DIVERSI) -> np.ndarray:
    """A turno uno per famiglia, purché attivo almeno il 20% dei giorni dal 2024 e diverso da quelli già presi."""
    q = B.PRIMA * 7
    s = np.sign(np.where(np.abs(stati) >= 5, stati, 0)).astype(np.float32)
    vivi = np.flatnonzero(((s[q:] != 0).mean(0) >= VIVO) & (np.abs(s[q:].mean(0)) < 0.95))
    file = {f: list(np.random.default_rng(B.SEME).permutation(i)) for f, i in pd.Series(vivi).groupby(base["famiglia"].to_numpy()[vivi]).groups.items()}
    file = {f: [vivi[k] for k in l] for f, l in file.items()}
    presi, Z = [], np.empty((len(s), quanti), np.float32)
    while len(presi) < quanti and any(file.values()):
        for l in file.values():
            while l:
                k = l.pop()
                z = s[:, k] - s[:, k].mean()
                z /= np.linalg.norm(z)
                if not len(presi) or np.abs(z @ Z[:, :len(presi)]).max() < soglia:
                    Z[:, len(presi)] = z
                    presi.append(k)
                    break
            if len(presi) == quanti:
                break
    return np.array(presi)


def coppie(s: np.ndarray):
    """s: giorni x rappresentanti, valori -1, 0, +1. Ritorna (i, j, tipo) e stati: 0 = d'accordo, 1 = i contro j."""
    n = s.shape[1]
    for i in range(n - 1):
        a, J = s[:, i:i + 1], s[:, i + 1:]
        yield [(i, j, 0) for j in range(i + 1, n)] + [(i, j, 1) for j in range(i + 1, n)], np.concatenate([np.where(a == J, a, 0), np.where(a == -J, a, 0)], axis=1).astype(np.int8)


def terne(s: np.ndarray, pezzo: int = 1000):
    """Maggioranza di tre, con ogni combinazione di versi."""
    tutte = list(itertools.combinations(range(s.shape[1]), 3))
    for a in range(0, len(tutte), pezzo):
        T = np.array(tutte[a:a + pezzo])
        X, Y, Z = (s[:, T[:, k]].astype(np.int8) for k in range(3))
        yield [(i, j, k, v) for v in range(4) for i, j, k in T], np.concatenate([np.sign(X + p * Y + q * Z) for p, q in SEGNI3], axis=1).astype(np.int8)


def nome(chi: tuple, nomi: list[str]) -> str:
    if len(chi) == 3:
        i, j, t = chi
        return f"[{nomi[i]}] " + ("d'accordo con" if t == 0 else "contro") + f" [{nomi[j]}]"
    i, j, k, v = chi
    p, q = SEGNI3[v]
    return f"maggioranza di [{nomi[i]}], " + ("" if p > 0 else "contrario di ") + f"[{nomi[j]}], " + ("" if q > 0 else "contrario di ") + f"[{nomi[k]}]"


def stato(chi: tuple, s: np.ndarray) -> np.ndarray:
    """Gli stati di una combinazione sola."""
    if len(chi) == 3:
        i, j, t = chi
        return np.where(s[:, i] == (s[:, j] if t == 0 else -s[:, j]), s[:, i], 0).astype(np.int8)
    i, j, k, v = chi
    p, q = SEGNI3[v]
    return np.sign(s[:, i].astype(int) + p * s[:, j] + q * s[:, k]).astype(np.int8)
