"""Backtest V6: tutto quello che non è il grafico di Bitcoin. A ogni chiusura solo valori già usciti (available_at), con le versioni dell'epoca per i dati macro rivisti.

Ogni serie diventa pochi numeri confrontabili nel tempo: variazione in 4 e 13 settimane, distanza dalla media dell'ultimo anno e, dove ha senso, il livello.
"""

from __future__ import annotations

import hashlib
from functools import lru_cache

import numpy as np
import pandas as pd

import point_in_time as pit

TUTTI = frozenset({"ok", "rivista_senza_vintage", "serve_vintage", "vintage"})      # «ok»: valore identico a quello di allora. Gli altri: solo esplorativi
FERMA = pd.Timedelta(days=120)

# ---------------------------------------------------------------- elenco: famiglia -> (nome, file, colonna, tipo)
P, R, I, Q = "prezzo", "tasso", "indice", "quota"
yahoo = lambda *t, tipo=P: [(x.strip("_").replace("_F", "").replace("_X", "").replace("-USD", "").replace(".", "").lower(), f"yahoo/{x}.csv", "close", tipo) for x in t]  # noqa: E731
FAMIGLIE: dict[str, list[tuple]] = {
    "azioni USA": yahoo("_GSPC", "_NDX", "_DJI", "_RUT", "_SOX", "XLK", "XLF", "KRE", "SMH", "ARKK", "XLE", "XLU", "ES_F", "NQ_F", "YM_F", "RTY_F"),
    "azioni mondo": yahoo("000001.SS", "ACWI", "ASHR", "EEM", "FTSEMIB.MI", "_AXJO", "_BVSP", "_FCHI", "_FTSE", "_GDAXI", "_GSPTSE", "_HSI", "_IBEX", "_KS11", "_MXX", "_N225", "_NSEI", "_SSMI", "_STOXX50E", "_TWII"),
    "singole azioni": yahoo("AAPL", "AMD", "AMZN", "ASML", "AVGO", "BABA", "GOOGL", "INTC", "META", "MSFT", "NFLX", "NVDA", "ORCL", "TSLA", "TSM", "005930.KS", "0700.HK", "9984.T", "VST", "PYPL", "XYZ"),
    "oro e materie prime": yahoo("GC_F", "SI_F", "HG_F", "PL_F", "PA_F", "CL_F", "BZ_F", "NG_F", "HO_F", "RB_F", "ZC_F", "ZS_F", "ZW_F", "DBC", "URA", "GDX"),
    "volatilità attesa": yahoo("_VIX", "_VIX3M", "_VVIX", "_SKEW", "_MOVE", tipo=I) + [("gvz", "fred/GVZCLS.csv", "value", I), ("ovx", "fred/OVXCLS.csv", "value", I)],
    "dollaro e cambi": yahoo("DX-Y.NYB", "EURUSD_X", "GBPUSD_X", "JPY_X", "CHF_X", "CNY_X", "AUDUSD_X", "BRL_X", "INR_X", "KRW_X", "TRY_X", "ZAR_X", "ARS_X", "NGN_X", "RUB_X")
    + [("usd_fed", "fed_board/h10_JRXWTFN_N_B.csv", "value", P), ("usd_emergenti", "fed_board/h10_JRXWTFO_N_B.csv", "value", P)],
    "obbligazioni": yahoo("TLT", "IEF", "SHY", "HYG", "LQD", "TIP", "EMB"),
    "tassi": [(f"usa{k}", "treasury_curve/nominale.csv", k, R) for k in ("m3", "y2", "y5", "y10", "y30")] + [("reale5", "treasury_curve/reale.csv", "y5", R), ("reale10", "treasury_curve/reale.csv", "y10", R)]
    + [("curva2_10", "treasury_curve/spread.csv", "s2s10", R), ("curva3m_10", "treasury_curve/spread.csv", "s3m10y", R), ("curva5_30", "treasury_curve/spread.csv", "s5s30", R)]
    + [("effr", "nyfed_mercati/effr.csv", "value", R), ("bund10", "bundesbank/bund_10y.csv", "value", R), ("euro2", "ecb/yc_aaa_2Y.csv", "value", R), ("bce", "ecb_politica/tassi_bce.csv", "deposit_facility", R)]
    + [(f"jgb{k}", f"mof_japan/jgb_{k}Y.csv", "value", R) for k in (2, 10, 30)] + [("mutui", "fred/MORTGAGE30US.csv", "value", R), ("premio_termine", "nyfed_modelli/acm_term_premium.csv", "tp_10y", R)],
    "aspettative": [("infl_att5", "treasury_curve/spread.csv", "breakeven_5y", R), ("infl_att10", "treasury_curve/spread.csv", "breakeven_10y", R), ("infl_att5_5", "treasury_curve/spread.csv", "breakeven_5y5y", R)]
    + [("tasso_atteso2", "nyfed_modelli/acm_term_premium.csv", "expected_rate_2y", R)]
    + [(f"sce_{k}", f"nyfed_sce/{f}.csv", "value", R) for k, f in (("infl1", "infl_1y"), ("infl3", "infl_3y"), ("borsa", "stocks_higher_prob"), ("disocc", "unemp_higher_prob"), ("tassi", "rates_higher_prob"), ("debito", "gov_debt_growth"), ("case", "home_price_1y"))]
    + [("michigan", "fred/UMCSENT.csv", "value", R), ("michigan_infl", "fred/MICH.csv", "value", R), ("cleveland1", "fred/EXPINF1YR.csv", "value", R), ("cleveland10", "fred/EXPINF10YR.csv", "value", R), ("recessione", "fred/RECPROUSM156N.csv", "value", R)],
    "liquidità": [(f"fed_{k}", "fed_board/h41_liquidita.csv", k, P) for k in ("total_assets", "reserves", "net_liquidity", "tga")] + [("fed_rrp", "fed_board/h41_liquidita.csv", "on_rrp", I), ("fed_prestiti", "fed_board/h41_liquidita.csv", "loans", I)]
    + [("eurosistema", "ecb_politica/eurosistema_attivo.csv", "value", P), ("banca_giappone", "fred/JPNASSETS.csv", "value", P), ("m2_euro", "ecb_bsi/m2_area_euro.csv", "value", P), ("debito_usa", "treasury/debt_to_penny.csv", "total", P)]
    + [("stablecoin", "defillama/stablecoins_total.csv", "value", P), ("usdt", "defillama/stablecoin_USDT.csv", "value", P), ("nfci", "fred/NFCI.csv", "value", R), ("stress_stl", "fred/STLFSI4.csv", "value", R), ("prestiti", "fred/TOTLL.csv", "value", P)],
    "politica e notizie": [("epu", "fred/USEPUINDXD.csv", "value", "notizie"), ("epu_borsa", "fred/WLEMUINDXD.csv", "value", "notizie"), ("gpr", "altri/geopolitical_risk_daily.csv", "GPRD", "notizie"), ("gpr_atti", "altri/geopolitical_risk_daily.csv", "GPRD_ACT", "notizie"),
                           ("gpr_minacce", "altri/geopolitical_risk_daily.csv", "GPRD_THREAT", "notizie"), ("epu_mondo", "fred/GEPUCURRENT.csv", "value", I), ("epu_europa", "fred/EUEPUINDXM.csv", "value", I)]
    + [(f"wiki_{k}", "wikimedia/temi_inglese.csv", k, "notizie") for k in ("recession", "inflation", "federal_reserve", "gold", "tether", "ethereum")],
    "sentiment e attenzione": [("paura", "alternative_me/fear_greed.csv", "value", R), ("wiki_btc", "wikimedia/bitcoin_10_lingue.csv", "total", "notizie"), ("wiki_btc_en", "altri/wikipedia_en_Bitcoin.csv", "value", "notizie"), ("wiki_cripto", "altri/wikipedia_en_Cryptocurrency.csv", "value", "notizie")],
    "on-chain": [(k.lower(), f"coinmetrics/{k}.csv", "value", "attività") for k in ("AdrActCnt", "TxCnt", "TxTfrCnt", "AdrBalCnt", "FeeTotNtv", "HashRate", "volume_reported_spot_usd_1d")] + [("mvrv_cm", "coinmetrics/CapMVRVCur.csv", "value", I)],
    "altre cripto": yahoo("ETH-USD", "LTC-USD", "XRP-USD", "DOGE-USD", "MSTR", "GBTC", "MARA", "RIOT", "BTC_F")
    + [("dom_btc", "cmc_global/dominance.csv", "btc_dom", R), ("dom_eth", "cmc_global/dominance.csv", "eth_dom", R), ("dom_stable", "cmc_global/dominance.csv", "stable_dom", R), ("mcap_alt", "cmc_global/dominance.csv", "alt_mcap", P)],
    "controllo": [("sole", "placebo/sunspots_daily.csv", "value", R), ("luna", "placebo/moon_phase.csv", "value", "ciclico"), ("caldo_texas", "noaa/texas_temperature.csv", "tavg_texas", R)],
}
COT = {"lev_money": ("cme_bitcoin", "nasdaq_mini", "sp500_emini", "russell_mini", "vix", "dxy", "eur", "cme_jpy", "gbp", "chf", "fed_funds", "sofr_3m", "ust_2y", "ust_5y", "ust_10y", "ust_bond"),
       "m_money": ("gold", "silver", "copper", "platinum", "wti", "natgas", "corn", "soybeans", "wheat")}
