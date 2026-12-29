"""Backtest V9: notizie, sentiment e politica, giorno per giorno. Ogni serie vale solo da quando si poteva leggere.

    python scripts/v9/notizie.py --grezzi CARTELLA                              # dai file scaricati alle serie giornaliere, nell'archivio privato

Fonti: titoli di tre archivi di notizie sulle cripto (Yahoo Finance, CoinDesk/CryptoCompare, titoli raccolti da Google News), letti da un modello linguistico finanziario; Augmento (di che cosa si parla di Bitcoin su Twitter, Reddit e Bitcointalk);
i post di Trump su Truth Social; l'incertezza sui dazi (Caldara e altri); il tono dei giornali di economia (Fed di San Francisco); il Fear & Greed delle azioni (CNN); il sondaggio AAII; i rapporti put/call di Chicago.
I testi e le serie grezze restano fuori dal repository: si pubblicano solo i risultati delle prove.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import html
import json
import re
from datetime import datetime
from pathlib import Path

import giorni as G
import numpy as np
import pandas as pd

import esterni as X

B, G1, ORA = G.B, pd.Timedelta(days=1), pd.Timedelta(hours=1)
CARTELLA = "notizie"
TEMI = {"ETF": r"\betfs?\b", "regole e processi": r"\bsec\b|regulat|lawsuit|\bsue[sd]?\b|crackdown|\bban(s|ned)?\b|court|congress|senate", "Fed e inflazione": r"\bfed\b|fomc|powell|rate (cut|hike)|interest rate|inflation|\bcpi\b",
        "Trump e dazi": r"trump|tariff|trade war", "furti e truffe": r"hack|exploit|stolen|breach|scam|fraud|ponzi|phishing", "miner e halving": r"halving|\bminers?\b|mining|hash ?rate",
        "grandi investitori": r"institution|blackrock|fidelity|microstrategy|saylor|grayscale|hedge fund|wall street", "balene": r"whale", "crollo": r"liquidat|crash|plunge|tumbl|slump|sell-?off|bloodbath|\bdump|\bfalls?\b|\bdrops?\b|sinks?",
        "record e rialzi": r"all-time high|\bath\b|record high|surge|soar|\brall(y|ies)\b|\bjumps?\b|bull", "previsioni": r"predict|forecast|price target|could (hit|reach)|analyst", "paura": r"bubble|\bfear|panic|capitulat|\bbear", "stablecoin": r"tether|usdt|usdc|stablecoin",
        "Cina": r"china|hong kong", "guerra": r"\bwar\b|ukraine|russia|israel|\biran\b"}
BUONE = r"surge|soar|rall(y|ies)|jump|gain|record|high|bull|approv|adopt|launch|win|growth|recover|rebound|optimis|boost|partner|upgrade|inflow|breakout"
CATTIVE = r"crash|plunge|tumbl|slump|sell-?off|drop|fall|loss|bear|hack|scam|fraud|ban\b|lawsuit|fear|panic|warn|risk|outflow|liquidat|bankrupt|collapse|investigat|charge|crackdown"
POST = {"tutti": None, "dazi": r"tariff", "cripto": r"bitcoin|crypto", "Fed": r"powell|federal reserve|interest rate|\brates?\b", "Cina": r"\bchina\b|chinese", "borsa ed economia": r"stock market|wall street|economy|jobs|inflation"}
SOCIAL = {"rialzisti meno ribassisti": (("Bullish",), ("Bearish",)), "ottimisti meno pessimisti": (("Optimistic", "Hopeful"), ("Pessimistic/Doubtful", "Mistrustful")), "entusiasti meno spaventati": (("Euphoric/Excited", "Happy"), ("Fearful/Concerned", "Panicking", "Sad")),
          "buone notizie meno cattive": (("Positive", "Good_news"), ("Negative", "Bad_news")), "comprare meno vendere": (("Buying", "Hodling"), ("Selling", "Going_short"))}
TEMI_SOCIAL = ("Buying", "Selling", "Hodling", "FOMO", "FOMO_theme", "FUD_theme", "Bottom", "Dip", "Correction", "Recovery", "Whales", "Institutional_money", "ETF", "Regulation/Politics", "Ban", "Hacks", "Leverage", "Going_short", "Long_term_investing",
               "Short_term_trading", "Market_manipulation", "Prediction", "Price", "Adoption", "Mining", "Scam/Fraud", "Rumor", "Warning", "Risk", "Bubble", "Stablecoin", "Technical_analysis")


def giorno(t: pd.Series) -> pd.Series:
    """Il giorno finisce alle 23:00 UTC: alle 00:00 si usa solo quello che è uscito almeno un'ora prima."""
    return (t + ORA).dt.floor("D")


