"""Leva, premi e dati di rete da API pubbliche (senza chiave). Uscita PRIVATA in data/private/.

- bitfinex  posizioni a margine long e short su BTC/USD (BTC), ultimo valore di ogni ora  dal 11/2016
- okx       funding del perpetuo BTC-USDT-SWAP (l'API dà ~3 mesi: si accumula da oggi);
            open interest e volume, rapporto long/short dei conti, volumi taker (BTC, ~6 mesi)
- upbit     BTC in won (KRW-BTC), candele giornaliere (giorno UTC) e orarie       dal 09/2017
- coinbase  BTC-USD e USDT-USD, candele orarie (per il Coinbase premium)          dal 07/2015
- mempool   hashrate, difficoltà, ricompense e fee medie per blocco (mempool.space)

Da eseguire OGNI GIORNO (passo `crypto_markets` di daily_update.py): OKX conserva solo da 3 giorni a
6 mesi secondo la serie, quindi un giro saltato a lungo crea buchi non recuperabili.

Uso:  python scripts/download_crypto_markets.py [--only bitfinex,okx,upbit,coinbase,mempool]
"""

from __future__ import annotations

import argparse
import time

import pandas as pd
import requests

from data_store import append_new, now_utc, private_path, read, write_private

S = requests.Session()
S.headers["User-Agent"] = "research-data-client/1.0"
HOUR = pd.Timedelta(hours=1)
DAY = pd.Timedelta(days=1)


def get(url: str, params: dict | None = None, pause: float = 0.0, retries: int = 6, backoff: float = 5.0):
    for attempt in range(retries):
        try:
            r = S.get(url, params=params, timeout=60)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(3 + backoff * attempt)
                continue
            r.raise_for_status()
            if pause:
                time.sleep(pause)
            return r.json()
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(3 + backoff * attempt)
    raise RuntimeError(f"{url}: troppi errori o limite di frequenza")


def rights(source: str) -> str:
    return f"API pubblica {source}; uso privato, ripubblicazione non verificata"


# ------------------------------------------------------------------ Bitfinex
def bitfinex_side(side: str, start: pd.Timestamp) -> pd.Series:
    """Pagine da 10.000 minuti (~7 giorni). Limite di frequenza severo: una richiesta ogni ~3 s.
    Se l'API blocca a metà, restituisce la parte scaricata: il giro successivo riprende da lì."""
    url = f"https://api-pub.bitfinex.com/v2/stats1/pos.size:1m:tBTCUSD:{side}/hist"
    rows, t = [], int(start.timestamp() * 1000)
    while True:
        try:   # se l'IP viene bloccato (circa 1 minuto) si aspetta fino a ~4 minuti prima di arrendersi
            page = get(url, {"limit": 10000, "sort": 1, "start": t}, pause=3.5, retries=8, backoff=10)
        except Exception as e:
            print(f"  ! Bitfinex {side}: interrotto a {pd.Timestamp(t, unit='ms', tz='UTC')} ({e})")
            break
        if not page:
            break
        rows += page
        last = page[-1][0]
        if len(page) < 10000 or last <= t:
            break
        t = last + 1
    df = pd.DataFrame(rows, columns=["ms", side])
    df["date"] = pd.to_datetime(df["ms"], unit="ms", utc=True).dt.floor("h")
    return df.sort_values("ms").groupby("date")[side].last()


def bitfinex() -> None:
    """Ogni lato riprende dalla propria ultima ora salvata (l'API blocca spesso a metà: servono più giri).
    Le ore già complete non cambiano; si riempiono solo i valori mancanti e l'ultima ora, forse parziale."""
    rel = "bitfinex/margin_positions_btcusd_1h.csv"
    old = read(private_path(rel))
    base = old.set_index("date")[["long_btc", "short_btc"]] if old is not None else pd.DataFrame(columns=["long_btc", "short_btc"])
    new = {}
    for side in ("long", "short"):
        have = base[f"{side}_btc"].dropna()
        start = have.index.max() if len(have) else pd.Timestamp("2016-01-01", tz="UTC")
        new[f"{side}_btc"] = bitfinex_side(side, start)
    fresh = pd.concat(new, axis=1)
    if fresh.empty:
        print("  Bitfinex: nessun dato nuovo")
        return
    df = fresh.combine_first(base) if len(base) else fresh
    df.index.name = "date"
    df = df.reset_index()
    df["available_at"] = df["date"] + HOUR
    df = df[df["available_at"] <= now_utc()]
    df["long_short_ratio"] = df["long_btc"] / df["short_btc"]
    df = df[["date", "available_at", "long_btc", "short_btc", "long_short_ratio"]]
    write_private(rel, df, source="bitfinex", category="derivati_crypto",
                  description="Posizioni a margine long e short su BTC/USD di Bitfinex (BTC), ultimo valore dell'ora",
                  rights=rights("Bitfinex"), availability_rule="fine dell'ora")
    print(f"    long fino a {df.dropna(subset=['long_btc'])['date'].max()}, short fino a {df.dropna(subset=['short_btc'])['date'].max()}")


