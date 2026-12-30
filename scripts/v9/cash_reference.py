"""Pure point-in-time reference for a hypothetical cash benchmark.

No downloader, repo I/O or live trading. A constant-maturity annual quoted
yield is NOT a realised Treasury return; effective-annual compounding here is
only the explicitly defined modelling convention of this proxy.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import expm1, isfinite, log1p


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("explicit UTC timestamp required")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class Quote:
    observed_at: datetime
    available_at: datetime
    captured_at: datetime
    annual_percent: float

    def __post_init__(self):
        o, a, c = map(_utc, (self.observed_at, self.available_at, self.captured_at))
        if not o <= a <= c:
            raise ValueError("observation <= available <= capture required")
        if isinstance(self.annual_percent, bool) or not isinstance(self.annual_percent, (int, float)):
            raise ValueError("annual yield expressed as a numeric percent")
        if not isfinite(self.annual_percent) or not -100 < self.annual_percent:
            raise ValueError("nonfinite or impossible annual proxy yield")


@dataclass(frozen=True)
class ProxyResult:
    start: datetime
    end: datetime
    status: str
    quote: Quote | None
    growth: float | None


def cash_proxy(quotes, starts, *, max_age_days: int):
    """Fixed 7-day UTC windows, one explicit result per start.

    At each start select the latest observation originally captured strictly
    before start; then its latest captured vintage. No quote obtained at or
    after the start is admissible. A missing/stale quote is an abstention.
    A later capture cannot refresh the observation's age. Conflicting
    duplicates are rejected, identical duplicates collapse. Caller must
    supply the true source identity and independently verified timestamps;
    the function does not establish historical first-release times itself.
    No forward fill over the age limit, no cash=0 substitution.
    """
    if isinstance(max_age_days, bool) or not isinstance(max_age_days, int) or max_age_days < 0:
        raise ValueError("nonnegative integer max age required")
    data = {}
    for q in quotes:
        if not isinstance(q, Quote):
            raise ValueError("Quote instances required")
        key = (q.observed_at, q.captured_at)
        if key in data and data[key] != q:
            raise ValueError("conflicting duplicate observation/capture")
        data[key] = q
    starts = list(map(_utc, starts))
    if any(t.hour or t.minute or t.second or t.microsecond for t in starts):
        raise ValueError("window must start at UTC midnight")
    if any(b - a != timedelta(days=7) for a, b in zip(starts, starts[1:])):
        raise ValueError("weekly starts must be ordered and contiguous")
    results = []
    for t in starts:
        end = t + timedelta(days=7)
        valid = [q for q in data.values() if q.captured_at < t]
        if not valid:
            results.append(ProxyResult(t, end, "missing_prior_quote", None, None))
            continue
        q = max(valid, key=lambda a: (a.observed_at, a.captured_at))
        if t - q.observed_at > timedelta(days=max_age_days):
            results.append(ProxyResult(t, end, "stale_prior_quote", q, None))
            continue
        growth = expm1(log1p(q.annual_percent / 100) * (7 / 365))
        if not isfinite(growth) or growth <= -1:
            raise ValueError("proxy growth is not representable")
        results.append(ProxyResult(t, end, "ok", q, growth))
    return tuple(results)


def complete_growth(results):
    """Compounding only on complete, identical, contiguous windows.

    An incomplete reference cannot be scored as risk-free zero or removed
    from just one side of a comparison.
    """
    results = tuple(results)
    if not results or any(r.status != "ok" or r.growth is None for r in results):
        return None
    if any(r.end != r.start + timedelta(days=7) for r in results) or any(
        b.start != a.end for a, b in zip(results, results[1:])
    ):
        raise ValueError("noncontiguous cash reference windows")
    if any(not isfinite(r.growth) or r.growth <= -1 for r in results):
        raise ValueError("invalid result")
    value = expm1(sum(log1p(r.growth) for r in results))
    if not isfinite(value):
        raise ValueError("nonfinite compounded growth")
    return value