def scrivi(d: pd.DataFrame, disponibile: pd.Timedelta, out: Path, nome: str) -> None:
    d = d.sort_index()
    d.index = pd.DatetimeIndex(d.index).tz_convert("UTC") if d.index.tz is not None else pd.DatetimeIndex(d.index).tz_localize("UTC")
    d = d[d.index < B.FINE + 400 * G1].rename_axis("date").reset_index()
    d.insert(1, "available_at", (d["date"] + disponibile).dt.strftime("%Y-%m-%dT%H:%M:%SZ"))
    d["date"] = d["date"].dt.strftime("%Y-%m-%d")
    d.to_csv(out / nome, index=False, float_format="%.6g")


def titoli(grezzi: Path, out: Path) -> None:
    """Il campione: al massimo 40 titoli al giorno per archivio. Tono: probabilità che un titolo sia buono meno probabilità che sia cattivo (FinBERT)."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    d = pd.read_pickle(grezzi / "titoli.pkl")
    u = pd.read_csv(grezzi / "da_valutare.csv", keep_default_na=False)
    u["tono"] = np.load(grezzi / "punti_finbert.npy")
    n = d.assign(g=giorno(d["t"])).groupby(["archivio", "g"]).size().unstack(0)
    d = d[d["t"] >= "2017-06-01"].merge(u[["chiave", "tono"]], on="chiave", how="inner")
    d["g"], k = giorno(d["t"]), d["chiave"]
    btc = k.str.contains(r"bitcoin|\bbtc\b")
    per = lambda v, m=None: (v if m is None else v[m]).groupby(d["g"] if m is None else d["g"][m]).mean()  # noqa: E731
    o = {"tono": per(d["tono"]), "tono su Bitcoin": per(d["tono"], btc), "titoli buoni meno cattivi": per((d["tono"] > 0.5) * 1.0 - (d["tono"] < -0.5)), "disaccordo": d.groupby("g")["tono"].std(),
         "parole buone meno cattive": per(k.str.count(BUONE) * 1.0 - k.str.count(CATTIVE)), "tono di Yahoo": per(d["tono"], d["archivio"] == "yahoo"), "tono di CoinDesk": per(d["tono"], d["archivio"] == "coindesk"), "tono di Google News": per(d["tono"], d["archivio"] == "titoli")}
    o |= {f"si parla di {t}": per(k.str.contains(r) * 1.0) for t, r in TEMI.items()}
    o |= {f"tono quando si parla di {t}": per(d["tono"], k.str.contains(TEMI[t])) for t in ("ETF", "regole e processi", "Fed e inflazione", "Trump e dazi")}
    for a in ("yahoo", "coindesk"):
        v = n[a].reindex(pd.date_range(n[a].dropna().index[0], n.index[-1], freq="D")).fillna(0)
        o[f"quante notizie, {a}"] = np.log1p(v) - np.log1p(v).rolling(90, min_periods=30).mean()
    d = pd.DataFrame(o)
    scrivi(d[d.index >= "2017-07-01"], G1, out, "titoli.csv")
    e = pd.read_pickle(grezzi / "titoli.pkl")
    e = e[e["archivio"] == "titoli"]
    scrivi(pd.DataFrame({"giudizio di un'intelligenza artificiale": e["extra"].map({"positive": 1.0, "negative": -1.0, "neutral": 0.0}).groupby(giorno(e["t"])).mean()}), G1, out, "titoli_ia.csv")


def trump(grezzi: Path, out: Path) -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    d = pd.read_csv(grezzi / "truth" / "archivio.csv", dtype=str)
    d["t"] = pd.to_datetime(d["created_at"], utc=True)
    c = d["content"].fillna("").map(lambda x: html.unescape(re.sub(r"<[^>]+>", " ", x)))
    g, o = giorno(d["t"]), {}
    tutti = pd.date_range(pd.Timestamp("2022-05-01", tz="UTC"), g.max(), freq="D")
    for k, r in POST.items():
        x = (pd.Series(1.0, d.index) if r is None else c.str.contains(r, case=False) * 1.0).groupby(g).sum().reindex(tutti).fillna(0)
        o[f"post di Trump, {k}"] = x
    m = c.str.len() > 20
    maiuscole = c.str.count(r"[A-Z]") / c.str.count(r"[A-Za-z]").clip(lower=1)
    o["post di Trump, quota di maiuscole"] = maiuscole[m].groupby(g[m]).mean().reindex(tutti)
    scrivi(pd.DataFrame(o), G1, out, "trump.csv")


def social(grezzi: Path, out: Path) -> None:
    """Augmento: quante volte ogni argomento compare. Letto con un giorno di ritardo."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    temi = [x for _, x in sorted(((int(k), v) for k, v in json.loads((grezzi / "augmento" / "topics.json").read_text()).items()))]
    o = {}
    for f in ("twitter", "reddit", "bitcointalk"):
        q = json.loads((grezzi / "augmento" / f"{f}_1d.json").read_text())
        d = pd.DataFrame([x["counts"] for x in q], index=pd.to_datetime([x["datetime"] for x in q], utc=True), columns=temi).astype(float)
        d = d[~d.index.duplicated()].reindex(pd.date_range(d.index.min(), d.index.max(), freq="D"))
        tot = d.sum(axis=1).where(lambda v: v > 20)
        for k, (su, giu) in SOCIAL.items():
            a, b = (d[[c for c in x if c in d]].sum(axis=1) for x in (su, giu))
            o[f"{f}, {k}"] = ((a - b) / (a + b)).where(a + b >= 5)
        for k in TEMI_SOCIAL:
            if k in d:
                o[f"{f}, si parla di {k.replace('_', ' ')}"] = d[k] / tot
        v = np.log(tot)
        o[f"{f}, quanti messaggi"] = v - v.rolling(90, min_periods=30).mean()
    scrivi(pd.DataFrame(o), G1 + 6 * ORA, out, "social.csv")


