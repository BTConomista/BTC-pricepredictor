"""Backtest V8, D: apprendimento automatico. Ogni modello si riaddestra nel tempo sul solo passato e dice se domani, tra 3 o tra 7 giorni si sale più del solito."""

from __future__ import annotations

import warnings
from concurrent.futures import ProcessPoolExecutor

import banco as B
import esterni as X
import numpy as np
import pandas as pd
import talib

INIZIO = pd.Timestamp("2013-06-01", tz="UTC")
ORIZZONTI, FINESTRE = (1, 3, 7), {"tutto il passato": None, "ultimi 2 anni": 730}
PRONTO = 700                                                                    # giorni minimi per addestrare
MERCATI = ("_GSPC", "_NDX", "_SOX", "_RUT", "GC_F", "SI_F", "HG_F", "CL_F", "DX-Y.NYB", "EURUSD_X", "JPY_X", "_VIX", "TLT", "HYG", "ETH-USD", "MSTR", "_N225", "_HSI")
MACRO = (("fed_board/h41_liquidita", "net_liquidity"), ("fed_board/h41_liquidita", "reserves"), ("treasury_curve/nominale", "y2"), ("treasury_curve/nominale", "y10"), ("treasury_curve/reale", "y10"), ("treasury_curve/spread", "s2s10"),
         ("treasury_curve/spread", "breakeven_10y"), ("defillama/stablecoins_total", "value"), ("ecb_politica/eurosistema_attivo", "value"), ("fed_board/h10_JRXWTFB_N_B", "value"), ("treasury_fiscale/tga_giornaliero", "value"),
         ("nyfed_mercati/effr", "value"), ("bundesbank/bund_10y", "value"), ("mof_japan/jgb_10Y", "value"), ("cmc_global/dominance", "btc_dom"), ("cmc_global/dominance", "stable_dom"))
FOLLA = (("alternative_me/fear_greed", "value"), ("wikimedia/bitcoin_10_lingue", "total"), ("altri/geopolitical_risk_daily", "GPRD"), ("fred/USEPUINDXD", "value"), ("coinmetrics/AdrActCnt", "value"), ("coinmetrics/TxCnt", "value"),
         ("coinmetrics/FeeTotNtv", "value"), ("coinmetrics/HashRate", "value"), ("coinmetrics/CapMVRVCur", "value"), ("wikimedia/temi_inglese", "recession"), ("wikimedia/temi_inglese", "inflation"))


