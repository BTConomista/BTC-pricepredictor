"""Finite-horizon, four-outcome BTC barrier-race benchmark; research only.

Reads only the separately approved cutoff-limited BTC/USD export. Does not
emit a live prediction. The exact race label differs from archived V6 proxy.
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import math
import sys
import numpy as np
import live_touch as LT
import forecast_integrity as FI

VERSION = "race4-v1.0"
CATEGORIES = ("upper_first", "lower_first", "ambiguous_order", "neither")
CENSORED = -1
PAIR_GRID = ((.05,.05),(.10,.10),(.20,.20),(.05,.10),(.10,.05),(.10,.20),(.20,.10))
HORIZONS = LT.HORIZONS
MAX_H = max(HORIZONS)
GAP = LT.GAP
PURGE = GAP + MAX_H
MIN_TRAIN = 365
RECENT = 730
PRIOR = .5
VALID_START = date(2019,1,1)
PINNED_TRAIN_SHA = "4b7841fdb89eacc9700e9f2ca2ed6f35c7a068f0151347de2e1ffb7a8c677b47"
PINNED_MANIFEST_SHA = "17048cffdf2552efc3b1559b5571ce8ab7c1bfec09b6e6f14d0c287ca5d5e74f"
PINNED_TOUCH_SHA = "17b5c7bb8e86f7e464024ebb591b28e45ed4dd71712deaa7ab2ba54e1775d2e7"
PROTOCOL_SHA = "f7be34e5ea534e029c7b8fcb0fbffe2b0491da1ab1dcf03fa5f4ef6e2a4dac7f"
MODELS = ("FREQ4", "RECENT730", "UNIFORM4")


def exact_race(high, low, lower, upper, *, horizon, complete_calendar=True):
    """Absolute thresholds; pass only post-gap chronological UTC daily bars.
    Incomplete or missing calendars are censored with no inferred ordering.
    A known earlier event can be observed on a trailing incomplete window.
    """
    if not isinstance(horizon, int) or horizon <= 0:
        raise ValueError("invalid horizon")
    if len(high) != len(low) or len(high) > horizon:
        raise ValueError("invalid path size")
    if not complete_calendar:
        return "censored", None
    return FI.exact_first_passage(high, low, lower, upper, complete=len(high)==horizon)


def labels_for_pair(ohlc, lower_frac, upper_frac, horizons=HORIZONS, gap=GAP):
    """One common origin grid, only fully observed maximum-horizon paths."""
    x = np.asarray(ohlc, float)
    if x.ndim != 2 or x.shape[1] != 4 or not (0 < lower_frac < 1 and upper_frac > 0):
        raise ValueError("invalid bars or pair")
    if not horizons or any(h <= 0 for h in horizons) or gap < 0:
        raise ValueError("invalid horizons or gap")
    if (not np.isfinite(x).all() or (x <= 0).any() or
        (x[:,2] > np.minimum(x[:,0], x[:,3])).any() or
        (x[:,1] < np.maximum(x[:,0], x[:,3])).any()):
        raise ValueError("bars unavailable or incoherent; no synthetic fill")
    max_h = max(horizons)
    n = len(x) - gap - max_h
    if n <= 0:
        raise ValueError("no complete windows")
    ref = x[:n,3]
    below, above = ref*(1-lower_frac), ref*(1+upper_frac)
    # First day on which either barrier is reached, irrespective of how much
    # farther the high or low moved. Day-level ambiguity is retained.
    day = np.zeros(n, np.int32)
    cat = np.full(n, 3, np.int8)
    for k in range(1,max_h+1):
        up = x[gap+k:gap+k+n,1] >= above
        down = x[gap+k:gap+k+n,2] <= below
        first = (day == 0) & (up | down)
        day[first] = k
        cat[first] = np.where(up[first] & down[first],2,np.where(up[first],0,1))
    out = np.stack([np.where((day>0)&(day<=h),cat,3) for h in horizons], axis=1)
    return out, day


def probabilities(labels, forecast_origins, purge=PURGE, recent=RECENT, min_train=MIN_TRAIN):
    """Train by integer origin index on outcomes known by origin i;
    j+gap+max_h <= i. All horizons use same training origin set.
    No overlapping future outcome enters a forecast.
    """
    y=np.asarray(labels)
    i=np.asarray(forecast_origins,dtype=int)
    if y.ndim!=2 or len(i)==0 or not np.isin(y,range(4)).all():
        raise ValueError("complete four-class labels required")
    if (i<0).any() or (i>=len(y)).any() or purge<=0 or recent<min_train:
        raise ValueError("invalid origins")
    # Python slicing is exclusive: last allowed j=i-purge.
    end=i-purge+1
    begin=np.maximum(0,end-recent)
    if (end<min_train).any() or ((end-begin)<min_train).any():
        raise ValueError("insufficient matured training examples")
    counts=np.concatenate([np.zeros((1,y.shape[1],4),np.int64),np.cumsum(np.eye(4,dtype=np.int64)[y],axis=0)])
    allc=counts[end]
    rc=counts[end]-counts[begin]
    if not ((allc.sum(axis=2)==end[:,None]).all() and (rc.sum(axis=2)==(end-begin)[:,None]).all()):
        raise AssertionError("inconsistent training measurement")
    def smooth(a):
        return (a+PRIOR)/(a.sum(axis=-1,keepdims=True)+4*PRIOR)
    return {"FREQ4":smooth(allc), "RECENT730":smooth(rc),
            "UNIFORM4":np.full(allc.shape,.25)}, end, begin


def statistics(p,y):
    p=np.asarray(p,float); y=np.asarray(y,dtype=int)
    if not len(y) or p.shape!=(len(y),4) or not np.isin(y,range(4)).all() or not (np.isfinite(p).all() and (p>0).all() and (p<1).all() and np.allclose(p.sum(axis=1),1)):
        raise ValueError("invalid probability/outcome")
    count=np.bincount(y,minlength=4)
    freq=count/len(y); avg=p.mean(axis=0)
    return {"n":int(len(y)), "observed_counts":dict(zip(CATEGORIES,map(int,count))),
            "brier":float(np.mean(np.sum((p-np.eye(4)[y])**2,axis=1))),
            "log_score":float(-np.log(p[np.arange(len(y)),y]).mean()),
            "calibration_gap":dict(zip(CATEGORIES,map(float,avg-freq))),
            "max_calibration_gap":float(np.abs(avg-freq).max())}


def support(pooled,disjoint):
    counts=list(disjoint["observed_counts"].values()); n=disjoint["n"]
    return bool(n>=20 and all(c>=3 and n-c>=3 for c in counts)
                and max(pooled["max_calibration_gap"],disjoint["max_calibration_gap"])<=.15)


def research(bars):
    i0=next(i for i,d in enumerate(bars.dates) if d>=VALID_START)
    result=[]
    for lo,hi in PAIR_GRID:
        y,days=labels_for_pair(bars.ohlc,lo,hi)
        i=np.arange(max(i0,PURGE+MIN_TRAIN-1),len(y))
        probs,end,begin=probabilities(y,i)
        for k,h in enumerate(HORIZONS):
            take=np.arange(0,len(i),h+GAP)
            actual=y[i,k]
            cell={"lower_relative":-lo, "upper_relative":hi,"horizon_days":h,
                  "first_reference_open_date":str(bars.dates[i[0]]),
                  "last_reference_open_date":str(bars.dates[i[-1]]),
                  "first_train_matured_origins":int(end[0]),"last_train_matured_origins":int(end[-1]),
                  "disjoint_stride_days":h+GAP,
                  "censored_in_evaluation":0,"models":{}}
            for m,p in probs.items():
                a=statistics(p[:,k],actual)
                b=statistics(p[take,k],actual[take])
                cell["models"][m]={"all":a,"disjoint":b,"minimum_support":support(a,b)}
            f=cell["models"]["FREQ4"]
            for m in MODELS:
                entry=cell["models"][m]
                entry["brier_difference_vs_freq4_all"]=entry["all"]["brier"]-f["all"]["brier"]
                entry["brier_difference_vs_freq4_disjoint"]=entry["disjoint"]["brier"]-f["disjoint"]["brier"]
            result.append(cell)
    return result


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--training",required=True,type=Path)
    parser.add_argument("--manifest",required=True,type=Path)
    parser.add_argument("--protocol",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    a=parser.parse_args()
    # Gate before raw data access: use only the previously verified input.
    if sha(a.manifest)!=PINNED_MANIFEST_SHA or sha(a.protocol)!=PROTOCOL_SHA or sha(Path(LT.__file__))!=PINNED_TOUCH_SHA:
        raise SystemExit("manifest/protocol/approved source loader differs")
    bars=LT.load_bars(a.training,a.manifest,"training")
    if bars.sha256!=PINNED_TRAIN_SHA or len(bars.dates)!=5226:
        raise SystemExit("training export differs")
    result={"version":VERSION,"status":"exploratory_historical_no_live_forecast_no_promotion",
            "computed_at_utc":LT.iso(LT.utc_now()),"protocol_sha256":PROTOCOL_SHA,
            "code_sha256":sha(__file__),"source_loader_sha256":PINNED_TOUCH_SHA,
            "training_sha256":bars.sha256,"training_manifest_sha256":PINNED_MANIFEST_SHA,
            "first_open_date":str(bars.dates[0]),"last_open_date":str(bars.dates[-1]),
            "attribution":bars.manifest["attribution"],"source_capture":bars.manifest["captured_at_utc"],
            "gap_days":GAP,"purge_days":PURGE,"categories":list(CATEGORIES),
            "cells":research(bars)}
    LT.immutable_write(a.output,result)
    print(f"{len(result['cells'])} cells; no live forecasts")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
