"""Audit catalog metadata, not data. No provider access, no implicit approval."""
from collections import Counter
import argparse
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath

QUARANTINED = frozenset({"blockchain_com", "fred", "alfred", "yahoo",
                         "coinmetrics", "defillama", "binance", "cmc_global",
                         "deribit", "coinmarketcap"})
PRIMARY_CANDIDATES = frozenset({"fed_board", "cftc", "treasury", "treasury_curve",
    "treasury_fiscale", "treasurydirect", "bea_nipa", "census", "eia_861m",
    "eia_gas", "mof_japan", "ecb", "ecb_bsi", "ecb_politica", "bundesbank",
    "tic", "wikimedia", "alternative_me"})


def provider_for(path):
    if not isinstance(path, str) or not path or "\\" in path:
        raise ValueError("invalid catalog path")
    p = PurePosixPath(path)
    if p.is_absolute() or any(x in (".","..","") for x in path.split("/")):
        raise ValueError("unsafe catalog path")
    parts = p.parts
    if len(parts) < 2:
        raise ValueError("missing provider/path")
    if parts[0] in {"timeframes", "private"}:
        if len(parts) < 3:
            if parts[0] == "private":
                return "private"  # root-level private path; no provider inferred
            raise ValueError("missing provider/path")
        return parts[1]
    return parts[0]


def status_for(path):
    provider = provider_for(path)
    if provider in QUARANTINED:
        return "quarantined"
    if provider in PRIMARY_CANDIDATES or path.startswith(
        ("altri/wikipedia_", "altri/fdic_", "timeframes/altri/wikipedia_")):
        return "primary_candidate_requires_exact_evidence"
    return "unverified_or_mixed"


def inspect_catalog(path, timeframe=False):
    raw=Path(path).read_bytes()
    rows=list(csv.DictReader(raw.decode("utf-8").splitlines()))
    if not rows:
        raise ValueError("empty catalog")
    counts, status, by_provider = Counter(), Counter(), Counter()
    seen=set()
    ok_quarantined=0
    for row in rows:
        file=row["file"]
        if file in seen:
            raise ValueError("duplicate catalog path")
        seen.add(file)
        provider=provider_for(file)
        if timeframe and not file.startswith("timeframes/"):
            raise ValueError("unexpected timeframe path")
        if not timeframe and row["source"]!=provider:
            raise ValueError("catalog source and file disagree")
        policy=status_for(file)
        if timeframe:
            parent_status=status_for(row["base_file"])
            if parent_status=="quarantined":
                policy="quarantined"
        counts[policy]+=1
        status[row["pit_status"]]+=1
        by_provider[provider]+=1
        if row["pit_status"]=="ok" and policy=="quarantined":
            ok_quarantined+=1
    return {"git_blob_sha1":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),
            "sha256":hashlib.sha256(raw).hexdigest(),"entries":len(rows),
            "by_provider":dict(sorted(by_provider.items())),
            "by_legacy_pit_status":dict(sorted(status.items())),
            "by_source_policy":dict(sorted(counts.items())),
            "legacy_ok_but_quarantined":ok_quarantined,
            "approved_for_model_by_this_audit":0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--catalog",required=True)
    p.add_argument("--timeframes",required=True)
    p.add_argument("--ref",required=True)
    a=p.parse_args()
    print(json.dumps({"scope":"metadata_only_no_permission_granted",
      "ref":a.ref,"catalog":inspect_catalog(a.catalog),
      "timeframes":inspect_catalog(a.timeframes,True)},indent=2,sort_keys=True))

if __name__=="__main__":
    main()
