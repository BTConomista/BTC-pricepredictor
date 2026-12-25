"""Backtest V6: prepara i prodotti per il motore in C, lo compila e lo chiama. In fondo, lo stesso calcolo scritto in modo semplice, per i controlli."""

from __future__ import annotations

import ctypes
import hashlib
import itertools
import os
import subprocess
import tempfile
from collections.abc import Iterator
from math import comb
from pathlib import Path
from typing import NamedTuple

import numpy as np

SORGENTE = Path(__file__).with_name("motore.c")
OPZIONI = ["-O3", "-march=native", "-mprefer-vector-width=512", "-ffast-math", "-fno-finite-math-only", "-fopenmp", "-shared", "-fPIC"]
SOGLIE = (1.0, 2.0, 2.5, 3.0, 3.5, 4.0)
PASSO, MINIMO, TAGLIO = 91, 365, 5.0
PROCESSI = int(os.environ.get("OMP_NUM_THREADS", os.cpu_count() or 1))


def libreria() -> ctypes.CDLL:
    """Compila fuori dal repository, una volta per versione del sorgente."""
    f = Path(tempfile.gettempdir()) / f"motore_v6_{hashlib.sha256(SORGENTE.read_bytes() + ' '.join(OPZIONI).encode()).hexdigest()[:16]}.so"
    if not f.exists():
        nuovo = f.with_suffix(f".{os.getpid()}")
        subprocess.run(["gcc", *OPZIONI, "-o", str(nuovo), str(SORGENTE), "-lm"], check=True)
        nuovo.replace(f)
    return ctypes.CDLL(str(f))


class Cella(NamedTuple):
    """Prodotti già fatti: K indicatori, J blocchi, W mercati (0 = vero)."""
    G: np.ndarray          # K x K x J, passato, con la regolarizzazione sulla diagonale
    N: np.ndarray          # K x K x J, giorni del blocco con esito noto
    B: np.ndarray          # K x J x W
    C: np.ndarray          # K x J x W
    X: np.ndarray          # giorni valutati (tutti, anche senza esito) x K: indicatori standardizzati sul solo passato
    media: np.ndarray      # J x W: frequenza passata dell'esito
    inizio: np.ndarray     # riga di X dove comincia ogni blocco, più la fine
    j0: int                # primo blocco valutato: quelli prima servono solo a fare la classifica
    primo: int             # riga di A del primo giorno di X
    attivi: np.ndarray     # K x J


