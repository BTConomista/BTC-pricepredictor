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


def synthetic_bars(tf="1d"):
    rng = np.random.default_rng(42)
    dt = E.BAR[tf]
    t = pd.date_range("2015-01-01", "2024-01-01", freq=dt, inclusive="left", tz="UTC")
    c = 100 * np.exp(np.cumsum(rng.normal(0.0002, .02, len(t))))
    o = np.r_[100, c[:-1]]
    d = pd.DataFrame({"open_time": t, "open": o, "high": np.maximum(o,c)*1.01,
                      "low": np.minimum(o,c)*0.99, "close": c, "volume": 1.0})
    return E.validate_bars(d, tf)


@pytest.fixture(scope="module")
def bars():
    return synthetic_bars()


@pytest.fixture(scope="module")
def bars4h():
    return synthetic_bars("4h")


def test_holdout_never_loaded(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("No unapproved CSV may be read")
    monkeypatch.setattr(pd, "read_csv", forbidden)
    for tf in ("1d", "4h", "1h"):
        with pytest.raises(E.InputNotCleared):
            E.load_bars(tf=tf)


def test_separated_training_export_validation(tmp_path, monkeypatch, bars):
    import hashlib
    raw = bars.iloc[:10].reset_index(drop=True).to_csv(index=False).encode()
    file = tmp_path / "synthetic.csv"
    file.write_bytes(raw)
    monkeypatch.setattr(E, "TRAINING_EXPORT_DIR", tmp_path.resolve())
    monkeypatch.setattr(E, "APPROVED_TRAINING_EXPORTS", {("synthetic", "1d"): (file.name, hashlib.sha256(raw).hexdigest(), "synthetic fixture")})
    assert len(E.load_bars("synthetic")) == 10
    file.write_bytes(raw + bytes([10]))
    with pytest.raises(E.InputNotCleared):
        E.load_bars("synthetic")
    contaminated = bars.iloc[:10].reset_index(drop=True).copy()
    contaminated["open_time"] = pd.date_range(E.HOLDOUT_START, periods=10, freq="D")
    with pytest.raises(E.InputNotCleared):
        E.validate_bars(contaminated, "1d")


CUTS = pd.date_range("2023-02-01", periods=14, freq="17D", tz="UTC")
_REAL_LOAD = S.load_pit


def last_positions(fn, d, monkeypatch, cuts=CUTS):
    """Posizione all'ultima candela: con tutta la storia e con prezzi E dati esterni troncati a quella data."""
    cache = {}

    def load(cut):
        def f(file, allow=frozenset({"ok"}), **k):
            key = (file, frozenset(allow))
            if key not in cache:
                cache[key] = _REAL_LOAD(file, allow=set(allow), **k)
            x = cache[key]
            y = x[x["available_at"] <= cut].reset_index(drop=True) if cut is not None else x.copy()
            y.attrs.update(x.attrs)
            return y
        return f

    monkeypatch.setattr(S, "load_pit", load(None))
    full = fn(d).reindex(cuts).to_numpy(float)
    part = []
    for c in cuts:
        monkeypatch.setattr(S, "load_pit", load(c))
        part.append(float(fn(d[d.index <= c]).iloc[-1]))
    return full, np.array(part)


NO_EXTERNAL = S.PRICE_RULES + S.H4_RULES + [r for r in S.RULES if r.id in {"weekday", "tom", "no_sep", "winter", "vote", "vote_vol", "t_swing"}]


@pytest.mark.parametrize("rule", NO_EXTERNAL, ids=lambda r: r.id)
def test_no_lookahead(rule, bars, bars4h, monkeypatch):
    """La posizione presa a una data non cambia se tutto ciò che viene dopo non esiste ancora."""
    d = bars if rule.tf == "1d" else bars4h
    d = d[d.index >= ("2020-06-01" if rule.tf == "1d" else "2022-01-01")]
    cuts = CUTS
    full, part = last_positions(rule.fn, d, monkeypatch, cuts)
    np.testing.assert_allclose(full, part, atol=1e-6)


def test_lookahead_check_catches_a_one_day_peek(bars, monkeypatch):
    d = bars[bars.index >= "2022-01-01"]
    full, part = last_positions(lambda x: (x["close"].shift(-1) > x["close"]).astype(float), d, monkeypatch)
    assert not np.array_equal(full, part)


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


@pytest.mark.parametrize("rule", [r for r in S.RULES if r not in NO_EXTERNAL], ids=lambda r: r.id)
def test_external_rule_fails_closed(rule, bars, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Unapproved dataset was opened")
    monkeypatch.setattr(pd, "read_csv", forbidden)
    with pytest.raises(E.InputNotCleared):
        rule.fn(bars)


def test_delay_is_24_hours_not_one_4h_bar(bars4h):
    d = bars4h.iloc[:20]
    r = E.forward_returns(d, tf="4h", delay_hours=24)
    assert r.iloc[0] == pytest.approx(d.open.iloc[8] / d.open.iloc[7] - 1)
    assert np.isnan(r.iloc[-8])
    assert np.isfinite(r.iloc[-9])
    gap = d.drop(d.index[4])
    assert np.isnan(E.forward_returns(gap, tf="4h", delay_hours=24).iloc[0])


def test_no_silent_missing_positions_or_return_gaps(bars):
    d = bars.iloc[:30]
    r = E.forward_returns(d)
    p = pd.Series(1., index=d.index)
    p.iloc[10] = np.nan
    assert len(E.align(p, r)[0]) == 0
    p.iloc[10] = 0.
    r.iloc[12] = np.nan
    assert len(E.align(p, r)[0]) == 0
    with pytest.raises(ValueError):
        E.validate_bars(d.drop(d.index[8]).reset_index(drop=True), "1d")


def test_missing_rrp_not_zero(monkeypatch, bars):
    t = bars.index[:5]
    def series(file, idx, fn, *args):
        return pd.Series({"fred/WALCL.csv": 1000., "fred/WTREGEN.csv": 30.,
                          "fred/RRPONTSYD.csv": np.nan}[file], index=idx)
    monkeypatch.setattr(S, "series", series)
    assert S.net_liquidity(t).isna().all()


def test_near_cutoff_immediate_stop_is_censored():
    H, L, C = np.full(30, 101.), np.full(30, 100.), np.full(30, 100.5)
    L[15] = 97.
    assert LV.outcome(H, L, C, 15, 100., 2., 1) is None


def test_inner_scaler_cannot_see_validation_features():
    Z1 = np.array([0,1,2,3,4,5], float)[:, None]
    Z2 = Z1.copy()
    Z2[4:] = [[40],[41]]
    a = np.arange(4)
    for z in (Z1, Z2):
        W = M.scale_on(z, a)
        y = z[a, 0]
        beta = M.ridge(W[a], y - y.mean(), 10.)
        assert beta[0] == pytest.approx(.3194382825)


def test_har_standalone_ignores_external_blocks_and_preserves_calendar(bars, monkeypatch):
    monkeypatch.setattr(M, "features", lambda *_: pytest.fail("standalone read external blocks"))
    c = bars.close.copy()
    missing = c.index[600]
    h, y = M.har_inputs(c.drop(missing))
    assert np.isnan(h.loc[missing, "v7"])
    assert np.isnan(h.loc[missing + pd.Timedelta(days=29), "v30"])
    assert np.isnan(y.loc[missing - pd.Timedelta(days=5)])
    f, p = M.standalone_har(c.drop(missing), min_train=365)
    assert len(f) == p["n_persistence"] > 0
    assert np.isfinite(p["r2_vs_persistence"])
    assert missing not in f.index


def test_smoke_entrypoint_and_default_fails_closed(monkeypatch, capsys):
    import run_backtests as R
    monkeypatch.setattr(pd, "read_csv", lambda *_a, **_kw: pytest.fail("data read"))
    with pytest.raises(SystemExit) as exc:
        R.main([])
    assert exc.value.code == 2
    R.main(["--synthetic-smoke"])
    assert '"synthetic_only": true' in capsys.readouterr().out


def test_plot_archived_results_protected(tmp_path, monkeypatch):
    # Nessun dato storico letto: anche un output simile al vecchio archivio
    # deve essere respinto prima di aprire CSV o sovrascrivere un PNG.
    import plot_backtests as P
    from hashlib import sha256
    import json
    d = tmp_path / "archivio"
    d.mkdir()
    (d / "meta.json").write_text(json.dumps({"holdout_start": "2025-12-08"}))
    for f in ("curve.csv", "regole.csv", "curve.png", "regole.png"):
        (d / f).write_bytes(b"synthetic archive unchanged")
    before = {f.name: sha256(f.read_bytes()).hexdigest() for f in d.iterdir()}
    monkeypatch.setattr(pd, "read_csv", lambda *_a, **_kw: pytest.fail("archived CSV read"))
    with pytest.raises(SystemExit) as exc:
        P.main(["--results-dir", str(d)])
    assert exc.value.code == 2
    assert {f.name: sha256(f.read_bytes()).hexdigest() for f in d.iterdir()} == before
    # Anche un vecchio output senza PNG è respinto dai metadati.
    (d / "curve.png").unlink()
    (d / "regole.png").unlink()
    with pytest.raises(SystemExit) as exc:
        P.main(["--results-dir", str(d)])
    assert exc.value.code == 2


def test_har_only_needs_one_daily_export(tmp_path, bars, monkeypatch):
    import run_backtests as R
    import hashlib, json
    train, out = tmp_path / "training", tmp_path / "new_result"
    train.mkdir()
    raw = bars.reset_index(drop=True).to_csv(index=False).encode()
    file = train / "synthetic.csv"
    file.write_bytes(raw)
    monkeypatch.setattr(E, "APPROVED_TRAINING_EXPORTS", {("bitstamp_btcusd", "1d"): (file.name, hashlib.sha256(raw).hexdigest(), "synthetic fixture")})
    monkeypatch.setattr(E, "TRAINING_EXPORT_DIR", None)
    monkeypatch.setattr(M, "features", lambda *_: pytest.fail("external features accessed"))
    R.main(["--har-only", "--training-dir", str(train), "--output-dir", str(out)])
    meta = json.loads((out / "meta.json").read_text())
    assert meta["experiment"] == "har_only" and meta["status"] == "complete"
    forecasts = pd.read_csv(out / "har_standalone_forecasts.csv")
    metrics = pd.read_csv(out / "har_standalone_metrics.csv")
    assert len(forecasts) == metrics.n_persistence.iloc[0] > 0
    assert (pd.to_datetime(forecasts.target_end) - pd.to_datetime(forecasts.decision_at) == pd.Timedelta(days=8)).all()
    # Il runner rifiuta output già esistente e non sovrascrive i risultati.
    with pytest.raises(SystemExit) as exc:
        R.main(["--har-only", "--training-dir", str(train), "--output-dir", str(out)])
    assert exc.value.code == 2
