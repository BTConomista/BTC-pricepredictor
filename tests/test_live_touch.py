import importlib.util
import json
import sys
import unittest
import tempfile
from pathlib import Path
from datetime import datetime, date, timedelta, timezone

import numpy as np

P = Path(__file__).resolve().parents[1] / "scripts" / "live_touch.py"
spec = importlib.util.spec_from_file_location("live_touch", P)
M = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = M
spec.loader.exec_module(M)
DAY = timedelta(days=1)


def fake(n=500, end=M.CUTOFF, purpose="training", seed=5):
    r = np.random.default_rng(seed)
    close = 49000*np.exp(np.cumsum(r.normal(0,.045,n)))
    o = np.r_[close[0],close[:-1]]
    high = np.maximum(close,o)*np.exp(r.uniform(0,.06,n))
    low = np.minimum(close,o)*np.exp(-r.uniform(0,.06,n))
    dates = tuple(end-(n-i-1)*DAY for i in range(n))
    cap = M.day_open(end)+DAY+timedelta(minutes=1)
    m = {"purpose":purpose,"source_id":"invented","provider":"invented","instrument":"BTC/USD",
         "exchange":"invented","currency":"USD","bar_calendar":"UTC-1d","date_label":"open-date",
         "captured_at_utc":M.iso(cap),"verified_at_utc":M.iso(cap),"attribution":"Invented data",
         "vintage_evidence":"Synthetic", "vintage_class":"historical_reconstructed" if purpose == "training" else "actual_capture"}
    return M.Bars(dates,np.c_[o,high,low,close],"a"*64,m)


def eligible_spec(b):
    def stats():
        d = {"n":40,"hits":20,"non_hits":20,"calibration_gap":0.,
             "brier":.25,"log_loss":.69,"mean_probability":.5,"observed_rate":.5}
        return {"all":d.copy(),"disjoint":d.copy()}
    metrics = {M.cell_key(h,s,r):{"FREQ":stats(),"VOL30":stats()}
               for h in M.HORIZONS for s in range(2) for r in M.GRID}
    return {"policy":M.policy(),"code_sha256":M.code_hash(),"training_sha256":b.sha256,
            "training_manifest_sha256":M.manifest_hash(b.manifest),"source":M.identity(b),
            "selected_model":"FREQ","candidate_historical_screen":M.select_model(metrics),
            "metrics":metrics,"status":"historical_exploratory_not_independent_live_proof"}


