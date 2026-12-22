"""Fonti ufficiali al posto di FRED e Yahoo (sospesi), più serie nuove. Uscita nel repository:
data/external/<fonte>/, catalogo principale e stato point-in-time.

- h41        Fed H.4.1: bilancio, riserve, TGA, reverse repo e net liquidity (settimanale)      dal 2005
- g17        Fed G.17: produzione industriale e utilizzo della capacità                         dal 2005
- tga        Tesoro (Daily Treasury Statement): saldo del TGA ogni giorno                       dal 10/2005
- buybacks   Tesoro: riacquisti di titoli (buyback)                                             dal 2024
- deficit    Tesoro (Monthly Treasury Statement): deficit mensile                               dal 2015
- curve      Tesoro: curva nominale e reale (TIPS), spread e breakeven                          dal 2005
- nyfed      NY Fed: EFFR e target, SOFR, reverse repo, repo (SRF), portafoglio SOMA
- nyfed_mod  NY Fed: term premium ACM e indice di pressione sulle filiere (GSCPI), ristimati
- bea        BEA (tabelle NIPA): PCE e core PCE, risparmio, redditi; PIL e spesa per interessi
- census     Census: vendite al dettaglio, cantieri e permessi di costruzione
- ecb        BCE: tassi ufficiali, bilancio dell'Eurosistema, inflazione HICP
- gas        EIA: stoccaggi settimanali di gas naturale USA
- wikimedia  visualizzazioni di "Bitcoin" in 10 lingue e di 6 temi in inglese (attenzione)       dal 07/2015

Diritti verificati il 22/12/2026: opere del governo federale USA (pubblico dominio: Fed Board, Tesoro,
BEA, Census, EIA); NY Fed (Terms of Use: copia e distribuzione con attribuzione; per i tassi di
riferimento vale l'avviso riportato in data/external/README.md); BCE ("Source: ECB statistics");
Wikimedia (CC0).

`available_at` è scritto nel file: regola prudente e `release_time_verified = False` dove l'ora non è
verificata uscita per uscita. Le revisioni dei valori già salvati finiscono in data/external/revisioni.csv.

Uso:  python scripts/download_official_sources.py [--only h41,tga,...] [--jobs 4]
"""

from __future__ import annotations

import argparse
import io
import re
import zipfile
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import numpy as np
import pandas as pd

import point_in_time as pit
from data_store import now_utc, update_public_catalog, write_public
from download_public_macro import START, _ddp, _series, get, month_end_plus

FISCAL = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
NYFED = "https://markets.newyorkfed.org/api/"
ECB = "https://data-api.ecb.europa.eu/service/data/"


def next_bd(dates: pd.Series, hhmm: str) -> pd.Series:
    """Giorno lavorativo USA successivo, ora di New York -> UTC."""
    return pit._et(pd.to_datetime(dates).dt.tz_localize(None).map(pit._next_business_day), hhmm)


def rule_of(fred_id: str, dates: pd.Series) -> pd.Series:
    """Stessa disponibilità della serie FRED equivalente: prima uscita ALFRED se nota, altrimenti la regola."""
    return pit.available_at(f"fred/{fred_id}.csv", dates)[0]


def month_start(dates: pd.Series) -> pd.Series:
    return dates.dt.tz_localize(None).dt.to_period("M").dt.to_timestamp().dt.tz_localize("UTC")


def finish(df: pd.DataFrame, avail: pd.Series, verified: bool = False) -> pd.DataFrame:
    out = df[df["date"] >= START].copy()
    out.insert(1, "available_at", avail.reindex(out.index))
    out["release_time_verified"] = verified
    return out.sort_values("date").reset_index(drop=True)


def ddp_columns(rel: str, names: dict[str, str]) -> pd.DataFrame:
    """Serie del Data Download Program della Fed (nome -> colonna), affiancate per data."""
    parts = {}
    for attrs, df in _series(_ddp(rel)):
        col = names.get(attrs["SERIES_NAME"])
        if col and col not in parts:
            parts[col] = df.drop_duplicates("date", keep="last").set_index("date")["value"]
    missing = set(names.values()) - set(parts)
    if missing:
        raise ValueError(f"{rel}: serie assenti dal pacchetto: {sorted(missing)}")
    return pd.concat(parts, axis=1)[list(names.values())].sort_index().reset_index()


