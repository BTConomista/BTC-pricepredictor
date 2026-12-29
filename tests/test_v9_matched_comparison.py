import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/v9"))
from matched_comparison import *

class TestMatched(unittest.TestCase):
    def test_invalid_probs_excluded(self):
        p,q=paired_losses([-.1,.5,1.1,0.,1.],[.6,.6,.6,1.,1.],[1,1,1,0,1])
        self.assertTrue(np.isnan(p[[0,2]]).all())
        self.assertTrue(np.isnan(q[[0,2]]).all())
        np.testing.assert_allclose(p[[1,3,4]],[.25,0,0])
        np.testing.assert_allclose(q[[1,3,4]],[.16,1,0])
    def test_no_missing_as_down(self):
        r=realized_return([10,np.nan,11,11,0,12],1)
        np.testing.assert_allclose(binary_up(r),[np.nan,np.nan,0,np.nan,np.nan],equal_nan=True)
    def test_horizon_targets(self):
        r=realized_return([10,11,9,12],2)
        np.testing.assert_allclose(binary_up(r),[0,1])
    def test_pair_support(self):
        p,q=paired_losses([.7,np.nan,.3],[np.nan,.5,.5],[1,1,0])
        self.assertEqual(np.isfinite(p).sum(),1)
        self.assertEqual(np.isfinite(q).sum(),1)
        self.assertAlmostEqual(float(finite_mean(q-p)),.16)
    def test_shared_baseline(self):
        a,b,c=paired_losses([.8,.7,.5],[.6,.6,.4],[1,0,1],[.5,np.nan,.5],[.5,.5,.5])
        self.assertTrue(np.isnan(a[1]) and np.isnan(b[1]) and np.isnan(c[1]))
        self.assertAlmostEqual(float(finite_mean(b-a)),.115)
    def test_baseline_mismatch(self):
        with self.assertRaises(ValueError):
            paired_losses([.7],[.7],[1],[.3],[.4])
    def test_wrong_shapes(self):
        with self.assertRaises(ValueError):
            paired_losses([.7],[.6,.7],[1])
    def test_empty_model_excluded(self):
        self.assertTrue(np.isnan(finite_mean([np.nan,np.nan])))
        np.testing.assert_allclose(finite_mean([[np.nan,.5],[np.nan,.2]],axis=0),[np.nan,.35],equal_nan=True)
    def test_calendar_gaps_kept(self):
        a=np.arange(21,dtype=float);a[8]=np.nan
        np.testing.assert_allclose(full_weeks(a),[3,np.nan,17],equal_nan=True)
    def test_too_little_support(self):
        m,lo,hi=block_interval(np.ones(25),block=13)
        self.assertEqual(m,1);self.assertTrue(np.isnan(lo) and np.isnan(hi))
        w=np.r_[np.ones(13),np.nan,np.ones(12),np.nan,np.ones(1)]
        self.assertTrue(np.isnan(block_interval(w)[1]))
    def test_descriptive_constant(self):
        w=np.r_[np.ones(13),np.nan,np.ones(13)]
        np.testing.assert_allclose(block_interval(w,draws=500),[1,1,1])
    def test_deterministic_bootstrap(self):
        w=np.arange(60,dtype=float)/100
        self.assertEqual(block_interval(w,draws=500),block_interval(w,draws=500))

if __name__=="__main__": unittest.main()