def altre(grezzi: Path, out: Path) -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    d = pd.read_excel(grezzi / "tpu" / "tpu.xlsx", sheet_name="TPU_DAILY").dropna(subset=["DATE"])
    scrivi(pd.DataFrame({"incertezza sui dazi": d["TPUD_index"].to_numpy(float), "incertezza sui dazi, media di 7 giorni": d["TPUD_index_MA7"].to_numpy(float)}, index=pd.to_datetime(d["DATE"])), 2 * G1, out, "dazi.csv")
    d = pd.read_excel(grezzi / "sf_fed" / "news.xlsx", sheet_name="Data").dropna()
    scrivi(pd.DataFrame({"tono dei giornali di economia": d["News Sentiment"].to_numpy(float)}, index=pd.to_datetime(d["date"])), 8 * G1, out, "giornali_sf_fed.csv")
    d = pd.read_csv(grezzi / "cnn" / "fg.csv")
    scrivi(pd.DataFrame({"Fear & Greed delle azioni": d["Fear Greed"].to_numpy(float)}, index=pd.to_datetime(d["Date"])), G1, out, "fear_greed_azioni.csv")
    d = pd.read_excel(grezzi / "aaii" / "sentiment.xls", header=None)
    d = d[[isinstance(x, datetime) for x in d[0]]]
    d = pd.DataFrame({"su": pd.to_numeric(d[1], errors="coerce").to_numpy(), "giu": pd.to_numeric(d[3], errors="coerce").to_numpy()}, index=pd.to_datetime(d[0])).dropna()
    d = d[~d.index.duplicated()]
    scrivi(pd.DataFrame({"piccoli investitori rialzisti": d["su"], "piccoli investitori ribassisti": d["giu"], "piccoli investitori, rialzisti meno ribassisti": d["su"] - d["giu"]}), G1, out, "aaii.csv")
    q = json.loads((grezzi / "cboe" / "rapporti.json").read_text())
    nuovi = pd.DataFrame({k: {"totale": v.get("TOTAL PUT/CALL RATIO"), "azioni": v.get("EQUITY PUT/CALL RATIO"), "indici": v.get("INDEX PUT/CALL RATIO")} for k, v in q.items() if isinstance(v, dict)}).T
    nuovi.index = pd.to_datetime(nuovi.index)
    vecchi = {}
    for k, f in (("totale", "totalpc"), ("azioni", "equitypc"), ("indici", "indexpc")):
        x = pd.read_csv(grezzi / "cboe" / f"{f}.csv", skiprows=lambda i: i < 1, names=["d", "a", "b", "c", "r"], engine="python", on_bad_lines="skip")
        x = x[pd.to_datetime(x["d"], errors="coerce", format="%m/%d/%Y").notna()]
        vecchi[k] = pd.Series(pd.to_numeric(x["r"], errors="coerce").to_numpy(float), pd.to_datetime(x["d"], format="%m/%d/%Y"))
    v = pd.DataFrame(vecchi)
    d = pd.concat([v[v.index < nuovi.index.min()], nuovi.apply(pd.to_numeric, errors="coerce")]).sort_index()
    scrivi(d[["totale", "azioni", "indici"]].rename(columns=lambda c: f"put/call di Chicago, {c}"), G1 + 12 * ORA, out, "putcall.csv")


