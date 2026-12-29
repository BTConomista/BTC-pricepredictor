"""Backtest V8, C: tutto quello che non è il grafico di Bitcoin. Ogni serie, a ogni decisione, vale l'ultimo dato già uscito (available_at), e diventa una ventina di regole uguali per tutte.

I file si leggono riga per riga fino al 07/12/2025. Le serie riviste senza le versioni dell'epoca sono segnate: il loro risultato è più bello del vero.
"""

from __future__ import annotations

import os
from pathlib import Path

import banco as B
import numpy as np
import pandas as pd

import point_in_time as pit

EXTERNAL = B.C.REPO / "data" / "external"
PRIVATI = Path(os.environ.get("BTC_PRIVATE_DIR", B.C.REPO / "data" / "private"))
FERMA = pd.Timedelta(days=120)                                                  # una serie ferma da più di così non vale più
SALTA = {"timeframes", "yahoo", "cftc", "alfred", "mcap", "eventi", "placebo"}
NON_DATI = {"date", "available_at", "release_time_verified", "interval_hours", "is_estimate", "n_obs", "closing_time", "epoch", "coupon", "max_usd", "n_operations", "overnight"}
COT = {"lev_money": ("cme_bitcoin", "cme_ether", "nasdaq_mini", "sp500_emini", "russell_mini", "vix", "dxy", "eur", "cme_jpy", "gbp", "chf", "fed_funds", "sofr_3m", "ust_2y", "ust_5y", "ust_10y", "ust_bond"),
       "m_money": ("gold", "silver", "copper", "platinum", "wti", "natgas", "corn", "soybeans", "wheat")}
ALFRED = {"M2SL": 12, "CPIAUCSL": 12, "CPILFESL": 12, "PCEPILFE": 12, "INDPRO": 12, "RSAFS": 12, "PAYEMS": 12, "UNRATE": 12, "ICSA": 52, "GDPC1": 4}
ORARI = {  # file privato -> colonne; le altre sono calcolate in `orarie`
    "binance/metrics_btcusdt_4h.csv": ("open_interest_btc", "open_interest_usd", "top_trader_account_ls_ratio", "top_trader_position_ls_ratio", "account_ls_ratio", "taker_buy_sell_ratio_mean"),
    "binance/bookdepth_btcusdt_1h.csv": ("imbalance_1pct", "imbalance_2pct", "imbalance_5pct"),
    "kraken/futures_pf_xbtusd_1h.csv": ("liquidations_btc", "basis", "oi_close", "top20_long_pct"),
    "derivati/perp_basis_1h.csv": ("premium_close", "basis_mark_index_pct", "perp_vs_spot_pct", "funding_pct", "funding_7d_pct", "funding_30d_pct"),
    "derivati/premio_coinbase_1h.csv": ("premio_pct", "premio_usdt_corretto_pct", "premio_media_24h_pct"),
    "derivati/premio_kimchi_1h.csv": ("premio_kimchi_pct", "premio_kimchi_media_24h_pct"),
    "bitfinex/margin_positions_btcusd_1h.csv": ("long_btc", "short_btc", "long_short_ratio"),
    "deribit/dvol_btc_1h.csv": ("close",), "deribit/dvol_eth_1h.csv": ("close",), "deribit/funding_btc_perpetual_1h.csv": ("interest_8h",),
    "derivati/iv_rv_1h.csv": ("iv_meno_rv30_pt", "iv_su_rv30"), "binance/bvol_btc_1h.csv": ("close",), "coinbase/usdt_usd_1h.csv": ("close",)}
GIORNALIERI = {"derivati/miner_1d.csv": ("hashrate_ehs", "difficulty", "blocchi_giorno", "emissione_usd", "puell_multiple", "ricavi_usd", "hashprice_usd_ph_giorno", "quota_fee_pct"), "derivati/ath_drawdown_1d.csv": ("drawdown_pct", "giorni_dal_massimo"),
               "atlanta_fed/mpt_summary.csv": ("rate_mean_q1", "rate_mean_q2", "rate_mean_q4", "prob_cut_q1", "prob_cut_q2", "prob_cut_q4", "prob_hike_q1", "prob_hike_q4"),
               "derivati/m2_globale.csv": ("m2_globale_bn_usd", "m2_globale_yoy_pct", "m2_usa_bn_usd", "m2_giappone_bn_usd"), "ercot/dam_hub_prices_1d.csv": ("hb_hubavg_mean", "hb_west_mean")}
G1 = pd.Timedelta(days=1)


# ---------------------------------------------------------------- lettura
def tabella(f: str, radice: Path = EXTERNAL) -> pd.DataFrame:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    d = B.C.leggi(radice / f, "date")
    if "available_at" not in d:
        d["available_at"] = pit.available_at(f, d["date"])[0]
    d["available_at"] = pd.to_datetime(d["available_at"], utc=True, format="ISO8601").dt.as_unit("ns")
    return d


