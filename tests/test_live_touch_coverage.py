import sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import live_touch as LT
import live_touch_coverage as C

def forecast():
    start=LT.utc_time("2026-12-26T00:00:00Z")
    return {"version":LT.VERSION,"forecast_id":LT.digest(f"{LT.VERSION}|BTC/USD|{LT.iso(start)}".encode()),
            "window_start_utc_inclusive":LT.iso(start),"origin_close_utc":"2026-12-25T00:00:00Z",
            "issued_at_utc":"2026-12-25T02:00:00Z","input_captured_at_utc":"2026-12-25T01:00:00Z",
            "input_verified_at_utc":"2026-12-25T01:30:00Z","spec_sha256":"synthetic","source":{},
            "horizons":[{"horizon_days":h,"window_end_utc_exclusive":LT.iso(start+h*LT.DAY),
                         "thresholds":[{"threshold_usd":45000,"side":"down","probability":.2,"baseline_probability":.2},
                                       {"threshold_usd":40000,"side":"down","probability":None,"baseline_probability":None}]}
                        for h in LT.HORIZONS]}

def outcome(f):
    return {"version":LT.VERSION,"forecast_id":f["forecast_id"],"forecast_sha256":LT.digest(LT.json_bytes(f)),
            "spec_sha256":f["spec_sha256"],"source":f["source"],"horizon_days":1,
            "window_start_utc_inclusive":f["window_start_utc_inclusive"],"window_end_utc_exclusive":"2026-12-27T00:00:00Z",
            "outcome_capture_utc":"2026-12-27T00:20:00Z","scored_at_utc":"2026-12-27T01:00:00Z",
            "scores":[{"threshold_usd":45000,"side":"down","outcome":0,"probability":.2,"baseline_probability":.2}]}

def test_reconcile_missing_mature_start_not_mistaken_for_pending():
    f=forecast(); t=LT.utc_time("2026-12-27T02:00:00Z")
    r=C.reconcile([f],[],t)
    assert r["by_horizon"]["1"]["due"]==1 and r["by_horizon"]["1"]["missing"]==1
    assert sum(x["pending"] for x in r["by_horizon"].values())==6
    assert r["missing_issuance_days"]==["2026-12-27"]

def test_recorded_outcome_one_window_not_two_thresholds():
    f=forecast();t=LT.utc_time("2026-12-27T02:00:00Z")
    r=C.reconcile([f],[outcome(f)],t)
    assert r["by_horizon"]["1"]["scored"]==1 and not r["missing_outcomes"]
    assert r["by_horizon"]["1"]["due_abstained_levels"]==1
    assert r["by_horizon"]["1"]["scored_levels"]==1

def test_invalid_and_duplicate_never_count_as_scored():
    f=forecast();t=LT.utc_time("2026-12-27T02:00:00Z")
    o=outcome(f)
    for inputs in ([{**o,"scores":[]}],[o,o],[{**o,"forecast_sha256":"bad"}]):
        r=C.reconcile([f],inputs,t)
        assert r["by_horizon"]["1"]["missing"]==1 and r["invalid_records"]

def test_future_window_not_missing_before_expected_start():
    f=forecast()
    r=C.reconcile([f],[],LT.utc_time("2026-12-25T03:00:00Z"))
    assert not r["missing_issuance_days"] and not r["missing_outcomes"]
    assert r["future_window_already_issued"]==["2026-12-26"]

def test_late_forecast_rejected():
    f=forecast();f["issued_at_utc"]="2026-12-26T01:00:00Z"
    assert C.reconcile([f],[],LT.utc_time("2026-12-27T02:00:00Z"))["invalid_records"]
