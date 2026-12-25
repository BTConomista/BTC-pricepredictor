"""Dominance (BTC, ETH, altcoin, stablecoin) e aspettative macro: come hanno inciso su BTC?

Studio DESCRITTIVO, non un backtest. Gli ultimi 12 mesi (holdout) non vengono letti.
Ogni valore è preso "as-of" all'istante di decisione (solo dati già pubblicati).
Le serie riviste (dominance CMC, sondaggi destagionalizzati, immobiliare) sono sbloccate
solo qui, per esplorazione.

Parti:
  1. Dominance: stessa settimana, anticipo a 4 settimane, regimi, stablecoin.
  2a. Aspettative di mercato (settimanali): breakeven, tassi a 2 anni, tagli/rialzi attesi.
  2b. Sondaggi e immobiliare (mensili): Michigan, Fed di New York, Cleveland, Philadelphia, case.
  2c. Giorni di CPI, payrolls e FOMC: BTC si muove di più? In che direzione, se il dato sorprende?

Uso:  python scripts/study_dominance_expectations.py
Output: analysis/dominance_aspettative.md e analysis/dominance_aspettative_*.csv
"""

from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from point_in_time import ROOT as EXT, asof, load_pit

warnings.filterwarnings("ignore", category=RuntimeWarning)
REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "analysis"
TODAY = pd.Timestamp.now(tz="UTC").normalize()
HOLDOUT_START = pd.Timestamp("2025-12-08", tz="UTC")
ALL = {"ok", "serve_vintage", "rivista_senza_vintage", "rischio_hindsight"}
PERIODS = {"2014-19": ("2014-01-01", "2019-12-31"), "2020-23": ("2020-01-01", "2023-12-31"),
           "2024-hold": ("2024-01-01", None)}
RNG = np.random.default_rng(0)
TESTS: list[str] = []


def ts(x) -> pd.Timestamp:
    return pd.Timestamp(x, tz="UTC")


def btc() -> pd.DataFrame:
    b = pd.read_csv(REPO / "data" / "btc" / "coinmarketcap_btcusd_1d.csv")
    b["date"] = pd.to_datetime(b["open_time"], utc=True)
    b["available_at"] = b["date"] + pd.Timedelta(days=1)
    b = b[b["available_at"] < HOLDOUT_START][["date", "available_at", "close"]].sort_values("available_at")
    b.attrs.update(pit_file="btc/coinmarketcap", pit_status="ok")
    return b


def load(f: str) -> pd.DataFrame:
    df = load_pit(f, allow=ALL)
    return df[df["available_at"] < HOLDOUT_START]


def snap(f: str, times, col: str = "value") -> pd.Series:
    return asof(load(f), times, [col], allow=ALL)[col]


def r_t(x: pd.Series, y: pd.Series) -> tuple[float, int, float]:
    m = x.notna() & y.notna()
    n = int(m.sum())
    r = x[m].corr(y[m]) if n > 3 else np.nan
    return r, n, r * np.sqrt((n - 2) / max(1e-9, 1 - r ** 2)) if n > 3 else np.nan


def by_period(x: pd.Series, y: pd.Series) -> str:
    out = []
    for p, (a, b) in PERIODS.items():
        m = (x.index >= ts(a)) & (x.index <= (ts(b) if b else HOLDOUT_START))
        r, n, _ = r_t(x[m], y[m])
        out.append(f"{p}: {'n.d.' if pd.isna(r) else f'{r:+.2f}'} (n={n})")
    return "; ".join(out)


def pct(x: float) -> str:
    return "n.d." if pd.isna(x) else f"{np.expm1(x) * 100:+.1f}%"


