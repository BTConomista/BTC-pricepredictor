"""Regressioni sintetiche, nessun accesso a dati reali, feed o holdout."""
from pathlib import Path
import sys

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import data_store as ds
import point_in_time as pit
from build_timeframes import aggregate
from download_polymarket import save_market_metadata


def utc(s):
    return pd.Timestamp(s, tz="UTC")


def frame(days):
    d = pd.to_datetime(days, utc=True)
    return pd.DataFrame({"date": d, "available_at": d + pd.Timedelta(days=1), "value": 100.})


@pytest.fixture
def temp_catalog(tmp_path, monkeypatch):
    public = tmp_path / "external"
    private = tmp_path / "private"
    public.mkdir()
    private.mkdir()
    monkeypatch.setattr(ds, "PUBLIC", public)
    monkeypatch.setattr(ds, "PRIVATE", private)
    monkeypatch.setattr(ds, "PRIVATE_CATALOG", private / "catalog.csv")
    monkeypatch.setattr(pit, "ROOT", public)
    monkeypatch.setattr(pit, "_CATALOG_CACHE", None)
    (public / "catalog.csv").write_text("file,pit_status\n")
    return public, private


def test_partial_response_preserves_values_columns_and_availability(temp_catalog):
    public, _ = temp_catalog
    old = frame(["2026-01-01", "2026-01-02"]).assign(note=["a", "b"], price=[1., 2.])
    new = frame(["2026-01-01"]).assign(value=[None], note=["  "])
    new["available_at"] = utc("2026-03-01")
    out = ds.keep_history("prova/value.csv", old, new, ["date"])
    assert out["value"].tolist() == [100., 100.]
    assert out["note"].tolist() == ["a", "b"]
    assert out["price"].tolist() == [1., 2.]
    assert out["available_at"].tolist() == old["available_at"].tolist()
    assert not (public / ds.REVISIONS).exists()


def test_revision_log_blocks_existing_ok_status(temp_catalog, monkeypatch):
    public, _ = temp_catalog
    f = "prova/value.csv"
    old = frame(["2026-01-01"])
    new = old.assign(value=[105.])
    out = ds.keep_history(f, old, new, ["date"])
    log = pd.read_csv(public / ds.REVISIONS)
    assert log[["old_value", "new_value"]].values.tolist() == [[100., 105.]]
    (public / "prova").mkdir()
    ds._fmt(out).to_csv(public / f, index=False)
    monkeypatch.setattr(pit, "_CATALOG_CACHE", {f: "ok"})
    with pytest.raises(pit.PointInTimeError, match="rivista_senza_vintage"):
        pit.load_pit(f)
    exploratory = pit.load_pit(f, allow={"rivista_senza_vintage"})
    with pytest.raises(pit.PointInTimeError):
        pit.asof(exploratory, [utc("2026-01-03")], ["value"])


def test_polymarket_legacy_blocked_and_new_snapshots_only_at_capture(temp_catalog):
    public, private = temp_catalog
    rel = "polymarket/markets.csv"
    old = pd.DataFrame({"market_id":["1", "2"], "date":[utc("2024-01-01")]*2,
                        "available_at":[utc("2024-01-01")]*2, "closed":[True, True],
                        "closed_time":[utc("2024-01-11")]*2, "resolved_0":[1., 0.],
                        "volume":[1000., 500.]})
    ds.write_private(rel, old, source="polymarket", category="test",
                     description="legacy", rights="synthetic", availability_rule="legacy")
    before = (private / rel).read_bytes()
    with pytest.raises(pit.PointInTimeError, match="NON point-in-time"):
        pit.load_pit("private/" + rel)
    fresh = old.assign(volume=[900., 500.])
    save_market_metadata(fresh, {"1"}, old, utc("2024-01-12"))
    updated = ds.read(private / rel)
    save_market_metadata(fresh.assign(volume=[1100., 500.]), {"1"}, updated, utc("2024-01-13"))
    assert (private / "polymarket/markets_legacy_unverified.csv").read_bytes() == before
    raw = pit.load_pit("private/polymarket/markets_snapshots.csv")
    assert raw["market_id"].astype(str).tolist() == ["1", "1"]
    as_known = pit.asof(raw, [utc("2024-01-03"), utc("2024-01-12"), utc("2024-01-13")], ["resolved_0", "volume"])
    assert pd.isna(as_known.iloc[0]["resolved_0"])
    assert as_known["volume"].iloc[1:].tolist() == [900., 1100.]
    assert (private / rel).exists()


def test_continuous_gap_flagged_and_complete_period_retained():
    dates = pd.date_range("2026-01-05", "2026-01-18", tz="UTC").difference([utc("2026-01-08")])
    data = frame(dates)
    result = aggregate(data, "1w", calendar="continuous", step=pd.Timedelta(days=1))
    assert result["n"].tolist() == [6, 7]
    assert result["coverage_status"].tolist() == ["gap", "complete"]


