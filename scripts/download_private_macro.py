"""Macro con licenza personale, dati di terzi o permesso richiesto: dati PRIVATI (data/private/, mai nel repository).

- atlanta_mpt   Atlanta Fed Market Probability Tracker (opzioni CME sui SOFR a 3 mesi): probabilità di taglio/rialzo
                e tasso atteso per finestra trimestrale, dal 2023-03. Licenza nel file: "Use of this data is
                permitted for personal and educational purposes only."
- sf_usmpd      SF Fed U.S. Monetary Policy Event-Study Database: variazioni di tassi, Treasury, S&P 500, dollaro
                intorno a comunicati FOMC, conferenze stampa e verbali (dati di mercato Refinitiv/CME: di terzi)
- boj_m2        Banca del Giappone, M2 (consistenze medie, 100 milioni di yen), dal 2003-04: il riuso
                commerciale richiede permesso
- ercot_dam     ERCOT, prezzi day-ahead orari degli hub del Texas (HB_WEST: area dei grandi miner), media
                giornaliera e massimo; noti il giorno prima (mercato day-ahead), dal 2010
- m2_globale    M2 USA (Fed H.6) + area euro (BCE) + Giappone (BoJ) in dollari ai cambi medi H.10 del mese;
                la Cina è esclusa (nessuna fonte gratuita con diritti chiari). Privato perché usa la BoJ

Ogni serie va aggiornata OGNI GIORNO con il resto (i file sorgente sono piccoli; il controllo costa poco).

Uso:  python3 download_private_macro.py [--only atlanta_mpt,sf_usmpd,boj_m2,ercot_dam,m2_globale]
"""
from __future__ import annotations

import argparse
import io
import re
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from data_store import PUBLIC, now_utc, write_private  # noqa: E402

ET, CT, JST = "America/New_York", "America/Chicago", "Asia/Tokyo"
S = requests.Session()
S.headers["User-Agent"] = "research-data-client/1.0"


