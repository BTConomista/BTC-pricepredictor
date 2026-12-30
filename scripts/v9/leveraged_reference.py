"""Pure, long-only synthetic accounting reference. No data fetching or live strategy.

Bars must be complete, contiguous and timestamped; an explicit target is known
strictly before the opening execution. A missing target never implies cash.
Liquidation is conservatively an absorbing zero-equity event, not an estimate
of any actual exchange's liquidation fill or liability.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite, isclose
from typing import Optional


@dataclass(frozen=True)
class Bar:
    start: datetime
    end: datetime
    open: float
    high: float
    low: float
    close: float
    target: Optional[float]  # None means explicitly hold; not missing signal
    available_at: datetime


@dataclass(frozen=True)
class Mark:
    start: datetime
    equity: float
    units: float
    cash: float
    fee: float
    interest: float
    liquidated: bool


def _utc(t):
    return isinstance(t, datetime) and t.tzinfo is not None and t.utcoffset() == timedelta(0)


def _valid(bar, previous, hours, max_leverage):
    if not (_utc(bar.start) and _utc(bar.end) and _utc(bar.available_at)):
        raise ValueError("UTC timestamps required")
    if bar.end - bar.start != hours or bar.available_at >= bar.start:
        raise ValueError("wrong bar duration or target not strictly available before open")
    if previous is not None and (previous.end != bar.start or not isclose(previous.close, bar.open, rel_tol=1e-12, abs_tol=0)):
        raise ValueError("missing bar or unmodeled opening gap")
    if not all(isfinite(x) and x > 0 for x in (bar.open, bar.high, bar.low, bar.close)):
        raise ValueError("invalid OHLC")
    if not bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high:
        raise ValueError("incoherent OHLC")
    if bar.target is not None and (not isfinite(bar.target) or not 0 <= bar.target <= max_leverage):
        raise ValueError("unsupported target")


def _rebalance(equity, notional, target, fee_rate):
    """Solve actual traded notional and fee against post-cost equity."""
    if target * equity >= notional:
        post = (equity + fee_rate * notional) / (1 + fee_rate * target)
    else:
        post = (equity - fee_rate * notional) / (1 - fee_rate * target)
    new_notional = target * post
    fee = fee_rate * abs(new_notional - notional)
    if post <= 0 or not isclose(post + fee, equity, rel_tol=1e-12, abs_tol=1e-12):
        raise ValueError("insufficient equity for rebalance")
    return new_notional, fee


def simulate(bars, *, fee_rate, annual_borrow_rate, maintenance_ratio,
             initial_equity=1.0, period=timedelta(hours=1), max_leverage=5.0):
    """Return marks on a specified synthetic path, not an investable backtest.

    Cash may be negative (borrowing), interest charged for the entire bar
    before its adverse price test, conservative. Long-only. No deposits,
    short selling, slippage, liquidation recovery or exchange margin tiers.
    None target expressly says no rebalance; missing candles are rejected.
    """
    if not (isfinite(initial_equity) and initial_equity > 0 and
            isfinite(max_leverage) and max_leverage >= 1 and
            isfinite(fee_rate) and 0 <= fee_rate < 1 / max_leverage and
            isfinite(annual_borrow_rate) and annual_borrow_rate >= 0 and
            isfinite(maintenance_ratio) and 0 <= maintenance_ratio < 1 and
            isinstance(period, timedelta) and period > timedelta(0)):
        raise ValueError("invalid assumptions")
    bars = tuple(bars)
    if not bars:
        raise ValueError("empty path")
    previous = None
    for bar in bars:
        _valid(bar, previous, period, max_leverage)
        previous = bar
    units, cash, ruined = 0.0, initial_equity, False
    marks = []
    for bar in bars:
        if ruined:
            marks.append(Mark(bar.start, 0.0, 0.0, 0.0, 0.0, 0.0, True))
            continue
        notional = units * bar.open
        equity = notional + cash
        fee = 0.0
        # A previous mark cannot already violate the margin boundary.
        if equity <= maintenance_ratio * notional:
            ruined = True
        else:
            if bar.target is not None:
                new, fee = _rebalance(equity, notional, bar.target, fee_rate)
                units, cash = new / bar.open, equity - fee - new
            interest = max(0.0, -cash) * annual_borrow_rate * period.total_seconds() / (365.25 * 86400)
            cash -= interest
            # At the adverse low, remaining equity <= maintenance requirement.
            ruined = units * bar.low + cash <= maintenance_ratio * units * bar.low
            if ruined:
                units = cash = 0.0
            marks.append(Mark(bar.start, units * bar.close + cash, units, cash, fee, interest, ruined))
            continue
        units = cash = 0.0
        marks.append(Mark(bar.start, 0.0, 0.0, 0.0, 0.0, 0.0, True))
    return marks
