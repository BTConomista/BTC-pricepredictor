"""Backtest V8, E: modelli di serie storiche. Autoregressivi, regimi nascosti, analogie con il passato, cicli di Fourier, tendenze lisciate, ciclo dell'halving, Power Law. E gli «oracoli» già addestrati su altre serie."""

from __future__ import annotations

from pathlib import Path

import banco as B
import numpy as np
import pandas as pd

import cicli as CI


def segno(x) -> np.ndarray:
    return np.sign(np.nan_to_num(np.asarray(x, float))).astype(np.int8)


def liscia(s, h: int) -> np.ndarray:
    """Con previsioni a h candele si tiene la media delle ultime h decisioni."""
    return pd.Series(np.asarray(s, float)).rolling(h, min_periods=1).mean().to_numpy(np.float32)


def autoregressivi(r: np.ndarray, inizio: int, passo: int, ordini, finestre) -> dict[tuple, np.ndarray]:
    """Minimi quadrati riaddestrati ogni `passo` candele. r[t]: rendimento della candela che chiude in t. Ritorna la previsione della candela dopo."""
    out = {}
    for p in ordini:
        L = np.column_stack([np.r_[np.zeros(k), r[:len(r) - k]] for k in range(p)])         # riga t: r[t], r[t-1], ...
        A = np.column_stack([np.ones(len(r)), L])
        for w in finestre:
            f = np.full(len(r), np.nan)
            for a in range(inizio, len(r), passo):
                i = slice(max(p, a - w), a)                                    # righe k < a: l'esito r[k+1] è già noto in a
                y = r[i.start + 1:a + 1]
                f[a:a + passo] = A[a:a + passo] @ np.linalg.lstsq(A[i], y, rcond=None)[0]
            out[p, w] = f
    return out


def regimi(r: np.ndarray, inizio: int, stati: int, ogni: int = 182, finestra: int = 1500, giri: int = 25) -> np.ndarray:
    """Modello a regimi nascosti gaussiano (EM). Rendimento atteso domani secondo le sole candele fino a oggi."""
    out = np.full(len(r), np.nan)
    for a in range(inizio, len(r), ogni):
        x = r[max(1, a + 1 - finestra):a + 1]
        q = np.quantile(np.abs(x - x.mean()), np.linspace(0, 1, stati + 1)[1:])
        mu, s2 = np.linspace(-0.5, 0.5, stati) * x.std() * 0.2 + x.mean(), np.maximum((q * 0.8) ** 2, 1e-6)
        T, p0 = np.full((stati, stati), 0.05 / max(1, stati - 1)) + np.eye(stati) * (0.95 - 0.05 / max(1, stati - 1)), np.full(stati, 1 / stati)
        dens = lambda v: np.exp(-0.5 * (v[:, None] - mu) ** 2 / s2) / np.sqrt(2 * np.pi * s2) + 1e-300  # noqa: B023, E731
        def avanti(D):
            al, c = np.empty_like(D), np.empty(len(D))
            f = p0  # noqa: B023
            for t in range(len(D)):
                f = (f @ T if t else f) * D[t]  # noqa: B023
                c[t] = f.sum()
                f = al[t] = f / c[t]
            return al, c
        for _ in range(giri):
            D = dens(x)
            al, c = avanti(D)
            be = np.ones_like(D)
            for t in range(len(D) - 2, -1, -1):
                be[t] = T @ (D[t + 1] * be[t + 1]) / c[t + 1]
            g = al * be
            g /= g.sum(1, keepdims=True)
            xi = T * (al[:-1].T @ (D[1:] * be[1:] / c[1:, None]))
            T, p0 = xi / xi.sum(1, keepdims=True), g[0]
            mu = (g * x[:, None]).sum(0) / g.sum(0)
            s2 = np.maximum((g * (x[:, None] - mu) ** 2).sum(0) / g.sum(0), 1e-7)
        b = min(a + ogni, len(r))
        z = r[max(1, a + 1 - finestra):b]
        al = avanti(dens(z))[0][-(b - a):]
        out[a:b] = al @ T @ mu - x.mean()
    return out


