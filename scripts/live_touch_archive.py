"""Lossless archive transport for the frozen touch-v1.0 forecast JSON.

No network, no issuance, no model changes. Never edit existing archive files.
"""
import argparse
import gzip
import json
import re
import tempfile
import zlib
from datetime import date
from pathlib import Path
import live_touch as LT

FORMAT = "touch-gzip-v1"
MAX_JSON = 2 * 1024 * 1024
MAX_GZIP = 2 * 1024 * 1024
MAX_MANIFEST = 8192
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def valid_day(day):
    if not DATE.fullmatch(day) or date.fromisoformat(day).isoformat() != day:
        raise ValueError("invalid window filename")
    return day


def read_limited(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected regular file")
    with path.open("rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError("archive size limit")
    return data


def identity(raw, day):
    valid_day(day)
    if len(raw) > MAX_JSON:
        raise ValueError("JSON size limit")
    obj = json.loads(raw)
    if not isinstance(obj, dict) or LT.json_bytes(obj) != raw:
        raise ValueError("noncanonical forecast JSON")
    start = LT.utc_time(obj["window_start_utc_inclusive"])
    identifier = LT.digest(f"{LT.VERSION}|BTC/USD|{LT.iso(start)}".encode())
    if (str(start.date()) != day or start != LT.day_open(start.date())
        or obj["version"] != LT.VERSION or obj["forecast_id"] != identifier):
        raise ValueError("forecast identity mismatch")
    return identifier


def metadata(raw, packed, day):
    return {"format": FORMAT, "version": LT.VERSION, "window_start_date_utc": day,
            "forecast_id": identity(raw, day), "original_bytes": len(raw),
            "original_sha256": LT.digest(raw), "gzip_bytes": len(packed),
            "gzip_sha256": LT.digest(packed)}


def pack(raw, day):
    identity(raw, day)
    packed = gzip.compress(raw, compresslevel=9, mtime=0)
    if len(packed) > MAX_GZIP:
        raise ValueError("compressed size limit")
    manifest = LT.json_bytes(metadata(raw, packed, day))
    if unpack(packed, manifest, day) != raw:
        raise ValueError("round trip mismatch")
    return packed, manifest


def unpack(packed, manifest, day):
    valid_day(day)
    if len(packed) > MAX_GZIP or len(manifest) > MAX_MANIFEST:
        raise ValueError("archive size limit")
    obj = json.loads(manifest)
    if not isinstance(obj, dict) or LT.json_bytes(obj) != manifest:
        raise ValueError("noncanonical archive manifest")
    if (obj.get("format") != FORMAT or obj.get("gzip_sha256") != LT.digest(packed)
        or obj.get("gzip_bytes") != len(packed)):
        raise ValueError("gzip integrity mismatch")
    if len(packed) < 18 or packed[:3] != b"\x1f\x8b\x08" or packed[4:8] != b"\0"*4:
        raise ValueError("invalid gzip header")
    decoder = zlib.decompressobj(wbits=31)
    raw = decoder.decompress(packed, MAX_JSON + 1)
    if (len(raw) > MAX_JSON or not decoder.eof or decoder.unused_data
        or decoder.unconsumed_tail):
        raise ValueError("invalid, trailing or oversized gzip stream")
    if obj != metadata(raw, packed, day):
        raise ValueError("restored forecast identity/hash mismatch")
    return raw


def regular_entries(folder):
    if folder.is_symlink():
        raise ValueError("symlink archive directory")
    if not folder.exists():
        return []
    if not folder.is_dir():
        raise ValueError("expected archive directory")
    return sorted(folder.iterdir())


def inspect(root):
    """Validate all forecast files and compression sidecars before copying."""
    forecasts = root / "forecasts" / LT.VERSION
    manifests = root / "archive-manifests" / LT.VERSION
    for parent in (root, forecasts.parent, manifests.parent):
        if parent.is_symlink():
            raise ValueError("symlink archive directory")
    plain, compressed, indexes = {}, {}, {}
    for p in regular_entries(forecasts):
        if p.name.endswith(".json.gz"):
            compressed[valid_day(p.name[:-8])] = p
        elif p.name.endswith(".json"):
            plain[valid_day(p.name[:-5])] = p
        else:
            raise ValueError("unexpected forecast filename")
    for p in regular_entries(manifests):
        if not p.name.endswith(".json"):
            raise ValueError("unexpected archive manifest filename")
        indexes[valid_day(p.name[:-5])] = p
    if compressed.keys() != indexes.keys():
        raise ValueError("missing or orphan gzip manifest")
    # Keep path references, not all years of JSON in memory.
    for day in sorted(plain.keys() | compressed.keys()):
        raw = read_limited(plain[day], MAX_JSON) if day in plain else None
        if raw is not None:
            identity(raw, day)
        if day in compressed:
            recovered = unpack(read_limited(compressed[day], MAX_GZIP),
                               read_limited(indexes[day], MAX_MANIFEST), day)
            if raw is not None and raw != recovered:
                raise ValueError("conflicting duplicate forecast")
            raw = recovered
        yield day, raw


def fresh(destination, writer):
    if destination.exists() or destination.is_symlink():
        raise ValueError("destination must not exist")
    if not destination.parent.is_dir():
        raise ValueError("destination parent directory must exist")
    # Use a private staging tree and publish it only on complete success.
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / "stage"
        stage.mkdir()
        writer(stage)
        if destination.exists() or destination.is_symlink():
            raise ValueError("destination appeared during staging")
        stage.rename(destination)


def pack_file(source, destination):
    if not source.name.endswith(".json"):
        raise ValueError("expected canonical forecast filename")
    day = valid_day(source.name[:-5])
    packed, manifest = pack(read_limited(source, MAX_JSON), day)
    def write(stage):
        f = stage / "forecasts" / LT.VERSION
        m = stage / "archive-manifests" / LT.VERSION
        f.mkdir(parents=True)
        m.mkdir(parents=True)
        (f / (day + ".json.gz")).write_bytes(packed)
        (m / (day + ".json")).write_bytes(manifest)
    fresh(destination, write)


def restore(root, destination):
    def write(stage):
        f = stage / "forecasts" / LT.VERSION
        f.mkdir(parents=True)
        for day, raw in inspect(root):
            (f / (day + ".json")).write_bytes(raw)
    fresh(destination, write)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("pack")
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--dest", type=Path, required=True)
    p = sub.add_parser("restore")
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--dest", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == "pack":
            pack_file(args.source, args.dest)
        else:
            restore(args.archive, args.dest)
    except (ValueError, KeyError, TypeError, OSError, zlib.error) as error:
        parser.exit(2, f"archive gate: {error}\n")


if __name__ == "__main__":
    main()
