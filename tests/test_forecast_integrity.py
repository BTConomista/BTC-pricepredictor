import sys
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE/"scripts"),str(HERE/"scripts/v2"),str(HERE/"scripts/v6")]
import forecast_integrity as F
import macro
import bersagli as B

def test_full_window_excludes_even_one_second_late_and_missing_timezone():
    o = pd.Timestamp("2026-12-25T00:00Z")
    assert F.full_window(o,o,o,o+pd.Timedelta(days=1))
    for lag in ("1s","2h","25h"):
        with pytest.raises(ValueError):
            F.require_full_window(o,o,o+pd.Timedelta(lag))
    assert not F.full_window(o.tz_localize(None),o,o)
    assert not F.full_window(o,o+pd.Timedelta(seconds=1),o)
    r = dict(origin_close_utc=o.isoformat(), input_available_at_utc=o.isoformat(),
             issued_at_utc=(o+pd.Timedelta(seconds=1)).isoformat(), target_at_utc=(o+pd.Timedelta(days=1)).isoformat())
    assert not F.comparable(r)
    assert not F.clean_outcomes([r],[r])

def test_race_four_categories_and_missing():
    assert F.exact_first_passage([110,101],[90,99],95,105)==("ambiguous_order",1)
    assert F.exact_first_passage([105,110],[96,90],95,105)==("upper_first",1)
    assert F.exact_first_passage([104,110],[95,90],95,105)==("lower_first",1)
    assert F.exact_first_passage([104,104],[96,96],95,105)==("neither",None)
    assert F.exact_first_passage([104],[96],95,105,complete=False)==("censored",None)
    assert F.exact_first_passage([float("nan"),110],[96,94],95,105)==("censored",None)

def test_v6_categorical_vector_label_matches_reference():
    # 5 worlds: above, below, both, neither, missing order
    c=np.full((3,5),100.)
    hi=np.array([[100]*5,[110,104,110,104,np.nan],[104,104,104,104,110.]])
    lo=np.array([[100]*5,[96,90,90,96,96],[96,96,96,96,90.]])
    m={"close":np.log(c),"high":np.log(hi),"low":np.log(lo)}
    y,t=B.gara(m,-.05,.05,2)
    assert y[0].tolist()==[1,2,3,0,-1]
    assert t[0].tolist()==[1,1,1,0,-1]
    assert y[-1].tolist()==[-1]*5

def test_training_only_selection_and_probability_bounds():
    i=pd.date_range("2020-01-01",periods=10,tz="UTC")
    x=pd.DataFrame({"a":np.arange(10,dtype=float),"new":[np.nan]*5+[1,2,3,4,5],"b":np.arange(10,dtype=float)},index=i)
    expected=F.training_only_selection(x,i[5])
    x.loc[i[5]:,"b"]=[0,5,8,7,9]
    x.loc[i[5]:,"new"]=100.
    assert expected==F.training_only_selection(x,i[5])==["a"]
    np.testing.assert_equal(F.bounded_probability([.9,.2,.3,np.nan],[.3,-.4,np.nan,.3]),[1.,0.,np.nan,np.nan])

def test_macro_entry_after_capture_and_unverified_omitted():
    t=pd.Timestamp("2030-01-01T10:00Z")
    start=t+pd.Timedelta(minutes=3)
    p=pd.Series(np.arange(100,111,dtype=float),index=pd.date_range(t,periods=11,freq="min"))
    result=macro.dopo_evento(p,pd.DataFrame({"t":[t],"available_at":[start],"z":[1.]}),ore=0)
    assert result.iloc[0].ingresso_at==start+pd.Timedelta(minutes=1)
    assert macro.dopo_evento(p,pd.DataFrame({"t":[t],"z":[1.]})).empty

def test_daily_bulk_fails_closed_before_fetch():
    for args in ([],["--only","markets"],["--only","markets","--include-paused"],["--archive-out","/tmp/not_allowed"]):
        x=subprocess.run([sys.executable,str(HERE/"scripts/daily_update.py"),*args],capture_output=True,text=True)
        assert x.returncode!=0 and "sospesa" in x.stderr
    x=subprocess.run([sys.executable,str(HERE/"scripts/daily_update.py"),"--plan","--only","markets"],capture_output=True,text=True)
    assert x.returncode==0 and "markets: sospeso" in x.stdout

def test_precision_no_ten_digit_truncation(tmp_path):
    import data_store
    d=pd.DataFrame({"date":pd.to_datetime(["2026-12-23"],utc=True),
                    "available_at":pd.to_datetime(["2026-12-25"],utc=True),
                    "total": [40833934536082.87], "integer":[40833934536082.]})
    p=tmp_path/"money.csv"
    data_store._fmt(d).to_csv(p,index=False)
    assert "40833934536082.87" in p.read_text()
    assert data_store.read(p)["total"].iloc[0]==d["total"].iloc[0]
    assert data_store.read(p)["integer"].iloc[0]==40833934536082

def test_timeframe_quarantines_even_direct_hourly_call(monkeypatch):
    import build_timeframes as t
    assert {"yahoo","fred","alfred","binance","defillama","coinmetrics","cmc_global","blockchain_com","mcap"} <= t.QUARANTINED_SOURCES
    monkeypatch.setattr(pd,"read_csv",lambda *_a,**_k: (_ for _ in ()).throw(AssertionError("quarantined read")))
    assert t.orarie(pd.DataFrame())==[]
