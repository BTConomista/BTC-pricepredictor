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
    # Le fonti esterne non sono lette: senza un export autorizzato, vintage
    # reali e cutoff separato si omette il blocco, non si imputa zero.
    return {"prezzo": price, "livelli": lev}


def ridge(X, y, lam):
    G = X.T @ X
    return np.linalg.solve(G + lam * np.eye(G.shape[0]), X.T @ y)


def scale_on(Z, rows):
    mu, sd = Z[rows].mean(0), Z[rows].std(0)
    sd = np.where(sd == 0, 1, sd)
    return np.clip((Z - mu) / sd, -5, 5)


def select_penalty(Z, Y, a, v, lambdas=LAMBDAS):
    """Fit del preprocessing sull'inner train purgato, non sulla validazione."""
    W = scale_on(Z, a)
    m = Y[a].mean()
    err = [((Y[v] - m - W[v] @ ridge(W[a], Y[a] - m, lam)) ** 2).mean() for lam in lambdas]
    return lambdas[int(np.argmin(err))]


def walk_forward(X: pd.DataFrame, y: pd.Series, h: int, min_train: int = MIN_TRAIN) -> pd.DataFrame:
    """Previsioni daily out-of-sample; target noto solo a t + (h+1) giorni UTC.
    Il purge usa i timestamp, non le righe rimaste dopo complete-case; refit
    almeno ogni 30 giorni effettivi. Le feature devono essere note a t.
    """
    t = X.index
    if not isinstance(t, pd.DatetimeIndex) or t.tz is None or not t.is_unique or not t.is_monotonic_increasing:
        raise ValueError("Indice temporale UTC ordinato e univoco richiesto")
    utc = t.tz_convert("UTC")
    if not (utc == utc.normalize()).all():
        raise ValueError("Attesa una serie di decisioni daily UTC")
    Z, Y = X.to_numpy(float), y.reindex(t).to_numpy(float)
    n = len(Y)
    pred, base = np.full(n, np.nan), np.full(n, np.nan)
    known = t + pd.Timedelta(days=h + 1)
    good = np.isfinite(Z).all(axis=1)
    last_refit = None
    W = beta = m = None
    for s, ts in enumerate(t):
        if not good[s]:
            continue
        if last_refit is None or ts - last_refit >= pd.Timedelta(days=REFIT):
            tr = np.flatnonzero((known <= ts) & np.isfinite(Y) & good)
            if len(tr) < min_train:
                continue
            cut = int(len(tr) * 0.75)
            if cut <= 0 or cut >= len(tr):
                continue
            v = tr[cut:]
            a = tr[:cut]
            a = a[known[a] <= t[v[0]]]
            if len(a) < 2 or len(v) < 2:
                continue
            lam = select_penalty(Z, Y, a, v)
            W = scale_on(Z, tr)
            m = Y[tr].mean()
            beta = ridge(W[tr], Y[tr] - m, lam)
            last_refit = ts
        if beta is not None:
            pred[s], base[s] = m + W[s] @ beta, m
    return pd.DataFrame({"y": Y, "pred": pred, "base": base}, index=t).dropna()


def hac_t(x: np.ndarray, lags: int) -> float:
    e = x - x.mean()
    if len(x) < 2:
        return np.nan
    lags = min(lags, len(x) - 1)
    v = (e @ e) / len(x)
    for k in range(1, lags + 1):
        v += 2 * (1 - k / (lags + 1)) * (e[k:] @ e[:-k]) / len(x)
    return x.mean() / np.sqrt(v / len(x)) if v > 0 else np.nan


def score(f: pd.DataFrame, h: int, bench: pd.Series | None = None) -> dict:
    """R² OOS. Clark-West si usa solo contro media/modelli nested, non per persistenza."""
    b = f["base"] if bench is None else bench.reindex(f.index)
    m = np.isfinite(b) & np.isfinite(f["y"]) & np.isfinite(f["pred"])
    f, b = f[m], b[m]
    if f.empty:
        raise ValueError("Nessuna data comune per valutare modello e baseline")
    e0, e1 = f["y"] - b, f["y"] - f["pred"]
    cw = (e0 ** 2 - (e1 ** 2 - (b - f["pred"]) ** 2)).to_numpy()
    t = hac_t(cw, 2 * h)
    den = (e0 ** 2).sum()
    return {"n": len(f), "from": f.index[0].date().isoformat(),
            "r2_oos": 1 - (e1 ** 2).sum() / den if den else np.nan,
            "cw_t": t, "p": norm_p(t) / 2 if t > 0 else 1 - norm_p(t) / 2,
            "hit": ((f["pred"] > 0) == (f["y"] > 0)).mean(), "up_share": (f["y"] > 0).mean()}


