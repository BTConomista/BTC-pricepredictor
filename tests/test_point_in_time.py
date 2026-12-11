"""Il caricatore del backtest deve essere restrittivo per default (fail-closed)."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from point_in_time import PointInTimeError, as_known_at, asof, load_pit  # noqa: E402

T = pd.date_range("2015-01-01", "2024-01-01", freq="7D", tz="UTC")


def test_cpi_senza_vintage_rifiutato():
    """Primo test: il CPI rivisto deve essere RIFIUTATO, non accompagnato da un avviso."""
    with pytest.raises(PointInTimeError, match="serve_vintage"):
        load_pit("fred/CPIAUCSL.csv")


@pytest.mark.parametrize("file", ["fred/PAYEMS.csv", "fred/GDPC1.csv", "fred/NFCI.csv"])
def test_altre_serie_riviste_rifiutate(file):
    with pytest.raises(PointInTimeError):
        load_pit(file)


@pytest.mark.parametrize("file", ["coinmetrics/FlowInExNtv.csv", "defillama/defi_tvl_total.csv"])
def test_serie_ricostruite_a_posteriori_rifiutate(file):
    with pytest.raises(PointInTimeError, match="rischio_hindsight"):
        load_pit(file)


def test_serie_rivista_senza_vintage_rifiutata():
    with pytest.raises(PointInTimeError, match="rivista_senza_vintage"):
        load_pit("coinmetrics/CapMVRVCur.csv")


def test_serie_assente_dal_catalogo_rifiutata():
    with pytest.raises(PointInTimeError, match="assente dal catalogo"):
        load_pit("fred/NON_ESISTE.csv")


def test_sblocco_esplorativo_non_passa_dal_join():
    """Anche sbloccato per esplorazione, il CPI non può entrare nel join del backtest."""
    cpi = load_pit("fred/CPIAUCSL.csv", allow={"serve_vintage"})
    with pytest.raises(PointInTimeError):
        asof(cpi, T, ["value"])


def test_csv_letto_direttamente_rifiutato_dal_join():
    raw = pd.read_csv(Path(__file__).resolve().parent.parent / "data/external/fred/DGS10.csv")
    raw["available_at"] = pd.to_datetime(raw["date"], utc=True)
    with pytest.raises(PointInTimeError, match="load_pit"):
        asof(raw, T, ["value"])


def test_serie_ammessa_passa_senza_valori_dal_futuro():
    dgs = load_pit("fred/DGS10.csv")
    out = asof(dgs, T, ["value"])
    assert (out["available_at"] <= out.index).all()


def test_adj_close_scartato_per_default():
    assert "adj_close" not in load_pit("yahoo/_GSPC.csv").columns


# ------------------------------------------------------------------ vintage ALFRED
@pytest.mark.parametrize("sid", ["CPIAUCSL", "CPILFESL", "PAYEMS", "M2SL"])
def test_prima_pubblicazione_ammessa_e_senza_futuro(sid):
    """La serie di prima pubblicazione è point-in-time: ammessa e mai presa dal futuro."""
    df = load_pit(f"alfred/{sid}_first_release.csv")
    out = asof(df, T, ["value"])
    assert out["value"].notna().all()
    assert (out["available_at"] <= out.index).all()


def test_tabella_versioni_rifiutata_da_asof():
    """La tabella di tutte le versioni non va unita con asof(): l'ultima riga pubblicata
    può essere la revisione di un mese vecchio, non il mese più recente."""
    with pytest.raises(PointInTimeError, match="vintage"):
        load_pit("alfred/PAYEMS_vintages.csv")


def test_as_known_at_usa_la_versione_dell_epoca():
    """Payrolls di marzo 2020 come noti a maggio 2020 = prima stima, non il valore rivisto di oggi."""
    t = pd.Timestamp("2020-05-01", tz="UTC")
    got = as_known_at("alfred/PAYEMS_vintages.csv", [t]).iloc[0]
    assert got["ref_date"] == pd.Timestamp("2020-03-01", tz="UTC")  # aprile esce l'8 maggio
    first = pd.read_csv(Path(__file__).resolve().parent.parent / "data/external/alfred/PAYEMS_first_release.csv")
    assert got["value_lag0"] == first.loc[first["date"] == "2020-03-01", "value"].iloc[0]
    today = pd.read_csv(Path(__file__).resolve().parent.parent / "data/external/fred/PAYEMS.csv")
    assert got["value_lag0"] != today.loc[today["date"] == "2020-03-01", "value"].iloc[0]


def test_as_known_at_rifiuta_serie_normali():
    with pytest.raises(PointInTimeError):
        as_known_at("fred/DGS10.csv", T[:3])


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


def test_regola_riserva_cpi_mai_in_anticipo():
    from point_in_time import available_at, first_release_times
    rel = first_release_times("CPIAUCSL")
    rule = available_at("fred/CPIAUCSL.csv", pd.Series(rel.index), releases=False)[0]
    assert (rule.values >= rel.values).all()


def test_ora_non_verificata_fine_giornata():
    """Con unverified_time='end_of_day' il CPI di gennaio 2015 è noto solo a fine giornata ET."""
    cpi = load_pit("fred/CPIAUCSL.csv", allow={"serve_vintage"}, unverified_time="end_of_day").set_index("date")
    assert cpi.loc[pd.Timestamp("2015-01-01", tz="UTC"), "available_at"] == pd.Timestamp("2015-02-27 05:00", tz="UTC")
    fr = load_pit("alfred/CPIAUCSL_first_release.csv", unverified_time="end_of_day")
    assert not fr["release_time_verified"].any()
    with pytest.raises(ValueError):
        load_pit("fred/DGS10.csv", unverified_time="sbagliato")


def test_as_known_at_trimestrale_e_settimanale():
    t = [pd.Timestamp("2020-09-01", tz="UTC")]
    g = as_known_at("alfred/GDPC1_vintages.csv", t, lags=(0, 4)).iloc[0]
    assert g["ref_date"] == pd.Timestamp("2020-04-01", tz="UTC")        # Q2 2020, uscito a fine luglio
    assert g["value_lag0"] < g["value_lag4"]                            # PIL reale sotto l'anno prima
    c = as_known_at("alfred/ICSA_vintages.csv", t, lags=(0, 52)).iloc[0]
    assert c["value_lag0"] > 4 * c["value_lag52"]                       # claims del 2020 contro il 2019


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