def fiscal(endpoint: str, **params) -> pd.DataFrame:
    """Tutte le pagine di un endpoint di fiscaldata.treasury.gov."""
    rows, page = [], 1
    while True:
        d = get(FISCAL + endpoint, {**{k.replace("page_size", "page[size]"): v for k, v in params.items()},
                                    "page[size]": 10000, "page[number]": page}).json()
        rows += d["data"]
        if page >= d["meta"]["total-pages"]:
            return pd.DataFrame(rows).replace("null", np.nan)
        page += 1


# ------------------------------------------------------------------ Fed Board
H41 = {"RESPPMA_N.WW": "total_assets", "RESPPALGUO_N.WW": "treasuries", "RESPPALGASMO_N.WW": "mbs",
       "RESPPALD_N.WW": "loans", "RESPPALDP_N.WW": "discount_window", "RESPPALGTR_N.WW": "repo",
       "RESH4R_N.WW": "reserves", "RESPPLLDT_N.WW": "tga", "RESPPLLRD_N.WW": "on_rrp",
       "RESPPLLRF_N.WW": "foreign_rrp"}


def h41() -> list[dict]:
    df = ddp_columns("H41", H41)
    df["net_liquidity"] = df["total_assets"] - df["tga"] - df["on_rrp"]
    # livelli del mercoledì, comunicato del giovedì alle 16:30 ET (venerdì se il giovedì è festivo)
    df = finish(df, next_bd(df["date"], "16:30"))
    return [write_public("fed_board", "h41_liquidita", df, category="liquidita",
                         description="H.4.1 Fed, livelli del mercoledì in milioni USD: attivo totale, Treasury, MBS, prestiti, "
                                     "discount window, repo, riserve bancarie, TGA, reverse repo (ON RRP ed estero) e "
                                     "net_liquidity = attivo - TGA - ON RRP (calcolo nostro)")]


def g17() -> list[dict]:
    df = ddp_columns("G17", {"IP.B50001.S": "industrial_production", "CAPUTL.B50001.S": "capacity_utilization"})
    df["date"] = month_start(df["date"])
    return [write_public("fed_board", "g17_produzione", finish(df, rule_of("INDPRO", df["date"])), category="crescita",
                         description="G.17 Fed: produzione industriale (2017=100) e utilizzo della capacità (%), destagionalizzati")]


# ------------------------------------------------------------------ Tesoro
def parse_tga(raw: pd.DataFrame) -> pd.DataFrame:
    """Saldo di chiusura del TGA: il Daily Treasury Statement ha cambiato tre volte nome e colonna."""
    a = raw["account_type"].str.strip()
    close = pd.to_numeric(raw["close_today_bal"], errors="coerce")
    opened = pd.to_numeric(raw["open_today_bal"], errors="coerce")
    value = close.where(a.isin(["Federal Reserve Account", "Treasury General Account (TGA)"]))
    # dal 2022 il saldo di chiusura è una riga a parte, con il valore nella colonna "open"
    value = value.fillna(opened.where(a == "Treasury General Account (TGA) Closing Balance"))
    df = pd.DataFrame({"date": pd.to_datetime(raw["record_date"], utc=True), "value": value}).dropna()
    return df.drop_duplicates("date", keep="last").sort_values("date").reset_index(drop=True)


def tga() -> list[dict]:
    df = parse_tga(fiscal("v1/accounting/dts/operating_cash_balance", sort="record_date",
                          fields="record_date,account_type,close_today_bal,open_today_bal"))
    # pubblicato entro le 16:00 ET del giorno lavorativo dopo: prudente le 17:00
    return [write_public("treasury_fiscale", "tga_giornaliero", finish(df, next_bd(df["date"], "17:00")), category="liquidita",
                         description="Treasury General Account: saldo di chiusura giornaliero, milioni USD (Daily Treasury Statement)")]


