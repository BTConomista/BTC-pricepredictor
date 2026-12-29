"""Backtest V8, A: tutte le regole che guardano solo il grafico di Bitcoin. Ogni stato (+1, 0, -1) usa candele già chiuse; +1 vuol dire «forza». Chi fa il contrario è provato a parte dal banco."""

from __future__ import annotations

import warnings
from collections.abc import Iterator

import banco as B  # noqa: F401  (percorsi)
import numpy as np
import pandas as pd
import talib

Famiglia = tuple[str, list[str], np.ndarray]


# ---------------------------------------------------------------- mattoni
def ultimo(cond: np.ndarray) -> np.ndarray:
    """Riga dell'ultima volta in cui la condizione era vera (-1: mai)."""
    return np.maximum.accumulate(np.where(cond, np.arange(len(cond)), -1))


def segno(x) -> np.ndarray:
    return np.sign(np.nan_to_num(np.asarray(x, float))).astype(np.int8)


def tieni(e: np.ndarray, n: int) -> np.ndarray:
    """Dopo un segnale si resta in posizione n candele; un segnale nuovo sostituisce il vecchio."""
    i = ultimo(e != 0)
    return np.where((i >= 0) & (np.arange(len(e)) - i < n), e[np.maximum(i, 0)], 0).astype(np.int8)


def zona(x, alto, basso) -> np.ndarray:
    """In posizione solo mentre l'indicatore è oltre la soglia."""
    with np.errstate(invalid="ignore"):
        return (x > alto).astype(np.int8) - (x < basso).astype(np.int8)


def fino_a_meta(x, alto, basso, meta) -> np.ndarray:
    """Si entra oltre la soglia, si esce quando l'indicatore torna a metà."""
    with np.errstate(invalid="ignore"):
        return (ultimo(x > alto) > ultimo(~(x > meta))).astype(np.int8) - (ultimo(x < basso) > ultimo(~(x < meta))).astype(np.int8)


def fino_all_opposto(su, giu) -> np.ndarray:
    """Sempre in posizione: vale l'ultimo segnale."""
    a, b = ultimo(su), ultimo(giu)
    return (a > b).astype(np.int8) - (b > a).astype(np.int8)


def fam(nome: str, stati: dict[str, np.ndarray]) -> Famiglia:
    return nome, list(stati), np.column_stack([np.asarray(v, np.int8) for v in stati.values()]) if stati else np.empty((0, 0), np.int8)


