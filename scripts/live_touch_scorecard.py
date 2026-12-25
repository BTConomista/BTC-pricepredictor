#!/usr/bin/env python3
"""Descriptive prospective scorecard, exact relative cells and fixed USD separately."""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import live_touch as t
import live_touch_archive as a
import live_touch_integrity as guard
import live_touch_coverage as coverage

GUARD_SHA = "ad3ba28a7422268fd0004c05f0bf089a9a7f65183487757ec7e4a4321574a3e8"
COVERAGE_SHA = "0583bc8e4ac477af5e19e50620957cc1e706b8f2f1e1067b2343d97b3d9375e1"
VERSION = "touch-scorecard-v1"
MIN_CI_WINDOWS = 30
MIN_CI_CLASS = 5


def exact_memberships(ref, level, h):
    # Match the identical float construction used by the frozen runner.
    # No nearest-neighbour binning or tolerance around grid levels.
    labels=[]
    for sign, side in ((-1,"down"),(1,"up")):
        for r in t.GRID:
            if level == ref*(1+sign*r):
                labels.append((h,"relative",side,r))
    if level in t.FIXED_USD:
        labels.append((h,"fixed_usd","down" if level<ref else "up" if level>ref else "at_reference",level))
    return labels


def empty_cell():
    return {"issued":0,"eligible":0,"abstained":0,"pending_eligible":0,"pending_abstained":0,
            "matured_eligible":0,"matured_abstained":0,"missing_eligible":0,"scored":0}


def rate_interval(hits,n):
    if n<MIN_CI_WINDOWS or min(hits,n-hits)<MIN_CI_CLASS:
        return None
    return t.wilson(hits,n)


def average(values):
    return math.fsum(values)/len(values)


def summarize(observations):
    if not observations:
        return None
    n=len(observations)
    hits=sum(s["outcome"] for _,_,s in observations)
    p=average([s["probability"] for _,_,s in observations])
    base=average([s["baseline_brier"] for _,_,s in observations])
    brier=average([s["brier"] for _,_,s in observations])
    bins=[[] for _ in range(10)]
    for _,_,s in observations:
        bins[min(9,int(s["probability"]*10))].append(s)
    rel=[]
    for i,rs in enumerate(bins):
        if not rs:
            continue
        k=sum(s["outcome"] for s in rs)
        rel.append({"probability_bin":f"[{i/10:.1f},{(i+1)/10:.1f}{']' if i==9 else ')'}",
                    "windows":len(rs),"mean_probability":average([s["probability"] for s in rs]),
                    "observed_rate":k/len(rs)})
    return {"windows":n,"hits":hits,"non_hits":n-hits,"mean_probability":p,
            "observed_rate":hits/n,"calibration_gap":abs(p-hits/n),"brier":brier,
            "baseline_brier":base,"brier_skill":None if base==0 else 1-brier/base,
            "log_loss":average([s["log_loss"] for _,_,s in observations]),
            "baseline_log_loss":average([s["baseline_log_loss"] for _,_,s in observations]),
            "observed_rate_wilson_95_descriptive":rate_interval(hits,n),"reliability_bins":rel}


def disjoint(observations):
    kept=[]
    last_end=None
    for start,end,s in sorted(observations,key=lambda x:(x[1],x[0])):
        if last_end is None or start>=last_end:
            kept.append((start,end,s))
            last_end=end
    return kept


