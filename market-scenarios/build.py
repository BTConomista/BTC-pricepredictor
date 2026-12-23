"""Append-only cross-asset observations, independent of all BTC models."""
import argparse
import csv
from collections import defaultdict
from datetime import datetime, date, time, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo

UTC = timezone.utc
TEXAS = ZoneInfo("America/Chicago")
CFTC = "https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm"
EIA = "https://www.eia.gov/electricity/930-content/about.html"
MARKETS = {
    "nasdaq100": ("nasdaq_mini", "209742", "leveraged_funds", "lev_money_positions_", "", "financial_lf.htm"),
    "sp500": ("sp500_emini", "13874A", "leveraged_funds", "lev_money_positions_", "", "financial_lf.htm"),
    "gold": ("gold", "088691", "managed_money", "m_money_positions_", "_all", "other_lf.htm"),
    "silver": ("silver", "084691", "managed_money", "m_money_positions_", "_all", "other_lf.htm"),
}
FMT = "%m/%d/%Y %I:%M:%S %p"

def timestamp(text):
    d = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("UTC offset required")
    return d.astimezone(UTC)

def file_hash(p):
    with p.open("rb") as f:
        h = sha256()
        for b in iter(lambda: f.read(1024*1024), b""):
            h.update(b)
        return h.hexdigest()

def position(path, market, confirmed_day, cutoff):
    _, code, cohort, prefix, suffix, page = MARKETS[market]
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    keys = [date.fromisoformat(r["date"]) for r in rows]
    if len(set(keys)) != len(keys):
        raise ValueError(f"{market}: duplicate CFTC date")
    checked = []
    for key, row in zip(keys, rows):
        if key > confirmed_day or row["release_uncertain"].lower() != "false":
            continue
        published = timestamp(row["available_at"])
        if published > cutoff or published.date() < key:
            continue
        oi, lo, sh = (int(row[k]) for k in ("open_interest_all", prefix+"long"+suffix, prefix+"short"+suffix))
        if oi <= 0 or min(lo, sh) < 0 or max(lo, sh) > oi:
            raise ValueError(f"{market}: invalid position or open interest")
        checked.append((key, published, lo, sh, oi))
    checked.sort()
    if not checked or checked[-1][0] != confirmed_day:
        raise ValueError(f"{market}: confirmed CFTC position day missing")
    key, released, lo, sh, oi = checked[-1]
    # dal 14/12/2026 la CFTC pubblica due volte a settimana: il confronto resta con la rilevazione
    # di circa una settimana prima, non con quella di due giorni prima
    week = [c for c in checked[:-1] if 5 <= (key - c[0]).days <= 9]
    prev = min(week, key=lambda c: abs((key - c[0]).days - 7)) if week else None
    share = 100*(lo-sh)/oi
    return dict(observation_date=key.isoformat(), source_release_at_utc=released.isoformat(),
                cftc_contract_code=code, series_type="futures_only_positioning_proxy", cohort=cohort,
                long_contracts=lo, short_contracts=sh, net_contracts=lo-sh, open_interest_contracts=oi,
                net_over_open_interest_pct=round(share, 6),
                change_vs_prior_week_pct_points=(round(share-100*(prev[2]-prev[3])/prev[4], 6) if prev else None),
                comparison_observation_date=prev[0].isoformat() if prev else None,
                comparison_release_at_utc=prev[1].isoformat() if prev else None,
                comparison_interval_days=(key-prev[0]).days if prev else None,
                status="latest_confirmed_release_not_daily_new",
                source_url="https://www.cftc.gov/dea/futures/"+page, source="CFTC",
                read_from_sha256=file_hash(path),
                interpretation="Trader category positioning only; not a market-wide forecast or price-series return.")

