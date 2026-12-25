"""Binary probability scoring, row-level C and NumPy paths.

Do not use as a fitting or feature-selection method. Pass a declared evaluation
sample mask, already purged and ordered. NaN = missing; infinity is invalid.
"""
from __future__ import annotations
import ctypes
from pathlib import Path
import subprocess
import numpy as np

EPSILON = 1e-12
FIELDS = ("brier", "baseline_brier", "log_loss", "baseline_log_loss")


def prepare(y, baseline, corrections, *, sample_mask=None, policy="shared"):
    """Match dates for every candidate. Rows missing outcome/baseline are
    never scored. Shared mode intersects candidate coverage; fallback mode
    keeps the common eligible baseline sample and explicitly uses baseline
    for missing corrections (not missing outcomes).
    """
    y=np.ascontiguousarray(y,dtype=np.float64)
    b=np.ascontiguousarray(baseline,dtype=np.float64)
    d=np.ascontiguousarray(corrections,dtype=np.float64)
    if y.ndim!=1 or b.shape!=y.shape or d.ndim!=2 or d.shape[1]!=len(y) or not len(y) or not len(d):
        raise ValueError("expected y/baseline rows and candidate-major corrections")
    if any(np.isinf(x).any() for x in (y,b,d)):
        raise ValueError("infinity is invalid, not missing")
    if not np.isin(y[~np.isnan(y)],(0,1)).all():
        raise ValueError("outcome must be binary or missing")
    if ((b[~np.isnan(b)]<0)|(b[~np.isnan(b)]>1)).any():
        raise ValueError("baseline must be a probability")
    if sample_mask is None:
        requested=np.ones(len(y),bool)
    else:
        requested=np.asarray(sample_mask)
        if requested.shape!=y.shape or requested.dtype!=bool:
            raise ValueError("sample_mask must be boolean and row-aligned")
    base_valid=requested & np.isfinite(y) & np.isfinite(b)
    available=np.isfinite(d) & base_valid[None,:]
    if policy=="shared":
        selected=base_valid & available.all(axis=0)
    elif policy=="fallback":
        selected=base_valid
    else:
        raise ValueError("policy must be shared or fallback")
    return y,b,d,requested,base_valid,available,np.ascontiguousarray(selected,dtype=np.uint8)


def _eps(eps):
    if not np.isfinite(eps) or not 0<eps<.5 or 1.-eps>=1.:
        raise ValueError("epsilon must be representable, between 0 and 1/2")


def _finish(result,counts,requested,base,available,mask,policy):
    nbase=int(base.sum()); nscore=int(mask.sum())
    if not (counts[:,0]==nscore).all():
        raise RuntimeError("C/Python inconsistent matched sample")
    rows=[]
    for j in range(len(counts)):
        n,fall,lo,hi=map(int,counts[j])
        row={"candidate":j,"policy":policy,"requested_rows":int(requested.sum()),
             "eligible_baseline_rows":nbase,"missing_outcome_or_baseline":int(requested.sum())-nbase,
             "candidate_available_rows":int(available[j].sum()),
             "candidate_coverage":float(available[j].sum()/nbase) if nbase else None,
             "matched_rows":n,"excluded_by_common_mask":nbase-n,
             "fallback_rows":fall,"clipped_below":lo,"clipped_above":hi,
             "status":"ok" if n else "no_matched_rows"}
        row.update({k:float(v/n) if n else None for k,v in zip(FIELDS,result[j])})
        row["brier_gain"]=row["baseline_brier"]-row["brier"] if n else None
        row["log_gain"]=row["baseline_log_loss"]-row["log_loss"] if n else None
        rows.append(row)
    return rows,mask.astype(bool)


def score_numpy(y, baseline, corrections, *, sample_mask=None, policy="shared", eps=EPSILON):
    _eps(eps)
    y,b,d,requested,base,available,mask=prepare(y,baseline,corrections,sample_mask=sample_mask,policy=policy)
    use=mask.astype(bool)
    result=np.zeros((len(d),4),dtype=np.float64)
    counts=np.zeros((len(d),4),dtype=np.uint64)
    yy=y[use]; bb=b[use]
    if len(yy):
        brier_b=np.sum((bb-yy)**2)
        q=np.clip(bb,eps,1.-eps)
        log_b=np.sum(np.where(yy==1,-np.log(q),-np.log1p(-q)))
        for j in range(len(d)):
            dd=d[j,use]
            miss=np.isnan(dd)
            if policy!="fallback" and miss.any():
                raise RuntimeError("shared mask disagreement")
            raw=bb+np.where(miss,0.,dd)
            prob=np.clip(raw,0.,1.)
            logprob=np.clip(prob,eps,1.-eps)
            result[j]=[np.sum((prob-yy)**2),brier_b,np.sum(np.where(yy==1,-np.log(logprob),-np.log1p(-logprob))),log_b]
            counts[j]=[len(yy),miss.sum(),(raw<0).sum(),(raw>1).sum()]
    return _finish(result,counts,requested,base,available,mask,policy)


def compile_c(output):
    """Compile our source explicitly in a caller-supplied scratch directory."""
    output=Path(output)
    if output.exists():
        raise FileExistsError(output)
    src=Path(__file__).with_suffix(".c")
    subprocess.run(["cc","-O2","-std=c99","-Wall","-Wextra","-Werror","-fPIC","-shared",str(src),"-lm","-o",str(output)],check=True)
    return output


def score_c(y, baseline, corrections, *, library, sample_mask=None, policy="shared", eps=EPSILON):
    _eps(eps)
    y,b,d,requested,base,available,mask=prepare(y,baseline,corrections,sample_mask=sample_mask,policy=policy)
    result=np.zeros((len(d),4),dtype=np.float64)
    counts=np.zeros((len(d),4),dtype=np.uint64)
    fn=ctypes.CDLL(str(Path(library).resolve())).bounded_score
    doubles=np.ctypeslib.ndpointer(dtype=np.float64,flags="C_CONTIGUOUS")
    uints=np.ctypeslib.ndpointer(dtype=np.uint64,flags="C_CONTIGUOUS")
    masks=np.ctypeslib.ndpointer(dtype=np.uint8,flags="C_CONTIGUOUS")
    fn.argtypes=[ctypes.c_size_t,ctypes.c_size_t,doubles,doubles,doubles,masks,ctypes.c_int,ctypes.c_double,doubles,uints]
    fn.restype=ctypes.c_int
    code=fn(len(y),len(d),y,b,d,mask,policy=="fallback",eps,result,counts)
    if code:
        raise RuntimeError(f"bounded_score rejected inputs: {code}")
    return _finish(result,counts,requested,base,available,mask,policy)