def buybacks() -> list[dict]:
    raw = fiscal("v1/accounting/od/buybacks_operations", sort="operation_date")
    raw = raw.dropna(subset=["total_par_amt_accepted"])
    df = pd.DataFrame({"date": pd.to_datetime(raw["operation_date"], utc=True), "operation_type": raw["operation_type"],
                       "security_type": raw["security_type"], "maturity_bucket": raw["maturity_bucket"],
                       "offered_usd": pd.to_numeric(raw["total_par_amt_offered"], errors="coerce"),
                       "accepted_usd": pd.to_numeric(raw["total_par_amt_accepted"], errors="coerce"),
                       "max_usd": pd.to_numeric(raw["max_par_amt_redeemed"], errors="coerce")})
    df = df[df["accepted_usd"].notna()].drop_duplicates(["date", "security_type", "maturity_bucket"], keep="last")
    avail = pit._et(df["date"].dt.tz_localize(None), "17:00")   # operazione chiusa entro le 14:00 ET, esito subito dopo
    return [write_public("treasury_fiscale", "buybacks", finish(df, avail), category="liquidita",
                         keys=["date", "security_type", "maturity_bucket"],
                         description="Riacquisti di titoli del Tesoro USA: un'operazione per riga, importi offerti e accettati in USD")]


def parse_deficit(raw: pd.DataFrame) -> pd.DataFrame:
    """Riga del mese di riferimento: il rapporto contiene anche tutti i mesi dell'anno fiscale precedente."""
    d = pd.to_datetime(raw["record_date"])
    r = raw[(raw["record_type_cd"] == "MTH") & (raw["classification_desc"].str.strip() == d.dt.month_name())].copy()
    r["order"] = pd.to_numeric(r["print_order_nbr"])
    r = r.sort_values(["record_date", "order"]).drop_duplicates("record_date", keep="last")   # anno in corso: in fondo
    num = {c: pd.to_numeric(r[c], errors="coerce") for c in
           ("current_month_gross_rcpt_amt", "current_month_gross_outly_amt", "current_month_dfct_sur_amt")}
    out = pd.DataFrame({"date": month_start(pd.to_datetime(r["record_date"], utc=True)),
                        "receipts_usd": num["current_month_gross_rcpt_amt"], "outlays_usd": num["current_month_gross_outly_amt"]})
    out["deficit_usd"] = out["outlays_usd"] - out["receipts_usd"]
    return out.dropna().reset_index(drop=True)


def deficit() -> list[dict]:
    df = parse_deficit(fiscal("v1/accounting/mts/mts_table_1", sort="record_date"))
    return [write_public("treasury_fiscale", "deficit_mensile", finish(df, rule_of("MTSDS133FMS", df["date"])), category="fiscale",
                         description="Entrate, uscite e deficit federale mensile in USD (positivo = deficit; Monthly Treasury Statement)")]


CURVE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/all/all"
TENORS = {"1 Mo": "m1", "3 Mo": "m3", "6 Mo": "m6", "1 Yr": "y1", "2 Yr": "y2", "3 Yr": "y3", "5 Yr": "y5",
          "7 Yr": "y7", "10 Yr": "y10", "20 Yr": "y20", "30 Yr": "y30"}


def _curve(kind: str) -> pd.DataFrame:
    d = pd.read_csv(io.StringIO(get(CURVE, {"type": kind, "field_tdr_date_value": "all", "page": "", "_format": "csv"}).text))
    d.columns = [c.strip().replace("YR", "Yr") for c in d.columns]
    keep = {k: v for k, v in TENORS.items() if k in d}
    out = d[["Date", *keep]].rename(columns={"Date": "date", **keep})
    out["date"] = pd.to_datetime(out["date"], format="%m/%d/%Y", utc=True)
    return out.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)


