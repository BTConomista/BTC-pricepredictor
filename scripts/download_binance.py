"""Scarica dall'archivio pubblico di Binance (data.binance.vision) funding rate e open interest
del perpetuo BTCUSDT (USDⓈ-M).

Fonte: file zip mensili (funding) e giornalieri (metrics), ognuno con il suo CHECKSUM sha256,
verificato a ogni download. Nessuna chiave API. L'API diretta (fapi.binance.com) non serve:
dà solo gli ultimi 30 giorni di open interest e da alcuni paesi risponde 451.

Output in data/external/binance/:
- funding_btcusdt.csv: un tasso per ogni periodo di funding (di norma 8 ore, dal 2020).
  `date` = inizio del periodo, `available_at` = momento del regolamento (calc_time),
  `funding_rate` = tasso del periodo (0.0001 = 0,01%), `interval_hours`.
- metrics_btcusdt_4h.csv: open interest e rapporti long/short (dal 09/2020), in barre di 4 ore.
  Binance pubblica una fotografia ogni 5 minuti; per prudenza ognuna si considera nota
  5 minuti dopo il suo `create_time`. Per ogni barra: l'ultima fotografia nota alla chiusura
  (open interest, rapporti long/short), la media del rapporto acquisti/vendite dei taker,
  e `n_obs` (fotografie nella barra, 48 se completa). Le fotografie con valori a zero
  (errori dell'archivio) sono scartate.
  `date` = inizio barra, `available_at` = chiusura barra (UTC).

I file mensili del funding escono dopo la fine del mese: il mese in corso manca e va raccolto
dal vivo. Uso:  python scripts/download_binance.py
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

from download_external import ROOT

LIST = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
FILES = "https://data.binance.vision/"
CACHE = Path(os.environ.get("BINANCE_CACHE", Path.home() / ".cache" / "btc-pricepredictor" / "binance"))
SYMBOL = "BTCUSDT"
SNAPSHOT_DELAY = pd.Timedelta(minutes=5)
BAR = "4h"
S = requests.Session()


def get(url: str, params: dict | None = None) -> requests.Response:
    for attempt in range(5):
        try:
            r = S.get(url, params=params, timeout=60)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(3 * 2 ** attempt)
    raise RuntimeError(url)


def list_keys(prefix: str) -> list[str]:
    """Tutti i file .zip sotto un prefisso (l'elenco S3 restituisce 1.000 chiavi per pagina)."""
    keys, marker = [], ""
    while True:
        xml = get(LIST, {"delimiter": "/", "prefix": prefix, "marker": marker}).text
        page = re.findall(r"<Key>([^<]+)</Key>", xml)
        keys += [k for k in page if k.endswith(".zip")]
        if "<IsTruncated>true</IsTruncated>" not in xml:
            return keys
        marker = page[-1]


FUNDING_COLS = ["calc_time", "funding_interval_hours", "last_funding_rate"]
METRICS_COLS = ["create_time", "symbol", "sum_open_interest", "sum_open_interest_value",
                "count_toptrader_long_short_ratio", "sum_toptrader_long_short_ratio",
                "count_long_short_ratio", "sum_taker_long_short_vol_ratio"]


def fetch_zip(key: str, names: list[str]) -> pd.DataFrame:
    """Scarica (o legge dalla cache) un file e ne verifica lo sha256 col CHECKSUM ufficiale."""
    path = CACHE / key
    if not path.exists():
        data = get(FILES + key).content
        expected = get(FILES + key + ".CHECKSUM").text.split()[0]
        if hashlib.sha256(data).hexdigest() != expected:
            raise RuntimeError(f"{key}: checksum non valido")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    with zipfile.ZipFile(path) as z:
        raw = z.read(z.namelist()[0]).decode()
    has_header = raw[:1].isalpha()  # alcuni file non hanno l'intestazione
    df = pd.read_csv(io.StringIO(raw), header=0 if has_header else None, names=names)
    if has_header and list(pd.read_csv(io.StringIO(raw), nrows=0).columns) != names:
        raise RuntimeError(f"{key}: colonne inattese")
    return df


def fetch_all(keys: list[str], names: list[str]) -> list[pd.DataFrame]:
    with ThreadPoolExecutor(8) as ex:
        return list(ex.map(lambda k: fetch_zip(k, names), keys))


def funding() -> pd.DataFrame:
    keys = list_keys(f"data/futures/um/monthly/fundingRate/{SYMBOL}/")
    df = pd.concat(fetch_all(keys, FUNDING_COLS), ignore_index=True)
    calc = pd.to_datetime(df["calc_time"], unit="ms", utc=True).dt.ceil("s")
    out = pd.DataFrame({
        "date": calc.dt.floor("h") - pd.to_timedelta(df["funding_interval_hours"], unit="h"),
        "available_at": calc,
        "funding_rate": df["last_funding_rate"].astype(float),
        "interval_hours": df["funding_interval_hours"].astype(int),
    })
    return out.drop_duplicates("available_at").sort_values("date").reset_index(drop=True)


def metrics() -> pd.DataFrame:
    keys = list_keys(f"data/futures/um/daily/metrics/{SYMBOL}/")
    df = pd.concat(fetch_all(keys, METRICS_COLS), ignore_index=True)
    df["create_time"] = pd.to_datetime(df["create_time"], utc=True)
    df = df.drop_duplicates("create_time").sort_values("create_time")
    # alcune fotografie hanno open interest o rapporti a zero (errori dell'archivio, es. 07/03/2022):
    # diventano mancanti, così la barra usa l'ultima fotografia valida
    vals = METRICS_COLS[2:]
    df[vals] = df[vals].apply(pd.to_numeric, errors="coerce").where(lambda x: x > 0)
    known = df["create_time"] + SNAPSHOT_DELAY
    df["bar_end"] = known.dt.ceil(BAR)
    g = df.groupby("bar_end")
    last = g[["sum_open_interest", "sum_open_interest_value", "count_toptrader_long_short_ratio",
              "sum_toptrader_long_short_ratio", "count_long_short_ratio"]].last()
    out = pd.DataFrame({
        "date": last.index - pd.Timedelta(BAR),
        "available_at": last.index,
        "open_interest_btc": last["sum_open_interest"].astype(float),
        "open_interest_usd": last["sum_open_interest_value"].astype(float),
        "top_trader_account_ls_ratio": last["count_toptrader_long_short_ratio"].astype(float),
        "top_trader_position_ls_ratio": last["sum_toptrader_long_short_ratio"].astype(float),
        "account_ls_ratio": last["count_long_short_ratio"].astype(float),
        "taker_buy_sell_ratio_mean": g["sum_taker_long_short_vol_ratio"].mean().astype(float),
        "n_obs": g.size(),
    }).reset_index(drop=True)
    # la barra in corso non è ancora chiusa: non si salva
    return out[out["available_at"] <= pd.Timestamp.now(tz="UTC")]


def write(name: str, df: pd.DataFrame, desc: str, freq: str) -> dict:
    d = ROOT / "binance"
    d.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    for c in ("date", "available_at"):
        out[c] = out[c].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    out.to_csv(d / f"{name}.csv", index=False, float_format="%.10g")
    print(f"  binance/{name:22s} {len(df):>7,d} righe  {df['date'].min():%Y-%m-%d} -> {df['date'].max():%Y-%m-%d}")
    return {"source": "binance", "series": name, "file": f"binance/{name}.csv", "category": "derivati_crypto",
            "description": desc, "frequency": freq, "first": df["date"].min().date(),
            "last": df["date"].max().date(), "rows": len(df)}


def main() -> None:
    from point_in_time import annotate_catalog
    rows = [
        write("funding_btcusdt", funding(),
              "Funding rate del perpetuo BTCUSDT di Binance (USDⓈ-M), per periodo di regolamento", "8 ore"),
        write("metrics_btcusdt_4h", metrics(),
              "Open interest e rapporti long/short del perpetuo BTCUSDT di Binance, barre di 4 ore", "4 ore"),
    ]
    cat_file = ROOT / "catalog.csv"
    new = pd.DataFrame(rows)
    old = pd.read_csv(cat_file)
    old = old[~old["file"].isin(new["file"])]
    pd.concat([old, new]).sort_values(["source", "category", "series"]).to_csv(cat_file, index=False)
    annotate_catalog()


if __name__ == "__main__":
    main()
