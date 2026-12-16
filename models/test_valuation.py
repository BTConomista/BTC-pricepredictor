from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from valuation import calculate, difficulty, load, regression

class ValuationTest(unittest.TestCase):
    def setUp(self):
        start = date(2024, 1, 1)
        self.target = start + timedelta(days=399)
        self.prices = {start + timedelta(days=i): (10.,) for i in range(401)}
        self.epochs = {start + timedelta(days=i*10): (i, float(i+1)) for i in range(41)}
        starts = sorted(self.epochs)
        self.caps = {}
        for d in self.prices:
            dval = difficulty(d, self.epochs, starts)
            self.caps[d] = (5., 100.*dval[1]**2 if dval else 100.)

    def calc(self):
        return calculate(self.prices, self.caps, self.epochs, self.target)

    def test_exact_fit_and_valuation(self):
        x = self.calc()
        self.assertAlmostEqual(x["mining_difficulty_regression"]["log_slope"], 2.)
        self.assertAlmostEqual(x["mining_difficulty_regression"]["reference_usd"], 10.)
        self.assertEqual(x["mayer"], {"sma_200_calendar_days_usd": 10., "multiple": 1.})
        self.assertEqual(x["realized_price"]["mvrv"], self.caps[self.target][1]/5.)
        self.assertLess(date.fromisoformat(x["mining_difficulty_regression"]["fit_last_day"]), self.target)

    def test_epoch_boundary_and_no_backfill(self):
        x = date(2020, 1, 1)
        self.assertIsNone(difficulty(x, {x: (0, 1.)}, [x]))
        self.assertEqual(difficulty(x+timedelta(days=1), {x: (0, 1.)}, [x]), (x, 1.))
        self.assertIsNone(difficulty(x+timedelta(days=43), {x: (0, 1.)}, [x]))

    def test_gap_and_stale_vintage_fail(self):
        self.prices.pop(self.target-timedelta(days=100))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.calc()
        self.caps.pop(self.target)
        with self.assertRaisesRegex(ValueError, "missing completed"):
            self.calc()

    def test_future_changes_do_not_change_output(self):
        before = self.calc()
        self.prices[self.target+timedelta(days=1)] = (1e20,)
        self.caps[self.target+timedelta(days=1)] = (1e40, 1e40)
        self.epochs[self.target] = (9999, 1e30)
        self.assertEqual(self.calc(), before)

    def test_duplicate_rejected(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/"bitcoin-price.csv").write_text("date,btc_close_usd\n2024-01-01,3\n2024-01-01,3\n")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                load(p, "bitcoin-price")

    def test_constant_regressor_rejected(self):
        with self.assertRaisesRegex(ValueError, "constant"):
            regression([(1., 1.), (1., 2.)])

if __name__ == "__main__":
    unittest.main()