def curve() -> list[dict]:
    nom, real = _curve("daily_treasury_yield_curve"), _curve("daily_treasury_real_yield_curve")
    m = nom.merge(real, on="date", suffixes=("", "_real"))
    sp = pd.DataFrame({"date": m["date"], "s2s10": m["y10"] - m["y2"], "s3m10y": m["y10"] - m["m3"], "s5s30": m["y30"] - m["y5"],
                       "breakeven_5y": m["y5"] - m["y5_real"], "breakeven_10y": m["y10"] - m["y10_real"]})
    sp["breakeven_5y5y"] = 2 * sp["breakeven_10y"] - sp["breakeven_5y"]
    sp = sp.set_index("date").round(4).reset_index()
    # il Tesoro pubblica in giornata, di norma entro le 18:00 ET, senza ora certificata: prudente la mattina dopo
    return [write_public("treasury_curve", key, finish(d, next_bd(d["date"], "09:00")), category="tassi", description=desc)
            for key, d, desc in (
                ("nominale", nom, "Curva dei rendimenti del Tesoro USA (par yield, %), da 1 mese a 30 anni"),
                ("reale", real, "Curva reale del Tesoro USA (TIPS, par yield, %), da 5 a 30 anni"),
                ("spread", sp, "Spread 2s10s, 3m10y, 5s30s e breakeven 5, 10 anni e 5y5y (approssimato), punti percentuali; "
                                        "calcolo nostro dalle curve del Tesoro"))]


# ------------------------------------------------------------------ NY Fed
def parse_repo(ops: pd.DataFrame, kind: str) -> pd.DataFrame:
    """Importi accettati per giorno di un solo tipo di operazione: la risposta li contiene tutti e due,
    anche chiedendo un tipo solo. overnight = operazioni a un giorno (o fino al primo giorno lavorativo)."""
    o = ops[(ops["operationType"] == kind) & (ops["auctionStatus"] == "Results")].copy()
    o["amount"] = pd.to_numeric(o["totalAmtAccepted"], errors="coerce").fillna(0)
    o["overnight"] = o["amount"].where(o["term"] == "Overnight", 0)
    df = o.groupby("operationDate").agg(value=("amount", "sum"), overnight=("overnight", "sum"),
                                        n_operations=("amount", "size")).reset_index()
    df["date"] = pd.to_datetime(df.pop("operationDate"), utc=True)
    df = df[["date", "value", "overnight", "n_operations"]]
    # aste chiuse entro le 13:45 ET, esito subito dopo: prudente le 17:00
    return finish(df, pit._et(df["date"].dt.tz_localize(None), "17:00"))


def nyfed() -> list[dict]:
    end = f"{now_utc():%Y-%m-%d}"
    out = []

    def rates(path: str, start: str) -> pd.DataFrame:
        r = pd.DataFrame(get(f"{NYFED}rates/{path}/search.json", {"startDate": start, "endDate": end}).json()["refRates"])
        r["date"] = pd.to_datetime(r["effectiveDate"], utc=True)
        return r.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)

    names = {"percentRate": "value", "percentPercentile1": "p1", "percentPercentile25": "p25", "percentPercentile75": "p75",
             "percentPercentile99": "p99", "volumeInBillions": "volume_bn", "targetRateFrom": "target_low", "targetRateTo": "target_high"}
    for path, key, start, hhmm, desc in (
            ("unsecured/effr", "effr", "2005-01-01", "10:00", "Effective Federal Funds Rate, percentili, volume e fascia obiettivo della Fed (%)"),
            ("secured/sofr", "sofr", "2018-04-02", "15:00", "Secured Overnight Financing Rate, percentili e volume (%)")):
        r = rates(path, start)
        df = r[["date", *[c for c in names if c in r]]].rename(columns=names)
        df = df.apply(lambda c: c if c.name == "date" else pd.to_numeric(c, errors="coerce")).dropna(subset=["value"])
        # EFFR alle 9:00 ET e SOFR alle 8:00 ET del giorno lavorativo dopo; correzioni in giornata entro le 14:30
        out.append(write_public("nyfed_mercati", key, finish(df, next_bd(df["date"], hhmm)), category="politica_monetaria", description=desc + ". Fonte: NY Fed"))

    ops = pd.DataFrame(get(f"{NYFED}rp/results/search.json", {"startDate": "2005-01-01", "endDate": end}).json()["repo"]["operations"])
    for kind, key, desc in (
            ("Reverse Repo", "reverse_repo", "Reverse repo della Fed (ON RRP e a termine): importo accettato nel giorno, USD"),
            ("Repo", "repo", "Repo della Fed (dal 2021 Standing Repo Facility): importo accettato nel giorno, USD")):
        out.append(write_public("nyfed_mercati", key, parse_repo(ops, kind), category="liquidita", description=desc + ". Fonte: NY Fed"))

    s = pd.DataFrame(get(f"{NYFED}soma/summary.json").json()["soma"]["summary"]).rename(columns={"asOfDate": "date", "tipsInflationCompensation": "tips_inflation"})
    s["date"] = pd.to_datetime(s["date"], utc=True)
    s = s.apply(lambda c: c if c.name == "date" else pd.to_numeric(c, errors="coerce")).sort_values("date").reset_index(drop=True)
    out.append(write_public("nyfed_mercati", "soma", finish(s, next_bd(s["date"], "17:00")), category="liquidita",
                            description="Portafoglio titoli della Fed (SOMA), settimanale, USD: bills, note e bond, TIPS, FRN, MBS. Fonte: NY Fed"))
    return out


