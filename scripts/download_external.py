"""Scarica le variabili esterne (macro, cross-asset, on-chain, sentiment).

Finestra: dal 2005-01-01. L'analisi parte dal 2010, ma servono alcuni anni
"di riscaldamento" per calcolare variazioni annue (es. CPI YoY), medie mobili
lunghe e z-score già nel 2010.

Output: data/external/<fonte>/<serie>.csv e data/external/catalog.csv
(una riga per serie: fonte, categoria, descrizione, frequenza, prima e ultima data).

Uso:  python scripts/download_external.py [--only fred,yahoo,blockchain,coinmetrics,llama,fng,cftc,alt,rates,ecb,treasury,mcap]
"""

from __future__ import annotations

import argparse
import io
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from data_store import keep_history, read
from external_catalog import (BLOCKCHAIN_COM, CFTC_DISAGG, CFTC_TFF, COINMETRICS, ECB_YC, FRED,
                              GOLD_STOCK_T, MOF_JGB, SEC_CIK, YAHOO)
from point_in_time import annotate_catalog, cftc_release, yahoo_available_at

ROOT = Path(__file__).resolve().parent.parent / "data" / "external"
START = "2005-01-01"
START_TS = int(pd.Timestamp(START).timestamp())
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (btc-pricepredictor-research)"
CATALOG: list[dict] = []


def get(url: str, params: dict | None = None, retries: int = 5, timeout: int = 90,
        headers: dict | None = None):
    for attempt in range(retries):
        try:
            r = S.get(url, params=params, timeout=timeout, headers=headers)
            if r.status_code == 429:
                time.sleep(15 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            if attempt == retries - 1:
                raise
            time.sleep(3 * 2 ** attempt)
    raise RuntimeError(f"troppi tentativi: {url}")


def infer_freq(dates: pd.Series) -> str:
    gap = pd.Series(dates.unique()).sort_values().diff().dt.days.median()  # vintage: date ripetute
    if gap <= 1.5:
        return "giornaliera"
    if gap <= 8:
        return "settimanale"
    if gap <= 32:
        return "mensile"
    if gap <= 95:
        return "trimestrale"
    return "annuale"


def store(source: str, key: str, df: pd.DataFrame, cat: str, desc: str) -> None:
    df = df.dropna(how="all", subset=df.columns[1:]).sort_values("date", kind="stable")
    df = df[df["date"] >= pd.Timestamp(START, tz="UTC")]
    if df.empty:
        print(f"  ! {source}/{key}: nessun dato dopo {START}")
        return
    fname = re.sub(r"[^A-Za-z0-9_.-]", "_", key) + ".csv"
    d = ROOT / source
    d.mkdir(parents=True, exist_ok=True)
    if "available_at" in df:  # timestamp completo, non solo la data
        df = df.assign(available_at=df["available_at"].dt.strftime("%Y-%m-%dT%H:%M:%SZ"))
    df.to_csv(d / fname, index=False, date_format="%Y-%m-%d", float_format="%.10g")
    CATALOG.append({"source": source, "series": key, "file": f"{source}/{fname}", "category": cat,
                    "description": desc, "frequency": infer_freq(df["date"]),
                    "first": df["date"].min().date(), "last": df["date"].max().date(), "rows": len(df)})
    print(f"  {source}/{key:22s} {len(df):>6,d} righe  {df['date'].min():%Y-%m-%d} -> {df['date'].max():%Y-%m-%d}")


def store_intraday(source: str, key: str, df: pd.DataFrame, freq: str, cat: str, desc: str) -> None:
    """Serie più fitta del giorno: `date` con l'ora UTC, nessuna aggregazione."""
    df.to_csv(ROOT / source / f"{key}.csv", index=False, date_format="%Y-%m-%dT%H:%M:%SZ", float_format="%.10g")
    CATALOG.append({"source": source, "series": key, "file": f"{source}/{key}.csv", "category": cat,
                    "description": desc, "frequency": freq, "first": df["date"].min().date(),
                    "last": df["date"].max().date(), "rows": len(df)})
    print(f"  {source}/{key:22s} {len(df):>6,d} righe  {df['date'].min():%Y-%m-%d} -> {df['date'].max():%Y-%m-%d}")


def safe(fn, *args):
    try:
        fn(*args)
    except Exception as e:  # una serie che fallisce non deve fermare le altre
        print(f"  ! errore {args[0] if args else ''}: {e}")


# ------------------------------------------------------------------ fonti
def fred(sid: str, cat: str, desc: str) -> None:
    r = get("https://fred.stlouisfed.org/graph/fredgraph.csv", {"id": sid, "cosd": START}, timeout=60,
            # FRED risponde solo ai client "standard" (curl, wget, python-requests)
            headers={"User-Agent": requests.utils.default_user_agent()})
    df = pd.read_csv(io.StringIO(r.text), na_values=["."])
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"], utc=True)
    store("fred", sid, df, cat, desc)
    time.sleep(0.5)


def yahoo(ticker: str, cat: str, desc: str) -> None:
    r = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}",
            {"period1": START_TS, "period2": int(time.time()), "interval": "1d",
             "events": "div,splits", "includeAdjustedClose": "true"})
    res = r.json()["chart"]["result"][0]
    if "timestamp" not in res:
        raise ValueError("nessuna candela")
    q = res["indicators"]["quote"][0]
    meta = res["meta"]
    tz = meta["exchangeTimezoneName"]
    # data di seduta LOCALE: Yahoo dà l'inizio della seduta in UTC, che per Sydney
    # (estate australe) cade il giorno prima -> la data UTC sarebbe sbagliata di un giorno
    local = pd.to_datetime(res["timestamp"], unit="s", utc=True).tz_convert(tz)
    local_date = pd.Series(local.tz_localize(None).normalize())
    df = pd.DataFrame({"date": local_date.dt.tz_localize("UTC"),
                       "open": q["open"], "high": q["high"], "low": q["low"],
                       "close": q["close"], "volume": q["volume"]})
    adj = res["indicators"].get("adjclose")
    if adj:
        df["adj_close"] = adj[0]["adjclose"]
    df["available_at"] = yahoo_available_at(local_date, tz, meta.get("instrumentType", ""))
    df = df.dropna(subset=["close"]).drop_duplicates("date", keep="last")
    df = df[df["available_at"] <= pd.Timestamp.now(tz="UTC")]  # scarta la seduta non ancora chiusa
    store("yahoo", ticker, df, cat, desc)
    time.sleep(0.6)


