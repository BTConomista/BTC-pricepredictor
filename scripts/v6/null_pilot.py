"""NULL-PILOT-v1: complete bounded synthetic search, independent null worlds.
No market data loading and no live issue.
"""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import hashlib
import itertools
import json
from pathlib import Path
import numpy as np
import bounded_scoring as B

VERSION="null-pilot-v1"
PROTOCOL_SHA="92eede8e7eb62d1968fdc55026aecdb58ec542106fa1f8c67b91918a46159343"
SEED=20261225
N=1600
CAL=199
TEST=100
HORIZONS=(1,7,30)
GAP=1
START=800
WARM=30
BLOCK=60
RIDGE=100.
MIN_TRAIN=365
PHI=(.8,.97,.4,-.5)
PRICE_NAMES=("return1","return7","return30","rms7","rms30","drawdown30")
EXT_NAMES=("external_ar80","external_ar97","external_ar40","external_ar_m50")
NAMES=PRICE_NAMES+EXT_NAMES
PRICE=tuple(range(6))
DIRECTION=tuple(c for q in (1,2) for c in itertools.combinations(range(10),q))
TOUCH=tuple(PRICE+c for q in (1,2) for c in itertools.combinations(range(6,10),q))


def simulate(seedseq,n=N):
    price_rng, ext_rng=[np.random.default_rng(s) for s in seedseq.spawn(2)]
    rstate=price_rng.random(n)
    innov=price_rng.standard_t(5,(n,8))*np.sqrt(3/5)/np.sqrt(8)
    states=np.zeros(n,dtype=int); var=np.empty(n); sub=np.empty((n,8)); prev=.025**2; ret=0.;state=0
    for i in range(n):
        stay=.97 if state==0 else .93
        if rstate[i]>=stay:state=1-state
        v=np.clip(.70*prev+.15*ret**2+.15*(.025 if state==0 else .06)**2,.005**2,.20**2)
        sub[i]=np.sqrt(v)*innov[i]
        ret=float(sub[i].sum());prev=v
        states[i]=state;var[i]=v
    rr=sub.sum(axis=1)
    close=np.log(100)+np.cumsum(rr)
    opening=np.r_[np.log(100),close[:-1]]
    intra=opening[:,None]+np.cumsum(sub,axis=1)
    high=np.maximum(np.maximum(opening,close),intra.max(1));low=np.minimum(np.minimum(opening,close),intra.min(1))
    ohlc=np.c_[opening,high,low,close]
    innovations=ext_rng.normal(size=(n,len(PHI)))
    ext=np.empty_like(innovations);prev_ext=np.zeros(len(PHI));phi=np.array(PHI)
    for i in range(n):
        prev_ext=phi*prev_ext+innovations[i]
        ext[i]=prev_ext
    return ohlc,ext,states,var


def features(ohlc,ext):
    x=np.asarray(ohlc,float); e=np.asarray(ext,float)
    if x.ndim!=2 or x.shape[1]!=4 or e.shape!=(len(x),4) or len(x)<=WARM or not np.isfinite(x).all():
        raise ValueError("invalid synthetic history")
    close=x[:,3]; r=close-x[:,0]
    f=np.full((len(x),10),np.nan)
    f[:,0]=r
    for col,h in ((1,7),(2,30)):
        f[h:,col]=close[h:]-close[:-h]
    for col,h in ((3,7),(4,30)):
        f[h-1:,col]=np.sqrt(np.mean(np.lib.stride_tricks.sliding_window_view(r*r,h),axis=1))
    f[29:,5]=close[29:]-np.lib.stride_tricks.sliding_window_view(close,30).max(1)
    f[:,6:]=e
    return f


