"""Esplorazione DESCRITTIVA delle correlazioni tra BTC e tutte le variabili esterne.

NON è un backtest e non stima un modello: serve solo a capire dove guardare.

Regole:
- holdout: gli ultimi 12 mesi (dopo HOLDOUT_START) non vengono mai letti;
- ogni valore è preso "as-of" all'istante di decisione con point_in_time.asof(),
  quindi solo dati già pubblicati in quel momento;
- le serie riviste (CPI, M2, PIL, ...) sono sbloccate SOLO qui e solo per esplorazione:
  i valori di oggi non sono quelli noti all'epoca. I risultati su quelle serie vanno
  presi come indicazione, non come prova.

Output in analysis/: correlazioni_settimanali.csv, macro_yoy.csv, pil_yoy.csv,
capitalizzazioni.csv e il riepilogo correlazioni.md.

Uso:  python scripts/explore_correlations.py
"""

from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from point_in_time import ROOT as EXT, as_known_at, asof, load_pit

warnings.filterwarnings("ignore", category=RuntimeWarning)
REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "analysis"
TODAY = pd.Timestamp.now(tz="UTC").normalize()
HOLDOUT_START = pd.Timestamp("2025-12-08", tz="UTC")  # da qui in poi: dati intoccabili
ALL = {"ok", "serve_vintage", "rivista_senza_vintage", "rischio_hindsight"}
PERIODS = {"2011-13": ("2011-01-01", "2013-12-31"), "2014-19": ("2014-01-01", "2019-12-31"),
           "2020-23": ("2020-01-01", "2023-12-31"), "2024-holdout": ("2024-01-01", None)}
# categorie in cui la variazione corretta è la differenza (punti percentuali), non il log
DIFF_CATS = {"tassi", "tassi_esteri", "credito", "politica_monetaria", "inflazione"}
# serie che SONO bitcoin (o quasi): escluse dalla classifica generale
SELF = {"etf_btc", "mercato", "capitalizzazione"}
SELF_FILES = {"yahoo/BTC_F.csv", "yahoo/MSTR.csv", "cftc/cot_cme_bitcoin.csv",
              "cftc/cot_cme_micro_bitcoin.csv",
              # contengono il prezzo di BTC nella formula (valori in USD o rapporti sul prezzo)
              "coinmetrics/CapMVRVCur.csv", "blockchain_com/miners-revenue.csv",
              "blockchain_com/transaction-fees-usd.csv", "blockchain_com/fees-usd-per-transaction.csv",
              "blockchain_com/cost-per-transaction.csv", "blockchain_com/estimated-transaction-volume-usd.csv"}
# mondo crypto (altre crypto, miner, azioni crypto, on-chain, sentiment crypto): correlati per costruzione
CRYPTO_CATS = {"crypto", "mining", "hardware_mining", "crypto_equity", "stablecoin", "sentiment",
               "onchain_attivita", "onchain_mining", "onchain_supply", "onchain_exchange",
               "onchain_infrastruttura", "onchain_holder", "onchain_valutazione", "derivati", "placebo"}


# ------------------------------------------------------------------ BTC
def btc_close() -> pd.DataFrame:
    """Close giornaliero CoinMarketCap (dal 2010), noto alla fine della giornata UTC."""
    b = pd.read_csv(REPO / "data" / "btc" / "coinmarketcap_btcusd_1d.csv")
    b["date"] = pd.to_datetime(b["open_time"], utc=True)
    b["available_at"] = b["date"] + pd.Timedelta(days=1)
    b = b[["date", "available_at", "close", "market_cap"]].sort_values("available_at")
    b.attrs.update(pit_file="btc/coinmarketcap", pit_status="ok")
    return b