def normalize_blockchain(chart: str, values: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Trasformazione pura del formato della risposta (nessun accesso alla fonte).
    Il risultato NON stabilisce la data di acquisizione o i diritti dei dati.
    L'ultimo giorno di una serie intraday può essere incompleto e si esclude."""
    df = pd.DataFrame(values).rename(columns={"x": "date", "y": "value"})
    df["date"] = pd.to_datetime(df["date"], unit="s", utc=True)
    df = df.sort_values("date").drop_duplicates("date", keep="last")
    raw = df.copy()
    day = df["date"].dt.normalize()
    if day.duplicated().any():
        df, day = df[day < day.max()], day[day < day.max()]
    if chart == "mempool-size":
        df = df.assign(value_mean=df.groupby(day)["value"].transform("mean"))
    return raw, df.assign(date=day).drop_duplicates("date", keep="last")


def blockchain(chart: str, cat: str, desc: str) -> None:
    # L'API aperta non conferma il diritto di ripubblicare o usare i dati per
    # ricerca modellistica, né la provenienza delle versioni storiche.
    # Nessuna richiesta e nessuna sovrascrittura dei CSV esistenti.
    raise PermissionError("Blockchain.com in quarantena: verificare condizioni di riuso e vintage prima di acquisire")


def coinmetrics() -> None:
    url = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
    params = {"assets": "btc", "metrics": ",".join(COINMETRICS), "frequency": "1d",
              "start_time": "2009-01-03", "page_size": 10000, "ignore_unsupported_errors": "true"}
    rows = []
    while url:
        d = get(url, params).json()
        rows += d["data"]
        url, params = d.get("next_page_url"), None
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["time"], utc=True)
    for m, (cat, desc) in COINMETRICS.items():
        if m in df:
            store("coinmetrics", m, df[["date", m]].rename(columns={m: "value"}).astype({"value": float}), cat, desc)