def analogie(lc: np.ndarray, w: int, orizzonti, quanti, pezzo: int = 500) -> dict[tuple, np.ndarray]:
    """Le finestre del passato con la forma più simile alle ultime w candele: che cosa è successo dopo? In più rispetto al solito di allora."""
    V = np.lib.stride_tricks.sliding_window_view(lc, w)
    V = V - V.mean(1, keepdims=True)
    V = (V / np.maximum(V.std(1, keepdims=True), 1e-9) / np.sqrt(w)).astype(np.float32)      # riga j: finestra che finisce in j + w - 1
    n, dopo = len(lc), {h: np.r_[lc[h:] - lc[:-h], np.full(h, np.nan)] for h in orizzonti}
    out = {(h, k): np.full(n, np.nan) for h in orizzonti for k in quanti}
    for a in range(0, len(V), pezzo):
        R = V[a:a + pezzo] @ V.T
        for j in range(len(R)):
            t = a + j + w - 1
            for h in orizzonti:
                m = t - h - w + 2                                               # finestre che finiscono al più tardi in t - h
                if m < 500:
                    continue
                r, d = R[j, :m], dopo[h][w - 1:w - 1 + m]
                i = np.argpartition(-r, max(quanti))[:max(quanti)]
                i = i[np.argsort(-r[i])]
                for k in quanti:
                    out[h, k][t] = d[i[:k]].mean() - d.mean()
    return out


def fourier(lc: np.ndarray, w: int, onde: int, avanti: int) -> np.ndarray:
    """Le onde più ampie delle ultime w candele, tolta la retta, prolungate in avanti: salgono o scendono?"""
    x, out = np.arange(w), np.full(len(lc), np.nan)
    V = np.lib.stride_tricks.sliding_window_view(lc, w)
    b = np.polyfit(x, V.T, 1)
    D = V - (b[1][:, None] + b[0][:, None] * x)
    F = np.fft.rfft(D, axis=1)
    F[:, 0] = 0
    taglio = -np.sort(-np.abs(F), axis=1)[:, onde - 1:onde]
    F = np.where(np.abs(F) >= taglio, F, 0)
    k = np.arange(F.shape[1])
    onda = lambda t: (F * np.exp(2j * np.pi * k * t / w)).real.sum(1) * 2 / w  # noqa: E731
    out[w - 1:] = onda(w - 1 + avanti) - onda(w - 1) + b[0] * avanti
    return out


def holt(lc: np.ndarray, alfa: float, beta: float) -> np.ndarray:
    """Livello e pendenza lisciati: il segno della pendenza."""
    out, l, p = np.zeros(len(lc)), lc[0], 0.0
    for t in range(1, len(lc)):
        nuovo = alfa * lc[t] + (1 - alfa) * (l + p)
        p = beta * (nuovo - l) + (1 - beta) * p
        l = nuovo
        out[t] = p
    return out


