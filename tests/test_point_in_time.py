"""Il caricatore del backtest deve essere restrittivo per default (fail-closed)."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from point_in_time import PointInTimeError, as_known_at, asof, load_pit  # noqa: E402

T = pd.date_range("2015-01-01", "2024-01-01", freq="7D", tz="UTC")


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_cpi_senza_vintage_rifiutato():
    """Primo test: il CPI rivisto deve essere RIFIUTATO, non accompagnato da un avviso."""
    with pytest.raises(PointInTimeError, match="serve_vintage"):
        load_pit("fred/CPIAUCSL.csv")


@pytest.mark.parametrize("file", ["fred/PAYEMS.csv", "fred/GDPC1.csv", "fred/NFCI.csv"])
@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_altre_serie_riviste_rifiutate(file):
    with pytest.raises(PointInTimeError):
        load_pit(file)


@pytest.mark.parametrize("file", ["coinmetrics/FlowInExNtv.csv", "defillama/defi_tvl_total.csv"])
@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_serie_ricostruite_a_posteriori_rifiutate(file):
    with pytest.raises(PointInTimeError, match="rischio_hindsight"):
        load_pit(file)


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_serie_rivista_senza_vintage_rifiutata():
    with pytest.raises(PointInTimeError, match="rivista_senza_vintage"):
        load_pit("coinmetrics/CapMVRVCur.csv")


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_serie_assente_dal_catalogo_rifiutata():
    with pytest.raises(PointInTimeError, match="assente dal catalogo"):
        load_pit("fred/NON_ESISTE.csv")


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_sblocco_esplorativo_non_passa_dal_join():
    """Anche sbloccato per esplorazione, il CPI non può entrare nel join del backtest."""
    cpi = load_pit("fred/CPIAUCSL.csv", allow={"serve_vintage"})
    with pytest.raises(PointInTimeError):
        asof(cpi, T, ["value"])


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_csv_letto_direttamente_rifiutato_dal_join():
    raw = pd.read_csv(Path(__file__).resolve().parent.parent / "data/external/fred/DGS10.csv")
    raw["available_at"] = pd.to_datetime(raw["date"], utc=True)
    with pytest.raises(PointInTimeError, match="load_pit"):
        asof(raw, T, ["value"])


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_serie_ammessa_passa_senza_valori_dal_futuro():
    dgs = load_pit("fred/DGS10.csv")
    out = asof(dgs, T, ["value"])
    assert (out["available_at"] <= out.index).all()


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_adj_close_scartato_per_default():
    assert "adj_close" not in load_pit("yahoo/_GSPC.csv").columns


# ------------------------------------------------------------------ vintage ALFRED
@pytest.mark.parametrize("sid", ["CPIAUCSL", "CPILFESL", "PAYEMS", "M2SL"])
@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_prima_pubblicazione_ammessa_e_senza_futuro(sid):
    """La serie di prima pubblicazione è point-in-time: ammessa e mai presa dal futuro."""
    df = load_pit(f"alfred/{sid}_first_release.csv")
    out = asof(df, T, ["value"])
    assert out["value"].notna().all()
    assert (out["available_at"] <= out.index).all()


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_tabella_versioni_rifiutata_da_asof():
    """La tabella di tutte le versioni non va unita con asof(): l'ultima riga pubblicata
    può essere la revisione di un mese vecchio, non il mese più recente."""
    with pytest.raises(PointInTimeError, match="vintage"):
        load_pit("alfred/PAYEMS_vintages.csv")


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_as_known_at_usa_la_versione_dell_epoca():
    """Payrolls di marzo 2020 come noti a maggio 2020 = prima stima, non il valore rivisto di oggi."""
    t = pd.Timestamp("2020-05-01", tz="UTC")
    got = as_known_at("alfred/PAYEMS_vintages.csv", [t]).iloc[0]
    assert got["ref_date"] == pd.Timestamp("2020-03-01", tz="UTC")  # aprile esce l'8 maggio
    first = pd.read_csv(Path(__file__).resolve().parent.parent / "data/external/alfred/PAYEMS_first_release.csv")
    assert got["value_lag0"] == first.loc[first["date"] == "2020-03-01", "value"].iloc[0]
    today = pd.read_csv(Path(__file__).resolve().parent.parent / "data/external/fred/PAYEMS.csv")
    assert got["value_lag0"] != today.loc[today["date"] == "2020-03-01", "value"].iloc[0]


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_as_known_at_rifiuta_serie_normali():
    with pytest.raises(PointInTimeError):
        as_known_at("fred/DGS10.csv", T[:3])


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_cpi_usa_uscita_reale_alfred():
    """CPI di gennaio 2015: uscito il 26/02 (la vecchia regola del 20 lo anticipava di 6 giorni)."""
    from point_in_time import first_release_times
    cpi = load_pit("fred/CPIAUCSL.csv", allow={"serve_vintage"}).set_index("date")
    assert cpi.loc[pd.Timestamp("2015-01-01", tz="UTC"), "available_at"] == pd.Timestamp("2015-02-26 13:30", tz="UTC")
    # la disoccupazione esce con i payrolls: stessa data e ora
    un = load_pit("fred/UNRATE.csv", allow={"serve_vintage"}).set_index("date")
    rel = first_release_times("PAYEMS")
    common = un.index.intersection(rel.index)
    assert len(common) > 200 and (un.loc[common, "available_at"] == rel[common]).all()


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_regola_riserva_cpi_mai_in_anticipo():
    from point_in_time import available_at, first_release_times
    rel = first_release_times("CPIAUCSL")
    rule = available_at("fred/CPIAUCSL.csv", pd.Series(rel.index), releases=False)[0]
    assert (rule.values >= rel.values).all()


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_ora_non_verificata_fine_giornata():
    """Con unverified_time='end_of_day' il CPI di gennaio 2015 è noto solo a fine giornata ET."""
    cpi = load_pit("fred/CPIAUCSL.csv", allow={"serve_vintage"}, unverified_time="end_of_day").set_index("date")
    assert cpi.loc[pd.Timestamp("2015-01-01", tz="UTC"), "available_at"] == pd.Timestamp("2015-02-27 05:00", tz="UTC")
    fr = load_pit("alfred/CPIAUCSL_first_release.csv", unverified_time="end_of_day")
    assert not fr["release_time_verified"].any()
    with pytest.raises(ValueError):
        load_pit("fred/DGS10.csv", unverified_time="sbagliato")


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_as_known_at_trimestrale_e_settimanale():
    t = [pd.Timestamp("2020-09-01", tz="UTC")]
    g = as_known_at("alfred/GDPC1_vintages.csv", t, lags=(0, 4)).iloc[0]
    assert g["ref_date"] == pd.Timestamp("2020-04-01", tz="UTC")        # Q2 2020, uscito a fine luglio
    assert g["value_lag0"] < g["value_lag4"]                            # PIL reale sotto l'anno prima
    c = as_known_at("alfred/ICSA_vintages.csv", t, lags=(0, 52)).iloc[0]
    assert c["value_lag0"] > 4 * c["value_lag52"]                       # claims del 2020 contro il 2019


@pytest.mark.skip(reason="Fixture storica FRED/ALFRED/Yahoo/Binance/vendor non autorizzata; sostituire con fonte e finestra autorizzate")
def test_binance_funding_e_open_interest():
    fr = load_pit("binance/funding_btcusdt.csv")
    assert (fr["available_at"] - fr["date"] == pd.to_timedelta(fr["interval_hours"], unit="h")
            + (fr["available_at"] - fr["available_at"].dt.floor("h"))).all()
    oi = load_pit("binance/metrics_btcusdt_4h.csv")
    assert oi["n_obs"].max() == 48 and (oi["open_interest_btc"].dropna() > 0).all()


def test_stima_funding_formula_binance():
    """Premium costante: 0 -> tasso d'interesse 0,01%; +0,2% -> premium + clamp(-0,19%) = 0,15%."""
    from download_binance import estimate_funding
    t0 = pd.Timestamp("2026-01-01", tz="UTC")
    times = pd.date_range(t0, periods=480, freq="1min")
    starts = pd.Series([t0])
    for p, expected in [(0.0, 0.0001), (0.002, 0.0015), (-0.01, -0.003)]:
        prem = pd.DataFrame({"open_time": times.as_unit("ms").asi8, "open": p, "high": p, "low": p, "close": p})
        assert abs(estimate_funding(prem, starts).iloc[0] - expected) < 1e-12
    assert estimate_funding(prem.iloc[:400], starts).isna().all()   # periodo incompleto: nessuna stima
    skewed = prem.copy()
    skewed[["open", "high", "low", "close"]] = 0.002
    skewed.loc[479, ["open", "high", "low", "close"]] = 0.012
    missing_first = skewed.iloc[1:]
    expected = 0.002 + 0.01 * 480 / sum(range(2, 481)) - 0.0005
    assert abs(estimate_funding(missing_first, starts).iloc[0] - expected) < 1e-12
    dup = pd.concat([missing_first, missing_first.iloc[:1]], ignore_index=True)
    assert estimate_funding(dup, starts).isna().all()


