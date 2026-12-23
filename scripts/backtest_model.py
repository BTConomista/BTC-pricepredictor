"""Modello multi-variabile walk-forward: gli stessi elementi, usati insieme, prevedono BTC?

- Obiettivo: rendimento logaritmico BTC/USD a 1 e 7 giorni dall'apertura successiva alla decisione;
  più la volatilità realizzata dei 7 giorni dopo.
- Ridge ristimata ogni 30 giorni su tutta la storia precedente (almeno tre anni), con un vuoto pari
  all'orizzonte tra addestramento e previsione: nessun obiettivo ancora ignoto entra nella stima.
- Standardizzazione e penalità scelte solo sul passato (penalità: ultimo 25% dell'addestramento).
- Confronto: media storica (R² fuori campione, test di Clark-West) e, per la volatilità, il modello HAR.
- I blocchi si aggiungono uno alla volta al solo prezzo, sulla STESSA finestra: così si misura
  quanto porta ciascuno. I derivati hanno una finestra più corta (dal 2020) e un confronto a parte.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import backtest_signals as S
from backtest_engine import COST, EVAL_START, forward_returns, load_bars
from backtest_levels import norm_p

LAMBDAS = np.array([10.0, 100.0, 1000.0, 10000.0, 100000.0])
REFIT, MIN_TRAIN = 30, 3 * 365


def level_features(d: pd.DataFrame) -> pd.DataFrame:
    """Distanza in ATR da supporto e resistenza swing (N=5, ultimi 90 giorni) più vicini, e tocchi recenti."""
    hi, lo = (x.to_numpy() for x in S.swings(d, 5))
    A, C, L, H = S.atr(d).to_numpy(), d["close"].to_numpy(), d["low"].to_numpy(), d["high"].to_numpy()
    out = np.full((len(d), 3), np.nan)
    for i in range(120, len(d)):
        w = np.concatenate([hi[i - 89:i + 1], lo[i - 89:i + 1]])
        w = w[~np.isnan(w)]
        up, dn = w[w > C[i]], w[w <= C[i]]
        out[i, 0] = min((up.min() - C[i]) / A[i], 10) if len(up) else 10
        out[i, 1] = min((C[i] - dn.max()) / A[i], 10) if len(dn) else 10
        if len(dn):
            out[i, 2] = ((L[i - 29:i + 1] <= dn.max() * 1.01) & (H[i - 29:i + 1] >= dn.max() * 0.99)).sum()
    return pd.DataFrame(out, index=d.index, columns=["dist_res", "dist_sup", "tocchi_sup"])


def features(d: pd.DataFrame) -> dict[str, pd.DataFrame]:
    c, t = d["close"], d.index
    lr = np.log(c).diff()
    price = pd.DataFrame({
        "r1": lr, "r7": np.log(c / c.shift(7)), "r30": np.log(c / c.shift(30)), "r90": np.log(c / c.shift(90)),
        "d50": np.log(c / S.sma(c, 50)), "d200": np.log(c / S.sma(c, 200)), "rsi": S.rsi(c),
        "vol30": np.log(lr.rolling(30).std()), "volr": np.log(lr.rolling(7).std() / lr.rolling(30).std())})
    ath = d["high"].cummax()
    lev = level_features(d).assign(dd_ath=np.log(c / ath))
    cross = {}
    for k in ("ndx", "rut", "dxy", "gold", "copper", "vix", "hyg", "us10y", "real10"):
        f = next(a[1] for a in S.ASSETS if a[0] == k)
        for n in (5, 20):
            tr = (lambda x, n=n: S.col(x).diff(n)) if f.startswith("fred/") else (lambda x, n=n: np.log(S.col(x)).diff(n))
            cross[f"{k}_{n}"] = S.series(f, t, tr)
    macro = pd.DataFrame({"netliq13": np.log(S.net_liquidity(t)).diff(91), "tga4": np.log(S.series("fred/WTREGEN.csv", t, S.col)).diff(28),
                          "ff180": S.series("fred/DFEDTARU.csv", t, S.col).diff(180)})
    chain = pd.DataFrame({
        "hash": S.series("blockchain_com/hash-rate.csv", t, lambda x: np.log(S.sma(S.col(x), 30) / S.sma(S.col(x), 60))),
        "addr": S.series("blockchain_com/n-unique-addresses.csv", t, lambda x: np.log(S.sma(S.col(x), 7) / S.sma(S.col(x), 90))),
        "puell": S.series("blockchain_com/miners-revenue.csv", t, lambda x: np.log(S.sma(S.col(x), 7) / S.sma(S.col(x), 365)))})
    der = pd.DataFrame({
        "fund7": S.funding7(t), "oi7": np.log(S.metric("open_interest_btc", t)).diff(7), "oi30": np.log(S.metric("open_interest_btc", t)).diff(30),
        "ls": np.log(S.metric("account_ls_ratio", t)), "top": np.log(S.metric("top_trader_position_ls_ratio", t)),
        "taker7": S.metric("taker_buy_sell_ratio_mean", t).rolling(7).mean()})
    return {"prezzo": price, "livelli": lev, "altri asset": pd.DataFrame(cross), "macro": macro, "on-chain": chain, "derivati": der}


def ridge(X, y, lam):
    G = X.T @ X
    return np.linalg.solve(G + lam * np.eye(G.shape[0]), X.T @ y)


def walk_forward(X: pd.DataFrame, y: pd.Series, h: int, min_train: int = MIN_TRAIN) -> pd.DataFrame:
    """Previsioni fuori campione. y[i] è noto solo h+1 candele dopo i."""
    Z, Y = X.to_numpy(float), y.to_numpy(float)
    n = len(Y)
    pred, base = np.full(n, np.nan), np.full(n, np.nan)
    gap = h + 1
    for s in range(min_train + gap, n, REFIT):
        tr = np.arange(0, s - gap + 1)
        tr = tr[tr + gap <= s]                  # obiettivo già osservato quando si stima, alla chiusura s
        tr = tr[~np.isnan(Y[tr])]
        mu, sd = Z[tr].mean(0), Z[tr].std(0)
        sd[sd == 0] = 1
        W = np.clip((Z - mu) / sd, -5, 5)
        cut = int(len(tr) * 0.75)
        a, v = tr[:cut - gap], tr[cut:]
        err = [((Y[v] - Y[a].mean() - W[v] @ ridge(W[a], Y[a] - Y[a].mean(), lam)) ** 2).mean() for lam in LAMBDAS]
        lam = LAMBDAS[int(np.argmin(err))]
        m = Y[tr].mean()
        beta = ridge(W[tr], Y[tr] - m, lam)
        te = np.arange(s, min(n, s + REFIT))
        pred[te], base[te] = m + W[te] @ beta, m
    return pd.DataFrame({"y": Y, "pred": pred, "base": base}, index=X.index).dropna()


def hac_t(x: np.ndarray, lags: int) -> float:
    e = x - x.mean()
    v = (e @ e) / len(x)
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / len(x)
    return x.mean() / np.sqrt(v / len(x)) if v > 0 else np.nan


def score(f: pd.DataFrame, h: int, bench: pd.Series | None = None) -> dict:
    """R² fuori campione contro `bench` (default: media storica) e Clark-West (una coda)."""
    b = f["base"] if bench is None else bench.reindex(f.index)
    e0, e1 = f["y"] - b, f["y"] - f["pred"]
    cw = (e0 ** 2 - (e1 ** 2 - (b - f["pred"]) ** 2)).to_numpy()
    t = hac_t(cw, 2 * h)
    return {"n": len(f), "from": f.index[0].date().isoformat(), "r2_oos": 1 - (e1 ** 2).sum() / (e0 ** 2).sum(), "cw_t": t,
            "p": norm_p(t) / 2 if t > 0 else 1 - norm_p(t) / 2, "hit": ((f["pred"] > 0) == (f["y"] > 0)).mean(), "up_share": (f["y"] > 0).mean()}


def run() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.Series]]:
    d = load_bars()
    F = features(d)
    o = d["open"]
    y = {h: np.log(o.shift(-1 - h) / o.shift(-1)) for h in (1, 7)}
    lr = np.log(d["close"]).diff()
    rv = lambda n: np.log(np.sqrt((lr ** 2).rolling(n).mean() * 365))
    yv = rv(7).shift(-8)                       # volatilità dei 7 giorni che iniziano DOPO la candela successiva
    har = pd.DataFrame({"v1": np.log(np.maximum(lr.abs(), 1e-4)), "v7": rv(7), "v30": rv(30)})
    base = ["prezzo"]
    long_sets = {"solo prezzo": base, "+ livelli": base + ["livelli"], "+ altri asset": base + ["altri asset"], "+ macro": base + ["macro"],
                 "+ on-chain": base + ["on-chain"], "tutto (senza derivati)": base + ["livelli", "altri asset", "macro", "on-chain"]}
    der_sets = {"solo prezzo (dal 2020)": base, "+ derivati (dal 2020)": base + ["derivati"]}
    rows, vol, pos = [], [], {}
    for sets, start, mt in [(long_sets, EVAL_START, MIN_TRAIN), (der_sets, pd.Timestamp("2020-11-01", tz="UTC"), 2 * 365)]:
        blocks = sorted({b for s in sets.values() for b in s})
        allx = pd.concat({b: F[b] for b in blocks}, axis=1)
        idx = allx.index[(allx.index >= start) & allx.notna().all(axis=1)]    # finestra comune a tutti i modelli
        first = None
        for h in (1, 7):
            ref = None
            for name, bl in sets.items():
                f = walk_forward(pd.concat([F[b] for b in bl], axis=1).loc[idx], y[h].loc[idx], h, mt)
                r = {"h": h, "modello": name, **score(f, h)}
                ref = f if ref is None else ref
                r["r2_vs_prezzo"] = 1 - ((f["y"] - f["pred"]) ** 2).sum() / ((ref["y"] - ref["pred"]) ** 2).sum()
                rows.append(r)
                if h == 1:
                    pos[f"modello: {name}"] = (f["pred"] > 0).astype(float)
        hx = har.loc[idx].dropna()
        ref = walk_forward(hx, yv.loc[hx.index], 7, mt)
        vol.append({"modello": f"HAR ({'dal 2020' if mt != MIN_TRAIN else 'dal 2014'})", **score(ref, 7), "r2_vs_har": 0.0})
        extra = [b for b in blocks if b != "prezzo"]
        for b in extra:
            f = walk_forward(pd.concat([hx, F[b].loc[hx.index]], axis=1), yv.loc[hx.index], 7, mt)
            s = score(f, 7, ref["pred"])
            vol.append({"modello": f"HAR + {b}", **score(f, 7), "r2_vs_har": s["r2_oos"], "cw_t": s["cw_t"], "p": s["p"]})
    return pd.DataFrame(rows), pd.DataFrame(vol), pos
