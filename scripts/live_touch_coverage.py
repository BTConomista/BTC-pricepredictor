"""Operational coverage for touch-v1.0; does not alter forecasts or scoring.

The caller must supply complete, verified immutable forecast/outcome files
from the repository, and check actual remote publication before each window.
This tool checks recorded issuance timestamps, identity and score completeness.
"""
import argparse
from datetime import date
from pathlib import Path
import live_touch as LT

FIRST = date(2026,12,26)


def reconcile(forecasts, outcomes, asof, first=FIRST):
    asof=LT.utc_time(LT.iso(asof))
    expected={}
    starts=set()
    totals={h:{"due":0,"scored":0,"missing":0,"pending":0,"due_levels":0,
               "scored_levels":0,"due_abstained_levels":0,"pending_abstained_levels":0}
            for h in LT.HORIZONS}
    invalid=[]
    for f in forecasts:
        try:
            start=LT.utc_time(f["window_start_utc_inclusive"])
            origin=LT.utc_time(f["origin_close_utc"])
            issue=LT.utc_time(f["issued_at_utc"])
            if (f["version"]!=LT.VERSION or LT.window(origin,issue)!=start
                or start!=LT.day_open(start.date()) or issue>asof or start.date()<first
                or LT.utc_time(f["input_captured_at_utc"])>issue
                or LT.utc_time(f["input_verified_at_utc"])>issue
                or f["forecast_id"]!=LT.digest(f"{LT.VERSION}|BTC/USD|{LT.iso(start)}".encode())):
                raise ValueError("invalid forecast timing/identity")
            if start.date() in starts: raise ValueError("duplicate issuance")
            hrows=f["horizons"]
            if sorted(x["horizon_days"] for x in hrows)!=list(LT.HORIZONS):
                raise ValueError("incomplete horizons")
            local={}
            for r in hrows:
                h=r["horizon_days"]; target=LT.utc_time(r["window_end_utc_exclusive"])
                if target!=start+h*LT.DAY: raise ValueError("target mismatch")
                levels={}
                for x in r["thresholds"]:
                    key=(x["threshold_usd"],x["side"])
                    if key in levels: raise ValueError("duplicate threshold")
                    levels[key]=(x["probability"],x["baseline_probability"])
                local[(f["forecast_id"],h)]=(f,r,start,target,levels)
            expected.update(local); starts.add(start.date())
        except (ValueError,TypeError,KeyError,LT.GateError) as e:
            invalid.append({"kind":"forecast","id":f.get("forecast_id"),"reason":str(e)})
    recorded={}
    # Do not let duplicate or invalid files count toward coverage.
    seen=set()
    for o in outcomes:
        key=(o.get("forecast_id"),o.get("horizon_days"))
        if key in seen:
            recorded.pop(key,None)
            invalid.append({"kind":"outcome","id":str(key),"reason":"duplicate"})
            continue
        seen.add(key)
        try:
            f,r,start,target,levels=expected[key]
            if (o["version"]!=LT.VERSION or o["spec_sha256"]!=f["spec_sha256"]
                or o["forecast_sha256"]!=LT.digest(LT.json_bytes(f))
                or o["source"]!=f["source"]
                or LT.utc_time(o["window_start_utc_inclusive"])!=start
                or LT.utc_time(o["window_end_utc_exclusive"])!=target
                or not target<=LT.utc_time(o["outcome_capture_utc"])<=LT.utc_time(o["scored_at_utc"])<=asof):
                raise ValueError("invalid outcome provenance/timing")
            want={k:v for k,v in levels.items() if v[0] is not None}
            got={}
            for x in o["scores"]:
                k=(x["threshold_usd"],x["side"])
                if k in got or x["outcome"] not in (0,1):
                    raise ValueError("invalid threshold score")
                got[k]=(x["probability"],x["baseline_probability"])
            if got!=want: raise ValueError("incomplete or unmatched levels")
            recorded[key]=len(got)
        except (ValueError,TypeError,KeyError,LT.GateError) as e:
            invalid.append({"kind":"outcome","id":str(key),"reason":str(e)})
    missing=[]
    for key,(f,r,start,target,levels) in expected.items():
        h=key[1]; t=totals[h]
        abstained=sum(x[0] is None for x in levels.values())
        if target>asof:
            t["pending"]+=1; t["pending_abstained_levels"]+=abstained
            continue
        t["due"]+=1; t["due_levels"]+=len(levels)-abstained
        t["due_abstained_levels"]+=abstained
        if key in recorded:
            t["scored"]+=1; t["scored_levels"]+=recorded[key]
        else:
            t["missing"]+=1
            missing.append({"forecast_id":key[0],"horizon_days":h,
                            "window_start_utc_inclusive":LT.iso(start),"window_end_utc_exclusive":LT.iso(target),
                            "reason":"mature_without_verified_outcome"})
    due_days=set()
    d=first
    while d<=asof.date():
        due_days.add(d);d+=LT.DAY
    return {"as_of_utc":LT.iso(asof), "first_expected_window":str(first),
            "expected_issuance_days":len(due_days),"recorded_issuance_days":len(starts & due_days),
            "future_window_already_issued":sorted(map(str,starts-due_days)),
            "missing_issuance_days":sorted(map(str,due_days-starts)),
            "by_horizon":{str(k):v for k,v in totals.items()},
            "missing_outcomes":missing,"invalid_records":invalid,
            "note":"Window counts are not independent trials; threshold observations are not window counts. Pending does not mean missing."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--report",required=True,type=Path)
    a=p.parse_args()
    f=[LT.load_json(x) for x in sorted((a.out/"forecasts"/LT.VERSION).glob("*.json"))]
    o=[LT.load_json(x) for x in sorted((a.out/"outcomes"/LT.VERSION).glob("*.json"))]
    result=reconcile(f,o,LT.utc_now())
    LT.immutable_write(a.report,result)
    print("due",sum(x["due"] for x in result["by_horizon"].values()),
          "missing",len(result["missing_outcomes"]),"invalid",len(result["invalid_records"]))
    return 2 if result["missing_outcomes"] or result["invalid_records"] or result["missing_issuance_days"] else 0


if __name__=="__main__":
    raise SystemExit(main())
