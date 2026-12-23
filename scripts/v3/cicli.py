"""Esperimento C: massimi e minimi di ciclo, e direzione a mesi e anni.

Epoca = da un halving al successivo. Massimo = chiusura più alta dell'epoca. Minimo = chiusura più bassa tra il massimo e
l'halving dopo. Definizioni meccaniche, uguali per tutti i cicli e per i mercati finti. Ogni previsione usa solo le epoche concluse prima.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import condizioni as K
import ricerca as R

ORIZZONTI = (30, 90, 180, 365, 730)


def estremi(lc: np.ndarray, t: pd.DatetimeIndex) -> np.ndarray:
    """lc: (percorsi x giorni). Ritorna (percorsi x epoche x 2): giorni halving->massimo e massimo->minimo. Ultima epoca troncata ai dati."""
    lc = np.atleast_2d(lc)
    H = np.append(t.searchsorted(K.HALVING), len(t))
    out = np.zeros((len(lc), len(H) - 1, 2), int)
    for k, (a, b) in enumerate(zip(H[:-1], H[1:])):
        w = lc[:, a:b]
        i = w.argmax(1)
        z = np.where(np.arange(b - a)[None, :] >= i[:, None], w, np.inf)
        out[:, k, 0], out[:, k, 1] = i, z.argmin(1) - i
    return out


def percorsi_finti(c: np.ndarray, S: int, seme: int = 7) -> np.ndarray:
    lc = np.log(c)
    r, g = np.diff(lc), np.random.default_rng(seme)
    m = r.mean()
    s = g.integers(0, 2, (S, len(r)), dtype=np.int8) * 2 - 1
    return (np.c_[np.zeros(S), np.cumsum(m + s * (r - m), 1)] + lc[0]).astype(np.float32)


def tempi(d: pd.DataFrame, S: int = 10_000):
    """Regolarità dei tempi, previsione di ogni ciclo con i soli cicli precedenti, confronto con mercati finti."""
    c, t = d["close"].to_numpy(), d.index
    v = estremi(np.log(c), t)[0]
    H = np.append(t.searchsorted(K.HALVING), len(t))
    eventi = []
    for k in range(len(v)):
        i, j = H[k] + v[k, 0], H[k] + v[k].sum()
        r = {"epoca": k + 1, "halving": (t[H[k]] - pd.Timedelta(days=1)).date(), "conclusa": k < len(v) - 1, "massimo": (t[i] - pd.Timedelta(days=1)).date(), "prezzo_massimo": round(c[i], 2),
             "giorni_halving_massimo": int(v[k, 0]), "minimo": (t[j] - pd.Timedelta(days=1)).date(), "prezzo_minimo": round(c[j], 2), "giorni_massimo_minimo": int(v[k, 1]), "ribasso_pct": 100 * (c[j] / c[i] - 1)}
        if k:
            a, b = v[:k].mean(0)
            r |= {"previsto_giorni_massimo": a, "errore_massimo": v[k, 0] - a, "previsto_giorni_minimo": b, "errore_minimo": v[k, 1] - b}
        eventi.append(r)
    F = np.concatenate([estremi(percorsi_finti(c, min(1000, S - i), 100 + i), t) for i in range(0, S, 1000)])
    esc = lambda x, k: np.ptp(x[..., :3, k], axis=-1)  # noqa: E731
    e = [esc(v, 0), esc(v, 1)]
    f = [esc(F, 0), esc(F, 1)]
    p = lambda q: float((1 + q.sum()) / (len(F) + 1))  # noqa: E731
    err = lambda x, n, k: np.mean([np.abs(x[..., j, k] - x[..., :j, k].mean(-1)) for j in range(1, n)], axis=0)  # noqa: E731
    righe = [{"prova": "tre cicli chiusi: distanza massima tra i giorni halving-massimo", "osservato": int(e[0]), "mediana_finti": float(np.median(f[0])), "p": p(f[0] <= e[0])},
             {"prova": "tre cicli chiusi: distanza massima tra i giorni massimo-minimo", "osservato": int(e[1]), "mediana_finti": float(np.median(f[1])), "p": p(f[1] <= e[1])},
             {"prova": "le due insieme", "osservato": np.nan, "mediana_finti": np.nan, "p": p((f[0] <= e[0]) & (f[1] <= e[1]))},
             {"prova": "errore medio previsione del massimo, cicli 2-3 (giorni)", "osservato": float(err(v, 3, 0)), "mediana_finti": float(np.median(err(F, 3, 0))), "p": p(err(F, 3, 0) <= err(v, 3, 0))},
             {"prova": "errore medio previsione del minimo, cicli 2-3 (giorni)", "osservato": float(err(v, 3, 1)), "mediana_finti": float(np.median(err(F, 3, 1))), "p": p(err(F, 3, 1) <= err(v, 3, 1))},
             {"prova": "errore medio previsione del massimo, cicli 2-4, il quarto provvisorio (giorni)", "osservato": float(err(v, 4, 0)), "mediana_finti": float(np.median(err(F, 4, 0))), "p": p(err(F, 4, 0) <= err(v, 4, 0))}]
    return pd.DataFrame(eventi), pd.DataFrame(righe)


def analogo(lc: np.ndarray, t: pd.DatetimeIndex, h: int) -> np.ndarray:
    """Segno del rendimento medio, nella stessa fase dei cicli precedenti, sui prossimi h giorni. 0 = nessun ciclo confrontabile."""
    n, H = len(t), t.searchsorted(K.HALVING)
    fase, k = K.fase(t), np.searchsorted(H, np.arange(n), side="right") - 1
    s, m = np.zeros(lc.shape), np.zeros(n)
    for j in range(len(H) - 1):
        q = np.flatnonzero(k > j)
        i = H[j] + fase[q].astype(int)
        ok = i + h <= q
        q, i = q[ok], i[ok]
        s[..., q] += lc[..., i + h] - lc[..., i]
        m[q] += 1
    return np.where(m > 0, np.sign(s), 0)


def calendario(v: np.ndarray, t: pd.DatetimeIndex, h: int) -> np.ndarray:
    """-1 se il centro dei prossimi h giorni cade tra il massimo e il minimo attesi (medie dei cicli chiusi), altrimenti +1."""
    n, H = len(t), t.searchsorted(K.HALVING)
    k, fase = np.searchsorted(H, np.arange(n), side="right") - 1, K.fase(t)
    out = np.zeros((len(v), n))
    for j in range(1, len(H)):
        q = np.flatnonzero(k == j)
        a = v[:, :j, 0].mean(1)[:, None]
        b = a + v[:, :j, 1].mean(1)[:, None]
        x = fase[q][None, :] + h / 2
        out[:, q] = np.where((x >= a) & (x < b), -1, 1)
    return out


def _vantaggio(pred, lc, t, h):
    """Vettoriale sui percorsi: percentuale azzeccata e vantaggio sulle stesse chiamate a caso."""
    m = np.flatnonzero((t >= R.VALUTAZIONE) & (np.arange(len(t)) + h < len(t)))
    y, p = lc[:, m + h] > lc[:, m], pred[:, m]
    e = p != 0
    n = np.maximum(e.sum(1), 1)
    ok = (((p > 0) == y) & e).sum(1) / n
    s, b = ((p > 0) & e).sum(1) / n, y.mean(1)
    return ok, ok - (s * b + (1 - s) * (1 - b)), b, s, e.sum(1)


def direzione(d: pd.DataFrame, S: int = 2000):
    lc, t, righe = np.log(d["close"].to_numpy())[None, :], d.index, []
    F = percorsi_finti(d["close"].to_numpy(), S)
    v, vF = estremi(lc, t), estremi(F, t)
    for nome, fa in (("stessa fase dei cicli passati", lambda x, w, h: analogo(x, t, h)), ("calendario massimo-minimo", lambda x, w, h: calendario(w, t, h))):
        for h in ORIZZONTI:
            a, b, base, su, n = (float(z[0]) for z in _vantaggio(fa(lc, v, h), lc, t, h))
            _, bF, *_ = _vantaggio(fa(F, vF, h), F, t, h)
            pr = fa(lc, v, h)[0]
            y = K.esito(np.exp(lc[0]), h)
            r = {"regola": nome, "h": h, "n": int(n), "n_indip": R.punteggio(pr, y, t, h)["n_indip"], "azzeccate": a, "sempre_su": base, "quota_su": su, "vantaggio": b,
                 "finti_95": float(np.quantile(bF, 0.95)), "p": float((1 + (bF >= b).sum()) / (S + 1))}
            for q, x, z in R.PERIODI:
                r[f"azz_{q}"] = R.punteggio(pr, y, t, h, pd.Timestamp(x, tz="UTC"), pd.Timestamp(z, tz="UTC"))["azzeccate"]
            righe.append(r)
    r = pd.DataFrame(righe)
    r["p_corretto"] = np.minimum(1, r["p"] * len(r))
    return r


def periodi_alternativi(d: pd.DataFrame, h: int = 365) -> pd.DataFrame:
    """La durata di 4 anni è speciale? Stessa regola 'com'è andata P giorni fa (e 2P, 3P...)' con P da 500 a 2000."""
    lc, t = np.log(d["close"].to_numpy()), d.index
    n, i, out = len(lc), np.arange(len(lc)), []
    for P in range(500, 2001, 50):
        s, m = np.zeros(n), np.zeros(n)
        for k in range(1, n // P + 1):
            a = i - k * P
            ok = (a >= 0) & (a + h <= i)
            s[ok] += lc[a[ok] + h] - lc[a[ok]]
            m[ok] += 1
        x = R.punteggio(np.where(m > 0, np.sign(s), 0), K.esito(np.exp(lc), h), t, h)
        out.append({"periodo_giorni": P, "h": h, "n": x["n"], "azzeccate": x["azzeccate"], "sempre_su": x["sempre_su"], "vantaggio": x["vantaggio"]})
    return pd.DataFrame(out)


def tassi_base(d: pd.DataFrame) -> pd.DataFrame:
    """Quante volte il prezzo era più alto dopo h giorni, comprando un giorno qualunque."""
    c, t, out = d["close"], d.index, []
    for h in (*K.ORIZZONTI, 730, 1095, 1461):
        r = (c.shift(-h) / c - 1).dropna()
        for nome, a in (("dal 2012", "2012-01-01"), ("dal 2017", "2017-01-01"), ("dal 2022", "2022-01-01")):
            x = r[r.index >= pd.Timestamp(a, tz="UTC")]
            if len(x):
                out.append({"h": h, "periodo": nome, "n": len(x), "finestre_indip": len(x) / h, "quota_su": (x > 0).mean(), "mediana_pct": 100 * x.median(), "peggiore_pct": 100 * x.min()})
    return pd.DataFrame(out)


SEGNALI = {"prezzo > 2,4 x SMA200 (Mayer)": ("massimo", lambda X: X["sma200"] > np.log(2.4)), "SMA111 > 2 x SMA350 (Pi Cycle)": ("massimo", lambda X: X["pi"] > 0),
           "RSI 14 settimane > 70": ("massimo", lambda X: X["rsi98"] > 70), "sopra Power Law di 0,3": ("massimo", lambda X: X["pl"] > 0.3),
           "da 480 a 570 giorni dall'halving": ("massimo", lambda X: X["fase"].between(480, 570)),
           "prezzo < 0,8 x SMA200 (Mayer)": ("minimo", lambda X: X["sma200"] < np.log(0.8)), "prezzo < SMA1400 (200 settimane)": ("minimo", lambda X: X["sma1400"] < 0),
           "ribasso > 70% dal massimo storico": ("minimo", lambda X: X["dd"] < -0.7), "RSI 14 settimane < 42": ("minimo", lambda X: X["rsi98"] < 42), "sotto Power Law di 0,3": ("minimo", lambda X: X["pl"] < -0.3),
           "da 850 a 960 giorni dall'halving": ("minimo", lambda X: X["fase"].between(850, 960))}


def segnali(d: pd.DataFrame, X: pd.DataFrame) -> pd.DataFrame:
    """Vicino a un massimo: entro un anno il prezzo si dimezza. Vicino a un minimo: entro un anno raddoppia. Contati per epoca."""
    c, t = d["close"], d.index
    fut = c[::-1].rolling(365, min_periods=365)
    giu, su = (fut.min()[::-1].shift(-1) / c <= 0.5), (fut.max()[::-1].shift(-1) / c >= 2)
    noto = fut.min()[::-1].shift(-1).notna()
    ep, out = np.searchsorted(K.HALVING, t, side="right"), []
    for nome, (tipo, f) in SEGNALI.items():
        y, s = (giu if tipo == "massimo" else su), f(X).fillna(False)
        r = {"segnale": nome, "cerca": tipo, "giorni_attivo": int((s & noto).sum()), "azzeccate": y[s & noto].mean(), "tasso_di_base": y[noto].mean()}
        for e in range(5):
            m = s & noto & (ep == e)
            r[f"epoca{e}_giorni"], r[f"epoca{e}_azzeccate"] = int(m.sum()), y[m].mean() if m.any() else np.nan
        out.append(r)
    return pd.DataFrame(out)