def nyfed_mod() -> list[dict]:
    base = "https://www.newyorkfed.org/medialibrary/"
    x = pd.read_excel(io.BytesIO(get(base + "media/research/data_indicators/ACMTermPremium.xls").content), sheet_name="ACM Daily")
    acm = pd.DataFrame({"date": pd.to_datetime(x["DATE"], format="%d-%b-%Y", utc=True),
                        **{f"tp_{int(n)}y": x[f"ACMTP{n}"].round(6) for n in ("02", "05", "10")},
                        **{f"expected_rate_{int(n)}y": x[f"ACMRNY{n}"].round(6) for n in ("02", "05", "10")}}).dropna()
    g = pd.read_excel(io.BytesIO(get(base + "research/interactives/gscpi/downloads/gscpi_data.xlsx").content),
                      sheet_name="GSCPI Monthly Data", header=None).iloc[:, :2]
    g.columns = ["date", "value"]
    g["date"] = pd.to_datetime(g["date"], errors="coerce", format="mixed", utc=True)
    g["value"] = pd.to_numeric(g["value"], errors="coerce")
    g = g.dropna()
    g["date"] = month_start(g["date"])
    # modelli ristimati a ogni aggiornamento: tutto lo storico cambia, quindi niente registro delle revisioni
    return [write_public("nyfed_modelli", "acm_term_premium", finish(acm, next_bd(acm["date"], "17:00")), category="tassi", log_revisions=False,
                         description="Term premium e tasso atteso medio (modello ACM, %), 2, 5 e 10 anni; ristimato a ogni aggiornamento. Fonte: NY Fed"),
            write_public("nyfed_modelli", "gscpi", finish(g, month_end_plus(g["date"], 1, 10, "17:00")), category="crescita", log_revisions=False,
                         description="Global Supply Chain Pressure Index (deviazioni standard dalla media); ristimato ogni mese. Fonte: NY Fed")]


# ------------------------------------------------------------------ BEA
def nipa(freq: str, codes: dict[str, str]) -> pd.DataFrame:
    """Tabelle NIPA in testo: SeriesCode,Period,Value (2026M10 oppure 2026Q3)."""
    txt = get(f"https://apps.bea.gov/national/Release/TXT/NipaData{freq}.txt").text
    pat = re.compile(rf'^({"|".join(codes)}),(\d{{4}}){freq}(\d{{1,2}}),"?([-\d.,]+)"?\s*$', re.M)
    rows = [(codes[c], int(y), int(p), float(v.replace(",", ""))) for c, y, p, v in pat.findall(txt)]
    d = pd.DataFrame(rows, columns=["col", "y", "p", "v"])
    if set(d["col"]) != set(codes.values()):
        raise ValueError(f"NIPA {freq}: serie assenti {sorted(set(codes.values()) - set(d['col']))}")
    month = d["p"] if freq == "M" else 3 * d["p"] - 2
    d["date"] = pd.to_datetime(dict(year=d["y"], month=month, day=1), utc=True)
    return d.pivot_table(index="date", columns="col", values="v", aggfunc="last")[list(codes.values())].reset_index().rename_axis(columns=None)


