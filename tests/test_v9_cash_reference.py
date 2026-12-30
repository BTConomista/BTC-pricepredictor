import ast
import sys
import unittest
from bisect import bisect_right
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "v9"))
from cash_reference import Quote, cash_proxy, complete_growth

T = datetime(2026, 12, 14, tzinfo=timezone.utc)

def quote(offset, value, *, lag=1, capture_lag=0):
    o = T + timedelta(days=offset)
    a = o + timedelta(days=lag)
    return Quote(o, a, a + timedelta(days=capture_lag), value)

class TestCashReference(unittest.TestCase):
    def test_negative_index_counterexample(self):
        future = quote(1, 50)
        # Reproduce the old searchsorted(..., side="right") - 1 semantics.
        i = bisect_right([future.available_at], T) - 1
        self.assertEqual(i, -1)
        self.assertEqual([future][i].annual_percent, 50)
        r, = cash_proxy([future], [T], max_age_days=7)
        self.assertEqual(r.status, "missing_prior_quote")
        self.assertIsNone(r.growth)

    def test_equal_boundary_not_known_strictly_prior(self):
        q = quote(-1, 9)
        r, = cash_proxy([q], [T], max_age_days=10)
        self.assertEqual(r.status, "missing_prior_quote")

    def test_future_capture_excluded_even_if_declared_release_past(self):
        q = quote(-5, 5, capture_lag=10)
        r, = cash_proxy([q], [T], max_age_days=10)
        self.assertIsNone(r.growth)

    def test_late_revision_no_retroactive_change(self):
        old = quote(-3, 5)
        new = quote(-3, 10, capture_lag=5)
        first, second = cash_proxy([new, old], [T, T + timedelta(days=7)], max_age_days=12)
        self.assertEqual(first.quote, old)
        self.assertEqual(second.quote, new)

    def test_latest_observation_not_last_capture(self):
        latest = quote(-2, 4)
        older_delayed = quote(-8, 8, capture_lag=6)
        r, = cash_proxy([older_delayed, latest], [T], max_age_days=12)
        self.assertEqual(r.quote, latest)
        self.assertAlmostEqual(r.growth, 1.04 ** (7 / 365) - 1)

    def test_stale_despite_recent_capture(self):
        q = quote(-20, 4, capture_lag=18)
        r, = cash_proxy([q], [T], max_age_days=7)
        self.assertEqual(r.status, "stale_prior_quote")
        self.assertIsNone(r.growth)
        self.assertIsNone(complete_growth([r]))

    def test_negative_rate_and_compounding_complete(self):
        q = quote(-2, -3)
        rs = cash_proxy([q], [T, T + timedelta(days=7)], max_age_days=10)
        self.assertAlmostEqual(complete_growth(rs), 0.97 ** (14 / 365) - 1)

    def test_equal_duplicates_collapse_conflicts_reject(self):
        q = quote(-2, 5)
        self.assertEqual(cash_proxy([q, q], [T], max_age_days=7),
                         cash_proxy([q], [T], max_age_days=7))
        with self.assertRaises(ValueError):
            cash_proxy([q, quote(-2, 3)], [T], max_age_days=7)

    def test_invalid_inputs(self):
        for rate in [float("nan"), float("inf"), -100, True, "4"]:
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                quote(-2, rate)
        with self.assertRaises(ValueError):
            Quote(T, T - timedelta(days=1), T, 4)
        with self.assertRaises(ValueError):
            cash_proxy([], [T.replace(tzinfo=None)], max_age_days=3)
        with self.assertRaises(ValueError):
            cash_proxy([], [T, T + timedelta(days=8)], max_age_days=3)

    def test_legacy_direct_entry_guard_before_io(self):
        path = ROOT / "scripts/v9/tutti_i_budget.py"
        tree = ast.parse(path.read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "cassa")
        # Strip return annotation referencing np and compile only this function,
        # no imports, I/O, legacy runner or actual market inputs.
        fn.returns = None
        mod = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
        ns = {}
        exec(compile(mod, str(path), "exec"), ns)
        with self.assertRaisesRegex(RuntimeError, "cassa sospesa"):
            ns["cassa"]()

if __name__ == "__main__":
    unittest.main()
