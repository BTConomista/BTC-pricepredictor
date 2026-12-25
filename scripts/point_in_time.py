"""Point-in-time: QUANDO ogni dato era davvero disponibile.

Ogni serie ha una data di riferimento (`date`: il giorno, la settimana o il mese
a cui il dato si riferisce) e una data di disponibilità (`available_at`, UTC:
il primo istante in cui un operatore poteva conoscerlo). Un backtest deve usare
SOLO `available_at`: agganciare un dato alla sua data di riferimento fa vedere
al modello informazioni dal futuro (look-ahead bias).

Esempi:
- COT della CFTC: posizioni del martedì, pubblicate il venerdì alle 15:30 ET
  (o il lunedì dopo, se in settimana c'è una festività federale); dal 14/12/2026
  due uscite a settimana, con due giorni di ritardo invece di tre;
- CPI di ottobre: datato 1° ottobre su FRED, pubblicato a metà novembre;
- tassi di cambio H.10 della Fed: pubblicati una volta a settimana, il lunedì.

Le regole sono volutamente CONSERVATIVE: nel dubbio il dato viene reso
disponibile più tardi. Si perde un po' di tempestività, ma non si introduce
informazione dal futuro. Le serie che vengono RIVISTE dopo la prima
pubblicazione (PIL, payrolls, ecc.) hanno bisogno dei vintage ALFRED: finché
non li abbiamo sono marcate `serve_vintage` e non vanno usate per addestrare.

Uso principale:
    from point_in_time import load_pit, asof
    df = load_pit("fred/CPIAUCSL.csv")           # aggiunge available_at
    X = asof(df, decision_times, ["value"])     # valore noto a ogni istante
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar
from pandas.tseries.offsets import DateOffset

ROOT = Path(__file__).resolve().parent.parent / "data" / "external"
ET = "America/New_York"
_HOL = USFederalHolidayCalendar().holidays("2004-01-01", "2030-12-31")
HOLIDAYS = set(_HOL.date)

# Chiusure del governo federale USA: le agenzie (CFTC, BLS, BEA, Census) hanno
# sospeso o ritardato le pubblicazioni, poi recuperate nelle settimane seguenti.
SHUTDOWNS = [("2013-10-01", "2013-10-16"), ("2018-12-22", "2019-01-25"), ("2025-10-01", "2025-11-12")]
CATCH_UP = pd.Timedelta(weeks=10)  # margine prudente per il recupero degli arretrati


def _et(local_dates: pd.Series, hhmm: str) -> pd.Series:
    """Data (naive) + ora di New York -> timestamp UTC (gestisce l'ora legale)."""
    h, m = map(int, hhmm.split(":"))
    ts = pd.to_datetime(local_dates).dt.tz_localize(None).dt.normalize() + pd.Timedelta(hours=h, minutes=m)
    return ts.dt.tz_localize(ET, nonexistent="shift_forward", ambiguous=True).dt.tz_convert("UTC")


def _next_business_day(d, n: int = 1):
    """n-esimo giorno lavorativo USA dopo d (salta weekend e festività federali)."""
    d = pd.Timestamp(d).normalize()
    while n:
        d += pd.Timedelta(days=1)
        if d.weekday() < 5 and d.date() not in HOLIDAYS:
            n -= 1
    return d


# Fine verificata del recupero arretrati CFTC: il calendario ufficiale 2026 riporta
# uscite regolari dal 05/01/2026 (report del 30/12/2025). Per gli altri casi, margine prudente.
CFTC_CATCH_UP_END = {"2025-10-01": pd.Timestamp("2026-01-05 15:30", tz=ET).tz_convert("UTC")}

# Statistiche mensili (BLS, BEA, Census): dalle uscite reali ALFRED il recupero è durato molto più
# di 10 settimane. PCE di febbraio 2019 uscito il 29/04/2019; vendite al dettaglio di febbraio 2026
# il 01/04/2026, PCE di febbraio 2026 il 09/04/2026.
MONTHLY_CATCH_UP_END = {
    "2018-12-22": pd.Timestamp("2019-05-01 17:00", tz=ET).tz_convert("UTC"),
    "2025-10-01": pd.Timestamp("2026-04-15 17:00", tz=ET).tz_convert("UTC"),
}


def _shutdown_guard(ref: pd.Series, avail: pd.Series, known_end: dict | None = None):
    """Se la pubblicazione prevista cade durante una chiusura del governo (o nel
    recupero successivo), sposta la disponibilità alla fine del recupero."""
    uncertain = pd.Series(False, index=avail.index)
    for start, end in SHUTDOWNS:
        s = pd.Timestamp(start, tz="UTC")
        stop = (known_end or {}).get(start, pd.Timestamp(end, tz="UTC") + CATCH_UP)
        hit = (avail >= s) & (avail < stop)
        avail = pd.to_datetime(avail.where(~hit, stop), utc=True)
        uncertain |= hit
    return avail, uncertain


# ------------------------------------------------------------------ CFTC
# Dal 14/12/2026 il COT esce due volte a settimana (CFTC, comunicato 9336-26): posizioni del lunedì
# il mercoledì, posizioni del mercoledì il venerdì, sempre alle 15:30 ET.
CFTC_SEMIWEEKLY = pd.Timestamp("2026-12-14")
# Il calendario ufficiale non ha un'uscita per le posizioni del 23/12/2026 (venerdì di Natale):
# se la riga comparisse, vale la prima uscita successiva in calendario.
CFTC_EXCEPTIONS = {pd.Timestamp("2026-12-23"): pd.Timestamp("2026-12-30")}


def _cftc_semiweekly(d: pd.Timestamp) -> pd.Timestamp:
    """Primo mercoledì o venerdì ad almeno due giorni dalle posizioni; se nel mezzo cade una
    festività federale, il primo giorno lavorativo dopo (es. 30/12/2026 -> lunedì 04/01/2027)."""
    if d in CFTC_EXCEPTIONS:
        return CFTC_EXCEPTIONS[d]
    rel = d + pd.Timedelta(days=2)
    while rel.weekday() not in (2, 4):
        rel += pd.Timedelta(days=1)
    if any(x.date() in HOLIDAYS for x in pd.date_range(d + pd.Timedelta(days=1), rel)):
        rel = _next_business_day(rel)
    return rel


def cftc_release(report_dates: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Disponibilità dei report COT.
    Fino all'8/12/2026: venerdì 15:30 ET della settimana del martedì di riferimento; se tra
    mercoledì e venerdì cade una festività federale, il lunedì successivo (o il primo giorno
    lavorativo dopo). Dal 14/12/2026: due uscite a settimana, vedi _cftc_semiweekly.
    Regole verificate sul calendario ufficiale CFTC 2026-2027."""
    out = []
    for d in pd.to_datetime(report_dates).dt.tz_localize(None):
        if d >= CFTC_SEMIWEEKLY:
            out.append(_cftc_semiweekly(d))
            continue
        friday = d + pd.Timedelta(days=(4 - d.weekday()) % 7 or 7)
        week = pd.date_range(d + pd.Timedelta(days=1), friday)
        rel = friday if not any(x.date() in HOLIDAYS for x in week) else _next_business_day(friday)
        out.append(rel)
    avail = _et(pd.Series(out, index=report_dates.index), "15:30")
    return _shutdown_guard(pd.to_datetime(report_dates), avail, CFTC_CATCH_UP_END)


# ------------------------------------------------------------------ Yahoo
# Ora di chiusura locale (+15 minuti di margine) per fuso orario della borsa
CLOSE_LOCAL = {
    "America/New_York": "16:15", "America/Chicago": "16:15", "America/Toronto": "16:15",
    "America/Sao_Paulo": "18:15", "America/Mexico_City": "15:15",
    "Europe/London": "16:45", "Europe/Berlin": "17:45", "Europe/Paris": "17:45",
    "Europe/Rome": "17:45", "Europe/Madrid": "17:45", "Europe/Zurich": "17:45",
    "Europe/Amsterdam": "17:45",
    "Asia/Tokyo": "15:45", "Asia/Shanghai": "15:15", "Asia/Hong_Kong": "16:25",
    "Asia/Seoul": "15:45", "Asia/Taipei": "13:45", "Asia/Kolkata": "15:45",
    "Australia/Sydney": "16:25",
}


def yahoo_available_at(local_dates: pd.Series, tz: str, instrument_type: str) -> pd.Series:
    """Candela giornaliera Yahoo -> istante UTC in cui il close era noto.
    Futures: fine sessione CME (17:00 ET). Valute, crypto e fusi non mappati:
    fine della giornata locale."""
    d = pd.to_datetime(local_dates).dt.tz_localize(None).dt.normalize()
    if instrument_type == "FUTURE":
        hhmm = "17:15"
    elif instrument_type in ("CURRENCY", "CRYPTOCURRENCY") or tz not in CLOSE_LOCAL:
        hhmm = None
    else:
        hhmm = CLOSE_LOCAL[tz]
    if hhmm is None:
        ts = d + pd.Timedelta(days=1)
    else:
        h, m = map(int, hhmm.split(":"))
        ts = d + pd.Timedelta(hours=h, minutes=m)
    return ts.dt.tz_localize(tz, nonexistent="shift_forward", ambiguous=True).dt.tz_convert("UTC")


# ------------------------------------------------------------------ regole FRED e altre fonti
# (tipo, parametri, rivista?)  - date di FRED = inizio del periodo di riferimento
#   next_bd:  giorno lavorativo successivo, ora ET indicata
#   weekly:   giorni dopo la data di riferimento, ora ET
#   monthly:  mesi + giorni dopo l'inizio del periodo, ora ET
#   h10:      tassi di cambio Fed, pubblicati il lunedì della settimana successiva
#   eia:      prezzi spot energia EIA, aggiornati il mercoledì della settimana successiva
FRED_RULES: dict[str, tuple] = {}


def _set(ids, rule, revised=False):
    for i in ids.split():
        FRED_RULES[i] = (rule, revised)


_set("DGS1MO DGS3MO DGS6MO DGS1 DGS2 DGS3 DGS5 DGS7 DGS10 DGS20 DGS30 DFII5 DFII10 "
     "T5YIE T10YIE T5YIFR T10Y2Y T10Y3M DFF DFEDTARU SOFR RRPONTSYD VIXCLS OVXCLS GVZCLS "
     "BAMLH0A0HYM2 BAMLC0A0CM BAMLEMCBPIOAS NASDAQCOM ECBDFR", ("next_bd", "17:00"))
_set("USEPUINDXD WLEMUINDXD", ("next_bd", "17:00"), revised=True)
_set("DTWEXBGS DEXUSEU DEXJPUS DEXCHUS DEXUSUK DEXSZUS DEXKOUS DEXINUS DEXBZUS DEXMXUS", ("h10",))
_set("DCOILWTICO DCOILBRENTEU DHHNGSP", ("eia",))
_set("WALCL WTREGEN WRESBAL", ("weekly", 1, "16:30"))
_set("MORTGAGE30US", ("weekly", 0, "12:00"))
_set("GASREGW", ("weekly", 0, "17:00"))
_set("WRMFNS", ("weekly", 3, "17:00"))
_set("ECBASSETSW", ("weekly", 5, "17:00"))
_set("ICSA", ("weekly", 5, "08:30"), revised=True)
_set("CCSA", ("weekly", 12, "08:30"), revised=True)
_set("NFCI", ("weekly", 5, "08:30"), revised=True)
_set("STLFSI4", ("weekly", 6, "17:00"), revised=True)
_set("TOTLL", ("weekly", 9, "17:00"), revised=True)
_set("THREEFYTP10", ("weekly", 7, "17:00"), revised=True)
# CPI: l'uscita reale (ALFRED 2005-2026) cade tra il 10 e il 26 del mese dopo, fuori dalle
# chiusure del governo; il 20 era in anticipo in 10 mesi su 261. Regola di riserva: il 27.
_set("CPIAUCSL CPILFESL PPIFIS", ("monthly", 1, 26, "08:30"), revised=True)
_set("APU000072610", ("monthly", 1, 26, "08:30"))
_set("PAYEMS UNRATE CES0500000003", ("monthly", 1, 10, "08:30"), revised=True)
# PCE: uscita reale (ALFRED) fino al 3 del secondo mese dopo, fuori dalle chiusure del governo
_set("PCEPI PCEPILFE PSAVERT", ("monthly", 2, 3, "10:00"), revised=True)
_set("JTSJOL", ("monthly", 2, 10, "10:00"), revised=True)
_set("INDPRO RSAFS", ("monthly", 1, 20, "10:00"), revised=True)
_set("HOUST PERMIT", ("monthly", 1, 22, "08:30"), revised=True)
_set("UMCSENT MICH", ("monthly", 1, 0, "10:00"), revised=True)
_set("CSUSHPINSA CSUSHPISA", ("monthly", 3, 0, "09:00"), revised=True)
_set("M2SL BOGMBASE", ("monthly", 1, 28, "13:00"), revised=True)
_set("TOTALSA", ("monthly", 1, 5, "17:00"), revised=True)
_set("MTSDS133FMS", ("monthly", 1, 15, "14:00"), revised=True)
_set("RECPROUSM156N", ("monthly", 3, 0, "17:00"), revised=True)
_set("JPNASSETS", ("monthly", 1, 10, "17:00"))
_set("MYAGM2EZM196N MYAGM2JPM189S MYAGM2CNM189N", ("monthly", 3, 0, "17:00"), revised=True)
_set("IRSTCI01JPM156N IRLTLT01DEM156N IRLTLT01ITM156N IRLTLT01JPM156N IRLTLT01GBM156N", ("monthly", 2, 0, "17:00"))
_set("PCOPPUSDM PALUMUSDM PIORECRUSDM PURANUSDM PNGASEUUSDM PCOALAUUSDM", ("monthly", 1, 10, "17:00"))
_set("EUEPUINDXM CHIEPUINDXM JPNEPUINDXM GEPUCURRENT", ("monthly", 1, 10, "17:00"), revised=True)
_set("ECIALLCIV", ("monthly", 4, 0, "08:30"), revised=True)       # trimestrale
_set("GDPC1 M2V", ("monthly", 4, 0, "10:00"), revised=True)       # trimestrale
_set("GFDEBTN GFDEGDQ188S", ("monthly", 6, 0, "17:00"), revised=True)
_set("EXPINF1YR EXPINF2YR EXPINF5YR EXPINF10YR", ("monthly", 0, 20, "17:00"), revised=True)  # ristimate
_set("GACDFSA066MSFRBPHI GAFDFSA066MSFRBPHI", ("monthly", 0, 22, "08:30"), revised=True)
_set("HSN1F MSACSR", ("monthly", 1, 26, "10:00"), revised=True)
_set("CUSR0000SAH1", ("monthly", 1, 26, "08:30"), revised=True)
_set("MSPUS", ("monthly", 4, 0, "10:00"), revised=True)
_set("GDP A091RC1Q027SBEA", ("monthly", 4, 0, "10:00"), revised=True)      # trimestrale (BEA)
_set("CLVMNACSCAB1GQEA19 CLVMNACSCAB1GQDE JPNRGDPEXP NGDPRSAXDCGBQ", ("monthly", 5, 0, "17:00"), revised=True)
_set("CHNGDPNQDSMEI", ("monthly", 6, 0, "17:00"), revised=True)
_set("NCBEILQ027S BOGZ1FL073164003Q", ("monthly", 5, 15, "12:00"), revised=True)  # Fed Z.1
# annuali FMI (World Economic Outlook di aprile dell'anno dopo) e OMB
_set("GGGDTAUSA188N GGGDTAJPA188N GGGDTAITA188N GGGDTADEA188N GGGDTAFRA188N GGGDTAGBA188N "
     "GGGDTACNA188N FYOIGDA188S", ("monthly", 16, 0, "17:00"), revised=True)

# Fonti non FRED: (regola, rivista?, rischio hindsight?)
OTHER_RULES = {
    # La disponibilità storica e i diritti non sono verificati: le letture
    # intraday e l'ultimo campione giornaliero sono cambiati tra acquisizioni.
    "blockchain_com": (("daily_end", 1), True, True),
    "coinmetrics": (("daily_end", 1), True, False),
    "defillama": (("daily_end", 1), True, False),
    "alternative_me": (("daily_end", 1), False, False),
    "placebo/sunspots_daily": (("daily_end", 1), True, False),
    "placebo/moon_phase": (("deterministic",), False, False),
    "altri/geopolitical_risk_daily": (("daily_end", 7), True, False),
    "altri/fdic_bank_failures": (("daily_end", 1), False, False),
    # il conteggio di un giorno non è garantito il giorno dopo: il 21/12/2026 la fonte non dava ancora
    # il 20 (reports/data-publications/2026-12-21.md) -> prudente due giorni
    "altri/wikipedia": (("daily_end", 2), False, False),
    "altri/lightning_network": (("daily_end", 1), False, False),
    # curve estere e debito USA: pubblicate in giornata o il giorno lavorativo dopo -> prudente
    "ecb": (("next_bd", "17:00"), False, False),
    "bundesbank": (("next_bd", "17:00"), False, False),
    "mof_japan": (("next_bd", "17:00"), False, False),
    "treasury": (("next_bd", "17:00"), False, False),
    # istantanea giornaliera CoinMarketCap: nota subito, ma CMC può ricalcolare il passato
    # (monete aggiunte o tolte, supply corrette) e non conserva le versioni -> prudente
    "cmc_global": (("daily_end", 1), True, False),
    # SCE: pubblicato verso metà del mese successivo alle 11:00 ET; revisioni rare
    "nyfed_sce": (("monthly", 1, 14, "11:00"), False, False),
    "eventi/fomc": (("file",), False, False),
}
# Fonti pubbliche con available_at nel file (download_public_macro.py): fonte -> rivista?
FILE_SOURCES = {
    "treasurydirect": False,                         # esiti d'asta: definitivi
    "tic": True,                                     # TIC: revisioni annuali
    "fed_board": lambda name: name.startswith(("h6_", "g17_")),  # H.10 e H.4.1 definitivi, H.6 e G.17 rivisti
    "ecb_bsi": True, "noaa": True, "eia_861m": True,
    "eventi": False,                                 # calendari e orari ufficiali
    # download_official_sources.py
    "treasury_fiscale": lambda name: name.startswith("deficit"),   # TGA e buyback definitivi
    "treasury_curve": False, "nyfed_mercati": False,
    "nyfed_modelli": True,                           # modelli ristimati su tutto lo storico
    "bea_nipa": True, "census": True, "eia_gas": True,
    "ecb_politica": lambda name: name.startswith("hicp"),
    "wikimedia": False,
}
# Serie ricostruite "col senno di poi": indirizzi degli exchange etichettati in
# seguito e applicati all'indietro, protocolli DeFi aggiunti e riempiti a ritroso.
HINDSIGHT = {"coinmetrics/FlowInExNtv", "coinmetrics/FlowOutExNtv", "coinmetrics/SplyExNtv",
             "defillama/defi_tvl_total"}
# Agenzie federali soggette alle chiusure del governo
GOV_RELEASES = {"monthly", "weekly", "h10", "eia"}

# Versioni ALFRED: la DATA di ogni versione viene da ALFRED (giorno in cui FRED l'ha registrata,
# di norma il giorno del comunicato); l'ORA è assegnata per serie, dall'orario abituale del
# comunicato (ET), scelta prudente dove l'orario è cambiato nel tempo. NON è un orario verificato
# uscita per uscita: i file lo segnano con release_time_verified = False.
ALFRED_RELEASE_TIME = {
    "CPIAUCSL": "08:30", "CPILFESL": "08:30",     # BLS, CPI
    "PAYEMS": "08:30", "UNRATE": "08:30",         # BLS, rapporto sul lavoro
    "M2SL": "16:30",       # Fed H.6: giovedì 16:30 fino al 2021, poi 13:00 -> 16:30 prudente
    "PCEPI": "10:00", "PCEPILFE": "10:00",       # BEA: di norma 08:30; 10:00 prudente
    "GDPC1": "10:00",                             # BEA: di norma 08:30; 10:00 prudente
    "ICSA": "08:30",                              # Dipartimento del Lavoro, giovedì
    "INDPRO": "09:15",                            # Fed G.17
    "RSAFS": "08:30",                             # Census
}

# Serie FRED con data di prima uscita nota da ALFRED: si usa quella al posto della regola.
# Le serie dello stesso comunicato (stesso giorno e ora) prendono la data della serie madre.
# ATTENZIONE: cambia solo QUANDO il dato era noto, non il VALORE: il CSV FRED contiene i valori
# rivisti di oggi e resta "serve_vintage". Per i backtest si usano i file alfred/.
SAME_RELEASE = {
    "CPIAUCSL": "CPIAUCSL", "CPILFESL": "CPILFESL", "CUSR0000SAH1": "CPIAUCSL", "APU000072610": "CPIAUCSL",
    "PAYEMS": "PAYEMS", "UNRATE": "UNRATE", "CES0500000003": "PAYEMS",
    "M2SL": "M2SL",
    "PCEPI": "PCEPI", "PCEPILFE": "PCEPILFE", "PSAVERT": "PCEPI",
    "GDPC1": "GDPC1", "GDP": "GDPC1",
    "ICSA": "ICSA", "INDPRO": "INDPRO", "RSAFS": "RSAFS",
}
_RELEASE_CACHE: dict[str, pd.Series] = {}


def first_release_times(series_id: str) -> pd.Series | None:
    """date di riferimento -> istante della prima pubblicazione (ALFRED), se scaricato."""
    if series_id not in _RELEASE_CACHE:
        f = ROOT / "alfred" / f"{series_id}_first_release.csv"
        if not f.exists():
            return None
        df = pd.read_csv(f, usecols=["date", "available_at"])
        rel = pd.to_datetime(df["available_at"], utc=True)
        rel.index = pd.to_datetime(df["date"], utc=True)
        _RELEASE_CACHE[series_id] = rel
    return _RELEASE_CACHE[series_id]


def rule_for(file: str):
    """Restituisce (regola, rivista?, hindsight?) per un file del catalogo."""
    src, name = file.split("/", 1)
    key = file.removesuffix(".csv")
    if src == "fred":
        rule, revised = FRED_RULES.get(name.removesuffix(".csv"), (("monthly", 3, 0, "17:00"), True))
        return rule, revised, False
    if src in ("yahoo", "cftc", "binance", "timeframes"):
        return (("file",), False, False)
    if src in FILE_SOURCES:   # fonti pubbliche aggiunte a dic 2026: available_at calcolato al download
        revised = FILE_SOURCES[src](name) if callable(FILE_SOURCES[src]) else FILE_SOURCES[src]
        return (("file",), revised, False)
    if src == "alfred":  # versioni storiche: available_at = data di pubblicazione di ogni versione
        return (("file",), False, False)
    if src == "mcap":  # available_at nel file; l'oro usa uno stock stimato col senno di poi
        return (("file",), name.startswith("gold"), False)
    for k, v in OTHER_RULES.items():
        if key.startswith(k):
            return v[0], v[1], key in HINDSIGHT or v[2]
    return ("daily_end", 1), True, False


def available_at(file: str, dates: pd.Series, releases: bool = True) -> tuple[pd.Series, pd.Series]:
    """Calcola available_at (UTC) e un flag di incertezza per ogni riga.
    Con releases=True le serie in SAME_RELEASE usano la data reale di prima uscita (ALFRED)."""
    rule = rule_for(file)[0]
    d = pd.to_datetime(dates, utc=True)
    kind = rule[0]
    if kind == "next_bd":
        out = _et(d.dt.tz_localize(None).map(_next_business_day), rule[1])
    elif kind == "weekly":
        out = _et(d.dt.tz_localize(None) + pd.Timedelta(days=rule[1]), rule[2])
    elif kind == "monthly":
        base = d.dt.tz_localize(None) + DateOffset(months=rule[1]) + pd.Timedelta(days=rule[2])
        out = _et(base, rule[3])
    elif kind == "h10":   # lunedì successivo alla settimana di riferimento (martedì se festivo)
        mon = d.dt.tz_localize(None).map(lambda x: x + pd.Timedelta(days=7 - x.weekday()))
        mon = mon.map(lambda x: x if x.date() not in HOLIDAYS else _next_business_day(x))
        out = _et(mon, "16:15")
    elif kind == "eia":   # mercoledì della settimana successiva
        wed = d.dt.tz_localize(None).map(lambda x: x + pd.Timedelta(days=9 - x.weekday()))
        out = _et(wed, "17:00")
    elif kind == "daily_end":
        out = d.dt.normalize() + pd.Timedelta(days=rule[1], hours=1)
    elif kind == "deterministic":
        out = d.dt.normalize()
    else:
        raise ValueError(f"nessuna regola calcolabile per {file}")
    uncertain = pd.Series(False, index=d.index)
    if kind in GOV_RELEASES and file.startswith("fred/"):
        out, uncertain = _shutdown_guard(d, out, MONTHLY_CATCH_UP_END if kind == "monthly" else None)
    sid = file.removeprefix("fred/").removesuffix(".csv")
    if releases and file.startswith("fred/") and sid in SAME_RELEASE:
        rel = first_release_times(SAME_RELEASE[sid])
        if rel is not None:
            actual = pd.to_datetime(d.map(rel), utc=True)
            out = pd.to_datetime(actual.where(actual.notna(), out), utc=True)
            uncertain = uncertain & actual.isna()
            out.attrs["alfred_date"] = actual.notna()   # data ALFRED, ora assegnata
    return out, uncertain


class PointInTimeError(ValueError):
    """Serie non ammessa: userebbe valori che all'epoca non erano noti."""


# Unico stato ammesso per default: regola di disponibilità definita e dato mai rivisto.
# Gli altri stati vanno sbloccati esplicitamente, e solo per analisi esplorative.
BACKTEST_STATUSES = frozenset({"ok"})
_CATALOG_CACHE: dict[str, str] | None = None


def _status_of(file: str) -> str:
    # Il catalogo storico può ancora dire "ok": questi file non sono
    # utilizzabili neppure con uno sblocco esplorativo della temporalità.
    # The catalog's PIT status is not permission to use a provider in
    # software/model development. Do this before opening any series.
    from source_policy_audit import provider_for, QUARANTINED
    try:
        provider = provider_for(file)
    except ValueError as exc:
        raise PointInTimeError(f"{file}: percorso non valido") from exc
    if provider in QUARANTINED:
        raise PointInTimeError(f"{file}: quarantena fonte (diritti e vintage non verificati)")
    if file in {"private/polymarket/markets.csv", "private/polymarket/markets_legacy_unverified.csv"}:
        raise PointInTimeError(f"{file}: inventario NON point-in-time; usare solo istantanee con data di acquisizione verificata")
    global _CATALOG_CACHE
    if _CATALOG_CACHE is None:
        cat = pd.read_csv(ROOT / "catalog.csv")
        _CATALOG_CACHE = dict(zip(cat["file"], cat["pit_status"]))
        tf = ROOT / "timeframes" / "catalog.csv"   # altri timeframe: stesso stato della serie di partenza
        if tf.exists():
            t = pd.read_csv(tf)
            _CATALOG_CACHE.update(zip(t["file"], t["pit_status"]))
        from data_store import PRIVATE_CATALOG     # dati privati (mai nel repository): "private/..."
        if PRIVATE_CATALOG.exists():
            p = pd.read_csv(PRIVATE_CATALOG)
            _CATALOG_CACHE.update(zip(p["file"], p["pit_status"]))
    if file not in _CATALOG_CACHE:
        # fail-closed: una serie senza stato nel catalogo non è ammessa
        raise PointInTimeError(f"{file}: assente dal catalogo, stato point-in-time sconosciuto")
    status = _CATALOG_CACHE[file]
    # The revision log is not a vintage reconstruction. Even if an older
    # catalog says "ok", a replaced value may carry its original release
    # timestamp. Block this path (and its derived timeframes) until a
    # genuine vintage reconstruction is implemented.
    bases = {file}
    if file.startswith("timeframes/"):
        tc = ROOT / "timeframes" / "catalog.csv"
        if tc.exists():
            tf = pd.read_csv(tc, usecols=["file", "base_file"])
            if tf["file"].duplicated().any():
                raise PointInTimeError("catalogo timeframe con chiavi duplicate")
            parent = dict(zip(tf["file"], tf["base_file"]))
            node = file
            while node in parent:
                node = parent[node]
                if pd.isna(node) or node in bases:
                    raise PointInTimeError(f"{file}: dipendenza timeframe mancante o ciclica")
                try:
                    if provider_for(node) in QUARANTINED:
                        raise PointInTimeError(f"{file}: quarantena fonte padre {node}")
                except ValueError as exc:
                    raise PointInTimeError(f"{file}: dipendenza non ammessa: {node}") from exc
                bases.add(node)
    if status == "ok":
        from data_store import REVISIONS
        log = ROOT / REVISIONS
        if log.exists():
            revised = set(pd.read_csv(log, usecols=["file"])["file"])
            if bases & revised:
                status = "rivista_senza_vintage"
    return status


def _verified_flag(series: pd.Series) -> pd.Series:
    # bool("False") and bool(float("nan")) are True; only explicit true is verified.
    return series.astype("string").str.strip().str.lower().eq("true").fillna(False).astype(bool)


def _end_of_et_day(avail: pd.Series, mask: pd.Series) -> pd.Series:
    """Sposta a mezzanotte di New York (fine del giorno di uscita) le righe con ora non verificata."""
    et = avail.dt.tz_convert(ET)
    # Move to the following calendar midnight, not 24 elapsed hours across DST.
    midnight = et.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    eod = midnight.dt.tz_localize(ET).dt.tz_convert("UTC")
    return pd.to_datetime(avail.where(~mask.values, eod), utc=True)


BAR_SPANS = {"1h": pd.Timedelta(hours=1), "4h": pd.Timedelta(hours=4),
             "1d": pd.Timedelta(days=1), "1w": pd.Timedelta(days=7)}


def timeframe_end(start: pd.Series, timeframe: str) -> pd.Series:
    if timeframe == "1M":
        return start + pd.DateOffset(months=1)
    return start + BAR_SPANS[timeframe]


def load_pit(file: str, allow: frozenset[str] | set[str] = BACKTEST_STATUSES,
             keep_adjusted: bool = False, unverified_time: str = "assigned",
             include_estimates: bool = False) -> pd.DataFrame:
    """Carica una serie con available_at (UTC), ordinata per disponibilità.

    RESTRITTIVO PER DEFAULT: accetta solo serie con pit_status "ok". Le serie riviste
    (CPI, payrolls, ...) o ricostruite a posteriori vengono RIFIUTATE con un errore,
    non con un avviso: un controllo sui timestamp non può accorgersi che il valore
    stesso è stato rivisto mesi dopo.

    `allow` permette di sbloccare altri stati, solo per esplorazione; anche in quel
    caso asof() li rifiuta, a meno che non gli si passi lo stesso permesso.
    `adj_close` (Yahoo) viene scartato: è ricalcolato all'indietro a ogni dividendo,
    quindi i suoi LIVELLI passati cambiano nel tempo.

    `unverified_time`: per le righe con `release_time_verified = False` (data di uscita da
    ALFRED, ora assegnata per serie) "assigned" usa l'ora assegnata; "end_of_day" sposta la
    disponibilità alla mezzanotte ET del giorno di uscita. Da usare nei test intraday finché
    gli orari non sono verificati uscita per uscita. Le due scelte possono differire
    anche alle 00:00 UTC, prima della mezzanotte di New York.
    Le stime di funding sono escluse, anche dagli aggregati che le contengono.
    include_estimates=True le espone soltanto per esplorazione, con stato non ammesso da asof() di default.
    """
    status = _status_of(file)
    if status not in allow:
        raise PointInTimeError(
            f"{file}: pit_status='{status}' non ammesso (ammessi: {sorted(allow)}). "
            "Serve la versione storica (vintage) del dato, non quella rivista di oggi.")
    from data_store import PRIVATE, PRIVATE_PREFIX
    path = PRIVATE / file.removeprefix(PRIVATE_PREFIX) if file.startswith(PRIVATE_PREFIX) else ROOT / file
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"], utc=True)
    if "available_at" in df:
        df["available_at"] = pd.to_datetime(df["available_at"], utc=True)
    else:
        out, unc = available_at(file, df["date"])
        df["available_at"] = out
        df["release_uncertain"] = unc.values
        if "alfred_date" in out.attrs:
            df["release_time_verified"] = False   # data da ALFRED o regola: ora mai verificata
    if file.startswith("timeframes/"):
        tf = file.rsplit("_", 1)[-1].removesuffix(".csv")
        if tf in BAR_SPANS or tf == "1M":
            end = timeframe_end(df["date"], tf)
            df["available_at"] = df["available_at"].mask(df["available_at"] < end, end)
        if tf != "1h":   # 1h = raccolto direttamente, gli altri sono aggregati
            if "coverage_status" not in df:
                if "rischio_hindsight" not in allow:
                    raise PointInTimeError(f"{file}: aggregato storico senza verifica calendario/copertura")
                status = "rischio_hindsight"
            elif "rischio_hindsight" not in allow:
                df = df.loc[df["coverage_status"].eq("complete")].copy()
            elif not df["coverage_status"].eq("complete").all():
                status = "rischio_hindsight"
    if "is_estimate" in df:
        # Never mistake an unknown flag for a verified official value.
        estimated = df["is_estimate"].astype(str).str.strip().str.lower().ne("false")
        if include_estimates:
            if estimated.any():
                status = "rischio_hindsight"
        else:
            df = df.loc[~estimated].copy()
    if unverified_time not in ("assigned", "end_of_day"):
        raise ValueError("unverified_time: 'assigned' oppure 'end_of_day'")
    if unverified_time == "end_of_day" and "release_time_verified" in df:
        df["available_at"] = _end_of_et_day(df["available_at"], ~_verified_flag(df["release_time_verified"]))
    if "adj_close" in df and not keep_adjusted:
        df = df.drop(columns="adj_close")
    df = df.sort_values("available_at").reset_index(drop=True)
    df.attrs.update(pit_file=file, pit_status=status)
    return df


def asof(df: pd.DataFrame, decision_times, cols: list[str],
         allow: frozenset[str] | set[str] = BACKTEST_STATUSES) -> pd.DataFrame:
    """Per ogni istante di decisione, l'ultimo valore GIÀ disponibile (mai dal futuro).

    Accetta solo DataFrame prodotti da load_pit() con uno stato ammesso: un CSV letto
    direttamente o una serie sbloccata per esplorazione vengono rifiutati.
    """
    status = df.attrs.get("pit_status")
    if status is None:
        raise PointInTimeError("DataFrame non caricato con load_pit(): provenienza non verificabile")
    if status not in allow:
        raise PointInTimeError(f"{df.attrs.get('pit_file')}: pit_status='{status}' non ammesso nel join")
    if str(df.attrs.get("pit_file", "")).startswith("private/polymarket/") and "market_id" in df:
        if df["market_id"].nunique() > 1:
            raise PointInTimeError("Polymarket: filtrare un singolo market_id prima del join asof")
    t = pd.DataFrame({"decision_time": pd.to_datetime(decision_times, utc=True).astype("datetime64[ns, UTC]")})
    t = t.sort_values("decision_time")
    right = df[["available_at"] + cols].dropna(subset=["available_at"])
    right = right.assign(available_at=right["available_at"].astype("datetime64[ns, UTC]"))
    right = right.drop_duplicates().sort_values("available_at")
    if right["available_at"].duplicated().any():
        raise PointInTimeError("più valori confliggenti allo stesso istante: usare serie e periodi espliciti")
    out = pd.merge_asof(t, right, left_on="decision_time", right_on="available_at",
                        direction="backward", allow_exact_matches=True)
    return out.set_index("decision_time")


def as_known_at(file: str, decision_times, lags: tuple[int, ...] = (0, 12),
                unverified_time: str = "assigned") -> pd.DataFrame:
    """Per ogni istante t, la serie COME ERA NOTA a t (tabella delle versioni ALFRED).

    Restituisce, per ogni t: il periodo più recente già pubblicato (`ref_date`) e il suo
    valore (`value_lag0`), più il valore di k periodi prima come noto ALLO STESSO istante
    (`value_lag12`, ...): così una variazione annua usa solo numeri visibili a t, compreso
    il valore di un anno prima nella versione rivista fino a quel momento.
    I ritardi sono in periodi della serie: per una variazione annua 12 (mensile), 4
    (trimestrale), 52 (settimanale). `unverified_time` come in load_pit().
    """
    if _status_of(file) != "vintage":
        raise PointInTimeError(f"{file}: non è una tabella di versioni (stato 'vintage')")
    v = pd.read_csv(ROOT / file, parse_dates=["date", "available_at"])
    v["date"] = pd.to_datetime(v["date"], utc=True)
    v["available_at"] = pd.to_datetime(v["available_at"], utc=True)
    if unverified_time not in ("assigned", "end_of_day"):
        raise ValueError("unverified_time: 'assigned' oppure 'end_of_day'")
    if unverified_time == "end_of_day" and "release_time_verified" in v:
        v["available_at"] = _end_of_et_day(v["available_at"], ~_verified_flag(v["release_time_verified"]))
    gap = pd.Series(v["date"].unique()).sort_values().diff().dt.days.median()
    step = pd.DateOffset(weeks=1) if gap <= 8 else pd.DateOffset(months=3 if gap > 45 else 1)
    v = v.sort_values("available_at")
    times = pd.to_datetime(decision_times, utc=True)
    rows = []
    for t in times:
        known = v[v["available_at"] <= t]
        if known.empty:
            rows.append({"decision_time": t})
            continue
        cur = known.drop_duplicates("date", keep="last").set_index("date")["value"].sort_index()
        ref = cur.index[-1]
        r = {"decision_time": t, "ref_date": ref}
        for k in lags:
            d = ref - step * k
            r[f"value_lag{k}"] = cur.get(d)
        rows.append(r)
    return pd.DataFrame(rows).set_index("decision_time")


def sync_catalog(cat: pd.DataFrame) -> pd.DataFrame:
    """Riallinea prima data, ultima data e numero di righe ai file: il processo quotidiano esterno aggiunge
    righe ai CSV senza passare da qui, e il catalogo restava indietro."""
    for i, f in cat["file"].items():
        path = ROOT / f
        if not path.exists() or "date" not in pd.read_csv(path, nrows=0).columns:
            continue
        d = pd.read_csv(path, usecols=["date"])["date"].astype(str).str[:10]   # ISO: l'ordine alfabetico è cronologico
        if len(d):
            cat.loc[i, ["first", "last", "rows"]] = [d.min(), d.max(), len(d)]
    return cat


def annotate_catalog() -> pd.DataFrame:
    """Aggiunge al catalogo regola di disponibilità, revisioni e stato point-in-time."""
    cat = sync_catalog(pd.read_csv(ROOT / "catalog.csv"))
    rows = []
    for f in cat["file"]:
        rule, revised, hindsight = rule_for(f)
        if f.startswith("cftc/"):
            rule_txt = ("15:30 ET: fino all'8/12/2026 il venerdì dopo il martedì di riferimento (lunedì se festività); "
                        "dal 14/12/2026 lunedì -> mercoledì e mercoledì -> venerdì")
        elif f.startswith("yahoo/"):
            rule_txt = "chiusura della borsa locale (+15 min), calcolata al download"
        elif f.startswith("alfred/"):
            sid = f.removeprefix("alfred/").split("_")[0]
            rule_txt = (f"data della versione (ALFRED); ora assegnata {ALFRED_RELEASE_TIME.get(sid, '?')} ET, "
                        "non verificata uscita per uscita")
        elif f.startswith("binance/"):
            rule_txt = ("funding: istante del regolamento; open interest: chiusura della barra, "
                        "fotografie a 5 minuti considerate note 5 minuti dopo")
        elif f.startswith("mcap/"):
            rule_txt = "prezzo alla chiusura; azioni dal giorno dopo il deposito SEC"
        elif f.split("/")[0] in FILE_SOURCES and not f.startswith("eventi/fomc"):
            rule_txt = "available_at nel file, calcolato al download; prudente dove l'ora non è verificata"
        else:
            rule_txt = "/".join(str(x) for x in rule)
            sid = f.removeprefix("fred/").removesuffix(".csv")
            if f.startswith("fred/") and sid in SAME_RELEASE:
                rule_txt = (f"data di uscita ALFRED ({SAME_RELEASE[sid]}), ora assegnata "
                            f"{ALFRED_RELEASE_TIME[SAME_RELEASE[sid]]} ET; riserva {rule_txt}")
        if f.startswith("alfred/") and f.endswith("_vintages.csv"):
            status = "vintage"                # tabella di tutte le versioni: usare as_known_at()
        elif hindsight:
            status = "rischio_hindsight"
        elif revised and f.startswith("fred/"):
            status = "serve_vintage"          # vintage disponibili su ALFRED
        elif revised:
            status = "rivista_senza_vintage"  # la fonte non conserva le versioni passate
        else:
            status = "ok"
        rows.append({"availability_rule": rule_txt, "revised": revised, "hindsight_risk": hindsight,
                     "pit_status": status})
    from external_catalog import PROXIES
    for r, f in zip(rows, cat["file"]):
        p = PROXIES.get(f)
        r["proxy_of"] = p[0] if p else ""
        r["proxy_note"] = p[1] if p else ""
    extra = pd.DataFrame(rows)
    cat = pd.concat([cat.drop(columns=[c for c in extra.columns if c in cat]), extra], axis=1)
    cat.to_csv(ROOT / "catalog.csv", index=False)
    global _CATALOG_CACHE
    _CATALOG_CACHE = None
    return cat


if __name__ == "__main__":
    c = annotate_catalog()
    print(c["pit_status"].value_counts().to_string())
