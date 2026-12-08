"""Scarica lo storico di BTC da piattaforme aggiuntive, per confrontarle tra loro.

Serve a capire se un'anomalia nei prezzi è propria di una sola piattaforma
(errore o evento locale) o comune a tutte (movimento reale del mercato).

Fonti (tutte gratuite, senza chiave API):
- CoinMarketCap (endpoint pubblico del sito): media ponderata tra exchange,
  1d dal 2010, 1h dal 2013. Include market cap e supply circolante.
- Bitfinex BTC/USD: dal 31/03/2013, 1h, 4h e 1d nativi.
- Coinbase BTC/USD: dal 20/07/2015, 1h e 1d nativi (4h ricostruito dal 1h).
- OKX BTC/USDT: 1h, 4h e 1d nativi (candele allineate a UTC).
- Yahoo Finance BTC-USD: 1d dal 17/09/2014 (dato aggregato).
- Blockchain.com: prezzo medio giornaliero tra exchange, dal 2010.

Le candele 1w e 1M si ricostruiscono dal 1d con lo stesso metodo di
download_btc_history.py. Timestamp in UTC = apertura della candela.

Uso:  python scripts/download_btc_sources.py [--out data/btc] [--only cmc,bitfinex,...]
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd

from download_btc_history import SESSION, drop_open_candle, get_json, resample, save

SESSION.headers["User-Agent"] = "Mozilla/5.0 (btc-pricepredictor-research)"
OHLCV = ["open_time", "open", "high", "low", "close", "volume"]
NOW = lambda: int(time.time())  # noqa: E731


def finish(df: pd.DataFrame, step: int | None) -> pd.DataFrame:
    df = df.drop_duplicates("open_time").sort_values("open_time").reset_index(drop=True)
    for c in df.columns[1:]:
        df[c] = df[c].astype(float)
    return drop_open_candle(df, step)


def resample_4h(h1: pd.DataFrame) -> pd.DataFrame:
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    agg.update({c: "sum" if "volume" in c else "last" for c in h1.columns if c not in agg and c != "open_time"})
    out = h1.set_index("open_time").resample("4h").agg(agg).dropna(subset=["open"]).reset_index()
    return drop_open_candle(out, 4 * 3600)


# ---------------------------------------------------------------- CoinMarketCap
CMC_URL = "https://api.coinmarketcap.com/data-api/v3/cryptocurrency/historical"


def cmc(interval: str, first: int, window_days: int) -> pd.DataFrame:
    rows, start = [], first
    while start < NOW():
        end = start + window_days * 86400
        data = get_json(CMC_URL, {"id": 1, "convertId": 2781, "timeStart": start,
                                  "timeEnd": end, "interval": interval})
        for q in data["data"]["quotes"]:
            rows.append({"open_time": q["timeOpen"], **{k: q["quote"][k] for k in
                         ["open", "high", "low", "close", "volume", "marketCap", "circulatingSupply"]}})
        start = end
        time.sleep(0.5)
    df = pd.DataFrame(rows).rename(columns={"volume": "volume_usd", "marketCap": "market_cap",
                                            "circulatingSupply": "circulating_supply"})
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    df = df[df["close"] > 0]
    return finish(df, 86400 if interval == "1d" else 3600)


# ---------------------------------------------------------------- Bitfinex
BFX_URL = "https://api-pub.bitfinex.com/v2/candles/trade:{tf}:tBTCUSD/hist"


def bitfinex(tf: str, step: int) -> pd.DataFrame:
    rows, start = [], 0
    while True:
        data = get_json(BFX_URL.format(tf=tf), {"sort": 1, "limit": 10000, "start": start})
        if not data:
            break
        rows.extend(data)
        nxt = data[-1][0] + 1
        if len(data) < 10000 or nxt <= start:
            break
        start = nxt
        time.sleep(3)  # limite: 30 richieste/minuto
    # formato Bitfinex: MTS, OPEN, CLOSE, HIGH, LOW, VOLUME
    df = pd.DataFrame(rows, columns=["open_time", "open", "close", "high", "low", "volume"])
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    return finish(df[OHLCV], step)


# ---------------------------------------------------------------- Coinbase
CB_URL = "https://api.exchange.coinbase.com/products/BTC-USD/candles"
CB_FIRST = 1437350400  # 2015-07-20


def coinbase(step: int) -> pd.DataFrame:
    rows, start = [], CB_FIRST
    while start < NOW():
        end = start + step * 300
        iso = lambda t: pd.Timestamp(t, unit="s", tz="UTC").strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
        data = get_json(CB_URL, {"granularity": step, "start": iso(start), "end": iso(end - 1)})
        rows.extend(data)
        start = end
        time.sleep(0.12)
    # formato Coinbase: time, low, high, open, close, volume
    df = pd.DataFrame(rows, columns=["open_time", "low", "high", "open", "close", "volume"])
    df["open_time"] = pd.to_datetime(df["open_time"], unit="s", utc=True)
    return finish(df[OHLCV], step)


# ---------------------------------------------------------------- OKX
OKX_URL = "https://www.okx.com/api/v5/market/history-candles"


def okx(bar: str, step: int) -> pd.DataFrame:
    rows, after = [], None
    while True:
        params = {"instId": "BTC-USDT", "bar": bar, "limit": 100}
        if after:
            params["after"] = after
        data = get_json(OKX_URL, params)["data"]
        if not data:
            break
        rows.extend(data)
        after = data[-1][0]  # pagina all'indietro nel tempo
        time.sleep(0.12)
    df = pd.DataFrame([r[:6] for r in rows], columns=OHLCV)
    df["open_time"] = pd.to_datetime(df["open_time"].astype("int64"), unit="ms", utc=True)
    return finish(df, step)


# ---------------------------------------------------------------- Yahoo / Blockchain.com
def yahoo() -> pd.DataFrame:
    data = get_json("https://query1.finance.yahoo.com/v8/finance/chart/BTC-USD",
                    {"period1": 1400000000, "period2": NOW(), "interval": "1d"})
    r = data["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({"open_time": pd.to_datetime(r["timestamp"], unit="s", utc=True).normalize(),
                       "open": q["open"], "high": q["high"], "low": q["low"],
                       "close": q["close"], "volume_usd": q["volume"]}).dropna(subset=["close"])
    return finish(df, 86400)


def blockchain_com() -> pd.DataFrame:
    data = get_json("https://api.blockchain.info/charts/market-price",
                    {"timespan": "all", "format": "json", "sampled": "false"})
    df = pd.DataFrame(data["values"]).rename(columns={"x": "date", "y": "price_avg"})
    df["date"] = pd.to_datetime(df["date"], unit="s", utc=True)
    return df[df["price_avg"] > 0].reset_index(drop=True)


# ---------------------------------------------------------------- main
def save_set(name: str, d1: pd.DataFrame, h4: pd.DataFrame | None, h1: pd.DataFrame | None, out: Path):
    save(resample(d1, "MS"), out / f"{name}_1M.csv")
    save(resample(d1, "W-MON"), out / f"{name}_1w.csv")
    save(d1, out / f"{name}_1d.csv")
    if h4 is not None:
        save(h4, out / f"{name}_4h.csv")
    if h1 is not None:
        save(h1, out / f"{name}_1h.csv")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/btc")
    ap.add_argument("--only", default="cmc,bitfinex,coinbase,okx,yahoo,blockchain")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    only = set(args.only.split(","))

    if "cmc" in only:
        h1 = cmc("1h", 1367020800, 30)  # dal 27/04/2013
        save_set("coinmarketcap_btcusd", cmc("1d", 1262304000, 365), resample_4h(h1), h1, out)
    if "bitfinex" in only:
        save_set("bitfinex_btcusd", bitfinex("1D", 86400), bitfinex("4h", 14400),
                 bitfinex("1h", 3600), out)
    if "coinbase" in only:
        h1 = coinbase(3600)
        save_set("coinbase_btcusd", coinbase(86400), resample_4h(h1), h1, out)
    if "okx" in only:
        save_set("okx_btcusdt", okx("1Dutc", 86400), okx("4H", 14400), okx("1H", 3600), out)
    if "yahoo" in only:
        save_set("yahoo_btcusd", yahoo(), None, None, out)
    if "blockchain" in only:
        save(blockchain_com(), out / "blockchaincom_btc_priceavg_1d.csv")


if __name__ == "__main__":
    main()