class TestTouch(unittest.TestCase):
    def test_exact_gap(self):
        b=fake()
        i=30
        b.ohlc[i,3]=100
        b.ohlc[i+1,1]=999999
        b.ohlc[i+1,2]=.01
        b.ohlc[i+2,1]=105
        b.ohlc[i+2,2]=95
        origins,e,_=M.historical_paths(b)
        self.assertEqual(origins[0],i)
        self.assertAlmostEqual(e[0,1,0],np.log(1.05))
        self.assertAlmostEqual(e[0,0,0],-np.log(.95))
        self.assertEqual(M.count_ge(e[0,1,:1],np.log(1.05)),1)

    def test_future_windows_and_monotonicity(self):
        b,c=fake(),fake(40,date(2026,12,24),"forecast")
        s=eligible_spec(b)
        f=M.forecast(b,c,s,c.captured+timedelta(minutes=5),[40000,45000,50000,55000])
        self.assertEqual(f["origin_close_utc"],"2026-12-25T00:00:00Z")
        self.assertEqual(f["window_start_utc_inclusive"],"2026-12-26T00:00:00Z")
        self.assertEqual(f["horizons"][0]["window_end_utc_exclusive"],"2026-12-27T00:00:00Z")
        matrix=np.array([[t["probability"] if t["probability"] is not None else np.nan
                         for t in h["thresholds"]] for h in f["horizons"]])
        for col in matrix.T:
            vals=col[np.isfinite(col)]
            self.assertTrue(np.all(np.diff(vals)>=0))
        for h in f["horizons"]:
            for side in ("down","up"):
                p=[t["probability"] for t in sorted(h["thresholds"],key=lambda t:t["relative_distance"])
                   if t["side"]==side and t["probability"] is not None]
                self.assertTrue(np.all(np.diff(p)<=0))
        self.assertTrue(all(any(t["threshold_usd"]==x for t in f["horizons"][0]["thresholds"])
                            for x in (40000,45000,50000,55000)))
        for when in (c.captured-DAY,c.origin_close_at+DAY,c.origin_close_at+2*DAY):
            with self.assertRaises(M.GateError): M.forecast(b,c,s,when)

    def test_spec_mismatch_and_abstention(self):
        b,c=fake(),fake(40,date(2026,12,24),"forecast")
        s=eligible_spec(b)
        for key in s["metrics"]:
            for name in s["metrics"][key]:
                s["metrics"][key][name]["disjoint"]["n"]=1
        self.assertEqual(M.select_model(s["metrics"]),"FREQ")
        f=M.forecast(b,c,s,c.captured)
        self.assertTrue(all(t["probability"] is None for h in f["horizons"] for t in h["thresholds"]))
        s["code_sha256"]="wrong"
        with self.assertRaises(M.GateError): M.forecast(b,c,s,c.captured)

    def test_scoring_gap_both_touch_and_immature(self):
        b,c=fake(),fake(40,date(2026,12,24),"forecast")
        s=eligible_spec(b)
        ref=float(c.close[-1])
        f=M.forecast(b,c,s,c.captured)
        d=fake(3,date(2026,12,27),"evaluation")
        d.ohlc[:]=[ref,ref*1.50,ref*.5,ref]  # 25th gap excluded
        d.ohlc[1]=[ref,ref*1.03,ref*.97,ref]
        rs=M.score(f,d,d.captured)
        self.assertEqual(len(rs),1)  # day 26 complete, 3-day horizon incomplete
        self.assertAlmostEqual(rs[0]["window_low_usd"],ref*.97)
        self.assertAlmostEqual(rs[0]["window_high_usd"],ref*1.03)
        for t in rs[0]["scores"]:
            expect=int(ref*.97 <= t["threshold_usd"] if t["side"]=="down" else ref*1.03>=t["threshold_usd"])
            self.assertEqual(t["outcome"],expect)
        f["issued_at_utc"]="2026-12-26T00:00:01Z"
        with self.assertRaises(M.GateError): M.score(f,d,d.captured)

    def test_source_manifest_gate(self):
        b=fake(31)
        with tempfile.TemporaryDirectory() as tmp:
            p,q=Path(tmp)/"bars.csv",Path(tmp)/"manifest.json"
            lines=[",".join(M.FIELDS)]+[",".join([str(d),*map(str,row)]) for d,row in zip(b.dates,b.ohlc)]
            p.write_text("\n".join(lines)+"\n")
            m=b.manifest|{"source_url":"https://example.invalid/invented","license":"synthetic",
                         "rights_evidence":"Synthetic test fixture","verified_by":"test",
                         "approval":"verified","analysis_allowed":True,"derived_publication_allowed":True,
                         "provider_rights_verified":True,"upstream_commercial_rights_verified":False,
                         "use_scope":"noncommercial_derived_research","physically_truncated_at_source":True,
                         "first_open_date":str(b.dates[0]),"last_open_date":str(b.dates[-1]),
                         "rows":len(b.dates),"sha256":M.digest(p.read_bytes())}
            q.write_text(json.dumps(m))
            read=M.load_bars(p,q,"training",b.captured)
            np.testing.assert_allclose(read.ohlc,b.ohlc)
            for mod in ({"approval":"unknown"},{"last_open_date":"2025-12-08"},
                        {"provider_rights_verified":False},{"sha256":"wrong"},
                        {"captured_at_utc":"2025-12-07T00:00:00Z"}):
                q.write_text(json.dumps(m|mod))
                with self.assertRaises(M.GateError): M.load_bars(p,q,"training",b.captured)

    def test_immutable_retry_and_conflict(self):
        b,c=fake(),fake(40,date(2026,12,24),"forecast")
        s=eligible_spec(b)
        f=M.forecast(b,c,s,c.captured)
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            p,created,_=M.publish_forecast(out,f)
            self.assertTrue(created)
            before=p.read_bytes()
            r=M.forecast(b,c,s,c.captured+timedelta(seconds=30))
            _,created,old=M.publish_forecast(out,r)
            self.assertFalse(created)
            self.assertEqual(old["issued_at_utc"],f["issued_at_utc"])
            self.assertEqual(p.read_bytes(),before)
            r["input_sha256"]="different"
            with self.assertRaises(M.GateError): M.publish_forecast(out,r)
            self.assertEqual(p.read_bytes(),before)

    def test_dst_safe_utc(self):
        b=fake(40,date(2027,3,27),"forecast")
        o=b.origin_close_at
        self.assertEqual(M.window(o,o+timedelta(hours=1)),M.day_open(date(2027,3,29)))
        with self.assertRaises(M.GateError): M.window(o,o+DAY)
        b=fake(40,date(2027,10,30),"forecast")
        o=b.origin_close_at
        self.assertEqual(M.window(o,o),M.window(o,o+timedelta(hours=1)))

    def test_weekly_unique_windows(self):
        b,c=fake(),fake(40,date(2026,12,24),"forecast")
        f=M.forecast(b,c,eligible_spec(b),c.captured)
        d=fake(3,date(2026,12,27),"evaluation")
        rs=M.score(f,d,d.captured)
        w=M.weekly(rs)
        self.assertEqual(w["unique_horizon_outcomes"],1)
        self.assertTrue(all(v["all"]["windows"]==1 for v in w["cells"].values()))
        with self.assertRaises(M.GateError): M.weekly(rs+rs)


if __name__=="__main__":
    unittest.main()
