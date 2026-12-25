"""Backtest V6: regole sì/no («RSI basso e dollaro in calo e paura estrema») e che cosa succede dopo ogni figura dell'analisi tecnica."""

from __future__ import annotations

import ctypes

import motore as M  # noqa: I001
import numpy as np
import pandas as pd

QUANTE = 25


def terzi(X: pd.DataFrame, minimo: int = 365, processi: int = M.PROCESSI) -> pd.DataFrame:
    """-1 nel terzo basso della propria storia passata, +1 nel terzo alto, 0 nel mezzo o con meno di un anno di storia. Un segnale (-1, 0, +1) resta com'è."""
    V = np.ascontiguousarray(X.to_numpy(float).T)
    out = np.zeros(V.shape, np.int8)
    M.libreria().terzi(*V.shape, minimo, V.ctypes.data_as(ctypes.POINTER(ctypes.c_double)), out.ctypes.data_as(ctypes.POINTER(ctypes.c_byte)), processi)
    for k, v in enumerate(V):
        u = np.unique(v[np.isfinite(v)])
        if len(u) <= 3 and np.isin(u, (-1, 0, 1)).all():
            out[k] = np.nan_to_num(v)
    return pd.DataFrame(out.T, X.index, X.columns)


def condizioni(S: pd.DataFrame) -> tuple[np.ndarray, list[str], np.ndarray]:
    """Dai terzi: giorni x condizioni, i nomi, e da quale indicatore vengono. Via quelle che non si accendono mai."""
    C, nomi, di = [], [], []
    for j, c in enumerate(S):
        s = S[c].to_numpy()
        for v, k in ((s < 0, "basso"), (s > 0, "alto")):
            if v.any():
                C.append(v), nomi.append(f"{c} {k}"), di.append(j)
    return np.column_stack(C), nomi, np.array(di, np.int32)


def _bit(x: np.ndarray, taglio: int) -> tuple[np.ndarray, int]:
    """Colonne in parole da 64 giorni; la seconda parte comincia su una parola nuova."""
    def parole(v):
        v = np.vstack([v, np.zeros((-len(v) % 64, v.shape[1]), bool)])
        return np.packbits(v, axis=0, bitorder="little").reshape(-1, 8, v.shape[1]).transpose(0, 2, 1).copy().view(np.uint64)[:, :, 0]
    a, b = parole(x[:taglio]), parole(x[taglio:])
    return np.vstack([a, b]), len(a)


def cerca(C: np.ndarray, di: np.ndarray, Y: np.ndarray, taglio: int, ordine: int, h: float, minimo: int, elenco: int = 500, processi: int = M.PROCESSI) -> dict:
    """C, Y: giorni (tutti con esito) x condizioni, x mercati. taglio: prima riga della verifica. h: dispersione minima, in giorni. minimo: giorni in cui la regola deve valere, in ognuna delle due parti."""
    W, T, Q = Y.shape[1], elenco, QUANTE
    m, T1 = _bit(C.astype(bool), taglio)
    y, _ = _bit(Y > 0.5, taglio)
    m, y = np.ascontiguousarray(m.T), np.ascontiguousarray(y)
    b1, b2 = Y[:taglio].mean(0).astype(np.float32), Y[taglio:].mean(0).astype(np.float32)
    zmax, tz, ti = np.zeros(W, np.float32), np.zeros(T, np.float32), np.zeros((T, ordine), np.int32)
    hz, hd, hn, conta = np.zeros((W, Q), np.float32), np.zeros((W, Q), np.float32), np.zeros((W, Q), np.int32), np.zeros(1)
    p = lambda x, t: x.ctypes.data_as(ctypes.POINTER(t))  # noqa: E731
    f, i, u = ctypes.c_float, ctypes.c_int, ctypes.c_ulonglong
    if M.libreria().regole(m.shape[0], T1, m.shape[1], W, ordine, Q, T, f(h), minimo, minimo, p(m, u), p(di, i), p(y, u), p(b1, f), p(b2, f), p(zmax, f), p(tz, f), p(ti, i), p(hz, f), p(hd, f), p(hn, i), p(conta, ctypes.c_double), processi):
        raise RuntimeError("Motore: ordine non valido")
    q = ti[:, 0] >= 0
    with np.errstate(invalid="ignore", divide="ignore"):
        dopo = np.nan_to_num(hd.sum(1) / hn.sum(1))
    return {"quante": int(conta[0]), "zmax": zmax, "z": tz[q], "migliori": ti[q], "verifica": dopo}      # verifica: punti sopra la base delle 25 regole scelte prima, per mercato


def dopo_i_segnali(E: pd.DataFrame, Y: np.ndarray, h: float) -> pd.DataFrame:
    """Dopo ogni segnale (+1 rialzista, -1 ribassista): quante volte il mercato gli dà ragione, contro la frequenza di base. z e massimi contro i mercati finti."""
    s, base = E.to_numpy(float), Y.mean(0, dtype=float)
    su, giu = (s > 0).astype(float), (s < 0).astype(float)
    n = su.sum(0) + giu.sum(0)
    giuste = su.T @ Y + giu.T @ (1 - Y)
    D = giuste - su.sum(0)[:, None] * base - giu.sum(0)[:, None] * (1 - base)      # azzeccate in più del solito
    z = (D - D.mean(1, keepdims=True)) / np.maximum(D.std(1, keepdims=True), h ** 0.5)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = pd.DataFrame({"segnale": list(E), "volte": n.astype(int), "su": su.sum(0).astype(int), "giu": giu.sum(0).astype(int), "azzeccate": giuste[:, 0] / n, "solito": (su.sum(0) * base[0] + giu.sum(0) * (1 - base[0])) / n, "z": z[:, 0]})
    r["p"] = (np.abs(z) >= np.abs(z[:, :1]) - 1e-9).mean(1)
    usa = n >= 10
    r.attrs["massimi"] = np.abs(np.where(usa[:, None], z, 0)).max(0)
    return r[usa].reset_index(drop=True)