GESTORI = ("cme_bitcoin", "nasdaq_mini", "sp500_emini", "ust_10y", "eur", "vix")
ALFRED = {"M2SL": "crescita", "CPIAUCSL": "crescita", "CPILFESL": "crescita", "PCEPILFE": "crescita", "INDPRO": "crescita", "RSAFS": "crescita", "PAYEMS": "crescita", "UNRATE": "differenza", "ICSA": "sussidi", "GDPC1": "trimestrale"}
INSEDIAMENTI = pd.to_datetime(["2009-01-20", "2013-01-20", "2017-01-20", "2021-01-20", "2025-01-20", "2029-01-20"], utc=True)
REPUBBLICANI = {2017, 2025}


# ---------------------------------------------------------------- lettura
@lru_cache(maxsize=None)
def _file(f: str) -> pd.DataFrame:
    return pit.load_pit(f, allow=TUTTI, unverified_time="end_of_day")


def stato(f: str) -> str:
    return pit._status_of(f)


def nota(f: str, colonna: str, indice: pd.DatetimeIndex) -> pd.Series:
    """A ogni chiusura l'ultimo valore già uscito. Una serie ferma da più di 120 giorni non vale più."""
    s = _file(f)[["available_at", "date", colonna]].dropna()
    s = s.sort_values(["available_at", "date"], kind="stable").drop_duplicates("available_at", keep="last")
    x = pd.Series(s[colonna].to_numpy(float), pd.DatetimeIndex(s["available_at"]).astype(indice.dtype))
    return pd.Series(pd.merge_asof(pd.DataFrame(index=indice), x.rename("x").to_frame(), left_index=True, right_index=True, tolerance=FERMA)["x"].to_numpy(), indice)


