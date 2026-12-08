"""Confronta le candele di BTC tra piattaforme diverse.

Per ogni candela calcola la mediana tra le fonti disponibili e misura quanto
ciascuna fonte se ne discosta, separatamente per close, high e low.
Classifica poi le anomalie:

- "single_source": una sola fonte si discosta oltre la soglia, le altre sono
  d'accordo tra loro -> probabile errore o evento locale di quella piattaforma
  (es. flash crash su un solo exchange, exchange fermo, dato sbagliato);
- "multi_source": più fonti si discostano -> mercato frammentato (es. premio
  USDT, arbitraggio difficile) oppure movimento reale molto veloce.

Uso:  python scripts/compare_sources.py --tf 1d [--threshold 0.03]
Output in data/btc/quality/.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data" / "btc"

# fonti con OHLC confrontabili (coppie USD e USDT)
SOURCES = ["bitstamp_btcusd", "coinbase_btcusd", "bitfinex_btcusd", "binance_btcusdt",
           "okx_btcusdt", "coinmarketcap_btcusd"]
# Yahoo Finance è escluso: i suoi dati BTC-USD derivano da CoinMarketCap, quindi
# non è una fonte indipendente e falserebbe la classificazione delle anomalie.


def load(tf: str) -> dict[str, pd.DataFrame]:
    out = {}
    for s in SOURCES:
        f = DATA / f"{s}_{tf}.csv"
        if f.exists():
            df = pd.read_csv(f, parse_dates=["open_time"]).set_index("open_time")
            out[s] = df[["open", "high", "low", "close"]]
    if tf == "1d":
        # Coin Metrics: solo close; il valore datato D è misurato a fine giornata D
        cm = pd.read_csv(DATA / "coinmetrics_btc_priceusd_1d.csv", parse_dates=["date"])
        out["coinmetrics"] = cm.set_index("date")[["close"]]
    return out


def compare(frames: dict[str, pd.DataFrame], field: str, thr: float, min_sources: int = 3):
    m = pd.concat({s: df[field] for s, df in frames.items() if field in df}, axis=1, sort=True)
    m = m[m.notna().sum(axis=1) >= min_sources]
    med = m.median(axis=1)
    dev = m.div(med, axis=0) - 1
    out = dev.abs() > thr
    n_out = out.sum(axis=1)
    events = []
    for ts in dev.index[n_out > 0]:
        bad = out.loc[ts]
        bad_sources = list(bad[bad].index)
        events.append({
            "open_time": ts, "field": field,
            "kind": "single_source" if len(bad_sources) == 1 else "multi_source",
            "sources": ",".join(bad_sources),
            "max_dev_pct": round(dev.loc[ts, bad_sources].abs().max() * 100, 2),
            "median_price": round(med.loc[ts], 2),
            "n_sources": int(m.loc[ts].notna().sum()),
        })
    return dev, pd.DataFrame(events)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tf", default="1d")
    ap.add_argument("--threshold", type=float, default=0.03)
    args = ap.parse_args()
    frames = load(args.tf)
    qdir = DATA / "quality"
    qdir.mkdir(exist_ok=True)

    print(f"Timeframe {args.tf}, soglia {args.threshold:.1%}, fonti: {', '.join(frames)}\n")
    all_events = []
    for field in ["close", "high", "low"]:
        dev, ev = compare(frames, field, args.threshold)
        all_events.append(ev)
        print(f"--- {field}: candele confrontate {len(dev):,}")
        stats = pd.DataFrame({
            "mediana_dev_%": dev.abs().median() * 100,
            "p99_dev_%": dev.abs().quantile(0.99) * 100,
            "candele_oltre_soglia": (dev.abs() > args.threshold).sum(),
            "di_cui_unica_fonte": [
                int(((dev.abs() > args.threshold).sum(axis=1).eq(1) & (dev[c].abs() > args.threshold)).sum())
                for c in dev.columns],
        }).round(3)
        print(stats.to_string(), "\n")
    events = pd.concat(all_events).sort_values(["open_time", "field"])
    events.to_csv(qdir / f"anomalies_{args.tf}.csv", index=False)
    print(f"Anomalie salvate: {len(events):,} righe -> {qdir / f'anomalies_{args.tf}.csv'}")
    print(events.groupby(["field", "kind"]).size().to_string())


if __name__ == "__main__":
    main()
