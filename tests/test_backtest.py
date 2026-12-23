"""Il motore di backtest non guarda il futuro, non legge l'holdout e riconosce il caso dal segnale."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import backtest_engine as E  # noqa: E402
import backtest_levels as LV  # noqa: E402
import backtest_model as M  # noqa: E402
import backtest_signals as S  # noqa: E402


@pytest.fixture(scope="module")
def bars():
    return E.load_bars()


def test_holdout_never_loaded():
    for tf in ("1d", "4h", "1h"):
        assert E.load_bars(tf=tf).index.max() <= E.HOLDOUT_START


@pytest.mark.parametrize("rule", [r for r in S.RULES if r.tf == "1d"], ids=lambda r: r.id)
def test_no_lookahead(rule, bars):
    """Tagliando la storia a una data, le posizioni precedenti non devono cambiare."""
    d = bars[bars.index >= "2018-06-01"]
    cut = d[d.index <= "2023-03-15"]
    a, c = rule.fn(d).reindex(cut.index), rule.fn(cut)
    pd.testing.assert_series_equal(a.iloc[-400:], c.iloc[-400:], check_names=False, check_freq=False)


def test_levels_known_only_after_confirmation(bars):
    d = bars.iloc[-900:]
    hi, lo = S.swings(d, 5)
    h = d["high"].to_numpy()
    for i in np.flatnonzero(hi.notna()):
        assert hi.iloc[i] == h[i - 5] == h[i - 10:i + 1].max()


def test_forward_return_starts_at_next_open(bars):
    r = E.forward_returns(bars)
    o = bars["open"]
    assert r.iloc[10] == pytest.approx(o.iloc[12] / o.iloc[11] - 1)
    assert np.isnan(r.iloc[-1]) and np.isnan(r.iloc[-2])


def test_shift_statistics_match_brute_force():
    g = np.random.default_rng(1)
    r = g.normal(0, 0.03, 257)
    p = (g.random(257) > 0.5).astype(float)
    ts = E.shift_tstats(p, r, 0.0015)
    q, c = p - p.mean(), E.costs(p, 0.0015)
    for s in (0, 1, 7, 200):
        assert ts[s] == pytest.approx(E.tstat(np.roll(q, s) * r - np.roll(c, s)), abs=1e-9)
    assert ts[0] == pytest.approx(E.tstat(E.active(p, r, 0.0015)), abs=1e-9)


def test_random_rules_are_not_significant_and_oracle_is():
    g = np.random.default_rng(2)
    t = pd.date_range("2015-01-01", periods=2000, freq="D", tz="UTC")
    r = pd.Series(g.normal(0.001, 0.03, 2000), index=t)
    ps = [E.evaluate(pd.Series((g.random(2000) > 0.5).astype(float), index=t), r)["p"] for _ in range(200)]
    # senza alcun segnale i p-value devono essere uniformi: niente eccesso di "scoperte"
    assert 0.40 < np.mean(ps) < 0.60 and np.mean(np.array(ps) < 0.05) < 0.10
    assert E.evaluate((r > 0).astype(float), r)["p"] < 0.001


def test_level_outcome_rules():
    H, L, C = np.full(30, 101.0), np.full(30, 100.0), np.full(30, 100.5)
    up = H.copy()
    up[5] = 103
    assert LV.outcome(up, L, C, 1, 100.0, 2.0, 1) == (1.0, 1.0)
    both, low = up.copy(), L.copy()
    low[5] = 97                                      # stessa candela: vale la rottura
    assert LV.outcome(both, low, C, 1, 100.0, 2.0, 1) == (0.0, -1.0)
    assert LV.outcome(H, L, C, 15, 100.0, 2.0, 1) is None   # finestra oltre la fine dei dati


def test_level_study_finds_nothing_on_random_walk(monkeypatch):
    """Su un prezzo casuale i livelli veri non devono battere quelli di controllo."""
    g = np.random.default_rng(3)
    n = 24 * 365 * 6
    x = 30000 * np.exp(np.cumsum(g.normal(0, 0.006, n)))
    t = pd.date_range("2016-01-01", periods=n, freq="h", tz="UTC")
    o = np.concatenate([[30000], x[:-1]])
    wig = np.abs(g.normal(0, 0.002, (2, n)))
    h1 = pd.DataFrame({"open_time": t, "open": o, "high": np.maximum(o, x) * (1 + wig[0]), "low": np.minimum(o, x) * (1 - wig[1]), "close": x,
                       "volume": 1.0}, index=t + pd.Timedelta(hours=1))

    def fake(tf):
        if tf == "1h":
            return h1
        k = {"4h": "4h", "1d": "1D"}[tf]
        q = h1.set_index("open_time").resample(k).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
        q["open_time"] = q.index
        q.index = q.index + pd.Timedelta(k)
        return q

    monkeypatch.setattr(LV, "consensus", fake)
    s = LV.summarize(LV.study("4h"))
    assert len(s) > 15
    assert s["p_holm"].min() > 0.01
    assert s["diff"].abs().median() < 0.04


def test_walk_forward_uses_only_known_targets():
    """Se l'obiettivo diventa prevedibile solo da una certa data, le previsioni precedenti non cambiano."""
    g = np.random.default_rng(4)
    t = pd.date_range("2015-01-01", periods=1500, freq="D", tz="UTC")
    X = pd.DataFrame(g.normal(size=(1500, 3)), index=t)
    y = pd.Series(g.normal(size=1500), index=t)
    y2 = y.copy()
    y2.iloc[1200:] = 50.0
    a, c = M.walk_forward(X, y, 7, 500), M.walk_forward(X, y2, 7, 500)
    m = a.index <= t[1200]
    np.testing.assert_allclose(a.loc[m, "pred"], c.loc[m, "pred"])