def nota(d: pd.DataFrame, valori, t: pd.DatetimeIndex, ferma: pd.Timedelta = FERMA) -> np.ndarray:
    """Ultimo valore già uscito a ogni istante."""
    x = pd.DataFrame({"a": pd.DatetimeIndex(d["available_at"]).as_unit("ns").asi8, "v": np.asarray(valori, float)}).dropna()
    x = x.sort_values("a", kind="stable").drop_duplicates("a", keep="last")
    if not len(x):
        return np.full(len(t), np.nan)
    a, v, ora = x["a"].to_numpy(), x["v"].to_numpy(), t.as_unit("ns").asi8
    i = np.searchsorted(a, ora, side="right") - 1
    j = np.maximum(i, 0)
    return np.where((i >= 0) & (ora - a[j] <= ferma.value), v[j], np.nan)


# ---------------------------------------------------------------- da serie a regole
def segno(x) -> np.ndarray:
    return np.sign(np.nan_to_num(x)).astype(np.int8)


def regole(x: np.ndarray, giorno: int, cambi, finestre, medie, soglie=(0.5, 0.8, 0.9)) -> dict[str, np.ndarray]:
    """Sale o scende, alta o bassa rispetto al suo passato, sopra o sotto la sua media, segno. `giorno`: candele in un giorno."""
    s, X = pd.Series(x), {}
    for n in cambi:
        X[f"sale in {n:g} giorni"] = segno(s.diff(max(1, round(n * giorno))))
    for n in finestre:
        r = s.rolling(round(n * giorno), min_periods=round(n * giorno * 0.6)).rank(pct=True).to_numpy()
        with np.errstate(invalid="ignore"):
            for q in soglie:
                X[f"alta (oltre il {q:.0%}) rispetto a {n:g} giorni"] = (r > q).astype(np.int8) - (r < 1 - q).astype(np.int8)
    for n in medie:
        X[f"sopra la media di {n:g} giorni"] = segno(s - s.rolling(round(n * giorno)).mean())
    if (np.nanmin(x) < 0 < np.nanmax(x)) if np.isfinite(x).any() else False:
        X["positiva"] = segno(x)
    return X


def giornaliere(x: np.ndarray) -> dict[str, np.ndarray]:
    return regole(x, 1, (1, 3, 7, 14, 30, 60, 90, 180, 365), (90, 365, 730), (7, 30, 90, 200, 365))


def orarie(x: np.ndarray, prezzo: np.ndarray) -> dict[str, np.ndarray]:
    X = regole(x, 24, (1 / 24, 1 / 6, 1 / 3, 1, 3, 7, 30), (7, 30, 90, 365), (1, 7, 30), (0.5, 0.8, 0.9, 0.95))
    p, s = pd.Series(np.log(prezzo)), pd.Series(x)
    for n in (4, 24, 72, 168):
        dp, dx = segno(p.diff(n)), segno(s.diff(n))
        X[f"prezzo in {n} ore se la serie sale"], X[f"prezzo in {n} ore se la serie scende"] = np.where(dx > 0, dp, 0).astype(np.int8), np.where(dx < 0, dp, 0).astype(np.int8)
    return X


# ---------------------------------------------------------------- elenco delle serie giornaliere
def pubbliche():
    """Ogni colonna numerica di ogni file pubblico. Ritorna famiglia, nome, tabella, valori, rivista?"""
    for p in sorted(EXTERNAL.glob("*/*.csv")):
        fonte, f = p.parent.name, f"{p.parent.name}/{p.name}"
        if fonte in SALTA:
            continue
        d = tabella(f)
        if fonte == "treasurydirect" or len(d) < 60:
            continue
        rivista = pit.rule_for(f)[1] or pit.rule_for(f)[2]
        fam = {"alternative_me": "sentiment", "wikimedia": "attenzione e notizie", "altri": "attenzione e notizie", "coinmetrics": "on-chain", "blockchain_com": "on-chain", "defillama": "stablecoin e altre cripto", "cmc_global": "stablecoin e altre cripto",
               "binance": "posizioni e flussi", "treasury_curve": "tassi", "bundesbank": "tassi", "ecb": "tassi", "mof_japan": "tassi", "nyfed_mercati": "tassi", "nyfed_modelli": "tassi", "fed_board": "liquidità e cambi", "treasury_fiscale": "liquidità e cambi"}.get(fonte, "economia")
        for c in d.columns:
            if c in NON_DATI or not pd.api.types.is_numeric_dtype(d[c]) or d[c].nunique() < 10:
                continue
            yield fam, p.stem + ("" if c == "value" else f" {c}"), d, d[c], rivista


