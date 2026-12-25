#!/usr/bin/env python3
"""Prospective BTC/USD daily threshold research, no implicit downloads or data access."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import tempfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np

VERSION = "touch-v1.0"
CUTOFF = date(2025, 12, 7)  # UTC OPEN date of final training bar, physically truncated
VALID_START = date(2019, 1, 1)
HORIZONS = (1, 3, 7, 14, 30, 60, 90)
GRID = (0.005, 0.01, 0.02, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50)
GAP = 1  # omit the UTC bar during which publication occurs
SIGMA_DAYS = 30
MIN_SIGMA = 0.001
MIN_FIT = 200
MIN_VALID_DISJOINT = 20
MIN_VALID_CLASS = 3  # supporting hits and non-hits on disjoint validation origins
MAX_CAL_GAP = 0.15
MIN_VOL_RELATIVE_GAIN = 0.02
MAX_VOL_CELL_DAMAGE = 0.01
FIXED_USD = (40000.0, 45000.0, 50000.0, 55000.0)
FIELDS = ("date", "btc_open_usd", "btc_high_usd", "btc_low_usd", "btc_close_usd")
UTC = timezone.utc
DAY = timedelta(days=1)


class GateError(ValueError):
    """Missing/invalid source, temporal, statistical or integrity evidence."""


def utc_now():
    return datetime.now(UTC)


def utc_time(s: str) -> datetime:
    try:
        v = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if v.utcoffset() != timedelta(0):
            raise ValueError
        return v.astimezone(UTC)
    except (ValueError, AttributeError) as e:
        raise GateError("timestamp must be explicitly UTC") from e


def day_open(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=UTC)


def iso(t: datetime) -> str:
    if t.utcoffset() != timedelta(0):
        raise GateError("timestamp is not UTC")
    return t.isoformat().replace("+00:00", "Z")


def digest(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def code_hash() -> str:
    return digest(Path(__file__).read_bytes())


def manifest_hash(manifest: dict) -> str:
    return digest(json_bytes(manifest))


def load_json(p: Path) -> dict:
    obj = json.loads(p.read_bytes())
    if not isinstance(obj, dict):
        raise GateError("object expected")
    return obj


def policy():
    return {"version": VERSION, "historical_last_open_date": str(CUTOFF),
            "validation_first_open_date": str(VALID_START), "horizons_days": list(HORIZONS),
            "gap_utc_days": GAP, "relative_distance_grid": list(GRID),
            "daily_volatility_lookback": SIGMA_DAYS, "volatility_floor": MIN_SIGMA,
            "fit_minimum_origins": MIN_FIT, "validation_minimum_disjoint": MIN_VALID_DISJOINT,
            "validation_disjoint_minimum_each_class": MIN_VALID_CLASS,
            "maximum_calibration_gap": MAX_CAL_GAP,
            "minimum_volatility_relative_brier_gain": MIN_VOL_RELATIVE_GAIN,
            "maximum_volatility_cell_brier_damage": MAX_VOL_CELL_DAMAGE,
            "smoothing": "(hits+0.5)/(n+1)"}


@dataclass(frozen=True)
class Bars:
    dates: tuple[date, ...]
    ohlc: np.ndarray
    sha256: str
    manifest: dict

    @property
    def close(self):
        return self.ohlc[:, 3]

    @property
    def origin_close_at(self):
        return day_open(self.dates[-1]) + DAY

    @property
    def captured(self):
        return utc_time(self.manifest["captured_at_utc"])


def load_bars(path: Path, manifest_path: Path, purpose: str, now: datetime | None = None) -> Bars:
    """Only explicit locally supplied, independently approved exact bytes; no URL fetching."""
    now = now or utc_now()
    m = load_json(manifest_path)
    required = ("source_id", "provider", "source_url", "instrument", "currency", "exchange",
                "license", "attribution", "rights_evidence", "vintage_evidence", "verified_by",
                "verified_at_utc", "captured_at_utc", "sha256", "first_open_date", "last_open_date", "rows", "vintage_class")
    if any(not m.get(k) for k in required):
        raise GateError("source approval manifest lacks required provenance")
    if not (m.get("approval") == "verified" and m.get("purpose") == purpose and
            m.get("analysis_allowed") is True and m.get("derived_publication_allowed") is True and
            m.get("provider_rights_verified") is True and
            m.get("upstream_commercial_rights_verified") is False and
            m.get("use_scope") == "noncommercial_derived_research" and
            m.get("instrument") == "BTC/USD" and m.get("currency") == "USD" and
            m.get("bar_calendar") == "UTC-1d" and m.get("date_label") == "open-date" and
            m.get("source_url").startswith("https://")):
        raise GateError("rights, vintage, source or purpose not approved")
    if purpose == "training" and (m.get("last_open_date") != str(CUTOFF) or
                                  m.get("physically_truncated_at_source") is not True or
                                  m.get("vintage_class") not in ("historical_reconstructed", "historical_verified")):
        # Check before reading source bytes. Never truncate after reading holdout.
        raise GateError("training requires physically pre-cutoff export")
    if purpose in ("forecast", "evaluation") and (m.get("vintage_class") != "actual_capture" or m.get("vintage_verified") is not True):
        raise GateError("prospective input requires actual capture vintage")
    if purpose not in ("training", "forecast", "evaluation"):
        raise GateError("invalid purpose")
    captured, verified = utc_time(m["captured_at_utc"]), utc_time(m["verified_at_utc"])
    if not captured <= verified <= now:
        raise GateError("source capture and verification must precede use")
    first = date.fromisoformat(m["first_open_date"])
    last = date.fromisoformat(m["last_open_date"])
    if last < first or day_open(last) + DAY > captured:
        raise GateError("partial or unavailable candle")
    raw = path.read_bytes()
    if digest(raw) != m["sha256"]:
        raise GateError("source bytes differ from approved SHA-256")
    rd = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""))
    if tuple(rd.fieldnames or ()) != FIELDS:
        raise GateError("canonical five-column OHLC CSV required")
    dates, values = [], []
    for i, row in enumerate(rd):
        d = date.fromisoformat(row["date"])
        if d != first + i * DAY or d > last:
            raise GateError("calendar gap, duplicate or unapproved date")
        if None in row or any(row[k] is None for k in FIELDS):
            raise GateError("malformed OHLC row")
        o, h, l, c = map(float, [row[k] for k in FIELDS[1:]])
        if not (all(math.isfinite(x) and x > 0 for x in (o, h, l, c))
                and l <= min(o, c) <= max(o, c) <= h):
            raise GateError("invalid OHLC prices")
        dates.append(d)
        values.append([o, h, l, c])
    if len(dates) != m["rows"] or not dates or dates[-1] != last:
        raise GateError("source row count or endpoints differ from manifest")
    return Bars(tuple(dates), np.asarray(values), digest(raw), m)


def identity(b: Bars):
    return {k: b.manifest[k] for k in ("source_id", "provider", "instrument", "exchange",
                                      "currency", "bar_calendar", "date_label")}


def check_same_source(a: Bars, b: Bars):
    if identity(a) != identity(b):
        raise GateError("historical and current data sources/units/exchange differ")


def volume_scale(close):
    # RMS log-returns from fully closed past bars, no future input or fit on holdout.
    sig = np.full(len(close), np.nan)
    r = np.log(close[1:] / close[:-1])
    if len(r) >= SIGMA_DAYS:
        v = np.lib.stride_tricks.sliding_window_view(r ** 2, SIGMA_DAYS).mean(1)
        sig[SIGMA_DAYS:] = np.sqrt(np.maximum(v, MIN_SIGMA ** 2))
    return sig


def historical_paths(b: Bars):
    """All horizons use identical origins, requiring complete longest path (even short horizons)."""
    close = b.close
    sig = volume_scale(close)
    origins = np.arange(SIGMA_DAYS, len(close) - GAP - max(HORIZONS), dtype=int)
    if len(origins) < MIN_FIT:
        raise GateError("insufficient complete historical origins")
    start = origins + GAP + 1
    e = np.empty((len(HORIZONS), 2, len(origins)))
    for k, h in enumerate(HORIZONS):
        hi = np.lib.stride_tricks.sliding_window_view(b.ohlc[:, 1], h)[start].max(1)
        lo = np.lib.stride_tricks.sliding_window_view(b.ohlc[:, 2], h)[start].min(1)
        e[k, 0] = -np.log(lo / close[origins])
        e[k, 1] = np.log(hi / close[origins])
    return origins, e, sig[origins]


def distances(side: int, relative):
    r = np.asarray(relative)
    return -np.log1p(-r) if side == 0 else np.log1p(r)


def count_ge(sample, q):
    ordered = np.sort(sample)
    return len(ordered) - np.searchsorted(ordered, q, side="left")


def prob(sample, q):
    return (count_ge(sample, q) + 0.5) / (len(sample) + 1)


def wilson(hits: int, n: int, z: float = 1.96):
    p = hits / n
    den = 1 + z*z/n
    mid = (p + z*z/(2*n))/den
    rad = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n))/den
    return [max(0., mid-rad), min(1., mid+rad)]


def losses(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return {"brier": float(np.mean((p-y)**2)),
            "log_loss": float(np.mean(-y*np.log(p) - (1-y)*np.log1p(-p))),
            "mean_probability": float(p.mean()), "observed_rate": float(y.mean()),
            "calibration_gap": float(abs(p.mean()-y.mean())), "n": int(len(y)),
            "hits": int(y.sum()), "non_hits": int(len(y)-y.sum())}


def walk_forward(b: Bars):
    """Frozen design, chronological fitting, 91-day purge on every validation origin."""
    origins, e, sig = historical_paths(b)
    ix = np.flatnonzero([b.dates[i] >= VALID_START for i in origins])
    ix = ix[ix >= MIN_FIT + GAP + max(HORIZONS)]
    if not len(ix):
        raise GateError("no pre-cutoff temporal validation")
    qs = np.stack([distances(0, GRID), distances(1, GRID)])
    shape = (len(ix), len(HORIZONS), 2, len(GRID))
    predictions = {m: np.empty(shape) for m in ("FREQ", "VOL30")}
    outcomes = np.empty(shape, dtype=bool)
    for row, i in enumerate(ix):
        # Historic origin j + gap + max_h <= i. Equality is known at reference close.
        n = i - GAP - max(HORIZONS) + 1
        assert origins[n - 1] + GAP + max(HORIZONS) <= origins[i]
        for k, _ in enumerate(HORIZONS):
            for side in range(2):
                paths = e[k, side, :n]
                q = qs[side]
                predictions["FREQ"][row, k, side] = prob(paths, q)
                predictions["VOL30"][row, k, side] = prob(paths / sig[:n], q / sig[i])
                outcomes[row, k, side] = e[k, side, i] >= q
    cell = {}
    for k, h in enumerate(HORIZONS):
        # Disjoint target windows; gap + h separation is even more conservative.
        s = np.arange(0, len(ix), h + GAP)
        for side in range(2):
            for j, r in enumerate(GRID):
                key = cell_key(h, side, r)
                y = outcomes[:, k, side, j]
                cell[key] = {}
                for name, p in predictions.items():
                    p = p[:, k, side, j]
                    cell[key][name] = {"all": losses(p, y), "disjoint": losses(p[s], y[s])}
    return cell


def cell_key(h, side, r):
    return f"{h}|{'down' if side == 0 else 'up'}|{r:g}"


def supported(stat):
    d = stat["disjoint"]
    return (d["n"] >= MIN_VALID_DISJOINT and d["hits"] >= MIN_VALID_CLASS
            and d["non_hits"] >= MIN_VALID_CLASS and
            d["calibration_gap"] <= MAX_CAL_GAP and stat["all"]["calibration_gap"] <= MAX_CAL_GAP)


def select_model(metrics):
    # Same model across all levels and horizons preserves monotone probabilities.
    # No per-query or per-horizon opportunistic selection. Require support in all
    # jointly evaluated cells, no meaningful damage, and overall disjoint gain.
    cells = [c for c in metrics.values() if supported(c["FREQ"])]
    if not cells or len(cells) < len(metrics) // 2:
        return "FREQ"
    if any(not supported(c["VOL30"]) for c in cells):
        return "FREQ"
    if any(c["VOL30"]["disjoint"]["brier"] > c["FREQ"]["disjoint"]["brier"] + MAX_VOL_CELL_DAMAGE
           or c["VOL30"]["all"]["brier"] > c["FREQ"]["all"]["brier"] + MAX_VOL_CELL_DAMAGE for c in cells):
        return "FREQ"
    f = np.mean([c["FREQ"]["disjoint"]["brier"] for c in cells])
    v = np.mean([c["VOL30"]["disjoint"]["brier"] for c in cells])
    fl = np.mean([c["FREQ"]["disjoint"]["log_loss"] for c in cells])
    vl = np.mean([c["VOL30"]["disjoint"]["log_loss"] for c in cells])
    return "VOL30" if v < f * (1-MIN_VOL_RELATIVE_GAIN) and vl < fl else "FREQ"


def freeze(b: Bars):
    if b.manifest["purpose"] != "training" or b.dates[-1] != CUTOFF:
        raise GateError("freeze requires approved pre-cutoff training bars")
    metrics = walk_forward(b)
    return {"policy": policy(), "code_sha256": code_hash(), "training_sha256": b.sha256,
            "training_manifest_sha256": manifest_hash(b.manifest), "source": identity(b),
            "historical_vintage_limit": b.manifest["vintage_evidence"],
            "historical_vintage_class": b.manifest["vintage_class"],
            "selected_model": "FREQ", "candidate_historical_screen": select_model(metrics), "metrics": metrics,
            "status": "historical_exploratory_not_independent_live_proof"}


def validate_spec(spec, b):
    if (spec.get("policy") != policy() or spec.get("code_sha256") != code_hash()
            or spec.get("training_sha256") != b.sha256 or
            spec.get("training_manifest_sha256") != manifest_hash(b.manifest)
            or spec.get("source") != identity(b)
            or spec.get("status") != "historical_exploratory_not_independent_live_proof"):
        raise GateError("frozen specification, training or code differs")
    expected = {cell_key(h, s, r) for h in HORIZONS for s in range(2) for r in GRID}
    if set(spec.get("metrics", {})) != expected or spec.get("selected_model") != "FREQ" or spec.get("candidate_historical_screen") != select_model(spec["metrics"]):
        raise GateError("invalid frozen validation report")


def bracket(relative):
    if relative < GRID[0] - 1e-12 or relative > GRID[-1] + 1e-12:
        return []
    for g in GRID:
        if math.isclose(relative, g, abs_tol=1e-12, rel_tol=0.):
            return [g]
    j = int(np.searchsorted(GRID, relative))
    return [GRID[j-1], GRID[j]]


def get_levels(reference, dollars=FIXED_USD):
    # Relative levels calculated at full floating precision, displayed separately.
    levels = {float(x) for x in dollars}
    levels.update(reference*(1+d*r) for d in (-1, 1) for r in GRID)
    if any(not math.isfinite(x) or x <= 0 for x in levels):
        raise GateError("invalid dollar threshold")
    return sorted(levels)


def window(origin, issued):
    if not origin <= issued < origin + DAY:
        raise GateError("late/stale origin or future issuance")
    start = origin + GAP * DAY
    if issued >= start:
        raise GateError("forecast would include elapsed time")
    return start


def forecast(training: Bars, current: Bars, spec: dict, issued: datetime, dollars=FIXED_USD):
    validate_spec(spec, training)
    check_same_source(training, current)
    if current.manifest["purpose"] != "forecast" or current.captured > issued:
        raise GateError("forecast input not available at issuance")
    if utc_time(current.manifest["verified_at_utc"]) > issued:
        raise GateError("forecast input not yet verified")
    origin = current.origin_close_at
    start = window(origin, issued)
    sig = volume_scale(current.close)[-1]
    if not np.isfinite(sig):
        raise GateError("at least 31 complete current candles required")
    reference = float(current.close[-1])
    _, e, history_sigma = historical_paths(training)
    thin = np.arange(0, e.shape[-1], GAP+max(HORIZONS))
    name = spec["selected_model"]
    records = []
    for k, h in enumerate(HORIZONS):
        rows = []
        for level in get_levels(reference, dollars):
            side = 0 if level < reference else 1
            r = abs(level/reference-1)
            limits = bracket(r)
            cells = [{"relative_distance": g, **spec["metrics"][cell_key(h, side, g)]} for g in limits]
            eligible = level != reference and bool(cells) and all(supported(c[name]) for c in cells)
            q = abs(math.log(level/reference))
            sample = e[k, side]
            base = float(prob(sample, q))
            z = sample/history_sigma if name == "VOL30" else sample
            dist = q/sig if name == "VOL30" else q
            nhit = int(count_ge(z, dist))
            p = float(prob(z, dist))
            bounds = wilson(int(count_ge(z[thin], dist)), len(thin))
            rows.append({"threshold_usd": level, "relative_distance": r, "side": ("down" if side == 0 else "up"),
                         "probability": p if eligible else None,
                         "baseline_probability": base if eligible else None,
                         "status": "experimental" if eligible else "abstain",
                         "reason": None if eligible else ("reference_level_undefined" if level == reference else
                                   "outside_validation_grid" if not cells else "insufficient_calibration_or_class_support"),
                         "historical_hits": nhit if eligible else None,
                         "historical_origins": len(z), "historical_disjoint_origins": len(thin),
                         "disjoint_frequency_wilson_95_descriptive": bounds if eligible else None,
                         "validation_bracket": cells})
        records.append({"horizon_days": h, "window_end_utc_exclusive": iso(start+h*DAY), "thresholds": rows})
    key = f"{VERSION}|BTC/USD|{iso(start)}"
    return {"forecast_id": digest(key.encode()), "version": VERSION,
            "code_sha256": code_hash(), "spec_sha256": digest(json_bytes(spec)),
            "training_sha256": training.sha256, "source": identity(current),
            "attribution": current.manifest["attribution"],
            "training_attribution": training.manifest["attribution"],
            "input_sha256": current.sha256, "input_manifest_sha256": manifest_hash(current.manifest),
            "input_captured_at_utc": iso(current.captured),
            "input_verified_at_utc": current.manifest["verified_at_utc"],
            "origin_close_utc": iso(origin), "origin_price_usd": reference,
            "issued_at_utc": iso(issued), "window_start_utc_inclusive": iso(start),
            "model": name, "baseline": "FREQ", "horizons": records,
            "status": "experimental_not_independently_validated",
            "event": "daily low <= lower threshold, or daily high >= upper threshold; excludes gap day; not terminal price or first-touch order"}


def immutable_write(path: Path, obj: dict):
    """Publish atomically with no replacement, including when two processes race."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json_bytes(obj)
    fd, temp = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        try:
            os.link(temp, path)  # EEXIST if already published; no overwrite
        except FileExistsError:
            if path.read_bytes() != data:
                raise GateError(f"immutable output differs: {path.name}")
            return False
    finally:
        os.unlink(temp)
    return True


