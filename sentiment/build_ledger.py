#!/usr/bin/env python3
"""Build a review ledger from a pinned GitHub recursive tree and reviewed signals."""
import argparse
import csv
import json
import re
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

CATALOGS = {"data/external/catalog.csv", "data/external/timeframes/catalog.csv"}
STATES = {"checked_with_signal", "checked_no_signal", "not_checked", "source_unavailable"}
KINDS = {"news", "politics", "expectation", "release", "indicator"}

def scope(path):
    if path.startswith("data/btc/quality/"):
        return "diagnostic", path
    if path.startswith("data/btc/"):
        name = Path(path).stem
        return "btc", "btc:" + re.sub(r"_(1h|4h|1d|1w|1M)$", "", name)
    if path.startswith("data/external/timeframes/"):
        name = Path(path).stem
        return "market", "ticker_file:" + re.sub(r"_(1h|4h|1d|1w|1M)$", "", name)
    if path.startswith("data/external/yahoo/"):
        return "market", "ticker_file:" + Path(path).stem
    if path.startswith("data/external/alfred/"):
        return "macro", "macro:" + re.sub(r"_(first_release|vintages)$", "", Path(path).stem)
    if path.startswith("data/external/fred/"):
        return "macro", "macro:" + Path(path).stem
    base = path.split("/")
    return (base[-2], path) if len(base) >= 3 else ("other", path)

def inventory(tree, catalog, timeframes=()):
    if tree.get("truncated") is not False:
        raise ValueError("recursive tree must be complete")
    paths = {i["path"] for i in tree["tree"] if i["type"] == "blob" and i["path"].startswith("data/") and i["path"].endswith(".csv")} - CATALOGS
    if not paths:
        raise ValueError("empty series inventory")
    catalog = list(catalog)
    names = {"data/external/"+r["file"]: r.get("series", "") for r in catalog}
    tf = {"data/external/"+r["file"]: "data/external/"+r["base_file"] for r in timeframes if r.get("base_file") and r["base_file"] != r["file"]}
    for row in catalog:
        f = Path(row["file"])
        if f.is_absolute() or ".." in f.parts or f.suffix != ".csv":
            raise ValueError("invalid catalog file")
        paths.add("data/external/" + f.as_posix())
    def row(p):
        origin = p
        visited = set()
        while origin in tf:
            if origin in visited:
                raise ValueError("timeframe catalog has a cycle")
            visited.add(origin)
            origin = tf[origin]
        f, e = scope(origin)
        if origin.startswith("data/external/timeframes/yahoo/"):
            f = "market"
            e = "yahoo_hourly:" + re.sub(r"_(1h|4h|1d|1w|1M)$", "", Path(origin).stem)
        elif origin.startswith("data/external/timeframes/"):
            f, e = "timeframe", origin
        return {"path": p, "family": f, "entity": e, "input_path": origin, "label": names.get(origin) or Path(origin).stem}
    return [row(p) for p in sorted(paths)]

def instant(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timestamp needs UTC offset")
    return dt.astimezone(timezone.utc)

def build(inv, signals, reviews, as_of, cutoff, mode, commit):
    available = {r["entity"] for r in inv}
    context = {"context:us", "context:eu", "context:jp", "context:global"}
    day = date.fromisoformat(as_of)
    if day.isoformat() != as_of:
        raise ValueError("date requires YYYY-MM-DD")
    start = datetime.combine(day, time.min, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    if cutoff < start:
        raise ValueError("cutoff precedes UTC date")
    if mode == "live" and cutoff > datetime.now(timezone.utc):
        raise ValueError("UTC cutoff is in the future")
    by_entity = {}
    seen_ids = set()
    for signal in signals:
        i = signal["id"]
        if not i or i in seen_ids:
            raise ValueError("missing or duplicate signal id")
        seen_ids.add(i)
        if signal["kind"] not in KINDS or not signal["summary"].strip():
            raise ValueError("invalid signal")
        url = urlparse(signal["url"])
        if url.scheme != "https" or not url.netloc or url.username or url.password:
            raise ValueError("expected public HTTPS source")
        release = instant(signal["source_published_at_utc"])
        captured = instant(signal["captured_at_utc"])
        if (release > cutoff or release >= end or (release < start and signal.get("prior_context") is not True)
                or captured < release or (mode == "live" and captured > cutoff)):
            raise ValueError("signal violates cutoff or timestamp ordering")
        if mode == "backfill" and not signal.get("vintage_evidence"):
            raise ValueError("backfill requires publication/vintage evidence")
        if not set(signal["entities"]) or not set(signal["entities"]) <= available | context:
            raise ValueError("unknown or empty entity association")
        for entity in set(signal["entities"]):
            by_entity.setdefault(entity, []).append(i)
    for entity, review in reviews.items():
        state = review["status"]
        if entity not in available | context or state not in STATES:
            raise ValueError("invalid entity review")
        if (state == "checked_with_signal") != bool(by_entity.get(entity)):
            raise ValueError("review and signals disagree")
        if state != "not_checked" and not review.get("method"):
            raise ValueError("review must describe source or query")
    if not by_entity.keys() <= reviews.keys():
        raise ValueError("signal missing reviewed entity")
    def row(entity):
        rev = reviews.get(entity, {})
        return {"status": rev.get("status", "not_checked"), "method": rev.get("method", ""),
                "signal_ids": sorted(by_entity.get(entity, []))}
    ledger = [{**r, **row(r["entity"])} for r in inv]
    return {"schema_version": 1, "date_utc": as_of, "cutoff_utc": cutoff.isoformat(), "window_start_utc": start.isoformat(), "window_end_utc_exclusive": end.isoformat(), "is_partial_utc_day": cutoff < end, "mode": mode,
            "repo_commit": commit, "counts": dict(sorted(Counter(r["status"] for r in ledger).items())),
            "context": {k: row(k) for k in sorted(context)}, "coverage": ledger,
            "signals": sorted(signals, key=lambda x: x["id"])}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("tree", "catalog", "date", "cutoff", "commit", "output"):
        p.add_argument("--"+name, required=True)
    p.add_argument("--timeframes")
    for name in ("signals", "reviews"):
        p.add_argument("--"+name)
    p.add_argument("--mode", choices=("live","backfill"), default="live")
    a = p.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40}", a.commit):
        p.error("--commit requires the pinned 40-hex commit SHA")
    def load(f, default):
        return json.loads(Path(f).read_text(encoding="utf-8")) if f else default
    def records(path):
        if not path:
            return []
        with open(path, newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    inv = inventory(load(a.tree, None), records(a.catalog), records(a.timeframes))
    out = build(inv, load(a.signals, []), load(a.reviews, {}), a.date, instant(a.cutoff), a.mode, a.commit)
    dest = Path(a.output)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        f.write("\n")

if __name__ == "__main__":
    main()
