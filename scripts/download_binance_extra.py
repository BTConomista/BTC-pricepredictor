"""Archivio pubblico Binance (data.binance.vision), serie aggiuntive. Uscita PRIVATA.

I dati di exchange non hanno diritti di ripubblicazione verificati: si salvano in
data/private/binance/ (esclusa da git). Ogni file scaricato è verificato col suo CHECKSUM.

Serie (BTCUSDT, candele orarie UTC; una candela è nota alla sua chiusura):
- perpetuo USDⓈ-M: OHLCV, numero di scambi, volume taker in acquisto, mark price, index price,
  premium index (base del funding)                                   dal 01/2020
- spot: OHLCV e volume taker                                         dal 08/2017
- bookDepth del perpetuo: liquidità cumulata entro ±0,2/1/2/3/4/5% dal prezzo, media oraria
  delle fotografie (~30 s) e squilibrio denaro/lettera              dal 01/01/2023
- BVOL: indice di volatilità implicita delle opzioni Binance, OHLC orario dal 20/06/2023
- funding e open interest: copie private aggiornate (i file in data/external/binance restano
  fermi, come da registro di pubblicazione).

Non scaricato: EOHSummary (riepilogo orario delle opzioni) copre solo 18/05–23/10/2023;
liquidationSnapshot per BTCUSDT è vuoto.

Da eseguire OGNI GIORNO (passo `binance_extra` di daily_update.py): l'archivio pubblica un file al giorno.

Uso:  python scripts/download_binance_extra.py [--only perp,spot,bookdepth,bvol,funding]
"""

from __future__ import annotations

import argparse
import hashlib
import io
import re
import zipfile
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

import download_binance as bn
from data_store import append_new, private_path, read, write_private

RIGHTS = "archivio pubblico Binance (data.binance.vision); uso privato, ripubblicazione non verificata"
KLINE_COLS = bn.PREMIUM_COLS
HOUR = pd.Timedelta(hours=1)


def _period(key: str) -> tuple[str, pd.Timestamp]:
    m = re.search(r"-(\d{4}-\d{2})(-\d{2})?\.zip$", key)
    if not m:
        raise ValueError(key)
    if m.group(2):
        return "day", pd.Timestamp(m.group(1) + m.group(2), tz="UTC")
    return "month", pd.Timestamp(m.group(1) + "-01", tz="UTC")


def needed_keys(monthly: str, daily: str, have_until: pd.Timestamp | None) -> list[str]:
    """File mensili non ancora coperti, poi file giornalieri dopo l'ultimo mese pubblicato."""
    keys, month_end = [], None
    for k in bn.list_keys(monthly):
        _, start = _period(k)
        end = start + pd.DateOffset(months=1)
        month_end = end if month_end is None else max(month_end, end)
        if have_until is None or end - HOUR > have_until:
            keys.append(k)
    for k in bn.list_keys(daily):
        _, day = _period(k)
        if month_end is not None and day < month_end:
            continue
        if have_until is None or day + pd.Timedelta(days=1) - HOUR > have_until:
            keys.append(k)
    return keys


