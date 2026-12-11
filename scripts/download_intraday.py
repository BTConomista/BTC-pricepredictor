"""Candele orarie (1h) da Yahoo Finance per tutti i ticker Yahoo del catalogo.

Yahoo dà le candele orarie solo per gli ULTIMI 730 GIORNI. Per avere uno storico più lungo
bisogna raccoglierle ogni giorno e conservarle: questo script è INCREMENTALE.
- Le candele già salvate non vengono mai riscritte (si conserva il valore visto per primo).
  Se Yahoo le ha cambiate, la differenza è solo contata e stampata.
- Si aggiungono le candele nuove e CHIUSE.

Colonne: `date` = inizio della candela (UTC), `open, high, low, close, volume`,
`available_at` = fine della candela + 20 minuti (i prezzi gratuiti di Yahoo possono essere
ritardati fino a 15-20 minuti; prudente). L'ultima candela della seduta può durare meno di
un'ora (es. 15:30-16:00 a New York): la fine si considera comunque +60 minuti (prudente).

Output: data/external/timeframes/yahoo/<ticker>_1h.csv. Le candele 4h si costruiscono da
queste con scripts/build_timeframes.py.
Uso:  python scripts/download_intraday.py [ticker,ticker,...]
"""

from __future__ import annotations

import argparse
import json
import re
import tempfile
import time
from pathlib import Path

import pandas as pd

from download_external import ROOT, get

OUT = ROOT / "timeframes" / "yahoo"
DAYS = 729            # Yahoo: intervallo 60m disponibile per gli ultimi 730 giorni
DELAY = pd.Timedelta(minutes=20)
BAR = pd.Timedelta(hours=1)
COLS = ["date", "open", "high", "low", "close", "volume", "available_at"]


def fname(ticker: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", ticker) + "_1h.csv"


def fetch(ticker: str) -> pd.DataFrame:
    now = pd.Timestamp.now(tz="UTC")
    r = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}",
            {"period1": int((now - pd.Timedelta(days=DAYS)).timestamp()), "period2": int(now.timestamp()),
             "interval": "60m", "includePrePost": "false"})
    res = r.json()["chart"]["result"][0]
    if "timestamp" not in res:
        return pd.DataFrame(columns=COLS)
    q = res["indicators"]["quote"][0]
    df = pd.DataFrame({"date": pd.to_datetime(res["timestamp"], unit="s", utc=True),
                       "open": q["open"], "high": q["high"], "low": q["low"], "close": q["close"],
                       "volume": q["volume"]}).dropna(subset=["close"])
    # Yahoo aggiunge talvolta un punto "live" non allineato alla griglia oraria della seduta: via
    if df.empty:
        return pd.DataFrame(columns=COLS)
    minute = df["date"].dt.minute
    df = df[minute == minute.mode().iloc[0]]
    df["available_at"] = df["date"] + BAR + DELAY
    return df[df["available_at"] <= now].drop_duplicates("date")[COLS]


def update(ticker: str) -> tuple[int, int, int]:
    """Restituisce (righe totali, righe nuove, righe già salvate che Yahoo ha cambiato)."""
    path = OUT / fname(ticker)
    new = fetch(ticker)
    if new.empty:
        raise ValueError("nessuna candela oraria chiusa verificata nella risposta")
    if path.exists():
        old = pd.read_csv(path, parse_dates=["date", "available_at"])
        old["date"] = pd.to_datetime(old["date"], utc=True)
        old["available_at"] = pd.to_datetime(old["available_at"], utc=True)
        if not old.empty and new["date"].max() < old["date"].max():
            raise ValueError("la fonte è più indietro dell'ultima candela salvata")
        both = new.merge(old[["date", "close"]], on="date", suffixes=("", "_old"))
        changed = int(((both["close"] - both["close_old"]).abs() > 1e-6 * both["close_old"].abs()).sum())
        add = new[~new["date"].isin(old["date"])]
        df = pd.concat([old[COLS], add], ignore_index=True).sort_values("date")
    else:
        changed, add, df = 0, new, new.sort_values("date")
    if df.empty:
        return 0, 0, 0
    OUT.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    for c in ("date", "available_at"):
        out[c] = out[c].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    with tempfile.NamedTemporaryFile(dir=OUT, suffix=".tmp", delete=False) as tmp:
        pending = Path(tmp.name)
    try:
        out.to_csv(pending, index=False, float_format="%.8g")
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)
    return len(df), len(add), changed


def main(only: list[str] | None = None, report: Path | None = None) -> int:
    cat = pd.read_csv(ROOT / "catalog.csv")
    tickers = cat.loc[cat["source"] == "yahoo", "series"].tolist()
    if only:
        tickers = [t for t in tickers if t in only]
    tot_new = 0
    results = []
    for t in tickers:
        try:
            n, add, changed = update(t)
            tot_new += add
            results.append({"ticker": t, "file": f"timeframes/yahoo/{fname(t)}",
                            "status": "updated" if add else "verified_no_new",
                            "new_rows": add, "provider_close_revisions": changed})
            flag = f"  ({changed} candele già salvate cambiate su Yahoo: tenute quelle viste prima)" if changed else ""
            print(f"  {t:12s} {n:>6,d} candele 1h, {add:>5,d} nuove{flag}")
        except Exception as e:  # un ticker che fallisce non deve fermare gli altri
            results.append({"ticker": t, "file": f"timeframes/yahoo/{fname(t)}",
                            "status": "unverified", "reason": str(e)})
            print(f"  ! {t}: {e}")
        time.sleep(0.6)
    failures = sum(row["status"] == "unverified" for row in results)
    if only and not tickers:
        print("Nessun ticker richiesto è presente nel catalogo")
        return 1
    print(f"{len(tickers)} ticker, {tot_new:,d} candele nuove, {failures} non verificati")
    if report:
        report.write_text(json.dumps(results, ensure_ascii=False), encoding="utf-8")
    return int(bool(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tickers", nargs="?")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    raise SystemExit(main(args.tickers.split(",") if args.tickers else None, args.report))
