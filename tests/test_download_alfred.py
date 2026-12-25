"""Aggiornamento incrementale di ALFRED: solo versioni nuove, e la base deve coincidere."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import download_alfred as A  # noqa: E402


@pytest.fixture
def cartella(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "ROOT", tmp_path)
    (tmp_path / "alfred").mkdir()
    r = "date,value,available_at,release_time_verified,vintage\n"
    a, b = "2026-09-01,100,2026-10-10T12:30:00Z,False,2026-10-10\n", "2026-10-01,103,2026-11-10T13:30:00Z,False,2026-11-10\n"
    (tmp_path / "alfred" / "X_vintages.csv").write_text(r + a + "2026-09-01,101,2026-11-10T13:30:00Z,False,2026-11-10\n" + b)
    (tmp_path / "alfred" / "X_first_release.csv").write_text(r + b)
    return tmp_path


def larga(settembre: float) -> pd.DataFrame:
    return pd.DataFrame({"X_20261110": [settembre, 103, None], "X_20261210": [101, 104, 107]}, index=pd.to_datetime(["2026-09-01", "2026-10-01", "2026-11-01"]))


def test_aggiunge_solo_versioni_nuove(cartella, monkeypatch):
    chieste = []
    monkeypatch.setattr(A, "vintage_dates", lambda s: ["2026-10-10", "2026-11-10", "2026-12-10"])
    monkeypatch.setattr(A, "fetch", lambda s, v: chieste.append(v) or larga(101))
    x = A.nuove("X", "08:30")
    assert chieste == [["2026-11-10", "2026-12-10"]]
    n = x[x["vintage"] == "2026-12-10"]
    assert n[["value", "first_release"]].values.tolist() == [[104, False], [107, True]]                  # settembre non è cambiato: nessuna riga
    assert x["first_release"].sum() == 2 and len(x) == 5
    assert str(n["available_at"].iloc[0]) == "2026-12-10 13:30:00+00:00"


def test_base_diversa_si_ferma(cartella, monkeypatch):
    monkeypatch.setattr(A, "vintage_dates", lambda s: ["2026-11-10", "2026-12-10"])
    monkeypatch.setattr(A, "fetch", lambda s, v: larga(150))
    with pytest.raises(RuntimeError, match="non coincide"):
        A.nuove("X", "08:30")


def test_niente_di_nuovo(cartella, monkeypatch):
    monkeypatch.setattr(A, "vintage_dates", lambda s: ["2026-10-10", "2026-11-10"])
    monkeypatch.setattr(A, "fetch", lambda s, v: pytest.fail("nessuna richiesta attesa"))
    assert len(A.nuove("X", "08:30")) == 3
