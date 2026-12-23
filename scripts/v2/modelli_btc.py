"""Esperimenti 4 e 5 (parte storica): i modelli BTC già presenti e l'apporto dei blocchi ricavati dal solo prezzo.

4A  Power Law, Stock-to-Flow, Rainbow HPR, Cycle Repeat ristimati a ogni data con le sole chiusure note,
    contro il prezzo invariato. Stesse formule di models/run.py; per S2F l'offerta viene dal calendario del
    protocollo (vedi `offerta`), perché la serie on-chain non ha vintage storici.
4B  La distanza da SMA200 (Mayer) e dalla Power Law aggiunge qualcosa a un modello di solo prezzo?
5   Stesso schema, stesso campione, per i livelli tecnici.
Realized Price/MVRV e Mining Difficulty non hanno vintage prima del 18/11/2026: solo valutazione prospettica.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

import backtest_model as M
import backtest_signals as S
import statistica as st
import volatilita as V

GENESIS = date(2009, 1, 3)
HALVING = tuple(map(date.fromisoformat, ("2012-11-28", "2016-07-09", "2020-05-11", "2024-04-20")))
RITARDO = 1461
MODELLI = ("POWER_LAW", "S2F", "RAINBOW", "CYCLE")
BLOCCHI = {"+ Mayer": ["mayer"], "+ Power Law": ["power_law"], "+ livelli": ["livelli"], "+ tutti": ["mayer", "power_law", "livelli"]}
CODA = 0.10


def eta(giorni: pd.DatetimeIndex) -> np.ndarray:
    return (giorni - pd.Timestamp(GENESIS, tz="UTC")).days.to_numpy(float)


def offerta(giorni: pd.DatetimeIndex) -> np.ndarray:
    """BTC emessi secondo il protocollo, noti quel giorno: blocchi certi fino all'ultimo halving, poi 144 al giorno."""
    h = pd.DatetimeIndex([pd.Timestamp(GENESIS)] + [pd.Timestamp(x) for x in HALVING], tz="UTC")
    k = h.searchsorted(giorni, side="right") - 1
    nell_epoca = np.minimum(144.0 * (giorni - h[k]).days.to_numpy(), 209_999)
    premio = 50.0 / 2.0 ** np.arange(len(h))
    prima = np.r_[0, np.cumsum(210_000 * premio)][k]
    return prima + nell_epoca * premio[k]


def ols_crescente(x: np.ndarray, y: np.ndarray, minimo: int = 1000) -> tuple[np.ndarray, np.ndarray]:
    """Intercetta e pendenza della regressione di y su x con le sole osservazioni fino a i, per ogni i."""
    x0, y0 = x[0], y[0]
    u, w = x - x0, y - y0
    n = np.arange(1, len(x) + 1)
    su, sw, suu, suw = (np.cumsum(v) for v in (u, w, u * u, u * w))
    with np.errstate(invalid="ignore", divide="ignore"):
        b = (suw - su * sw / n) / (suu - su * su / n)
    a = sw / n - b * su / n + y0 - b * x0
    a[:minimo - 1], b[:minimo - 1] = np.nan, np.nan
    return a, b


def previsioni_prezzo(close: pd.Series) -> dict[int, pd.DataFrame]:
    """log del prezzo previsto da ogni modello, emesso alla chiusura t per la chiusura t+h."""
    g = close.index - pd.Timedelta(days=1)                    # giorno UTC chiuso
    lc, la = np.log(close.to_numpy()), np.log(eta(g))
    pa, pb = ols_crescente(la, lc)
    s2f = np.log(offerta(g) / (offerta(g) - offerta(g - pd.Timedelta(days=365))))
    sa, sb = ols_crescente(s2f, lc)
    ra, rb = np.full(len(g), np.nan), np.full(len(g), np.nan)
    pos = [g.get_loc(pd.Timestamp(x, tz="UTC")) for x in HALVING if pd.Timestamp(x, tz="UTC") in g]
    for k in range(3, len(pos) + 1):                          # la regressione originale richiede almeno tre halving
        b, a = np.polyfit(la[pos[:k]], lc[pos[:k]], 1)
        ra[pos[k - 1]:], rb[pos[k - 1]:] = a, b
    out = {}
    for h in V.ORIZZONTI:
        lf = np.log(eta(g) + h)
        cyc = pd.Series(lc).shift(RITARDO - h).to_numpy() - pd.Series(lc).shift(RITARDO).to_numpy()
        out[h] = pd.DataFrame({"R": np.log(close.shift(-h) / close).to_numpy(), "lc": lc, "POWER_LAW": pa + pb * lf, "S2F": sa + sb * s2f,
                               "RAINBOW": ra + rb * lf, "CYCLE": lc + cyc, "momento": np.sign(lc - pd.Series(lc).shift(h).to_numpy())}, index=close.index)
    return out