def snapshot(times: pd.DatetimeIndex, cat: pd.DataFrame, freqs: set[str]) -> tuple[pd.DataFrame, dict]:
    """Valore as-of di ogni serie a ogni istante. Restituisce livelli e metadati."""
    cols, meta = {}, {}
    for _, r in cat[cat["frequency"].isin(freqs)].iterrows():
        f = r["file"]
        try:
            df = load_pit(f, allow=ALL)
        except Exception as e:  # file mancante o illeggibile
            print(f"  ! {f}: {e}")
            continue
        if f.startswith("cftc/"):
            if "lev_money_positions_long" in df:   # hedge fund (TFF)
                net = df["lev_money_positions_long"] - df["lev_money_positions_short"]
                label = "hedge fund netti / OI"
            else:                                   # managed money (materie prime)
                net = df["m_money_positions_long_all"] - df["m_money_positions_short_all"]
                label = "managed money netti / OI"
            df["value"] = net / df["open_interest_all"]
            desc = f"{r['description'].split(':')[0]} - {label}"
            kind = "diff"
        else:
            col = "close" if "close" in df else ("total" if "total" in df else "value")
            if col not in df:
                continue
            df["value"] = df[col]
            desc = r["description"]
            kind = "diff" if r["category"] in DIFF_CATS else "log"
        x = asof(df, times, ["value"], allow=ALL)["value"]
        if kind == "log" and (x.dropna() <= 0).any():
            kind = "diff"
        cols[f] = x.values
        meta[f] = {"category": r["category"], "description": desc, "kind": kind,
                   "pit_status": r["pit_status"], "frequency": r["frequency"]}
    return pd.DataFrame(cols, index=times), meta


def changes(levels: pd.DataFrame, meta: dict, periods: int = 1) -> pd.DataFrame:
    out = {}
    for c in levels:
        x = levels[c]
        out[c] = np.log(x).diff(periods) if meta[c]["kind"] == "log" else x.diff(periods)
    ch = pd.DataFrame(out, index=levels.index)
    return ch.where(ch != 0)  # nessuna variazione = dato non aggiornato (festivi, serie ferme)


def corr_by_period(y: pd.Series, X: pd.DataFrame, min_n: int = 52) -> pd.DataFrame:
    rows = {}
    for p, (a, b) in PERIODS.items():
        m = (y.index >= pd.Timestamp(a, tz="UTC")) & (y.index <= (pd.Timestamp(b, tz="UTC") if b else HOLDOUT_START))
        yy, XX = y[m], X[m]
        n = XX.notna().mul(yy.notna(), axis=0).sum()
        r = XX.corrwith(yy)
        rows[f"r_{p}"] = r.where(n >= min_n)
        rows[f"n_{p}"] = n
    return pd.DataFrame(rows)


def null_band(y: pd.Series, X: pd.DataFrame, n_perm: int = 500, seed: int = 0) -> float:
    """Soglia |r| oltre la quale meno del 5% delle permutazioni produce ANCHE UNA SOLA
    correlazione così alta tra tutte le serie (corregge i test multipli)."""
    rng = np.random.default_rng(seed)
    ok = y.notna()
    Z = X[ok].sub(X[ok].mean()).div(X[ok].std())
    yv = y[ok].values
    mx = []
    for _ in range(n_perm):
        yp = pd.Series(rng.permutation(yv), index=Z.index)
        mx.append(Z.corrwith(yp).abs().max())
    return float(np.quantile(mx, 0.95))


def rolling_stats(y: pd.Series, X: pd.DataFrame, files: list[str], w: int = 52) -> pd.DataFrame:
    rows = {}
    for f in files:
        rc = X[f].rolling(w, min_periods=40).corr(y).dropna()
        rc = rc[rc.index >= pd.Timestamp("2014-01-01", tz="UTC")]
        if rc.empty:
            continue
        rows[f] = {"roll52_mediana": rc.median(), "roll52_min": rc.min(), "roll52_max": rc.max(),
                   "roll52_quota_positiva": (rc > 0).mean(), "roll52_ultima": rc.iloc[-1]}
    return pd.DataFrame(rows).T