# ------------------------------------------------------------------ OKX
OKX = "https://www.okx.com/api/v5/"


def okx_funding() -> None:
    rel = "okx/funding_btcusdt_swap.csv"
    old = read(private_path(rel))
    rows, after = [], ""
    while True:
        p = {"instId": "BTC-USDT-SWAP", "limit": 100}
        if after:
            p["after"] = after
        data = get(OKX + "public/funding-rate-history", p, pause=0.3)["data"]
        if not data:
            break
        rows += data
        after = data[-1]["fundingTime"]
        if old is not None and pd.Timestamp(int(after), unit="ms", tz="UTC") < old["date"].max():
            break
    df = pd.DataFrame(rows)
    t = pd.to_datetime(df["fundingTime"].astype("int64"), unit="ms", utc=True)
    new = pd.DataFrame({"date": t, "available_at": t, "funding_rate": df["fundingRate"].astype(float),
                        "realized_rate": pd.to_numeric(df.get("realizedRate"), errors="coerce")})
    out, n = append_new(old, new)
    write_private(rel, out, source="okx", category="derivati_crypto",
                  description="Funding del perpetuo BTC-USDT-SWAP di OKX (l'API conserva ~3 mesi: archivio da dic 2026)",
                  rights=rights("OKX"), availability_rule="istante del regolamento")
    print(f"    +{n} regolamenti")


def okx_rubik(endpoint: str, cols: list[str], rel: str, desc: str, period: str, extra: dict | None = None) -> None:
    span = {"1D": DAY, "1H": HOUR}[period]
    data = get(OKX + "rubik/stat/" + endpoint, {"ccy": "BTC", "period": period, **(extra or {})}, pause=0.3)["data"]
    df = pd.DataFrame(data, columns=["ms", *cols])
    df["date"] = pd.to_datetime(df["ms"].astype("int64"), unit="ms", utc=True)
    df["available_at"] = df["date"] + span
    df = df[df["available_at"] <= now_utc()]           # solo periodi chiusi
    for c in cols:
        df[c] = df[c].astype(float)
    out, n = append_new(read(private_path(rel)), df[["date", "available_at", *cols]])
    write_private(rel, out, source="okx", category="derivati_crypto", description=desc, rights=rights("OKX"),
                  availability_rule="chiusura del periodo (giorni OKX: 16:00 UTC)" if period == "1D"
                  else "chiusura dell'ora")
    print(f"    +{n} periodi")


def okx() -> None:
    okx_funding()
    for period, tag in (("1D", "1d"), ("1H", "1h")):
        okx_rubik("contracts/open-interest-volume", ["open_interest_usd", "volume_usd"],
                  f"okx/oi_volume_btc_{tag}.csv", f"OKX, contratti BTC: open interest e volume in USD ({tag})", period)
        okx_rubik("contracts/long-short-account-ratio", ["long_short_account_ratio"],
                  f"okx/long_short_ratio_btc_{tag}.csv", f"OKX, contratti BTC: rapporto conti long/short ({tag})", period)
        okx_rubik("taker-volume", ["taker_sell_volume", "taker_buy_volume"], f"okx/taker_volume_btc_{tag}.csv",
                  f"OKX, contratti BTC: volume taker in vendita e in acquisto ({tag})", period,
                  {"instType": "CONTRACTS"})


# ------------------------------------------------------------------ Upbit
def upbit_candles(path: str, since: pd.Timestamp) -> pd.DataFrame:
    url = f"https://api.upbit.com/v1/candles/{path}"
    rows, to = [], None
    while True:
        p = {"market": "KRW-BTC", "count": 200}
        if to:
            p["to"] = to
        page = get(url, p, pause=0.15)
        if not page:
            break
        rows += page
        first = pd.Timestamp(page[-1]["candle_date_time_utc"], tz="UTC")
        if first <= since or len(page) < 200:
            break
        to = first.strftime("%Y-%m-%dT%H:%M:%S")   # 'to' esclusivo, in UTC
    df = pd.DataFrame(rows).drop_duplicates("candle_date_time_utc")
    return pd.DataFrame({"date": pd.to_datetime(df["candle_date_time_utc"], utc=True),
                         "open": df["opening_price"], "high": df["high_price"], "low": df["low_price"],
                         "close": df["trade_price"], "volume_btc": df["candle_acc_trade_volume"],
                         "value_krw": df["candle_acc_trade_price"]})


def upbit() -> None:
    for path, rel, span, tag in (("days", "upbit/krw_btc_1d.csv", DAY, "giornaliere (giorno UTC)"),
                                 ("minutes/60", "upbit/krw_btc_1h.csv", HOUR, "orarie")):
        old = read(private_path(rel))
        since = old["date"].max() - 2 * span if old is not None else pd.Timestamp("2017-01-01", tz="UTC")
        df = upbit_candles(path, since)
        df.insert(1, "available_at", df["date"] + span)
        df = df[df["available_at"] <= now_utc()]
        out, n = append_new(old, df)
        write_private(rel, out, source="upbit", category="prezzi_btc",
                      description=f"Upbit KRW-BTC, candele {tag}: prezzo in won e volumi",
                      rights=rights("Upbit"), availability_rule="chiusura della candela")
        print(f"    +{n} candele")