def posto(x: pd.DataFrame, n: int = 365) -> pd.DataFrame:
    """Posizione tra -1 e +1 nell'ultimo anno. Quello che non c'è vale zero, cioè «nella media»."""
    return (2 * x.rolling(n, min_periods=n // 2).rank(pct=True) - 1).fillna(0.0)


def indizi(ore: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    """Tabella giornaliera con tutti gli indizi, divisi per insieme."""
    d = B.C.raggruppa(ore, "D")
    t, c, h, l, v = d.index.as_unit("ns"), *(d[k].to_numpy(float) for k in ("close", "high", "low", "volume"))
    S, lc = pd.Series(c, t), pd.Series(np.log(c), t)
    P = {f"r{n}": lc.diff(n) for n in (1, 2, 3, 5, 7, 14, 30, 60, 90, 180)} | {f"m{n}": lc - np.log(S.rolling(n).mean()) for n in (10, 20, 50, 100, 200)}
    P |= {f"p{n}": (S - pd.Series(l, t).rolling(n).min()) / (pd.Series(h, t).rolling(n).max() - pd.Series(l, t).rolling(n).min()) for n in (14, 50, 200)}
    P |= {f"o{n}": np.log(ore["close"]).diff(n).reindex(t) for n in (4, 8, 12)}
    P |= {"rsi7": talib.RSI(c, 7), "rsi14": talib.RSI(c, 14), "macd": talib.MACD(c)[2] / talib.ATR(h, l, c, 14), "adx": talib.ADX(h, l, c, 14) * np.sign(talib.PLUS_DI(h, l, c, 14) - talib.MINUS_DI(h, l, c, 14)), "mfi": talib.MFI(h, l, c, v, 14),
          "atr": talib.NATR(h, l, c, 14), "vol7_30": lc.diff().rolling(7).std() / lc.diff().rolling(30).std(), "vol30": lc.diff().rolling(30).std(), "volume": pd.Series(v, t) / pd.Series(v, t).rolling(30).mean(), "record": lc - lc.cummax()}
    gruppi = {"prezzo": pd.DataFrame({k: np.asarray(x, float) for k, x in P.items()}, index=t)}
    file = lambda f, k: X.nota(d0 := X.tabella(f"{f}.csv"), d0[k], t)  # noqa: E731, F841
    M = {}
    for m in MERCATI:
        x = pd.Series(np.log(file(f"yahoo/{m}", "close")), t)
        M |= {f"{m} {n}": x.diff(n) for n in (1, 5, 20, 60)}
    gruppi["mercati"] = pd.DataFrame(M)
    E = {}
    for f, k in MACRO:
        x = pd.Series(file(f, k), t)
        E |= {f"{f} {k} {n}": x.diff(n) for n in (28, 91)}
    gruppi["macro e liquidità"] = pd.DataFrame(E)
    F = {}
    for f, k in FOLLA:
        x = pd.Series(file(f, k), t)
        F |= {f"{f} {k}": x.rolling(7).mean(), f"{f} {k} 30": x.rolling(7).mean() - x.rolling(30).mean()}
    gruppi["folla e on-chain"] = pd.DataFrame(F)
    Q = {}
    for f, colonne in X.ORARI.items():
        tab = X.tabella(f, X.PRIVATI)
        for k in colonne:
            x = pd.Series(X.nota(tab, tab[k], t, 3 * X.G1), t)
            Q |= {f"{f} {k}": x, f"{f} {k} 7": x.diff(7)}
    s = X.tabella("binance/spot_btcusdt_1h.csv", X.PRIVATI)
    for n in (24, 168):
        Q[f"cvd {n}"] = pd.Series(X.nota(s, (2 * s["taker_buy_volume"] - s["volume"]).rolling(n).sum() / s["volume"].rolling(n).sum(), t, 3 * X.G1), t)
    gruppi["posizioni"] = pd.DataFrame(Q)
    gruppi = {k: posto(x) for k, x in gruppi.items()}
    giorni = (t - pd.Timestamp("2009-01-03", tz="UTC")).days.to_numpy()
    K = {f"g{k}": (t.dayofweek == k) * 1.0 for k in range(7)} | {f"{n}{f.__name__}": f(2 * np.pi * x) for n, x in (("anno", t.dayofyear.to_numpy() / 365.25), ("mese", t.day.to_numpy() / 31), ("quattro anni", giorni / 1461)) for f in (np.sin, np.cos)}
    gruppi["calendario"] = pd.DataFrame(K, index=t)
    tutto = pd.concat([x.add_prefix(k + ": ") for k, x in gruppi.items()], axis=1).loc[INIZIO:]
    insiemi = {k: [c for c in tutto if c.startswith(k + ": ")] for k in gruppi}
    insiemi["prezzo e calendario"] = insiemi["prezzo"] + insiemi["calendario"]
    insiemi["prezzo, mercati e macro"] = insiemi["prezzo"] + insiemi["mercati"] + insiemi["macro e liquidità"]
    insiemi["tutto"] = list(tutto)
    return tutto.replace([np.inf, -np.inf], 0.0).fillna(0.0), insiemi


def modelli() -> dict[str, tuple]:
    """Nome -> (costruttore, giorni tra un riaddestramento e l'altro)."""
    from sklearn.decomposition import PCA
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
    from sklearn.ensemble import AdaBoostClassifier, ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.naive_bayes import GaussianNB
    from sklearn.neighbors import KNeighborsClassifier
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.svm import SVC
    from sklearn.tree import DecisionTreeClassifier
    s = B.SEME
    return {"logistica prudente": (lambda: LogisticRegression(C=0.001, max_iter=300), 28), "logistica": (lambda: LogisticRegression(C=0.03, max_iter=300), 28), "analisi discriminante": (lambda: LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto"), 28),
            "componenti principali": (lambda: make_pipeline(PCA(5, random_state=s), LogisticRegression(C=0.1)), 28), "Bayes ingenuo": (GaussianNB, 28), "50 giorni più simili": (lambda: KNeighborsClassifier(50), 28),
            "200 giorni più simili": (lambda: KNeighborsClassifier(200), 28), "albero": (lambda: DecisionTreeClassifier(max_depth=3, min_samples_leaf=50, random_state=s), 28),
            "foresta": (lambda: RandomForestClassifier(100, max_depth=4, min_samples_leaf=30, random_state=s), 112), "alberi estremi": (lambda: ExtraTreesClassifier(100, max_depth=5, min_samples_leaf=30, random_state=s), 112),
            "gradient boosting": (lambda: HistGradientBoostingClassifier(max_iter=80, learning_rate=0.05, max_leaf_nodes=7, min_samples_leaf=50, l2_regularization=10, random_state=s), 112),
            "AdaBoost": (lambda: AdaBoostClassifier(DecisionTreeClassifier(max_depth=1), n_estimators=50, learning_rate=0.5, random_state=s), 112), "vettori di supporto": (lambda: SVC(C=0.5), 112),
            "rete neurale piccola": (lambda: MLPClassifier((8,), alpha=1.0, max_iter=150, early_stopping=True, random_state=s), 112), "rete neurale": (lambda: MLPClassifier((32, 16), alpha=1.0, max_iter=150, early_stopping=True, random_state=s), 112)}


def cammina(Z: np.ndarray, y: np.ndarray, h: int, inizio: int, fine: int, finestra: int | None, modello, ogni: int) -> np.ndarray:
    """Quanto la probabilità di salire supera quella solita del passato. Riaddestrato ogni `ogni` righe con i soli esiti già noti."""
    out = np.full(len(y), np.nan)
    for a in range(inizio, fine, ogni):
        i = slice(max(0, a - h - finestra) if finestra else 0, a - h + 1)       # l'esito della riga k si conosce alla riga k+h: qui k+h <= a
        Zi, yi = Z[i], y[i]
        if len(yi) < PRONTO or yi.min() == yi.max():
            continue
        m = modello().fit(Zi, yi)
        z = Z[a:min(a + ogni, fine)]
        out[a:a + len(z)] = m.predict_proba(z)[:, 1] - yi.mean() if hasattr(m, "predict_proba") else np.tanh(m.decision_function(z)) * 0.1
    return out


def letture(s: np.ndarray, h: int, soglie=(0.0, 0.03)) -> dict[str, np.ndarray]:
    """Da punteggio a posizione: il segno, o niente se il modello non è convinto; con orizzonti lunghi la media delle ultime h decisioni."""
    X = {}
    for q in soglie:
        x = np.where(np.abs(np.nan_to_num(s)) > q, np.sign(np.nan_to_num(s)), 0)
        X["sempre" if q == 0 else f"solo se convinto {q:.0%}"] = pd.Series(x).rolling(h, min_periods=1).mean().to_numpy() if h > 1 else x
    return X


def _lavoro(arg):
    Z, r, t0, t1, insieme, h, nome_f, finestra = arg
    warnings.simplefilter("ignore")
    y, out = (r > 0).astype(int), {}
    for nome, (m, ogni) in modelli().items():
        s = cammina(Z, y, h, t0, t1, finestra, m, ogni)
        for k, x in letture(s[t0:t1], h).items():
            out[f"{nome} su {insieme}, a {h} giorni, {nome_f}, {k}"] = x.astype(np.float32)
    return out


def giornalieri(b: B.Banco, processi: int = 4) -> tuple[list[str], np.ndarray]:
    T, insiemi = indizi(b.ore)
    c = b.ore["close"].reindex(T.index).to_numpy(float)
    i0 = T.index.get_loc(B.DA)
    i1 = i0 + len(b.t["1d"])
    lavori = []
    for h in ORIZZONTI:
        r = np.r_[np.log(c[h:] / c[:-h]), np.zeros(h)]                          # le ultime h righe non entrano mai in un addestramento
        lavori += [(T[col].to_numpy(np.float32), r, i0, i1, k, h, n, f) for k, col in insiemi.items() for n, f in FINESTRE.items()]
    lavori.sort(key=lambda x: -x[0].shape[1])
    out = {}
    with ProcessPoolExecutor(processi) as e:
        for x in e.map(_lavoro, lavori):
            out |= x
    return list(out), np.column_stack(list(out.values()))


# ---------------------------------------------------------------- sulle ore
def _ora(arg):
    Z, r, h, inizio, fine, nome = arg
    warnings.simplefilter("ignore")
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.naive_bayes import GaussianNB
    from sklearn.neural_network import MLPClassifier
    m = {"logistica": lambda: LogisticRegression(C=0.01, max_iter=200), "analisi discriminante": LinearDiscriminantAnalysis, "Bayes ingenuo": GaussianNB,
         "gradient boosting": lambda: HistGradientBoostingClassifier(max_iter=100, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=500, l2_regularization=10, random_state=B.SEME),
         "rete neurale": lambda: MLPClassifier((32, 16), alpha=1.0, batch_size=1024, max_iter=15, random_state=B.SEME)}[nome]
    s = cammina(Z, (r > 0).astype(int), h, inizio, fine, None, m, 13 * 7 * 24)[inizio:fine]
    out = letture(s, h, (0.0, 0.02, 0.05))
    s0 = np.nan_to_num(s)
    for q in (0.02, 0.05):                                                      # si cambia idea solo se il modello è convinto del contrario: meno costi
        i = np.maximum.accumulate(np.where(np.abs(s0) > q, np.arange(len(s0)), -1))
        out[f"finché non è convinto del contrario {q:.0%}"] = np.where(i >= 0, np.sign(s0[np.maximum(i, 0)]), 0)
    return {f"{nome} sulle ore, a {h} ore, {k}": np.asarray(x, np.float32) for k, x in out.items()}


def orari(b: B.Banco, F: pd.DataFrame, processi: int = 4, quali: set[tuple[str, int]] | None = None) -> tuple[list[str], np.ndarray]:
    """F: gli indizi orari di V7 (rendimenti, medie, oscillatori, CVD, saldo dei segnali tecnici), dal 2013. `quali`: solo alcuni (modello, ore)."""
    F = F.loc["2013-06-01":]
    c = b.ore["close"].reindex(F.index).to_numpy(float)
    Z = F.fillna(0.0).to_numpy(np.float32)
    Z[:, [F.columns.get_loc("ora"), F.columns.get_loc("giorno")]] /= 24
    i0 = F.index.get_loc(B.DA)
    lavori = [(Z, np.r_[np.log(c[h:] / c[:-h]), np.zeros(h)], h, i0, i0 + len(b.t["1h"]), n) for n in ("rete neurale", "gradient boosting", "logistica", "analisi discriminante", "Bayes ingenuo") for h in (1, 4, 12, 24, 72) if quali is None or (n, h) in quali]
    out = {}
    with ProcessPoolExecutor(processi) as e:
        for x in e.map(_ora, lavori):
            out |= x
    return list(out), np.column_stack(list(out.values()))