def demand(path, cutoff):
    groups = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["Balancing Authority"] != "ERCO":
                continue
            d = datetime.strptime(row["Data Date"], "%m/%d/%Y").date()
            end = datetime.strptime(row["UTC Time at End of Hour"], FMT).replace(tzinfo=UTC)
            local_end = end.astimezone(TEXAS)
            stated = datetime.strptime(row["Local Time at End of Hour"], FMT)
            if local_end.replace(tzinfo=None) != stated or (end-timedelta(seconds=1)).astimezone(TEXAS).date() != d:
                raise ValueError("conflicting EIA UTC/local hour")
            def n(key):
                return int(row[key]) if row[key].strip() else None
            groups[d].append((end, n("Demand Forecast (MW)"), n("Demand (MW)")))
    result = []
    local_today = cutoff.astimezone(TEXAS).date()
    if not groups or max(groups) < local_today - timedelta(days=3):
        raise ValueError("missing or stale ERCO data")
    for d in sorted(groups)[-2:]:
        start = datetime.combine(d, time.min, TEXAS).astimezone(UTC)
        finish = datetime.combine(d+timedelta(days=1), time.min, TEXAS).astimezone(UTC)
        expected = [start+timedelta(hours=i) for i in range(1, int((finish-start).total_seconds() // 3600)+1)]
        rows = sorted(groups[d], key=lambda x:x[0])
        if [x[0] for x in rows] != expected:
            raise ValueError("missing/duplicate ERCO UTC hour")
        eligible = sum(end-timedelta(hours=1) > cutoff and f is not None for end,f,_ in rows)
        pair = [abs(f-a) for end,f,a in rows if end<=cutoff and f is not None and a is not None]
        result.append(dict(
            delivery_day_local=d.isoformat(), timezone="America/Chicago",
            demand_forecast_hours=sum(f is not None for _,f,_ in rows),
            actual_hours_as_captured=sum(a is not None and end<=cutoff for end,_,a in rows),
            truly_future_hours_at_capture=eligible,
            historical_pairs_for_descriptive_comparison=len(pair),
            descriptive_mae_mw=round(fmean(pair), 2) if len(pair)==len(expected) else None,
            rows=[dict(hour_start_utc=(end-timedelta(hours=1)).isoformat(), hour_end_utc=end.isoformat(),
                       forecast_mw=f, reported_actual_mw=a if end<=cutoff else None,
                       prospective_at_this_capture=end-timedelta(hours=1)>cutoff and f is not None)
                  for end,f,a in rows]))
    return dict(status="demand_forecast_as_captured_not_price", source="U.S. Energy Information Administration, EIA-930",
                methodology_url=EIA, raw_input_sha256=file_hash(path), available_no_later_than_utc=cutoff.isoformat(),
                local_operating_days=result, historical_release_time_proven=False,
                ercot_day_ahead_price=dict(status="not_collected_price_feed_not_operational",
                                            source_url="https://www.ercot.com/mp/data-products/data-product-details?id=NP4-190-CD"))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--eia-csv", type=Path)
    p.add_argument("--eia-url")
    p.add_argument("--cftc-confirmed-day", type=date.fromisoformat, required=True)
    p.add_argument("--repo-sha", required=True)
    a = p.parse_args()
    now=datetime.now(UTC)
    out={"schema_version":1,"captured_by_utc":now.isoformat(),
         "repo_input_commit":a.repo_sha,"purpose":"cross-asset research, not a BTC input",
         "markets":{}, "failed":{}}
    for market, (name,*_) in MARKETS.items():
        try:
            out["markets"][market]=position(a.inputs/f"cot_{name}.csv",market,a.cftc_confirmed_day,now)
        except (ValueError, KeyError, OSError) as exc:
            out["failed"][market]=str(exc)
    if a.eia_csv:
        try:
            out["markets"]["texas_power"]=demand(a.eia_csv,now)
            out["markets"]["texas_power"]["balance_csv_url"]=a.eia_url
        except (ValueError, KeyError, OSError) as exc:
            out["failed"]["texas_power"]=str(exc)
    else:
        out["failed"]["texas_power"]="no verified power input in this run"
    if not out["markets"]:
        raise ValueError(f"no verified markets: {out['failed']}")
    a.out.mkdir(parents=True, exist_ok=True)
    with (a.out / f"{now.date().isoformat()}.json").open("x", encoding="utf-8") as f:
        json.dump(out,f,indent=2,allow_nan=False)
        f.write("\n")

if __name__=="__main__":
    main()