def mercati():
    for p in sorted((EXTERNAL / "yahoo").glob("*.csv")):
        d = tabella(f"yahoo/{p.name}")
        yield "altri mercati", p.stem, d, d["close"].where(d["close"] > 0), False


def fondi():
    for gruppo, quali in COT.items():
        z = "_all" if gruppo == "m_money" else ""
        for m in quali:
            d = tabella(f"cftc/cot_{m}.csv")
            oi = d["open_interest_all"].where(d["open_interest_all"] > 0)
            yield "posizioni COT", f"fondi su {m}", d, (d[f"{gruppo}_positions_long{z}"] - d[f"{gruppo}_positions_short{z}"]) / oi, False
            yield "posizioni COT", f"open interest di {m}", d, oi, False
            if "asset_mgr_positions_long" in d:
                yield "posizioni COT", f"gestori su {m}", d, (d["asset_mgr_positions_long"] - d["asset_mgr_positions_short"]) / oi, False
            if "dealer_positions_long_all" in d:
                yield "posizioni COT", f"dealer su {m}", d, (d["dealer_positions_long_all"] - d["dealer_positions_short_all"]) / oi, False


def macro():
    """Crescita calcolata a ogni uscita con le sole cifre in vigore quel giorno (versioni ALFRED)."""
    for k, n in ALFRED.items():
        v = tabella(f"alfred/{k}_vintages.csv").sort_values(["available_at", "date"], kind="stable")
        righe, uscite = [], v["available_at"].drop_duplicates()
        for u in uscite[uscite >= pd.Timestamp("2015-01-01", tz="UTC")]:
            s = v[v["available_at"] <= u].drop_duplicates("date", keep="last").sort_values("date")["value"].to_numpy(float)
            q = 1 if n == 4 else 3 if n == 12 else 4
            if len(s) > n + q:
                f = (lambda a, b: a - b) if k == "UNRATE" else (lambda a, b: np.log(a / b))
                righe.append((u, f(s[-1], s[-1 - n]), f(s[-1], s[-1 - q]), s[-1]))
        d = pd.DataFrame(righe, columns=["available_at", "crescita annua", "crescita recente", "livello"])
        for c in d.columns[1:]:
            yield "economia (versioni dell'epoca)", f"{k} {c}", d, d[c], False


def private_giornaliere():
    for f, colonne in GIORNALIERI.items():
        d = tabella(f, PRIVATI)
        for c in colonne:
            yield {"derivati/miner_1d.csv": "on-chain", "derivati/ath_drawdown_1d.csv": "ciclo", "atlanta_fed/mpt_summary.csv": "aspettative sui tassi", "ercot/dam_hub_prices_1d.csv": "economia"}.get(f, "liquidità e cambi"), f"{Path(f).stem} {c}", d, d[c], f == "derivati/m2_globale.csv"
    d = tabella("etf/flussi_btc_spot_usa.csv", PRIVATI)
    for c in [x for x in d if x == "net_flow_usd" or x.startswith("flow_")]:
        s = pd.to_numeric(d[c], errors="coerce")
        if s.notna().sum() < 200 or s.nunique() < 50:
            continue
        for n in (1, 3, 5, 10, 20):
            yield "flussi degli ETF", f"{c} in {n} sedute", d, s.rolling(n, min_periods=n).sum(), False


def in_ritardo(t: pd.DatetimeIndex) -> dict[str, np.ndarray]:
    """La liquidità anticiperebbe Bitcoin di 10-12 settimane: tutti i ritardi da 0 a 26 settimane."""
    X, fonti = {}, {"M2 globale": ("derivati/m2_globale.csv", "m2_globale_bn_usd", PRIVATI), "M2 USA": ("derivati/m2_globale.csv", "m2_usa_bn_usd", PRIVATI), "M2 area euro": ("ecb_bsi/m2_area_euro.csv", "value", EXTERNAL),
                    "liquidità netta Fed": ("fed_board/h41_liquidita.csv", "net_liquidity", EXTERNAL), "bilancio Fed": ("fed_board/h41_liquidita.csv", "total_assets", EXTERNAL), "stablecoin": ("defillama/stablecoins_total.csv", "value", EXTERNAL),
                    "dollaro": ("yahoo/DX-Y.NYB.csv", "close", EXTERNAL), "oro": ("yahoo/GC_F.csv", "close", EXTERNAL), "Nasdaq": ("yahoo/_NDX.csv", "close", EXTERNAL), "rame": ("yahoo/HG_F.csv", "close", EXTERNAL)}
    for k, (f, c, r) in fonti.items():
        d = tabella(f, r)
        for s in range(0, 27, 2):
            x = pd.Series(nota(d, d[c], t - s * 7 * G1))
            for n in (28, 91):
                X[f"{k} che sale in {n} giorni, {s} settimane prima"] = segno(x.diff(n))
            if s in (8, 10, 12):
                X[f"{k} sopra la media di 365 giorni, {s} settimane prima"] = segno(x - x.rolling(365).mean())
    return X