def test_aggregazione_timeframe():
    """Settimana dal lunedì, mensile dal giorno 1, 4h per fine candela, solo periodi chiusi e coperti dai dati."""
    from build_timeframes import aggregate
    d = pd.DataFrame({"date": pd.date_range("2024-01-05", "2024-01-16", freq="D", tz="UTC")})
    d["value"] = range(len(d))
    d["available_at"] = d["date"] + pd.Timedelta(days=1)
    w = aggregate(d, "1w").set_index("date")
    # la settimana del 15 è finita, ma i dati si fermano a martedì 16: non è una candela completa
    assert list(w.index.strftime("%Y-%m-%d")) == ["2024-01-01", "2024-01-08"]
    assert w.loc["2024-01-08", "open"] == 3 and w.loc["2024-01-08", "close"] == 9
    assert w.loc["2024-01-08", "n"] == 7
    assert w.loc["2024-01-08", "available_at"] == pd.Timestamp("2024-01-15", tz="UTC")
    # candele orarie di New York (14:30-15:30, 15:30-16:30 UTC): la seconda finisce nella barra 16-20
    h = pd.DataFrame({"date": pd.to_datetime(["2024-01-08 14:30", "2024-01-08 15:30", "2024-01-09 14:30"], utc=True),
                      "open": [1.0, 2.0, 3.0], "high": [1.5, 2.5, 3.5], "low": [0.5, 1.5, 2.5], "close": [1.2, 2.2, 3.2],
                      "volume": [10, 20, 30]})
    h["available_at"] = h["date"] + pd.Timedelta(minutes=80)
    b = aggregate(h, "4h", by_end=pd.Timedelta(hours=1))
    assert list(b["date"].dt.hour) == [12, 16, 12] and list(b["close"]) == [1.2, 2.2, 3.2]
    # periodo non ancora chiuso: non si salva
    now = pd.Timestamp.now(tz="UTC").floor("D")
    cur = pd.DataFrame({"date": [now], "value": [1.0], "available_at": [now + pd.Timedelta(hours=1)]})
    assert aggregate(cur, "1M").empty


