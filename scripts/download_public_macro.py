"""Fonti pubbliche con riuso verificato (enti pubblici USA, BCE con attribuzione). Uscita nel
repository: data/external/<fonte>/, catalogo principale e stato point-in-time.

- treasurydirect  esiti delle aste del Tesoro USA (bid-to-cover, rendimento, quote degli
                  acquirenti diretti/indiretti/primary dealer), un'asta per riga        dal 2005
- tic             TIC (Tesoro USA): titoli USA a lungo termine detenuti da non residenti,
                  totale, Giappone e Cina; acquisti netti di Treasury              dal 2020-01
- fed_board       H.10 (cambi giornalieri) e H.6 (M1/M2 mensili) dal Data Download Program
                  della Fed: fonte primaria delle serie DEX*/M2SL di FRED          dal 2005
- ecb_bsi         M2 dell'area euro (BCE, Source: ECB statistics)                     dal 2005
- noaa            temperature giornaliere di 5 stazioni in Texas (GHCN-Daily, NOAA): area
                  dei grandi impianti di mining                                    dal 2005
- eia_861m        prezzo medio dell'elettricità in Texas per settore (EIA-861M)      dal 2010
- eventi          orari verificati dei comunicati BEA (calendario ICS ufficiale) e calendario
                  BTC calcolato da noi (scadenze opzioni/futures, fine trimestre, festività
                  di borsa USA, halving)

Diritti: opere del governo federale USA (pubblico dominio), BCE (riuso con attribuzione:
"Source: ECB statistics"). I dati con licenza personale (Atlanta Fed MPT), di terzi (SF Fed
USMPD) o con permesso richiesto (BoJ) sono in download_private_macro.py.

Da eseguire OGNI GIORNO (passo `public_macro` di daily_update.py): aste e cambi escono più volte a settimana.

Uso:  python scripts/download_public_macro.py [--only auctions,tic,fed,ecb,noaa,eia,bea,calendar]
"""

from __future__ import annotations

import argparse
import io
import re
import time
import zipfile
from datetime import date

import numpy as np
import pandas as pd
import requests

from data_store import now_utc, update_public_catalog, write_public

START = pd.Timestamp("2005-01-01", tz="UTC")
ET = "America/New_York"
S = requests.Session()
S.headers["User-Agent"] = "research-data-client/1.0"
ROWS: list[dict] = []