def har_inputs(close: pd.Series):
    """Griglia daily UTC completa, NaN sui giorni mancanti: rolling non comprime il tempo.
    Decisione al close t; target sui 7 close-to-close rendimenti da t+1 a t+8
    (r_t+2,...,r_t+8); persistenza = RV ultimi 7 rendimenti noti al close t.
    """
    t = close.index
    if not isinstance(t, pd.DatetimeIndex) or t.tz is None or not t.is_unique or not t.is_monotonic_increasing:
        raise ValueError("Indici daily UTC ordinati e senza duplicati")
    t = t.tz_convert("UTC")
    if not (t == t.normalize()).all():
        raise ValueError("I close devono essere a mezzanotte UTC")
    close = close.set_axis(t).reindex(pd.date_range(t[0], t[-1], freq="D", tz="UTC"))
    close = close.where(np.isfinite(close) & (close > 0))
    lr = np.log(close).diff()
    def rv(n):
        v = (lr ** 2).rolling(n, min_periods=n).mean() * 365
        return np.log(np.sqrt(v.where(v > 0)))
    hx = pd.DataFrame({"v1": np.log(np.maximum(lr.abs() * np.sqrt(365), 1e-4)), "v7": rv(7), "v30": rv(30)})
    yv = rv(7).shift(-8)
    return hx, yv


def persistence_score(f, persistence):
    """Errori comparabili ESATTAMENTE sulle stesse date; nessun p-value nested."""
    b = persistence.reindex(f.index)
    m = np.isfinite(b) & np.isfinite(f["pred"]) & np.isfinite(f["y"])
    f, b = f[m], b[m]
    if f.empty:
        raise ValueError("Nessuna data comune per HAR/persistenza")
    a, e = f["y"] - b, f["y"] - f["pred"]
    den = (a ** 2).sum()
    return {"n_persistence": len(f), "r2_vs_persistence": 1 - (e ** 2).sum() / den if den else np.nan,
            "mae_har": e.abs().mean(), "mae_persistence": a.abs().mean(),
            "rmse_har": np.sqrt((e ** 2).mean()), "rmse_persistence": np.sqrt((a ** 2).mean())}


def standalone_har(close: pd.Series, start=EVAL_START, min_train=MIN_TRAIN):
    """Non carica alcun'altra serie; prende tutte le date BTC eleggibili."""
    hx, yv = har_inputs(close)
    hx = hx.loc[hx.index >= start].dropna()
    f = walk_forward(hx, yv, 7, min_train)
    return f, persistence_score(f, hx["v7"])


def run() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, pd.Series]]:
    d = load_bars()
    o = d["open"]
    y = {h: np.log(o.shift(-1 - h) / o.shift(-1)) for h in (1, 7)}
    # Prima HAR autonomo senza complete-case delle altre feature.
    full, ps = standalone_har(d["close"])
    vol = [{"modello": "HAR solo BTC (standalone)", "campione": "tutte le date BTC eleggibili",
            **score(full, 7), **ps, "r2_vs_har": np.nan}]
    # Confronto abbinato dei soli blocchi già autorizzati (qui OHLCV e livelli derivati).
    # I blocchi esterni non vengono letti finché non esistono export PIT verificati.
    F = features(d)
    sets = {"solo prezzo": ["prezzo"], "+ livelli": ["prezzo", "livelli"]}
    allx = pd.concat(F, axis=1).replace([np.inf, -np.inf], np.nan)
    idx = allx.index[(allx.index >= EVAL_START) & allx.notna().all(axis=1)]
    rows, pos = [], {}
    for h in (1, 7):
        ref = None
        for name, bl in sets.items():
            f = walk_forward(pd.concat([F[b] for b in bl], axis=1).loc[idx], y[h], h)
            ref = f if ref is None else ref
            common = f.index.intersection(ref.index)
            f, r0 = f.loc[common], ref.loc[common]
            result = {"h": h, "modello": name, **score(f, h)}
            den = ((r0["y"] - r0["pred"]) ** 2).sum()
            result["r2_vs_prezzo"] = 1 - ((f["y"] - f["pred"]) ** 2).sum() / den if den else np.nan
            rows.append(result)
            if h == 1:
                pos[f"modello: {name}"] = (f["pred"] > 0).astype(float)
    har, yv = har_inputs(d["close"])
    hx = har.loc[idx].dropna()
    ref = walk_forward(hx, yv, 7)
    f = walk_forward(pd.concat([hx, F["livelli"].loc[hx.index]], axis=1), yv, 7)
    common = f.index.intersection(ref.index)
    ref, f = ref.loc[common], f.loc[common]
    vol.append({"modello": "HAR (campione abbinato)", "campione": "intersezione prezzo/livelli", **score(ref, 7),
                **persistence_score(ref, hx["v7"]), "r2_vs_har": 0.0})
    inc = score(f, 7, ref["pred"])
    vol.append({"modello": "HAR + livelli", "campione": "intersezione prezzo/livelli", **score(f, 7),
                **persistence_score(f, hx["v7"]), "r2_vs_har": inc["r2_oos"], "cw_t": inc["cw_t"], "p": inc["p"]})
    return pd.DataFrame(rows), pd.DataFrame(vol), pos