# ---------------------------------------------------------------- tutto
def giornaliere_tutte(b: B.Banco):
    """Stati sulla griglia giornaliera, una serie alla volta, a pacchi per famiglia."""
    t = pd.date_range(pd.Timestamp("2015-12-01", tz="UTC"), B.FINE - G1, freq="D").as_unit("ns")
    q = np.asarray(t >= B.DA)
    c = b.ore["close"].reindex(t).to_numpy(float)
    rb = pd.Series(np.log(c)).diff()
    pacchi: dict[tuple, list] = {}
    for sorgente in (pubbliche, mercati, fondi, macro, private_giornaliere):
        for fam, nome, d, valori, rivista in sorgente():
            x = nota(d, valori, t)
            if np.isfinite(x[q]).sum() < 400:
                continue
            R = giornaliere(x)
            if fam == "altri mercati":
                dx = pd.Series(np.log(x))
                corr = rb.rolling(90, min_periods=40).corr(dx.diff())
                for n in (1, 3, 7, 30):
                    R[f"sale in {n} giorni, secondo la correlazione"] = segno(dx.diff(n)) * segno(corr)
                rel = np.log(c) - np.log(x)
                R |= {f"Bitcoin contro la serie, {k}": v for k, v in regole(rel, 1, (7, 30, 90), (365,), (30, 200), (0.5, 0.9)).items()}
            for k, v in R.items():
                pacchi.setdefault((fam, rivista), []).append((f"{nome}: {k}", v[q]))
    pacchi[("liquidità in ritardo", True)] = [(k, v[q]) for k, v in in_ritardo(t).items()]
    for (fam, rivista), l in pacchi.items():
        for a in range(0, len(l), 4000):
            yield fam, [n for n, _ in l[a:a + 4000]], np.column_stack([v for _, v in l[a:a + 4000]]), "1d", rivista


def orarie_tutte(b: B.Banco):
    """Stati orari di posizioni e flussi, decisi ogni ora, ogni 8 ore e ogni giorno."""
    t = pd.date_range(pd.Timestamp("2016-12-01", tz="UTC"), B.FINE - pd.Timedelta(hours=1), freq="h").as_unit("ns")
    q = np.asarray(t >= B.DA)
    p = b.ore["close"].reindex(t).to_numpy(float)
    serie = {}
    for f, colonne in ORARI.items():
        d = tabella(f, PRIVATI)
        for c in colonne:
            serie[f"{Path(f).stem} {c}"] = nota(d, d[c], t, 3 * G1)
        if f.startswith("kraken"):
            serie["Kraken acquisti aggressivi"] = nota(d, (d["taker_buy_btc"] / (d["taker_buy_btc"] + d["taker_sell_btc"])).rolling(24).mean(), t, 3 * G1)
            serie["Kraken conti long su short"] = nota(d, d["long_accounts"] / d["short_accounts"], t, 3 * G1)
        if f.startswith("binance/bookdepth"):
            serie["book 0,2%"] = nota(d, (d["bid_0_2pct_usd"] / (d["bid_0_2pct_usd"] + d["ask_0_2pct_usd"])).rolling(4).mean(), t, 3 * G1)
            serie["profondità del book"] = nota(d, np.log(d["bid_5pct_usd"] + d["ask_5pct_usd"]), t, 3 * G1)
    a, s = tabella("binance/perp_btcusdt_1h.csv", PRIVATI), tabella("binance/spot_btcusdt_1h.csv", PRIVATI)
    for nome, d in (("future", a), ("spot", s)):
        delta = 2 * d["taker_buy_volume"] - d["volume"]
        for n in (1, 4, 24, 72, 168, 720):
            serie[f"CVD {nome} {n} ore"] = nota(d, delta.rolling(n).sum() / d["volume"].rolling(n).sum(), t, 3 * G1)
        serie[f"taglia media {nome}"] = nota(d, np.log(d["quote_volume"] / d["trades"].where(d["trades"] > 0)).rolling(24).mean(), t, 3 * G1)
        serie[f"volume {nome}"] = nota(d, np.log(d["quote_volume"].rolling(24).sum().where(lambda v: v > 0)), t, 3 * G1)
    serie["volume future su spot"] = serie["volume future"] - serie["volume spot"]
    R = {f"{k}: {n}": v[q] for k, x in serie.items() if np.isfinite(x[q]).sum() > 5000 for n, v in orarie(x, p).items()}
    nomi, P = list(R), np.column_stack(list(R.values()))
    for passo in ("1h", "8h", "1d"):
        i = b.t["1h"].get_indexer(b.t[passo])
        yield "posizioni e flussi", nomi, P[i], passo, False