# ------------------------------------------------------------------ 1. dominance
def part1(b: pd.DataFrame) -> list[str]:
    L = []
    W = pd.date_range(ts("2013-06-01"), HOLDOUT_START, freq="W-SAT")
    d = asof(load("cmc_global/dominance.csv"), W,
             ["btc_dom", "eth_dom", "stable_dom", "alt_dom", "stable_mcap", "btc_mcap", "eth_mcap"], allow=ALL)
    px = asof(b, W, ["close"])["close"]
    y = np.log(px).diff()
    names = {"btc_dom": "Dominance BTC", "eth_dom": "Dominance ETH", "alt_dom": "Dominance altcoin (tutto tranne BTC, ETH, stable)",
             "stable_dom": "Dominance stablecoin"}
    L += ["### 1.1 Stessa settimana (variazione della dominance in punti contro rendimento BTC)", ""]
    for c, n in names.items():
        TESTS.append(f"1.1 {c}")
        L.append(f"- **{n}**: {by_period(d[c].diff(), y)}")
    L += ["", "Lettura: una parte è **meccanica**. Se BTC sale più delle altre monete la sua dominance sale "
          "per definizione; se tutto il mercato scende, la quota delle stablecoin (che non scendono) sale da sola. "
          "Queste correlazioni descrivono, non prevedono.", ""]

    # anticipo: variazione delle 4 settimane precedenti -> rendimento delle 4 settimane successive
    L += ["### 1.2 Anticipo: la dominance delle ultime 4 settimane dice qualcosa sulle prossime 4?", "",
          "Finestre di 4 settimane non sovrapposte, dal 2014.", ""]
    idx = W[(W >= ts("2014-01-01"))][::4]
    fwd4 = (np.log(px).shift(-4) - np.log(px)).reindex(idx)
    past4 = (np.log(px) - np.log(px).shift(4)).reindex(idx)
    for c, n in names.items():
        x = (d[c] - d[c].shift(4)).reindex(idx)
        r, nn, t = r_t(x, fwd4)
        TESTS.append(f"1.2 {c}")
        L.append(f"- {n}: r = {r:+.2f}, t = {t:+.1f} (n={nn})")
    eb = np.log(d["eth_mcap"] / d["btc_mcap"])
    r, nn, t = r_t((eb - eb.shift(4)).reindex(idx), fwd4)
    TESTS.append("1.2 eth/btc")
    L.append(f"- Rapporto ETH/BTC: r = {r:+.2f}, t = {t:+.1f} (n={nn})")
    sg = np.log(d["stable_mcap"]).diff(4).reindex(idx)
    r, nn, t = r_t(sg, fwd4)
    TESTS.append("1.2 stable growth")
    L.append(f"- **Crescita delle stablecoin in circolazione** (non la quota, il valore in dollari): "
             f"r = {r:+.2f}, t = {t:+.1f} (n={nn}). Misura i dollari che entrano nel mondo crypto, senza l'effetto meccanico del prezzo.")
    r, nn, t = r_t(past4, fwd4)
    L.append(f"- Per confronto, il rendimento BTC delle 4 settimane prima: r = {r:+.2f}, t = {t:+.1f} (n={nn})")

    # regimi
    L += ["", "### 1.3 Regimi: chi guida il mercato nelle 4 settimane precedenti", "",
          "Rendimento medio di BTC nelle 4 settimane DOPO, secondo cosa è successo nelle 4 settimane PRIMA:", ""]
    dd = (d["btc_dom"] - d["btc_dom"].shift(4)).reindex(idx)
    reg = pd.Series(np.select([(past4 > 0) & (dd > 0), (past4 > 0) & (dd <= 0), (past4 <= 0) & (dd > 0),
                               (past4 <= 0) & (dd <= 0)],
                              ["BTC sale e la sua dominance sale (BTC guida)",
                               "BTC sale ma la dominance scende (le altcoin corrono di più: 'altseason')",
                               "BTC scende ma la dominance sale (fuga verso BTC)",
                               "BTC scende e la dominance scende (vendite su BTC, rifugio in stablecoin)"], "n.d."), index=idx)
    allm = fwd4.mean()
    for k in reg.unique():
        if k == "n.d.":
            continue
        x = fwd4[reg == k].dropna()
        TESTS.append(f"1.3 {k}")
        L.append(f"- {k}: {pct(x.mean())} in media, positivi {(x > 0).mean():.0%} (n={len(x)})")
    L.append(f"- Tutte le finestre: {pct(allm)} in media (n={fwd4.notna().sum()})")

    # quota stablecoin come "liquidità in attesa"
    L += ["", "### 1.4 Quota delle stablecoin come liquidità in attesa", "",
          "Quota alta = tanti dollari parcheggiati rispetto al valore del mercato. Rendimento BTC nelle 13 "
          "settimane successive, finestre non sovrapposte dal 2019:", ""]
    i13 = W[W >= ts("2019-01-01")][::13]
    f13 = (np.log(px).shift(-13) - np.log(px)).reindex(i13)
    sd = d["stable_dom"].reindex(i13)
    r, nn, t = r_t(sd, f13)
    TESTS.append("1.4 stable dom level")
    L.append(f"- Correlazione tra quota e rendimento successivo: r = {r:+.2f}, t = {t:+.1f} (n={nn}): "
             "solo ~25 finestre indipendenti, servono anni di dati in più per una conclusione.")
    med = sd.median()
    L.append(f"- Quota sopra la mediana ({med:.1f}%): {pct(f13[sd > med].mean())} in media; "
             f"sotto: {pct(f13[sd <= med].mean())}.")
    return L


