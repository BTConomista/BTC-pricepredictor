"""Backtest V3: tutto quello che si sa alla chiusura t, come numeri (per i modelli) e come condizioni sì/no (per le regole).

Usa solo candele fino a t e, per i dati ufficiali, solo valori con `available_at` <= t.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "v2"), str(Path(__file__).resolve().parent.parent)]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import dati  # noqa: E402

BASE = dati.REPO / "analysis" / "backtest-v3"
ORIZZONTI = (1, 3, 7, 14, 30, 60, 90, 180, 365)
HALVING = pd.to_datetime(["2012-11-28", "2016-07-09", "2020-05-11", "2024-04-20"], utc=True) + pd.Timedelta(days=1)   # noti a fine giornata
GENESI = pd.Timestamp("2009-01-03", tz="UTC")
FINE = pd.Timestamp(dati.ULTIMO_GIORNO, tz="UTC") + pd.Timedelta(days=1)
UFFICIALI = {"nominale": "treasury_curve/nominale.csv", "reale": "treasury_curve/reale.csv", "dollaro": "fed_board/h10_JRXWTFN_N_B.csv",
             "yen": "fed_board/h10_RXI_N_B_JA.csv", "liquidita": "fed_board/h41_liquidita.csv", "cot": "cftc/cot_cme_bitcoin.csv"}


# ---------------------------------------------------------------- dati ufficiali (pubblico dominio USA)
def _taglia(f: Path) -> bytes:
    """Solo le righe già pubblicate al cutoff, testo originale."""
    d = pd.read_csv(f, dtype=str)
    return d[pd.to_datetime(d["available_at"], utc=True) <= FINE].to_csv(index=False, lineterminator="\n").encode()


def impronte() -> dict[str, str]:
    return {k: hashlib.sha256(_taglia(dati.REPO / "data" / "external" / f)).hexdigest() for k, f in UFFICIALI.items()}


def ufficiali(indice: pd.DatetimeIndex) -> pd.DataFrame:
    """Serie ufficiali allineate alle chiusure con merge all'indietro su `available_at`. Rifiuta file diversi dal registro."""
    import io
    reg = json.loads((BASE / "fonti.json").read_text())["ufficiali"]
    out = pd.DataFrame(index=indice)
    for k, f in UFFICIALI.items():
        raw = _taglia(dati.REPO / "data" / "external" / f)
        if hashlib.sha256(raw).hexdigest() != reg[k]["sha256"]:
            raise dati.E.InputNotCleared(f"{f}: contenuto diverso dal registro")
        out = out.join(allinea(pd.read_csv(io.BytesIO(raw)), indice).add_prefix(k + "_"))
    return out


def allinea(d: pd.DataFrame, indice: pd.DatetimeIndex) -> pd.DataFrame:
    """A ogni chiusura, l'ultimo valore già uscito. Più vecchio di 21 giorni = mancante."""
    d = d.sort_values(["available_at", "date"], kind="stable")
    d.index = pd.to_datetime(d.pop("available_at"), utc=True).astype(indice.dtype)
    d = d.drop(columns=["date", "release_time_verified", "release_uncertain"], errors="ignore").astype(float)
    return pd.merge_asof(pd.DataFrame(index=indice), d[~d.index.duplicated(keep="last")], left_index=True, right_index=True, tolerance=pd.Timedelta(days=21))


# ---------------------------------------------------------------- caratteristiche numeriche
def rsi(c: pd.Series, n: int) -> pd.Series:
    x = c.diff()
    su, giu = (v.ewm(alpha=1 / n, adjust=False, min_periods=n).mean() for v in (x.clip(lower=0), -x.clip(upper=0)))
    return 100 * su / (su + giu)


def serie_segno(r: np.ndarray) -> np.ndarray:
    """Giorni consecutivi con lo stesso segno: +3 = tre rialzi di fila."""
    s, out = np.sign(np.nan_to_num(r)), np.zeros(len(r))
    for i in range(1, len(r)):
        out[i] = out[i - 1] + s[i] if s[i] and s[i] == np.sign(out[i - 1]) else s[i]
    return out


def residuo_power_law(c: pd.Series, minimo: int = 800) -> pd.Series:
    """log10(prezzo) meno la retta su log10(giorni dal blocco genesi), stimata ogni giorno sul solo passato."""
    x, y = np.log10((c.index - GENESI).days.to_numpy(float)), np.log10(c.to_numpy())
    n = np.arange(1, len(c) + 1)
    sx, sy, sxx, sxy = (np.cumsum(v) for v in (x, y, x * x, x * y))
    with np.errstate(invalid="ignore", divide="ignore"):
        b = (n * sxy - sx * sy) / (n * sxx - sx**2)
    r = pd.Series(y - (sy - b * sx) / n - b * x, c.index)
    return r.where(n >= minimo)


