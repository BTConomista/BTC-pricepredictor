"""Plan and audit direct sentiment coverage; does not collect or score news."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path

CORE = (
    "data/external/alternative_me/fear_greed.csv", "btc:bitstamp_btcusd",
    "ticker_file:_NDX", "macro:NASDAQCOM", "ticker_file:_GSPC", "ticker_file:NQ_F",
    "ticker_file:GC_F", "ticker_file:SI_F", "ticker_file:EURUSD_X", "ticker_file:JPY_X",
    "ticker_file:BZ_F", "ticker_file:CL_F", "ticker_file:NG_F",
    "macro:CPIAUCSL", "macro:PAYEMS", "macro:M2SL",
)
DIRECT={"checked_with_signal","checked_no_signal"}

def index(coverage):
    rows = defaultdict(list)
    for row in coverage:
        rows[row["entity"]].append(row)
    return rows

def audit(ledgers, inventory, target, limit=24):
    if not 0 <= limit <= 4240:
        raise ValueError("invalid rotation limit")
    groups=index(inventory)
    if not groups:
        raise ValueError("empty inventory")
    last={}
    attempts={}
    for ledger in sorted(ledgers,key=lambda x:x["date_utc"]):
        day=date.fromisoformat(ledger["date_utc"])
        if day>=target:
            raise ValueError("future or target-day ledger cannot plan prior coverage")
        if ledger.get("mode")!="live":
            raise ValueError("backfill ledger must not count as recent research")
        for entity,rows in index(ledger["coverage"]).items():
            states={r["status"] for r in rows}
            if len(states)!=1:
                raise ValueError(f"inconsistent alias status: {entity}")
            state=next(iter(states))
            if state in DIRECT:
                last[entity]=day
            if state!="not_checked":
                attempts[entity]=(day,state)
    by_family=defaultdict(list)
    for e,rs in groups.items():
        if e not in CORE and all(r["family"]!="diagnostic" for r in rs):
            by_family[rs[0]["family"]].append(e)
    def age(e):
        attempt=attempts.get(e)
        # One-day cooldown for unavailable sources; do not mark as a successful review.
        cooldown=bool(attempt and attempt[1]=="source_unavailable" and (target-attempt[0]).days<=1)
        return (cooldown,last.get(e,date.min),attempt[0] if attempt else date.min,e)
    for g in by_family:
        by_family[g].sort(key=age)
    gnames=sorted(by_family, key=lambda g:(age(by_family[g][0])[:3],g))
    selected=[]
    while gnames and len(selected)<limit:
        nxt=[]
        for g in gnames:
            if len(selected)==limit:
                break
            e=by_family[g].pop(0)
            if not age(e)[0]:
                selected.append(e)
            if by_family[g]:
                nxt.append(g)
        gnames=nxt
    def describe(e):
        rs=groups[e]
        tried=attempts.get(e)
        return dict(entity=e,label=rs[0]["label"],paths=len(rs),family=rs[0]["family"],
                    last_successful_direct_check=last[e].isoformat() if e in last else None,
                    last_attempt_day=tried[0].isoformat() if tried else None,
                    last_attempt_state=tried[1] if tried else None)
    return dict(target_utc=target.isoformat(),entity_count=len(groups),path_count=len(inventory),
                evidence_lookback_utc=sorted({x["date_utc"] for x in ledgers}),
                directly_checked_in_lookback=sum(e in last for e in groups),
                never_directly_checked_in_lookback=sum(e not in last for e in groups),
                families=dict(sorted(Counter(rs[0]["family"] for rs in groups.values()).items())),
                core_targets=[describe(e) for e in CORE if e in groups],
                rotation_research_targets=[describe(e) for e in selected],
                omitted_diagnostic_targets=sum(all(r["family"]=="diagnostic" for r in rs) for rs in groups.values()),
                notice="Research targets only. Selection does not constitute a source check; a shared theme does not count as direct evidence.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target",type=date.fromisoformat,required=True)
    p.add_argument("--inventory-ledger",type=Path,required=True,
                   help="Ledger containing the current verified inventory, e.g. generated with build_ledger and empty signals on the current HEAD")
    p.add_argument("--lookback",type=Path,nargs="+",required=True)
    p.add_argument("--limit",type=int,default=24)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    inventory=json.loads(a.inventory_ledger.read_text())["coverage"]
    report=audit([json.loads(x.read_text()) for x in a.lookback],inventory,a.target,a.limit)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(report,f,indent=2,ensure_ascii=False)
        f.write("\n")

if __name__=="__main__":
    main()