def bea() -> list[dict]:
    m = nipa("M", {"DPCERG": "pce_price_index", "DPCCRG": "core_pce_price_index", "DPCERC": "pce_nominal_mln",
                   "A065RC": "personal_income_mln", "A072RC": "saving_rate_pct"})
    q = nipa("Q", {"A191RC": "gdp_nominal_mln", "A191RX": "gdp_real_mln", "A091RC": "federal_interest_mln"})
    return [write_public("bea_nipa", "pce_redditi", finish(m, rule_of("PCEPI", m["date"])), category="inflazione",
                         description="BEA, mensile: indici dei prezzi PCE e core PCE (2017=100), consumi e redditi (milioni USD annualizzati), "
                                     "tasso di risparmio (%)"),
            write_public("bea_nipa", "pil", finish(q, rule_of("GDPC1", q["date"])), category="crescita",
                         description="BEA, trimestrale: PIL nominale e reale e spesa federale per interessi (milioni USD annualizzati)")]


# ------------------------------------------------------------------ Census
def census_table(program: str, wanted: dict[tuple[str, str], str]) -> pd.DataFrame:
    """File unico Census (sezioni CATEGORIES, DATA TYPES, GEO LEVELS, TIME PERIODS, DATA).
    wanted: (codice categoria, codice tipo) -> colonna; totale USA, destagionalizzato."""
    z = zipfile.ZipFile(io.BytesIO(get("https://www.census.gov/econ_getzippedfile/", {"programCode": program}).content))
    txt = z.read(next(n for n in z.namelist() if n.endswith("-mf.csv"))).decode("latin1").replace("\r", "")
    sec: dict[str, pd.DataFrame] = {}
    for name in ("CATEGORIES", "DATA TYPES", "GEO LEVELS", "TIME PERIODS", "DATA"):
        body = re.search(rf"(?:^|\n){name}\n(.*?)(?:\n\s*\n|\Z)", txt, re.S)
        if not body:
            raise ValueError(f"Census {program}: sezione {name} assente")
        sec[name] = pd.read_csv(io.StringIO(body.group(1)), dtype=str)
    d = sec["DATA"]
    us = sec["GEO LEVELS"].loc[sec["GEO LEVELS"]["geo_code"] == "US", "geo_idx"]
    d = d[(d["is_adj"] == "1") & (d["et_idx"].fillna("0") == "0") & d["geo_idx"].isin(us)]
    d = d.merge(sec["CATEGORIES"][["cat_idx", "cat_code"]]).merge(sec["DATA TYPES"][["dt_idx", "dt_code"]]).merge(sec["TIME PERIODS"])
    d["col"] = [wanted.get(k) for k in zip(d["cat_code"], d["dt_code"])]
    d = d[d["col"].notna()].copy()
    if set(d["col"]) != set(wanted.values()):
        raise ValueError(f"Census {program}: serie assenti {sorted(set(wanted.values()) - set(d['col']))}")
    d["date"] = pd.to_datetime(d["per_name"], format="%b-%Y", utc=True)
    d["val"] = pd.to_numeric(d["val"], errors="coerce")
    return d.dropna(subset=["val"]).pivot_table(index="date", columns="col", values="val", aggfunc="last")[
        list(wanted.values())].reset_index().rename_axis(columns=None)