def get(url: str, params: dict | None = None, timeout: int = 120, retries: int = 5) -> requests.Response:
    for attempt in range(retries):
        try:
            r = S.get(url, params=params, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                wait = r.headers.get("Retry-After", "")    # attesa chiesta dalla fonte, se c'è
                time.sleep(min(int(wait), 120) + 1 if wait.isdigit() else 3 + 4 * attempt)
                continue
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(3 + 4 * attempt)
    raise RuntimeError(url)


def et(local: pd.Series | pd.DatetimeIndex, hhmm: str) -> pd.Series:
    """Data locale di New York + ora -> UTC (gestisce l'ora legale)."""
    h, m = map(int, hhmm.split(":"))
    s = pd.to_datetime(pd.Series(local)).dt.normalize() + pd.Timedelta(hours=h, minutes=m)
    return s.dt.tz_localize(ET, ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC")


def month_end_plus(period_start: pd.Series, months: int, day: int | None, hhmm: str, tz: str = ET) -> pd.Series:
    """Prudente: il giorno `day` (None = ultimo) del mese `months` dopo quello di riferimento."""
    base = pd.to_datetime(period_start).dt.tz_localize(None) + pd.DateOffset(months=months)
    if day is None:
        target = base + pd.offsets.MonthEnd(0)
    else:
        target = base.dt.to_period("M").dt.to_timestamp() + pd.Timedelta(days=day - 1)
    h, m = map(int, hhmm.split(":"))
    return (target.dt.normalize() + pd.Timedelta(hours=h, minutes=m)).dt.tz_localize(tz).dt.tz_convert("UTC")


def add(row: dict) -> None:
    ROWS.append(row)


# ------------------------------------------------------------------ aste del Tesoro
AUCTION_FIELDS = {
    "cusip": "cusip", "securityType": "security_type", "securityTerm": "security_term",
    "competitiveAuctionCloseDate": "auction_date", "competitiveAuctionCloseTime": "closing_time",
    "issueDate": "issue_date", "maturityDate": "maturity_date", "reopening": "reopening",
    "inflationProtected": "tips", "floatingRate": "frn", "offeringAmount": "offering_amount",
    "totalParRecognizedInsideOfOfferingAmount": "total_tendered",
    "totalParAwardedInsideOfOfferingAmount": "total_accepted", "bidToCoverRatio": "bid_to_cover",
    "highYield": "high_yield", "highDiscountRate": "high_discount_rate", "highInvestmentRate": "high_investment_rate",
    "medianYield": "median_yield", "lowYield": "low_yield", "interestRate": "coupon",
    "allottedAtHighYieldPercentage": "allotted_at_high_pct",
    "subtotalCompetitiveParAwardedInsideOfOfferingAmount": "competitive_awarded",
    "primaryDealersCompetitiveParAwarded": "primary_dealers_awarded",
    "directBiddersCompetitiveParAwarded": "direct_bidders_awarded",
    "indirectBiddersCompetitiveParAwarded": "indirect_bidders_awarded",
    "somaHoldings": "soma_holdings",
}
NUMERIC = ["offering_amount", "total_tendered", "total_accepted", "bid_to_cover", "high_yield", "high_discount_rate",
           "high_investment_rate", "median_yield", "low_yield", "coupon", "allotted_at_high_pct", "competitive_awarded",
           "primary_dealers_awarded", "direct_bidders_awarded", "indirect_bidders_awarded", "soma_holdings"]


def auctions() -> None:
    # l'endpoint restituisce tutti i titoli (annunciati e assegnati) in una sola risposta
    raw = pd.DataFrame(get("https://www.treasurydirect.gov/TA_WS/securities/search", {"format": "json"}).json())
    df = raw[[c for c in AUCTION_FIELDS if c in raw]].rename(columns=AUCTION_FIELDS)
    for c in NUMERIC:
        if c in df:
            df[c] = pd.to_numeric(df[c].replace("", np.nan), errors="coerce")
    df["auction_date"] = pd.to_datetime(df["auction_date"], errors="coerce").dt.normalize()
    df = df.dropna(subset=["auction_date", "bid_to_cover"])          # solo aste con esito pubblicato
    df = df[df["auction_date"] >= START.tz_localize(None)]
    comp = df["competitive_awarded"].where(df["competitive_awarded"] > 0)
    for side in ("primary_dealers", "direct_bidders", "indirect_bidders"):
        df[f"{side}_share"] = df[f"{side}_awarded"] / comp
    # esito annunciato pochi minuti dopo la chiusura delle offerte competitive (ora di New York)
    bill = df["security_type"].isin(["Bill", "CMB"]) | df["frn"].eq("Yes")
    default = pd.Series(np.where(bill, "11:30 AM", "01:00 PM"), index=df.index)
    close = df["closing_time"].where(df["closing_time"].astype(str).str.match(r"\d{1,2}:\d{2} [AP]M"), default)
    hhmm = pd.to_datetime(close, format="%I:%M %p").dt.strftime("%H:%M")
    avail = pd.Series([et(pd.Series([d]), h).iloc[0] for d, h in zip(df["auction_date"], hhmm)], index=df.index)
    df.insert(0, "date", df["auction_date"].dt.tz_localize("UTC"))
    df.insert(1, "available_at", pd.to_datetime(avail, utc=True) + pd.Timedelta(minutes=15))
    df = df.drop(columns=["auction_date"]).drop_duplicates(["date", "cusip"]).sort_values(["date", "cusip"])
    add(write_public("treasurydirect", "auctions", df, category="tassi", keys=["date", "cusip"],
                     description="Aste del Tesoro USA (TreasuryDirect): bid-to-cover, rendimento, quote primary dealer/"
                                 "diretti/indiretti; un'asta per riga, esito 15 min dopo la chiusura"))


# ------------------------------------------------------------------ TIC
def tic() -> None:
    txt = get("https://ticdata.treasury.gov/resource-center/data-chart-center/tic/Documents/slt_table1.txt").text
    lines = txt.splitlines()
    head = next(i for i, l in enumerate(lines) if l.startswith("country\tcountry_code\tdate"))
    df = pd.read_csv(io.StringIO("\n".join(lines[head:])), sep="\t", dtype=str)
    df = df[df["date"].str.match(r"^\d{4}-\d{2}$", na=False)]
    keep = {"99996": "totale", "60003": "giappone", "41408": "cina"}
    names = {"Grand Total": "totale", "Japan": "giappone", "China, Mainland": "cina", "China, mainland": "cina"}
    df["who"] = df["country_code"].map(keep).fillna(df["country"].map(names))
    df = df[df["who"].notna()]
    cols = ["for_lt_total_pos", "for_lt_total_net", "for_lt_treas_pos", "for_lt_treas_net",
            "for_lt_eqty_pos", "for_lt_eqty_net", "for_lt_corp_pos", "for_lt_agcy_pos"]
    for who, g in df.groupby("who"):
        out = g[["date", *[c for c in cols if c in g]]].copy()
        out["date"] = pd.to_datetime(out["date"] + "-01", utc=True)
        for c in cols:
            if c in out:
                out[c] = pd.to_numeric(out[c].str.replace(",", ""), errors="coerce")
        # pubblicato verso il 15-19 del secondo mese successivo alle 16:00 ET: prudente il 25
        out.insert(1, "available_at", month_end_plus(out["date"], 2, 25, "16:00"))
        out["release_time_verified"] = False
        add(write_public("tic", f"slt_{who}", out.sort_values("date"), category="obbligazioni",
                         description=f"TIC: titoli USA a lungo termine detenuti da non residenti ({who}), milioni USD; "
                                     "consistenze e acquisti netti (Treasury, azioni, corporate, agenzie)"))


# ------------------------------------------------------------------ Fed Board (H.10, H.6)
FX_NAMES = {"EU": "EUR (USD per euro)", "JA": "JPY per USD", "CH": "CNY per USD", "KO": "KRW per USD",
            "UK": "GBP (USD per sterlina)", "SZ": "CHF per USD", "CA": "CAD per USD", "AL": "AUD (USD per AUD)",
            "IN": "INR per USD", "MX": "MXN per USD", "BZ": "BRL per USD", "SI": "SGD per USD", "TA": "TWD per USD",
            "HK": "HKD per USD", "SD": "SEK per USD", "NO": "NOK per USD", "DN": "DKK per USD",
            "SF": "ZAR per USD", "TH": "THB per USD", "MA": "MYR per USD", "SL": "LKR per USD", "VE": "VEF per USD",
            "NZ": "NZD (USD per NZD)"}


def _ddp(rel: str) -> str:
    z = zipfile.ZipFile(io.BytesIO(get(f"https://www.federalreserve.gov/datadownload/Output.aspx?rel={rel}&filetype=zip").content))
    return z.read(next(n for n in z.namelist() if n.endswith("_data.xml"))).decode("utf8")


def _series(xml: str):
    for m in re.finditer(r"<kf:Series ([^>]+)>(.*?)</kf:Series>", xml, re.S):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        obs = re.findall(r'OBS_STATUS="(\w+)" OBS_VALUE="([^"]+)" TIME_PERIOD="([^"]+)"', m.group(2))
        df = pd.DataFrame(obs, columns=["status", "value", "date"])
        df = df[df["status"] == "A"]
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df["date"] = pd.to_datetime(df["date"], utc=True)
        yield attrs, df.dropna(subset=["value"])[["date", "value"]]


def fed() -> None:
    import point_in_time as pit
    for attrs, df in _series(_ddp("H10")):
        name = attrs["SERIES_NAME"]
        # solo i cambi giornalieri e gli indici del dollaro mensili: il pacchetto contiene anche medie
        # mensili e annuali (ricavabili dal giornaliero) e serie tecniche V0*
        freq = name.split(".")[1] if "." in name else ""     # RXI_N.B.EU, JRXWTFB_N.M
        if name.startswith("V0") or not (freq == "B" or (freq == "M" and name.startswith("JRX"))):
            continue
        df = df[df["date"] >= START]
        if df.empty:
            continue
        code = name.split(".")[-1]
        desc = FX_NAMES.get(code, attrs.get("FX", code))
        if name.startswith("JRX"):
            desc = f"Indice del dollaro {attrs.get('FX', '')} (Fed, nominale)"
        # stessa regola delle serie DEX* di FRED: lunedì della settimana dopo, 16:15 ET.
        # Medie mensili (.M): date = inizio del mese (convenzione), disponibilità calcolata dalla FINE del mese
        if name.endswith(".M"):
            df["date"] = df["date"].dt.tz_localize(None).dt.to_period("M").dt.to_timestamp().dt.tz_localize("UTC")
            ref = df["date"] + pd.offsets.MonthEnd(0)
        else:
            ref = df["date"]
        avail, _ = pit.available_at("fred/DEXUSEU.csv", ref, releases=False)
        df.insert(1, "available_at", avail.values)
        key = "h10_" + re.sub(r"[^A-Za-z0-9]", "_", name)
        add(write_public("fed_board", key, df, category="valute",
                         description=f"H.10 Fed, cambio a mezzogiorno di New York: {desc} [{name}]"))
    seen = set()
    for attrs, df in _series(_ddp("H6")):
        name = attrs["SERIES_NAME"]
        if name not in ("M2.M", "M2_N.M", "M1.M") or name in seen:   # M1.M compare due volte nel pacchetto
            continue
        seen.add(name)
        df = df[df["date"] >= START].copy()
        # date = inizio del mese (convenzione del progetto; il pacchetto DDP usa la fine del mese)
        df["date"] = df["date"].dt.tz_localize(None).dt.to_period("M").dt.to_timestamp().dt.tz_localize("UTC")
        # H.6 mensile: 4° martedì del mese dopo, 13:00 ET (dal 2021; prima settimanale): prudente l'ultimo giorno
        df.insert(1, "available_at", month_end_plus(df["date"], 1, None, "17:00"))
        df["release_time_verified"] = False
        adj = "destagionalizzato" if "_N" not in name else "grezzo"
        add(write_public("fed_board", "h6_" + name.replace(".", "_"), df, category="liquidita",
                         description=f"H.6 Fed: {name.split('.')[0].split('_')[0]} USA, {adj}, miliardi USD (fonte primaria di FRED M2SL)"))


# ------------------------------------------------------------------ BCE
def ecb() -> None:
    key = "BSI/M.U2.Y.V.M20.X.1.U2.2300.Z01.E"
    txt = get(f"https://data-api.ecb.europa.eu/service/data/{key}", {"format": "csvdata", "startPeriod": "2005-01"},
              timeout=60, retries=8).text
    d = pd.read_csv(io.StringIO(txt))
    out = pd.DataFrame({"date": pd.to_datetime(d["TIME_PERIOD"] + "-01", utc=True), "value": d["OBS_VALUE"]})
    # comunicato "Monetary developments" ~4 settimane dopo il mese (a volte i primi giorni del secondo
    # mese dopo, per le festività): prudente il 7 del secondo mese, 12:00 di Francoforte
    out.insert(1, "available_at", month_end_plus(out["date"], 2, 7, "12:00", "Europe/Berlin"))
    out["release_time_verified"] = False
    add(write_public("ecb_bsi", "m2_area_euro", out, category="liquidita",
                     description="M2 area euro, consistenze destagionalizzate, milioni EUR. Source: ECB statistics"))


# ------------------------------------------------------------------ NOAA
STATIONS = {"USW00003927": "Dallas-Fort Worth", "USW00012960": "Houston", "USW00013904": "Austin",
            "USW00012921": "San Antonio", "USW00023023": "Midland"}


def noaa() -> None:
    temps = []
    for sid in STATIONS:
        # archivio compresso per stazione (1-2 MB): stesso GHCN-Daily, molto più veloce dei CSV completi
        raw = get(f"https://www.ncei.noaa.gov/pub/data/ghcn/daily/by_station/{sid}.csv.gz", timeout=15).content   # a volte la connessione si blocca: meglio riprovare presto
        d = pd.read_csv(io.BytesIO(raw), compression="gzip", header=None, usecols=[1, 2, 3, 5],
                        names=["id", "date", "element", "value", "mflag", "qflag", "sflag", "time"], dtype={"qflag": str})
        d = d[d["element"].isin(["TMAX", "TMIN"]) & d["qflag"].isna()]     # qflag: valore scartato dai controlli NOAA
        d["date"] = pd.to_datetime(d["date"].astype(str), format="%Y%m%d", utc=True)
        t = d[d["date"] >= START].pivot(index="date", columns="element", values="value") / 10
        temps.append(t.rename(columns={"TMAX": f"tmax_{sid}", "TMIN": f"tmin_{sid}"}))
    df = pd.concat(temps, axis=1).sort_index()
    tmax = df[[c for c in df if c.startswith("tmax")]]
    tmin = df[[c for c in df if c.startswith("tmin")]]
    df["tavg_texas"] = ((tmax.values + tmin.values) / 2).mean(axis=1)
    df["cooling_degree_days_texas"] = np.maximum(df["tavg_texas"] - 18.3, 0)   # base 65 °F
    df = df.reset_index()
    # GHCN-Daily: i file per stazione arrivano con circa 9 giorni di ritardo (verificato il 2026-12-15:
    # ultimo dato il 6/12) e passano controlli di qualità: prudente +10 giorni
    df.insert(1, "available_at", df["date"] + pd.Timedelta(days=10))
    add(write_public("noaa", "texas_temperature", df, category="energia",
                     description="Temperature massime/minime giornaliere (°C) di 5 stazioni in Texas (NOAA GHCN-Daily: "
                                 + ", ".join(STATIONS.values()) + "), media e gradi-giorno di raffrescamento"))


# ------------------------------------------------------------------ EIA-861M
def eia() -> None:
    x = pd.read_excel(io.BytesIO(get("https://www.eia.gov/electricity/data/eia861m/xls/sales_revenue.xlsx").content),
                      sheet_name="Monthly-States", header=None, skiprows=3)
    x = x[x[2] == "TX"]
    df = pd.DataFrame({"date": pd.to_datetime(dict(year=x[0], month=x[1], day=1), utc=True),
                       "price_residential": x[7], "price_commercial": x[11], "price_industrial": x[15],
                       "price_total": x[23], "sales_total_mwh": x[21], "status": x[3]})
    for c in df.columns[1:-1]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # Electric Power Monthly: ~24-26 del secondo mese dopo; prudente il 5 del terzo mese
    df.insert(1, "available_at", month_end_plus(df["date"], 3, 5, "12:00"))
    df["release_time_verified"] = False
    add(write_public("eia_861m", "texas_electricity_price", df.sort_values("date"), category="energia",
                     description="Texas: prezzo medio dell'elettricità per settore (cent/kWh) e vendite (EIA-861M); "
                                 "gli ultimi mesi sono preliminari"))


# ------------------------------------------------------------------ BEA e calendario
def bea() -> None:
    ics = get("https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics").text
    ics = re.sub(r"\r?\n[ \t]", "", ics)   # righe ICS spezzate
    rows = []
    for ev in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", ics, re.S):
        start = re.search(r"DTSTART[^:]*:(\d{8}T\d{6}Z)", ev)
        summ = re.search(r"SUMMARY:(.*)", ev)
        if start and summ:
            rows.append({"date": pd.to_datetime(start.group(1), format="%Y%m%dT%H%M%SZ", utc=True),
                         "release": summ.group(1).replace("\\,", ",").strip()})
    df = pd.DataFrame(rows).drop_duplicates(["date", "release"]).sort_values("date")
    # stessa convenzione di fomc_meetings: date = giorno, available_at = ora del comunicato;
    # noto_dal = da quando il calendario lo annuncia (prudente: 28 giorni prima)
    df["time_et"] = df["date"].dt.tz_convert(ET).dt.strftime("%H:%M")
    df.insert(1, "available_at", df["date"])
    df["date"] = df["date"].dt.floor("D")
    df["noto_dal"] = (df["date"] - pd.Timedelta(days=28)).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    add(write_public("eventi", "bea_release_times", df, category="eventi_macro", replace=True,
                     description="Orari ufficiali dei comunicati BEA (PIL, redditi e spese/PCE, commercio estero), "
                                 "dal calendario ICS della BEA: ora verificata; available_at = ora del comunicato, "
                                 "noto_dal = annuncio prudente 28 giorni prima"))


def last_friday(year: int, month: int) -> date:
    d = (pd.Timestamp(year, month, 1) + pd.offsets.MonthEnd(0))
    return (d - pd.Timedelta(days=(d.weekday() - 4) % 7)).date()


def easter(y: int) -> date:
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    return date(y, month, ((h + l - 7 * m + 114) % 31) + 1)


def _observed(d: date) -> date | None:
    if d.weekday() == 5:   # sabato: la borsa chiude il venerdì (non per Capodanno)
        return None if (d.month, d.day) == (1, 1) else d - pd.Timedelta(days=1)
    if d.weekday() == 6:
        return d + pd.Timedelta(days=1)
    return d


def nyse_holidays(y: int) -> list[tuple[date, str]]:
    def nth(month, weekday, n):
        first = date(y, month, 1)
        return first + pd.Timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))
    def last(month, weekday):
        d = (pd.Timestamp(y, month, 1) + pd.offsets.MonthEnd(0)).date()
        return d - pd.Timedelta(days=(d.weekday() - weekday) % 7)
    out = [(_observed(date(y, 1, 1)), "Capodanno"), (nth(1, 0, 3), "Martin Luther King Day"),
           (nth(2, 0, 3), "Presidents' Day"), (easter(y) - pd.Timedelta(days=2), "Venerdì Santo"),
           (last(5, 0), "Memorial Day"), (_observed(date(y, 7, 4)), "Independence Day"),
           (nth(9, 0, 1), "Labor Day"), (nth(11, 3, 4), "Thanksgiving"), (_observed(date(y, 12, 25)), "Natale")]
    if y >= 2022:
        out.append((_observed(date(y, 6, 19)), "Juneteenth"))
    return [(d, n) for d, n in out if d is not None]


