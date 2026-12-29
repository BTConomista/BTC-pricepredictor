"""Backtest V7, A: le candele orarie di Bitcoin. Segnali tecnici a 1 e 4 ore, indicatori continui, CVD, ore del giorno, e alberi decisionali che li combinano tutti."""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import comune as C
import numpy as np
import pandas as pd
import talib

import statistica as st
import tecnica as T

ORIZZONTI = (1, 4, 12, 24, 72, 168)
DA, DA_CVD = pd.Timestamp("2015-01-01", tz="UTC"), pd.Timestamp("2018-01-01", tz="UTC")
PERIODI = {"2015-17": (2015, 2017), "2018-20": (2018, 2020), "2021-23": (2021, 2023), "2024-25": (2024, 2025)}
COSTO, ANNO, BLOCCO = 0.002, 8760, 28 * 24
RIPRESA = 2000                                                 # candele lette prima di ogni pezzo, perché medie e inversioni siano già a regime
ALBERI = (1, 4, 24, 168)


def _pezzo(arg) -> pd.DataFrame:
    d, da = arg
    return pd.concat(T.segnali(d).values(), axis=1).iloc[da:].astype(np.float32)


def segnali(d: pd.DataFrame, lungo: int = 8000, processi: int = 4) -> pd.DataFrame:
    """I segnali tecnici di V6 su candele qualunque, a pezzi. Ogni pezzo rilegge le RIPRESA candele precedenti; il primo pezzo che conta comincia dopo la ripresa."""
    x = d.tz_convert(None).tz_localize("UTC")
    pezzi = [(x.iloc[a - RIPRESA:a + lungo], RIPRESA) for a in range(RIPRESA, len(x), lungo)]
    with ProcessPoolExecutor(processi) as e:
        return pd.concat(list(e.map(_pezzo, pezzi)))