def llama() -> None:
    d = get("https://stablecoins.llama.fi/stablecoincharts/all").json()
    df = pd.DataFrame({"date": pd.to_datetime([int(x["date"]) for x in d], unit="s", utc=True),
                       "value": [x["totalCirculatingUSD"].get("peggedUSD") for x in d]})
    store("defillama", "stablecoins_total", df, "stablecoin", "Capitalizzazione totale stablecoin in USD")
    for sid, name in [(1, "USDT"), (2, "USDC")]:
        d = get(f"https://stablecoins.llama.fi/stablecoincharts/all?stablecoin={sid}").json()
        df = pd.DataFrame({"date": pd.to_datetime([int(x["date"]) for x in d], unit="s", utc=True),
                           "value": [x["totalCirculatingUSD"].get("peggedUSD") for x in d]})
        store("defillama", f"stablecoin_{name}", df, "stablecoin", f"Capitalizzazione {name}")
    d = get("https://api.llama.fi/v2/historicalChainTvl").json()
    df = pd.DataFrame({"date": pd.to_datetime([int(x["date"]) for x in d], unit="s", utc=True),
                       "value": [x["tvl"] for x in d]})
    store("defillama", "defi_tvl_total", df, "crypto", "Valore totale bloccato nella DeFi (TVL)")


def fng() -> None:
    d = get("https://api.alternative.me/fng/", {"limit": 0, "format": "json"}).json()["data"]
    df = pd.DataFrame({"date": pd.to_datetime([int(x["timestamp"]) for x in d], unit="s", utc=True),
                       "value": [int(x["value"]) for x in d]})
    store("alternative_me", "fear_greed", df, "sentiment", "Crypto Fear & Greed Index (0-100)")


