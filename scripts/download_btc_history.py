"""Scarica lo storico delle candele di BTC dalle fonti pubbliche gratuite.

Fonti:
- Bitstamp BTC/USD: lo storico OHLCV continuo più lungo (da settembre 2011).
  Timeframe nativi 1h, 4h, 1d; 1w e 1M sono ricostruiti dal 1d.
- Binance BTC/USDT: dal 17/08/2017, volumi molto più alti e taker buy volume
  (utile per CVD e pressione in acquisto/vendita). Timeframe tutti nativi.
- Coin Metrics (community API): prezzo di riferimento giornaliero (solo close)
  dal 18/07/2010, per coprire il periodo precedente a Bitstamp.

Tutti i timestamp sono in UTC e indicano l'APERTURA della candela.
Vengono salvate solo candele chiuse (quella in corso viene scartata).

Uso:  python scripts/download_btc_history.py [--out data/btc]
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd
import requests

SESSION = requests.Session()
SESSION.headers["User-Agent"] = "btc-pricepredictor-research/0.1"


def get_json(url: str, params: dict, retries: int = 5):
    for attempt in range(retries):
        try:
            r = SESSION.get(url, params=params, timeout=30)
            if r.status_code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)


def drop_open_candle(df: pd.DataFrame, seconds: int | None) -> pd.DataFrame:
    """Elimina le candele non ancora chiuse."""
    now = pd.Timestamp.now(tz="UTC")
    if seconds is not None:
        return df[df["open_time"] + pd.Timedelta(seconds=seconds) <= now]
    return df


# ---------------------------------------------------------------- Bitstamp
BITSTAMP_URL = "https://www.bitstamp.net/api/v2/ohlc/btcusd/"
BITSTAMP_FIRST = 1314835200  # 2011-09-01


def bitstamp(step: int) -> pd.DataFrame:
    rows, start = [], BITSTAMP_FIRST
    now = int(time.time())
    while start < now:
        data = get_json(BITSTAMP_URL, {"step": step, "limit": 1000, "start": start})
        ohlc = data["data"]["ohlc"]
        if not ohlc:
            start += step * 1000
            continue
        rows.extend(ohlc)
        last = int(ohlc[-1]["timestamp"])
        if last + step <= start:
            break
        start = last + step
        time.sleep(0.15)
    df = pd.DataFrame(rows).drop_duplicates("timestamp")
    df["open_time"] = pd.to_datetime(df["timestamp"].astype(int), unit="s", utc=True)
    df = df[["open_time", "open", "high", "low", "close", "volume"]]
    for c in ["open", "high", "low", "close", "volume"]:
        df[c] = df[c].astype(float)
    df = df.sort_values("open_time").reset_index(drop=True)
    return drop_open_candle(df, step)


def resample(daily: pd.DataFrame, rule: str) -> pd.DataFrame:
    """Ricostruisce candele settimanali (lunedì 00:00 UTC) o mensili dal 1d."""
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    extra = [c for c in daily.columns if c not in agg and c != "open_time"]
    # volumi e conteggi si sommano; il resto (es. market cap) prende l'ultimo valore
    agg.update({c: "sum" if ("volume" in c or c == "trades") else "last" for c in extra})
    out = (
        daily.set_index("open_time")
        .resample(rule, label="left", closed="left")
        .agg(agg)
        .dropna(subset=["open"])
        .reset_index()
    )
    # scarta il periodo in corso (non ancora chiuso)
    now = pd.Timestamp.now(tz="UTC")
    if rule.startswith("W"):
        out = out[out["open_time"] + pd.Timedelta(days=7) <= now]
    else:
        out = out[out["open_time"] + pd.offsets.MonthBegin(1) <= now]
    return out.reset_index(drop=True)


# ---------------------------------------------------------------- Binance
BINANCE_URL = "https://data-api.binance.vision/api/v3/klines"
BINANCE_COLS = [
    "open_time", "open", "high", "low", "close", "volume", "close_time",
    "quote_volume", "trades", "taker_buy_volume", "taker_buy_quote_volume", "ignore",
]


def binance(interval: str) -> pd.DataFrame:
    rows, start = [], 0
    while True:
        data = get_json(
            BINANCE_URL,
            {"symbol": "BTCUSDT", "interval": interval, "startTime": start, "limit": 1000},
        )
        if not data:
            break
        rows.extend(data)
        nxt = data[-1][0] + 1
        if len(data) < 1000 or nxt <= start:
            break
        start = nxt
        time.sleep(0.1)
    df = pd.DataFrame(rows, columns=BINANCE_COLS).drop(columns="ignore")
    df = df.drop_duplicates("open_time")
    now_ms = int(time.time() * 1000)
    df = df[df["close_time"] < now_ms]  # solo candele chiuse
    for c in ["open_time", "close_time"]:
        df[c] = pd.to_datetime(df[c], unit="ms", utc=True)
    df = df.drop(columns="close_time")
    for c in df.columns[1:]:
        df[c] = df[c].astype(float)
    df["trades"] = df["trades"].astype(int)
    return df.sort_values("open_time").reset_index(drop=True)


# ---------------------------------------------------------------- Coin Metrics
CM_URL = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"


def coinmetrics() -> pd.DataFrame:
    params = {
        "assets": "btc", "metrics": "PriceUSD", "frequency": "1d",
        "start_time": "2009-01-01", "page_size": 10000,
    }
    rows, url = [], CM_URL
    while url:
        data = get_json(url, params)
        rows.extend(data["data"])
        url, params = data.get("next_page_url"), {}
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["time"], utc=True)
    df["close"] = df["PriceUSD"].astype(float)
    return df[["date", "close"]].sort_values("date").reset_index(drop=True)


# ---------------------------------------------------------------- main
def save(df: pd.DataFrame, path: Path) -> None:
    df.to_csv(path, index=False, float_format="%.8g", date_format="%Y-%m-%dT%H:%M:%SZ")
    first, last = df.iloc[0, 0], df.iloc[-1, 0]
    print(f"{path.name:40s} {len(df):>8,d} righe  {first:%Y-%m-%d} -> {last:%Y-%m-%d %H:%M}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/btc")
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)

    # Bitstamp: 1d nativo -> 1M e 1w; poi 4h e 1h nativi
    d1 = bitstamp(86400)
    save(resample(d1, "MS"), out / "bitstamp_btcusd_1M.csv")
    save(resample(d1, "W-MON"), out / "bitstamp_btcusd_1w.csv")
    save(d1, out / "bitstamp_btcusd_1d.csv")
    save(bitstamp(14400), out / "bitstamp_btcusd_4h.csv")
    save(bitstamp(3600), out / "bitstamp_btcusd_1h.csv")

    # Binance: tutti nativi
    for tf in ["1M", "1w", "1d", "4h", "1h"]:
        save(binance(tf), out / f"binance_btcusdt_{tf}.csv")

    # Coin Metrics: close giornaliero dal 2010
    save(coinmetrics(), out / "coinmetrics_btc_priceusd_1d.csv")


if __name__ == "__main__":
    main()