def _ms(x: pd.Series) -> pd.Series:
    """Tempi in ms (o in µs nei file spot dal 2025) -> Timestamp UTC."""
    x = pd.to_numeric(x)
    return pd.to_datetime(x.where(x < 10**14, x // 1000), unit="ms", utc=True)


def klines(market: str, kind: str, have_until: pd.Timestamp | None) -> pd.DataFrame:
    base = f"data/{market}/%s/{kind}/BTCUSDT/1h/"
    keys = needed_keys(base % "monthly", base % "daily", have_until)
    with ThreadPoolExecutor(8) as ex:
        parts = list(ex.map(lambda k: bn.fetch_zip(k, KLINE_COLS), keys))
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts, ignore_index=True)
    df["date"] = _ms(df["open_time"])
    return df.drop_duplicates("date").sort_values("date")


def perp() -> None:
    rel = "binance/perp_btcusdt_1h.csv"
    old = read(private_path(rel))
    have = old["date"].max() if old is not None else None
    k = klines("futures/um", "klines", have)
    if k.empty:
        print("  perpetuo: nessun file nuovo")
        return
    out = pd.DataFrame({"date": k["date"], "available_at": k["date"] + HOUR,
                        "open": k["open"], "high": k["high"], "low": k["low"], "close": k["close"],
                        "volume": k["volume"], "quote_volume": k["quote_volume"], "trades": k["count"],
                        "taker_buy_volume": k["taker_buy_volume"],
                        "taker_buy_quote_volume": k["taker_buy_quote_volume"]})
    for kind, col in (("markPriceKlines", "mark_close"), ("indexPriceKlines", "index_close"),
                      ("premiumIndexKlines", "premium_close")):
        extra = klines("futures/um", kind, have)
        if not extra.empty:
            out = out.merge(extra[["date", "close"]].rename(columns={"close": col}), on="date", how="left")
    out = out[out["date"] + HOUR <= pd.Timestamp.now(tz="UTC")]   # solo candele chiuse
    df, n = append_new(old, out)
    write_private(rel, df, source="binance", category="derivati_crypto",
                  description="Perpetuo BTCUSDT Binance: OHLCV orario, taker buy, mark, index e premium index",
                  rights=RIGHTS, availability_rule="chiusura della candela oraria")
    print(f"    +{n} ore")


def spot() -> None:
    rel = "binance/spot_btcusdt_1h.csv"
    old = read(private_path(rel))
    k = klines("spot", "klines", old["date"].max() if old is not None else None)
    if k.empty:
        print("  spot: nessun file nuovo")
        return
    out = pd.DataFrame({"date": k["date"], "available_at": k["date"] + HOUR,
                        "open": k["open"], "high": k["high"], "low": k["low"], "close": k["close"],
                        "volume": k["volume"], "quote_volume": k["quote_volume"], "trades": k["count"],
                        "taker_buy_volume": k["taker_buy_volume"]})
    out = out[out["date"] + HOUR <= pd.Timestamp.now(tz="UTC")]
    df, n = append_new(old, out)
    write_private(rel, df, source="binance", category="prezzi_btc",
                  description="Spot BTCUSDT Binance: OHLCV orario e volume taker in acquisto",
                  rights=RIGHTS, availability_rule="chiusura della candela oraria")
    print(f"    +{n} ore")


def _fetch_raw(key: str) -> str:
    """File grande: verificato col CHECKSUM ma non messo in cache (centinaia di MB in totale)."""
    data = bn.get(bn.FILES + key).content
    expected = bn.get(bn.FILES + key + ".CHECKSUM").text.split()[0]
    if hashlib.sha256(data).hexdigest() != expected:
        raise RuntimeError(f"{key}: checksum non valido")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return z.read(z.namelist()[0]).decode()


def _level(p: float) -> str:
    side = "bid" if p < 0 else "ask"
    return f"{side}_{abs(p):g}pct".replace(".", "_")


def bookdepth_hourly(raw: str) -> pd.DataFrame:
    d = pd.read_csv(io.StringIO(raw))
    if list(d.columns) != ["timestamp", "percentage", "depth", "notional"]:
        raise RuntimeError("bookDepth: colonne inattese")
    d["date"] = pd.to_datetime(d["timestamp"], utc=True).dt.floor("h")
    g = d.groupby(["date", "percentage"]).agg(notional=("notional", "mean"), depth=("depth", "mean"))
    wide = g["notional"].unstack()
    wide.columns = [f"{_level(p)}_usd" for p in wide.columns]
    depth = g["depth"].unstack()
    depth.columns = [f"{_level(p)}_btc" for p in depth.columns]
    snaps = d.groupby("date")["timestamp"].nunique().rename("n_snapshots")
    out = pd.concat([wide, depth, snaps], axis=1).reset_index()
    for p in ("1", "2", "5"):
        b, a = out.get(f"bid_{p}pct_usd"), out.get(f"ask_{p}pct_usd")
        if b is not None and a is not None:
            out[f"imbalance_{p}pct"] = (b - a) / (b + a)
    return out


def bvol_hourly(raw: str) -> pd.DataFrame:
    d = pd.read_csv(io.StringIO(raw))
    if "index_value" not in d or "calc_time" not in d:
        raise RuntimeError("BVOL: colonne inattese")
    d["date"] = _ms(d["calc_time"]).dt.floor("h")
    g = d.sort_values("calc_time").groupby("date")["index_value"]
    return pd.DataFrame({"open": g.first(), "high": g.max(), "low": g.min(), "close": g.last(),
                         "n_obs": g.size()}).reset_index()


def daily_dataset(rel: str, prefix: str, parse, desc: str, category: str) -> None:
    old = read(private_path(rel))
    have = old["date"].max() if old is not None else None
    keys = [k for k in bn.list_keys(prefix)
            if have is None or _period(k)[1] + pd.Timedelta(days=1) - HOUR > have]
    if not keys:
        print(f"  {rel}: nessun file nuovo")
        return
    print(f"  {rel}: {len(keys)} file giornalieri da scaricare")
    with ThreadPoolExecutor(8) as ex:
        parts = list(ex.map(lambda k: parse(_fetch_raw(k)), keys))
    new = pd.concat(parts, ignore_index=True)
    new = new.groupby("date", as_index=False).last()   # un'ora a cavallo di due file: tiene l'ultimo
    new.insert(1, "available_at", new["date"] + HOUR)
    new = new[new["available_at"] <= pd.Timestamp.now(tz="UTC")]
    df, n = append_new(old, new)
    write_private(rel, df, source="binance", category=category, description=desc, rights=RIGHTS,
                  availability_rule="fine dell'ora (media o OHLC delle osservazioni dell'ora)")
    print(f"    +{n} ore")


def bookdepth() -> None:
    daily_dataset("binance/bookdepth_btcusdt_1h.csv", "data/futures/um/daily/bookDepth/BTCUSDT/", bookdepth_hourly,
                  "Liquidità dell'order book del perpetuo BTCUSDT entro ±0,2–5% dal prezzo (media oraria) "
                  "e squilibrio denaro/lettera", "derivati_crypto")


def bvol() -> None:
    daily_dataset("binance/bvol_btc_1h.csv", "data/option/daily/BVOLIndex/BTCBVOLUSDT/", bvol_hourly,
                  "Indice di volatilità implicita BVOL (opzioni BTC Binance), OHLC orario", "derivati_crypto")


def funding_metrics() -> None:
    """Copie private di funding e open interest (stesso codice di download_binance.py)."""
    f = bn.funding_with_estimates(bn.funding())
    write_private("binance/funding_btcusdt.csv", f, source="binance", category="derivati_crypto",
                  description="Funding rate del perpetuo BTCUSDT (ufficiale + stime dal premium index, is_estimate)",
                  rights=RIGHTS, availability_rule="istante del regolamento")
    m = bn.metrics()
    write_private("binance/metrics_btcusdt_4h.csv", m, source="binance", category="derivati_crypto",
                  description="Open interest e rapporti long/short del perpetuo BTCUSDT, barre di 4 ore",
                  rights=RIGHTS, availability_rule="chiusura della barra; fotografie note 5 minuti dopo")


TASKS = {"perp": perp, "spot": spot, "bookdepth": bookdepth, "bvol": bvol, "funding": funding_metrics}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(TASKS))
    only = ap.parse_args().only.split(",")
    failed = []
    for name in only:
        print(f"Binance {name}")
        try:
            TASKS[name]()
        except Exception as e:   # una serie che fallisce non ferma le altre
            failed.append(name)
            print(f"  ! errore {name}: {e}")
    if failed:
        raise SystemExit(f"falliti: {failed}")


if __name__ == "__main__":
    main()
