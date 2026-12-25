import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import race_baseline as R


def test_exact_categories_and_censoring():
    assert R.exact_race([105,111],[96,90],95,105,horizon=2)==("upper_first",1)
    assert R.exact_race([104,110],[95,90],95,105,horizon=2)==("lower_first",1)
    assert R.exact_race([105,101],[95,99],95,105,horizon=2)==("ambiguous_order",1)
    assert R.exact_race([104,103],[96,97],95,105,horizon=2)==("neither",None)
    assert R.exact_race([104],[96],95,105,horizon=2)==("censored",None)
    assert R.exact_race([106],[96],95,105,horizon=2)==("upper_first",1)
    assert R.exact_race([np.nan,106],[96,94],95,105,horizon=2)==("censored",None)
    assert R.exact_race([106],[96],95,105,horizon=2,complete_calendar=False)==("censored",None)


def test_gap_excluded_exact_relative_and_time_order():
    # Entire gap bar hits both, yet only first future day's lower touch counts.
    b=np.tile([100.,104.,96.,100.],(6,1))
    b[1]=[100,110,90,100]
    b[2]=[100,104,95,100]
    b[3]=[100,105,95,100]
    y,day=R.labels_for_pair(b,.05,.05,horizons=(1,2,3))
    assert y[0].tolist()==[1,1,1] and day[0]==1
    assert y[1].tolist()==[2,2,2]
    assert len(y)==2


def test_later_touch_and_no_touch():
    b=np.tile([100.,104.,96.,100.],(7,1))
    b[3]=[100,105,96,100]
    y,_=R.labels_for_pair(b,.05,.05,horizons=(1,2,3))
    assert y[0].tolist()==[3,0,0]
    assert y[2].tolist()==[3,3,3]


def test_incomplete_or_bad_bars_fail_closed():
    b=np.tile([100.,104.,96.,100.],(3,1))
    with pytest.raises(ValueError): R.labels_for_pair(b,.05,.05,horizons=(2,3))
    b=np.tile([100.,104.,96.,100.],(5,1)); b[2,1]=np.nan
    with pytest.raises(ValueError): R.labels_for_pair(b,.05,.05,horizons=(1,2))


def test_training_purge_and_future_independence():
    g=np.random.default_rng(42)
    y=g.integers(0,4,(1200,7))
    i=np.array([800,900])
    p,end,begin=R.probabilities(y,i)
    assert end.tolist()==[710,810]
    expected=(np.bincount(y[:710,0],minlength=4)+.5)/(710+2)
    np.testing.assert_allclose(p["FREQ4"][0,0],expected)
    y[710:]=3  # labels not yet mature at i=800 cannot affect that forecast
    q,*_=R.probabilities(y,i)
    for m in R.MODELS:
        np.testing.assert_array_equal(p[m][0],q[m][0])
        assert np.allclose(q[m].sum(axis=-1),1)


def test_probability_mass_monotonic_across_horizons():
    g=np.random.default_rng(11); c=100*np.exp(np.cumsum(g.normal(0,.03,1600)))
    b=np.c_[c,c*1.03,c*.97,c]
    y,_=R.labels_for_pair(b,.05,.10)
    p,*_=R.probabilities(y,np.array([600,800,1000]))
    for m in ("FREQ4","RECENT730"):
        assert (np.diff(p[m][:,:,:3],axis=1)>=-1e-12).all()
        assert (np.diff(p[m][:,:,3],axis=1)<=1e-12).all()


def test_proper_scores_and_support():
    y=np.array([0,1,2,3]*10)
    p=np.full((40,4),.25)
    s=R.statistics(p,y)
    assert s["brier"]==pytest.approx(.75)
    assert s["log_score"]==pytest.approx(np.log(4))
    assert R.support(s,s)
    rare=R.statistics(p,np.array([0,1]*20))
    assert not R.support(rare,rare)
    assert sum(rare["observed_counts"].values())==40


def test_purge_must_be_long_enough():
    y=np.zeros((100,7),int)
    with pytest.raises(ValueError): R.probabilities(y,np.array([90]))
