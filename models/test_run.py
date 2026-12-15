import unittest
from datetime import date, datetime, timedelta, timezone
from run import DAY, HALVINGS, LAG, estimate, load_series, log_fit, series_models, snapshot


class ModelTest(unittest.TestCase):
    def setUp(self):
        self.origin = date(2026, 12, 14)
        start = date(2011, 8, 18)
        days = [start + n * DAY for n in range((self.origin - start).days + 1)]
        self.p = {d: 10 + i for i, d in enumerate(days)}
        self.c = {d: self.p[d] * (7_000_000 + i * 2300) for i, d in enumerate(days)}
        self.f = {d: 2000 if i < 2500 else 450 for i, d in enumerate(days)}

    def test_exact_power_curve(self):
        self.assertAlmostEqual(estimate(log_fit([(1, 2), (2, 8), (3, 18)]), 4), 32)

    def test_no_open_day_used_and_duplicates_rejected(self):
        self.assertEqual(load_series(b"date,v\n2026-12-14,10\n2026-12-15,999\n", "v", self.origin),
                         {self.origin: 10})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            load_series(b"date,v\n2026-12-14,10\n2026-12-14,11\n", "v", self.origin)

    def test_missing_issuance_inside_window_fails(self):
        del self.f[self.origin - 150 * DAY]
        with self.assertRaisesRegex(ValueError, "stock-to-flow"):
            series_models(self.p, self.c, self.f, self.origin)

    def test_last_closed_day_only(self):
        with self.assertRaisesRegex(ValueError, "last completed"):
            snapshot(self.origin, datetime(2026, 12, 14, tzinfo=timezone.utc), {})
        with self.assertRaisesRegex(ValueError, "last completed"):
            snapshot(self.origin, datetime(2026, 12, 15, tzinfo=timezone(timedelta(hours=1))), {})

    def test_four_series_horizons_and_cycle_alignment(self):
        result = series_models(self.p, self.c, self.f, self.origin)
        self.assertEqual(len(result["fit_details"]["rainbow_hpr"]["anchor_dates"]), len(HALVINGS))
        rows = result["forecasts"]
        self.assertEqual([x["horizon_calendar_days_from_observation"] for x in rows], [1, 7, 30])
        self.assertEqual(len({x["stock_to_flow_constant_ratio_usd"] for x in rows}), 1)
        ref = self.origin - LAG * DAY
        for row in rows:
            h = row["horizon_calendar_days_from_observation"]
            self.assertEqual(row["target_close_day_utc"], (self.origin + h * DAY).isoformat())
            self.assertAlmostEqual(row["cycle_repeat_scenario_usd"],
                                   round(self.p[self.origin] * self.p[ref + h * DAY] / self.p[ref], 2))
            self.assertAlmostEqual(row["rainbow_hpr_illustrative_upper_usd"],
                                   row["rainbow_hpr_mid_usd"] * 2, delta=.02)


if __name__ == "__main__":
    unittest.main()
