"""Esegue tutti i backtest e scrive i risultati in analysis/backtest/.

Uso: python scripts/run_backtests.py --synthetic-smoke
Per una ricerca reale servono export di training con digest e diritti/PIT verificati,
una directory separata dei risultati; il catalogo approvato è inizialmente vuoto.
Il protocollo storico e le correzioni sono in analysis/backtest_protocollo.md.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import warnings

import numpy as np
import pandas as pd

import backtest_engine as E
import backtest_levels as LV
import backtest_model as M
import backtest_signals as S
from backtest_engine import (COST, COST_STRESS, EVAL_START, HOLDOUT_START, PERIODS, REPO, active, add_multiple_testing, align,
                             bars_per_year, costs, curve_stats, evaluate, forward_returns, load_bars, tstat)

warnings.filterwarnings("ignore", category=RuntimeWarning)
OUT = None  # configurazione esplicita; non sovrascrivere il report storico
TREND = ["sma50", "sma100", "sma200", "golden", "roc30", "roc90", "roc180", "don20", "don55", "macd", "supertrend", "ichimoku"]
OTHER = {"ETH": "ETH-USD", "LTC": "LTC-USD", "XRP": "XRP-USD", "SOL": "SOL-USD", "DOGE": "DOGE-USD", "Nasdaq 100": "_NDX", "S&P 500": "_GSPC",
         "Russell 2000": "_RUT", "Nikkei 225": "_N225", "DAX": "_GDAXI", "Oro": "GC_F", "Argento": "SI_F", "Rame": "HG_F", "Petrolio WTI": "CL_F",
         "EUR/USD": "EURUSD_X", "USD/JPY": "JPY_X", "TLT": "TLT", "Strategy": "MSTR", "Nvidia": "NVDA"}
CRYPTO = {"ETH", "LTC", "XRP", "SOL", "DOGE"}


def run_rules() -> tuple[pd.DataFrame, dict[str, pd.Series], dict]:
    bars = {tf: load_bars(tf=tf) for tf in ("1d", "4h")}
    ret = {tf: forward_returns(b, tf=tf) for tf, b in bars.items()}
    ret1 = {tf: forward_returns(b, tf=tf, delay_hours=24) for tf, b in bars.items()}
    rows, shifts, pos, skipped = [], [], {}, {}
    for r in S.RULES:
        try:
            p = r.fn(bars[r.tf])
        except E.InputNotCleared as exc:
            skipped[r.id] = str(exc)
            continue
        pos[r.id] = p
        e = evaluate(p, ret[r.tf], ret1[r.tf])
        if e is None:
            skipped[r.id] = "Insufficiente copertura, posizione costante o dati mancanti"
            continue
        shifts.append(e.pop("_shifts"))
        rows.append({"id": r.id, "family": r.family, "name": r.name, "tf": r.tf, "status": r.status, **e})
    if not rows:
        raise ValueError("Nessuna regola valutabile; nessun risultato storico prodotto")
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
            if e is None:
                continue
            rows.append({"regola": k, "n": n, **{c: e[c] for c in ("sharpe", "bh_sharpe", "alpha", "t", "p", "mdd", "trades_yr")},
                         **{c: e[c] for c in e if c.startswith("alpha_20")}})
    return pd.DataFrame(rows)


def selection(res: pd.DataFrame, pos: dict, ret: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """A ogni 1° gennaio dal 2017 scegli le regole migliori SOLO sul passato e usale nell'anno dopo."""
    ids = [r.id for r in S.RULES if r.tf == "1d" and r.status == "ok" and r.id in set(res["id"])]
    P = pd.DataFrame({i: pos[i] for i in ids}).loc[lambda x: x.index >= EVAL_START]
    r = ret.reindex(P.index)
    P, r = P[r.notna()], r[r.notna()]
    net = P.mul(r, axis=0) - P.diff().abs().fillna(P.abs()) * COST
    chosen, port = [], {k: pd.Series(0.0, index=P.index) for k in ("top1", "top5", "top1_alpha")}
    years = range(2017, 2026)
    for y in years:
        a, z = pd.Timestamp(f"{y}-01-01", tz="UTC"), pd.Timestamp(f"{y + 1}-01-01", tz="UTC")
        past = P.index < a - pd.Timedelta(days=2)
        hist = P.loc[past]
        ok = [c for c in hist if hist[c].notna().sum() >= 3 * 365 - 10
              and hist[c].loc[hist[c].first_valid_index():].notna().all()]
        if not ok:
            # Nessuna scelta eleggibile nell'anno: nessuna posizione inventata.
            for val in port.values():
                val.loc[(P.index >= a) & (P.index < z)] = np.nan
            continue
        sh = net.loc[past, ok].mean() / net.loc[past, ok].std()
        al = pd.Series({i: tstat(active(P.loc[past, i].dropna().to_numpy(), r[past][P.loc[past, i].notna()].to_numpy(), COST)) for i in ok})
        yr = (P.index >= a) & (P.index < z)
        top = sh.sort_values(ascending=False).index
        ta = al.sort_values(ascending=False).index[0]
        port["top1"][yr] = P.loc[yr, top[0]]
        port["top5"][yr] = P.loc[yr, top[:5]].mean(axis=1, skipna=False)
        port["top1_alpha"][yr] = P.loc[yr, ta]
        chosen.append({"anno": y, "candidate": len(ok), "top1": top[0], "top1_alpha": ta, "top5": " ".join(top[:5]),
                       "rend_top1": (1 + net.loc[yr, top[0]]).prod(skipna=False) - 1, "rend_btc": np.prod(1 + r[yr]) - 1})
    m = P.index >= pd.Timestamp("2017-01-01", tz="UTC")
    rows = []
    for k, p in {**port, "vote": pos["vote"].reindex(P.index), "sma200": pos["sma200"].reindex(P.index)}.items():
        e = evaluate(p[m], r[m])
        if e is None:
            continue
        e.pop("_shifts")
        rows.append({"portafoglio": k, **e})
    return pd.DataFrame(rows), pd.DataFrame(chosen)