def census() -> list[dict]:
    r = census_table("MARTS", {("44X72", "SM"): "retail_sales_mln", ("44Y72", "SM"): "retail_sales_ex_auto_mln"})
    h = census_table("RESCONST", {("ASTARTS", "TOTAL"): "housing_starts_k", ("APERMITS", "TOTAL"): "building_permits_k"})
    return [write_public("census", "vendite_dettaglio", finish(r, rule_of("RSAFS", r["date"])), category="crescita",
                         description="Census: vendite al dettaglio e ristorazione, totale e senza auto (milioni USD, destagionalizzate)"),
            write_public("census", "edilizia", finish(h, rule_of("HOUST", h["date"])), category="immobiliare",
                         description="Census: cantieri aperti e permessi di costruzione (migliaia, annualizzati, destagionalizzati)")]


# ------------------------------------------------------------------ BCE
def _ecb(key: str) -> pd.DataFrame:
    """Una o più serie (codici uniti da + nella chiave), affiancate per periodo: una colonna per serie."""
    d = pd.read_csv(io.StringIO(get(ECB + key, {"format": "csvdata", "detail": "dataonly", "startPeriod": "2005-01"},
                                    timeout=60, retries=8).text))   # server lento e a volte muto: meglio riprovare
    return d.dropna(subset=["OBS_VALUE"]).pivot(index="TIME_PERIOD", columns="KEY", values="OBS_VALUE").rename(columns=lambda k: k.split(".", 1)[1])


def iso_week_friday(week: pd.Series) -> pd.Series:
    """2026-W51 -> venerdì di quella settimana (data del bilancio dell'Eurosistema)."""
    return pd.to_datetime(week.str.replace("-W", "-") + "-5", format="%G-%V-%u", utc=True)


def ecb() -> list[dict]:
    names = {"D.U2.EUR.4F.KR.DFR.LEV": "deposit_facility", "D.U2.EUR.4F.KR.MRR_FR.LEV": "main_refinancing",
             "D.U2.EUR.4F.KR.MLFR.LEV": "marginal_lending"}
    with ThreadPoolExecutor(max_workers=3) as pool:   # il server impiega 10-30 secondi a risposta
        r, a, h = pool.map(_ecb, ["FM/D.U2.EUR.4F.KR.DFR+MRR_FR+MLFR.LEV", "ILM/W.U2.C.T000000.Z5.Z01", "HICP/M.U2.N.000000+XEF000.4D0.ANR"])
    r = r.rename(columns=names)[list(names.values())].sort_index().ffill()
    r = r.set_index(pd.to_datetime(r.index, utc=True)).rename_axis("date").reset_index().rename_axis(columns=None)
    r = r[r["date"] <= now_utc()].dropna(subset=["deposit_facility"])
    a = pd.DataFrame({"date": iso_week_friday(pd.Series(a.index)), "value": a.iloc[:, 0].values})
    h = pd.DataFrame({"date": pd.to_datetime(pd.Series(h.index) + "-01", utc=True), "headline_yoy": h["M.U2.N.000000.4D0.ANR"].values,
                      "core_yoy": h["M.U2.N.XEF000.4D0.ANR"].values})
    # bilancio: martedì o mercoledì dopo, 15:00 di Francoforte -> prudente mercoledì 17:00 ET, come la serie FRED;
    # HICP: stima flash a fine mese, dato definitivo verso il 17-20 del mese dopo -> prudente il 22
    return [write_public("ecb_politica", "tassi_bce", finish(r, next_bd(r["date"], "17:00")), category="politica_monetaria",
                         description="Tassi ufficiali della BCE (%): depositi, rifinanziamento principale, marginale. Source: ECB statistics"),
            write_public("ecb_politica", "eurosistema_attivo", finish(a, pit._et(a["date"].dt.tz_localize(None) + pd.Timedelta(days=5), "17:00")),
                         category="liquidita", description="Attivo totale dell'Eurosistema, settimanale, milioni EUR. Source: ECB statistics"),
            write_public("ecb_politica", "hicp", finish(h, month_end_plus(h["date"], 1, 22, "12:00", "Europe/Berlin")), category="inflazione",
                         description="Inflazione area euro HICP, totale e core (senza energia e alimentari), variazione annua %. Source: ECB statistics")]


