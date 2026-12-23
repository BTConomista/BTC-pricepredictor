"""Esegue tutti i backtest e scrive i risultati in analysis/backtest/.

Uso:  python scripts/run_backtests.py
Il protocollo (regole, soglie, verdetti) è in analysis/backtest_protocollo.md.

L'HOLDOUT (dall'8/12/2025) NON viene letto: si apre una volta sola, su regole già scelte.
"""

from __future__ import annotations

import json
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import backtest_levels as LV
import backtest_model as M
import backtest_signals as S
from backtest_engine import (COST, COST_STRESS, EVAL_START, HOLDOUT_START, PERIODS, REPO, active, add_multiple_testing, align,
                             bars_per_year, costs, curve_stats, evaluate, forward_returns, load_bars, tstat)

warnings.filterwarnings("ignore", category=RuntimeWarning)
OUT = REPO / "analysis" / "backtest"
TREND = ["sma50", "sma100", "sma200", "golden", "roc30", "roc90", "roc180", "don20", "don55", "macd", "supertrend", "ichimoku"]
OTHER = {"ETH": "ETH-USD", "LTC": "LTC-USD", "XRP": "XRP-USD", "SOL": "SOL-USD", "DOGE": "DOGE-USD", "Nasdaq 100": "_NDX", "S&P 500": "_GSPC",
         "Russell 2000": "_RUT", "Nikkei 225": "_N225", "DAX": "_GDAXI", "Oro": "GC_F", "Argento": "SI_F", "Rame": "HG_F", "Petrolio WTI": "CL_F",
         "EUR/USD": "EURUSD_X", "USD/JPY": "JPY_X", "TLT": "TLT", "Strategy": "MSTR", "Nvidia": "NVDA"}
CRYPTO = {"ETH", "LTC", "XRP", "SOL", "DOGE"}


def run_rules() -> tuple[pd.DataFrame, dict[str, pd.Series], dict]:
    bars = {tf: load_bars(tf=tf) for tf in ("1d", "4h")}
    ret = {tf: forward_returns(b) for tf, b in bars.items()}
    ret1 = {tf: forward_returns(b, 1) for tf, b in bars.items()}
    rows, shifts, pos, skipped = [], [], {}, []
    for r in S.RULES:
        p = r.fn(bars[r.tf])
        pos[r.id] = p
        e = evaluate(p, ret[r.tf], ret1[r.tf])
        if e is None:
            skipped.append(r.id)
            continue
        shifts.append(e.pop("_shifts"))
        rows.append({"id": r.id, "family": r.family, "name": r.name, "tf": r.tf, "status": r.status, **e})
    res = add_multiple_testing(pd.DataFrame(rows), shifts)
    A = [f"alpha_{k}" for k in PERIODS]
    res["periods_pos"] = (res[A] > 0).sum(axis=1)
    res["periods_n"] = res[A].notna().sum(axis=1)
    stable = (res["periods_pos"] == res["periods_n"]) & (res["periods_n"] >= 2) & (res["alpha_stress"] > 0) & (res["alpha_delay"] > 0)
    res["verdict"] = np.select([(res["p_fwer"] < 0.05) & stable, (res["q_bh"] < 0.10) & stable], ["supera", "indizio"], "no")
    ctx = {"bars": bars, "ret": ret, "skipped": skipped, "t_crit": res.attrs["t_crit_5pct"]}
    return res.sort_values("t", ascending=False).reset_index(drop=True), pos, ctx