# ------------------------------------------------------------------ 2a. aspettative di mercato
def part2a(b: pd.DataFrame) -> list[str]:
    L = []
    W = pd.date_range(ts("2010-08-07"), HOLDOUT_START, freq="W-SAT")
    px = asof(b, W, ["close"])["close"]
    y = np.log(px).diff()
    dff = snap("fred/DFF.csv", W)
    series = {
        "Inflazione attesa a 5 anni (breakeven)": snap("fred/T5YIE.csv", W),
        "Inflazione attesa a 10 anni (breakeven)": snap("fred/T10YIE.csv", W),
        "Inflazione attesa tra 5 e 10 anni (5y5y)": snap("fred/T5YIFR.csv", W),
        "Tasso Treasury 2 anni": snap("fred/DGS2.csv", W),
        "Tagli o rialzi attesi nei prossimi 2 anni (2 anni - Fed funds)": snap("fred/DGS2.csv", W) - dff,
        "Tagli o rialzi attesi nel prossimo anno (1 anno - Fed funds)": snap("fred/DGS1.csv", W) - dff,
        "Tasso reale 10 anni (TIPS)": snap("fred/DFII10.csv", W),
        "Mutui a 30 anni": snap("fred/MORTGAGE30US.csv", W),
    }
    L += ["Variazione settimanale in punti percentuali contro rendimento settimanale di BTC.", ""]
    for n, x in series.items():
        dx = x.diff()
        TESTS.extend([f"2a {n} stessa", f"2a {n} dopo"])
        L.append(f"- **{n}**")
        L.append(f"  - stessa settimana: {by_period(dx, y)}")
        L.append(f"  - settimana dopo: {by_period(dx, y.shift(-1))}")
    return L


# ------------------------------------------------------------------ 2b. sondaggi e immobiliare
def part2b(b: pd.DataFrame) -> tuple[list[str], pd.DataFrame]:
    M = pd.date_range(ts("2010-08-01"), HOLDOUT_START, freq="MS")
    px = asof(b, M, ["close"])["close"]
    prev = np.log(px) - np.log(px.shift(1))  # mese appena finito (quando il dato è uscito)
    nxt = np.log(px.shift(-1)) - np.log(px)  # mese successivo
    nxt3 = np.log(px.shift(-3)) - np.log(px)
    S = {  # (file, trasformazione)
        "Michigan: inflazione attesa a 1 anno": ("fred/MICH.csv", "diff"),
        "NY Fed: inflazione attesa a 1 anno": ("nyfed_sce/infl_1y.csv", "diff"),
        "NY Fed: inflazione attesa a 3 anni": ("nyfed_sce/infl_3y.csv", "diff"),
        "Cleveland Fed: inflazione attesa a 1 anno": ("fred/EXPINF1YR.csv", "diff"),
        "Cleveland Fed: inflazione attesa a 10 anni": ("fred/EXPINF10YR.csv", "diff"),
        "NY Fed: probabilità di tassi più alti": ("nyfed_sce/rates_higher_prob.csv", "diff"),
        "NY Fed: probabilità di disoccupazione più alta": ("nyfed_sce/unemp_higher_prob.csv", "diff"),
        "NY Fed: probabilità di azioni più alte": ("nyfed_sce/stocks_higher_prob.csv", "diff"),
        "NY Fed: crescita attesa del debito pubblico": ("nyfed_sce/gov_debt_growth.csv", "diff"),
        "NY Fed: prezzi delle case attesi a 1 anno": ("nyfed_sce/home_price_1y.csv", "diff"),
        "Michigan: fiducia dei consumatori": ("fred/UMCSENT.csv", "diff"),
        "Philadelphia Fed: attività attesa a 6 mesi": ("fred/GAFDFSA066MSFRBPHI.csv", "diff"),
        "Cantieri avviati": ("fred/HOUST.csv", "log"),
        "Permessi di costruzione": ("fred/PERMIT.csv", "log"),
        "Vendite di case nuove": ("fred/HSN1F.csv", "log"),
        "Mesi di offerta di case nuove": ("fred/MSACSR.csv", "diff"),
        "Prezzi delle case Case-Shiller (destagionalizzato)": ("fred/CSUSHPISA.csv", "log"),
        "Mutui a 30 anni": ("fred/MORTGAGE30US.csv", "diff"),
        "CPI abitazione (shelter)": ("fred/CUSR0000SAH1.csv", "log"),
    }
    rows, L = [], []
    for n, (f, kind) in S.items():
        x = snap(f, M)
        ch = np.log(x).diff() if kind == "log" else x.diff()
        ch = ch.where(ch != 0)  # nessun nuovo dato pubblicato nel mese
        r0, n0, t0 = r_t(ch, prev)
        r1, n1, t1 = r_t(ch, nxt)
        r3, n3, t3 = r_t(x if kind == "diff" else np.log(x).diff(12), nxt3)
        TESTS.extend([f"2b {n} prima", f"2b {n} dopo", f"2b {n} livello"])
        rows.append({"serie": n, "r_mese_uscita": r0, "t_mese_uscita": t0, "r_mese_dopo": r1, "t_mese_dopo": t1,
                     "r_livello_3mesi_dopo": r3, "n": n1})
        L.append(f"- **{n}** (n={n1}): mese in cui esce {r0:+.2f} (t {t0:+.1f}); mese dopo {r1:+.2f} (t {t1:+.1f}); "
                 f"livello contro i 3 mesi dopo {r3:+.2f}")
    return L, pd.DataFrame(rows)


