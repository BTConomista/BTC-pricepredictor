"""Flussi degli ETF spot su Bitcoin e liquidazioni di un perpetuo: dati PRIVATI (data/private/, mai nel repository).

- etf     flussi netti giornalieri degli ETF spot USA, totale e per fondo (TFTC)                 dal 11/01/2024
- kraken  perpetuo PF_XBTUSD di Kraken Futures, dati orari: liquidazioni, volumi buy/sell
          aggressivi, basis, open interest, rapporto long/short dei conti e dei top trader       dal 03/2022

Perché privati: la licenza CC BY 4.0 di TFTC copre solo i suoi totali e testi; i dati per fondo, il
patrimonio e i flussi di partenza sono di SoSoValue e Farside e restano soggetti alle loro condizioni.
Per i dati di mercato di Kraken non è verificato il diritto di ripubblicazione.

Kraken è una sola piattaforma, più piccola di Binance: le sue liquidazioni indicano il MOMENTO degli
eventi, non il volume totale del mercato.

Uso:  python scripts/download_private_flows.py [--only etf,kraken]
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

import point_in_time as pit
from data_store import append_new, now_utc, private_path, read, write_private
from download_public_macro import get

ETF = "https://www.tftc.io/bitcoin-etf-flows/data.json"
KRAKEN = "https://futures.kraken.com/api/charts/v1/analytics/PF_XBTUSD/"
KRAKEN_START = pd.Timestamp("2022-03-22", tz="UTC")
HOUR = pd.Timedelta(hours=1)


# ------------------------------------------------------------------ ETF
def parse_etf(j: dict) -> pd.DataFrame:
    days = j["days"]
    df = pd.DataFrame({"date": pd.to_datetime([d["date"] for d in days], utc=True),
                       "net_flow_usd": [d.get("netFlowUsd") for d in days],
                       "vendor_net_flow_usd": [d.get("vendorNetFlowUsd") for d in days],
                       "total_net_assets_usd": [d.get("totalNetAssetsUsd") for d in days]})
    # un fondo assente dalla risposta non è uno zero: resta vuoto
    funds = pd.DataFrame([d.get("perEtfUsd") or {} for d in days]).add_prefix("flow_")
    df = pd.concat([df, funds[sorted(funds)]], axis=1).sort_values("date").reset_index(drop=True)
    if df["date"].duplicated().any() or df["net_flow_usd"].isna().all():
        raise ValueError("ETF: date doppie o flussi assenti")
    # la fonte mette uno zero nei giorni di borsa chiusa: non è una seduta con flusso nullo
    closed = df["date"].dt.tz_localize(None).dt.date.isin(pit.HOLIDAYS) & (df.iloc[:, 1:].fillna(0) == 0).all(axis=1)
    df = df[~closed].reset_index(drop=True)
    # i flussi escono la sera o la mattina dopo, senza ora certificata: prudente le 12:00 ET del giorno lavorativo dopo
    df.insert(1, "available_at", pit._et(df["date"].dt.tz_localize(None).map(pit._next_business_day), "12:00"))
    return df


def etf() -> None:
    df = parse_etf(get(ETF).json())
    rel = "etf/flussi_btc_spot_usa.csv"
    old = read(private_path(rel))
    if old is not None:   # una risposta troncata non cancella lo storico; i valori corretti dalla fonte si aggiornano
        gone = old[~old["date"].isin(df["date"])]
        df = pd.concat([df, gone]).sort_values("date").reset_index(drop=True) if len(gone) else df
    write_private(rel, df, source="tftc", category="etf_btc",
                  description="Flussi netti giornalieri degli ETF spot Bitcoin USA, totale e per fondo, e patrimonio (USD)",
                  rights="TFTC CC BY 4.0 solo sui totali; dati di partenza SoSoValue/Farside, non ripubblicabili. Data provided by SoSoValue",
                  availability_rule="giorno lavorativo successivo, 12:00 ET (ora non verificata)", revised=True,
                  pit_status="ora_non_verificata")


# ------------------------------------------------------------------ Kraken
def _pair(name: str):
    return lambda d: {name: d}


METRICS = {   # endpoint -> funzione che trasforma `data` in colonne
    "liquidation-volume": _pair("liquidations_btc"),
    "cvd": lambda d: {"taker_buy_btc": d["buy_volume"], "taker_sell_btc": d["sell_volume"]},
    "future-basis": lambda d: {"basis": d["basis"]},
    "open-interest": lambda d: {k: [x[i] for x in d] for i, k in enumerate(("oi_open", "oi_high", "oi_low", "oi_close"))},
    "long-short-info": lambda d: {"long_accounts": d["longCount"], "short_accounts": d["shortCount"]},
    "top-traders": lambda d: {"top20_long_pct": d["top20Percent"]["longPercent"], "top20_oi_btc": d["top20Percent"]["openInterest"]},
}


def parse_kraken(result: dict, columns) -> pd.DataFrame:
    """Una pagina dell'API; vuota se la metrica in quel periodo non esisteva ancora."""
    ts = result.get("timestamp") or []
    if not ts:
        return pd.DataFrame(columns=["date"])
    df = pd.DataFrame({k: pd.to_numeric(pd.Series(v), errors="coerce") for k, v in columns(result["data"]).items()})
    if len(df) != len(ts):
        raise ValueError("Kraken: lunghezze diverse tra timestamp e dati")
    df.insert(0, "date", pd.to_datetime(ts, unit="s", utc=True))
    return df


