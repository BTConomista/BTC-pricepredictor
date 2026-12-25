import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/v6"))
import bounded_walkforward as W
import bounded_scoring as B


def fixture(seed=0):
    r=np.random.default_rng(seed);n=300
    o=np.arange(n)*24
    x=r.normal(size=(n,3))
    y=(x[:,0]+r.normal(0,.5,n)>0).astype(float)
    b=np.full(n,.5)
    fa=np.broadcast_to(o[:,None],x.shape).copy()
    ba=o.copy();m=o+7*24
    return x,y,b,o,m,fa,ba

def test_independent_candidate_maturity_and_availability():
    x,y,b,o,m,fa,ba=fixture()
    ev=[200,220,240]
    a=W.fit_corrections(x,y,b,o,m,fa,ba,[[0],[0,1]],evaluation_indices=ev)
    assert a["training_rows"][0,0]==194 # j=0..193, maturity at 200
    # Change an immature target; no change at origin 200, but can change 220.
    y[194:201]=1-y[194:201]
    c=W.fit_corrections(x,y,b,o,m,fa,ba,[[0],[0,1]],evaluation_indices=ev)
    np.testing.assert_array_equal(a["corrections"][:,0],c["corrections"][:,0])
    # Historic feature released after its origin stays unavailable for training.
    fa[10,1]=o[10]+1
    d=W.fit_corrections(x,y,b,o,m,fa,ba,[[0],[0,1]],evaluation_indices=ev)
    assert d["training_rows"][0,0]==194 and d["training_rows"][1,0]==193

def test_absent_values_are_not_zero():
    x,y,b,o,m,fa,ba=fixture()
    x[200,1]=np.nan
    x[4,0]=np.nan
    fa[220,0]=o[220]+1
    ba[240]=o[240]+1
    a=W.fit_corrections(x,y,b,o,m,fa,ba,[[0],[0,1],[2]],evaluation_indices=[200,220,240])
    assert np.isnan(a["corrections"][1,0]) and a["status"][1,0]=="unavailable_input"
    assert a["training_rows"][0,0]==193
    assert np.isnan(a["corrections"][:2,1]).all() and np.isfinite(a["corrections"][2,1])
    assert np.isnan(a["corrections"][:,2]).all()
    # Do not score baseline if unavailable at evaluation time.
    rows,mask=B.score_numpy(y[[200,220,240]],b[[200,220,240]],a["corrections"],policy="fallback",sample_mask=a["evaluation_baseline_available"])
    assert mask.tolist()==[True,True,False] and all(r["matched_rows"]==2 for r in rows)

def test_future_features_and_scaling_unchanged():
    x,y,b,o,m,fa,ba=fixture()
    a=W.fit_corrections(x,y,b,o,m,fa,ba,[[0,1]],evaluation_indices=[200])
    x[201:]=1e6;b[201:]=.99;y[201:]=0
    z=W.fit_corrections(x,y,b,o,m,fa,ba,[[0,1]],evaluation_indices=[200])
    np.testing.assert_array_equal(a["corrections"],z["corrections"])

def test_residual_fit_recovers_synthetic_signal_not_real_market():
    x,y,b,o,m,fa,ba=fixture(3)
    ev=np.arange(100,300)
    out=W.fit_corrections(x,y,b,o,m,fa,ba,[[0],[1]],evaluation_indices=ev)
    rows,_=B.score_numpy(y[ev],b[ev],out["corrections"])
    assert rows[0]["brier_gain"]>0.08 and rows[0]["brier"]<rows[1]["brier"]
    assert rows[0]["matched_rows"]==len(ev)

def test_bad_chronology_rejected():
    x,y,b,o,m,fa,ba=fixture()
    m[0]=o[0]
    with pytest.raises(ValueError): W.fit_corrections(x,y,b,o,m,fa,ba,[[0]],evaluation_indices=[200])
    m[0]=o[0]+7*24
    with pytest.raises(ValueError): W.fit_corrections(x,y,b,o,m,fa,ba,[[0]],evaluation_indices=np.array([220,200],dtype=np.uint64))


def test_finite_input_overflow_is_abstention():
    x,y,b,o,m,fa,ba=fixture()
    x[:150,0]=1e308
    a=W.fit_corrections(x,y,b,o,m,fa,ba,[[0]],evaluation_indices=[200])
    assert np.isnan(a["corrections"][0,0]) and a["status"][0,0]=="nonfinite_fit"
