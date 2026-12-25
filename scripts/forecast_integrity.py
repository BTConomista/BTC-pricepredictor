"""Integrity checks shared by archived forecast versions. No network or data reads."""
from __future__ import annotations

import math
from datetime import datetime
import pandas as pd
import numpy as np


def utc(value):
    t = pd.Timestamp(value)
    if pd.isna(t) or t.tzinfo is None:
        raise ValueError("Timestamp UTC esplicito richiesto")
    return t.tz_convert("UTC")


def full_window(origin, input_at, issued, target=None):
    """Legacy V2–V4 targets start at the origin close. No positive lag is valid."""
    try:
        o, a, i = map(utc, (origin, input_at, issued))
        return o == a == i and (target is None or utc(target) > o)
    except (ValueError, TypeError, OverflowError):
        return False


def require_full_window(origin, input_at, issued):
    if not full_window(origin, input_at, issued):
        raise ValueError("Finestra legacy già iniziata: usare il nuovo protocollo interamente futuro")


def comparable(r):
    try:
        return full_window(r["origin_close_utc"], r["input_available_at_utc"],
                           r["issued_at_utc"], r["target_at_utc"])
    except KeyError:
        return False


def clean_outcomes(outcomes, forecasts):
    """Join original records; outcome-only rows lack issuance provenance."""
    keys = ("version", "experiment_id", "model_id", "origin_close_utc", "horizon_days", "target_at_utc")
    def key(r):
        return tuple(r.get(k) for k in keys)
    good = {key(r) for r in forecasts if comparable(r)}
    return [r for r in outcomes if key(r) in good]


def contiguous_window(d, origin, end):
    return d.loc[origin:end].index.equals(pd.date_range(origin, end, freq="D"))


def exact_first_passage(high, low, lower, upper, *, complete=True):
    """Four observable outcomes, plus censored. Thresholds inclusive and exact.

    A single daily candle with both barriers is ambiguous even if one is
    closer to the open. A complete window with neither is not directional.
    With a partial/incomplete window no-touch is censored. Chronological
    arrays must contain only consecutive, completely observed bars.
    """
    if not (math.isfinite(lower) and math.isfinite(upper) and 0 < lower < upper):
        raise ValueError("Invalid barriers")
    high, low = np.asarray(high, float), np.asarray(low, float)
    if high.ndim != 1 or high.shape != low.shape:
        raise ValueError("Invalid shape")
    for day, (hi, lo) in enumerate(zip(high, low), 1):
        if not (math.isfinite(hi) and math.isfinite(lo) and 0 < lo <= hi):
            return "censored", None
        up, down = hi >= upper, lo <= lower
        if up and down:
            return "ambiguous_order", day
        if up:
            return "upper_first", day
        if down:
            return "lower_first", day
    return ("neither", None) if complete and len(high) else ("censored", None)


def bounded_probability(base, adjustment):
    """Explicitly bounded absolute probability, missing stays missing."""
    b, a = np.broadcast_arrays(np.asarray(base, float), np.asarray(adjustment, float))
    valid = np.isfinite(b) & (b >= 0) & (b <= 1) & np.isfinite(a)
    return np.where(valid, np.clip(b + a, 0, 1), np.nan)


def training_only_selection(X, training_end, min_fraction=0.70, dedup=0.95):
    """Rank/coverage/correlation from training rows alone, never evaluation."""
    t = X.loc[X.index < training_end]
    if t.empty:
        return []
    keep = []
    for c in X.columns:
        s = t[c].replace([np.inf, -np.inf], np.nan)
        if s.notna().mean() < min_fraction or not np.isfinite(s.std()) or s.std() <= 1e-9:
            continue
        if any(abs(s.corr(t[k], method="spearman")) > dedup for k in keep):
            continue
        keep.append(c)
    return keep


def block_legacy(entry):
    raise SystemExit(f"{entry}: sospeso. I risultati storici restano archiviati; "
                     "servono fonti ammesse, cutoff fisico e revisione del protocollo. "
                     "Consultare analysis/forecast-maintenance/README.md.")


def logistic_regression(alpha=100.0, **kwargs):
    """Same L2 strength on sklearn before and after the C -> alpha change."""
    from inspect import signature
    from sklearn.linear_model import LogisticRegression
    return LogisticRegression(**({"alpha": alpha} if "alpha" in signature(LogisticRegression).parameters else {"C": 1.0 / alpha}), **kwargs)
