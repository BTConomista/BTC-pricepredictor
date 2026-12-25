import math
import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/v6"))
import bounded_scoring as B

@pytest.fixture(scope="module")
def lib(tmp_path_factory):
    return B.compile_c(tmp_path_factory.mktemp("bounded")/"bounded.so")

def scalar(y,p,d,mask,eps,policy):
    # Independent reference, no vectorized implementation or C reused.
    p1=[]; p0=[]; a=[]; clipped=[0,0]; fall=0
    for yy,bb,dd,ok in zip(y,p,d,mask):
        if not ok:continue
        if math.isnan(dd):
            assert policy=="fallback";dd=0;fall+=1
        raw=bb+dd
        clipped[0]+=raw<0;clipped[1]+=raw>1
        p1.append(min(1,max(0,raw)));p0.append(bb);a.append(yy)
    n=len(a)
    if not n:return None
    def loss(ps):
        return (sum((x-t)**2 for x,t in zip(ps,a))/n,
                sum(-math.log(max(eps,min(1-eps,x))) if t==1 else -math.log1p(-max(eps,min(1-eps,x))) for x,t in zip(ps,a))/n)
    return loss(p1),loss(p0),clipped,fall

@pytest.mark.parametrize("policy",["shared","fallback"])
def test_c_numpy_scalar_random_adversarial(lib,policy):
    rng=np.random.default_rng(42)
    for _ in range(50):
        n=203;m=11
        y=rng.integers(0,2,n).astype(float);p=rng.uniform(0,1,n);d=rng.normal(0,1.5,(m,n))
        y[::17]=np.nan;p[::19]=np.nan;p[3]=0.;p[5]=1.;d[0,6]=5.;d[1,8]=-5.
        d[rng.random(d.shape)<.04]=np.nan
        req=rng.random(n)>.15
        a,ma=B.score_numpy(y,p,d,policy=policy,sample_mask=req)
        c,mc=B.score_c(y,p,d,policy=policy,sample_mask=req,library=lib)
        valid=req&np.isfinite(y)&np.isfinite(p)
        expect=valid&np.isfinite(d).all(0) if policy=="shared" else valid
        np.testing.assert_array_equal(ma,expect); np.testing.assert_array_equal(mc,expect)
        for j,(aa,cc) in enumerate(zip(a,c)):
            s=scalar(y,p,d[j],expect,B.EPSILON,policy)
            for k in aa:
                if isinstance(aa[k],float):
                    assert cc[k]==pytest.approx(aa[k],rel=1e-12,abs=1e-12)
                else: assert cc[k]==aa[k]
            assert aa["brier"]==pytest.approx(s[0][0])
            assert aa["log_loss"]==pytest.approx(s[0][1])
            assert aa["baseline_brier"]==pytest.approx(s[1][0])
            assert aa["baseline_log_loss"]==pytest.approx(s[1][1])
            assert [aa["clipped_below"],aa["clipped_above"]]==s[2]
            assert aa["fallback_rows"]==s[3]
            assert aa["matched_rows"]==int(expect.sum())


def test_overflowed_predictions_are_physical_probabilities(lib):
    # The legacy residual formula treats p=.9+.5 as 1.4 and scores .16 penalty.
    a,m=B.score_c([1,0],[.9,.1],[[.5,-.5]],library=lib)
    assert a[0]["brier"]==0 and a[0]["baseline_brier"]==pytest.approx(.01)
    assert a[0]["clipped_below"]==1 and a[0]["clipped_above"]==1
    assert a[0]["log_loss"]>0 and a[0]["log_loss"]<1e-10
    assert m.tolist()==[True,True]

def test_no_missing_as_zero_and_all_abstain(lib):
    y=[1,np.nan,0,1];p=[.5,.4,np.nan,.3];d=[[np.nan,.5,.5,np.nan],[0.,0.,0.,0.]]
    a,mask=B.score_c(y,p,d,library=lib)
    assert not mask.any() and all(x["brier"] is None for x in a)
    f,mask=B.score_c(y,p,d,library=lib,policy="fallback")
    assert mask.tolist()==[True,False,False,True]
    assert f[0]["matched_rows"]==2 and f[0]["fallback_rows"]==2 and f[0]["candidate_coverage"]==0
    assert f[0]["brier_gain"]==0 and f[0]["log_gain"]==0
    assert f[0]["missing_outcome_or_baseline"]==2

@pytest.mark.parametrize("y,b,d",[
    ([2],[.5],[[0]]),([1],[1.5],[[0]]),([1],[.5],[[np.inf]]),([np.inf],[.5],[[0]]),
])
def test_bad_finite_inputs_fail_closed(y,b,d,lib):
    with pytest.raises(ValueError):B.score_c(y,b,d,library=lib)

def test_fixed_mask_and_fallback_batch_equivalence(lib):
    rng=np.random.default_rng(12)
    y=rng.integers(0,2,100);p=rng.random(100);d=rng.normal(0,1,(4,100));d[0,0]=np.nan;d[3,5]=np.nan
    common=np.isfinite(d).all(0)
    a,mask=B.score_c(y,p,d,library=lib,sample_mask=common)
    b,m1=B.score_c(y,p,d[:2],library=lib,sample_mask=common)
    c,m2=B.score_c(y,p,d[2:],library=lib,sample_mask=common)
    np.testing.assert_array_equal(mask,m1);np.testing.assert_array_equal(mask,m2)
    for left,right in zip(a,b+c):
        for key in ("brier","baseline_brier","log_loss","baseline_log_loss","matched_rows"):
            assert left[key]==right[key]
    # fallback policy uses same full baseline sample regardless of batch
    u,mu=B.score_c(y,p,d,policy="fallback",library=lib)
    v,mv=B.score_c(y,p,d[:1],policy="fallback",library=lib)
    np.testing.assert_array_equal(mu,mv); assert u[0]==v[0]