def posto(s: pd.Series, n: int = ANNO) -> pd.Series:
    """Posizione tra -1 e +1: il posto che il valore occupa tra quelli dell'ultimo anno."""
    return 2 * s.rolling(n, min_periods=n // 2).rank(pct=True) - 1


def continui(d: pd.DataFrame, b: pd.DataFrame, n_posto: int = ANNO) -> pd.DataFrame:
    """Indicatori continui: d è Bitstamp, b è Binance con gli acquisti aggressivi (taker_buy_volume)."""
    c, v = d["close"], d["volume"]
    lc, H, L, K = np.log(c), *(d[k].to_numpy(float) for k in ("high", "low", "close"))
    X = {f"rendimento_{n}h": lc.diff(n) for n in (1, 2, 4, 8, 12, 24, 48, 72, 168, 336, 720)}
    X |= {f"media_{n}h": lc - np.log(c.rolling(n).mean()) for n in (20, 50, 100, 200, 800)}
    X |= {f"posizione_{n}h": (c - d["low"].rolling(n).min()) / (d["high"].rolling(n).max() - d["low"].rolling(n).min()) for n in (24, 72, 168, 720)}
    adx, giu, su = talib.ADX(H, L, K, 14), talib.MINUS_DI(H, L, K, 14), talib.PLUS_DI(H, L, K, 14)
    alta, _, bassa = talib.BBANDS(K, 20)
    tecnici = {"rsi14": talib.RSI(K, 14), "rsi2": talib.RSI(K, 2), "stocastico": talib.STOCH(H, L, K, 14, 3, 0, 3, 0)[0], "macd": talib.MACD(K)[2] / talib.ATR(H, L, K, 14),
               "cci": talib.CCI(H, L, K, 20), "mfi": talib.MFI(H, L, K, v.to_numpy(float), 14), "adx_segno": adx * np.sign(su - giu), "bande": (K - bassa) / np.where(alta > bassa, alta - bassa, np.nan)}
    X |= {k: pd.Series(x, d.index) for k, x in tecnici.items()}
    ora = d.index.hour
    solito = v.groupby(ora).transform(lambda x: x.shift().rolling(28).mean())
    X["volume_segno"] = np.sign(lc.diff()) * np.log1p(v / solito.where(solito > 0))
    tipico = (d["high"] + d["low"] + c) / 3
    for nome, g in (("giorno", (d.index - pd.Timedelta(hours=1)).floor("D")), ("settimana", (d.index - pd.Timedelta(hours=1)).tz_localize(None).to_period("W-SUN"))):
        X[f"vwap_{nome}"] = lc - np.log((tipico * v).groupby(g).cumsum() / v.groupby(g).cumsum().replace(0, np.nan))
    delta = (2 * b["taker_buy_volume"] - b["volume"]).reindex(d.index)
    volume = b["volume"].reindex(d.index)
    for n in (1, 4, 12, 24, 72, 168, 720):
        X[f"cvd_{n}h"] = delta.rolling(n, min_periods=max(1, int(0.9 * n))).sum() / volume.rolling(n, min_periods=max(1, int(0.9 * n))).sum().replace(0, np.nan)
    X = {k: posto(x, n_posto) for k, x in X.items()}
    X |= {f"divergenza_cvd_{n}h": (X[f"cvd_{n}h"] - X[f"rendimento_{n}h"]) / 2 for n in (24, 72, 168)}      # + = si compra ma il prezzo non sale
    return pd.DataFrame(X, index=d.index)


def orologio(d: pd.DataFrame) -> pd.DataFrame:
    """Ora del giorno e giorno della settimana (compra sempre in quel momento), e direzione della sessione appena finita."""
    ora, giorno = d.index.hour, d.index.dayofweek
    X = {f"ora_{k:02d}": (ora == k).astype(float) for k in range(24)}
    X |= {f"giorno_{n}": ((giorno == k) & (ora == 0)).astype(float) for k, n in enumerate(("lun", "mar", "mer", "gio", "ven", "sab", "dom"))}
    r = np.sign(np.log(d["close"]).diff(8)).to_numpy()
    X |= {f"dopo_{n}": np.where(ora == k, r, 0.0) for n, k in (("asia", 8), ("europa", 16), ("america", 0))}
    return pd.DataFrame(X, index=d.index)


def prove(d: pd.DataFrame, P: pd.DataFrame) -> pd.DataFrame:
    """Una riga per segnale e orizzonte: t, p corretto per tutte le prove, segno nei quattro periodi, guadagno medio per operazione."""
    c, t = d["close"].to_numpy(float), d.index
    s = C.ewma_vol(c, 0.5 ** (1 / 72))
    q = np.asarray(t >= DA)
    blocco = (np.arange(q.sum()) // BLOCCO).astype(int)
    anni, X = t[q].year.to_numpy(), P.to_numpy(np.float32)[q]
    S, tab = [], []
    for h in ORIZZONTI:
        r = C.dopo(c, h)[q]
        u = (r - np.nanmean(r)) / (s[q] * np.sqrt(h))
        S.append(C.a_blocchi(X, u, blocco, blocco.max() + 1))
        ok, rr = np.isfinite(r), np.nan_to_num(r - np.nanmean(r))
        Z, peso = np.nan_to_num(X) * ok[:, None], np.abs(np.nan_to_num(X)) * ok[:, None]
        x = pd.DataFrame({"segnale": P.columns, "ore": h, "casi": (peso > 0).sum(0), "guadagno": (Z * rr[:, None]).sum(0) / np.maximum(peso.sum(0), 1e-9)})
        for k, (a, b) in PERIODI.items():
            m = (anni >= a) & (anni <= b)
            x[k] = (Z[m] * rr[m, None]).sum(0) / np.where(peso[m].sum(0) > 0, peso[m].sum(0), np.nan)
        tab.append(x)
    t_, p, pc = C.cambi_di_segno(np.hstack(S))
    x = pd.concat(tab, ignore_index=True).assign(t=t_, p=p, p_corretto=pc)
    per = np.sign(x[list(PERIODI)])
    x["stesso_segno"] = (per.isna() | per.eq(np.sign(x["guadagno"]), axis=0)).all(axis=1) & (per.notna().sum(axis=1) >= 3)
    x["passa"] = (x["p_corretto"] < 0.05) & x["stesso_segno"] & (x["guadagno"].abs() > COSTO)
    return x.sort_values("t", key=lambda v: -v.abs()).reset_index(drop=True)


def modello():
    from sklearn.ensemble import HistGradientBoostingClassifier
    return HistGradientBoostingClassifier(max_iter=150, learning_rate=0.04, max_leaf_nodes=15, min_samples_leaf=500, l2_regularization=10.0, random_state=C.SEME)


def previsioni(t: pd.DatetimeIndex, Z: np.ndarray, r: np.ndarray, h: int, anni=range(2018, 2026)) -> tuple[np.ndarray, np.ndarray]:
    """Probabilità di salire nelle prossime h ore secondo gli alberi, riaddestrati ogni anno sul solo passato; e la frequenza di «su» in quello stesso passato."""
    y, P, base = (r > 0).astype(float), np.full(len(r), np.nan), np.full(len(r), np.nan)
    for a in anni:
        prova = np.asarray(t.year == a) & np.isfinite(r)
        i = np.flatnonzero(t.year == a)[0]
        passato = np.zeros(len(r), bool)
        passato[:i - h] = True                                 # solo ore il cui esito è già noto
        passato &= np.asarray(t >= pd.Timestamp("2013-01-01", tz="UTC")) & np.isfinite(r)
        m = modello().fit(Z[passato], y[passato])
        P[prova], base[prova] = m.predict_proba(Z[prova])[:, 1], y[passato].mean()
    return P, base


def alberi(d: pd.DataFrame, X: pd.DataFrame, B: int = st.REPLICHE) -> tuple[pd.DataFrame, dict]:
    """Gradient boosting contro la frequenza di «su» nello stesso passato. Ritorna anche le singole probabilità."""
    c, tab, prob = d["close"].to_numpy(float), [], {}
    Z = X.to_numpy(np.float32)
    for h in ALBERI:
        r = C.dopo(c, h)
        P, base = prob[h] = previsioni(d.index, Z, r, h)
        q, y = np.isfinite(P), (r > 0).astype(float)
        E = pd.Series((base[q] - y[q]) ** 2 - (P[q] - y[q]) ** 2, d.index[q])
        D = E.groupby(E.index.ceil("D")).mean()
        lontano = q & (np.abs(P - base) >= 0.05)
        g = np.sign(P[lontano] - base[lontano]) * r[lontano]
        tab.append({"ore": h, "casi": int(q.sum()), "azzeccate": ((P[q] > 0.5) == (y[q] > 0)).mean(), "sempre_su": y[q].mean(), "errore_tolto": E.mean() / ((base[q] - y[q]) ** 2).mean(),
                    "p": st.confronto(D.to_frame("x"), st.blocco(max(1, h // 24)), B)["p"].iloc[0], "convinto_casi": int(lontano.sum()),
                    "convinto_azzeccate": (g > 0).mean() if len(g) else np.nan, "convinto_guadagno_netto": g.mean() - COSTO if len(g) else np.nan})
    x = pd.DataFrame(tab)
    return x.assign(p_holm=st.holm(x["p"])), prob


def ingredienti(d: pd.DataFrame, b: pd.DataFrame, uno: pd.DataFrame, q4: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tutti i segnali da provare uno per uno, e la tabella per gli alberi (indicatori continui, ora, giorno, saldo dei segnali tecnici nelle ultime 24 ore)."""
    K = continui(d, b)
    K.loc[K.index < DA_CVD, [c for c in K if "cvd" in c]] = np.nan
    P = pd.concat([uno.reindex(d.index), q4.reindex(d.index), K, orologio(d)], axis=1)
    F = K.assign(ora=d.index.hour, giorno=d.index.dayofweek)
    for nome, e in (("1h", uno), ("4h", q4)):
        F[f"saldo_{nome}"] = e.reindex(d.index).fillna(0).sum(axis=1).rolling(24).sum()
    return P.loc[:, (P.loc[DA:].fillna(0) != 0).sum() >= 30], F


def carica() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    d, b = C.orario(), C.orario("binance_btcusdt")
    return d, *ingredienti(d, b, segnali(d.loc["2013-06-01":]).add_prefix("1h "), segnali(C.raggruppa(d, "4h")).add_prefix("4h "))


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    d, P, F = carica()
    x = prove(d, P)
    x.to_csv(out / "ore_segnali.csv", index=False)
    alberi(d, F)[0].to_csv(out / "ore_alberi.csv", index=False)
    print(len(x), "prove;", int((x["p_corretto"] < 0.05).sum()), "sotto 0,05;", int(x["passa"].sum()), "passano")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    main(a.parse_args().out)
