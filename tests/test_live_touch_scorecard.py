import copy
import unittest
from datetime import date,timedelta
from test_live_touch import M as t, fake, eligible_spec
import live_touch_scorecard as s


class ScorecardTests(unittest.TestCase):
    def setUp(self):
        b=fake()
        self.spec=eligible_spec(b)
        cc=fake(40,date(2026,12,24),"forecast")
        self.f=t.forecast(b,cc,self.spec,cc.captured)
        cc2=fake(40,date(2026,12,25),"forecast")
        self.f2=t.forecast(b,cc2,self.spec,cc2.captured)
        self.d=fake(5,date(2026,12,30),"evaluation")
        self.r=t.score(self.f,self.d,self.d.captured)
        self.r2=t.score(self.f2,self.d,self.d.captured)

    def test_exact_not_nearest(self):
        self.assertIn((7,"relative","down",.1),s.exact_memberships(50000,45000,7))
        self.assertIn((7,"fixed_usd","down",45000),s.exact_memberships(50000,45000,7))
        self.assertEqual(s.exact_memberships(49000,45000,7),[(7,"fixed_usd","down",45000)])
        self.assertEqual(s.exact_memberships(45000,45000,7),[(7,"fixed_usd","at_reference",45000)])
        self.assertEqual(s.exact_memberships(50000,45000.00000001,7),[])

    def test_pending_and_no_scores(self):
        asof=t.day_open(date(2026,12,26))
        z=s.aggregate([self.f],[],asof)
        self.assertEqual(z["unique_horizon_outcomes"],0)
        c=z["cells"]["1|relative|down|0.05"]
        self.assertEqual(c["counts"]["pending_eligible"],1)
        self.assertIsNone(c["all"])
        self.assertEqual(z["coverage"]["by_horizon"]["1"]["pending"],1)

    def test_mature_missing_not_no_touch(self):
        z=s.aggregate([self.f],[],self.d.captured)
        c=z["cells"]["1|relative|up|0.05"]
        self.assertEqual(c["counts"]["matured_eligible"],1)
        self.assertEqual(c["counts"]["missing_eligible"],1)
        self.assertIsNone(c["all"])

    def test_matched_and_disjoint(self):
        z=s.aggregate([self.f,self.f2],self.r+self.r2,self.d.captured)
        c=z["cells"]["3|relative|down|0.05"]
        self.assertEqual(c["all"]["windows"],2)
        self.assertEqual(c["disjoint"]["windows"],1)
        self.assertEqual(c["all"]["brier_skill"],0)
        self.assertIsNone(c["disjoint"]["observed_rate_wilson_95_descriptive"])
        self.assertEqual(z["unique_horizon_outcomes"],len(self.r+self.r2))

    def test_abstention_not_missing_eligible(self):
        f=copy.deepcopy(self.f)
        row=next(x for x in f["horizons"][0]["thresholds"] if x["threshold_usd"]==f["origin_price_usd"]*.95)
        row["probability"]=row["baseline_probability"]=None
        z=s.aggregate([f],[],self.d.captured)
        c=z["cells"]["1|relative|down|0.05"]
        self.assertEqual(c["counts"]["matured_abstained"],1)
        self.assertEqual(c["counts"]["missing_eligible"],0)

    def test_wilson_support(self):
        self.assertIsNone(s.rate_interval(15,29))
        self.assertIsNone(s.rate_interval(2,30))
        self.assertIsNotNone(s.rate_interval(15,30))

    def test_duplicate_outcome(self):
        with self.assertRaises(t.GateError):
            s.aggregate([self.f],self.r+self.r,self.d.captured)


if __name__=="__main__":
    unittest.main()