SPECIAL_CLOSURES = [("2007-01-02", "Funerale di Ford"),
                    ("2012-10-29", "Uragano Sandy"), ("2012-10-30", "Uragano Sandy"),
                    ("2018-12-05", "Funerale di G. H. W. Bush"), ("2025-01-09", "Funerale di Carter")]
HALVINGS = [("2012-11-28 15:24", 210000), ("2016-07-09 16:46", 420000), ("2020-05-11 19:23", 630000),
            ("2024-04-20 00:09", 840000)]


def cme_expiry(y: int, m: int) -> date:
    """Futures BTC CME: ultimo venerdì del mese, 16:00 di Londra; se non è giorno lavorativo sia a Londra
    sia negli USA (es. Venerdì Santo, Natale, Santo Stefano) si anticipa al giorno lavorativo precedente."""
    us = {d for d, _ in nyse_holidays(y)} | {pd.Timestamp(d).date() for d, _ in SPECIAL_CLOSURES}
    uk = {date(y, 1, 1), date(y, 12, 25), date(y, 12, 26), easter(y) - pd.Timedelta(days=2), easter(y) + pd.Timedelta(days=1)}
    d = last_friday(y, m)
    while d.weekday() >= 5 or d in us or d in uk:
        d -= pd.Timedelta(days=1)
    return d


