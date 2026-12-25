"""Small research reference: time-gated residual ridge with missing masks.

No data loading or model selection. Use only a physically pre-cutoff approved
export, with actual availability evidence supplied by caller. Returns
corrections, not probabilities; evaluate with bounded_scoring on matched dates.
"""
from __future__ import annotations
import numpy as np


def _ticks(x, shape, name):
    a=np.asarray(x)
    if a.shape!=shape or a.dtype.kind not in "iu":
        raise ValueError(f"{name} must be integer UTC ticks, one unit throughout")
    if a.dtype.kind=="u" and a.max(initial=0)>np.iinfo(np.int64).max:
        raise ValueError(f"{name} out of range")
    return a.astype(np.int64,copy=False)


def fit_corrections(features,y,baseline,origin_ticks,label_mature_ticks,
                    feature_available_ticks,baseline_available_ticks,candidates, *,
                    evaluation_indices, min_train=60, ridge=1., lookback_rows=None):
    """Fit residual y-p0 separately for each declared candidate.

    Input times: signed integer UTC ticks in a common unit; -1 is unavailable
    for feature/baseline times and label maturity. A historical indicator is
    used only when available at that historical origin; a label can train
    only once its actual maturity <= evaluation origin. This function does
    not establish rights/vintage or choose candidates/hyperparameters.
    """
    x=np.asarray(features,float);y=np.asarray(y,float);b=np.asarray(baseline,float)
    if x.ndim!=2 or len(x)==0 or not x.shape[1] or y.shape!=(len(x),) or b.shape!=y.shape:
        raise ValueError("invalid feature/label dimensions")
    n,k=x.shape
    if any(np.isinf(a).any() for a in (x,y,b)):
        raise ValueError("infinity is invalid")
    if not np.isin(y[~np.isnan(y)],(0,1)).all() or ((b[~np.isnan(b)]<0)|(b[~np.isnan(b)]>1)).any():
        raise ValueError("invalid target or baseline")
    o=_ticks(origin_ticks,(n,),"origin")
    mat=_ticks(label_mature_ticks,(n,),"maturity")
    fa=_ticks(feature_available_ticks,(n,k),"feature availability")
    ba=_ticks(baseline_available_ticks,(n,),"baseline availability")
    if (o<0).any() or (np.diff(o)<=0).any() or ((mat!=-1)&(mat<=o)).any():
        raise ValueError("chronology invalid")
    if (fa<-1).any() or (ba<-1).any() or (mat<-1).any():
        raise ValueError("unknown time must be -1")
    if not isinstance(min_train,int) or min_train<2 or not np.isfinite(ridge) or ridge<=0:
        raise ValueError("invalid prespecified ridge/min_train")
    if lookback_rows is not None and (not isinstance(lookback_rows,int) or lookback_rows<min_train):
        raise ValueError("invalid prespecified lookback")
    E=np.asarray(evaluation_indices)
    if E.ndim!=1 or not len(E) or E.dtype.kind not in "iu" or (E<0).any() or (E>=n).any():
        raise ValueError("invalid evaluation indices")
    E=E.astype(np.int64)
    if (np.diff(E)<=0).any():
        raise ValueError("evaluation indices must be unique and increasing")
    cs=[]
    for c in candidates:
        a=np.asarray(c)
        if a.ndim!=1 or len(a)==0 or a.dtype.kind not in "iu" or (a<0).any() or (a>=k).any() or len(set(a))!=len(a):
            raise ValueError("invalid candidate feature indices")
        cs.append(a)
    if not cs:raise ValueError("empty candidate set")
    known=np.isfinite(x)&(fa>=0)&(fa<=o[:,None])
    base_known=np.isfinite(b)&(ba>=0)&(ba<=o)
    label_known=np.isfinite(y)&(mat>=0)
    pred=np.full((len(cs),len(E)),np.nan)
    train_counts=np.zeros((len(cs),len(E)),int)
    status=np.full((len(cs),len(E)),"insufficient_mature_rows",dtype=object)
    for t,i in enumerate(E):
        start=max(0,int(i)-lookback_rows) if lookback_rows is not None else 0
        ix=np.arange(start,i)
        mature=label_known[ix]&base_known[ix]&(mat[ix]<=o[i])
        for j,c in enumerate(cs):
            if not base_known[i] or not known[i,c].all():
                status[j,t]="unavailable_input"
                continue
            eligible=mature & known[ix[:,None],c].all(axis=1)
            rows=ix[eligible]
            train_counts[j,t]=len(rows)
            if len(rows)<min_train:continue
            try:
                with np.errstate(over="raise",invalid="raise",divide="raise"):
                    u=x[rows[:,None],c]
                    mu=u.mean(0);sd=u.std(0)
                    sd=np.where(sd>1e-12,sd,1.)
                    z=(u-mu)/sd
                    residual=y[rows]-b[rows]
                    mean=residual.mean()
                    coef=np.linalg.solve(z.T@z+ridge*np.eye(len(c)),z.T@(residual-mean))
                    # Restrict standardized extrapolation; no threshold tuning.
                    now=np.clip((x[i,c]-mu)/sd,-5,5)
                    value=mean+now@coef
                    if not np.isfinite(value):
                        raise FloatingPointError("nonfinite fit")
            except (FloatingPointError,np.linalg.LinAlgError):
                status[j,t]="nonfinite_fit"
                continue
            pred[j,t]=value
            status[j,t]="ok"
    return {"corrections":pred,"training_rows":train_counts,"status":status,"evaluation_indices":E,"evaluation_baseline_available":base_known[E]}
