from datetime import date
import unittest
from rotation import audit

def row(entity, family="market", status="not_checked"):
    return {"entity":entity,"family":family,"label":entity,"status":status}

class RotationTest(unittest.TestCase):
    def setUp(self):
        self.target=date(2026,12,16)
        self.inv=[row("ticker_file:_NDX"),row("ticker_file:_NDX"),row("unchecked"),
                  row("seen"),row("macro-untried","macro"),row("diagnostic","diagnostic")]
        self.past=[{"mode":"live","date_utc":"2026-12-15",
                    "coverage":[row("seen",status="checked_no_signal"),
                                row("ticker_file:_NDX",status="checked_with_signal")]}]

    def test_alias_dedupe_and_priority_and_diversity(self):
        r=audit(self.past,self.inv,self.target,2)
        self.assertEqual((r["entity_count"],r["path_count"],r["directly_checked_in_lookback"]),(5,6,2))
        self.assertEqual(r["core_targets"][0]["paths"],2)
        self.assertEqual({x["entity"] for x in r["rotation_research_targets"]},{"unchecked","macro-untried"})

    def test_failure_does_not_count_and_cools_down(self):
        last=self.past[0]["coverage"]
        last.append(row("unchecked",status="source_unavailable"))
        r=audit(self.past,self.inv,self.target,9)
        self.assertEqual(r["directly_checked_in_lookback"],2)
        self.assertNotIn("unchecked",{x["entity"] for x in r["rotation_research_targets"]})

    def test_no_future_or_backfill(self):
        with self.assertRaises(ValueError):
            audit(self.past,self.inv,date(2026,12,15))
        self.past[0]["mode"]="backfill"
        with self.assertRaises(ValueError):
            audit(self.past,self.inv,self.target)

    def test_conflicting_aliases_are_rejected(self):
        self.past[0]["coverage"].append(row("seen",status="not_checked"))
        with self.assertRaisesRegex(ValueError,"inconsistent"):
            audit(self.past,self.inv,self.target)

if __name__=="__main__":
    unittest.main()
