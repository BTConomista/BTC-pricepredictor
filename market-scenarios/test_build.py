from datetime import datetime, date, time, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import unittest
from build import demand, position, TEXAS, FMT

class ScenariosTest(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"test.csv"
        self.cutoff=datetime(2026,12,16,15,tzinfo=timezone.utc)

    def test_positions_keep_cohort_and_no_future(self):
        self.path.write_text("date,open_interest_all,lev_money_positions_long,lev_money_positions_short,available_at,release_uncertain\n2026-12-01,100,20,10,2026-12-04T20:30:00Z,False\n2026-12-08,100,10,20,2026-12-11T20:30:00Z,False\n2026-12-15,200,30,20,2026-12-18T20:30:00Z,False\n")
        x=position(self.path,"nasdaq100",date(2026,12,8),self.cutoff)
        self.assertEqual((x["cohort"],x["net_contracts"],x["change_vs_prior_week_pct_points"]),("leveraged_funds",-10,-20))
        self.assertEqual((x["comparison_observation_date"], x["comparison_release_at_utc"], x["comparison_interval_days"]),
                         ("2026-12-01", "2026-12-04T20:30:00+00:00", 7))
        with self.assertRaisesRegex(ValueError,"confirmed"):
            position(self.path,"nasdaq100",date(2026,12,15),self.cutoff)

    def eia(self,d,remove_first=False):
        start=datetime.combine(d,time.min,TEXAS).astimezone(timezone.utc)
        end=datetime.combine(d+timedelta(days=1),time.min,TEXAS).astimezone(timezone.utc)
        hours=int((end-start).total_seconds() // 3600)
        keys=["Balancing Authority","Data Date","UTC Time at End of Hour","Local Time at End of Hour","Demand Forecast (MW)","Demand (MW)"]
        with self.path.open("w",newline="") as f:
            w=csv.writer(f);w.writerow(keys)
            for i in range(2 if remove_first else 1,hours+1):
                u=start+timedelta(hours=i)
                w.writerow(["ERCO",d.strftime("%m/%d/%Y"),u.strftime(FMT),u.astimezone(TEXAS).strftime(FMT),1000,995])
        return end,hours

    def test_dst_fall_day(self):
        end, hours=self.eia(date(2026,11,1))
        z=demand(self.path,end)
        x=z["local_operating_days"][0]
        self.assertEqual((hours,x["demand_forecast_hours"],x["descriptive_mae_mw"],x["truly_future_hours_at_capture"]),(25,25,5,0))

    def test_demand_missing_interval_fails(self):
        end,_=self.eia(date(2026,12,15),remove_first=True)
        with self.assertRaisesRegex(ValueError,"missing/duplicate"):
            demand(self.path,end)

    def test_future_actual_is_not_released(self):
        end,_=self.eia(date(2026,12,15))
        x=demand(self.path,end-timedelta(hours=15))["local_operating_days"][0]
        self.assertEqual((x["actual_hours_as_captured"],x["truly_future_hours_at_capture"]),(9,14))
        self.assertIsNone(x["rows"][-1]["reported_actual_mw"])

if __name__=="__main__":
    unittest.main()
