import unittest
import numpy as np
import vol_touch_pilot as v
import live_touch as t


class Tests(unittest.TestCase):
    def setUp(self):
        c = 100 * np.exp(np.arange(70)*.003)
        self.bars = np.column_stack((c, c*1.03, c*.97, c))

    def test_scales_causal(self):
        a = v.scales(self.bars)
        b = self.bars.copy()
        b[41:] *= 10
        b[41:,1] *= 3
        z = v.scales(b)
        for m in a:
            np.testing.assert_array_equal(a[m][:41], z[m][:41])

    def test_formula_constant_returns(self):
        a = v.scales(self.bars)
        self.assertAlmostEqual(a["EWMA30"][-1], .003)
        self.assertAlmostEqual(a["VOL30"][-1], .003)
        self.assertAlmostEqual(a["RANGE30"][-1], np.log(1.03/.97)/np.sqrt(4*np.log(2)))
        self.assertTrue(np.isnan(a["EWMA30"][:30]).all())

    def test_recent_return_has_more_weight(self):
        a = self.bars.copy()
        a[-1] *= 2
        z = v.scales(a)
        self.assertGreater(z["EWMA30"][-1], z["VOL30"][-1])

    def test_range_floor(self):
        c = np.ones(31)*100
        for a in v.scales(np.column_stack([c]*4)).values():
            self.assertEqual(a[-1], t.MIN_SIGMA)

    def test_bootstrap_constant_and_deterministic(self):
        d = np.tile([.01,.02], (500,1))
        a, r = v.simultaneous_bounds(d)
        np.testing.assert_allclose(a, [.01,.02])
        self.assertLess(r, 1e-12)
        rng = np.random.default_rng(42)
        d = rng.normal(size=(500,3))
        a, r = v.simultaneous_bounds(d)
        aa, rr = v.simultaneous_bounds(d)
        np.testing.assert_array_equal(a, aa)
        self.assertEqual(r, rr)
        self.assertGreater(r, 0)

    def test_bad_bootstrap(self):
        with self.assertRaises(ValueError):
            v.simultaneous_bounds(np.ones((10,2)))
        with self.assertRaises(ValueError):
            v.simultaneous_bounds(np.full((500,2),np.nan))

    def test_screen_refuses_insufficient_or_damage(self):
        good = {"n": 50, "hits": 25, "non_hits": 25, "calibration_gap": .01, "brier": .20, "log_loss": .6}
        improved = dict(good, brier=.18, log_loss=.58)
        c = {"FREQ": {"all": good,"disjoint": good}, "EWMA30": {"all": improved, "disjoint": improved}}
        self.assertFalse(v.screen({"x":c},"EWMA30",.001)["historical_screen_pass"])
        self.assertTrue(v.screen({"x":c},"EWMA30",.001,min_supported=1)["historical_screen_pass"])
        t.json_bytes(v.screen({"x":c},"EWMA30",np.float64(.001),min_supported=1))
        self.assertFalse(v.screen({"x":c},"EWMA30",-.001,min_supported=1)["historical_screen_pass"])
        c["EWMA30"]["all"] = dict(improved,brier=.22)
        self.assertFalse(v.screen({"x":c},"EWMA30",.001,min_supported=1)["historical_screen_pass"])

if __name__ == "__main__":
    unittest.main()
