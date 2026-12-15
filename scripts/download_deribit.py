"""Deribit (API pubblica, senza chiave). Uscita PRIVATA in data/private/deribit/.

Serie storiche:
- DVOL BTC ed ETH: indice di volatilità implicita a 30 giorni, OHLC orario      dal 24/03/2021
- funding del perpetuo BTC-PERPETUAL: interesse orario e a 8 ore, prezzo indice  dal 05/2019

Fotografie (nessuno storico gratuito: si accumulano da oggi, una per esecuzione):
- opzioni BTC per scadenza: open interest call/put, put/call ratio, volatilità ATM, skew 25 delta
  (risk reversal), max pain;
- opzioni BTC per strike: open interest call/put e gamma esposta (Black-Scholes con la mark IV);
- futures BTC: basis rispetto all'indice, annualizzato, open interest e volumi (sostituisce il
  basis CME, che richiederebbe Yahoo o dati CME a pagamento);
- risposta grezza delle opzioni, compressa, in deribit/raw/ (archivio privato).

Da eseguire OGNI GIORNO (passo `deribit` di daily_update.py): le fotografie non hanno storico, un giorno
saltato è perso.

Uso:  python scripts/download_deribit.py [--only dvol,funding,snapshot]
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import re
import time

import numpy as np
import pandas as pd
import requests

from data_store import PRIVATE, append_new, now_utc, private_path, read, write_private

API = "https://www.deribit.com/api/v2/public/"
RIGHTS = "API pubblica Deribit; uso privato, ripubblicazione non verificata"
S = requests.Session()
S.headers["User-Agent"] = "research-data-client/1.0"
HOUR = pd.Timedelta(hours=1)
MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP",
                                       "OCT", "NOV", "DEC"], start=1)}


def call(method: str, **params):
    for attempt in range(5):
        try:
            r = S.get(API + method, params=params, timeout=60)
            if r.status_code == 429:
                time.sleep(2 + attempt * 3)
                continue
            r.raise_for_status()
            return r.json()["result"]
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 + attempt * 3)
    raise RuntimeError(method)


def ms(ts: pd.Timestamp) -> int:
    return int(ts.timestamp() * 1000)


# ------------------------------------------------------------------ DVOL
def dvol(currency: str) -> None:
    rel = f"deribit/dvol_{currency.lower()}_1h.csv"
    old = read(private_path(rel))
    start = old["date"].max() - pd.Timedelta(days=2) if old is not None else pd.Timestamp("2021-03-01", tz="UTC")
    end, rows = now_utc(), []
    while True:   # l'API restituisce gli ultimi 1.000 punti e un cursore verso il passato
        r = call("get_volatility_index_data", currency=currency, start_timestamp=ms(start),
                 end_timestamp=ms(end), resolution="3600")
        rows += r["data"]
        if not r["data"] or r.get("continuation") is None or r["continuation"] <= ms(start):
            break
        end = pd.Timestamp(r["continuation"], unit="ms", tz="UTC")
        time.sleep(0.2)
    if not rows:
        print(f"  DVOL {currency}: nessun dato")
        return
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close"]).drop_duplicates("ts")
    df["date"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
    df["available_at"] = df["date"] + HOUR
    df = df[df["available_at"] <= now_utc()].drop(columns="ts")   # solo ore chiuse
    df, n = append_new(old, df[["date", "available_at", "open", "high", "low", "close"]])
    write_private(rel, df, source="deribit", category="derivati_crypto",
                  description=f"DVOL {currency} (Deribit): volatilità implicita a 30 giorni, OHLC orario",
                  rights=RIGHTS, availability_rule="chiusura dell'ora")
    print(f"    +{n} ore")


# ------------------------------------------------------------------ funding
def funding() -> None:
    rel = "deribit/funding_btc_perpetual_1h.csv"
    old = read(private_path(rel))
    start = old["available_at"].max() - pd.Timedelta(days=1) if old is not None else pd.Timestamp("2019-04-01", tz="UTC")
    rows, t, end = [], start, now_utc()
    while t < end:
        t2 = min(t + pd.Timedelta(days=30), end)   # al massimo 744 righe per richiesta
        rows += call("get_funding_rate_history", instrument_name="BTC-PERPETUAL",
                     start_timestamp=ms(t), end_timestamp=ms(t2))
        t = t2
        time.sleep(0.15)
    if not rows:
        print("  funding: nessun dato")
        return
    df = pd.DataFrame(rows).drop_duplicates("timestamp")
    end = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    out = pd.DataFrame({"date": end - HOUR, "available_at": end, "interest_1h": df["interest_1h"],
                        "interest_8h": df["interest_8h"], "index_price": df["index_price"]})
    out, n = append_new(old, out)
    write_private(rel, out, source="deribit", category="derivati_crypto",
                  description="Funding del perpetuo BTC-PERPETUAL di Deribit: interesse orario e a 8 ore",
                  rights=RIGHTS, availability_rule="fine dell'ora di maturazione")
    print(f"    +{n} ore")


# ------------------------------------------------------------------ fotografie
def expiry_of(name: str) -> pd.Timestamp | None:
    m = re.search(r"-(\d{1,2})([A-Z]{3})(\d{2})(?:-|$)", name)
    if not m:
        return None
    return pd.Timestamp(2000 + int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)), 8, tz="UTC")


def _ncdf(x):
    return 0.5 * (1 + np.vectorize(math.erf)(np.asarray(x, dtype=float) / math.sqrt(2)))


def bs_greeks(F, K, T, iv, is_call):
    """Delta e gamma (per 1 USD) sul forward, tasso zero: sufficiente per ordinare e aggregare."""
    sig = np.asarray(iv, float) / 100
    T = np.maximum(np.asarray(T, float), 1 / (365 * 24))
    sq = sig * np.sqrt(T)
    with np.errstate(divide="ignore", invalid="ignore"):
        d1 = (np.log(np.asarray(F, float) / np.asarray(K, float)) + 0.5 * sig ** 2 * T) / sq
        gamma = np.exp(-0.5 * d1 ** 2) / np.sqrt(2 * np.pi) / (np.asarray(F, float) * sq)
    delta = np.where(is_call, _ncdf(d1), _ncdf(d1) - 1)
    return delta, gamma


def max_pain(g: pd.DataFrame) -> float:
    strikes = np.sort(g["strike"].unique())
    calls, puts = g[g["is_call"]], g[~g["is_call"]]
    pay = [(calls["oi"] * np.maximum(s - calls["strike"], 0)).sum()
           + (puts["oi"] * np.maximum(puts["strike"] - s, 0)).sum() for s in strikes]
    return float(strikes[int(np.argmin(pay))])


def options_tables(opts: list[dict], snap: pd.Timestamp, index_price: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    o = pd.DataFrame(opts)
    parts = o["instrument_name"].str.split("-", expand=True)
    o["expiry"] = o["instrument_name"].map(expiry_of)
    o["strike"] = parts[2].astype(float)
    o["is_call"] = parts[3].eq("C")
    o["oi"] = o["open_interest"].astype(float)
    o["T"] = (o["expiry"] - snap).dt.total_seconds() / (365 * 86400)
    o = o[o["T"] > 0].copy()
    o["delta"], o["gamma"] = bs_greeks(o["underlying_price"], o["strike"], o["T"], o["mark_iv"], o["is_call"])
    rows = []
    for exp, g in o.groupby("expiry"):
        F = float(g["underlying_price"].median())
        near = g.iloc[(g["strike"] - F).abs().argsort()[:4]]   # 2 strike attorno al forward, call e put
        c25 = g[g["is_call"]].iloc[(g[g["is_call"]]["delta"] - 0.25).abs().argsort()[:1]]
        p25 = g[~g["is_call"]].iloc[(g[~g["is_call"]]["delta"] + 0.25).abs().argsort()[:1]]
        call_oi, put_oi = g.loc[g["is_call"], "oi"].sum(), g.loc[~g["is_call"], "oi"].sum()
        rows.append({"expiry": exp, "days_to_expiry": round(float(g["T"].iloc[0]) * 365, 3), "forward": F,
                     "call_oi_btc": call_oi, "put_oi_btc": put_oi,
                     "put_call_oi": put_oi / call_oi if call_oi else np.nan,
                     "call_volume_btc": g.loc[g["is_call"], "volume"].sum(),
                     "put_volume_btc": g.loc[~g["is_call"], "volume"].sum(),
                     "atm_iv": float(near["mark_iv"].mean()),
                     "iv_call_25d": float(c25["mark_iv"].iloc[0]) if len(c25) else np.nan,
                     "iv_put_25d": float(p25["mark_iv"].iloc[0]) if len(p25) else np.nan,
                     "max_pain": max_pain(g)})
    exp = pd.DataFrame(rows)
    exp["risk_reversal_25d"] = exp["iv_call_25d"] - exp["iv_put_25d"]
    # per strike, tutte le scadenze; gamma esposta in USD per un movimento dell'1%
    o["gex_usd_1pct"] = o["gamma"] * o["oi"] * o["underlying_price"] ** 2 * 0.01
    o["within_30d"] = o["T"] <= 30 / 365
    st = o.groupby("strike").apply(lambda g: pd.Series({
        "call_oi_btc": g.loc[g["is_call"], "oi"].sum(), "put_oi_btc": g.loc[~g["is_call"], "oi"].sum(),
        "call_oi_30d_btc": g.loc[g["is_call"] & g["within_30d"], "oi"].sum(),
        "put_oi_30d_btc": g.loc[~g["is_call"] & g["within_30d"], "oi"].sum(),
        "call_gex_usd_1pct": g.loc[g["is_call"], "gex_usd_1pct"].sum(),
        "put_gex_usd_1pct": g.loc[~g["is_call"], "gex_usd_1pct"].sum()}), include_groups=False).reset_index()
    st = st[(st["strike"] > index_price * 0.4) & (st["strike"] < index_price * 2.5)]
    for t in (exp, st):
        t.insert(0, "date", snap)
        t.insert(1, "available_at", snap)
        t.insert(2, "index_price", index_price)
    return exp, st


def futures_table(fut: list[dict], snap: pd.Timestamp, index_price: float) -> pd.DataFrame:
    f = pd.DataFrame(fut)
    f["expiry"] = f["instrument_name"].map(expiry_of)
    f["days_to_expiry"] = (f["expiry"] - snap).dt.total_seconds() / 86400
    f["basis_pct"] = (f["mark_price"] / index_price - 1) * 100
    f["basis_annualized_pct"] = np.where(f["days_to_expiry"] > 1, f["basis_pct"] * 365 / f["days_to_expiry"], np.nan)
    out = f[["instrument_name", "expiry", "days_to_expiry", "mark_price", "basis_pct", "basis_annualized_pct",
             "open_interest", "volume_usd"]].rename(columns={"open_interest": "open_interest_usd"})
    out.insert(0, "date", snap)
    out.insert(1, "available_at", snap)
    out.insert(2, "index_price", index_price)
    return out


def snapshot() -> None:
    snap = now_utc().floor("min")
    opts = call("get_book_summary_by_currency", currency="BTC", kind="option")
    fut = call("get_book_summary_by_currency", currency="BTC", kind="future")
    index_price = float(call("get_index_price", index_name="btc_usd")["index_price"])
    raw = PRIVATE / "deribit" / "raw" / f"{snap:%Y}" / f"btc_book_{snap:%Y%m%dT%H%MZ}.json.gz"
    raw.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(raw, "wt") as fh:
        json.dump({"captured_at": snap.isoformat(), "index_price": index_price, "options": opts, "futures": fut}, fh)
    exp, st = options_tables(opts, snap, index_price)
    fu = futures_table(fut, snap, index_price)
    for rel, df, keys, desc in (
            ("deribit/options_btc_by_expiry.csv", exp, ["date", "expiry"],
             "Opzioni BTC Deribit per scadenza (fotografie): OI call/put, put/call, IV ATM, skew 25 delta, max pain"),
            ("deribit/options_btc_by_strike.csv", st, ["date", "strike"],
             "Opzioni BTC Deribit per strike (fotografie): OI call/put totale e entro 30 giorni, gamma esposta"),
            ("deribit/futures_btc_basis.csv", fu, ["date", "instrument_name"],
             "Futures BTC Deribit (fotografie): basis sull'indice, annualizzato, open interest, volumi")):
        out, n = append_new(read(private_path(rel)), df, keys)
        write_private(rel, out, source="deribit", category="derivati_crypto", description=desc, rights=RIGHTS,
                      availability_rule="istante della fotografia (nessuno storico: dal 15/12/2026)")


TASKS = {"dvol": lambda: (dvol("BTC"), dvol("ETH")), "funding": funding, "snapshot": snapshot}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(TASKS))
    failed = []
    for name in ap.parse_args().only.split(","):
        print(f"Deribit {name}")
        try:
            TASKS[name]()
        except Exception as e:
            failed.append(name)
            print(f"  ! errore {name}: {e}")
    if failed:
        raise SystemExit(f"falliti: {failed}")


if __name__ == "__main__":
    main()