def grid(d: pd.DataFrame, ret: pd.Series) -> pd.DataFrame:
    """Le regole di trend dipendono dal parametro scelto? Alpha e Sharpe al variare della lunghezza."""
    rows = []
    for n in (10, 20, 30, 50, 75, 100, 125, 150, 200, 250, 300, 365):
        for k, f in [("media semplice", S.above_sma(n)), ("rendimento passato", S.roc(n)), ("Donchian n / n:2", S.donchian(n, max(5, n // 2)))]:
            e = evaluate(f(d), ret)
            rows.append({"regola": k, "n": n, **{c: e[c] for c in ("sharpe", "bh_sharpe", "alpha", "t", "p", "mdd", "trades_yr")},
                         **{c: e[c] for c in e if c.startswith("alpha_20")}})
    return pd.DataFrame(rows)


def selection(res: pd.DataFrame, pos: dict, ret: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """A ogni 1° gennaio dal 2017 scegli le regole migliori SOLO sul passato e usale nell'anno dopo."""
    ids = [r.id for r in S.RULES if r.tf == "1d" and r.status == "ok" and r.id in set(res["id"])]
    P = pd.DataFrame({i: pos[i] for i in ids}).loc[lambda x: x.index >= EVAL_START]
    r = ret.reindex(P.index)
    P, r = P[r.notna()], r[r.notna()]
    net = P.mul(r, axis=0) - P.fillna(0).diff().abs().fillna(P.fillna(0).abs()) * COST
    chosen, port = [], {k: pd.Series(0.0, index=P.index) for k in ("top1", "top5", "top1_alpha")}
    years = range(2017, 2026)
    for y in years:
        a, z = pd.Timestamp(f"{y}-01-01", tz="UTC"), pd.Timestamp(f"{y + 1}-01-01", tz="UTC")
        past = P.index < a - pd.Timedelta(days=2)
        nobs = P[past].notna().sum()
        ok = nobs[nobs >= 3 * 365 - 10].index     # tre anni, meno i giorni di margine a cavallo del 1° gennaio
        sh = net.loc[past, ok].mean() / net.loc[past, ok].std()
        al = pd.Series({i: tstat(active(P.loc[past, i].dropna().to_numpy(), r[past][P.loc[past, i].notna()].to_numpy(), COST)) for i in ok})
        yr = (P.index >= a) & (P.index < z)
        top = sh.sort_values(ascending=False).index
        ta = al.sort_values(ascending=False).index[0]
        port["top1"][yr] = P.loc[yr, top[0]].fillna(0)
        port["top5"][yr] = P.loc[yr, top[:5]].fillna(0).mean(axis=1)
        port["top1_alpha"][yr] = P.loc[yr, ta].fillna(0)
        chosen.append({"anno": y, "candidate": len(ok), "top1": top[0], "top1_alpha": ta, "top5": " ".join(top[:5]),
                       "rend_top1": np.prod(1 + net.loc[yr, top[0]].fillna(0)) - 1, "rend_btc": np.prod(1 + r[yr]) - 1})
    m = P.index >= pd.Timestamp("2017-01-01", tz="UTC")
    rows = []
    for k, p in {**port, "vote": pos["vote"].reindex(P.index), "sma200": pos["sma200"].reindex(P.index)}.items():
        e = evaluate(p[m], r[m])
        e.pop("_shifts")
        rows.append({"portafoglio": k, **e})
    return pd.DataFrame(rows), pd.DataFrame(chosen)


def transfer() -> pd.DataFrame:
    """Le stesse regole di prezzo, senza ritocchi, su altri asset."""
    rules = [r for r in S.PRICE_RULES if r.family in ("trend", "momentum e mean reversion", "supporti e resistenze")]
    rows = []
    for name, f in OTHER.items():
        d = pd.read_csv(REPO / "data" / "external" / "yahoo" / f"{f}.csv")
        d["open_time"] = pd.to_datetime(d["date"], utc=True)
        d["t"] = pd.to_datetime(d["available_at"], utc=True)
        d = d[(d["t"] <= HOLDOUT_START) & (d["close"] > 0) & (d["low"] > 0)].drop_duplicates("t").set_index("t")
        ret = forward_returns(d)
        for r in rules:
            e = evaluate(r.fn(d), ret)
            if e:
                rows.append({"asset": name, "crypto": name in CRYPTO, "id": r.id, "family": r.family,
                             **{c: e[c] for c in ("from", "exposure", "sharpe", "bh_sharpe", "mdd", "bh_mdd", "alpha", "t", "p")}})
    return pd.DataFrame(rows)


def variants(pos: dict, bars: dict, ret: dict) -> pd.DataFrame:
    """Voto di trend: costi, ritardo, exchange diverso, long/short con funding."""
    d, r = bars["1d"], ret["1d"]
    v = pos["vote"]
    rows = []

    def add(name, p, rr, cost, carry=None):
        a, b_, idx = align(p, rr)
        ppy = bars_per_year(idx)
        net = a * b_ - costs(a, cost)
        if carry is not None:
            net = net - a * carry.reindex(idx).to_numpy()
        rows.append({"variante": name, "from": idx[0].date().isoformat(), "exposure": a.mean(), **curve_stats(net, ppy)})

    add("Compra e tieni", pd.Series(1.0, index=v.index).where(v.notna()), r, COST)
    # aggiunto dopo il protocollo: il drawdown più basso viene dal timing o solo dall'essere meno investiti?
    for k in ("vote", "h4_don55", "vote_vol"):
        q = pos[k]
        w = q[q.index >= EVAL_START].mean()
        add(f"Posizione costante al {w:.0%} (esposizione media di {k})", pd.Series(w, index=v.index).where(v.notna()), r, COST)
    for c in (0.0, 0.0005, COST, COST_STRESS, 0.005):
        add(f"Voto di trend, costo {c:.2%} per lato", v, r, c)
    for k in (1, 2, 3):
        add(f"Voto di trend, eseguito {k} giorni dopo", v, forward_returns(d, k), COST)
    for s in ("coinbase_btcusd", "binance_btcusdt"):
        o = load_bars(s)
        add(f"Voto di trend su {s}", S.trend_vote(o), forward_returns(o), COST)
    # funding reale dal 2020 (somma delle tre rate del giorno in cui si tiene la posizione)
    f = S.load_pit("binance/funding_btcusdt.csv")
    day = f.set_index("available_at")["funding_rate"].resample("1D", label="left", closed="right").sum()
    carry = day.reindex(v.index)          # t = inizio del giorno di detenzione
    m = v.index >= pd.Timestamp("2020-01-02", tz="UTC")
    add("Dal 2020: compra e tieni (spot)", pd.Series(1.0, index=v.index)[m], r[m], COST)
    add("Dal 2020: voto di trend (spot)", v[m], r[m], COST)
    add("Dal 2020: voto long/short su perpetuo, con funding", (2 * v - 1)[m], r[m], COST, carry.fillna(0))
    add("Dal 2020: voto solo short su perpetuo, con funding", (v - 1)[m], r[m], COST, carry.fillna(0))
    return pd.DataFrame(rows)


def stage_rules() -> dict:
    res, pos, ctx = run_rules()
    r = ctx["ret"]["1d"]
    res.round(5).to_csv(OUT / "regole.csv", index=False)
    grid(ctx["bars"]["1d"], r).round(5).to_csv(OUT / "parametri_trend.csv", index=False)
    sel, ch = selection(res, pos, r)
    sel.round(5).to_csv(OUT / "selezione_annuale.csv", index=False)
    ch.round(4).to_csv(OUT / "selezione_scelte.csv", index=False)
    transfer().round(5).to_csv(OUT / "altri_mercati.csv", index=False)
    variants(pos, ctx["bars"], ctx["ret"]).round(5).to_csv(OUT / "varianti_trend.csv", index=False)
    cur = {}
    for k, p in {"compra e tieni": pd.Series(1.0, index=pos["vote"].index), "voto di trend": pos["vote"], 
                 "costante stessa esposizione": pd.Series(pos["vote"][pos["vote"].index >= EVAL_START].mean(), index=pos["vote"].index)}.items():
        a, b_, idx = align(p, r)
        cur[k] = pd.Series(np.cumprod(1 + a * b_ - costs(a, COST)), index=idx)
    pd.DataFrame(cur).round(5).to_csv(OUT / "curve.csv", index_label="t")
    return {"rules": len(res), "skipped": ctx["skipped"], "t_crit_5pct": round(ctx["t_crit"], 3), "verdicts": {k: int(v) for k, v in res["verdict"].value_counts().items()}}


def stage_levels() -> dict:
    ev = pd.concat([LV.study("1d"), LV.study("4h")], ignore_index=True)
    LV.summarize(ev).round(5).to_csv(OUT / "livelli.csv", index=False)
    LV.buckets(ev).round(5).to_csv(OUT / "livelli_forza.csv", index=False)
    return {"touches_real": int(ev["real"].sum()), "touches_control": int((1 - ev["real"]).sum())}


def stage_model() -> dict:
    mod, vol, mpos = M.run()
    r, ms = forward_returns(load_bars()), []
    for k, p in mpos.items():
        e = evaluate(p, r)
        if e:
            e.pop("_shifts")
            ms.append({"strategia": k, **e})
    mod.round(5).to_csv(OUT / "modello.csv", index=False)
    vol.drop(columns=["hit", "up_share"]).round(5).to_csv(OUT / "modello_volatilita.csv", index=False)
    pd.DataFrame(ms).round(5).to_csv(OUT / "modello_strategia.csv", index=False)
    return {"models": len(mod) + len(vol)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta = {"holdout_start": str(HOLDOUT_START.date()), "eval_start": str(EVAL_START.date()), "cost_per_side": COST}
    with ProcessPoolExecutor(3) as ex:      # tre blocchi indipendenti, ognuno scrive i suoi file
        for f in [ex.submit(g) for g in (stage_rules, stage_levels, stage_model)]:
            meta |= f.result()
            print(meta, flush=True)
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()
