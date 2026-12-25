import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/v6"))
import null_pilot as P


def test_reproducibility_and_endogenous_recomputation():
    a,e,s,v=P.simulate(np.random.SeedSequence(11),700)
    aa,ee,ss,vv=P.simulate(np.random.SeedSequence(11),700)
    np.testing.assert_array_equal(a,aa); np.testing.assert_array_equal(e,ee)
    np.testing.assert_array_equal(s,ss); np.testing.assert_array_equal(v,vv)
    b,f,*_=P.simulate(np.random.SeedSequence(12),700)
    assert not np.array_equal(a,b) and not np.array_equal(e,f)
    x=P.features(a,e); z=P.features(b,f)
    assert not np.array_equal(x[30:,:6],z[30:,:6])
    assert np.isfinite(x[30:]).all()
    assert (a[:,1]>=a[:,[0,3]].max(1)).all() and (a[:,2]<=a[:,[0,3]].min(1)).all()

def test_future_features_do_not_change_past_and_external_stream_independent():
    a,e,*_=P.simulate(np.random.SeedSequence(42),700)
    x=P.features(a,e)
    a[400:]+=200; e[400:]+=100
    z=P.features(a,e)
    np.testing.assert_array_equal(x[:400],z[:400])
    # Endogenous features cannot depend on the independent external history.
    z=P.features(a,np.zeros_like(e))
    np.testing.assert_array_equal(x[:400,:6],z[:400,:6])

def test_gap_and_targets():
    # log paths: gap at index1 touches both, not counted; day2 hits down only
    a=np.zeros((5,4));a[1]=[0,.2,-.2,0];a[2]=[0,0,-.2,-.1]
    y=P.targets(a,1)
    assert y[0].tolist()==[0.,1.,0.]
    assert np.isnan(y[-2:]).all()
    assert P.targets(a,2)[0,1]==1.

def test_batched_ridge_matches_scalar():
    g=np.random.default_rng(42);x=g.normal(size=(400,10));z=g.normal(size=(30,10));y=g.integers(0,2,400)
    subsets=((0,),(1,3),P.PRICE,(0,1,2,3,4,5,7,8))
    a=P.candidate_predictions(x,z,y,subsets)
    for j,c in enumerate(subsets):
        u=x[:,c];m=u.mean(0);s=u.std(0);u=(u-m)/s
        b=np.linalg.solve(u.T@u+P.RIDGE*np.eye(len(c)),u.T@(y-y.mean()))
        np.testing.assert_allclose(a[j],y.mean()+np.clip((z[:,c]-m)/s,-5,5)@b,atol=1e-12)

def test_maturity_and_no_future_feature_effect_to_first_block():
    a,e,*_=P.simulate(np.random.SeedSequence(12),1000);x=P.features(a,e)
    y=P.targets(a,7)[:,0]
    subset=((0,),(6,))
    z,_=P.evaluate_cell(x,y,7,subset,start=800,last=859)
    # First block refit may not see labels with j+8>800; alter only those
    # outside the prediction evaluation targets (j 793..799) and later features.
    y[793:800]=1-y[793:800];x[860:]+=5000
    t,_=P.evaluate_cell(x,y,7,subset,start=800,last=859)
    np.testing.assert_array_equal(z,t)

def test_family_max_controls_joint_selection_and_ties():
    cal=np.array([[0,1],[1,0],[.5,.5],[1,1.]])
    test=np.array([[.9,.9],[1.1,.2],[0.,0.]])
    r=P.family(cal,test)
    assert r["pseudo_real_corrected_p"]==[.8,.2,1.]
    assert r["pseudo_real_min_marginal_p"][0]==.6
    assert r["false_alarm_rates"][0]["family_corrected_false_alarms"]==0

def test_full_bounded_grid_exactly_once():
    d,t=P.world(np.random.SeedSequence(9),n=1000,start=800)
    assert d.shape==(165,) and t.shape==(60,)
    assert np.isfinite(d).all() and np.isfinite(t).all()

def test_bad_world_fails_closed():
    rng=np.random.default_rng(5);x=rng.normal(size=(1000,10));y=rng.integers(0,2,1000).astype(float)
    x[810,0]=np.nan
    with pytest.raises(ValueError): P.evaluate_cell(x,y,7,((0,),),start=800,last=859)
