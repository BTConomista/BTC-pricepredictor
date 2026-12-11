"""Scarica dall'archivio pubblico di Binance (data.binance.vision) funding rate e open interest
del perpetuo BTCUSDT (USDⓈ-M).

Fonte: file zip mensili (funding) e giornalieri (metrics), ognuno con il suo CHECKSUM sha256,
verificato a ogni download. Nessuna chiave API. L'API diretta (fapi.binance.com) non serve:
dà solo gli ultimi 30 giorni di open interest e da alcuni paesi risponde 451.

Output in data/external/binance/:
- funding_btcusdt.csv: un tasso per ogni periodo di funding (di norma 8 ore, dal 2020).
  `date` = inizio del periodo, `available_at` = momento del regolamento (calc_time),
  `funding_rate` = tasso del periodo (0.0001 = 0,01%), `interval_hours`, `is_estimate`
  (True = stimato dal premium index, in attesa del file mensile ufficiale).
- metrics_btcusdt_4h.csv: open interest e rapporti long/short (dal 09/2020), in barre di 4 ore.
  Binance pubblica una fotografia ogni 5 minuti; per prudenza ognuna si considera nota
  5 minuti dopo il suo `create_time`. Per ogni barra: l'ultima fotografia nota alla chiusura
  (open interest, rapporti long/short), la media del rapporto acquisti/vendite dei taker,
  e `n_obs` (fotografie nella barra, 48 se completa). Le fotografie con valori a zero
  (errori dell'archivio) sono scartate.
  `date` = inizio barra, `available_at` = chiusura barra (UTC).

Il funding ufficiale esce in file MENSILI: per i giorni dopo l'ultimo file mensile il tasso è
STIMATO (`is_estimate = True`) dai file giornalieri del premium index a 1 minuto, con la formula
di Binance: P = media pesata (pesi 1, 2, ..., n) del premium index nel periodo; funding =
P + clamp(0,01% - P, -0,05%, +0,05%), limitato a +-0,3%. Sui mesi con il dato ufficiale l'errore
è in mediana 0,013 punti base (0,0000013), al massimo 0,15: lo script lo rimisura a ogni
esecuzione. Quando esce il file mensile, il valore ufficiale sostituisce la stima.

Perché l'archivio e non l'API: l'API (fapi.binance.com) risponde 451 da alcuni paesi, compresi
i server cloud negli USA; l'archivio pubblico no. I file giornalieri arrivano il giorno dopo.
Uso:  python scripts/download_binance.py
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


PREMIUM_COLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume",
                "count", "taker_buy_volume", "taker_buy_quote_volume", "ignore"]
INTEREST, CLAMP, CAP = 0.0001, 0.0005, 0.003   # parametri del funding di BTCUSDT (per 8 ore)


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


def estimate_funding(premium: pd.DataFrame, starts: pd.Series, hours: int = 8) -> pd.Series:
    """Funding di ogni periodo dal premium index a 1 minuto (media pesata 1..n, poi clamp e limite).
    Ogni minuto è riassunto dalla media di apertura, massimo, minimo e chiusura (12 campioni da 5 s).
    NaN se mancano più di 10 minuti nel periodo."""
    x = premium[["open", "high", "low", "close"]].astype(float).mean(axis=1)
    x.index = pd.to_datetime(premium["open_time"], unit="ms", utc=True)
    x = x.sort_index()
    out = []
    for t in starts:
        w = x[(x.index >= t) & (x.index < t + pd.Timedelta(hours=hours))]
        w = w.dropna()
        # Duplicated or off-grid samples are not independent observations.
        minutes = (w.index - t) / pd.Timedelta(minutes=1)
        if w.index.has_duplicates or (minutes % 1 != 0).any() or len(w) < hours * 60 - 10:
            out.append(float("nan"))
            continue
        n = pd.Series(minutes + 1, index=w.index, dtype=float)
        p = (w * n).sum() / n.sum()
        out.append(min(max(p + min(max(INTEREST - p, -CLAMP), CLAMP), -CAP), CAP))
    return pd.Series(out, index=starts.index)


def premium_days(days: list[pd.Timestamp]) -> pd.DataFrame:
    keys = [f"data/futures/um/daily/premiumIndexKlines/{SYMBOL}/1m/{SYMBOL}-1m-{d:%Y-%m-%d}.zip" for d in days]
    have = set(list_keys(f"data/futures/um/daily/premiumIndexKlines/{SYMBOL}/1m/{SYMBOL}-1m-{days[0]:%Y-%m}"))
    if len(days) > 1 and f"{days[-1]:%Y-%m}" != f"{days[0]:%Y-%m}":
        have |= set(list_keys(f"data/futures/um/daily/premiumIndexKlines/{SYMBOL}/1m/{SYMBOL}-1m-{days[-1]:%Y-%m}"))
    keys = [k for k in keys if k in have]
    return pd.concat(fetch_all(keys, PREMIUM_COLS), ignore_index=True) if keys else pd.DataFrame(columns=PREMIUM_COLS)


def funding_with_estimates(official: pd.DataFrame) -> pd.DataFrame:
    """Aggiunge le stime per i periodi dopo l'ultimo file mensile e misura l'errore sull'ultimo
    mese ufficiale (stessa formula, dati dello stesso archivio)."""
    official = official.assign(is_estimate=False)
    if (official["interval_hours"].tail(30) != 8).any():
        print("  ! intervallo di funding diverso da 8 ore: nessuna stima")
        return official
    # 1) controllo: ultimi 30 giorni ufficiali
    last = official["available_at"].max()
    check = official[official["available_at"] > last - pd.Timedelta(days=30)]
    days = list(pd.date_range(check["date"].min().normalize(), last.normalize(), freq="D"))
    est = estimate_funding(premium_days(days), check["date"])
    err_bp = (est - check["funding_rate"]).abs() * 1e4
    print(f"  stima del funding sugli ultimi {err_bp.notna().sum()} periodi ufficiali: errore mediano "
          f"{err_bp.median():.3f} pb, massimo {err_bp.max():.3f} pb")
    if err_bp.notna().mean() < 0.9 or not err_bp.median() < 0.1:
        print("  ! copertura inferiore al 90% o errore mediano troppo alto: nessuna stima")
        return official
    # 2) stime per i periodi successivi, fino all'ultimo giorno chiuso presente nell'archivio
    today = pd.Timestamp.now(tz="UTC").normalize()
    starts = pd.Series(pd.date_range(last.floor("h"), today - pd.Timedelta(hours=8), freq="8h"))
    if starts.empty:
        return official
    prem = premium_days(list(pd.date_range(starts.min().normalize(), today - pd.Timedelta(days=1), freq="D")))
    rates = estimate_funding(prem, starts) if len(prem) else pd.Series(dtype=float)
    new = pd.DataFrame({"date": starts, "available_at": starts + pd.Timedelta(hours=8),
                        "funding_rate": rates.reindex(starts.index), "interval_hours": 8, "is_estimate": True}).dropna()
    return pd.concat([official, new], ignore_index=True).sort_values("date").reset_index(drop=True)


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
        write("funding_btcusdt", funding_with_estimates(funding()),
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