def transfer() -> pd.DataFrame:
    """Nessun trasferimento su Yahoo o altre fonti non autorizzate."""
    return pd.DataFrame([{"asset": name, "stato": "non valutato: export con diritti/PIT non verificato"} for name in OTHER])


def variants(pos: dict, bars: dict, ret: dict) -> pd.DataFrame:
    """Voto di trend: costi, ritardo, exchange diverso, long/short con funding."""
    d, r = bars["1d"], ret["1d"]
    v = pos["vote"]
    rows = []

    def add(name, p, rr, cost, carry=None):
        a, b_, idx = align(p, rr)
        if len(a) < 2:
            rows.append({"variante": name, "stato": "non valutabile: copertura insufficiente"})
            return
        ppy = bars_per_year(idx)
        net = a * b_ - costs(a, cost)
        if carry is not None:
            charge = carry.reindex(idx).to_numpy(float)
            # Non imputare a zero i periodi privi di funding.
            if not np.isfinite(charge).all():
                rows.append({"variante": name, "stato": "non valutabile: funding mancante"})
                return
            net = net - a * charge
        rows.append({"variante": name, "stato": "valutato", "from": idx[0].date().isoformat(),
                     "n": len(a), "exposure": a.mean(), **curve_stats(net, ppy)})

    add("Compra e tieni", pd.Series(1.0, index=v.index).where(v.notna()), r, COST)
    for k in ("vote", "h4_don55", "vote_vol"):
        tf = "4h" if k.startswith("h4_") else "1d"
        rr = ret[tf]
        a, _, idx = align(pos[k], rr)
        if len(a):
            # Esposizione calcolata DOPO allineamento; stesso timeframe, date e costi.
            add(f"{k}: posizione costante stessa esposizione", pd.Series(a.mean(), index=idx), rr.reindex(idx), COST)
    for c in (0.0, 0.0005, COST, COST_STRESS, 0.005):
        add(f"Voto di trend, costo {c:.2%} per lato", v, r, c)
    for k in (1, 2, 3):
        add(f"Voto di trend, eseguito {k} giorni dopo", v, forward_returns(d, delay_hours=24*k), COST)
    for source in ("coinbase_btcusd", "binance_btcusdt"):
        try:
            o = load_bars(source)
        except E.InputNotCleared as exc:
            rows.append({"variante": source, "stato": str(exc)})
            continue
        add(f"Voto di trend su {source}", S.trend_vote(o), forward_returns(o), COST)
    # Vietato combinare prezzo spot BTC/USD di Bitstamp e funding di un altro
    # exchange/instrumento BTCUSDT. Occorrono mark/trade price, valuta e funding
    # dello stesso perpetuo, con tutte le rate effettive e gli orari verificati.
    rows += [{"variante": name, "stato": "non valutata: manca perpetuo coerente e funding completo/autorizzato"}
             for name in ("Long/short perpetuo con funding", "Solo short perpetuo con funding")]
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
    a, b_, idx = align(pos["vote"], r)
    if len(a):
        for k, pp in {"compra e tieni": np.ones(len(a)), "voto di trend": a,
                      "costante stessa esposizione": np.full(len(a), a.mean())}.items():
            cur[k] = pd.Series(np.cumprod(1 + pp * b_ - costs(pp, COST)), index=idx)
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