def test_calendar_holiday_not_confused_with_gap():
    holiday = utc("2026-01-19")
    dates = pd.bdate_range("2026-01-19", "2026-01-30", tz="UTC").difference([holiday, utc("2026-01-28")])
    data = frame(dates)
    result = aggregate(data, "1w", calendar="weekdays", step=pd.Timedelta(days=1), holidays={holiday})
    assert result["n"].tolist() == [4, 4]
    assert result["coverage_status"].tolist() == ["complete", "gap"]
    assert set(aggregate(data, "1w")["coverage_status"]) == {"calendar_unverified"}


def test_legacy_timeframe_and_gap_fail_closed(temp_catalog, monkeypatch):
    public, _ = temp_catalog
    f = "timeframes/test/value_1w.csv"
    (public / f).parent.mkdir(parents=True)
    rows = frame(["2026-01-05", "2026-01-12"])
    ds._fmt(rows).to_csv(public / f, index=False)
    monkeypatch.setattr(pit, "_CATALOG_CACHE", {f:"ok"})
    with pytest.raises(pit.PointInTimeError, match="senza verifica"):
        pit.load_pit(f)
    rows["coverage_status"] = ["gap", "complete"]
    ds._fmt(rows).to_csv(public / f, index=False)
    assert pit.load_pit(f)["coverage_status"].tolist() == ["complete"]


def test_blockchain_hard_block_even_if_old_catalog_says_ok(temp_catalog, monkeypatch):
    public, _ = temp_catalog
    files = ("blockchain_com/market-cap.csv", "timeframes/blockchain_com/market-cap_1w.csv")
    monkeypatch.setattr(pit, "_CATALOG_CACHE", {f:"ok" for f in files})
    for f in files:
        with pytest.raises(pit.PointInTimeError, match="quarantena"):
            pit.load_pit(f, allow={"ok", "rischio_hindsight"})


def test_verified_week_ends_on_holiday():
    data = frame(pd.bdate_range("2026-01-19", "2026-01-22", tz="UTC"))
    result = aggregate(data, "1w", calendar="weekdays", step=pd.Timedelta(days=1),
                       holidays={utc("2026-01-23")})
    assert result["coverage_status"].tolist() == ["complete"]


def test_new_field_on_old_date_is_not_unlogged(temp_catalog):
    public, _ = temp_catalog
    old = frame(["2026-01-01"])
    new = old.assign(value_mean=[5.])
    ds.keep_history("prova/value.csv", old, new, ["date"])
    assert pd.read_csv(public / ds.REVISIONS)["column"].tolist() == ["value_mean"]


def test_pit_requires_catalog_and_rejects_revised_or_untracked_data(temp_catalog, monkeypatch):
    public, _ = temp_catalog
    monkeypatch.setattr(pit, "_CATALOG_CACHE", {"prova/revised.csv":"rivista_senza_vintage",
                                              "prova/hindsight.csv":"rischio_hindsight"})
    for f in ("prova/unknown.csv", "prova/revised.csv", "prova/hindsight.csv"):
        with pytest.raises(pit.PointInTimeError):
            pit.load_pit(f)
    with pytest.raises(pit.PointInTimeError, match="load_pit"):
        pit.asof(frame(["2026-01-01"]), [utc("2026-01-03")], ["value"])


def test_pit_adj_close_not_default_and_vintage_as_known_at(temp_catalog, monkeypatch):
    public, _ = temp_catalog
    d = public / "prova"
    d.mkdir()
    f = "prova/price.csv"
    ds._fmt(frame(["2026-01-01"]).assign(adj_close=[95.])).to_csv(public/f, index=False)
    vintage = "prova/vintages.csv"
    v = pd.DataFrame({"date":[utc("2026-01-01"), utc("2026-01-01"), utc("2026-02-01")],
                      "available_at":[utc("2026-02-01"), utc("2026-03-01"), utc("2026-03-01")],
                      "value":[10., 11., 20.]})
    ds._fmt(v).to_csv(public/vintage, index=False)
    monkeypatch.setattr(pit, "_CATALOG_CACHE", {f:"ok", vintage:"vintage"})
    assert "adj_close" not in pit.load_pit(f)
    with pytest.raises(pit.PointInTimeError, match="vintage"):
        pit.load_pit(vintage)
    got = pit.as_known_at(vintage, [utc("2026-02-10"), utc("2026-03-10")], lags=(0, 1))
    assert got["value_lag0"].tolist() == [10., 20.]
    assert pd.isna(got["value_lag1"].iloc[0]) and got["value_lag1"].iloc[1] == 11.


def test_interi_grandi_scritti_per_esteso(tmp_path):
    """Una riga mancante rende decimale la colonna: gli importi non devono perdere cifre ne' cambiare forma."""
    d = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-02"], utc=True), "usd": [1004739446200.0, None],
                      "misto": [1004739446200.5, 1.0], "piccolo": [5.0, None]})
    ds._fmt(d).to_csv(tmp_path / "x.csv", index=False, float_format="%.10g")
    assert (tmp_path / "x.csv").read_text().splitlines()[1:] == ["2026-01-01,1004739446200,1.004739446e+12,5", "2026-01-02,,1,"]