def impronta(f: str, fine: pd.Timestamp) -> dict:
    """Impronta delle sole righe già uscite alla fine del campione."""
    d = _file(f)
    d = d[d["available_at"] <= fine]
    return {"stato": stato(f), "righe": len(d), "sha256": hashlib.sha256(d.to_csv(index=False, float_format="%.10g", lineterminator="\n").encode()).hexdigest()}


# ---------------------------------------------------------------- trasformazioni
def trasforma(k: str, x: pd.Series, tipo: str) -> dict[str, pd.Series]:
    """Le stesse per tutte le serie dello stesso tipo, fissate prima."""
    if tipo == "ciclico":
        return {k: x}
    x = x.ffill()                                                              # un buco tiene l'ultimo valore noto
    m365 = x.rolling(365, min_periods=250).mean()
    if tipo == R:
        return {f"{k}": x, f"{k}_28": x.diff(28), f"{k}_91": x.diff(91), f"{k}_anno": x - m365}
    if tipo == Q:
        return {f"{k}": x, f"{k}_28": x.diff(28), f"{k}_anno": x - m365}
    if tipo == "notizie":
        v = x.clip(lower=0) + 1
        a, b, c, e = (v.rolling(n, min_periods=n).mean() for n in (7, 30, 90, 365))
        return {f"{k}": np.log(b), f"{k}_7_90": np.log(a / c), f"{k}_30_365": np.log(b / e)}
    v = np.log(x.where(x > 0) if tipo != I else x.clip(lower=1) if (x == 0).any() else x)      # reverse repo e prestiti della Fed possono valere zero
    if tipo == "attività":
        a, b = v.rolling(7).mean(), v.rolling(28).mean()
        return {f"{k}_28": a.diff(28), f"{k}_91": b.diff(91), f"{k}_anno": a - v.rolling(365, min_periods=250).mean()}
    o = {f"{k}_28": v.diff(28), f"{k}_91": v.diff(91), f"{k}_anno": v - np.log(m365)}
    return o | ({f"{k}": v} if tipo == I else {})


