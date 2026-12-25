#!/usr/bin/env python3
"""Offline secondary integrity guard for touch-v1.0; never emits or edits forecasts."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from datetime import date
from pathlib import Path
import live_touch as t
import live_touch_archive as a

REPO = "BTConomista/BTC-pricepredictor"
REPO_ID = "1472102515"
REF = "refs/heads/claude/sharp-planck-1ynyy3"
PINNED_SPEC = "1b812812e33c0750fcc31ea13b094d00a76a379e5aedd2dfb448af3ddf9455b5"
PINNED_CODE = "17b5c7bb8e86f7e464024ebb591b28e45ed4dd71712deaa7ab2ba54e1775d2e7"
PINNED_TRAIN_MANIFEST = "17048cffdf2552efc3b1559b5571ce8ab7c1bfec09b6e6f14d0c287ca5d5e74f"
PINNED_ARCHIVE = "8f5f199c8587ac4f9a3e5554dbeaba82de6aabe5dfcc78764d6227b30585ff35"
EVENT = "daily low <= lower threshold, or daily high >= upper threshold; excludes gap day; not terminal price or first-touch order"
SOURCE_KEYS = ("source_id", "provider", "instrument", "exchange", "currency", "bar_calendar", "date_label")


def require(ok, message):
    if not ok:
        raise t.GateError(message)


def sha(s, n=64):
    return isinstance(s, str) and re.fullmatch("[0-9a-f]{%d}" % n, s) is not None


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def integer(x):
    return type(x) is int


def near(x, y):
    return number(x) and number(y) and math.isclose(x, y, rel_tol=1e-12, abs_tol=1e-12)


def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()


def canonical(path, limit=a.MAX_JSON):
    raw = a.read_limited(path, limit)
    obj = json.loads(raw)
    require(isinstance(obj, dict) and t.json_bytes(obj) == raw, "noncanonical object")
    return obj, raw


def load_pins(root):
    require(t.code_hash() == PINNED_CODE and t.digest(Path(a.__file__).read_bytes()) == PINNED_ARCHIVE,
            "runner/archive code differs from trusted pins")
    spec, raw = canonical(root/"spec-v1.0.json")
    tm, traw = canonical(root/"training-manifest.json")
    require(t.digest(raw) == PINNED_SPEC and t.digest(traw) == PINNED_TRAIN_MANIFEST,
            "spec/training manifest differs from trusted pins")
    require(spec["training_manifest_sha256"] == t.manifest_hash(tm), "training manifest mismatch")
    return spec, tm


def capture(m, purpose, source, now):
    require(m.get("purpose") == purpose and m.get("approval") == "verified" and
            m.get("analysis_allowed") is True and m.get("derived_publication_allowed") is True and
            m.get("provider_rights_verified") is True and m.get("upstream_commercial_rights_verified") is False and
            m.get("use_scope") == "noncommercial_derived_research" and
            m.get("vintage_class") == "actual_capture" and m.get("vintage_verified") is True,
            "capture not approved for purpose")
    require({k:m.get(k) for k in SOURCE_KEYS} == source, "capture source mismatch")
    require(sha(m.get("sha256")) and all(isinstance(m.get(k),str) and m[k] for k in
            ("attribution","rights_evidence","vintage_evidence","verified_by","license","source_url"))
            and m["source_url"].startswith("https://"), "capture provenance incomplete")
    cap, verified = t.utc_time(m["captured_at_utc"]), t.utc_time(m["verified_at_utc"])
    first, last = date.fromisoformat(m["first_open_date"]), date.fromisoformat(m["last_open_date"])
    require(first <= last and integer(m["rows"]) and m["rows"] == (last-first).days+1 and
            t.day_open(last)+t.DAY <= cap <= verified <= now, "capture time or calendar invalid")
    return first,last,cap,verified


def forecast_check(f, m, spec, tm, now):
    # Caller pins spec, training manifest and code; this routine also supports local test fixtures.
    require(f.get("version") == t.VERSION and f.get("model") == f.get("baseline") == spec["selected_model"] == "FREQ"
            and f.get("status") == "experimental_not_independently_validated" and f.get("event") == EVENT,
            "version/model/event mismatch")
    require(f.get("code_sha256") == spec["code_sha256"] == t.code_hash() and
            f.get("spec_sha256") == t.digest(t.json_bytes(spec)) and
            f.get("training_sha256") == spec["training_sha256"] == tm["sha256"] and
            f.get("source") == spec["source"] and f.get("training_attribution") == tm["attribution"],
            "frozen provenance mismatch")
    first,last,cap,verified = capture(m,"forecast",spec["source"],now)
    start, issue, origin = (t.utc_time(f[key]) for key in
            ("window_start_utc_inclusive","issued_at_utc","origin_close_utc"))
    require(origin == t.day_open(last)+t.DAY and origin <= cap <= verified <= issue < start and
            issue <= now and t.window(origin,issue) == start and start == t.day_open(start.date())
            and m["rows"] >= 31, "capture, issuance, origin or future window invalid")
    require(f.get("forecast_id") == t.digest(f"{t.VERSION}|BTC/USD|{t.iso(start)}".encode()) and
            f.get("input_sha256") == m["sha256"] and f.get("input_manifest_sha256") == t.manifest_hash(m)
            and t.utc_time(f["input_captured_at_utc"]) == cap and t.utc_time(f["input_verified_at_utc"]) == verified
            and f.get("attribution") == m["attribution"], "forecast ID/capture hash mismatch")
    ref=f["origin_price_usd"]
    require(number(ref) and ref>0, "invalid reference price")
    levels=t.get_levels(ref)
    hs=f["horizons"]
    require([h["horizon_days"] for h in hs] == list(t.HORIZONS) and
            all(integer(h["horizon_days"]) for h in hs), "wrong or duplicate horizons")
    n=tm["rows"]-t.SIGMA_DAYS-t.GAP-max(t.HORIZONS)
    nd=len(range(0,n,t.GAP+max(t.HORIZONS)))
    require(n>=t.MIN_FIT and nd>0,"invalid frozen origin counts")
    previous={}
    for h in hs:
        k=h["horizon_days"]
        require(t.utc_time(h["window_end_utc_exclusive"])==start+k*t.DAY,"wrong target")
        ts=h["thresholds"]
        require([row["threshold_usd"] for row in ts] == levels and all(number(row["threshold_usd"]) for row in ts),
                "omitted, additional, duplicate or reordered level")
        within={}
        for row in ts:
            level=row["threshold_usd"]
            side=0 if level<ref else 1
            r=abs(level/ref-1)
            require(row["side"] == ("down" if side==0 else "up") and near(row["relative_distance"],r),"relative level/side mismatch")
            cs=[{"relative_distance":g,**spec["metrics"][t.cell_key(k,side,g)]} for g in t.bracket(r)]
            require(row["validation_bracket"] == cs,"calibration evidence differs")
            eligible=level!=ref and bool(cs) and all(t.supported(c["FREQ"]) for c in cs)
            require(row["historical_origins"]==n and row["historical_disjoint_origins"]==nd
                    and integer(row["historical_origins"]) and integer(row["historical_disjoint_origins"]),"origin counts differ")
            p,q,rowhits,bounds=(row[key] for key in ("probability","baseline_probability","historical_hits","disjoint_frequency_wilson_95_descriptive"))
            if not eligible:
                reason="reference_level_undefined" if level==ref else "outside_validation_grid" if not cs else "insufficient_calibration_or_class_support"
                require(row["status"]=="abstain" and row["reason"]==reason and all(x is None for x in (p,q,rowhits,bounds)),
                        "invalid abstention")
                continue
            require(row["status"]=="experimental" and row["reason"] is None and number(p) and 0<p<1
                    and p==q and integer(rowhits) and 0<=rowhits<=n and near(p,(rowhits+.5)/(n+1)),"invalid FREQ probability/hit count")
            require(isinstance(bounds,list) and len(bounds)==2 and all(number(v) for v in bounds) and
                    any(all(near(x,y) for x,y in zip(bounds,t.wilson(j,nd))) for j in range(max(0,nd-(n-rowhits)),min(nd,rowhits)+1)),
                    "Wilson bound incompatible with historical hits")
            if level in previous:
                require(p>=previous[level]-1e-12,"probability decreases with horizon")
            previous[level]=p
            within.setdefault(side,[]).append((r,p))
        for values in within.values():
            values.sort()
            require(all(x[1]>=y[1]-1e-12 for x,y in zip(values,values[1:])),"probability increases with distance")
    return start


def artifact(root, day, raw):
    f=root/"forecasts"/t.VERSION
    plain,packed=f/(day+".json"),f/(day+".json.gz")
    index=root/"archive-manifests"/t.VERSION/(day+".json")
    require(not(plain.exists() and packed.exists()),"duplicate plain and packed forecast")
    cap=root/"captures"/t.VERSION/(day+".json")
    prefix="analysis/live-touch/"
    paths={prefix+str(cap.relative_to(root)):blob(a.read_limited(cap,a.MAX_JSON))}
    if plain.exists():
        require(not index.exists() and a.read_limited(plain,a.MAX_JSON)==raw,"plain archive mismatch")
        paths[prefix+str(plain.relative_to(root))]=blob(raw)
    else:
        z,m=a.read_limited(packed,a.MAX_GZIP),a.read_limited(index,a.MAX_MANIFEST)
        require(a.unpack(z,m,day)==raw,"packed archive mismatch")
        paths[prefix+str(packed.relative_to(root))]=blob(z)
        paths[prefix+str(index.relative_to(root))]=blob(m)
    return dict(sorted(paths.items()))


def receipt_check(r,f,raw,paths,now):
    require(r.get("schema")=="touch-publication-receipt-v1" and r.get("repository")==REPO and
            r.get("repository_id")==REPO_ID and r.get("ref")==REF and
            r.get("method")=="actual_ref_and_blob_observation" and sha(r.get("observed_head"),40) and
            sha(r.get("tree_sha"),40),"receipt lacks verified ref metadata")
    require(r.get("forecast_id")==f["forecast_id"] and r.get("forecast_sha256")==t.digest(raw) and
            r.get("artifacts")==paths,"receipt bytes do not match archive")
    observed=t.utc_time(r["observed_at_utc"])
    require(t.utc_time(f["issued_at_utc"])<=observed<t.utc_time(f["window_start_utc_inclusive"]) and observed<=now,
            "receipt too late or future")
    # Receipt is evidence supplied by an independently verified ref observation;
    # neither self-asserted JSON nor a Git commit date proves prior publication.


def outcome_check(r,f,raw,m,now):
    first,last,cap,verified=capture(m,"evaluation",f["source"],now)
    start=t.utc_time(f["window_start_utc_inclusive"])
    h=r["horizon_days"]
    require(integer(h) and h in t.HORIZONS,"invalid scored horizon")
    end=start+h*t.DAY
    scored=t.utc_time(r["scored_at_utc"])
    require(first<=start.date() and last >= (end-t.DAY).date() and end<=cap<=verified<=scored<=now and
            r["window_start_utc_inclusive"]==f["window_start_utc_inclusive"] and t.utc_time(r["window_end_utc_exclusive"])==end,
            "immature, future or incomplete scored window")
    require(all(r[k]==f[k] for k in ("forecast_id","version","model","spec_sha256","source")) and
            r["forecast_sha256"]==t.digest(raw) and r["outcome_input_sha256"]==m["sha256"] and
            r["outcome_manifest_sha256"]==t.manifest_hash(m) and t.utc_time(r["outcome_capture_utc"])==cap and
            r["attribution"]==m["attribution"],"outcome provenance mismatch")
    lo,hi=r["window_low_usd"],r["window_high_usd"]
    require(number(lo) and number(hi) and 0<lo<=hi,"invalid realized extrema")
    row=next(x for x in f["horizons"] if x["horizon_days"]==h)
    eligible=[x for x in row["thresholds"] if x["probability"] is not None]
    require(len(r["scores"])==len(eligible),"missing/extra outcome levels")
    for x,s in zip(eligible,r["scores"]):
        require(all(s[k]==x[k] for k in ("threshold_usd","side","relative_distance","probability","baseline_probability")),
                "altered forecast in score")
        y=int(lo<=x["threshold_usd"] if x["side"]=="down" else hi>=x["threshold_usd"])
        require(integer(s["outcome"]) and s["outcome"]==y,"outcome contradicts extrema")
        p,q=x["probability"],x["baseline_probability"]
        expected={"brier":(p-y)**2,"baseline_brier":(q-y)**2,
                  "log_loss":-y*math.log(p)-(1-y)*math.log1p(-p),
                  "baseline_log_loss":-y*math.log(q)-(1-y)*math.log1p(-q)}
        require(all(near(s[k],val) for k,val in expected.items()),"score arithmetic invalid")


def scan(root, spec, tm, now, staged_day=None, current=None, new_evaluation=None):
    records={}
    receipts=set()
    captures=set()
    for day,raw in a.inspect(root):
        f=json.loads(raw)
        path=root/"captures"/t.VERSION/(day+".json")
        m,_=canonical(path)
        start=forecast_check(f,m,spec,tm,now)
        require(day==str(start.date()),"forecast filename mismatch")
        paths=artifact(root,day,raw)
        captures.add(path.name)
        if day==staged_day:
            require(now<start and current is not None,"staged forecast late or raw input absent")
            b=t.load_bars(current,path,"forecast",now)
            require(float(b.close[-1])==f["origin_price_usd"],"reference differs from captured OHLC")
        else:
            rp=root/"publication-receipts"/t.VERSION/(day+".json")
            r,_=canonical(rp)
            receipt_check(r,f,raw,paths,now)
            receipts.add(rp.name)
        require(f["forecast_id"] not in records,"duplicate forecast ID")
        records[f["forecast_id"]]=(f,raw)
    require(set(p.name for p in a.regular_entries(root/"captures"/t.VERSION))==captures,"missing/orphan capture")
    require(set(p.name for p in a.regular_entries(root/"publication-receipts"/t.VERSION))==receipts,"missing/orphan receipt")
    if staged_day is not None:
        require(len(records)==1 and len(receipts)==0,"staging must contain exactly new forecast")
    scored=set()
    evaluation_paths=set()
    for pp in a.regular_entries(root/"outcomes"/t.VERSION):
        r,_=canonical(pp)
        ident,h=r["forecast_id"],r["horizon_days"]
        require(sha(ident) and integer(h) and pp.name==f"{ident}-h{h:02}.json" and ident in records
                and (ident,h) not in scored,"unknown, duplicate or wrong outcome key")
        f,raw=records[ident]
        mh=r["outcome_manifest_sha256"]
        require(sha(mh),"invalid evaluation manifest hash")
        mp=root/"evaluation-captures"/t.VERSION/(mh+".json")
        m,mraw=canonical(mp)
        require(t.digest(mraw)==mh,"evaluation manifest mismatch")
        outcome_check(r,f,raw,m,now)
        # Recompute outcomes from a new, actual bounded capture only when supplied.
        if new_evaluation is not None and mh==new_evaluation[0]:
            b=t.load_bars(new_evaluation[1],mp,"evaluation",now)
            candidates=t.score(f,b,t.utc_time(r["scored_at_utc"]))
            require(any(v==r for v in candidates),"score differs from actual bounded OHLC")
        scored.add((ident,h))
        evaluation_paths.add(mp.name)
    require(set(p.name for p in a.regular_entries(root/"evaluation-captures"/t.VERSION))==evaluation_paths,
            "missing/orphan evaluation capture")
    if new_evaluation is not None:
        require(new_evaluation[0]+".json" in evaluation_paths,"new evaluation capture has no outcome")
    return {"forecasts":len(records),"verified_receipts":len(receipts),"outcomes":len(scored),
            "staged_day":staged_day,"actual_evaluation_recomputed":new_evaluation is not None}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--pins",type=Path,required=True)
    parser.add_argument("--staged-day")
    parser.add_argument("--current",type=Path)
    parser.add_argument("--evaluation-manifest-sha")
    parser.add_argument("--evaluation",type=Path)
    args=parser.parse_args()
    require(bool(args.staged_day)==bool(args.current),"stage requires day and captured current CSV")
    require(bool(args.evaluation_manifest_sha)==bool(args.evaluation),"evaluation requires digest and CSV")
    spec,tm=load_pins(args.pins)
    print(json.dumps(scan(args.root,spec,tm,t.utc_now(),args.staged_day,args.current,
                        (args.evaluation_manifest_sha,args.evaluation) if args.evaluation else None),sort_keys=True))


if __name__=="__main__":
    main()