# ------------------------------------------------------------------ Coinbase
def coinbase_product(product: str, first: str) -> None:
    rel = f"coinbase/{product.lower().replace('-', '_')}_1h.csv"
    old = read(private_path(rel))
    start = old["date"].max() - DAY if old is not None else pd.Timestamp(first, tz="UTC")
    end, rows = now_utc().floor("h"), []
    t = start
    while t < end:
        t2 = min(t + 300 * HOUR, end)
        page = get(f"https://api.exchange.coinbase.com/products/{product}/candles",
                   {"granularity": 3600, "start": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "end": t2.strftime("%Y-%m-%dT%H:%M:%SZ")}, pause=0.15)
        rows += page
        t = t2
    if not rows:
        print(f"  {product}: nessun dato")
        return
    df = pd.DataFrame(rows, columns=["ts", "low", "high", "open", "close", "volume"]).drop_duplicates("ts")
    df["date"] = pd.to_datetime(df["ts"], unit="s", utc=True)
    df["available_at"] = df["date"] + HOUR
    df = df[df["available_at"] <= now_utc()]
    df = df[["date", "available_at", "open", "high", "low", "close", "volume"]]
    if old is not None:
        old = old[old["date"] < start]   # le ultime ore vengono riscaricate per intero
    out, n = append_new(old, df)
    write_private(rel, out, source="coinbase", category="prezzi_btc",
                  description=f"Coinbase {product}, candele orarie (ore senza scambi assenti)",
                  rights=rights("Coinbase Exchange"), availability_rule="chiusura della candela oraria")
    print(f"    +{n} ore")


def coinbase() -> None:
    coinbase_product("BTC-USD", "2015-07-20")
    coinbase_product("USDT-USD", "2021-04-01")


# ------------------------------------------------------------------ mempool.space
def mempool() -> None:
    base = "https://mempool.space/api/v1/mining/"
    h = get(base + "hashrate/all")
    hr = pd.DataFrame(h["hashrates"])
    hr["date"] = pd.to_datetime(hr["timestamp"], unit="s", utc=True).dt.normalize()
    diff = pd.DataFrame(h["difficulty"])
    diff["date"] = pd.to_datetime(diff["time"], unit="s", utc=True)
    hr = pd.merge_asof(hr.sort_values("date"), diff[["date", "difficulty", "height"]].sort_values("date"),
                       on="date", direction="backward")
    hr = hr.groupby("date", as_index=False).last()
    today = now_utc().normalize()   # il giorno UTC in corso è parziale: si salva solo da domani
    out = pd.DataFrame({"date": hr["date"], "available_at": hr["date"] + 2 * DAY,
                        "hashrate_ehs": hr["avgHashrate"] / 1e18, "difficulty": hr["difficulty"],
                        "difficulty_epoch_start_height": hr["height"]})
    out = out[out["date"] < today]
    write_private("mempool/hashrate_difficulty_1d.csv", out, source="mempool", category="onchain",
                  description="Hashrate medio giornaliero (EH/s) e difficoltà in vigore (mempool.space)",
                  rights=rights("mempool.space"),
                  availability_rule="giorno successivo +1 giorno di margine (stima ricalcolata sui blocchi)")
    rew = pd.DataFrame(get(base + "blocks/rewards/all"))
    fee = pd.DataFrame(get(base + "blocks/fees/all"))
    rf = rew.merge(fee[["timestamp", "avgFees"]], on="timestamp", how="left")
    t = pd.to_datetime(rf["timestamp"], unit="s", utc=True)
    out = pd.DataFrame({"date": t, "available_at": t + 2 * DAY, "avg_height": rf["avgHeight"],
                        "avg_reward_btc": rf["avgRewards"] / 1e8, "avg_fees_btc": rf["avgFees"] / 1e8})
    out = out[out["date"] < today].drop_duplicates("date").sort_values("date")
    write_private("mempool/block_rewards.csv", out, source="mempool", category="onchain",
                  description="Ricompensa e fee medie per blocco (BTC) e altezza media, intervalli di mempool.space",
                  rights=rights("mempool.space"), availability_rule="istante dell'intervallo +2 giorni di margine")


TASKS = {"bitfinex": bitfinex, "okx": okx, "upbit": upbit, "coinbase": coinbase, "mempool": mempool}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(TASKS))
    failed = []
    for name in ap.parse_args().only.split(","):
        print(f"{name}")
        try:
            TASKS[name]()
        except Exception as e:
            failed.append(name)
            print(f"  ! errore {name}: {e}")
    if failed:
        raise SystemExit(f"falliti: {failed}")


if __name__ == "__main__":
    main()