# ------------------------------------------------------------------ 2c. giorni di pubblicazione
def part2c(b: pd.DataFrame) -> tuple[list[str], pd.DataFrame]:
    L = []
    daily = b.set_index("date")["close"]
    ret = np.log(daily).diff()
    ret = ret[ret.index >= ts("2014-01-01")]
    dgs2 = load("fred/DGS2.csv").set_index("date")["value"].diff()
    be5 = load("fred/T5YIE.csv").set_index("date")["value"].diff()

    def ev_dates(f: str) -> pd.DatetimeIndex:
        """Giorni in cui esce un mese NUOVO (prima pubblicazione), non le sole revisioni annuali."""
        v = pd.read_csv(EXT / f, parse_dates=["available_at"])
        return pd.DatetimeIndex(pd.to_datetime(v["available_at"], utc=True).dt.normalize().unique())

    events = {"CPI": ev_dates("alfred/CPIAUCSL_first_release.csv"),
              "Payrolls (rapporto sul lavoro)": ev_dates("alfred/PAYEMS_first_release.csv"),
              "FOMC (comunicato della Fed)": pd.DatetimeIndex(load("eventi/fomc_meetings.csv")["date"])}
    base_abs = ret.abs()
    rows = []
    for name, ev in events.items():
        ev = ev[(ev >= ret.index[0]) & (ev <= ret.index[-1])].intersection(ret.index)
        other = base_abs.drop(ev, errors="ignore")
        ratio = base_abs[ev].mean() / other.mean()
        draws = np.array([RNG.choice(base_abs.values, len(ev)).mean() for _ in range(10000)])
        p = (draws >= base_abs[ev].mean()).mean()
        TESTS.append(f"2c {name} volatilità")
        L.append(f"- **{name}** ({len(ev)} giorni dal 2014):")
        L.append(f"  - movimento medio di BTC (in valore assoluto) {base_abs[ev].mean() * 100:.2f}% contro "
                 f"{other.mean() * 100:.2f}% negli altri giorni: x{ratio:.2f} (p = {p:.2f})")
        per = []
        for lab, (a, z) in PERIODS.items():
            m = (base_abs.index >= ts(a)) & (base_abs.index <= (ts(z) if z else HOLDOUT_START))
            e_in = base_abs[m].index.isin(ev)
            per.append(f"{lab} x{base_abs[m][e_in].mean() / base_abs[m][~e_in].mean():.2f}")
        L.append(f"  - per periodo: {'; '.join(per)}")
        plac = [base_abs[base_abs.index.isin(ev + pd.Timedelta(days=k))].mean() / other.mean() for k in (-14, -7, 7, 14)]
        L.append(f"  - controllo: le stesse date spostate di ±7 e ±14 giorni danno x{min(plac):.2f}–x{max(plac):.2f}")
        s2 = dgs2.reindex(ev)
        for lab, m in [("tassi a 2 anni su di oltre 5 centesimi (dato 'da falchi')", s2 > 0.05),
                       ("tassi a 2 anni giù di oltre 5 centesimi (dato 'da colombe')", s2 < -0.05),
                       ("tassi quasi fermi", s2.abs() <= 0.05)]:
            x = ret.reindex(ev[m.values])
            L.append(f"  - {lab}: BTC {pct(x.mean())} in media, positivi {(x > 0).mean():.0%} (n={len(x.dropna())})")
        hawk, dove = ret.reindex(ev[(s2 > 0.05).values]).dropna(), ret.reindex(ev[(s2 < -0.05).values]).dropna()
        if len(hawk) > 2 and len(dove) > 2:
            t = (dove.mean() - hawk.mean()) / np.sqrt(dove.var() / len(dove) + hawk.var() / len(hawk))
            TESTS.append(f"2c {name} direzione")
            L.append(f"  - differenza colombe - falchi: {(dove.mean() - hawk.mean()) * 100:+.1f} punti, t = {t:+.1f}")
        r, n, t = r_t(dgs2.reindex(ev), ret.reindex(ev))
        L.append(f"  - correlazione tra variazione del tasso a 2 anni e BTC nel giorno: r = {r:+.2f} (n={n}); "
                 f"negli altri giorni: r = {r_t(dgs2.reindex(other.index), ret.reindex(other.index))[0]:+.2f}")
        if name == "CPI":
            rb, nb, tb = r_t(be5.reindex(ev), ret.reindex(ev))
            L.append(f"  - con l'inflazione attesa a 5 anni (breakeven) nel giorno del CPI: r = {rb:+.2f} (n={nb})")
        rows += [{"evento": name, "data": d.date(), "btc": ret.get(d), "d_tasso_2y": dgs2.get(d)} for d in ev]
    L.append("- Le variazioni dei tassi sono di fine giornata: descrivono la reazione dello stesso giorno, "
             "non permettono di anticiparla.")
    return L, pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    b = btc()
    l1 = part1(b)
    l2a = part2a(b)
    l2b, t2b = part2b(b)
    l2c, t2c = part2c(b)
    t2b.round(3).to_csv(OUT / "dominance_aspettative_sondaggi.csv", index=False)
    t2c.round(5).to_csv(OUT / "dominance_aspettative_eventi.csv", index=False)
    L = ["# Dominance e aspettative macro: cosa è successo a BTC in passato", "",
         f"Generato da `scripts/study_dominance_expectations.py` il {TODAY:%d/%m/%Y}. **Studio descrittivo, non un backtest.**", "",
         f"- Dati fino al {HOLDOUT_START:%d/%m/%Y}: gli ultimi 12 mesi (holdout) non sono usati.",
         "- `r` = correlazione (da -1 a +1); `t` = quanto è lontana dal caso: sotto 2 in valore assoluto "
         "è compatibile con il caso.",
         f"- Confronti fatti in tutto: **{len(TESTS)}**. Su tanti confronti, circa {len(TESTS) * 0.05:.0f} "
         "supereranno |t| = 2 per puro caso: conta ciò che è forte e coerente tra periodi.",
         "- Soglie indicative per una correlazione su un singolo confronto: |r| > 0,14 con ~200 settimane, "
         "> 0,08 con ~600 settimane, > 0,16 con ~150 mesi.", "",
         "## 1. Dominance", "",
         "Fonte: CoinMarketCap (capitalizzazione totale e di BTC, giornaliera dal 2013), Coin Metrics (ETH), "
         "DefiLlama (stablecoin, dal 2017). Altcoin = tutto tranne BTC, ETH e stablecoin.", ""] + l1 + [
         "", "## 2. Aspettative", "", "### 2a. Aspettative di mercato (settimanali)", ""] + l2a + [
         "", "### 2b. Sondaggi e immobiliare (mensili)", "",
         "Variazione dell'ultimo dato pubblicato contro il rendimento di BTC nel mese in cui è uscito e nel mese "
         "dopo. I sondaggi della Fed di New York partono dal 2013.", ""] + l2b + [
         "", "### 2c. Giorni di CPI, payrolls e FOMC", "",
         "Date esatte di pubblicazione dalle versioni ALFRED (CPI, payrolls) e dal calendario della Fed (FOMC). "
         "Il dato 'sorprende' quando i tassi a 2 anni si muovono molto nel giorno.", ""] + l2c + [""]
    (OUT / "dominance_aspettative.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[0]))
    from forecast_integrity import block_legacy
    block_legacy("study_dominance_expectations.py")
    main()
