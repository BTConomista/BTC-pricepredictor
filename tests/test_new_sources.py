"""Test delle fonti aggiunte a dicembre 2026: calendario, archivio dati, controllo di aggiornamento,
parsing di Polymarket e Binance, caricamento point-in-time dei dati privati (su cartelle temporanee)."""

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import data_store  # noqa: E402
import point_in_time as pit  # noqa: E402
from build_private_features import subsidy  # noqa: E402
from check_freshness import assess  # noqa: E402
from download_binance_extra import bookdepth_hourly  # noqa: E402
from download_deribit import expiry_of, max_pain  # noqa: E402
from download_polymarket import parse_level  # noqa: E402
from download_public_macro import cme_expiry, last_friday, nyse_holidays  # noqa: E402


# ------------------------------------------------------------------ calendario
def test_ultimo_venerdi():
    assert last_friday(2026, 12) == date(2026, 12, 25)
    assert last_friday(2024, 3) == date(2024, 3, 29)


@pytest.mark.parametrize("y,m,expected", [
    (2024, 3, date(2024, 3, 28)),     # Venerdì Santo: si anticipa al giovedì
    (2026, 12, date(2026, 12, 24)),   # Natale di venerdì
    (2025, 12, date(2025, 12, 24)),   # Santo Stefano (Londra) di venerdì, Natale giovedì
    (2026, 11, date(2026, 11, 27)),   # venerdì dopo il Ringraziamento: giorno lavorativo
])
def test_scadenza_cme_festivi(y, m, expected):
    assert cme_expiry(y, m) == expected


def test_juneteenth_dal_2022():
    assert not any(n == "Juneteenth" for _, n in nyse_holidays(2021))
    assert (date(2022, 6, 20), "Juneteenth") in nyse_holidays(2022)   # 19 giugno di domenica: lunedì


def test_scadenza_deribit_dal_nome():
    assert expiry_of("BTC-27MAR26-50000-C") == pd.Timestamp("2026-03-27 08:00", tz="UTC")
    assert expiry_of("BTC-PERPETUAL") is None


def test_max_pain():
    # a 100 nessuna opzione paga; a 90 pagano le put, a 110 le call
    g = pd.DataFrame({"strike": [90.0, 100.0, 110.0, 90.0, 100.0, 110.0], "is_call": [True] * 3 + [False] * 3,
                      "oi": [0.0, 10.0, 0.0, 0.0, 10.0, 0.0]})
    assert max_pain(g) == 100.0


# ------------------------------------------------------------------ archivio
def test_append_new_non_riscrive():
    old = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-02"], utc=True), "available_at":
                        pd.to_datetime(["2026-01-02", "2026-01-03"], utc=True), "v": [1.0, 2.0]})
    new = pd.DataFrame({"date": pd.to_datetime(["2026-01-02", "2026-01-03"], utc=True), "available_at":
                        pd.to_datetime(["2026-01-03", "2026-01-04"], utc=True), "v": [99.0, 3.0]})
    out, n = data_store.append_new(old, new)
    assert n == 1
    assert out.set_index("date")["v"].tolist() == [1.0, 2.0, 3.0]   # il 2/1 resta quello già salvato


def test_controllo_available_at():
    df = pd.DataFrame({"date": pd.to_datetime(["2026-01-10"], utc=True),
                       "available_at": pd.to_datetime(["2026-01-01"], utc=True)})
    with pytest.raises(ValueError, match="precede"):
        data_store._check(df, "x")
    data_store._check(df, "x", known_in_advance=True)   # calendari noti in anticipo
    with pytest.raises(ValueError, match="mancante"):
        data_store._check(df.assign(available_at=pd.NaT), "x", known_in_advance=True)


# ------------------------------------------------------------------ dati privati e point-in-time
@pytest.fixture
def private_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(data_store, "PRIVATE", tmp_path)
    monkeypatch.setattr(data_store, "PRIVATE_CATALOG", tmp_path / "catalog.csv")
    monkeypatch.setattr(pit, "_CATALOG_CACHE", None)
    yield tmp_path
    pit._CATALOG_CACHE = None


def _series(n=5, start="2026-01-01"):
    d = pd.date_range(start, periods=n, freq="D", tz="UTC")
    return pd.DataFrame({"date": d, "available_at": d + pd.Timedelta(days=1), "value": np.arange(n, dtype=float)})


