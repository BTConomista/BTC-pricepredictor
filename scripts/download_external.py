"""Scarica le variabili esterne (macro, cross-asset, on-chain, sentiment).

Finestra: dal 2005-01-01. L'analisi parte dal 2010, ma servono alcuni anni
"di riscaldamento" per calcolare variazioni annue (es. CPI YoY), medie mobili
lunghe e z-score già nel 2010.

Output: data/external/<fonte>/<serie>.csv e data/external/catalog.csv
(una riga per serie: fonte, categoria, descrizione, frequenza, prima e ultima data).

Uso:  python scripts/download_external.py [--only fred,yahoo,blockchain,coinmetrics,llama,fng,cftc,alt]
"""

from __future__ import annotations

import argparse
import io
import re
import time
from pathlib import Path

import pandas as pd
import requests

from external_catalog import BLOCKCHAIN_COM, COINMETRICS, FRED, YAHOO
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
    gap = dates.sort_values().diff().dt.days.median()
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
    df = df.dropna(how="all", subset=df.columns[1:]).sort_values("date")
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


def blockchain(chart: str, cat: str, desc: str) -> None:
    r = get(f"https://api.blockchain.info/charts/{chart}",
            {"timespan": "all", "format": "json", "sampled": "false"})
    df = pd.DataFrame(r.json()["values"]).rename(columns={"x": "date", "y": "value"})
    df["date"] = pd.to_datetime(df["date"], unit="s", utc=True)
    # su Blockchain.com i dati partono dal 2009: qui teniamo tutto (START è precedente)
    store("blockchain_com", chart, df, cat, desc)
    time.sleep(1)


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


def cftc() -> None:
    url = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"  # Traders in Financial Futures
    markets = {"BITCOIN - CHICAGO MERCANTILE EXCHANGE": "cot_cme_bitcoin",
               "MICRO BITCOIN - CHICAGO MERCANTILE EXCHANGE": "cot_cme_micro_bitcoin",
               "JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE": "cot_cme_jpy"}
    cols = ["report_date_as_yyyy_mm_dd", "open_interest_all",
            "asset_mgr_positions_long", "asset_mgr_positions_short",
            "lev_money_positions_long", "lev_money_positions_short",
            "dealer_positions_long_all", "dealer_positions_short_all"]
    for name, key in markets.items():
        d = get(url, {"$where": f"market_and_exchange_names='{name}'", "$limit": 50000,
                      "$select": ",".join(cols)}).json()
        df = pd.DataFrame(d)
        if df.empty:
            print(f"  ! cftc {name}: vuoto")
            continue
        df = df.rename(columns={"report_date_as_yyyy_mm_dd": "date"})
        df["date"] = pd.to_datetime(df["date"], utc=True)
        for c in df.columns[1:]:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        # i dati sono del martedì ma escono il venerdì (o dopo): vedi point_in_time.py
        df["available_at"], df["release_uncertain"] = cftc_release(df["date"])
        store("cftc", key, df, "derivati", f"COT {name}: posizioni per categoria di operatore")


def alt_data() -> None:
    """Seconda tornata: geopolitica, crisi bancarie, attenzione, Lightning, placebo."""
    ua = {"User-Agent": requests.utils.default_user_agent()}
    # Geopolitical Risk Index giornaliero (Caldara & Iacoviello)
    r = get("https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls", headers=ua)
    g = pd.read_excel(io.BytesIO(r.content))
    g["date"] = pd.to_datetime(g["date"], utc=True)
    cols = [c for c in ["GPRD", "GPRD_ACT", "GPRD_THREAT"] if c in g]
    store("altri", "geopolitical_risk_daily", g[["date"] + cols], "geopolitica",
          "Geopolitical Risk Index giornaliero (totale, atti, minacce)")
    # Fallimenti bancari USA (FDIC)
    r = get("https://www.fdic.gov/bank-failures/download-data.csv", headers=ua)
    f = pd.read_csv(io.StringIO(r.content.decode("cp1252")))
    f.columns = [c.strip().replace("\xa0", "") for c in f.columns]
    f["date"] = pd.to_datetime(f["Closing Date"].str.strip(), format="%d-%b-%y", utc=True)
    store("altri", "fdic_bank_failures", f[["date", "Bank Name", "City", "State"]],
          "crisi_bancarie", "Fallimenti bancari USA (FDIC), un evento per riga")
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
    # Placebo: macchie solari (SILSO) e fasi lunari (calcolate)
    r = get("https://www.sidc.be/SILSO/INFO/sndtotcsv.php", headers=ua)
    sn = pd.read_csv(io.StringIO(r.text), sep=";", header=None)
    sn["date"] = pd.to_datetime(dict(year=sn[0], month=sn[1], day=sn[2]), utc=True)
    sn = sn.rename(columns={4: "value"})
    store("placebo", "sunspots_daily", sn[sn["value"] >= 0][["date", "value"]], "placebo",
          "Numero giornaliero di macchie solari (variabile placebo)")
    days = pd.date_range(START, pd.Timestamp.now().normalize(), freq="D", tz="UTC")
    ref = pd.Timestamp("2000-01-06 18:14", tz="UTC")  # luna nuova di riferimento
    phase = ((days - ref).total_seconds() / 86400 / 29.530588853) % 1
    store("placebo", "moon_phase", pd.DataFrame({"date": days, "value": phase.round(4)}), "placebo",
          "Fase lunare 0-1 (0 = luna nuova, 0.5 = luna piena; variabile placebo)")


# ------------------------------------------------------------------ main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="fred,yahoo,blockchain,coinmetrics,llama,fng,cftc,alt")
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
    if "alt" in only:
        print("Dati alternativi"); safe(alt_data)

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