def macro(serie: str, modo: str, indice: pd.DatetimeIndex) -> dict[str, pd.Series]:
    """Variazioni calcolate a ogni uscita con le sole cifre in vigore quel giorno (versioni ALFRED)."""
    v = _file(f"alfred/{serie}_vintages.csv").sort_values(["available_at", "date"], kind="stable")
    uscite, out = v["available_at"].drop_duplicates().to_numpy(), []
    for u in uscite:
        s = v[v["available_at"] <= u].drop_duplicates("date", keep="last").set_index("date")["value"].sort_index()
        n = {"trimestrale": 4, "sussidi": 52}.get(modo, 12)
        if len(s) <= n + 4:
            continue
        x = s.to_numpy(float)
        if modo == "differenza":
            r = x[-1] - x[-4], x[-1] - x[-1 - n]
        elif modo == "sussidi":
            r = np.log(x[-4:].mean() / x[-13:].mean()), np.log(x[-4:].mean() / x[-4 - n:-n].mean())
        else:
            b = 1 if modo == "trimestrale" else 3
            r = np.log(x[-1] / x[-1 - b]) * n / b, np.log(x[-1] / x[-1 - n])
        out.append((u, *r))
    d = pd.DataFrame(out, columns=["u", "breve", "anno"]).set_index("u")
    d["accelera"] = d["breve"] - d["anno"]
    d.index = pd.DatetimeIndex(d.index).tz_localize("UTC") if pd.DatetimeIndex(d.index).tz is None else pd.DatetimeIndex(d.index)
    d.index = d.index.astype(indice.dtype)
    z = pd.merge_asof(pd.DataFrame(index=indice), d, left_index=True, right_index=True, tolerance=pd.Timedelta(days=250))
    return {f"{serie.lower()}_{c}": z[c] for c in d}


# ---------------------------------------------------------------- calendario, politica, modelli
def calendario(indice: pd.DatetimeIndex) -> pd.DataFrame:
    """Date note in anticipo: stagione, FOMC, mandato presidenziale USA, halving."""
    giorno = indice - pd.Timedelta(days=1)
    a = 2 * np.pi * giorno.dayofyear.to_numpy() / 365.25
    f = pd.to_datetime(pd.read_csv(pit.ROOT / "eventi" / "fomc_meetings.csv")["available_at"], utc=True).to_numpy()
    t = indice.to_numpy()
    j = np.searchsorted(f, t, side="right")
    ore = np.timedelta64(1, "D")
    k = INSEDIAMENTI.searchsorted(indice, side="right") - 1
    m = np.array([(x - INSEDIAMENTI[i]).days / 1461 for x, i in zip(indice, k)])
    return pd.DataFrame({"stagione_sen": np.sin(a), "stagione_cos": np.cos(a), "novembre_aprile": np.isin(giorno.month, (11, 12, 1, 2, 3, 4)).astype(float), "fine_mese": (giorno.days_in_month - giorno.day).to_numpy(float),
                         "giorni_da_fomc": (t - f[np.maximum(j - 1, 0)]) / ore, "giorni_a_fomc": (f[np.minimum(j, len(f) - 1)] - t) / ore,
                         "mandato_sen": np.sin(2 * np.pi * m), "mandato_cos": np.cos(2 * np.pi * m), "anno_elezioni": (m >= 0.75).astype(float), "presidente_repubblicano": np.isin(INSEDIAMENTI.year.to_numpy()[k], list(REPUBBLICANI)).astype(float)}, index=indice)


def residuo(y: pd.Series, x: pd.Series, minimo: int = 730) -> pd.Series:
    """Quanto y sta sopra la retta su x, stimata ogni giorno sul solo passato."""
    ok = (y.notna() & x.notna()).to_numpy()
    a, b = np.where(ok, x, 0.0), np.where(ok, y, 0.0)
    n, sx, sy, sxx, sxy = (np.cumsum(v) for v in (ok.astype(float), a, b, a * a, a * b))
    with np.errstate(invalid="ignore", divide="ignore"):
        q = (n * sxy - sx * sy) / (n * sxx - sx**2)
        return pd.Series(np.where(ok & (n >= minimo), b - (sy - q * sx) / n - q * a, np.nan), y.index)


