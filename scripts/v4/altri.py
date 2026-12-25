"""Backtest V4, B (giorni di eventi noti) e C (valore economico delle regole di V3)."""

from __future__ import annotations

import hashlib

import tocchi as T  # noqa: I001  (imposta i percorsi)
import numpy as np
import pandas as pd

import cicli as CI
import condizioni as K
import statistica as st

REPO = T.QUI.parent.parent
FILE = {"fomc": "data/external/eventi/fomc_meetings.csv", "calendario": "data/external/eventi/calendario_btc.csv"}
EVENTI = ("fomc", "scadenza_opzioni_deribit", "scadenza_futures_cme", "fine_mese", "borsa_usa_chiusa")
FINE = "2025-12-07"


def testo(nome: str) -> str:
    """Solo le righe fino al 07/12/2025, testo originale."""
    r = (REPO / FILE[nome]).read_text().splitlines()
    return "\n".join([r[0], *[x for x in r[1:] if x[:10] <= FINE]]) + "\n"


def impronte() -> dict:
    return {k: {"file": v, "sha256": hashlib.sha256(testo(k).encode()).hexdigest(), "hash_di": f"intestazione e righe con date <= {FINE}"} for k, v in FILE.items()}


def giorni() -> dict[str, pd.DatetimeIndex]:
    import io
    f, c = pd.read_csv(io.StringIO(testo("fomc"))), pd.read_csv(io.StringIO(testo("calendario")))
    g = {"fomc": f["date"]} | {k: c.loc[c["event"] == k, "date"] for k in EVENTI[1:]}
    return {k: pd.DatetimeIndex(pd.to_datetime(v.unique()), tz="UTC") for k, v in g.items()}


def eventi(d: pd.DataFrame, S: int = 10_000, seme: int = 41) -> pd.DataFrame:
    """La candela del giorno g chiude all'istante g+1: la previsione è quella nota alla chiusura del giorno prima."""
    s = T.scale(d)["GARCH"][1]
    r = np.log(d["close"]).diff().to_numpy()
    q = pd.DataFrame({"mossa": r ** 2 / np.r_[np.nan, s[:-1]] ** 2, "su": (r > 0).astype(float)}, index=d.index - pd.Timedelta(days=1))
    q = q[q.index >= T.VALUTAZIONE].dropna()
    tri = np.searchsorted([2020, 2023], q.index.year, side="right")
    strato, g, righe = tri * 7 + q.index.dayofweek, np.random.default_rng(seme), []
    for nome, date in giorni().items():
        e = q.index.isin(date)
        gruppi = [(i, int(e[i].sum())) for i in (np.flatnonzero(strato == k) for k in np.unique(strato[e])) if 0 < e[i].sum() < len(i)]
        for cosa in ("mossa", "su"):
            x = q[cosa].to_numpy()
            diff = lambda i, m, somma: somma - m * (x[i].sum() - somma) / (len(i) - m)  # noqa: B023, E731  eventi meno attesi dagli altri giorni dello strato
            tot, veri = sum(m for _, m in gruppi), [diff(i, m, x[i][e[i]].sum()) for i, m in gruppi]
            o, nulli = sum(veri) / tot, np.zeros(S)
            for i, m in gruppi:                                                # m giorni a caso dello stesso strato
                nulli += diff(i, m, x[i][np.argsort(g.random((S, len(i))), axis=1)[:, :m]].sum(1)) / tot
            media = sum(x[i][e[i]].sum() for i, _ in gruppi) / tot
            r1 = {"evento": nome, "misura": cosa, "giorni": tot, "negli_eventi": media, "altri_giorni": media - o, "differenza": o, "p": (1 + (np.abs(nulli) >= abs(o)).sum()) / (S + 1)}
            for j, n in enumerate(st.PERIODI):
                w = [(v, m) for v, (i, m) in zip(veri, gruppi) if tri[i[0]] == j]
                r1[f"diff_{n}"] = sum(v for v, _ in w) / sum(m for _, m in w) if w else np.nan
            righe.append(r1)
    t = pd.DataFrame(righe)
    t["p_holm"] = st.holm(t["p"])
    per = t[[f"diff_{n}" for n in st.PERIODI]]
    t["promosso"] = (t["p_holm"] < 0.05) & ((per > 0).all(axis=1) | (per < 0).all(axis=1))
    return t


def posizioni(d: pd.DataFrame) -> dict[str, np.ndarray]:
    lc, t = np.log(d["close"].to_numpy()), d.index
    z = d["close"].to_numpy()
    m = pd.Series(z).rolling(50)
    forte = ((z - m.mean()) / m.std() > 2).to_numpy()
    return {"ciclo 90 giorni": CI.analogo(lc, t, 90) > 0, "ciclo 180 giorni": CI.analogo(lc, t, 180) > 0,
            "forza, 14 giorni": pd.Series(forte.astype(float)).rolling(14, min_periods=1).max().to_numpy() > 0, "comprare e tenere": np.ones(len(z), bool)}


def conto(p: np.ndarray, r: np.ndarray, costo: float) -> np.ndarray:
    """Rendimenti giornalieri netti. p[t] decisa alla chiusura t, vale per il rendimento t -> t+1."""
    p = p.astype(float)
    return p * r - costo * np.abs(np.diff(np.r_[0.0, p]))


def metriche(x: np.ndarray) -> dict:
    v = np.cumprod(1 + x)
    return {"annuo_pct": 100 * (v[-1] ** (365 / len(x)) - 1), "volatilita_pct": 100 * x.std() * np.sqrt(365), "sharpe": x.mean() / x.std() * np.sqrt(365) if x.std() > 0 else np.nan,
            "perdita_massima_pct": 100 * (v / np.maximum.accumulate(np.r_[1.0, v])[1:] - 1).min()}


def economia(d: pd.DataFrame) -> pd.DataFrame:
    c, t = d["close"].to_numpy(), d.index
    r = np.r_[c[1:] / c[:-1] - 1, np.nan]
    v = (t >= T.VALUTAZIONE) & np.isfinite(r)
    righe = []
    for nome, p in posizioni(d).items():
        for costo in (0.001, 0.003):
            x = conto(p[v], r[v], costo)
            o = metriche(x)
            q = {"regola": nome, "costo_pct": 100 * costo, "giorni": int(v.sum()), "investito_pct": 100 * p[v].mean(), "operazioni": int(np.abs(np.diff(np.r_[0, p[v].astype(int)])).sum()), **o}
            if not p[v].all():
                n = v.sum()
                f = np.array([metriche(conto(np.roll(p[v], k), r[v], costo))["sharpe"] for k in range(30, n - 30)])
                q |= {"sharpe_spostate_mediana": np.median(f), "sharpe_spostate_95": np.quantile(f, 0.95), "p": (1 + (f >= o["sharpe"]).sum()) / (len(f) + 1)}
            for k, (a, b) in st.PERIODI.items():
                w = (t[v] >= pd.Timestamp(a, tz="UTC")) & (t[v] < pd.Timestamp(b, tz="UTC"))
                q[f"annuo_{k}"], q[f"perdita_{k}"] = metriche(x[w])["annuo_pct"], metriche(x[w])["perdita_massima_pct"]
            righe.append(q)
    z = pd.DataFrame(righe)
    for costo in z["costo_pct"].unique():
        w = (z["costo_pct"] == costo) & z["p"].notna()
        z.loc[w, "p_holm"] = st.holm(z.loc[w, "p"])
    return z