def _cot(dataset: str, code: str, cols: list[str], key: str, cat: str, desc: str) -> None:
    url = f"https://publicreporting.cftc.gov/resource/{dataset}.json"
    d = get(url, {"cftc_contract_market_code": code, "$limit": 50000,
                  "$select": ",".join(["report_date_as_yyyy_mm_dd"] + cols)}).json()
    df = pd.DataFrame(d)
    if df.empty:
        print(f"  ! cftc {code}: vuoto")
        return
    df = df.rename(columns={"report_date_as_yyyy_mm_dd": "date"})
    df["date"] = pd.to_datetime(df["date"], utc=True)
    for c in df.columns[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.groupby("date", as_index=False).sum(min_count=1)  # eventuali righe doppie
    # i dati sono del martedì ma escono il venerdì (o dopo): vedi point_in_time.py
    df["available_at"], df["release_uncertain"] = cftc_release(df["date"])
    store("cftc", key, df, cat, f"COT {desc}: open interest e posizioni per categoria di operatore")


def cftc() -> None:
    tff = ["open_interest_all", "asset_mgr_positions_long", "asset_mgr_positions_short",
           "lev_money_positions_long", "lev_money_positions_short",
           "dealer_positions_long_all", "dealer_positions_short_all"]
    for code, (key, cat, desc) in CFTC_TFF.items():
        safe(_cot, "gpe5-46if", code, tff, key, cat, desc)
    dis = ["open_interest_all", "prod_merc_positions_long", "prod_merc_positions_short",
           "swap_positions_long_all", "swap__positions_short_all",
           "m_money_positions_long_all", "m_money_positions_short_all"]
    for code, (key, desc) in CFTC_DISAGG.items():
        safe(_cot, "72hh-3qpy", code, dis, key, "posizionamento", desc)


def rates() -> None:
    """Rendimenti dei titoli di Stato esteri, giornalieri."""
    ecb_bundesbank()
    mof()


def ecb_bundesbank() -> None:
    for tenor, sr in ECB_YC.items():
        r = get(f"https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.{sr}",
                {"format": "csvdata", "startPeriod": START})
        e = pd.read_csv(io.StringIO(r.text))
        df = pd.DataFrame({"date": pd.to_datetime(e["TIME_PERIOD"], utc=True), "value": e["OBS_VALUE"]})
        store("ecb", f"yc_aaa_{tenor}", df, "tassi_esteri", f"Area euro: curva AAA, scadenza {tenor} (BCE)")
    r = get("https://api.statistiken.bundesbank.de/rest/data/BBSIS/"
            "D.I.ZST.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A", {"format": "csv", "lang": "en"})
    b = pd.read_csv(io.StringIO(r.content.decode("utf-8-sig")), skiprows=9, header=None,
                    usecols=[0, 1], names=["date", "value"], na_values=["."])
    b["date"] = pd.to_datetime(b["date"], utc=True, errors="coerce")
    store("bundesbank", "bund_10y", b.dropna(), "tassi_esteri", "Germania: Bund 10 anni (Bundesbank, Svensson)")


def mof() -> None:
    base = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
    parts = []
    for url in [base + "historical/jgbcme_all.csv", base + "jgbcme.csv"]:
        t = get(url).text
        parts.append(pd.read_csv(io.StringIO(t), skiprows=1, na_values=["-"]))
    j = pd.concat(parts)
    j["date"] = pd.to_datetime(j["Date"], format="%Y/%m/%d", utc=True, errors="coerce")
    j = j.dropna(subset=["date"]).drop_duplicates("date", keep="last")
    for tenor in MOF_JGB:
        df = j[["date", tenor]].rename(columns={tenor: "value"})
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        store("mof_japan", f"jgb_{tenor}", df, "tassi_esteri", f"Giappone: JGB {tenor} (Ministero delle Finanze)")


def treasury() -> None:
    """Debito federale USA giornaliero (Debt to the Penny, dal 1993)."""
    url = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v2/accounting/od/debt_to_penny"
    rows, page = [], 1
    while True:
        d = get(url, {"fields": "record_date,tot_pub_debt_out_amt,debt_held_public_amt,intragov_hold_amt",
                      "filter": f"record_date:gte:{START}", "page[size]": 10000, "page[number]": page}).json()
        rows += d["data"]
        if page >= d["meta"]["total-pages"]:
            break
        page += 1
    df = pd.DataFrame(rows).rename(columns={"record_date": "date", "tot_pub_debt_out_amt": "total",
                                            "debt_held_public_amt": "held_by_public",
                                            "intragov_hold_amt": "intragovernmental"})
    df["date"] = pd.to_datetime(df["date"], utc=True)
    for c in df.columns[1:]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    store("treasury", "debt_to_penny", df, "fiscale", "Debito federale USA giornaliero: totale, "
          "detenuto dal pubblico, intragovernativo (USD)")


def _yahoo_raw(ticker: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Prezzo di chiusura NON rettificato per gli split (Yahoo dà il close già rettificato)."""
    df = pd.read_csv(ROOT / "yahoo" / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', ticker)}.csv",
                     usecols=["date", "close", "available_at"])
    df["date"] = pd.to_datetime(df["date"], utc=True)
    df["available_at"] = pd.to_datetime(df["available_at"], utc=True)
    r = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}",
            {"period1": START_TS, "period2": int(time.time()), "interval": "1mo", "events": "splits"})
    splits = r.json()["chart"]["result"][0].get("events", {}).get("splits", {}).values()
    sp = pd.DataFrame(columns=["date", "ratio"]) if not splits else pd.DataFrame([{"date": pd.to_datetime(x["date"], unit="s", utc=True).normalize(),
                        "ratio": x["numerator"] / x["denominator"]} for x in splits])
    df["split_after"] = 1.0  # prodotto degli split avvenuti DOPO la data
    for _, x in sp.iterrows():
        df.loc[df["date"] < x["date"], "split_after"] *= x["ratio"]
    df["close_raw"] = df["close"] * df["split_after"]
    return df, sp


def dominance() -> None:
    """Capitalizzazione totale crypto e dominance (CoinMarketCap, giornaliera dal 2013).

    Colonne: total_mcap, btc_mcap, eth_mcap, alt_mcap (tutto tranne BTC), stable_mcap
    (DefiLlama, dal 2017), e le quote in % del totale: btc_dom, eth_dom, stable_dom,
    alt_dom (tutto tranne BTC, ETH e stablecoin).
    """
    url = "https://api.coinmarketcap.com/data-api/v3/global-metrics/quotes/historical"
    rows, t0, end = [], int(pd.Timestamp("2013-04-28", tz="UTC").timestamp()), int(time.time())
    while t0 < end:
        t1 = min(t0 + 365 * 86400, end)
        for attempt in range(6):
            d = get(url, {"format": "chart", "interval": "1d", "timeStart": t0, "timeEnd": t1}).json()
            if d.get("data"):
                break
            time.sleep(10 * (attempt + 1))  # "system is busy": riprova
        for q in d["data"]["quotes"]:
            u = q["quote"][0]
            rows.append({"ts": q["timestamp"], "total_mcap": u["totalMarketCap"],
                         "alt_mcap": u["altcoinMarketCap"], "btc_dom": q["btcDominance"],
                         "eth_dom": q["ethDominance"]})
        t0 = t1
        time.sleep(2)
    g = pd.DataFrame(rows)
    g["ts"] = pd.to_datetime(g["ts"], utc=True)
    g["date"] = g["ts"].dt.normalize()
    g = g.drop_duplicates("date", keep="last").sort_values("date")
    g["available_at"] = g["ts"] + pd.Timedelta(hours=1)  # istantanea delle 00:00 o 04:30 UTC
    # btcDominance a volte vale 0 (errore di CMC): si ricava da totale - altcoin, che coincide
    # con la dominance pubblicata nei giorni corretti
    g["btc_mcap"] = g["total_mcap"] - g["alt_mcap"]
    g["btc_dom"] = g["btc_mcap"] / g["total_mcap"] * 100
    # ethDominance su CMC esiste solo da ottobre 2020: si usa la capitalizzazione di Coin Metrics
    e = get("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics",
            {"assets": "eth", "metrics": "CapMrktCurUSD", "frequency": "1d", "page_size": 10000}).json()
    er = e["data"]
    while e.get("next_page_url"):
        e = get(e["next_page_url"]).json()
        er += e["data"]
    em = pd.DataFrame({"date": pd.to_datetime([x["time"] for x in er], utc=True).normalize(),
                       "eth_mcap": [float(x["CapMrktCurUSD"]) for x in er]})
    g = g.drop(columns="eth_dom").merge(em, on="date", how="left")
    g["eth_dom"] = g["eth_mcap"] / g["total_mcap"] * 100
    s = get("https://stablecoins.llama.fi/stablecoincharts/all").json()
    st = pd.DataFrame({"date": pd.to_datetime([int(x["date"]) for x in s], unit="s", utc=True).normalize(),
                       "stable_mcap": [x["totalCirculatingUSD"].get("peggedUSD") for x in s]})
    g = g.merge(st, on="date", how="left")
    g["stable_dom"] = g["stable_mcap"] / g["total_mcap"] * 100
    g["alt_dom"] = 100 - g["btc_dom"] - g["eth_dom"].fillna(0) - g["stable_dom"].fillna(0)
    cols = ["date", "total_mcap", "btc_mcap", "eth_mcap", "alt_mcap", "stable_mcap",
            "btc_dom", "eth_dom", "stable_dom", "alt_dom", "available_at"]
    g = g[(g["btc_dom"] > 20) & (g["btc_dom"] < 100)]  # scarta eventuali righe ancora anomale
    store("cmc_global", "dominance", g[cols], "dominance",
          "Capitalizzazione totale crypto e dominance di BTC, ETH, stablecoin e altcoin (%)")


SCE = {  # foglio -> {colonna: (nome file, descrizione)}
    "Inflation expectations": {1: ("infl_1y", "inflazione attesa a 1 anno (mediana)"),
                               2: ("infl_3y", "inflazione attesa a 3 anni (mediana)")},
    "Home price expectations": {1: ("home_price_1y", "variazione attesa dei prezzi delle case a 1 anno (mediana)")},
    "Unemployment Expectations": {1: ("unemp_higher_prob", "probabilità che la disoccupazione salga entro 1 anno (media)")},
    "Interest rate expectations": {1: ("rates_higher_prob", "probabilità di tassi sui risparmi più alti entro 1 anno (media)")},
    "Stock Prices": {1: ("stocks_higher_prob", "probabilità che le azioni USA salgano entro 1 anno (media)")},
    "Government debt": {1: ("gov_debt_growth", "crescita attesa del debito pubblico USA (mediana)")},
}


def nyfed_sce() -> None:
    """Survey of Consumer Expectations della Fed di New York (mensile, dal giugno 2013)."""
    r = get("https://www.newyorkfed.org/medialibrary/interactives/sce/sce/downloads/data/frbny-sce-data.xlsx")
    x = pd.ExcelFile(io.BytesIO(r.content))
    for sheet, cols in SCE.items():
        d = pd.read_excel(x, sheet, header=None)
        d = d[d[0].astype(str).str.fullmatch(r"\d{6}")]
        date = pd.to_datetime(d[0].astype(int).astype(str), format="%Y%m", utc=True)
        for c, (key, desc) in cols.items():
            df = pd.DataFrame({"date": date.reset_index(drop=True),
                               "value": pd.to_numeric(d[c], errors="coerce").reset_index(drop=True)})
            store("nyfed_sce", key, df, "aspettative", f"Sondaggio Fed di New York: {desc}")


def fomc() -> None:
    """Date delle riunioni programmate del FOMC (giorno del comunicato), dal 2005."""
    mon = {m[:3]: i for i, m in enumerate("January February March April May June July August "
                                           "September October November December".split(), 1)}

    def last_month(txt: str) -> int | None:  # "Jan/Feb" -> 2, "Apr/May" -> 5
        return mon.get(txt.split("/")[-1].strip()[:3])

    rows = []
    for y in range(2005, 2021):  # pagine storiche: "Jan/Feb 31-1 Meeting - 2017"
        t = get(f"https://www.federalreserve.gov/monetarypolicy/fomchistorical{y}.htm").text
        # anche "July 31-August 1  Meeting - 2012"
        for m, d1, m2, d2 in re.findall(r"([A-Z][a-z]+(?:/[A-Z][a-z]+)?) (\d+)(?:-([A-Z][a-z]+ )?(\d+))?\s+Meeting - "
                                        + str(y), t):
            mm = last_month(m2 or m)
            if mm:
                rows.append((y, mm, int(d2 or d1)))
        time.sleep(0.5)
    t = get("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm").text
    for y, block in zip(re.findall(r"(\d{4}) FOMC Meetings", t), re.split(r"\d{4} FOMC Meetings", t)[1:]):
        for m, day in re.findall(r'fomc-meeting__month[^>]*><strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<',
                                 block, flags=re.S):
            dd = re.sub(r"[^0-9-]", "", day)
            # le riunioni programmate durano due giorni ("27-28"); quelle straordinarie no
            if "-" in dd and last_month(m) and int(y) > 2020:
                rows.append((int(y), last_month(m), int(dd.split("-")[-1])))
    df = pd.DataFrame(rows, columns=["y", "m", "d"]).drop_duplicates()
    df["date"] = pd.to_datetime(dict(year=df["y"], month=df["m"], day=df["d"])).dt.tz_localize("UTC")
    df = df.drop_duplicates("date").sort_values("date")
    # comunicato alle 14:15 ET fino al 2012, alle 14:00 ET dal 2013
    et = df["date"].dt.tz_localize(None) + pd.to_timedelta(np.where(df["date"].dt.year <= 2012, 14.25, 14.0), unit="h")
    df["available_at"] = et.dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    df["value"] = 1
    df = df[df["available_at"] <= pd.Timestamp.now(tz="UTC") + pd.Timedelta(days=400)]
    store("eventi", "fomc_meetings", df[["date", "value", "available_at"]], "eventi_macro",
          "Riunioni programmate del FOMC: giorno e ora del comunicato (le date future sono note in anticipo)")


def mcap() -> None:
    """Capitalizzazioni di mercato: grandi aziende USA e oro (stima)."""
    sec = {"User-Agent": "btc-pricepredictor research"}
    for tk, cik in SEC_CIK.items():
        try:
            u = get(f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/dei/"
                    "EntityCommonStockSharesOutstanding.json", headers=sec, retries=2).json()["units"]["shares"]
        except Exception:
            print(f"  ! {tk}: azioni in circolazione non disponibili dalla SEC (più classi di azioni?)")
            continue
        sh = pd.DataFrame(u)
        sh = sh.groupby(["accn", "end", "filed"], as_index=False)["val"].sum()  # somma eventuali classi
        sh["end"] = pd.to_datetime(sh["end"], utc=True)
        # noto il giorno dopo il deposito del documento
        sh["known"] = pd.to_datetime(sh["filed"], utc=True) + pd.Timedelta(days=1)
        sh = sh.sort_values(["known", "end"]).drop_duplicates("known", keep="last")
        px, sp = _yahoo_raw(tk)
        px = px.sort_values("available_at")
        m = pd.merge_asof(px, sh[["known", "end", "val"]].rename(columns={"val": "shares"}),
                          left_on="available_at", right_on="known", direction="backward")
        m = m.dropna(subset=["shares"])
        # split avvenuti dopo la data delle azioni ma prima del giorno di mercato: azioni da rettificare
        adj = pd.Series(1.0, index=m.index)
        for _, x in sp.iterrows():
            adj[(m["end"] < x["date"]) & (m["date"] >= x["date"])] *= x["ratio"]
        m["shares"] = m["shares"] * adj
        m["value"] = m["close_raw"] * m["shares"]
        store("mcap", tk, m[["date", "value", "close_raw", "shares", "available_at"]].sort_values("date"),
              "capitalizzazione", f"Capitalizzazione di mercato {tk} (USD): azioni SEC x prezzo non rettificato")
        time.sleep(0.3)
    # Oro: prezzo del futures (USD/oncia) x stock sopra il suolo stimato (interpolato)
    g = pd.read_csv(ROOT / "yahoo" / "GC_F.csv", usecols=["date", "close", "available_at"])
    g["date"] = pd.to_datetime(g["date"], utc=True)
    g["available_at"] = pd.to_datetime(g["available_at"], utc=True)
    (d0, t0), (d1, t1) = [(pd.Timestamp(k, tz="UTC"), v) for k, v in GOLD_STOCK_T.items()]
    g["tonnes"] = t0 + (g["date"] - d0).dt.days / (d1 - d0).days * (t1 - t0)
    g["value"] = g["close"] * g["tonnes"] * 32_150.7466
    store("mcap", "gold_estimate", g[["date", "value", "tonnes", "available_at"]], "capitalizzazione",
          "Capitalizzazione stimata dell'oro (USD): prezzo x stock sopra il suolo WGC interpolato (stima)")
    # Ether (Coin Metrics), per confronto con BTC
    d = get("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics",
            {"assets": "eth", "metrics": "CapMrktCurUSD", "frequency": "1d", "page_size": 10000}).json()
    rows = d["data"]
    while d.get("next_page_url"):
        d = get(d["next_page_url"]).json()
        rows += d["data"]
    e = pd.DataFrame(rows)
    df = pd.DataFrame({"date": pd.to_datetime(e["time"], utc=True), "value": e["CapMrktCurUSD"].astype(float)})
    store("coinmetrics", "eth_CapMrktCurUSD", df, "capitalizzazione", "Capitalizzazione Ether (USD)")


def gpr() -> None:
    """Geopolitical Risk Index giornaliero (Caldara e Iacoviello, CC BY; file .xls: serve xlrd)."""
    ua = {"User-Agent": requests.utils.default_user_agent()}
    r = get("https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls", headers=ua)
    g = pd.read_excel(io.BytesIO(r.content))
    g["date"] = pd.to_datetime(g["date"], utc=True)
    cols = [c for c in ["GPRD", "GPRD_ACT", "GPRD_THREAT"] if c in g]
    # l'indice viene rivisto anche a distanza di mesi: il valore precedente va nel registro delle revisioni
    g = keep_history("altri/geopolitical_risk_daily.csv", read(ROOT / "altri/geopolitical_risk_daily.csv"),
                     g[["date"] + cols].dropna(how="all", subset=cols), ["date"])
    store("altri", "geopolitical_risk_daily", g, "geopolitica",
          "Geopolitical Risk Index giornaliero (totale, atti, minacce)")


def fdic() -> None:
    """Fallimenti bancari USA (FDIC, governo federale)."""
    ua = {"User-Agent": requests.utils.default_user_agent()}
    r = get("https://www.fdic.gov/bank-failures/download-data.csv", headers=ua)
    f = pd.read_csv(io.StringIO(r.content.decode("cp1252")))
    f.columns = [c.strip().replace("\xa0", "") for c in f.columns]
    f["date"] = pd.to_datetime(f["Closing Date"].str.strip(), format="%d-%b-%y", utc=True)
    store("altri", "fdic_bank_failures", f[["date", "Bank Name", "City", "State"]],
          "crisi_bancarie", "Fallimenti bancari USA (FDIC), un evento per riga")


def moon() -> None:
    """Placebo calcolato: fase lunare."""
    days = pd.date_range(START, pd.Timestamp.now().normalize(), freq="D", tz="UTC")
    ref = pd.Timestamp("2000-01-06 18:14", tz="UTC")  # luna nuova di riferimento
    phase = ((days - ref).total_seconds() / 86400 / 29.530588853) % 1
    store("placebo", "moon_phase", pd.DataFrame({"date": days, "value": phase.round(4)}), "placebo",
          "Fase lunare 0-1 (0 = luna nuova, 0.5 = luna piena; variabile placebo)")


def alt_data() -> None:
    """Attenzione, Lightning, macchie solari."""
    ua = {"User-Agent": requests.utils.default_user_agent()}
    # Visualizzazioni Wikipedia
    for lang, art in [("en", "Bitcoin"), ("it", "Bitcoin"), ("en", "Cryptocurrency")]:
        url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/{lang}.wikipedia/"
               f"all-access/user/{art}/daily/20150701/{pd.Timestamp.now():%Y%m%d}")
        items = get(url, headers={"User-Agent": "btc-pricepredictor-research/0.1 (research project)"}).json()["items"]
        w = pd.DataFrame({"date": pd.to_datetime([i["timestamp"][:8] for i in items], utc=True),
                          "value": [i["views"] for i in items]})
        store("altri", f"wikipedia_{lang}_{art}", w, "attenzione", f"Visualizzazioni Wikipedia {lang}: {art}")
        time.sleep(2)
    # Lightning Network (mempool.space)
    d = get("https://mempool.space/api/v1/lightning/statistics/all", headers=ua).json()
    ln = pd.DataFrame(d)
    ln["date"] = pd.to_datetime(ln["added"], unit="s", utc=True)
    store("altri", "lightning_network", ln[["date", "channel_count", "node_count", "total_capacity"]]
          if "node_count" in ln else ln[["date", "channel_count", "total_capacity"]],
          "onchain_infrastruttura", "Lightning Network: canali, nodi, capacità (sat)")
    # Placebo: macchie solari (SILSO); le fasi lunari sono in moon()
    r = get("https://www.sidc.be/SILSO/INFO/sndtotcsv.php", headers=ua)
    sn = pd.read_csv(io.StringIO(r.text), sep=";", header=None)
    sn["date"] = pd.to_datetime(dict(year=sn[0], month=sn[1], day=sn[2]), utc=True)
    sn = sn.rename(columns={4: "value"})
    store("placebo", "sunspots_daily", sn[sn["value"] >= 0][["date", "value"]], "placebo",
          "Numero giornaliero di macchie solari (variabile placebo)")


# ------------------------------------------------------------------ main
def main() -> None:
    raise SystemExit("Download aggregato legacy sospeso: usare le routine di acquisizione verificate singolarmente")
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="fred,yahoo,blockchain,coinmetrics,llama,fng,cftc,gpr,fdic,moon,alt,"
                                       "rates,treasury,mcap,dominance,sce,fomc")
    only = set(ap.parse_args().only.split(","))
    ROOT.mkdir(parents=True, exist_ok=True)
    if "fred" in only:
        print("FRED");  [safe(fred, k, *v) for k, v in FRED.items()]
    if "yahoo" in only:
        print("Yahoo"); [safe(yahoo, k, *v) for k, v in YAHOO.items()]
    if "blockchain" in only:
        print("Blockchain.com"); [safe(blockchain, k, *v) for k, v in BLOCKCHAIN_COM.items()]
    if "coinmetrics" in only:
        print("Coin Metrics"); safe(coinmetrics)
    if "llama" in only:
        print("DefiLlama"); safe(llama)
    if "fng" in only:
        print("Fear & Greed"); safe(fng)
    if "cftc" in only:
        print("CFTC"); safe(cftc)
    if "gpr" in only:
        print("Geopolitical Risk Index"); safe(gpr)
    if "fdic" in only:
        print("FDIC"); safe(fdic)
    if "moon" in only:
        print("Fasi lunari"); safe(moon)
    if "alt" in only:
        print("Dati alternativi"); safe(alt_data)
    if "rates" in only:
        print("Rendimenti esteri"); safe(rates)
    elif "ecb" in only:                    # senza il Giappone, aggiornato a parte dal processo di pubblicazione
        print("BCE e Bundesbank"); safe(ecb_bundesbank)
    if "treasury" in only:
        print("Tesoro USA"); safe(treasury)
    if "sce" in only:
        print("NY Fed SCE"); safe(nyfed_sce)
    if "fomc" in only:
        print("FOMC"); safe(fomc)
    if "dominance" in only:
        print("Dominance"); safe(dominance)
    if "mcap" in only:  # dopo yahoo: usa i prezzi già scaricati
        print("Capitalizzazioni"); safe(mcap)

    # aggiorna il catalogo (mantiene le righe delle fonti non riscaricate)
    cat_file = ROOT / "catalog.csv"
    new = pd.DataFrame(CATALOG)
    if cat_file.exists() and not new.empty:
        old = pd.read_csv(cat_file)
        old = old[~old["file"].isin(new["file"])]
        new = pd.concat([old, new])
    if not new.empty:
        new.sort_values(["source", "category", "series"]).to_csv(cat_file, index=False)
        annotate_catalog()
        print(f"\nCatalogo: {len(new)} serie -> {cat_file}")


if __name__ == "__main__":
    main()