def forecast_path(out: Path, f: dict):
    day = utc_time(f["window_start_utc_inclusive"]).date()
    return out / "forecasts" / VERSION / f"{day}.json"


def publish_forecast(out, f):
    """Retry of the same version/market/window returns prior exact snapshot."""
    path = forecast_path(out, f)
    def prior():
        previous = load_json(path)
        fields = ("forecast_id", "code_sha256", "spec_sha256", "training_sha256", "source",
                  "input_sha256", "input_manifest_sha256", "origin_price_usd", "origin_close_utc",
                  "window_start_utc_inclusive", "horizons")
        if any(previous.get(k) != f[k] for k in fields):
            raise GateError("existing immutable forecast conflicts with requested retry")
        return previous
    if path.exists():
        return path, False, prior()
    try:
        created = immutable_write(path, f)
        return path, created, f
    except GateError:
        # Another process may have issued identical values seconds earlier.
        return path, False, prior()


def score(f, realized: Bars, scored_at: datetime):
    if realized.manifest["purpose"] != "evaluation" or realized.captured > scored_at:
        raise GateError("evaluation data not available at scoring")
    if utc_time(realized.manifest["verified_at_utc"]) > scored_at:
        raise GateError("evaluation input not verified yet")
    if f.get("version") != VERSION or f["source"] != identity(realized):
        raise GateError("incompatible forecast version or source")
    issued = utc_time(f["issued_at_utc"])
    origin = utc_time(f["origin_close_utc"])
    start = utc_time(f["window_start_utc_inclusive"])
    if (window(origin, issued) != start or utc_time(f["input_captured_at_utc"]) > issued or
            utc_time(f["input_verified_at_utc"]) > issued or start != day_open(start.date())):
        raise GateError("legacy, late or invalid forecast cannot be scored")
    key = f"{VERSION}|BTC/USD|{iso(start)}"
    if f["forecast_id"] != digest(key.encode()):
        raise GateError("forecast identity mismatch")
    out = []
    m = {d:i for i,d in enumerate(realized.dates)}
    if start.date() not in m:
        return out
    i = m[start.date()]
    for row in f["horizons"]:
        h = row["horizon_days"]
        if h not in HORIZONS or utc_time(row["window_end_utc_exclusive"]) != start+h*DAY:
            raise GateError("invalid horizon or target")
        if i+h > len(realized.dates) or start+h*DAY > min(scored_at, realized.captured):
            continue  # never score immature or gapped future
        lo = float(realized.ohlc[i:i+h,2].min())
        hi = float(realized.ohlc[i:i+h,1].max())
        rs = []
        for t in row["thresholds"]:
            level, p, q = t["threshold_usd"], t["probability"], t["baseline_probability"]
            if p is None:
                continue
            if not (0 < p < 1 and 0 < q < 1):
                raise GateError("invalid published probability")
            y = int(lo <= level if t["side"] == "down" else hi >= level)
            rs.append({"threshold_usd": level, "side": t["side"], "relative_distance": t["relative_distance"],
                       "outcome": y, "probability": p, "baseline_probability": q,
                       "brier": (p-y)**2, "baseline_brier": (q-y)**2,
                       "log_loss": -y*math.log(p)-(1-y)*math.log1p(-p),
                       "baseline_log_loss": -y*math.log(q)-(1-y)*math.log1p(-q)})
        out.append({"forecast_id": f["forecast_id"], "forecast_sha256": digest(json_bytes(f)),
                    "version": VERSION, "model": f["model"], "spec_sha256": f["spec_sha256"],
                    "scored_at_utc": iso(scored_at), "window_start_utc_inclusive": iso(start),
                    "window_end_utc_exclusive": row["window_end_utc_exclusive"], "horizon_days": h,
                    "outcome_input_sha256": realized.sha256, "outcome_manifest_sha256": manifest_hash(realized.manifest),
                    "outcome_capture_utc": iso(realized.captured), "source": identity(realized),
                    "attribution": realized.manifest["attribution"],
                    "window_low_usd": lo, "window_high_usd": hi, "scores": rs})
    return out