def test_privato_scritto_fuori_dal_repo_e_caricabile(private_dir):
    row = data_store.write_private("prova/serie.csv", _series(), source="prova", category="prezzi",
                                   description="test", rights="test", availability_rule="fine giornata")
    assert row["file"] == "private/prova/serie.csv"
    assert (private_dir / ".gitignore").read_text().strip() == "*"
    df = pit.load_pit("private/prova/serie.csv")
    assert len(df) == 5 and df.attrs["pit_status"] == "ok"


def test_privato_rivisto_rifiutato(private_dir):
    data_store.write_private("prova/rivista.csv", _series(), source="prova", category="liquidita",
                             description="test", rights="test", availability_rule="x", revised=True)
    with pytest.raises(pit.PointInTimeError, match="rivista_senza_vintage"):
        pit.load_pit("private/prova/rivista.csv")


def test_privato_assente_dal_catalogo_rifiutato(private_dir):
    with pytest.raises(pit.PointInTimeError, match="assente dal catalogo"):
        pit.load_pit("private/nessuno.csv")


# ------------------------------------------------------------------ controllo di aggiornamento
def test_freshness_giornaliero(private_dir):
    data_store.write_private("prova/giorni.csv", _series(30, "2026-11-01"), source="prova", category="prezzi",
                             description="t", rights="t", availability_rule="t")
    late = assess("private/prova/giorni.csv", pd.Timestamp("2026-12-15", tz="UTC"))
    assert late["stato"] == "in ritardo"
    ok = assess("private/prova/giorni.csv", pd.Timestamp("2026-12-01 12:00", tz="UTC"))
    assert ok["stato"] == "aggiornato"


def test_freshness_giorni_lavorativi(private_dir):
    d = pd.bdate_range("2026-11-02", "2026-12-11", tz="UTC")   # ultimo dato venerdì 11/12
    df = pd.DataFrame({"date": d, "available_at": d + pd.Timedelta(hours=20), "value": 1.0})
    data_store.write_private("prova/borsa.csv", df, source="prova", category="tassi", description="t",
                             rights="t", availability_rule="t")
    # lunedì sera: il dato di lunedì non è ancora uscito, quello di venerdì sì -> aggiornato
    assert assess("private/prova/borsa.csv", pd.Timestamp("2026-12-14 18:00", tz="UTC"))["stato"] == "aggiornato"
    assert assess("private/prova/borsa.csv", pd.Timestamp("2026-12-17 18:00", tz="UTC"))["stato"] == "in ritardo"


def test_freshness_file_mancante():
    assert assess("private/non/esiste.csv", pd.Timestamp("2026-12-15", tz="UTC"))["stato"] == "file mancante"


# ------------------------------------------------------------------ parsing
@pytest.mark.parametrize("kind,title,question,expected", [
    ("hit_mensile", "↑ 100,000", "Will Bitcoin reach $100,000 in November?", ("su", 100000.0, None)),
    ("hit_mensile", "↓ 77,500", "Will Bitcoin dip to $77,500 in November?", ("giu", None, 77500.0)),
    ("hit_mensile", "$70,000", "Will Bitcoin reach $70,000 in October?", ("su", 70000.0, None)),
    ("sopra_soglia", "47,000", "Bitcoin above 47,000 on December 15?", ("sopra", 47000.0, None)),
    ("fasce_prezzo", "86,000-88,000", "Bitcoin price on December 22?", ("fascia", 86000.0, 88000.0)),
    ("fasce_prezzo", "<80,000", "Bitcoin price on December 22?", ("fascia", None, 80000.0)),
    ("fasce_prezzo", ">100,000", "Bitcoin price on December 22?", ("fascia", 100000.0, None)),
])
def test_polymarket_livelli(kind, title, question, expected):
    assert parse_level(kind, title, question) == expected


def test_bookdepth_orario():
    raw = "timestamp,percentage,depth,notional\n" + "\n".join(
        f"2026-01-01 00:{m:02d}:00,{p},{abs(p)},{abs(p) * 1000 + (10 if p > 0 else 0)}"
        for m in (0, 30) for p in (-5, -2, -1, 1, 2, 5))
    out = bookdepth_hourly(raw)
    assert len(out) == 1 and out["n_snapshots"].iloc[0] == 2
    assert out["bid_1pct_usd"].iloc[0] == 1000 and out["ask_1pct_usd"].iloc[0] == 1010
    assert out["imbalance_1pct"].iloc[0] == pytest.approx(-10 / 2010)


def test_sussidio_per_altezza():
    assert subsidy(pd.Series([0, 209_999, 210_000, 840_000])).tolist() == [50.0, 50.0, 25.0, 3.125]
