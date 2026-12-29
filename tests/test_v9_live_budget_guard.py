import unittest
from datetime import datetime, timedelta, timezone
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "v9"))
from live_budget_guard import *


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 29, 10, tzinfo=timezone.utc)
        self.old = self.now - timedelta(days=1)
        self.current = dict.fromkeys(BASE, 0.5)

    def test_complete(self):
        rows, carried = budgets(self.current)
        self.assertEqual(len(rows), 23)
        self.assertEqual(rows[MEDIA], 0.5)
        self.assertEqual(rows[HALF], 0.75)
        self.assertEqual(carried, ())

    def test_legacy_available_mean_changes_when_missing(self):
        previous, _ = budgets({**self.current, SIMPLE[-1]: 1.0})
        current = {k: v for k, v in self.current.items() if k != SIMPLE[-1]}
        rows, carried = budgets(current, previous)
        self.assertAlmostEqual(rows[MEDIA], 6.5 / 12)
        self.assertNotEqual(rows[MEDIA], 0.5)
        self.assertEqual(carried, (SIMPLE[-1],))

    def test_missing_first(self):
        with self.assertRaises(ValueError):
            budgets({k: v for k, v in self.current.items() if k != SIMPLE[-1]})

    def test_missing_known(self):
        old, _ = budgets(self.current)
        rows, carried = budgets({k: v for k, v in self.current.items() if k != KNOWN[0]}, old)
        self.assertEqual(rows[KNOWN[0]], 0.5)
        self.assertEqual(carried, (KNOWN[0],))

    def test_unknown_and_invalid(self):
        for bad in (float("nan"), -0.01, 1.01, True):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                budgets({**self.current, MODEL: bad})
        with self.assertRaises(ValueError):
            budgets({**self.current, "new rule": 0.5})
        with self.assertRaises(ValueError):
            budgets(self.current, {})

    def test_future_timestamp_bug(self):
        with self.assertRaises(ValueError):
            fresh_value(17, self.now + timedelta(days=1), self.now, self.now, self.now, max_age=timedelta(days=30))

    def test_reference_not_availability(self):
        with self.assertRaises(ValueError):
            fresh_value(17, self.old, self.now + timedelta(seconds=1), self.now, self.now, max_age=timedelta(days=30))

    def test_capture_after_issue(self):
        with self.assertRaises(ValueError):
            fresh_value(17, self.old, self.old, self.now + timedelta(seconds=1), self.now, max_age=timedelta(days=30))

    def test_freshness(self):
        self.assertEqual(fresh_value(17, self.old, self.old, self.now, self.now, max_age=timedelta(days=1)), 17)
        with self.assertRaises(ValueError):
            fresh_value(17, self.old, self.old, self.now, self.now, max_age=timedelta(hours=23))

    def test_naive_not_utc(self):
        with self.assertRaises(ValueError):
            fresh_value(17, self.old.replace(tzinfo=None), self.old, self.now, self.now, max_age=timedelta(days=30))


if __name__ == "__main__":
    unittest.main()