def targets(ohlc,h):
    """Complete windows only. Direction relative to close after gap; touches
    relative to known origin close, only bars after gap."""
    x=np.asarray(ohlc,float); n=len(x); m=n-GAP-h
    if m<=0:raise ValueError("no complete windows")
    y=np.full((n,3),np.nan)
    y[:m,0]=(x[GAP+h:,3]>x[GAP:n-h,3]).astype(float)
    up=np.lib.stride_tricks.sliding_window_view(x[:,1],h).max(1)[GAP+1:GAP+1+m]
    down=np.lib.stride_tricks.sliding_window_view(x[:,2],h).min(1)[GAP+1:GAP+1+m]
    ref=x[:m,3]
    y[:m,1]=down-ref<=np.log(.9)
    y[:m,2]=up-ref>=np.log(1.1)
    return y


def candidate_predictions(train,test,y,subsets,ridge=RIDGE):
    """Ridge on common complete rows, unpenalized intercept, train-only scaling.
    Vectorized group-by-size fitting, equivalent to independent scalar fit."""
    a=np.asarray(train,float); z=np.asarray(test,float); t=np.asarray(y,float)
    if a.ndim!=2 or z.ndim!=2 or a.shape[1]!=z.shape[1] or t.shape!=(len(a),) or len(a)<MIN_TRAIN or not all(np.isfinite(v).all() for v in (a,z,t)):
        raise ValueError("invalid common fit")
    if not np.isin(t,[0,1]).all(): raise ValueError("target must be binary")
    mean=a.mean(0); sd=a.std(0);sd=np.where(sd>1e-12,sd,1.)
    a=(a-mean)/sd; z=np.clip((z-mean)/sd,-5,5)
    ymean=t.mean();gram=a.T@a; cross=a.T@(t-ymean)
    out=np.empty((len(subsets),len(z)))
    for k in sorted({len(s) for s in subsets}):
        rows=[i for i,s in enumerate(subsets) if len(s)==k]
        s=np.asarray([subsets[i] for i in rows],dtype=int)
        g=gram[s[:,:,None],s[:,None,:]]+ridge*np.eye(k)[None,:,:]
        beta=np.linalg.solve(g,cross[s][...,None]).squeeze(-1)
        out[rows]=(np.einsum("tjk,jk->jt",z[:,s],beta)+ymean)
    if not np.isfinite(out).all():raise ValueError("nonfinite predictions")
    return out


def evaluate_cell(x,y,h,subsets,baseline_features=None,start=START,last=None):
    if last is None:last=len(x)-GAP-max(HORIZONS)-1
    if last<start:raise ValueError("empty evaluation")
    if last+GAP+h>=len(x):raise ValueError("incomplete evaluation horizon")
    pred=np.full((len(subsets),last-start+1),np.nan)
    base=np.full(last-start+1,np.nan)
    counts=[]
    known=np.isfinite(x).all(1)
    for i in range(start,last+1,BLOCK):
        f=min(i+BLOCK,last+1)
        # label j known only after close j+gap+h, so j<=i-gap-h.
        stop=i-GAP-h+1
        rows=np.arange(WARM,stop)
        mask=known[rows]&np.isfinite(y[rows])
        rows=rows[mask]
        if len(rows)<MIN_TRAIN or not known[i:f].all():
            raise ValueError("synthetic run incomplete; no seed substitution")
        fits=subsets if baseline_features is None else (baseline_features,*subsets)
        p=candidate_predictions(x[rows],x[i:f],y[rows],fits)
        sl=slice(i-start,f-start)
        if baseline_features is None:
            base[sl]=.5;pred[:,sl]=p
        else:
            base[sl]=np.clip(p[0],0.,1.);pred[:,sl]=p[1:]
        counts.append(len(rows))
    # Scores are of the actual bounded prediction vs the same matched baseline.
    yy=y[start:last+1]
    result,mask=B.score_numpy(yy,base,pred-base[None,:],policy="shared")
    if not mask.all():raise ValueError("unexpected incomplete simulated evaluation")
    return np.array([r["brier_gain"] for r in result]),(int(min(counts)),int(max(counts)))