def modelli(c: pd.Series) -> pd.DataFrame:
    """Scarto del prezzo da Power Law, Rainbow, Stock-to-Flow, regressione sull'hash rate (difficoltà) e sugli indirizzi attivi (Metcalfe). Il prezzo realizzato è l'MVRV, la media a 200 giorni sta nella tecnica."""
    lc, i = np.log(c), c.index
    giorni = pd.Series(np.log((i - pd.Timestamp("2009-01-03", tz="UTC")).days.to_numpy(float)), i)
    X = {"power_law": residuo(lc, giorni)}
    X["rainbow"] = X["power_law"] / X["power_law"].expanding(365).std()
    monete, emesse = nota("coinmetrics/SplyCur.csv", "value", i), nota("coinmetrics/IssTotNtv.csv", "value", i).rolling(28).mean() * 365
    X["stock_to_flow"] = residuo(lc, np.log(monete / emesse))
    X["difficolta"] = residuo(lc, np.log(nota("coinmetrics/HashRate.csv", "value", i).rolling(28).mean()))
    X["metcalfe"] = residuo(lc, np.log(nota("coinmetrics/AdrActCnt.csv", "value", i).rolling(28).mean()))
    X["puell_cm"] = np.log((emesse / 365 * c) / (emesse / 365 * c).rolling(365).mean())
    h = nota("coinmetrics/HashRate.csv", "value", i)
    X["hash_ribbon"] = np.log(h.rolling(30).mean() / h.rolling(60).mean())
    X["scambi_su_valore"] = np.log(nota("coinmetrics/volume_reported_spot_usd_1d.csv", "value", i).rolling(28).mean() / (monete * c))
    return pd.DataFrame(X, index=i)


def rapporti(c: pd.Series) -> dict[str, tuple[str, pd.Series, str]]:
    """Coppie seguite dai trader: credito contro Treasury, rame contro oro, VIX a 1 e 3 mesi, ether contro bitcoin e simili."""
    i = c.index
    y = lambda t: nota(f"yahoo/{t}.csv", "close", i)  # noqa: E731
    tc = lambda f, k: nota(f"treasury_curve/{f}.csv", k, i)  # noqa: E731
    effr = nota("nyfed_mercati/effr.csv", "value", i)
    return {"hyg_ief": ("obbligazioni", y("HYG") / y("IEF"), P), "lqd_ief": ("obbligazioni", y("LQD") / y("IEF"), P), "rame_oro": ("oro e materie prime", y("HG_F") / y("GC_F"), P), "oro_argento": ("oro e materie prime", y("GC_F") / y("SI_F"), P),
            "borsa_oro": ("azioni USA", y("_GSPC") / y("GC_F"), P), "ndx_spx": ("azioni USA", y("_NDX") / y("_GSPC"), P), "rut_spx": ("azioni USA", y("_RUT") / y("_GSPC"), P), "emergenti_spx": ("azioni mondo", y("EEM") / y("_GSPC"), P),
            "vix_curva": ("volatilità attesa", np.log(y("_VIX") / y("_VIX3M")), R), "eth_btc": ("altre cripto", y("ETH-USD") / c, P), "mstr_btc": ("altre cripto", y("MSTR") / c, P), "gbtc_btc": ("altre cripto", y("GBTC") / c, P), "oro_btc": ("oro e materie prime", c / y("GC_F"), P),
            "fed_attesa1": ("aspettative", tc("nominale", "y1") - effr, R), "fed_attesa2": ("aspettative", tc("nominale", "y2") - effr, R), "usa_giappone": ("tassi", tc("nominale", "y10") - nota("mof_japan/jgb_10Y.csv", "value", i), R), "usa_germania": ("tassi", tc("nominale", "y10") - nota("bundesbank/bund_10y.csv", "value", i), R),
            "sofr_effr": ("liquidità", nota("nyfed_mercati/sofr.csv", "value", i) - effr, R)}