def fase(indice: pd.DatetimeIndex) -> np.ndarray:
    """Giorni dall'ultimo halving già avvenuto. NaN prima del primo."""
    k = HALVING.searchsorted(indice, side="right") - 1
    g = np.array([(t - HALVING[i]).days if i >= 0 else np.nan for t, i in zip(indice, k)], float)
    return g


def caratteristiche(d: pd.DataFrame, uff: pd.DataFrame | None = None) -> pd.DataFrame:
    c, h, l = d["close"], d["high"], d["low"]
    lc = np.log(c)
    r = lc.diff()
    X = {}
    rv = {n: np.sqrt((r**2).rolling(n).mean()) for n in (7, 30, 365)}
    for n in (1, 2, 3, 7, 14, 30, 60, 90, 180, 365):
        X[f"mom{n}"] = (lc - lc.shift(n)) / (rv[30] * np.sqrt(n))
    sma = {n: c.rolling(n).mean() for n in (7, 10, 20, 30, 50, 100, 111, 200, 350, 1400)}
    for n in (7, 20, 50, 100, 200, 350, 1400):
        X[f"sma{n}"] = np.log(c / sma[n])
    for a, b in ((10, 30), (20, 50), (50, 200)):
        X[f"inc{a}_{b}"] = np.log(sma[a] / sma[b])
    X["pi"] = np.log(sma[111] / (2 * sma[350]))
    for n in (7, 14, 30):
        X[f"rsi{n}"] = rsi(c, n)
    X["rsi98"] = rsi(c, 98)                                                    # RSI a 14 settimane
    for n in (20, 50):
        X[f"z{n}"] = (c - sma[n]) / c.rolling(n).std()
    macd = lc.ewm(span=12, adjust=False, min_periods=26).mean() - lc.ewm(span=26, adjust=False, min_periods=26).mean()
    X["macd"] = macd - macd.ewm(span=9, adjust=False, min_periods=9).mean()
    X["vol30"], X["vol7_30"], X["vol30_365"] = np.log(rv[30]), np.log(rv[7] / rv[30]), np.log(rv[30] / rv[365])
    X["vol30_rango"] = rv[30].rolling(730, min_periods=365).rank(pct=True)
    ath = h.cummax()
    X["dd"] = c / ath - 1
    nuovo = (h >= ath).to_numpy()
    X["g_ath"] = pd.Series(np.arange(len(c)) - np.maximum.accumulate(np.where(nuovo, np.arange(len(c)), 0)), c.index).astype(float)
    for n in (20, 55, 90, 365):
        a, b = h.rolling(n).max(), l.rolling(n).min()
        X[f"pos{n}"] = (c - b) / (a - b)
        X[f"rott{n}"] = np.where(c > a.shift(1), 1.0, np.where(c < b.shift(1), -1.0, 0.0)) * np.where(a.shift(1).notna(), 1, np.nan)
        X[f"dsu{n}"], X[f"dgiu{n}"] = np.log(a / c), np.log(c / b)
    X["striscia"] = serie_segno(r.to_numpy())
    X["chiusura_barra"] = (c - l) / (h - l).where(h > l)
    tr = np.maximum(h, c.shift(1)) - np.minimum(l, c.shift(1))
    X["ampiezza"] = tr / tr.rolling(14).mean().shift(1)
    X["interna"] = ((h < h.shift(1)) & (l > l.shift(1))).astype(float)
    g = c.index - pd.Timedelta(days=1)                                         # il giorno appena chiuso
    X["sett"], X["mese"], X["g_mese"] = g.dayofweek.astype(float), g.month.astype(float), g.day.astype(float)
    X["fine_mese"] = g.days_in_month.astype(float) - X["g_mese"]
    X["fase"] = fase(c.index)
    X["pl"] = residuo_power_law(c)
    X = pd.DataFrame(X, index=c.index)
    if uff is not None:
        u = uff.reindex(c.index)
        X["usd30"], X["usd90"] = np.log(u["dollaro_value"]).diff(30), np.log(u["dollaro_value"]).diff(90)
        X["yen30"] = np.log(u["yen_value"]).diff(30)
        X["t10_30"], X["t10_90"] = u["nominale_y10"].diff(30), u["nominale_y10"].diff(90)
        X["t2_90"], X["m3_180"] = u["nominale_y2"].diff(90), u["nominale_m3"].diff(180)
        X["reale90"], X["reale"] = u["reale_y10"].diff(90), u["reale_y10"]
        X["curva"], X["curva90"] = u["nominale_y10"] - u["nominale_y2"], (u["nominale_y10"] - u["nominale_y2"]).diff(90)
        X["liq28"], X["liq91"] = np.log(u["liquidita_net_liquidity"]).diff(28), np.log(u["liquidita_net_liquidity"]).diff(91)
        oi = u["cot_open_interest_all"]
        X["cot_leva"] = (u["cot_lev_money_positions_long"] - u["cot_lev_money_positions_short"]) / oi
        X["cot_gestori"] = (u["cot_asset_mgr_positions_long"] - u["cot_asset_mgr_positions_short"]) / oi
        X["cot_leva28"], X["cot_gestori28"] = X["cot_leva"].diff(28), X["cot_gestori"].diff(28)
    return X.replace([np.inf, -np.inf], np.nan)


