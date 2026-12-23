"""Esperimento A: regole trovate nel passato e provate nel futuro.

Per ogni orizzonte si contano TUTTE le combinazioni di una, due o tre condizioni. A inizio trimestre si tengono le
regole che nel passato hanno azzeccato almeno il 70% e battuto il tasso di base di almeno 5 punti; si usano le 25 più
solide nel trimestre dopo. Il confronto onesto è con mercati finti senza direzione prevedibile, passati per la stessa ricerca.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import condizioni as K

SOGLIA, MARGINE, QUANTE = 0.70, 0.05, 25
INIZIO, VALUTAZIONE = pd.Timestamp("2012-01-01", tz="UTC"), pd.Timestamp("2017-01-01", tz="UTC")
DAL_2022 = pd.Timestamp("2022-01-01", tz="UTC")
FINESTRE = {"tutto il passato": None, "ultimi 4 anni": 1461}
PERIODI = (("2017-19", "2017-01-01", "2020-01-01"), ("2020-22", "2020-01-01", "2023-01-01"), ("2023-25", "2023-01-01", "2026-01-01"))
DIVISIONI = {"cerca 2012-21, prova 2022-25": ("2012-01-01", "2022-01-01", "2026-01-01"), "cerca 2022-23, prova 2024-25": ("2022-01-01", "2024-01-01", "2026-01-01")}


def minimo(h: int) -> int:
    return max(40, 3 * h)


def trimestri(t: pd.DatetimeIndex) -> np.ndarray:
    q = pd.date_range(VALUTAZIONE, t[-1], freq="QS", tz="UTC")
    return np.append(t.searchsorted(q), len(t))


def scegli(N, U, p, h):
    """Indici, verso e percentuale passata delle regole ammesse, le più solide prima."""
    with np.errstate(invalid="ignore", divide="ignore"):
        f = U / N
        su = (f >= SOGLIA) & (f - p >= MARGINE)
        giu = (1 - f >= SOGLIA) & (p - f >= MARGINE)
        z = np.where((su | giu) & (N >= minimo(h)), np.abs(f - p) * np.sqrt(N), 0)
    k = np.argpartition(-z, min(QUANTE, len(z) - 1))[:QUANTE]
    k = k[np.lexsort((k, -z[k]))]
    k = k[z[k] > 0]
    return k, np.where(su[k], 1, -1), np.where(su[k], f[k], 1 - f[k]), int((z > 0).sum())


class Conta:
    """Conteggi di presenze (N) e rialzi (U) per regola, sommati su tratti di righe. ordine: 1, 2 o 3 condizioni."""

    def __init__(self, C: np.ndarray, ordine: int):
        self.C, self.o, k = C.astype(np.float32), ordine, C.shape[1]
        self.i, self.j = np.triu_indices(k)
        if ordine == 3:
            self.m = (np.arange(k)[None, :] >= self.j[:, None]).ravel()

    def tratto(self, y, a, b):
        c, v = self.C[a:b], y[a:b].astype(np.float32)
        if self.o == 1:
            return c.sum(0).astype(np.float64), (v @ c).astype(np.float64)
        if self.o == 2:
            return (c.T @ c)[self.i, self.j].astype(np.float64), ((c * v[:, None]).T @ c)[self.i, self.j].astype(np.float64)
        P = (c[:, self.i] * c[:, self.j]).T
        return (P @ c).ravel()[self.m], (P @ (c * v[:, None])).ravel()[self.m]

    def attive(self, k, a, b):
        """Righe a..b, una colonna per regola scelta."""
        if self.o == 1:
            return self.C[a:b][:, k] > 0
        if self.o == 2:
            return (self.C[a:b][:, self.i[k]] * self.C[a:b][:, self.j[k]]) > 0
        p, z = np.divmod(np.flatnonzero(self.m)[k], self.C.shape[1])
        return (self.C[a:b][:, self.i[p]] * self.C[a:b][:, self.j[p]] * self.C[a:b][:, z]) > 0

    def nome(self, k, nomi):
        if self.o == 1:
            return nomi[k]
        if self.o == 2:
            return " + ".join(dict.fromkeys((nomi[self.i[k]], nomi[self.j[k]])))
        p, z = divmod(int(np.flatnonzero(self.m)[k]), self.C.shape[1])
        return " + ".join(dict.fromkeys((nomi[self.i[p]], nomi[self.j[p]], nomi[z])))


def cammina(conta: Conta, y: np.ndarray, t: pd.DatetimeIndex, h: int, giorni: int | None):
    """Previsioni -1/0/+1, percentuale promessa e numero di regole ammesse, trimestre per trimestre."""
    n, Q, a0 = len(t), trimestri(t), t.searchsorted(INIZIO)
    pred, prom, amm = np.zeros(n), np.full(n, np.nan), []
    fino = [max(q - h + 1, a0) for q in Q[:-1]]                                # righe con esito già noto all'inizio del trimestre
    da = [a0 if giorni is None else max(a0, q - giorni) for q in Q[:-1]]
    tagli = sorted({a0, *fino, *da})
    pre, N, U = {a0: (0.0, 0.0)}, 0.0, 0.0
    tieni = set(da) | set(fino)
    for a, b in zip(tagli[:-1], tagli[1:]):
        x, z = conta.tratto(y, a, b)
        N, U = N + x, U + z
        if b in tieni:
            pre[b] = (N, U)
            for x in [x for x in pre if x < b and x != a0 and not any(s == x and f >= b for s, f in zip(da, fino))]:
                del pre[x]                                                     # conteggi che non servono più
        for q, qf, f, s in zip(Q[:-1], Q[1:], fino, da):
            if f != b or f - s < 365:
                continue
            Nq, Uq = pre[f][0] - pre[s][0], pre[f][1] - pre[s][1]
            k, v, pr, m = scegli(Nq, Uq, y[s:f].mean(), h)
            amm.append(m)
            if len(k):
                A = conta.attive(k, q, qf)
                voti = A @ v
                pred[q:qf] = np.sign(voti)
                giuste = A & (v == np.sign(voti)[:, None])
                with np.errstate(invalid="ignore", divide="ignore"):
                    prom[q:qf] = np.where(voti != 0, (giuste * pr).sum(1) / giuste.sum(1), np.nan)
    return pred, prom, (float(np.mean(amm)) if amm else 0.0)


def indipendenti(i: np.ndarray, h: int) -> np.ndarray:
    """Sottoinsieme di posizioni a distanza di almeno h giorni."""
    out, ultimo = [], -10**9
    for k in i:
        if k - ultimo >= h:
            out.append(k)
            ultimo = k
    return np.array(out, int)


def punteggio(pred, y, t, h, da=VALUTAZIONE, a=None) -> dict:
    """Percentuale azzeccata e vantaggio su chi fa le stesse chiamate su/giù in giorni a caso dello stesso periodo."""
    m = (t >= da) & np.isfinite(y) & ((t < a) if a is not None else True)
    e = m & (pred != 0)
    if not e.any():
        return {"n": 0, "n_indip": 0, "copertura": 0.0, "azzeccate": np.nan, "atteso_a_caso": np.nan, "vantaggio": 0.0, "quota_su": np.nan, "sempre_su": y[m].mean() if m.any() else np.nan}
    ok, p, s = (pred[e] > 0) == (y[e] > 0), y[m].mean(), (pred[e] > 0).mean()
    att = s * p + (1 - s) * (1 - p)
    return {"n": int(e.sum()), "n_indip": len(indipendenti(np.flatnonzero(e), h)), "copertura": e.sum() / m.sum(), "azzeccate": ok.mean(), "atteso_a_caso": att,
            "vantaggio": ok.mean() - att, "quota_su": s, "sempre_su": p}


def celle(d: pd.DataFrame, C: np.ndarray, terne: bool = True):
    """Tutte le ricerche: finestra x complessità x orizzonte."""
    c, t = d["close"].to_numpy(), d.index
    for o in (1, 2, 3) if terne else (1, 2):
        conta = Conta(C, o)
        for h in K.ORIZZONTI:
            y = K.esito(c, h)
            for nome, g in FINESTRE.items():
                yield (nome, o, h), y, cammina(conta, np.nan_to_num(y), t, h, g)


def esegui(d: pd.DataFrame, C: pd.DataFrame, terne: bool = True) -> pd.DataFrame:
    t, righe = d.index, []
    for (f, o, h), y, (pred, prom, amm) in celle(d, C.to_numpy(), terne):
        r = {"finestra": f, "condizioni": o, "h": h, **punteggio(pred, y, t, h)}
        e = (pred != 0) & np.isfinite(y) & (t >= VALUTAZIONE)
        r |= {"promesse": np.nanmean(prom[e]) if e.any() else np.nan, "regole_ammesse_medie": amm}
        r |= {f"dal2022_{k}": v for k, v in punteggio(pred, y, t, h, DAL_2022).items() if k in ("n", "n_indip", "azzeccate", "vantaggio", "sempre_su")}
        for n, a, b in PERIODI:
            z = punteggio(pred, y, t, h, pd.Timestamp(a, tz="UTC"), pd.Timestamp(b, tz="UTC"))
            r |= {f"azz_{n}": z["azzeccate"], f"vant_{n}": z["vantaggio"], f"nind_{n}": z["n_indip"]}
        righe.append(r)
    return pd.DataFrame(righe)


def divisione(d: pd.DataFrame, C: pd.DataFrame, migliori: int = 10):
    """Cerca in un periodo, prova nel successivo, senza aggiornare. Fino a due condizioni, orizzonti fino a 90 giorni."""
    c, t, conta = d["close"].to_numpy(), d.index, Conta(C.to_numpy(), 2)
    nomi, somma, elenco = list(C.columns), [], []
    for nome, (a, b, z) in DIVISIONI.items():
        ia, ib, iz = (t.searchsorted(pd.Timestamp(x, tz="UTC")) for x in (a, b, z))
        for h in [h for h in K.ORIZZONTI if h <= 90]:
            y = np.nan_to_num(K.esito(c, h))
            N, U = conta.tratto(y, ia, ib - h + 1)
            M, W = conta.tratto(y, ib, min(iz, len(t) - h))
            if ib - h + 1 <= ia or min(iz, len(t) - h) <= ib:
                raise ValueError("Storia troppo corta per la divisione")
            p, q = y[ia:ib - h + 1].mean(), y[ib:min(iz, len(t) - h)].mean()
            with np.errstate(invalid="ignore", divide="ignore"):
                f, g = U / N, W / M
            su, giu = (f >= SOGLIA) & (f - p >= MARGINE), (1 - f >= SOGLIA) & (p - f >= MARGINE)
            buone = (su | giu) & (N >= minimo(h))
            prova = buone & (M >= 20)
            r = np.where(su, g, 1 - g)
            base = np.where(su, q, 1 - q)
            somma.append({"divisione": nome, "h": h, "regole_con_dati": int((N >= minimo(h)).sum()), "al_70_nel_passato": int(buone.sum()), "provate_dopo": int(prova.sum()),
                          "azzeccate_prima": np.where(su, f, 1 - f)[prova].mean() if prova.any() else np.nan, "azzeccate_dopo": r[prova].mean() if prova.any() else np.nan,
                          "base_dopo": base[prova].mean() if prova.any() else np.nan, "quota_ancora_al_70": (r[prova] >= SOGLIA).mean() if prova.any() else np.nan})
            s = np.where(prova, np.abs(f - p) * np.sqrt(N), 0)
            for k in np.argsort(-s, kind="stable")[:migliori]:
                if s[k] > 0:
                    elenco.append({"divisione": nome, "h": h, "regola": conta.nome(k, nomi), "verso": "su" if su[k] else "giù", "n_prima": int(N[k]), "prima": f[k] if su[k] else 1 - f[k],
                                   "n_dopo": int(M[k]), "dopo": r[k], "base_dopo": base[k]})
    return pd.DataFrame(somma), pd.DataFrame(elenco)


def finto(arg):
    """Un mercato finto intero, stessa ricerca. Ritorna vantaggi e percentuali per cella."""
    d, uff, seme, terne = arg
    x = K.segno_casuale(d, seme)
    C = K.condizioni(K.caratteristiche(x, uff))
    r = esegui(x, C, terne)
    s, _ = divisione(x, C, 1)
    return r[["vantaggio", "dal2022_vantaggio", "azzeccate", "n"]].to_numpy(float), s[["al_70_nel_passato", "azzeccate_dopo", "quota_ancora_al_70"]].to_numpy(float)


def giudica(r: pd.DataFrame, V: np.ndarray) -> pd.DataFrame:
    """V: mercati finti x celle. p singolo e p corretto per tutte le celle (massimo standardizzato)."""
    s = V.std(0)
    s = np.where(s > 0, s, np.inf)
    o = r["vantaggio"].to_numpy()
    r = r.assign(finti_95=np.quantile(V, 0.95, axis=0), p=(1 + (V >= o).sum(0)) / (len(V) + 1))
    r["p_corretto"] = np.where(r["n"] > 0, (1 + ((V / s).max(1)[:, None] >= o / s).sum(0)) / (len(V) + 1), 1.0)
    per = [n for n, *_ in PERIODI]
    stabile = np.all([(r[f"vant_{n}"] > 0) | (r[f"nind_{n}"] < 10) for n in per], axis=0)
    al60 = np.all([(r[f"azz_{n}"] >= 0.6) | (r[f"nind_{n}"] < 10) for n in per], axis=0)
    r["informativa"] = (r["p_corretto"] < 0.05) & stabile & (r["n_indip"] >= 30)
    r["obiettivo_70"] = r["informativa"] & (r["azzeccate"] >= SOGLIA) & al60
    return r