def synthetic_smoke():
    """Smoke test CLI: genera soltanto dati fittizi in memoria, non legge/scrive file dati."""
    rng = np.random.default_rng(42)
    def synthetic(tf):
        dt = E.BAR[tf]
        n = 6 * 365 * int(pd.Timedelta(days=1) / dt)
        t = pd.date_range("2015-01-01", periods=n, freq=dt, tz="UTC")
        c = 100 * np.exp(np.cumsum(rng.normal(0.0002, .02, n)))
        o = np.r_[100, c[:-1]]
        d = pd.DataFrame({"open_time": t, "open": o, "high": np.maximum(o,c)*1.01,
                          "low": np.minimum(o,c)*0.99, "close": c, "volume": 1.0})
        return E.validate_bars(d, tf)
    daily, h4 = synthetic("1d"), synthetic("4h")
    stress = E.forward_returns(h4, tf="4h", delay_hours=24)
    assert np.isclose(stress.iloc[0], h4.open.iloc[8] / h4.open.iloc[7] - 1)
    f, p = M.standalone_har(daily.close, min_train=365)
    assert len(f) == p["n_persistence"] > 0
    # I percorsi di dati esterni sono bloccati, anche su fixture.
    try:
        S.load_pit("fred/CPIAUCSL.csv")
    except E.InputNotCleared:
        pass
    else:
        raise AssertionError("Fonte non verificata ammessa")
    print(json.dumps({"synthetic_only": True, "delay_hours": 24, "har_predictions": len(f),
                      "no_historical_data_read": True}))


def main(argv=None):
    global OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic-smoke", action="store_true")
    parser.add_argument("--har-only", action="store_true", help="Solo HAR daily BTC vs persistenza, senza altri OHLCV o feature")
    parser.add_argument("--training-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args(argv)
    if args.synthetic_smoke:
        if args.training_dir or args.output_dir or args.har_only:
            parser.error("Smoke test sintetico non accetta dati reali né directory output.")
        synthetic_smoke()
        return
    if not E.APPROVED_TRAINING_EXPORTS:
        parser.error("Nessuna esportazione OHLCV reale approvata. Non si apre il dataset storico né l'holdout.")
    if not args.training_dir or not args.output_dir:
        parser.error("Occorrono directory esplicite di training e nuovi risultati.")
    E.configure_training_exports(args.training_dir)
    OUT = args.output_dir.resolve()
    if (OUT == REPO or REPO in OUT.parents or OUT == E.TRAINING_EXPORT_DIR
            or E.TRAINING_EXPORT_DIR in OUT.parents or OUT in E.TRAINING_EXPORT_DIR.parents
            or OUT.exists()):
        parser.error("Output deve essere una nuova directory separata, non nel repository.")
    if args.har_only:
        # Unicamente un export BTC/USD daily ammesso: nessun exchange aggiuntivo,
        # nessuna serie esterna o lettura dell'holdout.
        daily = E.load_bars("bitstamp_btcusd", "1d")
        f, ps = M.standalone_har(daily.close)
        hx, _ = M.har_inputs(daily.close)
        f = f.assign(persistence=hx["v7"].reindex(f.index),
                     target_start=f.index + pd.Timedelta(days=1),
                     target_end=f.index + pd.Timedelta(days=8))
        OUT.mkdir(parents=True, exist_ok=False)
        f.to_csv(OUT / "har_standalone_forecasts.csv", index_label="decision_at")
        metrics = {**M.score(f, 7), **ps}
        pd.DataFrame([metrics]).to_csv(OUT / "har_standalone_metrics.csv", index=False)
        meta = {"revision": "post-audit", "experiment": "har_only", "status": "complete",
                "holdout_start": str(HOLDOUT_START.date()), "target": "log annualized seven-day realized volatility",
                "source": "bitstamp_btcusd/1d", "training_export_sha256": E.APPROVED_TRAINING_EXPORTS[("bitstamp_btcusd", "1d")][1]}
        (OUT / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
        return
    # Verifica preflight prima di creare output. Non leggere fonti non registrate.
    for source, tf in (("bitstamp_btcusd", "1d"), ("bitstamp_btcusd", "4h"), ("bitstamp_btcusd", "1h"),
                        ("bitfinex_btcusd", "1d"), ("bitfinex_btcusd", "4h"), ("bitfinex_btcusd", "1h"),
                        ("coinbase_btcusd", "1d"), ("coinbase_btcusd", "4h"), ("coinbase_btcusd", "1h")):
        E.load_bars(source, tf)
    OUT.mkdir(parents=True, exist_ok=False)
    meta = {"revision": "post-audit", "experiment": "full", "holdout_start": str(HOLDOUT_START.date()), "eval_start": str(EVAL_START.date()),
            "cost_per_side": COST, "status": "in_progress", "external_blocks": "not approved; omitted"}
    for stage in (stage_rules, stage_levels, stage_model):
        meta |= stage()
        print(meta, flush=True)
    meta["status"] = "complete"
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()