# ------------------------------------------------------------------ EIA
def gas() -> list[dict]:
    x = pd.read_excel(io.BytesIO(get("https://ir.eia.gov/ngs/ngshistory.xls").content), sheet_name="html_report_history", header=None)
    d = pd.to_datetime(x[0].where(x[0].map(lambda v: not isinstance(v, (int, float)))), errors="coerce", format="mixed")
    df = pd.DataFrame({"date": d.dt.tz_localize("UTC"), "value": pd.to_numeric(x[9], errors="coerce"),
                       "south_central": pd.to_numeric(x[6], errors="coerce")}).dropna(subset=["date", "value"]).reset_index(drop=True)
    df["weekly_change"] = df["value"].diff()
    # giovedì 10:30 ET dopo il venerdì di riferimento (o il venerdì, con festività): prudente il venerdì alle 17:00
    return [write_public("eia_gas", "stoccaggi", finish(df, pit._et(df["date"].dt.tz_localize(None) + pd.Timedelta(days=7), "17:00")),
                         category="energia", description="Stoccaggi di gas naturale USA (48 stati e area South Central, miliardi di piedi cubi) e variazione settimanale (EIA)")]


# ------------------------------------------------------------------ Wikimedia
LANGS = {"ja": "ビットコイン", "ko": "비트코인", "zh": "比特币", "de": "Bitcoin", "es": "Bitcoin", "fr": "Bitcoin",
         "pt": "Bitcoin", "ru": "Биткойн", "tr": "Bitcoin", "nl": "Bitcoin"}
TOPICS = ["Ethereum", "Tether_(cryptocurrency)", "Recession", "Inflation", "Federal_Reserve", "Gold"]


def pageviews(lang: str, article: str) -> pd.Series:
    url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{lang}.wikipedia/all-access/user/"
           f"{quote(article, safe='')}/daily/20150701/{now_utc():%Y%m%d}")
    items = get(url, retries=12).json()["items"]   # poche richieste al minuto senza account: si aspetta Retry-After
    return pd.Series([i["views"] for i in items], index=pd.to_datetime([i["timestamp"][:8] for i in items], utc=True))


def wikimedia() -> list[dict]:
    lang = pd.concat({k: pageviews(k, v) for k, v in LANGS.items()}, axis=1).sort_index()
    lang["total"] = lang.sum(axis=1, min_count=len(LANGS))   # solo giorni completi: un'assenza non è uno zero
    topic = pd.concat({t.split("_(")[0].lower(): pageviews("en", t) for t in TOPICS}, axis=1).sort_index()
    out = []
    for key, d, desc in (("bitcoin_10_lingue", lang, "Visualizzazioni della voce Bitcoin in 10 lingue diverse da inglese e italiano, e totale"),
                         ("temi_inglese", topic, "Visualizzazioni in inglese delle voci " + ", ".join(t.replace("_", " ") for t in TOPICS))):
        d = d.rename_axis("date").reset_index()
        out.append(write_public("wikimedia", key, finish(d, d["date"] + pd.Timedelta(days=2, hours=1)), category="attenzione",
                                description=desc + " (Wikimedia, CC0)"))
    return out


TASKS = {"h41": h41, "g17": g17, "tga": tga, "buybacks": buybacks, "deficit": deficit, "curve": curve, "nyfed": nyfed,
         "nyfed_mod": nyfed_mod, "bea": bea, "census": census, "ecb": ecb, "gas": gas, "wikimedia": wikimedia}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(TASKS))
    ap.add_argument("--jobs", type=int, default=4, help="fonti scaricate in parallelo")
    a = ap.parse_args()
    names = [n for n in a.only.split(",") if n]
    rows, failed = [], []
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        futures = {n: pool.submit(TASKS[n]) for n in names}
        for n, f in futures.items():
            try:
                rows += f.result()
            except Exception as e:   # una fonte che fallisce non ferma le altre: resta il file precedente
                failed.append(n)
                print(f"  ! errore {n}: {type(e).__name__}: {e}")
    update_public_catalog(rows)
    print(f"\nCatalogo aggiornato: {len(rows)} file")
    if failed:
        raise SystemExit(f"falliti: {failed}")


if __name__ == "__main__":
    main()