def kraken_metric(metric: str, start: pd.Timestamp) -> pd.DataFrame:
    parts, t, end = [], start, now_utc().floor("h")
    while t < end:
        j = get(KRAKEN + metric, {"since": int(t.timestamp()), "interval": 3600}).json()
        if j.get("errors"):
            raise ValueError(f"Kraken {metric}: {j['errors']}")
        page = parse_kraken(j["result"], METRICS[metric])
        if page.empty:             # periodo senza dati: avanti di una finestra (2.000 ore)
            t += 2000 * HOUR
            continue
        parts.append(page)
        if not j["result"].get("more") or page["date"].max() < t:
            break
        t = page["date"].max() + HOUR
    if not parts:
        return pd.DataFrame(columns=["date"]).astype({"date": "datetime64[ns, UTC]"})
    df = pd.concat(parts).drop_duplicates("date", keep="last")
    return df[df["date"] < end]    # solo ore chiuse


def kraken() -> None:
    rel = "kraken/futures_pf_xbtusd_1h.csv"
    old = read(private_path(rel))
    start = old["date"].max() - pd.Timedelta(days=3) if old is not None else KRAKEN_START
    with ThreadPoolExecutor(max_workers=3) as pool:
        parts = list(pool.map(lambda m: kraken_metric(m, start), METRICS))
    df = parts[0].set_index("date")
    for p in parts[1:]:
        df = df.join(p.set_index("date"), how="outer")
    df = df.sort_index().rename_axis("date").reset_index()
    df.insert(1, "available_at", df["date"] + HOUR)
    out, added = append_new(old, df)
    write_private(rel, out, source="kraken", category="derivati_crypto",
                  description="Perpetuo PF_XBTUSD di Kraken Futures, orario: liquidazioni, volumi aggressivi, basis, open interest, "
                              "conti long/short e top trader (BTC). Una sola piattaforma: vale il momento, non il volume di mercato",
                  rights="API pubblica Kraken Futures; uso privato, ripubblicazione non verificata",
                  availability_rule="fine dell'ora")
    print(f"    +{added} ore")


TASKS = {"etf": etf, "kraken": kraken}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(TASKS))
    failed = []
    for name in ap.parse_args().only.split(","):
        print(name)
        try:
            TASKS[name]()
        except Exception as e:   # una fonte che fallisce non ferma l'altra
            failed.append(name)
            print(f"  ! errore {name}: {type(e).__name__}: {e}")
    if failed:
        raise SystemExit(f"falliti: {failed}")


if __name__ == "__main__":
    main()
