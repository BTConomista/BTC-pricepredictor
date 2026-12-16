"""Generate an append-only daily BTC valuation snapshot from reviewed local CSVs."""
import argparse
from bisect import bisect_left
import csv
from datetime import datetime, date, timedelta, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import fmean

SOURCES = {
    "bitcoin-price": ("btc_close_usd",),
    "bitcoin-realized-cap": ("realized_cap_usd", "market_cap_usd"),
    "bitcoin-mining-difficulty": ("epoch", "difficulty"),
}

def load(root, key):
    raw = (root / f"{key}.csv").read_bytes()
    rows = {}
    reader = csv.DictReader(raw.decode("utf-8-sig").splitlines())
    if not {"date", *SOURCES[key]} <= set(reader.fieldnames or []):
        raise ValueError(f"{key}: invalid CSV header")
    for row in reader:
        day = date.fromisoformat(row["date"])
        if day in rows:
            raise ValueError(f"{key}: duplicate {day}")
        values = tuple(float(row[k]) for k in SOURCES[key])
        if not all(math.isfinite(x) and x >= 0 for x in values):
            raise ValueError(f"{key}: invalid row {day}")
        if key == "bitcoin-mining-difficulty":
            if values[0] != int(values[0]) or values[1] <= 0:
                raise ValueError(f"{key}: invalid epoch row {day}")
        elif any(x <= 0 for x in values):
            raise ValueError(f"{key}: nonpositive value {day}")
        rows[day] = values
    return rows, {
        "metric": key, "credit": "Data: Explore21 BTC charts, CC BY 4.0",
        "chart": f"https://charts.explore21.com/{key}",
        "download": f"https://charts.explore21.com/data/{key}.csv",
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "sha256": sha256(raw).hexdigest(),
    }

def difficulty(when, epochs, starts):
    # Source supplies a UTC date, not a proven intraday availability timestamp.
    i = bisect_left(starts, when) - 1
    if i < 0 or (when - starts[i]).days > 42:
        return None
    return starts[i], epochs[starts[i]][1]

def regression(pairs):
    x, y = zip(*pairs)
    mx, my = fmean(x), fmean(y)
    ss = math.fsum((v - mx) ** 2 for v in x)
    if not ss:
        raise ValueError("constant difficulty")
    slope = math.fsum((a - mx) * (b - my) for a, b in pairs) / ss
    return my - slope * mx, slope

def calculate(prices, caps, epochs, target):
    if target not in prices or target not in caps:
        raise ValueError(f"missing completed price or cap for {target}")
    dates = [target - timedelta(days=i) for i in range(200)]
    if not all(day in prices for day in dates):
        raise ValueError("incomplete 200-calendar-day close window")
    close = prices[target][0]
    realized, market = caps[target]
    supply = market / close
    ma = fmean(prices[day][0] for day in dates)
    starts = sorted(d for d in epochs if d < target)
    ep = [epochs[d][0] for d in starts]
    if not ep or any(b != a + 1 for a, b in zip(ep, ep[1:])):
        raise ValueError("missing or nonmonotone difficulty epochs")
    chosen = difficulty(target, epochs, starts)
    if chosen is None:
        raise ValueError("difficulty unavailable or stale")
    epoch_day, diff = chosen
    train = []
    for day in sorted(prices.keys() & caps.keys()):
        if day >= target:
            break
        obs = difficulty(day, epochs, starts)
        if obs is not None:
            train.append((day, (math.log(obs[1]), math.log(caps[day][1]))))
    if len(train) < 365:
        raise ValueError("insufficient strictly prior observations")
    intercept, slope = regression([pair for _, pair in train])
    modeled = math.exp(intercept + slope * math.log(diff)) / supply
    return {
        "closed_day_utc": target.isoformat(), "reference_close_usd": round(close, 2),
        "realized_price": {"usd": round(realized / supply, 2), "mvrv": round(market / realized, 8)},
        "mayer": {"sma_200_calendar_days_usd": round(ma, 2), "multiple": round(close / ma, 8)},
        "mining_difficulty_regression": {
            "reference_usd": round(modeled, 2), "spot_to_reference": round(close / modeled, 8),
            "epoch_start_utc_date": epoch_day.isoformat(), "difficulty_dimensionless": diff,
            "fit_first_day": train[0][0].isoformat(), "fit_last_day": train[-1][0].isoformat(),
            "observations": len(train), "log_intercept": intercept, "log_slope": slope,
        },
    }

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    loaded = [load(args.input_dir, key) for key in SOURCES]
    now = datetime.now(timezone.utc)
    target = now.date() - timedelta(days=1)
    result = calculate(*(x[0] for x in loaded), target)
    result.update(schema_version=1, model_version="independent-valuation-v1",
                  issued_at_utc=now.isoformat(),
                  sources=[dict(meta, retrieved_no_later_than_utc=now.isoformat()) for _, meta in loaded],
                  interpretation="Contemporaneous valuation features, not 1/7/30-day forecasts; no causal cost or floor claim.")
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"{target.isoformat()}.json"
    with path.open("x", encoding="utf-8") as file:
        json.dump(result, file, indent=2, allow_nan=False)
        file.write("\n")
    print(path)

if __name__ == "__main__":
    main()