# ------------------------------------------------------------------ analisi
def weekly(cat: pd.DataFrame, btc: pd.DataFrame) -> tuple[pd.DataFrame, float, float, pd.Series, pd.DataFrame]:
    times = pd.date_range(pd.Timestamp("2010-08-07", tz="UTC"), HOLDOUT_START, freq="W-SAT")  # sabato 00:00 UTC
    lv, meta = snapshot(times, cat, {"giornaliera", "settimanale"})
    ch = changes(lv, meta)
    y = np.log(asof(btc, times, ["close"])["close"]).diff()
    res = corr_by_period(y, ch)
    # correlazione con il rendimento BTC della settimana DOPO (anticipo, solo esplorativo)
    lead = corr_by_period(y.shift(-1), ch)
    res["r_anticipo_2014-holdout"] = ch[ch.index >= pd.Timestamp("2014-01-01", tz="UTC")].corrwith(
        y.shift(-1)[y.index >= pd.Timestamp("2014-01-01", tz="UTC")])
    res["r_2014-holdout"] = ch[ch.index >= pd.Timestamp("2014-01-01", tz="UTC")].corrwith(
        y[y.index >= pd.Timestamp("2014-01-01", tz="UTC")])
    res["n_2014-holdout"] = ch[ch.index >= pd.Timestamp("2014-01-01", tz="UTC")].notna().sum()
    for k in ("category", "description", "kind", "pit_status"):
        res[k] = pd.Series({f: m[k] for f, m in meta.items()})
    res["legata_a_btc"] = res["category"].isin(SELF) | res.index.isin(SELF_FILES)
    m14 = ch.index >= pd.Timestamp("2014-01-01", tz="UTC")
    pool = ch.loc[m14, res.index[(~res["legata_a_btc"]) & (res["n_2014-holdout"] >= 150)]]
    band = null_band(y[m14], pool)
    band_lead = null_band(y.shift(-1)[m14], pool, seed=1)
    roll = rolling_stats(y, ch, list(res.index[res["n_2014-holdout"] >= 150]))
    res = res.join(roll)
    return res, band, band_lead, y, ch


