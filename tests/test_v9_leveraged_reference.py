from __future__ import annotations
import ast
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/v9"))
from leveraged_reference import Bar, simulate

T = datetime(2000, 1, 1, tzinfo=timezone.utc)
H = timedelta(hours=1)


def bar(t=0, o=100., h=100., l=100., c=100., target=1., available=None):
    start=T+t*H
    return Bar(start,start+H,o,h,l,c,target,start-H if available is None else available)


def sim(bars, fee=0., borrow=0., maintenance=0.):
    return simulate(bars,fee_rate=fee,annual_borrow_rate=borrow,maintenance_ratio=maintenance)


class TestReference(unittest.TestCase):
    def test_one_x_buy_hold_no_fictional_rebalance(self):
        r=sim([bar(h=110,c=110),bar(t=1,o=110,h=120,l=109,c=120,target=None)])
        self.assertAlmostEqual(r[-1].equity,1.2)
        self.assertEqual(r[-1].fee,0)
    def test_fee_is_self_financing(self):
        r=sim([bar(target=2.)],fee=.001)[0]
        self.assertAlmostEqual(r.equity,1/1.002)
        self.assertAlmostEqual(r.fee,1-r.equity)
        self.assertAlmostEqual(r.units*100/r.equity,2)
    def test_sell_fee(self):
        r=sim([bar(),bar(t=1,target=0)],fee=.001)
        self.assertAlmostEqual(r[-1].equity,(1-.001)/(1+.001))
    def test_borrow_interest_charged_on_debt(self):
        r=sim([bar(target=2.)],borrow=.10)[0]
        self.assertAlmostEqual(r.interest,.10/8766)
        self.assertAlmostEqual(r.equity,1-r.interest)
    def test_intrabar_ruin_even_if_close_recovers(self):
        r=sim([bar(l=70,h=100,c=100,target=5),bar(t=1,h=150,c=150,target=1)])
        self.assertTrue(all(x.liquidated for x in r))
        self.assertTrue(all(x.equity==0 for x in r))
        # Old engine's close factor of 1 would show no loss.
        self.assertEqual(1+5*(100/100-1),1)
    def test_margin_before_zero_equity(self):
        self.assertTrue(sim([bar(l=81,c=100,target=5)],maintenance=.05)[0].liquidated)
        self.assertFalse(sim([bar(l=90,c=100,target=5)],maintenance=.05)[0].liquidated)
    def test_time_and_gap_rejection(self):
        for bars in ([bar(available=T)], [bar(),bar(t=2)], [bar(),bar(t=1,o=99,h=100,l=99,c=100)]):
            with self.assertRaises(ValueError): sim(bars)
    def test_invalid_missing_path_and_short(self):
        for bars in ([], [bar(l=0)], [bar(target=float("nan"))], [bar(target=-1)], [bar(target=6)]):
            with self.assertRaises(ValueError): sim(bars)
    def test_no_negative_equity_or_resurrection(self):
        for low in (1,25,50,80):
            r=sim([bar(l=low,target=5),bar(t=1,h=200,c=200)])
            self.assertEqual(r[-1].equity,0)
    def test_guard_before_imported_state_or_data(self):
        tree=ast.parse((ROOT/"scripts/v9/altre_idee.py").read_text())
        fn=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=="leva")
        b=Mock()
        assert isinstance(fn.body[1],ast.Raise)
        fn.returns=None
        for arg in fn.args.args: arg.annotation=None
        part=ast.Module(body=[fn],type_ignores=[])
        env={}
        exec(compile(part,"<guard>","exec"),env)
        with self.assertRaisesRegex(RuntimeError,"Legacy V9 leverage suspended"): env["leva"](b,Mock())
        self.assertEqual(b.mock_calls,[])

if __name__=="__main__": unittest.main()