def ristime(n: int, pista: int, inizio: int) -> np.ndarray:
    """Giorni di ristima, uno ogni 91, ancorati all'inizio della valutazione e portati indietro fino alla pista."""
    return np.arange(inizio - (inizio - pista) // PASSO * PASSO, n, PASSO)


def blocchi(A: np.ndarray, giorni: np.ndarray, h: int, da: int = 0) -> Iterator[tuple]:
    """A ogni ristima i si impara dalle partenze [da, i - h], con esito già noto, e si prevede fino alla ristima dopo.
    Escono blocco, righe (i, fine esclusa), indicatori vivi, valori standardizzati per imparare e per prevedere. Un indicatore è vivo quando ha almeno 365 esiti maturi; dove manca vale zero."""
    n, ok = len(A), np.isfinite(A)
    primo = np.where(ok.any(0), ok.argmax(0), n)
    if any(not ok[k:, i].all() for i, k in enumerate(primo)):
        raise ValueError("Un indicatore ha buchi dopo il suo primo valore")
    V = np.where(ok, A, 0.0)
    for j, i in enumerate(giorni):
        f, fine = giorni[j + 1] if j + 1 < len(giorni) else n, i - h + 1
        vivi = np.flatnonzero(fine - np.maximum(primo, da) >= MINIMO)
        Z, m = V[da:fine][:, vivi], ok[da:fine][:, vivi]
        quanti = m.sum(0)
        medie = Z.sum(0) / quanti
        s = np.sqrt(np.where(m, (Z - medie) ** 2, 0).sum(0) / quanti)
        b = s > 1e-9
        vivi, m, medie, s, Z = vivi[b], m[:, b], medie[b], s[b], Z[:, b]
        yield (j, i, f, fine, vivi, np.where(m, np.clip((Z - medie) / s, -TAGLIO, TAGLIO), 0).astype(np.float32),
               np.clip((V[i:f][:, vivi] - medie) / s, -TAGLIO, TAGLIO).astype(np.float32))


def prepara(A: np.ndarray, Y: np.ndarray, pista: int, inizio: int, h: int, regola: float, da: int = 0) -> Cella:
    """A: giorni x indicatori (NaN prima che esistano). Y: giorni x mercati, le ultime h righe senza esito: 0/1, oppure l'errore di una probabilità già data.
    Si parte sempre dalla media passata di Y."""
    n, K, W, giorni = len(A), A.shape[1], Y.shape[1], ristime(len(A), pista, inizio)
    J, a0, Y = len(giorni), giorni[0], Y.astype(np.float32)
    G, N = np.zeros((K, K, J), np.float32), np.zeros((K, K, J), np.float32)
    B, C, X, media, attivi = np.zeros((K, J, W), np.float32), np.zeros((K, J, W), np.float32), np.zeros((n - a0, K), np.float32), np.zeros((J, W)), np.zeros((K, J), bool)
    for j, i, f, fine, vivi, Z, nuovi in blocchi(A, giorni, h, da):
        media[j] = Y[da:fine].mean(0, dtype=float) if fine > da else 0
        attivi[vivi, j] = True
        ix = np.ix_(vivi, vivi)
        G[:, :, j][ix] = Z.T @ Z
        B[vivi, j] = Z.T @ (Y[da:fine] - media[j].astype(np.float32))
        X[i - a0:f - a0, vivi] = nuovi
        u = min(f, n - h) - i
        if u > 0:
            N[:, :, j][ix] = nuovi[:u].T @ nuovi[:u]
            C[vivi, j] = nuovi[:u].T @ (Y[i:i + u] - media[j].astype(np.float32))
    G[np.arange(K), np.arange(K)] += regola
    return Cella(G, N, B, C, X, media, np.append(giorni - a0, n - a0).astype(np.int32), int(np.searchsorted(giorni, inizio)), int(a0), attivi)


def parte(c: Cella, idx: np.ndarray) -> Cella:
    """La stessa cella con i soli indicatori idx."""
    ix = np.ix_(idx, idx)
    return c._replace(G=np.ascontiguousarray(c.G[ix]), N=np.ascontiguousarray(c.N[ix]), B=c.B[idx], C=c.C[idx], X=np.ascontiguousarray(c.X[:, idx]), attivi=c.attivi[idx])


def dispersione(c: Cella) -> float:
    """Un quarto della dispersione tipica, tra i mercati, dei punti degli indicatori presi da soli: evita che contino differenze minuscole."""
    K = len(c.G)
    g, n = c.G[np.arange(K), np.arange(K)][:, c.j0:, None], c.N[np.arange(K), np.arange(K)][:, c.j0:, None]
    b = c.B[:, c.j0:] / g
    s = (2 * b * c.C[:, c.j0:] - n * b * b).sum(1).std(1)
    return 0.25 * float(np.median(s))


def cerca(c: Cella, s: int, quante: int = 25, elenco: int = 2000, s0: float | None = None, processi: int = PROCESSI) -> dict:
    """Tutte le combinazioni di s indicatori. zmax: la z della migliore in ogni mercato; sopra: quante superano ogni soglia; migliori: elenco per il mercato vero;
    scelte: per blocco e mercato, le `quante` con più punti fino a due blocchi prima (-1 = nessuna)."""
    K, J, W = c.B.shape
    s0 = dispersione(c) if s0 is None else s0
    p = lambda x, t: x.ctypes.data_as(ctypes.POINTER(t))  # noqa: E731
    f, i, g = ctypes.c_float, ctypes.c_int, ctypes.c_double
    zmax, pmax, sopra = np.zeros(W, np.float32), np.zeros(W, np.float32), np.zeros((len(SOGLIE) + 1, W))
    tz, tp, ti = np.zeros(elenco, np.float32), np.zeros(elenco, np.float32), np.zeros((elenco, s), np.int32)
    hv, hi = np.zeros((J, W, quante), np.float32), np.zeros((J, W, quante, s), np.int32)
    e = libreria().cerca(K, J, W, s, c.j0, quante, elenco, f(s0), p(c.G, f), p(c.N, f), p(c.B, f), p(c.C, f), p(zmax, f), p(pmax, f), p(sopra, g), p(tz, f), p(tp, f), p(ti, i), p(hv, f), p(hi, i), processi)
    if e:
        raise RuntimeError(f"Motore: errore {e}")
    q = ti[:, 0] >= 0
    return {"quante": comb(K, s), "zmax": zmax, "pmax": pmax, "sopra": sopra, "migliori": ti[q], "z": tz[q], "punti": tp[q], "scelte": hi, "s0": s0}


def media_scelte(c: Cella, scelte: np.ndarray, processi: int = PROCESSI) -> np.ndarray:
    """Media delle previsioni delle combinazioni scelte: giorni x mercati, da sommare alla frequenza passata."""
    K, J, W = c.B.shape
    out = np.zeros((len(c.X), W), np.float32)
    p = lambda x, t: x.ctypes.data_as(ctypes.POINTER(t))  # noqa: E731
    f, i = ctypes.c_float, ctypes.c_int
    h = np.ascontiguousarray(scelte, np.int32)
    libreria().media(K, J, W, h.shape[3], h.shape[2], p(c.G, f), p(c.B, f), p(c.inizio, i), p(c.X, f), p(h, i), p(out, f), processi)
    return out


def previsione(c: Cella, S: np.ndarray, mercato: int = 0) -> np.ndarray:
    """Probabilità giorno per giorno di ogni combinazione (righe di S) in un mercato: giorni x combinazioni."""
    out = np.zeros((len(c.X), len(S)))
    for j, (a, b) in enumerate(zip(c.inizio[:-1], c.inizio[1:])):
        G = c.G[S[:, :, None], S[:, None, :], j].astype(float)
        w = np.linalg.solve(G, c.B[S, j, mercato].astype(float)[:, :, None])[:, :, 0]
        out[a:b] = c.media[j, mercato] + np.einsum("tks,ks->tk", c.X[a:b][:, S], w)
    return out


# ---------------------------------------------------------------- lo stesso, senza scorciatoie
def cerca_semplice(c: Cella, s: int, quante: int, s0: float) -> dict:
    K, J, W = c.B.shape
    S = np.array(list(itertools.combinations(range(K), s)))
    P = np.zeros((len(S), J, W))
    for k, q in enumerate(S):
        for j in range(J):
            b = np.linalg.solve(c.G[np.ix_(q, q)][:, :, j].astype(float), c.B[q, j].astype(float))
            P[k, j] = 2 * (b * c.C[q, j]).sum(0) - (b * (c.N[np.ix_(q, q)][:, :, j] @ b)).sum(0)
    tot = P[:, c.j0:].sum(1)
    z = (tot - tot.mean(1, keepdims=True)) / (tot.std(1, keepdims=True) + s0)
    scelte = [[set() for _ in range(W)] for _ in range(J)]
    for j in range(max(c.j0, 2), J):
        v = P[:, :j - 1].sum(1)
        for w in range(W):
            o = np.argsort(-v[:, w], kind="stable")[:quante]
            scelte[j][w] = {tuple(S[i]) for i in o if v[i, w] > 0}
    return {"S": S, "z": z, "punti": tot, "zmax": z.max(0), "sopra": np.array([(z > x).sum(0) for x in SOGLIE] + [(tot > 0).sum(0)]), "scelte": scelte}