def world(seedseq,n=N,start=START):
    ohlc,ext,_,_=simulate(seedseq,n)
    x=features(ohlc,ext)
    last=n-GAP-max(HORIZONS)-1
    d=[];t=[]
    for h in HORIZONS:
        y=targets(ohlc,h)
        a,_=evaluate_cell(x,y[:,0],h,DIRECTION,start=start,last=last); d.extend(a)
        for k in (1,2):
            a,_=evaluate_cell(x,y[:,k],h,TOUCH,baseline_features=PRICE,start=start,last=last)
            t.extend(a)
    return np.asarray(d),np.asarray(t)


def wilson(k,n):
    p=k/n;z=1.959963984540054;q=1+z*z/n
    ctr=(p+z*z/(2*n))/q
    radius=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/q
    return [float(max(0.,ctr-radius)),float(min(1.,ctr+radius))]


def family(cal,test):
    if cal.ndim!=2 or test.ndim!=2 or cal.shape[1]!=test.shape[1] or not(np.isfinite(cal).all() and np.isfinite(test).all()):
        raise ValueError("invalid family arrays")
    c=cal.max(1);t=test.max(1)
    p=(1+(c[:,None]>=t).sum(0))/(len(cal)+1)
    marginal=(1+(cal[:,None,:]>=test[None,:,:]).sum(0))/(len(cal)+1)
    rows=[]
    for alpha in (.05,.01):
        count=int((p<=alpha).sum()); naive=int((marginal<=alpha).any(1).sum())
        rows.append({"alpha":alpha,"worlds":len(test),"family_corrected_false_alarms":count,
                     "fraction":count/len(test),"wilson95_conditional":wilson(count,len(test)),
                     "uncorrected_any_false_alarms":naive,"uncorrected_fraction":naive/len(test)})
    return {"cells":cal.shape[1],"calibration_worlds":len(cal),"pseudo_real_worlds":len(test),
            "calibration_maxima":c.tolist(),"pseudo_real_maxima":t.tolist(),
            "pseudo_real_corrected_p":p.tolist(),"pseudo_real_min_marginal_p":marginal.min(1).tolist(),
            "false_alarm_rates":rows}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    q=argparse.ArgumentParser(description=__doc__)
    q.add_argument("--protocol",type=Path,required=True)
    q.add_argument("--output",type=Path,required=True)
    a=q.parse_args()
    if sha(a.protocol)!=PROTOCOL_SHA:raise SystemExit("protocol hash differs")
    if a.output.exists():raise SystemExit("immutable output exists")
    seeds=np.random.SeedSequence(SEED).spawn(CAL+TEST)
    D=[];T=[]
    for i,seed in enumerate(seeds):
        d,t=world(seed);D.append(d);T.append(t)
        if (i+1)%25==0:print(f"{i+1} worlds complete",flush=True)
    D=np.array(D);T=np.array(T);Z=np.c_[D,T]
    res={"version":VERSION,"status":"synthetic_only_bounded_search_not_full_v6_no_promotion",
         "computed_at_utc":datetime.now(timezone.utc).isoformat(),
         "protocol_sha256":PROTOCOL_SHA,"code_sha256":sha(__file__),
         "scorer_sha256":sha(B.__file__),"seed":SEED,"n_days":N,
         "evaluation_origins_per_cell":N-GAP-max(HORIZONS)-START,"horizons":HORIZONS,
         "gap":GAP,"ridge":RIDGE,"refit_days":BLOCK,
         "direction_candidate_subsets":DIRECTION,"touch_candidate_subsets":TOUCH,"feature_names":NAMES,
         "direction":family(D[:CAL],D[CAL:]),"touch_external":family(T[:CAL],T[CAL:]),
         "joint":family(Z[:CAL],Z[CAL:])}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open("x") as f:json.dump(res,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")
    print("SYNTHETIC ONLY; full bounded grid",Z.shape,flush=True)

if __name__=="__main__":main()
