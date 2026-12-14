import unittest
from build_ledger import build, instant, inventory

class Ledger(unittest.TestCase):
    def setUp(self):
        tree = {"truncated": False, "tree": [{"type":"blob", "path":p} for p in (
            "data/external/fred/M2SL.csv", "data/external/alfred/M2SL_vintages.csv",
            "data/external/timeframes/fred/M2SL_1M.csv", "data/external/catalog.csv")]}
        self.inv = inventory(tree, [], [{"file":"timeframes/fred/M2SL_1M.csv","base_file":"fred/M2SL.csv"}])
        self.cutoff = instant("2020-01-03T20:00:00Z")
        self.signal = dict(id="one", kind="release", summary="Synthetic.", url="https://example.com",
            source_published_at_utc="2020-01-03T12:00:00Z", captured_at_utc="2020-01-03T13:00:00Z", entities=["macro:M2SL"])
        self.review = {"macro:M2SL":dict(status="checked_with_signal", method="Synthetic source.")}

    def ledger(self, signals, reviews, mode="live"):
        return build(self.inv, signals, reviews, "2020-01-03", self.cutoff, mode, "a"*40)

    def test_exact_input_versions_share_review(self):
        self.assertEqual(len(self.inv), 3)
        self.assertEqual({row["entity"] for row in self.inv}, {"macro:M2SL"})
        self.assertEqual(self.ledger([self.signal], self.review)["counts"], {"checked_with_signal":3})

    def test_missing_not_neutral(self):
        self.assertEqual(self.ledger([],{})["counts"], {"not_checked":3})

    def test_late_publication_rejected(self):
        with self.assertRaises(ValueError):
            self.ledger([{**self.signal, "source_published_at_utc":"2020-01-04T00:00:00Z"}], self.review)

    def test_backfill_requires_evidence(self):
        with self.assertRaises(ValueError):
            self.ledger([self.signal], self.review, "backfill")

    def test_later_collection_of_complete_day(self):
        later = instant("2020-01-04T06:00:00Z")
        signal = {**self.signal, "captured_at_utc":"2020-01-04T05:30:00Z"}
        self.assertFalse(build(self.inv, [signal], self.review, "2020-01-03", later, "live", "a"*40)["is_partial_utc_day"])
        with self.assertRaises(ValueError):
            build(self.inv, [{**signal,"source_published_at_utc":"2020-01-04T01:00:00Z"}], self.review, "2020-01-03", later, "live", "a"*40)

    def test_truncated_tree_rejected(self):
        with self.assertRaises(ValueError):
            inventory({"truncated":True, "tree":[]}, [])

if __name__ == "__main__":
    unittest.main()