def test_timeframe_never_available_before_period_end():
    from build_timeframes import aggregate
    d = pd.DataFrame({
        "date": pd.to_datetime(["2024-12-13T21:00:00Z"], utc=True),
        "value": [7.0],
        "available_at": pd.to_datetime(["2024-12-13T22:20:00Z"], utc=True),
    })
    for scope, expected in (("4h", "2024-12-14"), ("1w", "2024-12-16"), ("1M", "2025-01-01")):
        row = aggregate(d, scope).iloc[0]
        assert row.available_at == pd.Timestamp(expected, tz="UTC")
    d["available_at"] = pd.to_datetime(["2024-12-14T01:00:00Z"], utc=True)
    assert aggregate(d, "4h").iloc[0].available_at == pd.Timestamp("2024-12-14 01:00", tz="UTC")


def test_legacy_timeframe_and_funding_are_safe_by_default(tmp_path, monkeypatch):
    import point_in_time as pit
    path = "timeframes/synthetic/funding_btcusdt_1d.csv"
    (tmp_path / path).parent.mkdir(parents=True)
    (tmp_path / path).write_text(
        "date,available_at,funding_rate_sum,is_estimate,coverage_status\n"
        "2026-12-09,2026-12-09T16:00:00Z,0.001,False,complete\n"
        "2026-12-10,2026-12-11T00:00:00Z,0.002,True,complete\n"
    )
    monkeypatch.setattr(pit, "ROOT", tmp_path)
    monkeypatch.setattr(pit, "_CATALOG_CACHE", {path: "ok"})
    clean = pit.load_pit(path)
    assert len(clean) == 1
    assert clean.iloc[0].available_at == pd.Timestamp("2026-12-10", tz="UTC")
    risky = pit.load_pit(path, include_estimates=True)
    assert len(risky) == 2 and risky.attrs["pit_status"] == "rischio_hindsight"


def test_alfred_end_of_day_respects_dst():
    from point_in_time import _end_of_et_day
    avail = pd.Series(pd.to_datetime(["2025-03-09T16:00:00Z", "2025-11-02T16:00:00Z"], utc=True))
    result = _end_of_et_day(avail, pd.Series([True, True]))
    assert list(result.dt.hour) == [4, 5]


def test_yahoo_hourly_reports_failed_ticker_without_hiding_success(tmp_path, monkeypatch):
    import json
    import download_intraday as intraday
    (tmp_path / "catalog.csv").write_text("source,series\nyahoo,GOOD\nyahoo,BAD\n")
    monkeypatch.setattr(intraday, "ROOT", tmp_path)
    monkeypatch.setattr(intraday.time, "sleep", lambda _: None)

    def update(ticker):
        if ticker == "BAD":
            raise ValueError("provider unavailable")
        return 12, 0, 0

    monkeypatch.setattr(intraday, "update", update)
    report = tmp_path / "coverage.json"
    assert intraday.main(report=report) == 1
    assert {row["ticker"]: row["status"] for row in json.loads(report.read_text())} == {
        "GOOD": "verified_no_new", "BAD": "unverified",
    }