def tutte(b: B.Banco):
    import esterni as X
    import fuori as U
    from esegui_v8 import candele
    d = candele(b.ore, "1d")
    lc, t = np.log(d["close"].to_numpy(float)), d.index.as_unit("ns")
    r = np.diff(lc, prepend=lc[0])
    i0 = t.get_loc(B.DA)
    giu = lambda x: b.su(np.asarray(x), t, "1d")  # noqa: E731
    X1 = {}
    for (p, w), f in autoregressivi(r, i0, 7, (1, 2, 3, 5, 10, 20), (60, 120, 250, 500, 1000)).items():
        X1[f"autoregressivo {p}, {w} giorni"] = segno(f)
        X1[f"autoregressivo {p}, {w} giorni, senza la media"] = segno(f - pd.Series(r).rolling(w).mean().to_numpy())
    for k in (2, 3):
        X1[f"{k} regimi nascosti"] = segno(regimi(r, i0, k))
    for w in (90, 180, 365, 730):
        for n in (1, 3, 5, 10):
            for a in (1, 7, 30):
                X1[f"Fourier {w} giorni, {n} onde, a {a} giorni"] = segno(fourier(lc, w, n, a))
    for a in (0.05, 0.1, 0.2, 0.4):
        for q in (0.02, 0.05, 0.1, 0.3):
            X1[f"Holt {a}/{q}"] = segno(holt(lc, a, q))
    for h in (7, 30, 60, 90, 180, 365):
        X1[f"stessa fase dei cicli passati, {h} giorni"] = segno(CI.analogo(lc, t, h))
    yield "serie storiche", list(X1), np.column_stack([giu(x) for x in X1.values()]), "1d"
    X2 = {}
    for w in (5, 10, 20, 30, 60, 90):
        for (h, k), f in analogie(lc, w, (1, 3, 7, 14), (10, 25, 50)).items():
            X2[f"{k} finestre di {w} giorni più simili, a {h} giorni"] = liscia(segno(f), h)
    yield "analogie con il passato", list(X2), np.column_stack([giu(x) for x in X2.values()]), "1d"
    q = candele(b.ore, "4h").loc["2016-01-01":]
    l4 = np.log(q["close"].to_numpy(float))
    X3 = {}
    for w in (6, 12, 24, 42, 84):
        for (h, k), f in analogie(l4, w, (1, 3, 6), (25, 100)).items():
            X3[f"{k} finestre di {w} candele da 4 ore più simili, a {h} candele"] = liscia(segno(f), h)
    yield "analogie con il passato", list(X3), np.column_stack([b.su(x, q.index, "4h") for x in X3.values()]), "4h"
    o = b.ore.loc["2016-06-01":]
    ro = np.diff(np.log(o["close"].to_numpy(float)), prepend=np.nan)
    ro[0] = 0
    X4 = {}
    for (p, w), f in autoregressivi(ro, o.index.get_loc(B.DA), 168, (1, 3, 6, 12, 24), (720, 2160, 8760)).items():
        X4[f"autoregressivo {p} ore, {w} ore"] = segno(f)
        s = pd.Series(np.abs(f)).rolling(2160, min_periods=500).quantile(0.8).to_numpy()
        with np.errstate(invalid="ignore"):
            X4[f"autoregressivo {p} ore, {w} ore, solo se convinto"] = np.where(np.abs(f) > s, segno(f), 0).astype(np.int8)
    yield "serie storiche", list(X4), np.column_stack([b.su(x, o.index, "1h") for x in X4.values()]), "1h"
    c = pd.Series(d["close"].to_numpy(float), t)
    giorni = pd.Series(np.log((t - pd.Timestamp("2009-01-03", tz="UTC")).days.to_numpy(float)), t)
    M = {"Power Law": U.residuo(pd.Series(lc, t), giorni), "media di 200 settimane": pd.Series(lc, t) - np.log(c.rolling(1400).mean()), "Mayer": pd.Series(lc, t) - np.log(c.rolling(200).mean()),
         "Pi Cycle": np.log(c.rolling(111).mean() / (2 * c.rolling(350).mean())), "media di 2 anni": pd.Series(lc, t) - np.log(c.rolling(730).mean())}
    X5 = {f"{k}: {n}": v for k, x in M.items() for n, v in X.giornaliere(x.to_numpy(float)).items()}
    yield "modelli di prezzo e ciclo", list(X5), np.column_stack([giu(x) for x in X5.values()]), "1d"


# ---------------------------------------------------------------- modelli già addestrati su altre serie
def oracoli(b: B.Banco, lavoro: Path):
    """Previsioni salvate da `oracoli.py` (ambiente a parte). Colonne: mediana prevista del logaritmo del prezzo, meno l'ultimo, a 1, 2, ... candele."""
    for f in sorted(lavoro.glob("oracolo_*.npz")):
        z = np.load(f)
        nome, passo, M = str(z["nome"]), str(z["passo"]), z["mediana"]
        if len(M) != len(b.t[passo]) or z["t0"] != b.t[passo][0].value:
            raise ValueError(f"{f.name}: griglia diversa")
        X = {}
        for h in range(1, M.shape[1] + 1):
            if h in (1, 2, 3, 6, 7):
                s = segno(M[:, h - 1])
                X[f"{nome}, a {h} candele da {passo}"] = liscia(s, h)
                q = pd.Series(np.abs(M[:, h - 1])).rolling(500, min_periods=100).quantile(0.7).to_numpy()
                with np.errstate(invalid="ignore"):
                    X[f"{nome}, a {h} candele da {passo}, solo se convinto"] = liscia(np.where(np.abs(M[:, h - 1]) > q, s, 0), h)
        yield "modelli già addestrati", list(X), np.column_stack(list(X.values())), passo