def publish_outcome(out: Path, r: dict):
    path = out / "outcomes" / VERSION / f"{r['forecast_id']}-h{r['horizon_days']:02}.json"
    # First outcome vintage is immutable. A revision may be documented separately;
    # never silently overwrite or mix outcome vintages.
    if path.exists():
        previous = load_json(path)
        if previous["forecast_sha256"] != r["forecast_sha256"]:
            raise GateError("outcome belongs to different forecast")
        return path, False
    try:
        return path, immutable_write(path, r)
    except GateError:
        if load_json(path)["forecast_sha256"] != r["forecast_sha256"]:
            raise
        return path, False


def weekly(outcomes):
    """Matched actual outcomes only. Report relative grid bins and absolute levels separately.
    Count disjoint windows per cell; never count nested thresholds as independent observations.
    """
    cells = {}
    seen = set()
    for r in outcomes:
        k = (r["forecast_id"], r["horizon_days"])
        if k in seen:
            raise GateError("duplicate outcome")
        seen.add(k)
        for t in r["scores"]:
            for kind, val in (("relative_bin", min(GRID, key=lambda g: abs(g-t["relative_distance"]))),
                              ("absolute_level", t["threshold_usd"])):
                key = f"{r['version']}|{r['spec_sha256']}|{r['horizon_days']}|{t['side']}|{kind}:{val:g}"
                cells.setdefault(key, []).append((r["window_start_utc_inclusive"], r["window_end_utc_exclusive"], t))
    results = {}
    for k, a in cells.items():
        # A bin may include multiple same-day levels; average within date first
        # and choose disjoint windows at date level, no pseudo-replication.
        grouped = {}
        for start, end, t in a:
            grouped.setdefault((start, end), []).append(t)
        def aggregate(z):
            v = [t for _, ts in z for t in ts]
            return {"windows": len(z), "threshold_observations": len(v), **{
                key: float(np.mean([np.mean([t[key] for t in ts]) for _,ts in z]))
                for key in ("brier", "baseline_brier", "log_loss", "baseline_log_loss", "probability", "outcome")}}
        items = sorted(grouped.items())
        disjoint, last = [], ""
        for (start,end), ts in items:
            if start >= last:
                disjoint.append(((start,end), ts))
                last = end
        a1, a2 = aggregate(items), aggregate(disjoint)
        results[k] = {"all": a1, "disjoint": a2, "status": "descriptive_only",
                      "calibration_gap_disjoint": abs(a2["probability"]-a2["outcome"])}
    return {"version": VERSION, "status": "descriptive_actual_forecasts_only",
            "unique_horizon_outcomes": len(seen), "cells": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sp = parser.add_subparsers(dest="command", required=True)
    def files(p, prefix):
        p.add_argument(f"--{prefix}", required=True, type=Path)
        p.add_argument(f"--{prefix}-manifest", required=True, type=Path)
    p = sp.add_parser("freeze")
    files(p,"training")
    p.add_argument("--spec", required=True, type=Path)
    p = sp.add_parser("forecast")
    files(p,"training"); files(p,"current")
    p.add_argument("--spec", required=True, type=Path); p.add_argument("--out", required=True, type=Path)
    p.add_argument("--levels-usd", nargs="+", type=float, default=FIXED_USD)
    p = sp.add_parser("score")
    files(p,"realized"); p.add_argument("--out", required=True, type=Path)
    p = sp.add_parser("weekly")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.command == "freeze":
            b = load_bars(args.training,args.training_manifest,"training")
            result = freeze(b)
            print("FROZEN" if immutable_write(args.spec,result) else "ALREADY_FROZEN")
        elif args.command == "forecast":
            b = load_bars(args.training,args.training_manifest,"training")
            c = load_bars(args.current,args.current_manifest,"forecast")
            s = load_json(args.spec)
            # Issue after all input/spec reads. Recheck on true clock after computation;
            # if a date boundary intervenes, do not claim a partly elapsed window.
            f = forecast(b,c,s,utc_now(),args.levels_usd)
            actual = utc_now()
            f["issued_at_utc"] = iso(actual)
            window(c.origin_close_at,actual)
            path, created, old = publish_forecast(args.out,f)
            print(("ISSUED" if created else "ALREADY_ISSUED"),path)
        elif args.command == "score":
            b = load_bars(args.realized,args.realized_manifest,"evaluation")
            n = sum(publish_outcome(args.out,r)[1]
                    for p in (args.out/"forecasts"/VERSION).glob("*.json")
                    for r in score(load_json(p),b,utc_now()))
            print(f"{n} immutable outcomes")
        else:
            report = weekly([load_json(p) for p in (args.out/"outcomes"/VERSION).glob("*.json")])
            print("WEEKLY" if immutable_write(args.report,report) else "ALREADY_WRITTEN")
    except (GateError, ValueError, OSError, KeyError) as e:
        parser.exit(2, f"ABSTAIN: {e}\n")


if __name__ == "__main__":
    main()
