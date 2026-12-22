"""Fonti ufficiali, registro delle revisioni, COT a due uscite e flussi privati: prove senza rete."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import data_store as ds  # noqa: E402
from check_data_quality import ohlc_errors, price_jumps  # noqa: E402
from download_official_sources import iso_week_friday, parse_deficit, parse_repo, parse_tga  # noqa: E402
from download_private_flows import METRICS, parse_etf, parse_kraken  # noqa: E402
from point_in_time import cftc_release  # noqa: E402


def utc(*days):
    return pd.to_datetime(list(days), utc=True)


# ------------------------------------------------------------------ COT
@pytest.mark.parametrize("position,release", [
    ("2026-12-08", "2026-12-11 20:30"),   # ultimo report settimanale: martedì -> venerdì
    ("2026-12-14", "2026-12-16 20:30"),   # dal 14/12: lunedì -> mercoledì
    ("2026-12-16", "2026-12-18 20:30"),   # mercoledì -> venerdì
    ("2026-12-23", "2026-12-30 20:30"),   # Natale: nessuna uscita in calendario -> la successiva
    ("2026-12-30", "2027-01-04 20:30"),   # Capodanno: ritardo ufficiale al lunedì
    ("2027-07-12", "2027-07-14 19:30"),   # ora legale
])
def test_cot_uscite(position, release):
    assert cftc_release(pd.Series(utc(position)))[0].iloc[0] == pd.Timestamp(release, tz="UTC")


# ------------------------------------------------------------------ revisioni
@pytest.fixture
def public(tmp_path, monkeypatch):
    monkeypatch.setattr(ds, "PUBLIC", tmp_path)
    return tmp_path


def series(values, days=("2026-01-01", "2026-02-01", "2026-03-01")):
    d = utc(*days)
    return pd.DataFrame({"date": d, "available_at": d + pd.Timedelta(days=30), "value": values})


def put(df, **kw):
    return ds.write_public("prova", "serie", df, category="tassi", description="prova", **kw)


def test_revisione_registrata_e_valore_aggiornato(public):
    put(series([1.0, 2.0, 3.0]))
    put(series([1.0, 2.5, 3.0]))
    saved = pd.read_csv(public / "prova" / "serie.csv")
    log = pd.read_csv(public / ds.REVISIONS)
    assert saved["value"].tolist() == [1.0, 2.5, 3.0]
    assert log[["file", "date", "column", "old_value", "new_value"]].values.tolist() == [
        ["prova/serie.csv", "2026-02-01", "value", 2.0, 2.5]]


def test_nessuna_revisione_nessun_registro(public):
    put(series([1.0, None, 1 / 3]))
    put(series([1.0, None, 1 / 3]))          # il CSV arrotonda a 10 cifre: non è una revisione
    assert not (public / ds.REVISIONS).exists()


def test_risposta_troncata_non_cancella_lo_storico(public):
    put(series([1.0, 2.0, 3.0]))
    put(series([3.0, 4.0], days=("2026-03-01", "2026-04-01")))
    assert pd.read_csv(public / "prova" / "serie.csv")["value"].tolist() == [1.0, 2.0, 3.0, 4.0]


def test_testo_vuoto_uguale_a_mancante(public):
    df = series([1.0, 2.0, 3.0]).assign(key=["a", "b", "c"], note=["", "x", ""])
    put(df, keys=["date", "key"])
    put(df, keys=["date", "key"])
    assert not (public / ds.REVISIONS).exists()
    put(df.assign(note=["", "y", ""]), keys=["date", "key"])
    assert pd.read_csv(public / ds.REVISIONS)[["key", "old_value", "new_value"]].values.tolist() == [["b", "x", "y"]]


def test_calendario_sostituito_per_intero(public):
    put(series([1.0, 2.0, 3.0]))
    put(series([1.0, 9.0], days=("2026-01-01", "2026-02-15")), replace=True)
    assert pd.read_csv(public / "prova" / "serie.csv")["date"].tolist() == ["2026-01-01", "2026-02-15"]


# ------------------------------------------------------------------ fonti ufficiali
def test_tga_tre_formati_del_rapporto():
    raw = pd.DataFrame([
        ("2010-01-04", "Federal Reserve Account", "100", "90"),
        ("2010-01-04", "Supplementary Financing Program", "5", "5"),
        ("2021-06-01", "Treasury General Account (TGA)", "200", "190"),
        ("2026-12-18", "Treasury General Account (TGA) Opening Balance", None, "300"),
        ("2026-12-18", "Treasury General Account (TGA) Closing Balance", None, "310"),
    ], columns=["record_date", "account_type", "close_today_bal", "open_today_bal"])
    assert parse_tga(raw)["value"].tolist() == [100, 200, 310]


def test_deficit_usa_il_mese_dell_anno_in_corso():
    row = ["MTH", "November"]
    raw = pd.DataFrame([["2026-11-30", *row, "3", "10", "15", "5"], ["2026-11-30", *row, "17", "20", "50", "30"],
                        ["2026-11-30", "MTH", "October", "16", "1", "2", "1"]],
                       columns=["record_date", "record_type_cd", "classification_desc", "print_order_nbr",
                                "current_month_gross_rcpt_amt", "current_month_gross_outly_amt", "current_month_dfct_sur_amt"])
    out = parse_deficit(raw)
    assert out["deficit_usd"].tolist() == [30] and out["date"].iloc[0] == pd.Timestamp("2026-11-01", tz="UTC")


def test_repo_e_reverse_repo_separati():
    ops = pd.DataFrame([("2026-12-22", "Repo", "Results", "Overnight", 7), ("2026-12-22", "Reverse Repo", "Results", "Overnight", 100),
                        ("2026-12-22", "Reverse Repo", "Results", "Term", 50)],
                       columns=["operationDate", "operationType", "auctionStatus", "term", "totalAmtAccepted"])
    out = parse_repo(ops, "Reverse Repo").iloc[0]
    assert (out["value"], out["overnight"], out["n_operations"]) == (150, 100, 2)


def test_settimana_iso_bce():
    assert iso_week_friday(pd.Series(["2026-W51"])).iloc[0] == pd.Timestamp("2026-12-18", tz="UTC")


# ------------------------------------------------------------------ flussi privati
def test_etf_festivi_a_zero_scartati_e_fondi_assenti_vuoti():
    out = parse_etf({"days": [
        {"date": "2026-11-25", "netFlowUsd": 5, "vendorNetFlowUsd": 5, "perEtfUsd": {"IBIT": 5}},
        {"date": "2026-11-26", "netFlowUsd": 0, "vendorNetFlowUsd": 0, "perEtfUsd": {"IBIT": 0}},     # Thanksgiving
        {"date": "2026-11-27", "netFlowUsd": 0, "vendorNetFlowUsd": 0, "perEtfUsd": {"IBIT": -3, "FBTC": 3}}]})
    assert out["date"].dt.day.tolist() == [25, 27]
    assert pd.isna(out.loc[0, "flow_FBTC"]) and out.loc[1, "flow_FBTC"] == 3
    assert out["available_at"].tolist() == utc("2026-11-27 17:00", "2026-11-30 17:00").tolist()


def test_kraken_pagina_vuota_e_open_interest():
    assert parse_kraken({"timestamp": [], "data": [], "more": True}, METRICS["open-interest"]).empty
    out = parse_kraken({"timestamp": [1797966000], "data": [["1", "3", "0.5", "2"]]}, METRICS["open-interest"])
    assert out[["oi_open", "oi_high", "oi_low", "oi_close"]].values.tolist() == [[1, 3, 0.5, 2]]


# ------------------------------------------------------------------ qualità
def test_picco_isolato_e_salto_permanente():
    spikes, jumps = price_jumps(pd.Series([70.0, 71, 0.7, 72, 73, 1825, 1830]))
    assert (spikes, jumps) == ([2], [5])


def test_candela_incoerente():
    d = pd.DataFrame({"open": [10, 10], "high": [12, 9], "low": [9, 8], "close": [11, 8.5]})
    assert ohlc_errors(d).tolist() == [False, True]

# ------------------------------------------------------------------ candele monche
def test_settimana_incompleta_non_esce_come_chiusa():
    """Fonte ferma al lunedì: la settimana è finita sul calendario, ma la candela avrebbe una sola seduta."""
    from build_timeframes import aggregate
    d = pd.Series(pd.bdate_range("2024-01-01", "2024-01-15", tz="UTC"))       # 15/1 = lunedì
    df = pd.DataFrame({"date": d, "available_at": d + pd.Timedelta(hours=22), "value": range(len(d))})
    assert aggregate(df, "1w")["date"].dt.strftime("%m-%d").tolist() == ["01-01", "01-08"]
    ven = df[df["date"] <= pd.Timestamp("2024-01-12", tz="UTC")]              # venerdì: settimana completa
    assert aggregate(ven, "1w")["date"].dt.strftime("%m-%d").tolist() == ["01-01", "01-08"]


def test_serie_sette_giorni_su_sette_richiede_la_domenica():
    from build_timeframes import aggregate
    d = pd.Series(pd.date_range("2024-01-01", "2024-01-13", tz="UTC"))        # sabato
    df = pd.DataFrame({"date": d, "available_at": d + pd.Timedelta(days=1), "value": 1.0})
    assert len(aggregate(df, "1w")) == 1


def test_candela_4h_di_borsa_che_apre_alla_mezzora():
    """La barra 14:30-15:30 chiude il periodo 12-16: quella dopo (15:30-16:30) cade nel periodo successivo."""
    from build_timeframes import aggregate
    d = pd.Series(pd.to_datetime(["2024-01-10 14:30", "2024-01-10 15:30", "2024-01-10 16:30", "2024-01-11 14:30"], utc=True))
    df = pd.DataFrame({"date": d, "available_at": d + pd.Timedelta(minutes=80), "value": 1.0})
    out = aggregate(df, "4h", by_end=pd.Timedelta(hours=1))
    assert out["date"].dt.strftime("%d %H").tolist() == ["10 12", "10 16", "11 12"]
    out = aggregate(df.iloc[:3], "4h", by_end=pd.Timedelta(hours=1))      # ferma alle 17:30: il periodo 16-20 è monco
    assert out["date"].dt.strftime("%d %H").tolist() == ["10 12"]


# ------------------------------------------------------------------ Blockchain.com
def test_mempool_conserva_tutte_le_letture(tmp_path, monkeypatch):
    """Il file giornaliero riassume, ma le letture ogni 15 minuti restano tutte, con l'ora."""
    import download_external as de
    t0 = int(pd.Timestamp("2024-01-01", tz="UTC").timestamp())
    values = [{"x": t0 + 900 * i, "y": i} for i in range(96 * 2 + 5)]          # due giorni interi più un pezzo del terzo
    monkeypatch.setattr(de, "get", lambda *a, **k: type("R", (), {"json": lambda self: {"values": values}})())
    monkeypatch.setattr(de, "ROOT", tmp_path)
    monkeypatch.setattr(de, "CATALOG", [])
    monkeypatch.setattr(de.time, "sleep", lambda s: None)
    (tmp_path / "blockchain_com").mkdir()
    de.blockchain("mempool-size", "onchain_attivita", "Dimensione mempool")
    fine = pd.read_csv(tmp_path / "blockchain_com/mempool-size_15m.csv")
    day = pd.read_csv(tmp_path / "blockchain_com/mempool-size.csv")
    assert len(fine) == len(values) and fine["date"].is_unique and fine["date"][1] == "2024-01-01T00:15:00Z"
    assert day["date"].tolist() == ["2024-01-01", "2024-01-02"]
    assert day["value"].tolist() == [95, 191] and day["value_mean"].tolist() == [47.5, 143.5]
