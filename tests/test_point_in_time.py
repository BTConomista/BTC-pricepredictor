"""Il caricatore del backtest deve essere restrittivo per default (fail-closed)."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from point_in_time import PointInTimeError, asof, load_pit  # noqa: E402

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
