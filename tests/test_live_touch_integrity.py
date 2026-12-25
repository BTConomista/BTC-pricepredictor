import copy
import tempfile
import unittest
from pathlib import Path
from datetime import date,timedelta
from test_live_touch import M as t, fake, eligible_spec
import live_touch_integrity as g
import live_touch_archive as a


class Tests(unittest.TestCase):
    def bars(self,b,path,purpose):
        lines=[",".join(t.FIELDS)]+[",".join([str(d),*map(str,row)]) for d,row in zip(b.dates,b.ohlc)]
        path.write_text("\n".join(lines)+"\n")
        m=b.manifest|{"source_url":"https://example.invalid/invented","license":"synthetic",
                      "rights_evidence":"Synthetic fixture","verified_by":"test","approval":"verified",
                      "analysis_allowed":True,"derived_publication_allowed":True,
                      "provider_rights_verified":True,"upstream_commercial_rights_verified":False,
                      "use_scope":"noncommercial_derived_research","vintage_verified":True,
                      "first_open_date":str(b.dates[0]),"last_open_date":str(b.dates[-1]),
                      "rows":len(b.dates),"sha256":t.digest(path.read_bytes())}
        mp=path.with_suffix(".json")
        mp.write_bytes(t.json_bytes(m))
        return t.load_bars(path,mp,purpose,b.captured),m

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        b0=fake()
        self.b=t.Bars(b0.dates,b0.ohlc,b0.sha256,b0.manifest|{"sha256":b0.sha256,"rows":len(b0.dates)})
        self.spec=eligible_spec(self.b)
        self.cur,self.m=self.bars(fake(40,date(2026,12,24),"forecast"),self.root/"current.csv","forecast")
        self.now=self.cur.captured+timedelta(minutes=10)
        self.f=t.forecast(self.b,self.cur,self.spec,self.cur.captured)
        self.raw=t.json_bytes(self.f)
        self.day="2026-12-26"
        self.root2=self.root/"archive"
        self.fpath=self.root2/"forecasts"/t.VERSION/(self.day+".json")
        self.fpath.parent.mkdir(parents=True)
        self.fpath.write_bytes(self.raw)
        self.cp=self.root2/"captures"/t.VERSION/(self.day+".json")
        self.cp.parent.mkdir(parents=True)
        self.cp.write_bytes(t.json_bytes(self.m))
        self.eval,self.em=self.bars(fake(3,date(2026,12,27),"evaluation"),self.root/"evaluation.csv","evaluation")
        self.r=t.score(self.f,self.eval,self.eval.captured)[0]

    def forecast_check(self,f=None,m=None):
        return g.forecast_check(f or self.f,m or self.m,self.spec,self.b.manifest,self.now)

    def receipt(self):
        return {"schema":"touch-publication-receipt-v1","repository":g.REPO,"repository_id":g.REPO_ID,
                "ref":g.REF,"method":"actual_ref_and_blob_observation","observed_head":"a"*40,"tree_sha":"b"*40,
                "forecast_id":self.f["forecast_id"],"forecast_sha256":t.digest(self.raw),
                "artifacts":g.artifact(self.root2,self.day,self.raw),"observed_at_utc":t.iso(self.now)}

    def write_receipt(self):
        p=self.root2/"publication-receipts"/t.VERSION/(self.day+".json")
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(t.json_bytes(self.receipt()))
        return p

    def test_valid_stage_and_archive(self):
        self.forecast_check()
        d=g.scan(self.root2,self.spec,self.b.manifest,self.now,self.day,self.root/"current.csv")
        self.assertEqual(d["forecasts"],1)
        self.assertEqual(d["verified_receipts"],0)
        self.write_receipt()
        d=g.scan(self.root2,self.spec,self.b.manifest,self.now)
        self.assertEqual(d["verified_receipts"],1)

    def test_time_and_source(self):
        for k,v in (("issued_at_utc","2026-12-26T00:00:00Z"),
                    ("origin_close_utc","2026-12-24T00:00:00Z"),("input_manifest_sha256","x"),
                    ("model","VOL30"),("source",{}),("event","close")):
            with self.subTest(k=k), self.assertRaises(t.GateError): self.forecast_check(self.f|{k:v})
        with self.assertRaises(t.GateError):self.forecast_check(m=self.m|{"rows":41})

    def test_level_horizon_calibration(self):
        for kind in ("missing","duplicate_h","target","bracket","side","prob","bounds"):
            f=copy.deepcopy(self.f)
            row=next(x for x in f["horizons"][0]["thresholds"] if x["probability"] is not None)
            if kind=="missing":f["horizons"][0]["thresholds"].pop()
            elif kind=="duplicate_h":f["horizons"].append(f["horizons"][0])
            elif kind=="target":f["horizons"][0]["window_end_utc_exclusive"]="2026-12-28T00:00:00Z"
            elif kind=="bracket":row["validation_bracket"]=[]
            elif kind=="side":row["side"]="up" if row["side"]=="down" else "down"
            elif kind=="prob":row["probability"]=1.2
            elif kind=="bounds":row["disjoint_frequency_wilson_95_descriptive"]=[0.,1.]
            with self.subTest(kind=kind), self.assertRaises(t.GateError):self.forecast_check(f)

    def test_capture_reference_cross_check(self):
        changed=copy.deepcopy(self.f)
        # Re-run with a different reference but same manifest/hash.
        o=self.cur.ohlc.copy()
        o[-1,3]*=1.00001
        c=t.Bars(self.cur.dates,o,self.cur.sha256,self.cur.manifest)
        changed=t.forecast(self.b,c,self.spec,self.cur.captured)
        self.fpath.write_bytes(t.json_bytes(changed))
        with self.assertRaises(t.GateError):g.scan(self.root2,self.spec,self.b.manifest,self.now,self.day,self.root/"current.csv")

    def test_receipt_must_be_timely_and_exact(self):
        p=self.write_receipt()
        for mod in ({"observed_at_utc":"2026-12-26T00:00:00Z"},{"forecast_sha256":"a"*64},
                    {"artifacts":{}},{"method":"git_author_date"}):
            p.write_bytes(t.json_bytes(self.receipt()|mod))
            with self.assertRaises(t.GateError):g.scan(self.root2,self.spec,self.b.manifest,self.now)

    def test_duplicate_and_orphan(self):
        self.write_receipt()
        z,m=a.pack(self.raw,self.day)
        self.fpath.with_name(self.day+".json.gz").write_bytes(z)
        im=self.root2/"archive-manifests"/t.VERSION/(self.day+".json")
        im.parent.mkdir(parents=True)
        im.write_bytes(m)
        with self.assertRaises(t.GateError):g.scan(self.root2,self.spec,self.b.manifest,self.now)
        self.fpath.unlink()
        self.write_receipt()
        self.assertEqual(g.scan(self.root2,self.spec,self.b.manifest,self.now)["forecasts"],1)
        self.cp.with_name("2026-12-27.json").write_bytes(self.cp.read_bytes())
        with self.assertRaises(t.GateError):g.scan(self.root2,self.spec,self.b.manifest,self.now)

    def test_outcome_manifest_and_raw(self):
        self.write_receipt()
        pp=self.root2/"outcomes"/t.VERSION/(self.f["forecast_id"]+"-h01.json")
        pp.parent.mkdir(parents=True)
        pp.write_bytes(t.json_bytes(self.r))
        mh=t.manifest_hash(self.em)
        ep=self.root2/"evaluation-captures"/t.VERSION/(mh+".json")
        ep.parent.mkdir(parents=True)
        ep.write_bytes(t.json_bytes(self.em))
        now=self.eval.captured
        d=g.scan(self.root2,self.spec,self.b.manifest,now,new_evaluation=(mh,self.root/"evaluation.csv"))
        self.assertEqual(d["outcomes"],1)
        for k,v in (("window_high_usd",1),("forecast_sha256","b"*64),("scores",[]),("scored_at_utc","2026-12-26T00:00:00Z")):
            pp.write_bytes(t.json_bytes(self.r|{k:v}))
            with self.assertRaises(t.GateError):g.scan(self.root2,self.spec,self.b.manifest,now)
        pp.write_bytes(t.json_bytes(self.r))
        altered=copy.deepcopy(self.r)
        altered["scores"][0]["brier"]+=.01
        pp.write_bytes(t.json_bytes(altered))
        with self.assertRaises(t.GateError):g.scan(self.root2,self.spec,self.b.manifest,now)

    def test_no_outcome_before_maturity(self):
        with self.assertRaises(t.GateError):g.outcome_check(self.r,self.f,self.raw,self.em,self.now)


if __name__=="__main__":
    unittest.main()