def derivati(c: pd.Series) -> pd.DataFrame:
    """Funding, open interest e conti long/short di Binance (archivio pubblico), base del future CME."""
    i, X = c.index, {}
    f = _file("binance/funding_btcusdt.csv")
    g = f.assign(giorno=f["available_at"].dt.ceil("D")).groupby("giorno")["funding_rate"].sum()
    g.index = g.index.astype(i.dtype)
    g = g.reindex(i)
    X |= {f"funding{n}": g.rolling(n, min_periods=n).sum() for n in (7, 30, 90)}
    oi = nota("binance/metrics_btcusdt_4h.csv", "open_interest_btc", i)
    X |= {"oi_7": np.log(oi).diff(7), "oi_28": np.log(oi).diff(28), "oi_anno": np.log(oi / oi.rolling(365, min_periods=250).mean())}
    for k, v in (("conti_ls", "account_ls_ratio"), ("grandi_conti_ls", "top_trader_account_ls_ratio"), ("grandi_posizioni_ls", "top_trader_position_ls_ratio"), ("taker", "taker_buy_sell_ratio_mean")):
        x = np.log(nota("binance/metrics_btcusdt_4h.csv", v, i))
        X |= {k: x.rolling(7).mean(), f"{k}_90": x.rolling(7).mean() - x.rolling(90).mean()}
    X["base_cme"] = np.log(nota("yahoo/BTC_F.csv", "close", i) / c).rolling(28).mean()
    return pd.DataFrame(X, index=i)


def legami(c: pd.Series) -> pd.DataFrame:
    """Quanto Bitcoin si muove insieme agli altri mercati: correlazione a 180 giorni dei rendimenti settimanali."""
    r = np.log(c).diff(7)
    return pd.DataFrame({f"corr_{k}": r.rolling(180).corr(np.log(nota(f"yahoo/{t}.csv", "close", c.index)).diff(7)) for k, t in (("spx", "_GSPC"), ("ndx", "_NDX"), ("oro", "GC_F"), ("dxy", "DX-Y.NYB"), ("tlt", "TLT"), ("vix", "_VIX"))}, index=c.index)


# ---------------------------------------------------------------- tutto
def tabella(c: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """c: chiusure di Bitcoin. Ritorna i valori (chiusure x indicatori) e la scheda: famiglia, file, se il dato è quello di allora."""
    i, X, S = c.index, {}, []

    def metti(famiglia: str, colonne, file: str, pulito: bool) -> None:
        for k, v in dict(colonne).items():
            if k in X:
                raise ValueError(f"Nome doppio: {k}")
            X[k] = v
            S.append({"indicatore": k, "famiglia": famiglia, "file": file, "di_allora": pulito})

    for fam, voci in FAMIGLIE.items():
        for k, f, col, tipo in voci:
            metti(fam, trasforma(k, nota(f, col, i), tipo), f, stato(f) == "ok")
    for gruppo, mercati in COT.items():
        for m in mercati:
            f = f"cftc/cot_{m}.csv"
            corto = f"{gruppo}_positions_short" + ("_all" if gruppo == "m_money" else "")
            lungo = f"{gruppo}_positions_long" + ("_all" if gruppo == "m_money" else "")
            oi = nota(f, "open_interest_all", i)
            metti("posizioni COT", trasforma(f"cot_{m}", (nota(f, lungo, i) - nota(f, corto, i)) / oi, Q), f, True)
            if m in GESTORI:
                metti("posizioni COT", trasforma(f"cot_{m}_gestori", (nota(f, "asset_mgr_positions_long", i) - nota(f, "asset_mgr_positions_short", i)) / oi, Q), f, True)
    for s, modo in ALFRED.items():
        metti("economia", macro(s, modo, i), f"alfred/{s}_vintages.csv", True)
    for k, (fam, x, tipo) in rapporti(c).items():
        metti(fam, trasforma(k, x, tipo), "rapporto tra serie già elencate", True)
    b = np.sort(_file("altri/fdic_bank_failures.csv")["available_at"].dropna().dt.tz_convert(None).to_numpy())
    t = i.tz_convert(None).to_numpy()
    metti("politica e notizie", {"fallimenti_banche": np.log1p(np.searchsorted(b, t, side="right") - np.searchsorted(b, t - np.timedelta64(91, "D"), side="right"))}, "altri/fdic_bank_failures.csv", True)
    cal = calendario(i)
    politica = [k for k in cal if k.startswith(("mandato", "anno_el", "presid"))]
    metti("politica e notizie", cal[politica], "calendario", True)
    metti("stagione e calendario", cal.drop(columns=politica), "eventi/fomc_meetings.csv", True)
    metti("modelli di prezzo", modelli(c), "coinmetrics/*", False)
    metti("derivati", derivati(c), "binance/*", True)
    metti("legami con altri mercati", legami(c), "yahoo/*", True)
    return pd.DataFrame(X, index=i).replace([np.inf, -np.inf], np.nan).ffill(), pd.DataFrame(S)
