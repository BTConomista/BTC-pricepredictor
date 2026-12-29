"""Backtest V8, G: combinazioni. Coppie (uno conferma l'altro, o uno va contro l'altro) e voti a maggioranza di tre, sulle decisioni prese alle 00:00 UTC. I metodi da combinare si scelgono senza guardare i risultati: solo perché diversi tra loro."""

from __future__ import annotations

import itertools

import banco as B
import numpy as np
import pandas as pd

COPPIE, TERNE, DIVERSI, VIVO = 500, 100, 0.70, 0.20
SEGNI3 = ((1, 1), (1, -1), (-1, 1), (-1, -1))
_s: dict = {}                                                                   # stati dei rappresentanti, condivisi con i processi figli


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


def prepara(s: np.ndarray) -> list[tuple[str, int]]:
    """Le combinazioni a pezzi: una riga di coppie, o mille terne."""
    _s.update(s=s, terne=np.array(list(itertools.combinations(range(TERNE), 3))))
    return [("coppie", i) for i in range(s.shape[1] - 1)] + [("terne", a) for a in range(0, len(_s["terne"]), 1000)]


def stati(pezzo: tuple[str, int]) -> tuple[np.ndarray, np.ndarray]:
    """Stati di un pezzo, e chi sono: i, j, k (o -1), tipo. Coppie: 0 = d'accordo, 1 = i contro j. Terne: maggioranza, con ogni combinazione di versi."""
    tipo, a = pezzo
    s = _s["s"]
    if tipo == "coppie":
        n = s.shape[1]
        x, J = s[:, a:a + 1], s[:, a + 1:]
        return np.concatenate([np.where(x == J, x, 0), np.where(x == -J, x, 0)], axis=1).astype(np.int8), np.array([(a, j, -1, t) for t in (0, 1) for j in range(a + 1, n)], np.int16)
    T = _s["terne"][a:a + 1000]
    x, y, z = (s[:, T[:, k]].astype(np.int8) for k in range(3))
    return np.concatenate([np.sign(x + p * y + q * z) for p, q in SEGNI3], axis=1).astype(np.int8), np.concatenate([np.column_stack([T, np.full(len(T), v)]) for v in range(4)]).astype(np.int16)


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