def estremi(d: pd.DataFrame, n: int, prima: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Massimo e minimo di n candele, senza le ultime `prima`."""
    return d["high"].rolling(n).max().shift(prima).to_numpy(), d["low"].rolling(n).min().shift(prima).to_numpy()


HMA = lambda c, n: talib.WMA(2 * talib.WMA(c, max(2, n // 2)) - talib.WMA(c, n), max(2, round(n ** 0.5)))  # noqa: E731
MEDIE = {"SMA": talib.SMA, "EMA": talib.EMA, "WMA": talib.WMA, "HMA": HMA, "DEMA": talib.DEMA, "TEMA": talib.TEMA, "KAMA": talib.KAMA, "TRIMA": talib.TRIMA}
DURATE = (3, 6, 12, 24)


# ---------------------------------------------------------------- le famiglie, uguali per tutte le candele
def tendenza(d: pd.DataFrame, lungo: int) -> Iterator[Famiglia]:
    c = d["close"].to_numpy(float)
    s = pd.Series(np.log(c)).diff().rolling(100).std().to_numpy()
    X, passi = {}, [n for n in (1, 2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 20, 24, 30, 36, 42, 48, 60, 72, 90, 100, 120, 150, 168, 200, 250, 300, 365, 500, 720) if n <= lungo]
    for n in passi:
        r = np.r_[np.full(n, np.nan), np.log(c[n:] / c[:-n])]
        X[f"momento {n}"] = segno(r)
        for k in (0.5, 1, 1.5, 2):
            X[f"momento {n} oltre {k} sigma"] = zona(r / (s * n ** 0.5), k, -k)
    yield fam("momento", X)
    X = {}
    for tipo, f in MEDIE.items():
        for n in (5, 8, 10, 13, 20, 21, 30, 34, 50, 55, 89, 100, 144, 200, 300, 400):
            if n <= lungo and (tipo not in ("DEMA", "TEMA") or 3 * n <= lungo * 2):
                m = f(c, n)
                X[f"prezzo sopra {tipo} {n}"] = segno(c - m)
                if tipo in ("SMA", "EMA"):
                    for q in (0.01, 0.03, 0.05):
                        X[f"prezzo oltre {tipo} {n} del {q:.0%}"] = fino_all_opposto(c > m * (1 + q), c < m * (1 - q))
                    X[f"{tipo} {n} che sale"] = segno(np.r_[np.full(3, np.nan), m[3:] - m[:-3]])
    yield fam("medie mobili", X)
    X, brevi, lunghe = {}, (3, 5, 8, 9, 10, 12, 20, 21, 26, 30, 50), (10, 15, 20, 21, 26, 30, 50, 55, 100, 150, 200, 300, 400)
    for tipo in ("SMA", "EMA", "WMA"):
        m = {n: MEDIE[tipo](c, n) for n in {*brevi, *lunghe} if n <= lungo}
        X |= {f"{tipo} {a} sopra {b}": segno(m[a] - m[b]) for a in brevi for b in lunghe if a < b and a in m and b in m}
        for a, b, e in ((5, 10, 20), (8, 21, 55), (10, 20, 50), (20, 50, 100), (20, 50, 200), (9, 21, 50), (50, 100, 200)):
            if e in m:
                X[f"{tipo} {a}, {b} e {e} in fila"] = ((m[a] > m[b]) & (m[b] > m[e])).astype(np.int8) - ((m[a] < m[b]) & (m[b] < m[e])).astype(np.int8)
    yield fam("incroci di medie", X)
    X = {}
    for a in (5, 8, 12, 19):
        for b in (13, 17, 21, 26, 39):
            for q in (5, 9):
                if a < b:
                    linea, _, isto = talib.MACD(c, a, b, q)
                    X[f"MACD {a}-{b}-{q} istogramma"], X[f"MACD {a}-{b} linea"] = segno(isto), segno(linea)
                    X[f"MACD {a}-{b}-{q} istogramma e linea"] = np.where(segno(isto) == segno(linea), segno(linea), 0)
                    X[f"MACD {a}-{b}-{q} istogramma che cresce"] = segno(np.r_[np.nan, np.diff(isto)])
    yield fam("MACD", X)


def oscillatori(d: pd.DataFrame, lungo: int) -> Iterator[Famiglia]:
    h, l, c, v = (d[k].to_numpy(float) for k in ("high", "low", "close", "volume"))
    def tre(X, nome, x, soglie, meta):
        for alto, basso in soglie:
            X[f"{nome}, solo oltre {basso}/{alto}"] = zona(x, alto, basso)
            X[f"{nome}, da {basso}/{alto} fino a {meta}"] = fino_a_meta(x, alto, basso, meta)
            with np.errstate(invalid="ignore"):
                X[f"{nome}, da {basso}/{alto} fino all'opposto"] = fino_all_opposto(x > alto, x < basso)
        X[f"{nome}, sopra {meta}"] = segno(x - meta)
    X, Q = {}, ((95, 5), (90, 10), (85, 15), (80, 20), (75, 25), (70, 30), (65, 35), (60, 40))
    for n in (2, 3, 5, 7, 9, 14, 21, 28):
        x = talib.RSI(c, n)
        tre(X, f"RSI {n}", x, Q, 50)
        X[f"RSI {n} che sale"] = segno(np.r_[np.full(3, np.nan), x[3:] - x[:-3]])
    yield fam("RSI", X)
    X = {}
    for n in (5, 9, 14, 21, 50, 100):
        k, s = talib.STOCH(h, l, c, n, 3, 0, 3, 0)
        tre(X, f"stocastico {n}", k, ((90, 10), (80, 20), (70, 30)), 50)
        X[f"stocastico {n} K sopra D"] = segno(k - s)
    for n in (14, 21):
        k, s = talib.STOCHRSI(c, n, 14, 3, 0)
        tre(X, f"StochRSI {n}", k, ((90, 10), (80, 20)), 50)
    yield fam("stocastico", X)
    X = {}
    for n in (14, 20, 40):
        tre(X, f"CCI {n}", talib.CCI(h, l, c, n), ((100, -100), (150, -150), (200, -200)), 0)
    for n in (7, 14, 21):
        tre(X, f"MFI {n}", talib.MFI(h, l, c, v, n), ((90, 10), (80, 20), (70, 30)), 50)
    tre(X, "Ultimate Oscillator", talib.ULTOSC(h, l, c, 7, 14, 28), ((70, 30), (60, 40)), 50)
    for n in (9, 14, 20):
        x = talib.TRIX(c, n)
        X[f"TRIX {n}"], X[f"TRIX {n} sopra la sua media"] = segno(x), segno(x - pd.Series(x).rolling(9).mean().to_numpy())
    for n in (10, 20):
        tre(X, f"CMO {n}", talib.CMO(c, n), ((50, -50), (30, -30)), 0)
    yield fam("CCI, MFI e altri oscillatori", X)


def canali(d: pd.DataFrame, lungo: int) -> Iterator[Famiglia]:
    h, l, c = (d[k].to_numpy(float) for k in ("high", "low", "close"))
    X = {}
    for n in (10, 20, 30, 50, 100, 200):
        m, s = pd.Series(c).rolling(n).mean().to_numpy(), pd.Series(c).rolling(n).std().to_numpy()
        z = (c - m) / np.where(s > 0, s, np.nan)
        for k in (1, 1.5, 2, 2.5, 3):
            X[f"Bollinger {n}/{k}, solo fuori"], X[f"Bollinger {n}/{k}, fino alla media"] = zona(z, k, -k), fino_a_meta(z, k, -k, 0)
    yield fam("Bollinger", X)
    X = {}
    for n in (10, 20, 50):
        m, a = talib.EMA(c, n), talib.ATR(h, l, c, n)
        z = (c - m) / a
        for k in (1, 1.5, 2, 3):
            X[f"Keltner {n}/{k}, solo fuori"], X[f"Keltner {n}/{k}, fino alla media"] = zona(z, k, -k), fino_a_meta(z, k, -k, 0)
    s, m, a = pd.Series(c).rolling(20).std().to_numpy(), pd.Series(c).rolling(20).mean().to_numpy(), talib.ATR(h, l, c, 20)
    with np.errstate(invalid="ignore"):
        stretto = 2 * s < 1.5 * a
    apre = np.r_[False, stretto[:-1] & ~stretto[1:]]
    for n in DURATE:
        X[f"squeeze che si apre, {n} candele"] = tieni(np.where(apre, segno(c - m), 0), n)
    yield fam("Keltner e squeeze", X)
    X = {}
    for n in (5, 10, 20, 40, 55, 80, 100, 150, 200):
        if n > lungo:
            continue
        A, Z = estremi(d, n, 1)
        su, giu = c > A, c < Z
        X[f"Donchian {n}, sempre dentro"] = fino_all_opposto(su, giu)
        for u in {max(2, n // 4), n // 2}:
            a, z = estremi(d, u, 1)
            X[f"Donchian {n}, esce a {u}"] = (ultimo(su) > ultimo(c < z)).astype(np.int8) - (ultimo(giu) > ultimo(c > a)).astype(np.int8)
        for q in (0.01, 0.03, 0.05, 0.10):
            m, z = estremi(d, n)
            X[f"entro il {q:.0%} dal massimo o minimo di {n}"] = (c >= m * (1 - q)).astype(np.int8) - (c <= z * (1 + q)).astype(np.int8)
    yield fam("Donchian e massimi", X)


def direzionali(d: pd.DataFrame, lungo: int) -> Iterator[Famiglia]:
    h, l, c = (d[k].to_numpy(float) for k in ("high", "low", "close"))
    X = {}
    for n in (7, 10, 14, 20):
        a = talib.ATR(h, l, c, n)
        for k in (1, 1.5, 2, 3, 4, 5):
            X[f"Supertrend {n}/{k}"] = supertrend(h, l, c, a, k)
    for a in (0.01, 0.02, 0.03):
        for m in (0.1, 0.2, 0.3):
            X[f"SAR {a}/{m}"] = segno(c - talib.SAR(h, l, a, m))
    yield fam("Supertrend e SAR", X)
    X = {}
    for a, b, e in ((9, 26, 52), (10, 30, 60), (20, 60, 120), (7, 22, 44)):
        if e + b > lungo:
            continue
        mezzo = lambda n: sum(estremi(d, n)) / 2  # noqa: B023, E731
        sposta = lambda x, n: np.r_[np.full(n, np.nan), x[:-n]]  # noqa: E731
        tk, kj = mezzo(a), mezzo(b)
        s1, s2 = sposta((tk + kj) / 2, b), sposta(mezzo(e), b)
        with np.errstate(invalid="ignore"):
            nuvola = (c > np.fmax(s1, s2)).astype(np.int8) - (c < np.fmin(s1, s2)).astype(np.int8)
        X[f"Ichimoku {a}-{b}-{e} nuvola"], X[f"Ichimoku {a}-{b}-{e} Tenkan-Kijun"], X[f"Ichimoku {a}-{b}-{e} prezzo-Kijun"] = nuvola, segno(tk - kj), segno(c - kj)
        X[f"Ichimoku {a}-{b}-{e} tutto d'accordo"] = np.where((nuvola == segno(tk - kj)) & (nuvola == segno(c - sposta(c, b))), nuvola, 0)
    yield fam("Ichimoku", X)
    X = {}
    for n in (7, 14, 21, 28):
        s, x = segno(talib.PLUS_DI(h, l, c, n) - talib.MINUS_DI(h, l, c, n)), talib.ADX(h, l, c, n)
        X[f"DI {n}"] = s
        with np.errstate(invalid="ignore"):
            for k in (15, 20, 25, 30, 40):
                X[f"DI {n} con ADX sopra {k}"], X[f"DI {n} con ADX sotto {k}"] = np.where(x > k, s, 0), np.where(x <= k, s, 0)
    for n in (14, 25, 50):
        x = talib.AROONOSC(h, l, n)
        X[f"Aroon {n}"], X[f"Aroon {n} oltre 50"] = segno(x), zona(x, 50, -50)
    vr = pd.Series(talib.TRANGE(h, l, c))
    for n in (14, 21, 28):
        su, giu = pd.Series(np.abs(h - np.r_[np.nan, l[:-1]])).rolling(n).sum(), pd.Series(np.abs(l - np.r_[np.nan, h[:-1]])).rolling(n).sum()
        X[f"Vortex {n}"] = segno((su - giu) / vr.rolling(n).sum())
    for n in (10, 20, 50, 100, 200):
        if n > lungo:
            continue
        b, r = talib.LINEARREG_SLOPE(np.log(c), n), talib.CORREL(np.log(c), np.arange(len(c), dtype=float), n)
        X[f"retta di regressione {n}"] = segno(b)
        with np.errstate(invalid="ignore", divide="ignore"):
            X[f"retta di regressione {n} netta"] = zona(r, 0.8, -0.8)
            er = np.abs(np.r_[np.full(n, np.nan), c[n:] - c[:-n]]) / pd.Series(np.abs(np.diff(c, prepend=np.nan))).rolling(n).sum().to_numpy()
            for k in (0.3, 0.5):
                X[f"efficienza {n} sopra {k}"] = np.where(er > k, segno(b), 0)
    r = pd.Series(np.diff(np.log(c), prepend=np.nan))
    for n in (50, 100, 200, 500):
        if n <= lungo:
            X[f"segue o contrasta secondo l'autocorrelazione {n}"] = segno(r) * segno(r.rolling(n).corr(r.shift()))
    yield fam("ADX, Aroon, regressioni", X)


def supertrend(h, l, c, a, k) -> np.ndarray:
    m = (h + l) / 2
    su, giu = m + k * a, m - k * a
    out, verso, A, Z = np.zeros(len(c), np.int8), 0, np.nan, np.nan
    for t in range(len(c)):
        if not np.isfinite(a[t]):
            continue
        if verso == 0:
            verso, A, Z = 1, su[t], giu[t]
        else:
            A = su[t] if su[t] < A or c[t - 1] > A else A
            Z = giu[t] if giu[t] > Z or c[t - 1] < Z else Z
            verso = -1 if verso > 0 and c[t] < Z else 1 if verso < 0 and c[t] > A else verso
        out[t] = verso
    return out


def volumi(d: pd.DataFrame, lungo: int) -> Iterator[Famiglia]:
    h, l, c, v = (d[k].to_numpy(float) for k in ("high", "low", "close", "volume"))
    r = np.diff(np.log(c), prepend=np.nan)
    S = pd.Series
    X, obv, ad = {}, talib.OBV(c, v), talib.AD(h, l, c, v)
    pvt = np.nancumsum(np.nan_to_num(r) * v)
    for nome, x in (("OBV", obv), ("accumulazione", ad), ("PVT", pvt)):
        for n in (10, 20, 50, 100):
            X[f"{nome} sopra la media {n}"] = segno(x - S(x).rolling(n).mean().to_numpy())
    mfv = np.where(h > l, (2 * c - h - l) / np.where(h > l, h - l, 1), 0) * v
    for n in (20, 50, 100):
        x = (S(mfv).rolling(n).sum() / S(v).rolling(n).sum()).to_numpy()
        X[f"Chaikin {n}"], X[f"Chaikin {n} oltre 0,1"] = segno(x), zona(x, 0.1, -0.1)
        w = (S(c * v).rolling(n).sum() / S(v).rolling(n).sum()).to_numpy()
        X[f"prezzo sopra il VWAP di {n}"] = segno(c - w)
        X[f"spinta pesata sui volumi {n}"] = segno(S(np.nan_to_num(r) * v).rolling(n).sum())
    grande = v / S(v).rolling(30).mean().shift().to_numpy()
    with np.errstate(invalid="ignore"):
        for k in (2, 3, 5):
            for n in (1, *DURATE):
                X[f"volume oltre {k} volte il solito, {n} candele"] = tieni(np.where(grande > k, segno(r), 0), n)
        for n in (5, 10, 20):
            dv = S(v).rolling(n).mean().to_numpy() / S(v).rolling(3 * n).mean().to_numpy() - 1
            p = segno(np.r_[np.full(n, np.nan), c[n:] - c[:-n]])
            X[f"prezzo con volumi in aumento {n}"], X[f"prezzo con volumi in calo {n}"] = np.where(dv > 0, p, 0), np.where(dv < 0, p, 0)
    yield fam("volumi", X)
    X, s = {}, S(r)
    for n in (10, 24, 72, 168):
        q = s.rolling(n).std()
        for m in (200, 1000):
            if m <= 5 * lungo:
                x = q.rolling(m).rank(pct=True).to_numpy()
                for k in (0.5, 0.7, 0.9):
                    X[f"volatilità {n} alta o bassa su {m}, {k}"] = zona(x, k, 1 - k)
    yield fam("volatilità", X)


def eventi(d: pd.DataFrame, lungo: int) -> Iterator[Famiglia]:
    o, h, l, c = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    s, prima = segno(c - o), lambda x, n=1: np.r_[np.full(n, np.nan), x[:-n]]
    X = {}
    for k in range(2, 9):
        fila = pd.Series(s).rolling(k).sum().to_numpy()
        e = np.where(fila == k, 1, np.where(fila == -k, -1, 0))
        for n in (1, *DURATE):
            X[f"{k} candele uguali di fila, {n} candele"] = tieni(e, n)
    ha_c = (o + h + l + c) / 4
    ha_o = np.empty(len(c))
    ha_o[0] = (o[0] + c[0]) / 2
    for t in range(1, len(c)):
        ha_o[t] = (ha_o[t - 1] + ha_c[t - 1]) / 2
    ha = segno(ha_c - ha_o)
    X["Heikin-Ashi"] = ha
    for k in (2, 3, 5):
        f = pd.Series(ha).rolling(k).sum().to_numpy()
        X[f"Heikin-Ashi, {k} uguali"] = zona(f, k - 0.5, 0.5 - k)
    with np.errstate(invalid="ignore"):
        dentro = (h < prima(h)) & (l > prima(l))
        madre_a, madre_z = np.where(np.r_[False, dentro[:-1]], prima(h, 2), np.nan), np.where(np.r_[False, dentro[:-1]], prima(l, 2), np.nan)
        rotture = {"inside bar": np.where(c > madre_a, 1, np.where(c < madre_z, -1, 0)), "outside bar": np.where((h > prima(h)) & (l < prima(l)), s, 0)}
        for k in (4, 7):
            stretta = np.r_[False, ((h - l) <= pd.Series(h - l).rolling(k).min().to_numpy())[:-1]]
            rotture[f"NR{k}"] = np.where(stretta & (c > prima(h)), 1, np.where(stretta & (c < prima(l)), -1, 0))
        corpo, a = np.abs(c - o), talib.ATR(h, l, c, 14)
        for k in (1.5, 2, 3):
            rotture[f"candela di {k} ATR"] = np.where(corpo > k * prima(a), s, 0)
        ombra = np.where((np.minimum(o, c) - l > 2 * corpo) & (np.minimum(o, c) - l > 0.5 * a), 1, np.where((h - np.maximum(o, c) > 2 * corpo) & (h - np.maximum(o, c) > 0.5 * a), -1, 0))
    rotture["ombra lunga"] = ombra
    X |= {f"{k}, {n} candele": tieni(e, n) for k, e in rotture.items() for n in DURATE}
    yield fam("candele semplici", X)


def sequenze(d: pd.DataFrame, lungo: int) -> Iterator[Famiglia]:
    """Ogni sequenza possibile di candele su e giù, da 2 a 8: che cosa succede nella candela dopo?"""
    su = (d["close"].to_numpy(float) > d["open"].to_numpy(float)).astype(int)
    X = {}
    for k in range(2, 9):
        codice = sum(np.r_[np.zeros(j, int), su[:len(su) - j]] << j for j in range(k))      # l'ultima candela è il bit più basso
        codice[:k - 1] = -1
        for q in range(2 ** k):
            e = codice == q
            if e[-len(e) // 4:].sum() >= 5:                                        # deve capitare almeno qualche volta anche di recente
                X["dopo la sequenza " + "".join("+" if q >> j & 1 else "-" for j in reversed(range(k)))] = e.astype(np.int8)
    yield fam("sequenze di candele", X)


def soldi_furbi(d: pd.DataFrame, lungo: int) -> Iterator[Famiglia]:
    """Smart Money Concepts: gap tra tre candele, ultima candela contraria, prese di liquidità, rotture di struttura."""
    o, h, l, c = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    prima = lambda x, n: np.r_[np.full(n, np.nan), x[:-n]]  # noqa: E731
    X, E = {}, {}
    with np.errstate(invalid="ignore"):
        gap = np.where(l > prima(h, 2), 1, np.where(h < prima(l, 2), -1, 0))
        E["fair value gap"] = gap
        E["fair value gap grande"] = np.where(np.abs(np.where(gap > 0, l - prima(h, 2), prima(l, 2) - h)) > 0.5 * talib.ATR(h, l, c, 14), gap, 0)
        for n in (10, 20, 50, 100, 200):
            if n <= lungo:
                A, Z = estremi(d, n, 1)
                E[f"presa di liquidità {n}"] = np.where((l < Z) & (c > Z), 1, np.where((h > A) & (c < A), -1, 0))
    for k in (2, 3, 5, 10):
        A, Z = (pd.Series(x) for x in (h, l))
        cima = pd.Series(np.where(prima(h, k) >= A.rolling(2 * k + 1).max(), prima(h, k), np.nan)).ffill().to_numpy()
        fondo = pd.Series(np.where(prima(l, k) <= Z.rolling(2 * k + 1).min(), prima(l, k), np.nan)).ffill().to_numpy()
        with np.errstate(invalid="ignore"):
            su, giu = (c > prima(cima, 1)) & ~(prima(c, 1) > prima(cima, 1)), (c < prima(fondo, 1)) & ~(prima(c, 1) < prima(fondo, 1))
        verso = fino_all_opposto(su, giu)
        X[f"struttura {k}"] = verso
        E[f"rottura di struttura {k}"] = su.astype(int) - giu.astype(int)
        E[f"cambio di carattere {k}"] = np.where(verso != np.r_[0, verso[:-1]], verso, 0)
        E[f"ritorno sull'order block {k}"] = order_block(o, h, l, c, su, giu)
    E["ritorno nel fair value gap"] = ritorno_nel_gap(h, l, c, gap)
    X |= {f"{k}, {n} candele": tieni(e, n) for k, e in E.items() for n in DURATE}
    yield fam("Smart Money Concepts", X)


def order_block(o, h, l, c, su, giu, vive: int = 100) -> np.ndarray:
    """L'ultima candela contraria prima della rottura; segnale quando il prezzo ci torna sopra e chiude dalla parte giusta."""
    out, blocchi, ultima = np.zeros(len(c), np.int8), [], {1: -1, -1: -1}
    for t in range(len(c)):
        resta = []
        for v, a, z, nato in blocchi:
            if t - nato > vive or v * (c[t] - (z if v > 0 else a)) < 0:
                continue
            if (l[t] <= a) if v > 0 else (h[t] >= z):
                out[t] = v
                continue
            resta.append((v, a, z, nato))
        blocchi = resta
        for v, rotto in ((1, su[t]), (-1, giu[t])):
            if rotto and ultima[-v] >= 0:
                blocchi.append((v, h[ultima[-v]], l[ultima[-v]], t))
        if c[t] != o[t]:
            ultima[1 if c[t] > o[t] else -1] = t
    return out


def ritorno_nel_gap(h, l, c, gap, vive: int = 50) -> np.ndarray:
    out, aperti = np.zeros(len(c), np.int8), []
    for t in range(2, len(c)):
        resta = []
        for v, a, z, nato in aperti:
            if t - nato > vive or v * (c[t] - (z if v > 0 else a)) < 0:
                continue
            if (l[t] <= a) if v > 0 else (h[t] >= z):
                out[t] = v
                continue
            resta.append((v, a, z, nato))
        aperti = resta
        if gap[t] > 0:
            aperti.append((1, l[t], h[t - 2], t))
        elif gap[t] < 0:
            aperti.append((-1, l[t - 2], h[t], t))
    return out


def classiche(d: pd.DataFrame, E: dict[str, pd.DataFrame]) -> Iterator[Famiglia]:
    """I segnali tecnici di V6: candele giapponesi, incroci, figure, armonici, divergenze, Fibonacci."""
    nomi = {"candele": "candele giapponesi", "incroci": "incroci e rotture", "figure": "figure", "armonici": "armonici", "divergenze": "divergenze", "fibonacci": "Fibonacci"}
    for k, e in E.items():
        e = e.reindex(d.index).fillna(0)
        n = (1, 3, 6, 12) if k == "candele" else (6, 12, 24, 48)
        yield fam(nomi[k], {f"{x}, {m} candele": tieni(np.sign(e[x].to_numpy()), m) for x in e if (e[x] != 0).sum() >= 20 for m in n})


def tutte(d: pd.DataFrame, lungo: int) -> Iterator[Famiglia]:
    """`lungo`: la finestra più lunga ammessa, per non chiedere più storia di quella che c'è."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for f in (tendenza, oscillatori, canali, direzionali, volumi, eventi, sequenze, soldi_furbi):
            yield from f(d, lungo)


# ---------------------------------------------------------------- regole che esistono solo dentro la giornata
def giornata(d: pd.DataFrame) -> Iterator[Famiglia]:
    """Livelli di ieri, della settimana e del mese prima, pivot, aperture, rotture, ribassi da comprare, numeri tondi. `d`: candele orarie."""
    h, l, c, v = (d[k].to_numpy(float) for k in ("high", "low", "close", "volume"))
    inizio = d.index - pd.Timedelta(hours=1)
    chiavi = {"giorno": inizio.floor("D"), "settimana": (inizio.floor("D") - pd.to_timedelta(inizio.dayofweek, unit="D")), "mese": inizio.tz_localize(None).to_period("M").to_timestamp().tz_localize("UTC")}
    X, P, O, V, tip = {}, {}, {}, {}, (h + l + c) / 3
    for k, g in chiavi.items():
        q = d.groupby(g).agg(o=("open", "first"), h=("high", "max"), l=("low", "min"), c=("close", "last"))
        ieri = q.shift().reindex(g)
        H, L, K = (ieri[x].to_numpy() for x in "hlc")
        O[k] = q["o"].reindex(g).to_numpy()
        V[k] = (pd.Series(tip * v).groupby(g).cumsum() / pd.Series(v).groupby(g).cumsum()).to_numpy()
        X[f"sopra l'apertura del {k}"], X[f"sopra il VWAP del {k}"] = segno(c - O[k]), segno(c - V[k])
        X[f"oltre massimo o minimo del {k} prima"], X[f"sopra la chiusura del {k} prima"] = zona(c, H, L), segno(c - K)
        X[f"oltre massimo o minimo del {k} prima, sempre dentro"] = fino_all_opposto(c > H, c < L)
        with np.errstate(invalid="ignore"):
            sweep = np.where((l < L) & (c > L), 1, np.where((h > H) & (c < H), -1, 0))
        for n in (4, 12, 24, 72):
            X[f"presa di liquidità sul {k} prima, {n} ore"] = tieni(sweep, n)
        p = (H + L + K) / 3
        livelli = {"pivot": (p, p), "pivot R1-S1": (2 * p - L, 2 * p - H), "pivot R2-S2": (p + H - L, p - H + L), "Camarilla 3": (K + 1.1 * (H - L) / 4, K - 1.1 * (H - L) / 4), "Camarilla 4": (K + 1.1 * (H - L) / 2, K - 1.1 * (H - L) / 2),
                   "Fibonacci 0,618": (p + 0.618 * (H - L), p - 0.618 * (H - L))}
        X |= {f"oltre {n} del {k} prima": zona(c, a, b) for n, (a, b) in livelli.items()}
        P[k] = H - L
    yield fam("livelli del giorno, della settimana e del mese", X)
    X, g = {}, chiavi["giorno"]
    ora = inizio.hour.to_numpy()
    for q in (0.25, 0.4, 0.5, 0.6, 0.75, 1.0):
        su, giu = c > O["giorno"] + q * P["giorno"], c < O["giorno"] - q * P["giorno"]
        X[f"rottura di volatilità {q} del giorno prima"] = nel_giorno(su, giu, g)
        X[f"rottura di volatilità {q}, sempre dentro"] = fino_all_opposto(su, giu)
    for da in (0, 7, 8, 13, 14, 20):
        seduta, pos = (inizio - pd.Timedelta(hours=da)).floor("D"), (ora - da) % 24
        for n in (1, 2, 3, 4, 6):
            a, z = prime_ore(h, l, seduta, pos < n)
            for durata in (8, 23):
                attivo = (pos >= n) & (pos < durata)
                X[f"rottura delle prime {n} ore dalle {da:02d} UTC, per {durata} ore"] = np.where(attivo, nel_giorno(attivo & (c > a), attivo & (c < z), seduta), 0)
    lun = chiavi["settimana"]
    pos = ((inizio - lun) / pd.Timedelta(hours=1)).to_numpy()
    for n in (24, 48):
        a, z = prime_ore(h, l, lun, pos < n)
        X[f"rottura delle prime {n} ore della settimana"] = np.where(pos >= n, nel_giorno((pos >= n) & (c > a), (pos >= n) & (c < z), lun), 0)
    yield fam("rotture di apertura", X)
    X, lc = {}, np.log(c)
    s = pd.Series(np.diff(lc, prepend=np.nan)).rolling(720).std().to_numpy()
    for n in (1, 4, 12, 24, 72, 168):
        r = np.r_[np.full(n, np.nan), lc[n:] - lc[:-n]]
        with np.errstate(invalid="ignore"):
            for q in (0.02, 0.03, 0.05, 0.07, 0.10, 0.15, 0.20):
                e = np.where(r <= np.log(1 - q), -1, np.where(r >= np.log(1 + q), 1, 0))
                if (e != 0).sum() >= 50:
                    X |= {f"mossa del {q:.0%} in {n} ore, {m} ore": tieni(e, m) for m in (4, 12, 24, 72, 168)}
            for q in (1, 2, 3, 4):
                e = segno(np.where(np.abs(r) > q * s * n ** 0.5, r, 0))
                X |= {f"mossa di {q} sigma in {n} ore, {m} ore": tieni(e, m) for m in (4, 12, 24, 72, 168)}
    yield fam("dopo una mossa forte", X)
    X = {}
    for passo in (1000, 5000, 10000):
        e = segno(np.diff(np.floor(c / passo), prepend=np.nan))
        X |= {f"attraversa un multiplo di {passo}, {m} ore": tieni(e, m) for m in (4, 24, 72, 168)}
        X[f"sopra l'ultimo multiplo di {passo} attraversato"] = tieni(e, 10 ** 9)
        x = c / passo - np.floor(c / passo)
        X[f"vicino a un multiplo di {passo}"] = zona(x, 0.9, 0.1)
    yield fam("numeri tondi", X)


def prime_ore(h, l, gruppo, dentro) -> tuple[np.ndarray, np.ndarray]:
    """Massimo e minimo raggiunti finora nelle prime ore di ogni giornata (o settimana)."""
    g = np.asarray(gruppo)
    a, z = pd.Series(np.where(dentro, h, -np.inf)).groupby(g).cummax(), pd.Series(np.where(dentro, l, np.inf)).groupby(g).cummin()
    return a.to_numpy(), z.to_numpy()


def nel_giorno(su, giu, gruppo) -> np.ndarray:
    """Vale l'ultima rottura, ma solo dentro lo stesso giorno (o settimana)."""
    g = pd.factorize(pd.Index(gruppo))[0]
    primo = np.maximum.accumulate(np.where(np.r_[True, np.diff(g) != 0], np.arange(len(g)), 0))
    a, b = ultimo(su), ultimo(giu)
    a, b = np.where(a >= primo, a, -1), np.where(b >= primo, b, -1)
    return (a > b).astype(np.int8) - (b > a).astype(np.int8)
