"""Write one immutable, closed-UTC-day snapshot of four experimental BTC models."""
import argparse
import csv
import hashlib
import io
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean

DAY = timedelta(days=1)
GENESIS = date(2009, 1, 3)
HALVINGS = tuple(map(date.fromisoformat, ("2012-11-28", "2016-07-09", "2020-05-11", "2024-04-20")))
HORIZONS = (1, 7, 30)
LAG = 1461
ROOT = "https://charts.explore21.com/"
INPUTS = {"bitcoin-price": ("btc_close_usd", "v1"),
          "bitcoin-realized-cap": ("market_cap_usd", "v1"),
          "bitcoin-puell-multiple": ("issuance_btc", "v1")}


def load_series(raw, field, origin, allow_zero=False):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if not {"date", field}.issubset(reader.fieldnames or []):
        raise ValueError(f"CSV fields changed: {field}")
    out, seen = {}, set()
    for row in reader:
        d = date.fromisoformat(row["date"])
        if d > origin:
            continue  # never use or fit to the partially closed UTC day
        if d in seen:
            raise ValueError(f"duplicate date {d}: {field}")
        seen.add(d)
        if not row[field]:
            continue
        v = float(row[field])
        if not math.isfinite(v) or v < 0 or (v == 0 and not allow_zero):
            raise ValueError(f"invalid value on {d}: {field}")
        out[d] = v
    return out


def require(series, d, label):
    if d not in series:
        raise ValueError(f"{label} missing for {d}")
    return series[d]


def log_fit(pairs):
    if len(pairs) < 3:
        raise ValueError("insufficient regression observations")
    xs, ys = zip(*[(math.log(x), math.log(y)) for x, y in pairs])
    mx, my = mean(xs), mean(ys)
    sxx = sum((x - mx)**2 for x in xs)
    if sxx < 1e-12:
        raise ValueError("degenerate regression")
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return my - slope * mx, slope


def estimate(fit, x):
    return math.exp(fit[0] + fit[1] * math.log(x))


def day_age(d):
    return (d - GENESIS).days


def series_models(prices, caps, issuance, origin):
    close = require(prices, origin, "BTC/USD close")
    if len(prices) < 1000:
        raise ValueError("insufficient price history")
    power = log_fit([(day_age(d), p) for d, p in sorted(prices.items())])
    anchors = [d for d in HALVINGS if d <= origin]
    rainbow = log_fit([(day_age(d), require(prices, d, "halving close")) for d in anchors])
    # Sum actual net issuance over an unbroken 365 UTC days, not 365 available rows.
    start = min(issuance)
    window = 0.0
    streak = 0
    s2f = {}
    for i in range((origin - start).days + 1):
        d = start + i * DAY
        if d not in issuance:
            streak, window = 0, 0.0
            continue
        window += issuance[d]
        streak += 1
        if streak > 365:
            window -= issuance[d - 365 * DAY]
        if streak >= 365 and window > 0 and d in prices and d in caps:
            supply = caps[d] / prices[d]  # provider's definition, not an exact UTXO recount
            if not (0 < supply <= 21_000_000.01):
                raise ValueError(f"invalid implied BTC supply on {d}")
            s2f[d] = supply / window
    today_s2f = require(s2f, origin, "365-day stock-to-flow")
    if len(s2f) < 730:
        raise ValueError("insufficient stock-to-flow history")
    sf_fit = log_fit([(ratio, prices[d]) for d, ratio in sorted(s2f.items())])
    ref = origin - LAG * DAY
    ref_price = require(prices, ref, "cycle anchor")
    forecasts = []
    for h in HORIZONS:
        target = origin + h * DAY
        hpr = estimate(rainbow, day_age(target))
        forecasts.append({
            "horizon_calendar_days_from_observation": h,
            "target_close_day_utc": target.isoformat(),
            "unchanged_price_baseline_usd": round(close, 2),
            "power_law_usd": round(estimate(power, day_age(target)), 2),
            "stock_to_flow_constant_ratio_usd": round(estimate(sf_fit, today_s2f), 2),
            "rainbow_hpr_mid_usd": round(hpr, 2),
            "rainbow_hpr_illustrative_lower_usd": round(hpr / 2, 2),
            "rainbow_hpr_illustrative_upper_usd": round(hpr * 2, 2),
            "cycle_repeat_scenario_usd": round(close * require(prices, ref + h * DAY, "cycle history") / ref_price, 2),
        })
    return {
        "fit_details": {
            "power_law": {"ln_intercept": power[0], "slope": power[1], "n": len(prices), "fit_start": min(prices).isoformat()},
            "stock_to_flow": {"ln_intercept": sf_fit[0], "slope": sf_fit[1], "n": len(s2f), "fit_start": min(s2f).isoformat(), "ratio_at_origin": today_s2f},
            "rainbow_hpr": {"ln_intercept": rainbow[0], "slope": rainbow[1], "anchor_dates": [d.isoformat() for d in anchors]},
            "cycle_repeat": {"lag_days": LAG, "reference_date": ref.isoformat()},
        },
        "forecasts": forecasts,
    }


def snapshot(origin, captured, payloads):
    if origin != captured.date() - DAY or captured.utcoffset() != timedelta(0):
        raise ValueError("origin must be the last completed UTC date at capture")
    # Target UTC close must still be in the future at the recorded issuance time.
    values = {k: load_series(payloads[k], f, origin, k == "bitcoin-puell-multiple") for k, (f, _) in INPUTS.items()}
    models = series_models(values["bitcoin-price"], values["bitcoin-realized-cap"], values["bitcoin-puell-multiple"], origin)
    return {
        "schema_version": 1, "model_version": "independent-v1",
        "closed_day_utc": origin.isoformat(), "issued_at_utc": captured.isoformat(),
        "target_definition": "End-of-day BTC/USD close on target_close_day_utc; models are experimental, bands are not probability intervals.",
        "input_policy": "Present-day source vintages, not a reconstruction of forecasts issued historically. Raw source CSVs not included.",
        "sources": [{
            "metric": k, "credit": f"Data: Explore21 BTC charts ({ROOT}{k}), CC BY 4.0; used in original calculations",
            "method_at_setup": version, "license": "https://creativecommons.org/licenses/by/4.0/",
            "download": f"{ROOT}data/{k}.csv", "sha256": hashlib.sha256(payloads[k]).hexdigest()
        } for k, (_, version) in INPUTS.items()],
        **models,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="directory for dated snapshots")
    parser.add_argument("--input-dir", type=Path, required=True, help="directory of freshly captured source CSVs")
    args = parser.parse_args()
    origin = datetime.now(timezone.utc).date() - DAY
    path = args.out / f"{origin.isoformat()}.json"
    if path.exists():
        print(f"Already present; not overwritten: {path}")
        return
    sources = {}
    for key in INPUTS:
        with (args.input_dir / f"{key}.csv").open("rb") as fh:
            sources[key] = fh.read(4_000_001)
        if len(sources[key]) > 4_000_000:
            raise ValueError(f"CSV exceeds size limit: {key}")
    issued = datetime.now(timezone.utc)
    result = snapshot(origin, issued, sources)
    args.out.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as fh:
        fh.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(path)


if __name__ == "__main__":
    main()