# ---------------------------------------------------------------- lettura e regole
RIVISTE = {"titoli_ia.csv", "dazi.csv", "giornali_sf_fed.csv"}                 # etichette date dopo, o serie senza le versioni dell'epoca
FILE = ("titoli.csv", "titoli_ia.csv", "social.csv", "trump.csv", "dazi.csv", "giornali_sf_fed.csv", "fear_greed_azioni.csv", "aaii.csv", "putcall.csv")


def serie(cartella: Path = X.PRIVATI / CARTELLA):
    """Nome, tabella, valori, rivista? I giornalieri molto rumorosi valgono anche come media di 7 giorni."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    for f in FILE:
        d = X.tabella(f, cartella)
        for c in d.columns:
            if c in ("date", "available_at"):
                continue
            yield c, d, d[c], f in RIVISTE
            if f in ("titoli.csv", "titoli_ia.csv", "social.csv", "trump.csv"):
                yield f"{c}, media di 7 giorni", d, d[c].rolling(7, min_periods=3).mean(), f in RIVISTE


def tabella(t: pd.DatetimeIndex, cartella: Path = X.PRIVATI / CARTELLA) -> tuple[pd.DataFrame, dict[str, bool]]:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    o, riv = {}, {}
    for nome, d, v, r in serie(cartella):
        o[nome], riv[nome] = X.nota(d, v, t, 21 * G1), r
    return pd.DataFrame(o, index=t), riv


def regole(b: B.Banco, cartella: Path = X.PRIVATI / CARTELLA):
    """Le stesse trasformazioni di V8 per le serie giornaliere, più l'accordo tra prezzo e notizie. Pacchi come quelli di V8."""
    t = pd.date_range(pd.Timestamp("2016-06-01", tz="UTC"), B.FINE - G1, freq="D").as_unit("ns")
    q = np.asarray(t >= B.DA)
    lp = pd.Series(np.log(b.ore["close"].reindex(t).to_numpy(float)))
    D, riv = tabella(t, cartella)
    for rivista in (False, True):
        P = {}
        for nome in D:
            x = D[nome].to_numpy()
            if riv[nome] != rivista or np.isfinite(x[q]).sum() < 400:
                continue
            R = X.giornaliere(x)
            s = pd.Series(x).rolling(3, min_periods=1).mean()
            for n in (1, 3, 7, 14, 30):
                dp, dx = X.segno(lp.diff(n)), X.segno(s.diff(n))
                R[f"prezzo in {n} giorni se la serie sale"], R[f"prezzo in {n} giorni se la serie scende"] = np.where(dx > 0, dp, 0).astype(np.int8), np.where(dx < 0, dp, 0).astype(np.int8)
            P |= {f"{nome}: {k}": v[q] for k, v in R.items()}
        if P:
            yield "notizie e sentiment", list(P), np.column_stack(list(P.values())), "1d", rivista


def main(grezzi: Path) -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    out = X.PRIVATI / CARTELLA
    out.mkdir(parents=True, exist_ok=True)
    for f in (altre, social, trump, titoli):
        f(grezzi, out)
        print(f.__name__, flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--grezzi", type=Path, required=True)
    main(a.parse_args().grezzi)
