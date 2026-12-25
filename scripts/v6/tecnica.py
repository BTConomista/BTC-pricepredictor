"""Backtest V6: analisi tecnica. Ogni valore usa solo candele già chiuse; un'inversione si conosce solo quando il prezzo la conferma.

Entra un DataFrame con open, high, low, close, volume (indice: istante di chiusura). Escono indicatori senza unità di misura e segnali
(+1 rialzista, -1 ribassista, 0 niente). Parametri fissati prima dei risultati: quelli classici di TA-Lib o tondi.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import talib
from talib import abstract

GRUPPI = ("Cycle Indicators", "Momentum Indicators", "Overlap Studies", "Volatility Indicators", "Volume Indicators", "Statistic Functions")
CUMULATE = {"AD", "OBV", "PVT", "NVI", "PVI", "WAD", "ASI"}
FUORI = {"MAVP", "FRACTAL", "ZIGZAG", "VAR", "MA", "ROCR", "ROCR100", "MACDFIX", "MACDEXT", "KSTEXT", "SAREXT", "TRANGE", "ADR", "ATR", "CORREL", "VWAP"}      # doppioni, o da non usare così come sono
PREZZI = {"LINEARREG", "LINEARREG_INTERCEPT", "TSF", "MEDIAN", "PERCENTILE"}      # fuori dagli Overlap Studies, ma sempre livelli di prezzo
LIVELLI_FIB = (0.236, 0.382, 0.5, 0.618, 0.786)
PICCOLO, MEDIO, GRANDE = 1.5, 2.5, 5.0                                                      # quante volte l'escursione media (ATR) deve tornare indietro il prezzo per confermare un'inversione
# B su XA, C su AB, D su BC, D su XA: intervalli dei rapporti di Fibonacci (Carney), tolleranza TOLLERANZA
ARMONICI = {
    "gartley": ((0.618, 0.618), (0.382, 0.886), (1.272, 1.618), (0.786, 0.786)), "bat": ((0.382, 0.5), (0.382, 0.886), (1.618, 2.618), (0.886, 0.886)),
    "butterfly": ((0.786, 0.786), (0.382, 0.886), (1.618, 2.24), (1.272, 1.618)), "crab": ((0.382, 0.618), (0.382, 0.886), (2.24, 3.618), (1.618, 1.618)),
    "deep crab": ((0.886, 0.886), (0.382, 0.886), (2.0, 3.618), (1.618, 1.618)), "shark": ((0.382, 0.618), (1.13, 1.618), (1.618, 2.24), (0.886, 1.13)),
    "cypher": ((0.382, 0.618), (1.13, 1.414), None, (0.786, 0.786)), "ab=cd": (None, (0.382, 0.886), None, None)}
TOLLERANZA = 0.08


def atr(d: pd.DataFrame, n: int = 14) -> pd.Series:
    return pd.Series(talib.ATR(*(d[k].to_numpy(float) for k in ("high", "low", "close")), n), d.index)


def zeta(x: pd.Series, n: int = 180) -> pd.Series:
    return (x - x.rolling(n).mean()) / x.rolling(n).std().replace(0, np.nan)


# ---------------------------------------------------------------- tutta TA-Lib
def uscite(f: str, e: dict) -> list[np.ndarray]:
    r = abstract.Function(f)(e)
    return [np.asarray(v, float) for v in (r if isinstance(r, (list, tuple)) else [r])]


def libreria(d: pd.DataFrame, solo: set[str] | None = None) -> pd.DataFrame:
    """Tutte le funzioni di TA-Lib rese confrontabili nel tempo: prezzi come distanza dalla chiusura, oscillatori in dollari divisi per l'ATR, volumi in deviazioni standard."""
    c, a, X = d["close"], atr(d), {}
    E = {k: d[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume")}
    doppio = E | {k: E[k] * 2 for k in ("open", "high", "low", "close")}
    triplo = E | {"volume": E["volume"] * 3}
    for g in GRUPPI:
        for f in talib.get_function_groups()[g]:
            if f in FUORI or (solo and f not in solo):
                continue
            nomi = abstract.Function(f).output_names
            for nome, v, v2, v3 in zip(nomi, uscite(f, E), uscite(f, doppio), uscite(f, triplo)):
                k = f.lower() + ("" if len(nomi) == 1 else "_" + nome.lower())
                s = pd.Series(v, d.index)
                ok = np.isfinite(v) & np.isfinite(v2) & np.isfinite(v3) & (np.abs(v) > 1e-9)
                if not ok.any():
                    continue
                prezzo, volume = np.median(v2[ok] / v[ok]), np.median(v3[ok] / v[ok])
                if f in CUMULATE:
                    s = zeta(s.diff(28))
                elif abs(volume - 1) > 0.01 or prezzo > 2.5:
                    s = zeta(s)
                elif abs(prezzo - 2) < 0.01:
                    s = np.log(c / s.where(s > 0)) if g == "Overlap Studies" or f in PREZZI else s / a      # un livello di prezzo, oppure una differenza tra prezzi
                X[k] = s
    return pd.DataFrame(X, index=d.index)


def distanze(d: pd.DataFrame) -> pd.DataFrame:
    """Medie più seguite, e il giudizio complessivo: quante su quindici regole classiche dicono «su» meno quante dicono «giù» (idea dei «technical ratings»)."""
    c, h, l = d["close"], d["high"], d["low"]
    X = {f"sma{n}": np.log(c / c.rolling(n).mean()) for n in (7, 20, 50, 100, 200, 350, 1400)}
    X |= {f"ema{n}": np.log(c / c.ewm(span=n, adjust=False, min_periods=n).mean()) for n in (20, 50, 100, 200)}
    m = {n: c.rolling(n).mean() for n in (10, 20, 30, 50, 100, 200)}
    X["incrocio20_50"], X["incrocio50_200"] = np.log(m[20] / m[50]), np.log(m[50] / m[200])
    C, H, L = (x.to_numpy(float) for x in (c, h, l))
    S = {f"m{n}": np.sign(c - m[n]) for n in m}
    rsi, cci, adx = talib.RSI(C, 14), talib.CCI(H, L, C, 20), talib.ADX(H, L, C, 14)
    S["rsi"], S["cci"] = np.where(rsi < 30, 1, np.where(rsi > 70, -1, 0)), np.where(cci < -100, 1, np.where(cci > 100, -1, 0))
    k, q = talib.STOCH(H, L, C, 14, 3, 0, 3, 0)
    S["stoch"] = np.where((k < 20) & (k > q), 1, np.where((k > 80) & (k < q), -1, 0))
    S["adx"] = np.where(adx > 20, np.sign(talib.PLUS_DI(H, L, C, 14) - talib.MINUS_DI(H, L, C, 14)), 0)
    S["macd"], S["momento"] = np.sign(talib.MACD(C)[2]), np.sign(c - c.shift(10))
    b = ichimoku(d)
    S["ichimoku"] = np.where(c > b.max(axis=1), 1, np.where(c < b.min(axis=1), -1, 0))
    S["williams"] = np.where((w := talib.WILLR(H, L, C, 14)) < -80, 1, np.where(w > -20, -1, 0))
    S["supertrend"] = np.sign(abstract.Function("SUPERTREND")({"high": H, "low": L, "close": C})[1])
    X["giudizio"] = pd.DataFrame(S, index=d.index).mean(axis=1).where(m[50].notna())
    return pd.DataFrame(X, index=d.index)


def ichimoku(d: pd.DataFrame) -> pd.DataFrame:
    """La nuvola che copre la candela di oggi: calcolata 26 candele fa."""
    mezzo = lambda n: (d["high"].rolling(n).max() + d["low"].rolling(n).min()) / 2  # noqa: E731
    return pd.DataFrame({"a": ((mezzo(9) + mezzo(26)) / 2).shift(26), "b": mezzo(52).shift(26)})


# ---------------------------------------------------------------- candele e incroci
def candele(d: pd.DataFrame) -> pd.DataFrame:
    """Le 61 figure di candele di TA-Lib nel giorno in cui si completano."""
    E = [d[k].to_numpy(float) for k in ("open", "high", "low", "close")]
    X = {f"c_{f[3:].lower()}": np.sign(getattr(talib, f)(*E)).astype(float) for f in talib.get_function_groups()["Pattern Recognition"]}
    X = pd.DataFrame(X, index=d.index)
    return X.assign(c_saldo=np.sign(X.sum(axis=1)))


def cambi(s) -> np.ndarray:
    """+1 il giorno in cui una condizione passa da falsa a vera, -1 quando torna falsa."""
    x = pd.Series(np.asarray(s, float))
    return np.sign(x.diff()).fillna(0).to_numpy()


def incroci(d: pd.DataFrame) -> pd.DataFrame:
    c, h, l, v = d["close"], d["high"], d["low"], d["volume"]
    C, H, L = (x.to_numpy(float) for x in (c, h, l))
    m = {n: c.rolling(n).mean() for n in (20, 50, 200)}
    pieno = lambda s, x: np.where(np.isfinite(np.asarray(x, float)), s, np.nan)  # noqa: E731
    X = {"golden_cross": cambi(pieno(m[50] > m[200], m[200])), "sopra_sma50": cambi(pieno(c > m[50], m[50])), "sopra_sma200": cambi(pieno(c > m[200], m[200])),
         "macd_incrocio": cambi(pieno(talib.MACD(C)[2] > 0, talib.MACD(C)[2])), "sar_giro": cambi(pieno(c > talib.SAR(H, L), talib.SAR(H, L))),
         "supertrend_giro": cambi(abstract.Function("SUPERTREND")({"high": H, "low": L, "close": C})[1] > 0)}
    for n in (20, 55):
        X[f"donchian{n}"] = np.where(c > h.rolling(n).max().shift(), 1.0, np.where(c < l.rolling(n).min().shift(), -1.0, 0.0))
        X[f"donchian{n}"] = np.where(X[f"donchian{n}"] != np.roll(X[f"donchian{n}"], 1), X[f"donchian{n}"], 0.0)
    r = pd.Series(talib.RSI(C, 14), d.index)
    X["rsi_rientro"] = np.where((r > 30) & (r.shift() <= 30), 1.0, np.where((r < 70) & (r.shift() >= 70), -1.0, 0.0))
    s = c.rolling(20).std()
    stretta = (s / m[20]) <= (s / m[20]).rolling(180).quantile(0.2)
    X["squeeze_rottura"] = np.where(stretta.shift(fill_value=False) & (c > m[20] + 2 * s), 1.0, np.where(stretta.shift(fill_value=False) & (c < m[20] - 2 * s), -1.0, 0.0))
    b = ichimoku(d)
    X["nuvola_rottura"] = cambi(pieno(c > b.max(axis=1), b["b"]))
    X["volume_estremo"] = np.where(v > 3 * v.rolling(30).mean().shift(), np.sign(c.diff()), 0.0)
    return pd.DataFrame(X, index=d.index).fillna(0.0)


# ---------------------------------------------------------------- inversioni confermate
def inversioni(d: pd.DataFrame, k: float) -> list[tuple[int, float, int, int]]:
    """ZigZag: (riga dell'estremo, prezzo, +1 massimo / -1 minimo, riga in cui si conferma). Confermato quando una chiusura torna indietro di k volte l'ATR."""
    H, L, C, a = d["high"].to_numpy(float), d["low"].to_numpy(float), d["close"].to_numpy(float), atr(d).to_numpy()
    i0 = int(np.flatnonzero(np.isfinite(a))[0])
    out, verso, massimo, minimo = [], 0, i0, i0
    for t in range(i0 + 1, len(C)):
        if verso >= 0 and H[t] > H[massimo]:
            massimo = t
        if verso <= 0 and L[t] < L[minimo]:
            minimo = t
        soglia = k * a[t]
        if verso >= 0 and H[massimo] - C[t] >= soglia * H[massimo] / C[t] and massimo < t:
            out.append((massimo, H[massimo], 1, t))
            verso, minimo = -1, massimo + 1 + int(np.argmin(L[massimo + 1:t + 1]))
        elif verso <= 0 and C[t] - L[minimo] >= soglia and minimo < t:
            out.append((minimo, L[minimo], -1, t))
            verso, massimo = 1, minimo + 1 + int(np.argmax(H[minimo + 1:t + 1]))
    return out


def retta(a: tuple, b: tuple, t: int) -> float:
    return a[1] + (b[1] - a[1]) * (t - a[0]) / (b[0] - a[0])


def figure(d: pd.DataFrame, S: list[tuple]) -> pd.DataFrame:
    """Figure classiche sulle ultime inversioni confermate; il segnale scatta alla prima chiusura oltre la linea di rottura, una volta per figura."""
    nomi = ("doppio", "triplo", "testa_spalle", "triangolo_simmetrico", "triangolo_ascendente", "triangolo_discendente", "cuneo", "rettangolo", "bandiera")
    C, a, n = d["close"].to_numpy(float), atr(d).to_numpy(), len(d)
    X, fatti, j = {k: np.zeros(n) for k in nomi}, set(), 0
    for t in range(n):
        while j < len(S) and S[j][3] <= t:
            j += 1
        q = S[max(0, j - 5):j]
        if len(q) < 3 or t - q[-1][0] > 60:
            continue
        A, segno = a[t], lambda k, s: (X[k].__setitem__(t, s), fatti.add((k, q[-1][0])))  # noqa: B023
        nuovo = lambda k: (k, q[-1][0]) not in fatti  # noqa: B023, E731
        p1, m, p2 = q[-3:]
        v = p2[2]                                                              # +1: la figura è un tetto, si rompe verso il basso
        if nuovo("doppio") and abs(p1[1] - p2[1]) <= A and v * (min(v * p1[1], v * p2[1]) - v * m[1]) * v >= 2 * A and v * (C[t] - m[1]) < 0:
            segno("doppio", -v)
        if len(q) == 5:
            e = [x[1] for x in q]
            if nuovo("triplo") and max(e[0], e[2], e[4]) - min(e[0], e[2], e[4]) <= A and v * (C[t] - (min if v > 0 else max)(e[1], e[3])) < 0:
                segno("triplo", -v)
            if nuovo("testa_spalle") and v * e[2] > max(v * e[0], v * e[4]) + A and abs(e[0] - e[4]) <= 1.5 * A and v * (C[t] - retta(q[1], q[3], t)) < 0:
                segno("testa_spalle", -v)
        if len(q) >= 4:
            alti, bassi = [x for x in q[-4:] if x[2] > 0], [x for x in q[-4:] if x[2] < 0]
            su, giu = alti[1][1] - alti[0][1], bassi[1][1] - bassi[0][1]
            sopra, sotto = retta(*alti, t), retta(*bassi, t)
            rotta = 1.0 if C[t] > sopra else -1.0 if C[t] < sotto else 0.0
            ph, pl = su / (alti[1][0] - alti[0][0]), giu / (bassi[1][0] - bassi[0][0])
            tipo = ("rettangolo" if abs(su) <= A / 2 and abs(giu) <= A / 2 else "triangolo_simmetrico" if su < -A / 2 and giu > A / 2 else "triangolo_ascendente" if abs(su) <= A / 2 and giu > A / 2
                    else "triangolo_discendente" if su < -A / 2 and abs(giu) <= A / 2 else "cuneo" if su * giu > 0 and ph < pl else None)
            if tipo and rotta and nuovo(tipo) and (tipo != "cuneo" or rotta == -np.sign(su)):      # il cuneo che sale si rompe in basso, quello che scende in alto
                segno(tipo, rotta)
    X["bandiera"] = bandiere(d)
    return pd.DataFrame(X, index=d.index)


def bandiere(d: pd.DataFrame) -> np.ndarray:
    """Asta di almeno 5 ATR in non più di 15 candele, pausa di 3-25 candele che ne restituisce al massimo metà, poi una chiusura oltre la punta."""
    a, out = atr(d).to_numpy(), np.zeros(len(d))
    C, H, L = (d[k].to_numpy(float) for k in ("close", "high", "low"))
    for s, C, H, L in ((1.0, C, H, L), (-1.0, -C, -L, -H)):
        for t in range(45, len(d)):
            p = t - 25 + int(np.argmax(H[t - 25:t]))                           # la punta: il massimo delle 25 candele prima
            asta = H[p] - L[p - 15:p + 1].min()
            if t - p >= 3 and C[t] > H[p] and asta >= 5 * a[t - 1] and H[p] - L[p + 1:t].min() <= asta / 2:
                out[t] = s
    return out


def armonici(d: pd.DataFrame, S: list[tuple]) -> pd.DataFrame:
    """Pattern armonici XABCD: il segnale scatta quando l'inversione in D è confermata. +1 se D è un minimo."""
    X = {f"a_{k}": np.zeros(len(d)) for k in ARMONICI}
    entro = lambda x, r: r is None or r[0] * (1 - TOLLERANZA) <= x <= r[1] * (1 + TOLLERANZA)  # noqa: E731
    for i in range(4, len(S)):
        x, a, b, c, e = (s[1] for s in S[i - 4:i + 1])
        XA, AB, BC, CD, AD, XC = abs(a - x), abs(b - a), abs(c - b), abs(e - c), abs(e - a), abs(c - x)
        for k, (rb, rc, rd, rx) in ARMONICI.items():
            if k == "ab=cd":
                ok = entro(BC / AB, rc) and abs(CD / AB - 1) <= TOLLERANZA
            elif k == "cypher":
                ok = entro(AB / XA, rb) and entro(XC / XA, (1.272, 1.414)) and entro(CD / XC, (0.786, 0.786))
            else:
                ok = entro(AB / XA, rb) and entro(BC / AB, rc) and entro(CD / BC, rd) and entro(AD / XA, rx)
            if ok:
                X[f"a_{k}"][S[i][3]] = -S[i][2]
    X = pd.DataFrame(X, index=d.index)
    return X.assign(a_tutti=np.sign(X.sum(axis=1)))


def divergenze(d: pd.DataFrame, S: list[tuple]) -> pd.DataFrame:
    """Prezzo e oscillatore in disaccordo tra due inversioni dello stesso tipo. Regolare: possibile inversione. Nascosta: possibile continuazione."""
    C, v = d["close"].to_numpy(float), d["volume"].to_numpy(float)
    osc = {"rsi": talib.RSI(C, 14), "macd": talib.MACD(C)[2], "obv": talib.OBV(C, v)}
    X = {f"d_{k}{t}": np.zeros(len(d)) for k in osc for t in ("", "_nascosta")}
    for i in range(2, len(S)):
        p, q = S[i - 2], S[i]
        for k, o in osc.items():
            x, y = (q[1] - p[1]) * q[2], (o[q[0]] - o[p[0]]) * q[2]             # > 0: più estremo di prima
            if x > 0 > y:
                X[f"d_{k}"][q[3]] = -q[2]
            elif x < 0 < y:
                X[f"d_{k}_nascosta"][q[3]] = -q[2]
    return pd.DataFrame(X, index=d.index)


# ---------------------------------------------------------------- livelli
def profilo(d: pd.DataFrame, n: int = 180, classi: int = 60) -> pd.DataFrame:
    """Volume profile degli ultimi n giorni: prezzo più scambiato (POC) e area con il 70% dei volumi, in log."""
    lo, hi, v = np.log(d["low"].to_numpy(float)), np.log(d["high"].to_numpy(float)), d["volume"].to_numpy(float)
    out = np.full((len(d), 3), np.nan)
    for t in range(n - 1, len(d)):
        s = slice(t - n + 1, t + 1)
        b = np.linspace(lo[s].min(), hi[s].max(), classi + 1)
        q = np.clip(np.minimum(hi[s][:, None], b[1:]) - np.maximum(lo[s][:, None], b[:-1]), 0, None) / np.maximum(hi[s] - lo[s], 1e-9)[:, None]
        w = (q * v[s][:, None]).sum(0)
        if w.sum() <= 0:
            continue
        i = j = k = int(w.argmax())
        dentro = w[k]
        while dentro < 0.7 * w.sum():
            giu, su = w[i - 1] if i else -1, w[j + 1] if j < classi - 1 else -1
            if su >= giu:
                j += 1
                dentro += su
            else:
                i -= 1
                dentro += giu
        out[t] = (b[k] + b[k + 1]) / 2, b[i], b[j + 1]
    return pd.DataFrame(out, d.index, ["poc", "basso", "alto"])


def vwap_da(d: pd.DataFrame, inizio: np.ndarray) -> np.ndarray:
    """VWAP ancorato: per ogni giorno, prezzo medio pesato sui volumi dalla riga `inizio` (NaN se < 0)."""
    p = (d["high"] + d["low"] + d["close"]).to_numpy(float) / 3
    v = d["volume"].to_numpy(float) + 1e-9
    a, b = np.r_[0, (p * v).cumsum()], np.r_[0, v.cumsum()]
    t, i = np.arange(len(d)), np.maximum(inizio, 0).astype(int)
    return np.where(inizio >= 0, (a[t + 1] - a[i]) / (b[t + 1] - b[i]), np.nan)


def livelli(d: pd.DataFrame, piccole: list[tuple], grandi: list[tuple]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Distanza (in ATR) dai livelli più seguiti, confluenza, e rimbalzi sui ritracciamenti di Fibonacci."""
    n, C, H, L, a = len(d), *(d[k].to_numpy(float) for k in ("close", "high", "low")), atr(d).to_numpy()
    giorno = d.index - pd.Timedelta(days=1)                                    # il giorno appena chiuso
    X = {k: np.full(n, np.nan) for k in ("supporto", "resistenza", "supporto_tocchi", "resistenza_tocchi", "fib_posizione", "trend_minimi", "trend_massimi")}
    rimbalzo, liv = np.zeros(n), {}
    ultimo_min, fib = np.full(n, -1), np.full((n, len(LIVELLI_FIB)), np.nan)
    j = g = 0
    for t in range(n):
        while j < len(piccole) and piccole[j][3] <= t:
            j += 1
        while g < len(grandi) and grandi[g][3] <= t:
            g += 1
        P = np.array([s[1] for s in piccole[:j] if t - s[0] <= 730])
        if len(P):
            for k, x in (("supporto", P[P <= C[t]]), ("resistenza", P[P > C[t]])):
                X[k][t], X[k + "_tocchi"][t] = 20.0, 0.0                       # nessun livello da quel lato: lontano
                if len(x):
                    z = x.max() if k == "supporto" else x.min()
                    X[k][t], X[k + "_tocchi"][t] = min(abs(C[t] - z) / a[t], 20), (np.abs(P - z) <= a[t]).sum()
        if g >= 2:
            p, q = grandi[g - 2], grandi[g - 1]
            alto, basso = max(p[1], q[1]), min(p[1], q[1])
            X["fib_posizione"][t] = np.clip((C[t] - basso) / (alto - basso), -1, 2)
            fib[t] = (alto - np.array(LIVELLI_FIB) * (alto - basso)) if q[2] > 0 else basso + np.array(LIVELLI_FIB) * (alto - basso)
            m = [s for s in grandi[:g] if s[2] < 0]
            M = [s for s in grandi[:g] if s[2] > 0]
            ultimo_min[t] = m[-1][0] if m else -1
            for k, s in (("trend_minimi", m), ("trend_massimi", M)):
                if len(s) >= 2:
                    X[k][t] = np.clip((C[t] - retta(s[-2], s[-1], t)) / a[t], -30, 30)
            if t and np.isfinite(fib[t - 1]).all():                            # Fibonacci: tocca il livello e chiude dalla parte giusta
                if q[2] > 0 and ((L[t] <= fib[t - 1] + a[t] / 4) & (C[t - 1] > fib[t - 1]) & (C[t] > fib[t - 1] + a[t] / 4)).any():
                    rimbalzo[t] = 1
                if q[2] < 0 and ((H[t] >= fib[t - 1] - a[t] / 4) & (C[t - 1] < fib[t - 1]) & (C[t] < fib[t - 1] - a[t] / 4)).any():
                    rimbalzo[t] = -1
    ath = np.maximum.accumulate(np.where(H >= np.maximum.accumulate(H), np.arange(n), 0))
    periodo = lambda f: giorno.tz_localize(None).to_period(f)  # noqa: E731
    primo = lambda f: d["open"].groupby(periodo(f)).transform("first").to_numpy()  # noqa: E731
    anno = pd.Series(np.arange(n)).groupby(giorno.year).transform("first").to_numpy()
    v = profilo(d)
    mese = d.groupby(periodo("M")).agg(high=("high", "max"), low=("low", "min")).shift()
    passo = 10 ** np.floor(np.log10(C)) / 2
    vecchio, tetto, da = np.full(n, np.nan), -np.inf, 0                        # vecchio massimo storico: ha resistito almeno un anno prima di essere superato
    for t in range(n):
        vecchio[t] = vecchio[t - 1] if t else np.nan
        if H[t] > tetto:
            if t - da >= 365:
                vecchio[t] = tetto
            tetto, da = H[t], t
    liv = {"vwap_massimo_storico": vwap_da(d, ath), "vwap_ultimo_minimo": vwap_da(d, ultimo_min), "vwap_anno": vwap_da(d, anno), "apertura_mese": primo("M"), "apertura_anno": primo("Y"), "apertura_settimana": primo("W-SUN"),
           "massimo_mese_prima": mese["high"].reindex(periodo("M")).to_numpy(), "minimo_mese_prima": mese["low"].reindex(periodo("M")).to_numpy(), "volumi_poc": np.exp(v["poc"].to_numpy()),
           "volumi_alto": np.exp(v["alto"].to_numpy()), "volumi_basso": np.exp(v["basso"].to_numpy()), "vecchio_record": vecchio}
    X |= {k: np.clip((C - x) / a, -30, 30) for k, x in liv.items()}
    X["tondo"] = C / passo - np.floor(C / passo)                               # 0: appena sopra un numero tondo, 1: appena sotto il prossimo
    tutti = np.column_stack([*liv.values(), fib, np.floor(C / passo) * passo, np.ceil(C / passo) * passo, *(d["close"].rolling(k).mean() for k in (20, 50, 100, 200))])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        z = (C[:, None] - tutti) / a[:, None]
    X["confluenza"] = ((z >= 0) & (z <= 1)).sum(1).astype(float) - ((z < 0) & (z >= -1)).sum(1)
    X["confluenza"][~np.isfinite(a)] = np.nan
    return pd.DataFrame(X, index=d.index), pd.DataFrame({"fib_rimbalzo": rimbalzo}, index=d.index)


# ---------------------------------------------------------------- altri tempi
def settimanali(d: pd.DataFrame) -> pd.DataFrame:
    """Candele settimanali chiuse (domenica a mezzanotte UTC)."""
    g = (d.index - pd.Timedelta(days=1)).tz_localize(None).to_period("W-SUN")
    w = d.groupby(g).agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum"), n=("close", "size"))
    w.index = (w.index.end_time.normalize() + pd.Timedelta(days=1)).tz_localize("UTC")
    return w[w["n"] == 7].drop(columns="n")


ALTRI_TEMPI = {"RSI", "MACD", "STOCH", "ADX", "CCI", "MFI", "PERCENTB", "BBW", "AROONOSC", "WILLR", "TSI", "ROC", "SAR", "SUPERTREND", "CMF", "NATR", "ULTOSC", "VORTEX"}


def su_altro_tempo(x: pd.DataFrame, indice: pd.DatetimeIndex, nome: str) -> pd.DataFrame:
    """Gli indicatori principali e il giudizio su candele di un'altra durata, letti all'ultima già chiusa."""
    t = libreria(x, ALTRI_TEMPI).join(distanze(x)[["giudizio", "sma20", "sma50", "sma200", "incrocio20_50"]]).join(candele(x)[["c_saldo"]].rolling(3).sum())
    t.index = t.index.astype(indice.dtype)
    return t.reindex(indice, method="ffill", limit=8).add_prefix(nome)


def attivo(e: pd.DataFrame, giorni: int) -> pd.DataFrame:
    """Il segnale resta acceso per un po' di giorni; segnali opposti si annullano."""
    return e.rolling(giorni, min_periods=1).sum().clip(-1, 1)


DURATA = {"candele": 5, "incroci": 14, "figure": 30, "armonici": 30, "divergenze": 30, "fibonacci": 14, "figure 4 ore": 10, "armonici 4 ore": 10, "divergenze 4 ore": 10}


def segnali(d: pd.DataFrame, quattro_ore: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    """Tutti i segnali nel giorno in cui scattano, per gruppo. Figure, armonici e divergenze su inversioni piccole e medie (suffisso _m); anche su candele a 4 ore."""
    def forme(x):
        p, m = inversioni(x, PICCOLO), inversioni(x, MEDIO)
        return {k: f(x, p).join(f(x, m).add_suffix("_m")) for k, f in (("figure", figure), ("armonici", armonici), ("divergenze", divergenze))}
    E = {"candele": candele(d), "incroci": incroci(d), **forme(d), "fibonacci": livelli(d, inversioni(d, MEDIO), inversioni(d, GRANDE))[1]}
    E["figure"] = E["figure"].drop(columns="bandiera_m")                       # la bandiera non dipende dalle inversioni
    if quattro_ore is not None:
        for k, e in forme(quattro_ore).items():
            g = np.sign(e.drop(columns="bandiera_m", errors="ignore").groupby(quattro_ore.index.ceil("D")).sum())
            g.index = g.index.astype(d.index.dtype)
            E[f"{k} 4 ore"] = g.reindex(d.index).fillna(0.0).add_prefix("h4_")
    return E


NOMI = {"Cycle Indicators": "cicli di TA-Lib", "Momentum Indicators": "oscillatori", "Overlap Studies": "medie e bande", "Volatility Indicators": "volatilità", "Volume Indicators": "volumi", "Statistic Functions": "statistica"}


def gruppo(colonna: str) -> str:
    """Famiglia di un indicatore di TA-Lib, dal nome."""
    k = {f.lower(): g for g in GRUPPI for f in talib.get_function_groups()[g]}
    return NOMI[k[max((f for f in k if colonna == f or colonna.startswith(f + "_")), key=len)]]


def tabella(d: pd.DataFrame, quattro_ore: pd.DataFrame | None = None, eventi: dict[str, pd.DataFrame] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tutto insieme, un valore per ogni chiusura giornaliera, e la famiglia di ogni indicatore."""
    E = segnali(d, quattro_ore) if eventi is None else eventi
    parti = [(None, libreria(d)), ("medie e bande", distanze(d)), ("livelli", livelli(d, inversioni(d, MEDIO), inversioni(d, GRANDE))[0]), ("settimanale", su_altro_tempo(settimanali(d), d.index, "sett_"))]
    parti += [(k, attivo(e, DURATA[k])) for k, e in E.items()]
    if quattro_ore is not None:
        parti.append(("4 ore", su_altro_tempo(quattro_ore, d.index, "h4_")))
    X = pd.concat([x for _, x in parti], axis=1).replace([np.inf, -np.inf], np.nan)
    S = [{"indicatore": c, "famiglia": k or gruppo(c)} for k, x in parti for c in x]
    g = [k for k in ("h4_giudizio", "giudizio", "sett_giudizio") if k in X]
    X = X.assign(giudizio_tutti_i_tempi=X[g].mean(axis=1, skipna=False))
    return X, pd.DataFrame([*S, {"indicatore": "giudizio_tutti_i_tempi", "famiglia": "medie e bande"}])