def calendar() -> None:
    rows = []
    for y in range(2005, now_utc().year + 2):
        for d, n in nyse_holidays(y):
            rows.append((pd.Timestamp(d), "borsa_usa_chiusa", n, ""))
        for m in range(1, 13):
            lf = pd.Timestamp(last_friday(y, m))
            if y >= 2016:   # opzioni Deribit: scadenza mensile l'ultimo venerdì alle 08:00 UTC
                rows.append((lf, "scadenza_opzioni_deribit", "trimestrale" if m % 3 == 0 else "mensile", "08:00"))
            if (y, m) >= (2017, 12):   # futures/opzioni BTC CME: ultimo venerdì lavorativo, 16:00 di Londra
                rows.append((pd.Timestamp(cme_expiry(y, m)), "scadenza_futures_cme",
                             "trimestrale" if m % 3 == 0 else "mensile", "16:00 Londra"))
            me = pd.Timestamp(y, m, 1) + pd.offsets.MonthEnd(0)
            rows.append((me, "fine_mese", "fine trimestre" if m % 3 == 0 else "", ""))
    for d, n in SPECIAL_CLOSURES:
        rows.append((pd.Timestamp(d), "borsa_usa_chiusa", n, ""))
    cal = pd.DataFrame(rows, columns=["date", "event", "detail", "time"])
    cal["date"] = pd.to_datetime(cal["date"]).dt.tz_localize("UTC")
    # stessa convenzione di fomc_meetings: available_at = istante in cui l'evento avviene;
    # noto_dal = da quando è noto (regole fisse: prudente 28 giorni prima)
    day = cal["date"].dt.tz_localize(None)
    when = pd.Series(pd.NaT, index=cal.index, dtype="datetime64[ns, UTC]")
    ev = cal["event"]
    when[ev == "scadenza_opzioni_deribit"] = (cal["date"] + pd.Timedelta(hours=8))[ev == "scadenza_opzioni_deribit"]
    m = ev == "scadenza_futures_cme"
    when[m] = (day[m] + pd.Timedelta(hours=16)).dt.tz_localize("Europe/London").dt.tz_convert("UTC")
    m = ev == "borsa_usa_chiusa"
    when[m] = et(day[m], "09:30")
    m = ev == "fine_mese"
    when[m] = cal["date"][m] + pd.Timedelta(days=1)
    cal.insert(1, "available_at", when)
    cal["noto_dal"] = cal["date"] - pd.Timedelta(days=28)
    hv = pd.DataFrame([(pd.Timestamp(t, tz="UTC"), "halving", f"blocco {h}", t[11:]) for t, h in HALVINGS],
                      columns=["available_at", "event", "detail", "time"])
    hv.insert(0, "date", hv["available_at"].dt.floor("D"))
    hv["noto_dal"] = hv["available_at"]   # l'ora esatta si conosce solo quando avviene
    cal = pd.concat([cal, hv]).sort_values(["date", "event"]).drop_duplicates(["date", "event", "detail"])
    cal = cal[cal["date"] >= START]
    cal["noto_dal"] = pd.to_datetime(cal["noto_dal"], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    add(write_public("eventi", "calendario_btc", cal, category="eventi_macro", replace=True,
                     description="Calendario BTC calcolato: scadenze opzioni Deribit e futures CME, fine mese/trimestre, "
                                 "chiusure della borsa USA, halving; available_at = istante dell'evento, noto_dal = "
                                 "da quando è noto (regole fisse: 28 giorni prima; halving all'istante)"))
    days = pd.DataFrame({"date": pd.date_range("2009-01-03", now_utc().tz_convert(None).normalize(), freq="D", tz="UTC")})
    hdates = pd.Series([pd.Timestamp(t, tz="UTC") for t, _ in HALVINGS])
    idx = np.searchsorted(hdates.values, days["date"].values + np.timedelta64(1, "D"), side="right") - 1
    last_h = np.where(idx >= 0, hdates.values[np.maximum(idx, 0)], np.datetime64("2009-01-03"))
    days["available_at"] = days["date"] + pd.Timedelta(days=1)   # stato a fine giornata
    days["epoch"] = idx + 1
    days["days_since_halving"] = ((days["date"] + pd.Timedelta(days=1)).values - last_h) / np.timedelta64(1, "D")
    days["days_since_halving"] = days["days_since_halving"].round(2)
    add(write_public("eventi", "giorni_dal_halving", days, category="eventi_macro",
                     description="Giorni dall'ultimo halving (o dal blocco genesi) a fine giornata, ed epoca (0 = prima del 2012)"))


TASKS = {"auctions": auctions, "tic": tic, "fed": fed, "ecb": ecb, "noaa": noaa, "eia": eia, "bea": bea,
         "calendar": calendar}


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
            print(f"  ! errore {name}: {e}")
    update_public_catalog(ROWS)
    print(f"\nCatalogo aggiornato: {len(ROWS)} file")
    if failed:
        raise SystemExit(f"falliti: {failed}")


if __name__ == "__main__":
    main()