def monthly_macro(btc: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """YoY di BTC contro YoY di M2, CPI, ecc. con ritardi da 0 a 12 mesi (istante: fine mese)."""
    times = pd.date_range(pd.Timestamp("2010-08-01", tz="UTC"), HOLDOUT_START, freq="MS")
    btc_m = asof(btc, times, ["close"])["close"]
    series = {
        "M2 USA (M2SL)": ("fred/M2SL.csv", "log"),
        "Base monetaria USA (BOGMBASE)": ("fred/BOGMBASE.csv", "log"),
        "Bilancio Fed (WALCL)": ("fred/WALCL.csv", "log"),
        "CPI (CPIAUCSL)": ("fred/CPIAUCSL.csv", "log"),
        "CPI core (CPILFESL)": ("fred/CPILFESL.csv", "log"),
        "PCE core (PCEPILFE)": ("fred/PCEPILFE.csv", "log"),
        "Disoccupazione (UNRATE, punti)": ("fred/UNRATE.csv", "diff"),
        "Payrolls (PAYEMS)": ("fred/PAYEMS.csv", "log"),
        "Treasury 10y (DGS10, punti)": ("fred/DGS10.csv", "diff"),
        "Tasso reale 10y (DFII10, punti)": ("fred/DFII10.csv", "diff"),
        "Fed funds (DFF, punti)": ("fred/DFF.csv", "diff"),
        "Dollaro DXY": ("yahoo/DX-Y.NYB.csv", "log"),
        "Oro (GC=F)": ("yahoo/GC_F.csv", "log"),
        "Nasdaq 100": ("yahoo/_NDX.csv", "log"),
        "S&P 500": ("yahoo/_GSPC.csv", "log"),
        "Debito federale (Debt to the Penny)": ("treasury/debt_to_penny.csv", "log"),
    }
    lv = {}
    for name, (f, kind) in series.items():
        df = load_pit(f, allow=ALL)
        col = "close" if "close" in df else ("total" if "total" in df else "value")
        lv[name] = (asof(df, times, [col], allow=ALL)[col], kind)
    # liquidità netta Fed: bilancio - conto del Tesoro (TGA) - reverse repo, in miliardi
    w = asof(load_pit("fred/WALCL.csv"), times, ["value"])["value"]
    t = asof(load_pit("fred/WTREGEN.csv"), times, ["value"])["value"]
    rr = asof(load_pit("fred/RRPONTSYD.csv"), times, ["value"])["value"]
    lv["Liquidità netta Fed (WALCL - TGA - RRP)"] = (w / 1000 - t / 1000 - rr.fillna(0), "log")
    by = np.log(btc_m).diff(12)
    yoy = {name: (np.log(x).diff(12) if kind == "log" else x.diff(12)) for name, (x, kind) in lv.items()}
    # stesse serie con i valori NOTI ALL'EPOCA (vintage ALFRED): variazione annua calcolata
    # con il dato più recente pubblicato e quello di 12 mesi prima, nella versione di allora
    for sid, name, kind in [("M2SL", "M2 USA", "log"), ("CPIAUCSL", "CPI", "log"), ("CPILFESL", "CPI core", "log"),
                            ("PAYEMS", "Payrolls", "log"), ("UNRATE", "Disoccupazione (punti)", "diff"),
                            ("PCEPI", "PCE", "log"), ("PCEPILFE", "PCE core", "log"),
                            ("INDPRO", "Produzione industriale", "log"), ("RSAFS", "Vendite al dettaglio", "log")]:
        k = as_known_at(f"alfred/{sid}_vintages.csv", times)
        x0, x12 = k["value_lag0"].astype(float), k["value_lag12"].astype(float)
        yoy[f"{name} - versioni dell'epoca (ALFRED)"] = np.log(x0 / x12) if kind == "log" else x0 - x12
    rows, ann = [], []
    for name, xy in yoy.items():
        r = {"serie": name, "n_mesi": int((xy.notna() & by.notna()).sum())}
        for k in range(0, 13, 3):
            r[f"r_lag{k}"] = by.corr(xy.shift(k))
        rows.append(r)
        # rendimenti annui NON sovrapposti (solo fine anno): pochi punti ma indipendenti
        dec = xy.index.month == 12
        ann.append({"serie": name, "r_annuale": by[dec].corr(xy[dec]), "n_anni": int((by[dec].notna() & xy[dec].notna()).sum())})
    return pd.DataFrame(rows).merge(pd.DataFrame(ann), on="serie"), pd.DataFrame(lv and {k: v[0] for k, v in lv.items()})


def gdp(btc: pd.DataFrame) -> pd.DataFrame:
    times = pd.date_range(pd.Timestamp("2010-10-01", tz="UTC"), HOLDOUT_START, freq="QS")
    by = np.log(asof(btc, times, ["close"])["close"]).diff(4)
    out = []
    for f, name in [("fred/GDPC1.csv", "USA (reale)"), ("fred/GDP.csv", "USA (nominale)"),
                    ("fred/CLVMNACSCAB1GQEA19.csv", "Area euro (reale)"),
                    ("fred/CLVMNACSCAB1GQDE.csv", "Germania (reale)"),
                    ("fred/JPNRGDPEXP.csv", "Giappone (reale)"),
                    ("fred/NGDPRSAXDCGBQ.csv", "Regno Unito (reale)"),
                    ("fred/CHNGDPNQDSMEI.csv", "Cina (nominale, fino al 2023)")]:
        x = asof(load_pit(f, allow=ALL), times, ["value"], allow=ALL)["value"]
        xy = np.log(x).diff(4)
        r = {"paese": name, "n_trimestri": int((xy.notna() & by.notna()).sum())}
        for k in (0, 1, 2, 4):
            r[f"r_lag{k}q"] = by.corr(xy.shift(k))
        excl = (times < pd.Timestamp("2020-01-01", tz="UTC")) | (times > pd.Timestamp("2021-12-31", tz="UTC"))
        r["r_senza_2020-21"] = by[excl].corr(xy[excl])
        out.append(r)
    return pd.DataFrame(out)


def market_caps(btc: pd.DataFrame) -> pd.DataFrame:
    """Capitalizzazioni all'inizio dell'holdout e oggi, in miliardi di USD."""
    when = {"inizio_holdout": HOLDOUT_START, "oggi": TODAY}
    rows = {"Bitcoin": ("btc", None)}
    items = [("Oro (stima)", "mcap/gold_estimate.csv", "value"),
             ("Ether", "coinmetrics/eth_CapMrktCurUSD.csv", "value"),
             ("Azioni USA società non finanziarie (Z.1)", "fred/NCBEILQ027S.csv", "value"),
             ("Debito federale USA", "treasury/debt_to_penny.csv", "total"),
             ("M2 USA", "fred/M2SL.csv", "value"),
             ("Stablecoin totali", "defillama/stablecoins_total.csv", "value")]
    items += [(t, f"mcap/{t}.csv", "value") for t in
              ["AAPL", "MSFT", "NVDA", "AMZN", "AVGO", "TSLA", "ORCL", "NFLX", "AMD"]]
    out = []
    for k, t in when.items():
        bt = asof(btc, [t], ["market_cap"])["market_cap"].iloc[0]
        rec = {"istante": k, "Bitcoin": bt / 1e9}
        for name, f, col in items:
            try:
                df = load_pit(f, allow=ALL)
            except Exception:
                continue
            v = asof(df, [t], [col], allow=ALL)[col].iloc[0]
            scale = {"fred/NCBEILQ027S.csv": 1e6, "fred/M2SL.csv": 1e9}.get(f, 1)  # milioni / miliardi
            rec[name] = v * scale / 1e9
        out.append(rec)
    return pd.DataFrame(out).set_index("istante").T


# ------------------------------------------------------------------ report
def fmt(x, d=2):
    return "" if pd.isna(x) else f"{x:+.{d}f}"


def report(res, band, band_lead, macro, pil, caps) -> str:
    L = []
    nb = 1.96 / np.sqrt(res["n_2014-holdout"].median())
    L += ["# Correlazioni BTC: esplorazione descrittiva", "",
          f"Generato da `scripts/explore_correlations.py` il {TODAY:%d/%m/%Y}. **Non è un backtest.**", "",
          f"- Dati fino al {HOLDOUT_START:%d/%m/%Y}: gli ultimi 12 mesi (holdout) non sono stati letti.",
          "- Rendimenti settimanali, fotografia ogni sabato alle 00:00 UTC con i soli dati già pubblicati.",
          "  - Prezzi, indici, cambi: variazione logaritmica. Tassi e spread: variazione in punti.",
          "  - COT: variazione della posizione netta di hedge fund / managed money in % dell'open interest.",
          "- Le serie riviste (CPI, M2, PIL, ...) sono usate qui con i valori di oggi: indicazione, non prova.",
          f"- **Soglia di rumore** su ~{int(res['n_2014-holdout'].median())} settimane: |r| > {nb:.2f} per una "
          f"singola serie; **|r| > {band:.2f}** considerando che ne testiamo {int((~res['legata_a_btc']).sum())} insieme "
          "(permutazioni). Sotto questa soglia, una correlazione può essere fortuna.",
          ""]
    ext = res[~res["legata_a_btc"] & (res["n_2014-holdout"] >= 150)].copy()
    ext = ext.sort_values("r_2014-holdout", key=abs, ascending=False)
    cols = ["r_2011-13", "r_2014-19", "r_2020-23", "r_2024-holdout", "r_2014-holdout", "roll52_quota_positiva"]

    def table(df, n):
        T = ["| Serie | 2011-13 | 2014-19 | 2020-23 | 2024-hold | 2014-hold | roll 52s > 0 |",
             "|---|---|---|---|---|---|---|"]
        for f, r in df.head(n).iterrows():
            T.append(f"| {r['description'][:60]} | " + " | ".join(fmt(r[c]) for c in cols[:-1]) +
                     f" | {'' if pd.isna(r['roll52_quota_positiva']) else f'{r[cols[-1]]:.0%}'} |")
        return T

    trad = ext[~ext["category"].isin(CRYPTO_CATS)]
    L += ["## 1. Fuori dal mondo crypto: le 30 variabili più correlate con BTC nella stessa settimana", "",
          "Macro, tassi, azioni, materie prime, valute, posizionamento COT. Escluse le serie che sono BTC "
          "stesso o lo contengono nella formula, le altre crypto, i miner e i dati on-chain (sezione 1b).", "",
          "`roll 52s > 0`: quota di finestre mobili di 52 settimane con correlazione positiva (stabilità del segno).", ""]
    L += table(trad, 30)
    L += ["", f"Sopra la soglia multipla ({band:.2f}) nel periodo 2014-holdout: "
          f"**{int((trad['r_2014-holdout'].abs() > band).sum())}** serie su {len(trad)}.", ""]
    L += ["## 1b. Mondo crypto (altre crypto, miner, azioni crypto, on-chain)", ""]
    L += table(ext[ext["category"].isin(CRYPTO_CATS)], 15)
    L += [""]
    # cambiamento di regime
    ch = trad.dropna(subset=["r_2014-19", "r_2020-23"]).copy()
    ch["delta"] = ch["r_2020-23"] - ch["r_2014-19"]
    L += ["## 2. Cambi di regime: chi è diventato correlato dopo il 2020", "",
          "| Serie | 2014-19 | 2020-23 | 2024-hold |", "|---|---|---|---|"]
    for f, r in ch.sort_values("delta", ascending=False).head(12).iterrows():
        L.append(f"| {r['description'][:60]} | {fmt(r['r_2014-19'])} | {fmt(r['r_2020-23'])} | {fmt(r['r_2024-holdout'])} |")
    # gruppi richiesti
    pick = {"Nasdaq 100": "yahoo/_NDX.csv", "S&P 500": "yahoo/_GSPC.csv", "Oro (futures)": "yahoo/GC_F.csv",
            "Argento": "yahoo/SI_F.csv", "Dollaro DXY": "yahoo/DX-Y.NYB.csv", "Treasury 10y": "fred/DGS10.csv",
            "Tasso reale 10y": "fred/DFII10.csv", "Breakeven 10y": "fred/T10YIE.csv",
            "Bund 10y": "bundesbank/bund_10y.csv", "JGB 10y": "mof_japan/jgb_10Y.csv",
            "Yen (USD/JPY)": "yahoo/JPY_X.csv", "Petrolio WTI": "yahoo/CL_F.csv", "Rame": "yahoo/HG_F.csv",
            "VIX": "yahoo/_VIX.csv", "High yield (HYG)": "yahoo/HYG.csv", "Nvidia": "yahoo/NVDA.csv",
            "Apple": "yahoo/AAPL.csv", "Microsoft": "yahoo/MSFT.csv", "Semiconduttori (SOX)": "yahoo/_SOX.csv",
            "Ether": "yahoo/ETH-USD.csv", "Bilancio Fed": "fred/WALCL.csv", "Reverse repo": "fred/RRPONTSYD.csv",
            "Stablecoin totali": "defillama/stablecoins_total.csv", "Debito USA (giornaliero)": "treasury/debt_to_penny.csv",
            "Hedge fund su S&P (COT)": "cftc/cot_sp500_emini.csv", "Managed money sull'oro (COT)": "cftc/cot_gold.csv",
            "Macchie solari (placebo)": "placebo/sunspots_daily.csv", "Fase lunare (placebo)": "placebo/moon_phase.csv"}
    L += ["", "## 3. Gli asset che hai chiesto, uno per uno (settimanale)", "",
          "| Asset | 2011-13 | 2014-19 | 2020-23 | 2024-hold | roll 52s: mediana | min | max | settimana dopo |",
          "|---|---|---|---|---|---|---|---|---|"]
    for name, f in pick.items():
        if f not in res.index:
            continue
        r = res.loc[f]
        L.append(f"| {name} | {fmt(r['r_2011-13'])} | {fmt(r['r_2014-19'])} | {fmt(r['r_2020-23'])} | "
                 f"{fmt(r['r_2024-holdout'])} | {fmt(r['roll52_mediana'])} | {fmt(r['roll52_min'])} | "
                 f"{fmt(r['roll52_max'])} | {fmt(r['r_anticipo_2014-holdout'])} |")
    L += ["", "`settimana dopo`: correlazione tra la variazione della serie e il rendimento BTC della settimana "
          f"successiva. Soglia multipla per questa colonna: {band_lead:.2f}.", ""]
    lead = ext[ext["category"] != "placebo"].sort_values("r_anticipo_2014-holdout", key=abs, ascending=False)
    L += ["## 4. Anticipo: chi si muove una settimana prima di BTC", "",
          f"Le 10 più alte in valore assoluto (soglia multipla {band_lead:.2f}):", ""]
    for f, r in lead.head(10).iterrows():
        flag = " **sopra soglia**" if abs(r["r_anticipo_2014-holdout"]) > band_lead else ""
        L.append(f"- {r['description'][:70]}: {fmt(r['r_anticipo_2014-holdout'])}{flag}")
    L += ["", "## 5. Macro mensile: variazione annua di BTC contro variazione annua della macro", "",
          "Ritardo k = la macro di k mesi prima. Le finestre di 12 mesi si sovrappongono: ~180 mesi valgono "
          "~15 osservazioni indipendenti, quindi anche r = 0,5 può essere caso. La colonna `annuale` usa "
          "solo i dati di dicembre (indipendenti, ma pochissimi).", "",
          "| Serie | lag 0 | lag 3 | lag 6 | lag 9 | lag 12 | annuale (n) |", "|---|---|---|---|---|---|---|"]
    for _, r in macro.iterrows():
        L.append(f"| {r['serie']} | " + " | ".join(fmt(r[f'r_lag{k}']) for k in range(0, 13, 3)) +
                 f" | {fmt(r['r_annuale'])} ({r['n_anni']}) |")
    L += ["", "## 6. PIL: variazione annua di BTC contro variazione annua del PIL (trimestrale)", "",
          "| Paese | lag 0 | lag 1 trim | lag 2 trim | lag 4 trim | senza 2020-21 | n |", "|---|---|---|---|---|---|---|"]
    for _, r in pil.iterrows():
        L.append(f"| {r['paese']} | {fmt(r['r_lag0q'])} | {fmt(r['r_lag1q'])} | {fmt(r['r_lag2q'])} | "
                 f"{fmt(r['r_lag4q'])} | {fmt(r['r_senza_2020-21'])} | {r['n_trimestri']} |")
    L += ["", "## 7. Capitalizzazioni (miliardi di USD)", "",
          "| Asset | inizio holdout | oggi |", "|---|---|---|"]
    for name, r in caps.sort_values("oggi", ascending=False).iterrows():
        L.append(f"| {name} | {r['inizio_holdout']:,.0f} | {r['oggi']:,.0f} |")
    L += ["", "Le capitalizzazioni di oggi sono mostrate solo come contesto: non entrano in nessuna correlazione.", ""]
    return "\n".join(L) + "\n"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    cat = pd.read_csv(EXT / "catalog.csv")
    btc = btc_close()
    print(f"Holdout dal {HOLDOUT_START:%Y-%m-%d}: escluso")
    res, band, band_lead, y, ch = weekly(cat, btc)
    macro, _ = monthly_macro(btc)
    pil = gdp(btc)
    caps = market_caps(btc)
    res.round(4).to_csv(OUT / "correlazioni_settimanali.csv", index_label="file")
    macro.round(4).to_csv(OUT / "macro_yoy.csv", index=False)
    pil.round(4).to_csv(OUT / "pil_yoy.csv", index=False)
    caps.round(1).to_csv(OUT / "capitalizzazioni.csv", index_label="asset")
    # rendimenti settimanali per eventuali grafici
    roll = {f: ch[f].rolling(52, min_periods=40).corr(y) for f in
            ["yahoo/_NDX.csv", "yahoo/GC_F.csv", "yahoo/DX-Y.NYB.csv", "fred/DGS10.csv"] if f in ch}
    pd.DataFrame(roll).dropna(how="all").round(4).to_csv(OUT / "rolling52_principali.csv", index_label="date")
    (OUT / "correlazioni.md").write_text(report(res, band, band_lead, macro, pil, caps))
    print(f"soglia rumore multipla: {band:.3f} (stessa settimana), {band_lead:.3f} (settimana dopo)")
    print(f"-> {OUT}")


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[0]))
    from forecast_integrity import block_legacy
    block_legacy("explore_correlations.py")
    main()