def valuta_prezzo(prev: dict[int, pd.DataFrame], B: int = st.REPLICHE) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Perdita: errore quadratico sul log del prezzo, contro prezzo invariato. Famiglia: 4 modelli x 3 orizzonti."""
    met, conf = [], []
    for h, f in prev.items():
        f = f[(f.index >= st.VALUTAZIONE) & f["R"].notna()]
        for m in MODELLI:
            g = f[f[m].notna()]
            e1, e0 = g["R"] - (g[m] - g["lc"]), g["R"]
            P0, PT, PF = np.exp(g["lc"]), np.exp(g["lc"] + g["R"]), np.exp(g[m])
            su, mom = g["R"] > 0, g["momento"] != 0
            met.append({"h": h, "modello": m, "n": len(g), "copertura": len(g) / len(f), "dal": g.index[0].date().isoformat(),
                        "mae_usd": (PT - PF).abs().mean(), "mae_usd_invariato": (PT - P0).abs().mean(),
                        "rmse_usd": np.sqrt(((PT - PF) ** 2).mean()), "rmse_usd_invariato": np.sqrt(((PT - P0) ** 2).mean()),
                        "mae_pct": 100 * ((PF - PT).abs() / PT).mean(), "mae_pct_invariato": 100 * ((P0 - PT).abs() / PT).mean(),
                        "r2_oos": 1 - (e1 ** 2).sum() / (e0 ** 2).sum(), "hit": ((g[m] > g["lc"]) == su).mean(), "hit_sempre_su": su.mean(),
                        "hit_momento": ((g["momento"] > 0) == su)[mom].mean(), "quota_previsioni_su": (g[m] > g["lc"]).mean(),
                        "scarto_mediano_pct": 100 * (np.exp((g[m] - g["lc"]).median()) - 1)})
            t = st.tabella(pd.DataFrame({m: e0 ** 2 - e1 ** 2}), h, B)
            conf.append(t.rename_axis("modello").reset_index().assign(h=h, benchmark="prezzo invariato"))
    conf = pd.concat(conf, ignore_index=True)
    conf["p_holm"] = st.holm(conf["p"])
    conf["promosso"] = st.promosso(conf)
    return pd.DataFrame(met), conf


# ------------------------------------------------------------------ blocchi informativi
def caratteristiche(d: pd.DataFrame) -> dict[str, pd.DataFrame]:
    c, lr = d["close"], np.log(d["close"]).diff()
    g = c.index - pd.Timedelta(days=1)
    la = np.log(eta(g))
    a, b = ols_crescente(la, np.log(c.to_numpy()), 800)          # disponibile prima del 2014, inizio dell'addestramento
    x = pd.DataFrame({k: 0.5 * np.log(V.rv(lr ** 2, n).clip(lower=V.PAVIMENTO)) for k, n in (("v1", 1), ("v7", 7), ("v30", 30))})
    return {"prezzo": pd.DataFrame({"r1": lr, "r7": np.log(c / c.shift(7)), "r30": np.log(c / c.shift(30)), "r90": np.log(c / c.shift(90)),
                                    "vol30": x["v30"], "volr": x["v7"] - x["v30"]}),
            "vol": x, "coda": x[["v7", "v30"]],
            "mayer": pd.DataFrame({"mayer": np.log(c / S.sma(c, 200))}),
            "power_law": pd.DataFrame({"power_law": np.log(c.to_numpy()) - (a + b * la)}, index=c.index),
            "livelli": M.level_features(d).assign(dd_ath=np.log(c / d["high"].cummax()))}


def logistica(X: np.ndarray, y: np.ndarray, lam: float = 10.0) -> np.ndarray:
    """Regressione logistica con penalità fissa (intercetta esclusa), Newton."""
    X = np.c_[np.ones(len(X)), X]
    R = lam * np.eye(X.shape[1])
    R[0, 0] = 0

    def perdita(w):
        z = X @ w
        return np.logaddexp(0, z).sum() - y @ z + 0.5 * w @ R @ w

    w = np.zeros(X.shape[1])
    m = np.clip(y.mean(), 1e-4, 1 - 1e-4)
    w[0] = np.log(m / (1 - m))
    f = perdita(w)
    for _ in range(50):
        p = 1 / (1 + np.exp(-np.clip(X @ w, -35, 35)))
        H = (X * np.maximum(p * (1 - p), 1e-9)[:, None]).T @ X + R
        dw = np.linalg.solve(H, X.T @ (y - p) - R @ w)
        passo = 1.0
        while perdita(w + passo * dw) > f and passo > 1e-6:      # dimezza il passo finché la perdita scende
            passo /= 2
        w = w + passo * dw
        f0, f = f, perdita(w)
        if f0 - f < 1e-9:
            break
    return w


def cammina_logistica(X: pd.DataFrame, y: pd.Series, h: int, min_train: int = M.MIN_TRAIN) -> pd.DataFrame:
    """Walk-forward con ristima ogni 30 giorni e soli esiti maturati (stesso vuoto di h+1 giorni del ridge)."""
    t, Z, Y = X.index, X.to_numpy(float), y.reindex(X.index).to_numpy(float)
    noto, pred, base, ultimo, w = t + pd.Timedelta(days=h + 1), np.full(len(t), np.nan), np.full(len(t), np.nan), None, None
    for i, ts in enumerate(t):
        if ultimo is None or ts - ultimo >= pd.Timedelta(days=M.REFIT):
            tr = np.flatnonzero((noto <= ts) & np.isfinite(Y))
            if len(tr) < min_train:
                continue
            W = M.scale_on(Z, tr)
            w, m, ultimo = logistica(W[tr], Y[tr]), Y[tr].mean(), ts
        pred[i], base[i] = 1 / (1 + np.exp(-(w[0] + W[i] @ w[1:]))), m
    return pd.DataFrame({"y": Y, "pred": pred, "base": base}, index=t).dropna()


def bersagli(d: pd.DataFrame, h: int) -> dict[str, pd.Series]:
    lc = np.log(d["close"])
    R = lc.shift(-h) - lc
    soglia = R.shift(h).expanding(min_periods=365).quantile(CODA)      # decimo percentile dei soli rendimenti maturati (dal 2011)
    coda = (R < soglia).astype(float).where(R.notna() & soglia.notna())
    return {"rendimento": R, "volatilita": 0.5 * np.log(V.bersaglio(lc.diff() ** 2, h).clip(lower=V.PAVIMENTO)), "coda": coda}


def blocchi(d: pd.DataFrame) -> dict[tuple, pd.DataFrame]:
    """Per (bersaglio, h): esito, benchmark ingenuo, previsione base e base + ciascun blocco, stesse date."""
    F = caratteristiche(d)
    tutto = pd.concat(F, axis=1)
    idx = tutto.index[(tutto.index >= V.ADDESTRA_DA) & tutto.notna().all(axis=1)]
    out = {}
    for h in V.ORIZZONTI:
        for nome, y in bersagli(d, h).items():
            base = {"rendimento": "prezzo", "volatilita": "vol", "coda": "coda"}[nome]
            cam = cammina_logistica if nome == "coda" else M.walk_forward
            r = {"base": cam(F[base].loc[idx], y, h)}
            for b, k in BLOCCHI.items():
                r[b] = cam(pd.concat([F[base], *(F[j] for j in k)], axis=1).loc[idx], y, h)
            f = pd.DataFrame({"y": r["base"]["y"], "ingenuo": 0.0 if nome == "rendimento" else r["base"]["base"],
                              **{k: v["pred"] for k, v in r.items()}}).dropna()
            out[(nome, h)] = f[f.index >= st.VALUTAZIONE]
    return out


def valuta_blocchi(prev: dict[tuple, pd.DataFrame], B: int = st.REPLICHE) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Famiglia A: 4 blocchi x 3 bersagli x 3 orizzonti contro la base. Famiglia B: 5 modelli di rendimento x 3 contro prezzo invariato."""
    a, b = [], []
    for (nome, h), f in prev.items():
        L = f.drop(columns="y").rsub(f["y"], axis=0) ** 2
        D = pd.DataFrame({k: L["base"] - L[k] for k in BLOCCHI})
        a.append(st.tabella(D, h, B).rename_axis("modello").reset_index().assign(
            bersaglio=nome, h=h, benchmark="base", riduzione_pct=lambda t: 100 * t["diff"] / L["base"].mean(),
            base_vs_ingenuo_pct=100 * (1 - L["base"].mean() / L["ingenuo"].mean())))
        if nome == "rendimento":
            D = pd.DataFrame({k: L["ingenuo"] - L[k] for k in ("base", *BLOCCHI)})
            b.append(st.tabella(D, h, B).rename_axis("modello").reset_index().assign(
                bersaglio=nome, h=h, benchmark="prezzo invariato", riduzione_pct=lambda t: 100 * t["diff"] / L["ingenuo"].mean()))
    a, b = pd.concat(a, ignore_index=True), pd.concat(b, ignore_index=True)
    for t in (a, b):
        t["p_holm"] = st.holm(t["p"])
        t["promosso"] = st.promosso(t)
    return a, b