PER_MODELLI = ["mom1", "mom3", "mom7", "mom14", "mom30", "mom60", "mom90", "mom180", "mom365", "sma7", "sma20", "sma50", "sma100", "sma200", "sma350",
               "inc10_30", "inc20_50", "inc50_200", "rsi7", "rsi14", "rsi30", "rsi98", "z20", "z50", "macd", "vol30", "vol7_30", "vol30_365", "dd", "g_ath",
               "pos20", "pos90", "pos365", "dsu20", "dgiu20", "dsu90", "dgiu90", "striscia", "chiusura_barra", "ampiezza", "fase", "pl"]
PER_MODELLI_UFF = ["usd30", "usd90", "yen30", "t10_30", "t10_90", "t2_90", "m3_180", "reale90", "reale", "curva", "curva90", "liq28", "liq91",
                   "cot_leva", "cot_gestori", "cot_leva28", "cot_gestori28"]


# ---------------------------------------------------------------- condizioni sì/no
def condizioni(X: pd.DataFrame) -> pd.DataFrame:
    """Soglie tonde e note, fissate prima. NaN = condizione falsa."""
    C = {}
    due = lambda nome, x, s=0.0: C.update({f"{nome} > {s:g}": x > s, f"{nome} <= {s:g}": x <= s})  # noqa: E731
    for n in (1, 3, 7, 14, 30, 60, 90, 180, 365):
        due(f"rendimento {n}g", X[f"mom{n}"])
    for n in (7, 20, 50, 100, 200, 350, 1400):
        due(f"distanza SMA{n}", X[f"sma{n}"])
    for a, b in ((10, 30), (20, 50), (50, 200)):
        due(f"SMA{a}/SMA{b}", X[f"inc{a}_{b}"])
    due("MACD", X["macd"])
    C |= {"RSI14 < 30": X["rsi14"] < 30, "RSI14 30-50": X["rsi14"].between(30, 50), "RSI14 50-70": X["rsi14"].between(50, 70, inclusive="right"), "RSI14 > 70": X["rsi14"] > 70,
          "RSI7 < 20": X["rsi7"] < 20, "RSI7 > 80": X["rsi7"] > 80, "RSI 14 sett < 45": X["rsi98"] < 45, "RSI 14 sett > 65": X["rsi98"] > 65,
          "Bollinger20 > 2": X["z20"] > 2, "Bollinger20 < -2": X["z20"] < -2, "Bollinger50 > 2": X["z50"] > 2, "Bollinger50 < -2": X["z50"] < -2,
          "ribasso da ATH < 5%": X["dd"] > -0.05, "ribasso 5-20%": X["dd"].between(-0.2, -0.05), "ribasso 20-50%": X["dd"].between(-0.5, -0.2, inclusive="left"), "ribasso > 50%": X["dd"] < -0.5,
          "ATH da < 30g": X["g_ath"] < 30, "ATH da 30-180g": X["g_ath"].between(30, 180), "ATH da 181-365g": X["g_ath"].between(181, 365), "ATH da > 365g": X["g_ath"] > 365}
    for n in (20, 55):
        C |= {f"rottura massimo {n}g": X[f"rott{n}"] > 0, f"rottura minimo {n}g": X[f"rott{n}"] < 0}
    for n in (90, 365):
        C |= {f"quinto alto del range {n}g": X[f"pos{n}"] > 0.8, f"quinto basso del range {n}g": X[f"pos{n}"] < 0.2}
    C |= {"entro 3% dalla resistenza 90g": X["dsu90"] < 0.03, "entro 3% dal supporto 90g": X["dgiu90"] < 0.03,
          "entro 3% dalla resistenza 20g": X["dsu20"] < 0.03, "entro 3% dal supporto 20g": X["dgiu20"] < 0.03,
          "vol7 > vol30": X["vol7_30"] > 0, "vol7 < metà vol30": X["vol7_30"] < np.log(0.5), "vol30 nel terzo basso": X["vol30_rango"] < 1 / 3, "vol30 nel terzo alto": X["vol30_rango"] > 2 / 3,
          "3+ rialzi di fila": X["striscia"] >= 3, "5+ rialzi di fila": X["striscia"] >= 5, "3+ ribassi di fila": X["striscia"] <= -3, "5+ ribassi di fila": X["striscia"] <= -5,
          "barra ampia rialzista": (X["ampiezza"] > 2) & (X["mom1"] > 0), "barra ampia ribassista": (X["ampiezza"] > 2) & (X["mom1"] < 0),
          "chiusura nel quinto alto": X["chiusura_barra"] > 0.8, "chiusura nel quinto basso": X["chiusura_barra"] < 0.2, "barra interna": X["interna"] > 0,
          "ultimi 3 giorni del mese": X["fine_mese"] < 3, "primi 3 giorni del mese": X["g_mese"] <= 3,
          "Mayer < 0.8": X["sma200"] < np.log(0.8), "Mayer 1-1.5": X["sma200"].between(0, np.log(1.5)), "Mayer > 1.5": X["sma200"] > np.log(1.5), "Mayer > 2.4": X["sma200"] > np.log(2.4),
          "Pi Cycle attivo": X["pi"] > 0, "sotto Power Law": X["pl"] < 0, "sopra Power Law": X["pl"] >= 0, "molto sotto Power Law (< -0.2)": X["pl"] < -0.2, "molto sopra Power Law (> 0.3)": X["pl"] > 0.3}
    for i, g in enumerate(("lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica")):
        C[f"giorno chiuso: {g}"] = X["sett"] == i
    for i in range(4):
        C[f"trimestre {i + 1}"] = (X["mese"] - 1) // 3 == i
    for i in range(8):
        C[f"halving: semestre {i + 1}"] = (X["fase"] >= 182.5 * i) & ((X["fase"] < 182.5 * (i + 1)) | (i == 7))
    if "usd30" in X:
        for k, n in (("usd30", "dollaro 30g"), ("usd90", "dollaro 90g"), ("yen30", "dollaro/yen 30g"), ("t10_90", "decennale USA 90g"), ("t2_90", "2 anni USA 90g"), ("m3_180", "tassi a 3 mesi 180g"),
                     ("reale90", "tasso reale 90g"), ("curva", "curva 2-10"), ("liq28", "liquidità netta Fed 28g"), ("liq91", "liquidità netta Fed 91g"), ("cot_leva28", "COT fondi a leva 28g"), ("cot_gestori28", "COT gestori 28g")):
            due(n, X[k])
        C |= {"tasso reale > 1%": X["reale"] > 1, "tasso reale < 0": X["reale"] < 0}
    return pd.DataFrame(C, index=X.index).fillna(False).astype(bool)


def esito(c: np.ndarray, h: int) -> np.ndarray:
    """1 = chiusura a t+h più alta, 0 = non più alta, NaN = non ancora matura."""
    y = np.full(len(c), np.nan)
    y[:-h] = c[h:] > c[:-h]
    return y


def segno_casuale(d: pd.DataFrame, seme: int) -> pd.DataFrame:
    """Mercato finto senza direzione prevedibile: stessi giorni, stessa volatilità, stessa deriva media, segno di ogni scarto tirato a sorte."""
    g = np.random.default_rng(seme)
    lc = np.log(d["close"].to_numpy())
    r = np.diff(lc)
    s = np.r_[1.0, g.choice([-1.0, 1.0], len(r))]
    m = r.mean()
    x = lc[0] + np.r_[0.0, np.cumsum(m + s[1:] * (r - m))]
    o, h, l = (np.log(d[k].to_numpy()) - lc for k in ("open", "high", "low"))
    return pd.DataFrame({"open": np.exp(x + s * o), "high": np.exp(x + np.where(s > 0, h, -l)), "low": np.exp(x + np.where(s > 0, l, -h)), "close": np.exp(x)}, index=d.index)