def get(url: str, params: dict | None = None, timeout: int = 180) -> requests.Response:
    for attempt in range(5):
        try:
            r = S.get(url, params=params, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(3 + 4 * attempt)
                continue
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(3 + 4 * attempt)
    raise RuntimeError(url)


def local(ts: pd.Series, tz: str) -> pd.Series:
    return pd.to_datetime(ts).dt.tz_localize(tz, ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC")


# ------------------------------------------------------------------ Atlanta Fed MPT
MPT_URL = ("https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/"
           "market-probability-tracker/mpt_histdata.xlsx")


def atlanta_mpt() -> None:
    raw = get(MPT_URL).content
    lic = zipfile.ZipFile(io.BytesIO(raw))
    text = " ".join(lic.read(n).decode("utf8", "ignore") for n in lic.namelist() if "drawing" in n and n.endswith(".xml"))
    if "personal and educational purposes only" not in text:
        print("  ! Atlanta MPT: il testo della licenza nel file è cambiato: ricontrollarlo prima dell'uso")
    d = pd.read_excel(io.BytesIO(raw), sheet_name="DATA")
    d["date"] = pd.to_datetime(d["date"]).dt.tz_localize("UTC")
    d["reference_start"] = pd.to_datetime(d["reference_start"]).dt.strftime("%Y-%m-%d")
    # dati CME alla chiusura del giorno, pubblicati la mattina dopo: prudente il giorno lavorativo dopo alle 12:00 ET
    nxt = (d["date"].dt.tz_localize(None) + pd.offsets.BDay(1)).dt.normalize() + pd.Timedelta(hours=12)
    d.insert(1, "available_at", local(nxt, ET))
    rights = "Atlanta Fed: solo uso personale ed educativo (licenza nel file)"
    # ora di pubblicazione non verificata: il caricatore point-in-time la rifiuta finché non c'è una regola verificata
    write_private("atlanta_fed/mpt_long.csv.gz", d, source="atlanta_fed", category="tassi", compress=True,
                  pit_status="ora_non_verificata",
                  description="Atlanta Fed Market Probability Tracker: statistiche delle distribuzioni implicite nelle "
                              "opzioni SOFR a 3 mesi per finestra trimestrale (formato lungo: field, value)",
                  rights=rights, availability_rule="giorno lavorativo successivo, 12:00 ET (ora non verificata)")
    # riepilogo: le prossime 4 finestre trimestrali per giorno, tasso medio e probabilità di taglio/rialzo
    keep = {"Rate: mean": "rate_mean", "Prob: cut": "prob_cut", "Prob: hike": "prob_hike"}
    w = d[d["field"].isin(keep)].pivot_table(index=["date", "available_at", "reference_start"], columns="field",
                                               values="value").rename(columns=keep).reset_index()
    w = w[pd.to_datetime(w["reference_start"]).dt.tz_localize("UTC") > w["date"]]
    w["k"] = w.groupby("date").cumcount() + 1
    w = w[w["k"] <= 4]
    wide = w.pivot(index=["date", "available_at"], columns="k", values=["rate_mean", "prob_cut", "prob_hike"])
    wide.columns = [f"{a}_q{k}" for a, k in wide.columns]
    write_private("atlanta_fed/mpt_summary.csv", wide.reset_index(), source="atlanta_fed", category="tassi",
                  pit_status="ora_non_verificata",
                  description="Atlanta Fed MPT, riepilogo giornaliero: tasso medio atteso (bps) e probabilità (%) di "
                              "taglio/rialzo nelle prossime 4 finestre trimestrali (q1 = la più vicina)",
                  rights=rights, availability_rule="giorno lavorativo successivo, 12:00 ET (ora non verificata)")


# ------------------------------------------------------------------ SF Fed USMPD
USMPD_URL = "https://www.frbsf.org/wp-content/uploads/USMPD.xlsx"


def sf_usmpd() -> None:
    x = pd.ExcelFile(io.BytesIO(get(USMPD_URL).content))
    for sheet, key in [("Monetary Events", "eventi_monetari"), ("Statements", "comunicati"),
                       ("Press Conferences", "conferenze_stampa"), ("Minutes", "verbali")]:
        d = x.parse(sheet)
        t = pd.to_datetime(d["date_time"], errors="coerce")
        t = t.fillna(pd.to_datetime(d["Date"], errors="coerce") + pd.Timedelta(hours=14))   # 14:00 ET se manca l'ora
        d.insert(0, "date", local(t, ET))
        # variazioni misurate in finestre strette intorno all'evento: note entro poche ore (prudente +3 ore)
        d.insert(1, "available_at", d["date"] + pd.Timedelta(hours=3))
        d = d.drop(columns=["Date", "date_time"]).dropna(subset=["date"])
        write_private(f"sf_fed/usmpd_{key}.csv", d, source="sf_fed", category="eventi_macro",
                      description=f"SF Fed USMPD ({sheet}): variazioni di tassi (FF, ED/SOFR, OIS), Treasury, TIPS, "
                                  "S&P 500, DXY, EURUSD, USDJPY nella finestra intorno all'evento",
                      rights="SF Fed su dati di mercato Refinitiv/CME: diritti di terzi, solo uso privato",
                      availability_rule="istante dell'evento + 3 ore (prudente)")


# ------------------------------------------------------------------ BoJ M2
def boj_m2() -> None:
    js = get("https://www.stat-search.boj.or.jp/api/v1/getDataCode",
             {"format": "json", "lang": "en", "db": "MD02", "code": "MAM1NAM2M2MO"}).json()
    rs = js["RESULTSET"][0]
    v = rs["VALUES"]
    d = pd.DataFrame({"period": v["SURVEY_DATES"], "value": v["VALUES"]})
    d["date"] = pd.to_datetime(d["period"].astype(str), format="%Y%m").dt.tz_localize("UTC")
    d["value"] = pd.to_numeric(d["value"], errors="coerce")
    # pubblicato verso il 7°-10° giorno lavorativo del mese dopo alle 08:50 di Tokyo: prudente il 15 alle 09:00
    nxt = d["date"].dt.tz_localize(None) + pd.DateOffset(months=1) + pd.Timedelta(days=14, hours=9)
    d.insert(1, "available_at", local(nxt, JST))
    d["release_time_verified"] = False
    write_private("boj/m2_giappone.csv", d[["date", "available_at", "value", "release_time_verified"]].dropna(subset=["value"]),
                  source="boj", category="liquidita", revised=True,
                  description=f"Banca del Giappone: {rs['NAME_OF_TIME_SERIES']} ({rs['UNIT']})",
                  rights="Banca del Giappone: riuso commerciale solo con permesso; uso privato",
                  availability_rule="15 del mese dopo, 09:00 Tokyo (prudente; rilascio verso il 7°-10° giorno lavorativo)")


# ------------------------------------------------------------------ ERCOT
ERCOT_LIST = "https://www.ercot.com/misapp/GetReports.do?reportTypeId=13060&reportTitle=Historical%20DAM%20Load%20Zone%20and%20Hub%20Prices&showHTMLView=&mimicKey"
ERCOT_DOC = "https://www.ercot.com/misdownload/servlets/mirDownload?doclookupId={}"
HUBS = ["HB_WEST", "HB_NORTH", "HB_HOUSTON", "HB_SOUTH", "HB_HUBAVG"]


def ercot_dam(first_year: int = 2010) -> None:
    html = get(ERCOT_LIST).text
    docs = re.findall(r"DAMLZHBSPP_(\d{4})\.zip.*?doclookupId=(\d+)", html, re.S)
    frames = []
    for year, doc in sorted(set(docs)):
        if int(year) < first_year:
            continue
        z = zipfile.ZipFile(io.BytesIO(get(ERCOT_DOC.format(doc), timeout=600).content))
        for name in z.namelist():
            x = pd.read_excel(io.BytesIO(z.read(name)), sheet_name=None) if name.endswith("xlsx") else \
                {name: pd.read_csv(io.BytesIO(z.read(name)))}
            for df in x.values():
                df.columns = [c.strip() for c in df.columns]
                df = df[df["Settlement Point"].isin(HUBS)]
                frames.append(df[["Delivery Date", "Hour Ending", "Settlement Point", "Settlement Point Price"]])
        print(f"  ERCOT {year}: ok")
    h = pd.concat(frames, ignore_index=True)
    h["day"] = pd.to_datetime(h["Delivery Date"], format="mixed")
    g = h.groupby(["day", "Settlement Point"])["Settlement Point Price"].agg(["mean", "max"]).unstack()
    g.columns = [f"{hub.lower()}_{stat}" for stat, hub in g.columns]
    g = g.reset_index()
    g.insert(0, "date", g["day"].dt.tz_localize("UTC"))
    # mercato day-ahead: prezzi del giorno D pubblicati il giorno D-1 verso le 13:30 di Houston (prudente 14:00)
    g.insert(1, "available_at", local(g["day"] - pd.Timedelta(days=1) + pd.Timedelta(hours=14), CT))
    g = g.drop(columns=["day"]).dropna(subset=["available_at"])
    write_private("ercot/dam_hub_prices_1d.csv", g, source="ercot", category="energia", known_in_advance=True,
                  description="ERCOT, prezzi day-ahead degli hub del Texas ($/MWh): media e massimo orario del giorno "
                              "(HB_WEST = Texas occidentale, area dei grandi miner)",
                  rights="ERCOT, report pubblico MIS; condizioni di riuso non verificate: uso privato",
                  availability_rule="giorno prima, 14:00 di Houston (asta day-ahead)")


# ------------------------------------------------------------------ M2 globale (USA + area euro + Giappone)
def m2_globale() -> None:
    from data_store import PRIVATE

    def load(path: Path) -> pd.DataFrame:
        d = pd.read_csv(path)
        d["date"] = pd.to_datetime(d["date"], utc=True)
        d["available_at"] = pd.to_datetime(d["available_at"], utc=True)
        return d

    us = load(PUBLIC / "fed_board/h6_M2_M.csv")          # miliardi USD, destagionalizzato
    ea = load(PUBLIC / "ecb_bsi/m2_area_euro.csv")       # milioni EUR, destagionalizzato
    jp = load(PRIVATE / "boj/m2_giappone.csv")           # 100 milioni JPY, grezzo (consistenze medie)
    eur = load(PUBLIC / "fed_board/h10_RXI_US_N_B_EU.csv")   # USD per euro, giornaliero
    jpy = load(PUBLIC / "fed_board/h10_RXI_N_B_JA.csv")      # JPY per USD, giornaliero

    def monthly_fx(fx: pd.DataFrame) -> pd.DataFrame:
        m = fx.assign(month=fx["date"].dt.tz_localize(None).dt.to_period("M"))
        return m.groupby("month").agg(fx=("value", "mean"), fx_available_at=("available_at", "max")).reset_index()

    def by_month(d: pd.DataFrame, col: str) -> pd.DataFrame:
        return d.assign(month=d["date"].dt.tz_localize(None).dt.to_period("M"))[["month", "value", "available_at"]] \
                .rename(columns={"value": col, "available_at": f"{col}_available_at"})

    t = by_month(us, "us").merge(by_month(ea, "ea"), on="month").merge(by_month(jp, "jp"), on="month")
    t = t.merge(monthly_fx(eur).rename(columns={"fx": "usd_per_eur", "fx_available_at": "eur_available_at"}), on="month")
    t = t.merge(monthly_fx(jpy).rename(columns={"fx": "jpy_per_usd", "fx_available_at": "jpy_available_at"}), on="month")
    t["m2_usa_bn_usd"] = t["us"]
    t["m2_area_euro_bn_usd"] = t["ea"] / 1e3 * t["usd_per_eur"]
    t["m2_giappone_bn_usd"] = t["jp"] * 1e8 / 1e9 / t["jpy_per_usd"]
    t["m2_globale_bn_usd"] = t[["m2_usa_bn_usd", "m2_area_euro_bn_usd", "m2_giappone_bn_usd"]].sum(axis=1)
    t["m2_globale_yoy_pct"] = t["m2_globale_bn_usd"].pct_change(12, fill_method=None) * 100
    avail_cols = [c for c in t if c.endswith("_available_at")]
    t["available_at"] = t[avail_cols].max(axis=1)   # disponibile quando l'ultima componente è uscita
    t["date"] = t["month"].dt.to_timestamp().dt.tz_localize("UTC")
    out = t[["date", "available_at", "m2_usa_bn_usd", "m2_area_euro_bn_usd", "m2_giappone_bn_usd",
             "m2_globale_bn_usd", "m2_globale_yoy_pct", "usd_per_eur", "jpy_per_usd"]]
    write_private("derivati/m2_globale.csv", out, source="calcolato", category="liquidita", revised=True,
                  description="M2 globale in miliardi USD = USA (H.6) + area euro (BCE) + Giappone (BoJ) ai cambi medi "
                              "H.10 del mese; Cina esclusa. Valori correnti, senza vintage",
                  rights="derivato da BoJ (permesso richiesto per il riuso): uso privato",
                  availability_rule="massimo delle disponibilità delle componenti e dei cambi del mese")


TASKS = {"atlanta_mpt": atlanta_mpt, "sf_usmpd": sf_usmpd, "boj_m2": boj_m2, "ercot_dam": ercot_dam,
         "m2_globale": m2_globale}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(TASKS))
    failed = []
    for name in ap.parse_args().only.split(","):
        print(name)
        try:
            TASKS[name]()
        except Exception as e:
            failed.append(name)
            print(f"  ! errore {name}: {e!r}")
    if failed:
        raise SystemExit(f"falliti: {failed}")


if __name__ == "__main__":
    main()