def aggregate(forecasts,outcomes,asof):
    """Call only after complete integrity gate. No inference from missing data."""
    cov=coverage.reconcile(forecasts,outcomes,asof)
    guard.require(not cov["invalid_records"],"invalid coverage records")
    keys=[(h,"relative",side,r) for h in t.HORIZONS for side in ("down","up") for r in t.GRID]
    keys += [(h,"fixed_usd",side,r) for h in t.HORIZONS for side in ("down","up","at_reference") for r in t.FIXED_USD]
    counts={k:empty_cell() for k in keys}
    levels={k:[] for k in keys}
    rs={(o["forecast_id"],o["horizon_days"]):o for o in outcomes}
    guard.require(len(rs)==len(outcomes),"duplicate outcome")
    forecast_ids=set()
    for f in forecasts:
        start=t.utc_time(f["window_start_utc_inclusive"])
        ref=f["origin_price_usd"]
        ident=f["forecast_id"]
        guard.require(ident not in forecast_ids,"duplicate forecast")
        forecast_ids.add(ident)
        for hrow in f["horizons"]:
            h=hrow["horizon_days"]
            end=t.utc_time(hrow["window_end_utc_exclusive"])
            mature=end<=asof
            outcome=rs.get((ident,h))
            scores={} if outcome is None else {s["threshold_usd"]:s for s in outcome["scores"]}
            matched=set()
            for row in hrow["thresholds"]:
                x=row["threshold_usd"]
                memberships=exact_memberships(ref,x,h)
                guard.require(bool(memberships),"unexpected non-grid, non-fixed level")
                for k in memberships:
                    guard.require(k not in matched,"duplicate scorecard cell for one window")
                    matched.add(k)
                    c=counts[k]
                    eligible=row["probability"] is not None
                    c["issued"]+=1
                    c["eligible" if eligible else "abstained"]+=1
                    if not mature:
                        c["pending_eligible" if eligible else "pending_abstained"]+=1
                    elif not eligible:
                        c["matured_abstained"]+=1
                    else:
                        c["matured_eligible"]+=1
                        if x not in scores:
                            c["missing_eligible"]+=1
                        else:
                            c["scored"]+=1
                            levels[k].append((start,end,scores[x]))
            # Every exact relative cell and four fixed dollar levels occur once.
            guard.require(len([k for k in matched if k[1]=="relative"])==2*len(t.GRID) and
                          len([k for k in matched if k[1]=="fixed_usd"])==len(t.FIXED_USD),
                          "missing exact scorecard cells")
    out={}
    for k in keys:
        h,kind,side,value=k
        c=counts[k]
        guard.require(c["issued"]==c["eligible"]+c["abstained"] and
                      c["eligible"]==c["pending_eligible"]+c["matured_eligible"] and
                      c["abstained"]==c["pending_abstained"]+c["matured_abstained"] and
                      c["matured_eligible"]==c["scored"]+c["missing_eligible"] and
                      c["scored"]==len(levels[k]),"inconsistent scorecard counts")
        allstats=summarize(levels[k])
        if allstats is not None:
            allstats["observed_rate_wilson_95_descriptive"]=None
        dis=summarize(disjoint(levels[k]))
        out[f"{h}|{kind}|{side}|{value:g}"]={"horizon_days":h,"kind":kind,"side":side,"level":value,
                                           "counts":c,"all":allstats,"disjoint":dis,
                                           "status":"not_issued" if c["issued"]==0 else
                                           "abstained_only" if c["eligible"]==0 else
                                           "pending_or_unscored" if c["scored"]==0 else
                                           "descriptive_small_sample" if dis["windows"]<MIN_CI_WINDOWS or
                                           min(dis["hits"],dis["non_hits"])<MIN_CI_CLASS else "descriptive_only"}
    return {"schema":VERSION,"model":t.VERSION,"spec_sha256":forecasts[0]["spec_sha256"] if forecasts else None,
            "as_of_utc":t.iso(asof),"coverage":cov,"unique_forecasts":len(forecasts),
            "unique_horizon_outcomes":len(outcomes),"cells":out,
            "notes":["Fixed USD cells and exact relative cells are separate views; may share the same threshold observation. Never add counts across them.",
                     "Fixed USD targets are split by side relative to origin. At-reference is an abstention.",
                     "Disjoint windows exclude overlapping target dates, not all statistical dependence. Wilson intervals for observed rate only, >=30 nonoverlapping windows and >=5 of each class; not inference about the underlying prediction.",
                     "Brier and log loss are matched, baseline is identical for touch-v1.0; no outperformance claim. No metric for pending, unscored or abstained outcomes.",
                     "Only issued forecasts and verified outcomes are used. Missing issuance days remain separate in coverage. No trading signal or model promotion."]}


def build(root,pins,asof):
    guard.require(t.digest(Path(guard.__file__).read_bytes())==GUARD_SHA and
                  t.digest(Path(coverage.__file__).read_bytes())==COVERAGE_SHA,"integrity/coverage code hash mismatch")
    spec,tm=guard.load_pins(pins)
    integrity=guard.scan(root,spec,tm,asof)
    fs=[]; os=[]; evidence={}
    for day,raw in a.inspect(root):
        import json
        f=json.loads(raw)
        fs.append(f)
        receipt=root/"publication-receipts"/t.VERSION/(day+".json")
        evidence[f["forecast_id"]]={"forecast_sha256":t.digest(raw),
                                    "receipt_sha256":t.digest(receipt.read_bytes())}
    for path in a.regular_entries(root/"outcomes"/t.VERSION):
        o,raw=guard.canonical(path)
        os.append(o)
        evidence[o["forecast_id"]].setdefault("outcome_sha256",{})[str(o["horizon_days"])]=t.digest(raw)
    result=aggregate(fs,os,asof)
    result["spec_sha256"]=t.digest(t.json_bytes(spec))
    result["integrity"]=integrity
    result["evidence"]=evidence
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--pins",type=Path,required=True)
    p.add_argument("--report",type=Path,required=True)
    args=p.parse_args()
    res=build(args.root,args.pins,t.utc_now())
    t.immutable_write(args.report,res)
    print("verified forecasts",res["unique_forecasts"],"scored horizons",res["unique_horizon_outcomes"],
          "missing mature outcomes",len(res["coverage"]["missing_outcomes"]))


if __name__=="__main__":
    main()
