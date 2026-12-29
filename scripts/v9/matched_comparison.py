"""Pure offline paired forecast scoring; no data loaders or live model."""
import numpy as np


def valid_probability(p):
    p = np.asarray(p, dtype=float)
    return np.isfinite(p) & (p >= 0) & (p <= 1)


def realized_return(close, horizon):
    c = np.asarray(close, dtype=float)
    if c.ndim != 1 or not isinstance(horizon, (int, np.integer)) or not 1 <= horizon < len(c):
        raise ValueError("invalid horizon or close shape")
    a, b = c[:-horizon], c[horizon:]
    ok = np.isfinite(a) & np.isfinite(b) & (a > 0) & (b > 0)
    out = np.full(a.shape, np.nan)
    with np.errstate(over="ignore", invalid="ignore"):
        out[ok] = b[ok] / a[ok] - 1
    out[~np.isfinite(out)] = np.nan
    return out


def binary_up(r):
    r = np.asarray(r, dtype=float)
    return np.where(np.isfinite(r), (r > 0).astype(float), np.nan)


def paired_losses(p0, p1, y, baseline=None, second_baseline=None):
    """Brier on identical target support. Baselines must match for twins.

    Reject invalid probabilities as unavailable (not clip). If called with a
    baseline, both model comparisons use exactly the same eligible rows.
    """
    a, b, y = map(lambda z: np.asarray(z, dtype=float), (p0, p1, y))
    if a.shape != b.shape or a.shape != y.shape:
        raise ValueError("mismatched target/support shape")
    ok = valid_probability(a) & valid_probability(b) & np.isin(y, (0., 1.))
    z = None
    if baseline is not None:
        z = np.asarray(baseline, dtype=float)
        if z.shape != a.shape:
            raise ValueError("baseline shape")
        ok &= valid_probability(z)
    if second_baseline is not None:
        w = np.asarray(second_baseline, dtype=float)
        if z is None or w.shape != a.shape:
            raise ValueError("second baseline without matching first")
        ok &= valid_probability(w)
        if not np.allclose(z[ok], w[ok], rtol=0, atol=1e-7):
            raise ValueError("twins do not share the same baseline")
    p, q = np.full(a.shape,np.nan), np.full(a.shape,np.nan)
    p[ok],q[ok]=(a[ok]-y[ok])**2,(b[ok]-y[ok])**2
    if z is None:
        return p,q
    r=np.full(a.shape,np.nan);r[ok]=(z[ok]-y[ok])**2
    return p,q,r


def finite_mean(x, axis=None):
    a=np.asarray(x,float);ok=np.isfinite(a)
    n=ok.sum(axis=axis);s=np.where(ok,a,0).sum(axis=axis)
    return np.divide(s,n,out=np.full(np.shape(s),np.nan,dtype=float),where=n>0)


def full_weeks(x):
    """Keep the original calendar positions; incomplete weeks are missing."""
    a=np.asarray(x,float)
    if a.ndim!=1: raise ValueError("one calendar series required")
    a=a[:len(a)//7*7].reshape(-1,7)
    return np.where(np.isfinite(a).all(axis=1),finite_mean(a,axis=1),np.nan)


def block_interval(weeks, draws=2000, block=13, seed=20261229):
    """Descriptive circular-block bootstrap, retaining missing weeks.
    No interval unless >=2 full disjoint blocks and >=2 block lengths of data.
    Does not prove independent observations or adjust model selection.
    """
    w=np.asarray(weeks,float)
    if w.ndim!=1 or block<1 or draws<1: raise ValueError("invalid block input")
    n,len_valid=len(w),np.isfinite(w).sum()
    mean=float(finite_mean(w))
    # Greedy nonoverlapping blocks of consecutive observed calendar weeks.
    runs=0;i=0
    while i+block<=n:
        if np.isfinite(w[i:i+block]).all(): runs+=1;i+=block
        else: i+=1
    if n<2*block or len_valid<2*block or runs<2:
        return mean,np.nan,np.nan
    g=np.random.default_rng(seed)
    ix=(g.integers(0,n,(draws,-(-n//block)))[:,:,None]+np.arange(block)).reshape(draws,-1)[:,:n]%n
    values=finite_mean(w[ix],axis=1);values=values[np.isfinite(values)]
    if len(values)<max(1,int(.95*draws)): return mean,np.nan,np.nan
    return mean,*(float(v) for v in np.quantile(values,[.025,.975]))
