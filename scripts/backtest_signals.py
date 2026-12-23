"""Catalogo delle regole da provare. Parametri STANDARD, fissati prima del test e mai ottimizzati.

Ogni regola restituisce la posizione desiderata (0 = fuori, 1 = investito) a ogni chiusura di candela.
Le regole di solo prezzo ricevono un DataFrame OHLCV qualsiasi, quindi girano identiche su altri asset.
Le regole con dati esterni passano sempre da load_pit()/asof(): solo dati già pubblicati.

Stato: "ok" = dati ammessi dal catalogo point-in-time; "esplorativa" = serie riviste o ricostruite a
posteriori (il risultato è un'indicazione, non una prova); "placebo" = senza alcun motivo economico.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from point_in_time import asof
from backtest_engine import InputNotCleared


def load_pit(file, **kwargs):
    # Nessuna sorgente esterna dispone ancora di un export PIT separato,
    # verificato per diritti, vintage e cutoff. Non aprire i CSV del repo.
    raise InputNotCleared(f"{file}: fonte esterna non autorizzata per questo backtest")


def as_known_at(file, *args, **kwargs):
    raise InputNotCleared(f"{file}: vintage esterne non autorizzate per questo backtest")

ALL = {"ok", "rivista_senza_vintage", "rischio_hindsight"}


# ------------------------------------------------------------------ mattoni
def b(x: pd.Series, valid: pd.Series | None = None) -> pd.Series:
    """Booleano -> 0/1, NaN dove l'indicatore non esiste ancora."""
    out = x.astype(float)
    return out.where(valid.notna()) if valid is not None else out


def hold(entry: pd.Series, exit_: pd.Series, valid: pd.Series | None = None) -> pd.Series:
    """Entra su `entry`, esce su `exit_` (se coincidono vince l'uscita)."""
    s = pd.Series(np.nan, index=entry.index)
    s[entry.fillna(False).astype(bool)] = 1.0
    s[exit_.fillna(False).astype(bool)] = 0.0
    s = s.ffill().fillna(0.0)
    return s.where(valid.notna()) if valid is not None else s


def hold_n(entry: pd.Series, n: int, valid: pd.Series | None = None) -> pd.Series:
    """Entra su `entry` e resta n candele."""
    s = entry.fillna(False).astype(float).rolling(n, min_periods=1).max()
    return s.where(valid.notna()) if valid is not None else s


def sma(x, n):
    return x.rolling(n).mean()


def ema(x, n):
    return x.ewm(span=n, adjust=False, min_periods=n).mean()


def wilder(x, n):
    return x.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def atr(d, n=14):
    pc = d["close"].shift()
    tr = pd.concat([d["high"] - d["low"], (d["high"] - pc).abs(), (d["low"] - pc).abs()], axis=1).max(axis=1)
    return wilder(tr, n)


def rsi(c, n=14):
    x = c.diff()
    up, dn = wilder(x.clip(lower=0), n), wilder(-x.clip(upper=0), n)
    return 100 - 100 / (1 + up / dn)


# ------------------------------------------------------------------ indicatori di prezzo
def above_sma(n):
    return lambda d: b(d["close"] > sma(d["close"], n), sma(d["close"], n))


def cross(f, s, ma=sma):
    return lambda d: b(ma(d["close"], f) > ma(d["close"], s), ma(d["close"], s))


def roc(n):
    return lambda d: b(d["close"] > d["close"].shift(n), d["close"].shift(n))


def macd(d):
    m = ema(d["close"], 12) - ema(d["close"], 26)
    s = m.ewm(span=9, adjust=False, min_periods=9).mean()
    return b(m > s, s)


def donchian(n_in, n_out):
    def f(d):
        hi, lo = d["high"].rolling(n_in).max().shift(), d["low"].rolling(n_out).min().shift()
        return hold(d["close"] > hi, d["close"] < lo, hi)
    return f


def supertrend(d, n=10, k=3.0):
    a, mid = atr(d, n), (d["high"] + d["low"]) / 2
    up, dn = (mid + k * a).to_numpy(), (mid - k * a).to_numpy()
    c = d["close"].to_numpy()
    out = np.full(len(c), np.nan)
    fu = fd = np.nan
    st = 1.0
    for i in range(len(c)):
        if np.isnan(up[i]):
            continue
        fu = up[i] if np.isnan(fu) or up[i] < fu or c[i - 1] > fu else fu
        fd = dn[i] if np.isnan(fd) or dn[i] > fd or c[i - 1] < fd else fd
        st = 0.0 if st == 1.0 and c[i] < fd else 1.0 if st == 0.0 and c[i] > fu else st
        out[i] = st
    return pd.Series(out, index=d.index)


def adx_di(d, n=14):
    up, dn = d["high"].diff(), -d["low"].diff()
    a = atr(d, n)
    pdi = 100 * wilder(up.where((up > dn) & (up > 0), 0.0), n) / a
    mdi = 100 * wilder(dn.where((dn > up) & (dn > 0), 0.0), n) / a
    adx = wilder((100 * (pdi - mdi).abs() / (pdi + mdi)).fillna(0), n)
    return b((adx > 25) & (pdi > mdi), sma(d["close"], 2 * n))


def ichimoku(d):
    def mid(n):
        return (d["high"].rolling(n).max() + d["low"].rolling(n).min()) / 2
    a, bb = ((mid(9) + mid(26)) / 2).shift(26), mid(52).shift(26)
    return b(d["close"] > pd.concat([a, bb], axis=1).max(axis=1), bb)


def rsi_above(n=14, x=50):
    return lambda d: b(rsi(d["close"], n) > x, rsi(d["close"], n))


def rsi_revert(d):
    r = rsi(d["close"])
    return hold(r < 30, r > 50, r)


def rsi_no_overbought(d):
    r = rsi(d["close"])
    return b(r <= 70, r)


def rsi2_pullback(d):
    r, m = rsi(d["close"], 2), sma(d["close"], 200)
    return hold((r < 10) & (d["close"] > m), r > 70, m)


def boll(d, n=20, k=2):
    m, s = sma(d["close"], n), d["close"].rolling(n).std()
    return m, m + k * s, m - k * s, 2 * k * s / m


def boll_revert(d):
    m, _, lo, _ = boll(d)
    return hold(d["close"] < lo, d["close"] > m, m)


def boll_break(d):
    m, up, _, _ = boll(d)
    return hold(d["close"] > up, d["close"] < m, m)


def boll_squeeze(d):
    m, up, _, w = boll(d)
    q = w.rolling(180).quantile(0.2)
    return hold((d["close"] > up) & (w.shift() < q.shift()), d["close"] < m, q)


def stoch(d):
    lo, hi = d["low"].rolling(14).min(), d["high"].rolling(14).max()
    k = 100 * (d["close"] - lo) / (hi - lo)
    dd = k.rolling(3).mean()
    return hold((dd < 20), (dd > 80), dd)


def mayer_cap(d):
    m = sma(d["close"], 200)
    return b(d["close"] / m < 2.4, m)


def mayer_low(d):
    m = sma(d["close"], 200)
    return b(d["close"] / m < 0.8, m)


def obv_trend(d):
    o = (np.sign(d["close"].diff()).fillna(0) * d["volume"]).cumsum()
    return b(o > sma(o, 50), sma(d["close"], 50))


def vwma(n):
    def f(d):
        m = (d["close"] * d["volume"]).rolling(n).sum() / d["volume"].rolling(n).sum()
        return b(d["close"] > m, m)
    return f


def volume_break(d):
    v, hi = sma(d["volume"], 20), d["high"].rolling(20).max().shift()
    return hold_n((d["close"] > hi) & (d["volume"] > 1.5 * v), 10, v)


def vol_low(d):
    v = np.log(d["close"]).diff().rolling(30).std()
    med = v.rolling(365).median()
    return b(v < med, med)


def vol_target(d, target=0.40):
    ann = np.sqrt(365)
    v = np.log(d["close"]).diff().rolling(30).std() * ann
    return (np.minimum(1.0, target / v) * 10).round() / 10


# candele
def engulfing(d):
    po, pc = d["open"].shift(), d["close"].shift()
    e = (pc < po) & (d["close"] > d["open"]) & (d["close"] >= po) & (d["open"] <= pc * 1.001)
    return hold_n(e, 5, sma(d["close"], 14))


def hammer(d):
    body = (d["close"] - d["open"]).abs()
    lower = d[["open", "close"]].min(axis=1) - d["low"]
    upper = d["high"] - d[["open", "close"]].max(axis=1)
    e = (lower > 2 * body) & (upper < body) & (d["close"] < sma(d["close"], 20))
    return hold_n(e, 5, sma(d["close"], 20))


def inside_break(d):
    inside = (d["high"] < d["high"].shift()) & (d["low"] > d["low"].shift())
    e = inside.shift(fill_value=False) & (d["close"] > d["high"].shift())
    return hold_n(e, 5, sma(d["close"], 14))


# ------------------------------------------------------------------ supporti e resistenze come regole
def swings(d, n):
    """Ultimo swing high e low CONFERMATO: noto solo n candele dopo l'estremo."""
    w = 2 * n + 1
    h, lo = d["high"], d["low"]
    hi = h.shift(n).where(h.shift(n) == h.rolling(w).max())
    low = lo.shift(n).where(lo.shift(n) == lo.rolling(w).min())
    return hi, low


def swing_break(n):
    def f(d):
        hi, lo = (x.ffill() for x in swings(d, n))
        return hold(d["close"] > hi.shift(), d["close"] < lo.shift(), pd.concat([hi, lo], axis=1).max(axis=1, skipna=False))
    return f


def swing_bounce(n, look=180, tol=0.01, keep=10):
    """Il minimo tocca (±1%) un supporto swing degli ultimi `look` giorni e la chiusura tiene sopra:
    dentro `keep` candele, fuori prima se la chiusura rompe il supporto del 2%."""
    def f(d):
        _, lo = swings(d, n)
        L, low, close = lo.to_numpy(), d["low"].to_numpy(), d["close"].to_numpy()
        pos, left, stop = np.zeros(len(L)), 0, 0.0
        for i in range(1, len(L)):
            if left and close[i] < stop:
                left = 0
            lv = L[max(0, i - look):i]          # solo livelli confermati PRIMA di questa candela
            lv = lv[~np.isnan(lv)]
            hit = lv[(low[i] <= lv * (1 + tol)) & (close[i - 1] > lv * (1 + tol)) & (close[i] > lv)]
            if len(hit):
                left, stop = keep, hit.min() * 0.98
            pos[i] = 1.0 if left else 0.0
            left = max(0, left - 1)
        return pd.Series(pos, index=d.index).where(sma(d["close"], look).notna())
    return f


def near_ath(d):
    a = d["high"].cummax()
    return b(d["close"] > 0.9 * a, sma(d["close"], 200))


def ath_break(d):
    a = d["high"].cummax().shift()
    return hold_n(d["close"] > a, 20, sma(d["close"], 200))


def round_break(d):
    c, pc = d["close"], d["close"].shift()
    step = 10 ** np.floor(np.log10(pc))
    return hold_n(np.floor(c / step) > np.floor(pc / step), 10, sma(c, 14))


def period_open(freq):
    """Sopra l'apertura del mese o dell'anno in corso."""
    def f(d):
        ot = d["open_time"] if "open_time" in d else pd.Series(d.index, index=d.index)
        key = ot.dt.tz_localize(None).dt.to_period(freq)
        return b(d["close"] > d["open"].groupby(key.to_numpy()).transform("first"))
    return f


def prev_month(col):
    def f(d):
        key = d["open_time"].dt.tz_localize(None).dt.to_period("M")
        m = d.groupby(key.to_numpy()).agg(high=("high", "max"), low=("low", "min"))
        prev = pd.Series(m[col].shift().reindex(key.to_numpy()).to_numpy(), index=d.index)
        lo = pd.Series(m["low"].shift().reindex(key.to_numpy()).to_numpy(), index=d.index)
        return hold(d["close"] > prev, d["close"] < lo, prev)
    return f


def fib_bounce(d, n=10):
    """Trend rialzista (ultimo swing = massimo): compra il tocco del ritracciamento 0,618, tieni 10 giorni."""
    hi, lo = swings(d, n)
    H, L = hi.ffill(), lo.ffill()
    lvl = (H - 0.618 * (H - L)).shift()
    touch = (d["low"] <= lvl) & (d["close"].shift() > lvl) & (d["close"] > lvl) & (H > L).shift(fill_value=False)
    return hold_n(touch, 10, pd.concat([H, L], axis=1).max(axis=1, skipna=False))


# ------------------------------------------------------------------ dati esterni
def series(file, times, fn, allow=frozenset({"ok"})):
    """Trasforma la serie sulle SUE osservazioni, poi la aggancia tramite available_at."""
    df = load_pit(file, allow=set(allow))
    df = df[df["available_at"].notna()]
    df["x"] = fn(df).to_numpy(float)
    return asof(df, times, ["x"], allow=set(allow))["x"].set_axis(times)


def col(df):
    return df["close"] if "close" in df else df["value"]


def ext_sma(file, sign, n=50, allow=frozenset({"ok"})):
    return lambda d: _sgn(series(file, d.index, lambda x: col(x) - sma(col(x), n), allow), sign)


def ext_mom(file, sign, n=20, allow=frozenset({"ok"})):
    return lambda d: _sgn(series(file, d.index, lambda x: col(x) - col(x).shift(n), allow), sign)


def _sgn(x, sign):
    return b(sign * x > 0, x)


def ratio(fa, fb, sign, kind, n):
    """Rapporto tra due serie Yahoo nello stesso giorno (noto quando sono note entrambe)."""
    def f(d):
        a, bb = load_pit(fa), load_pit(fb)
        m = a[["date", "close", "available_at"]].merge(bb[["date", "close", "available_at"]], on="date")
        m["value"] = m["close_x"] / m["close_y"]
        m["available_at"] = m[["available_at_x", "available_at_y"]].max(axis=1)
        m = m.sort_values("available_at")
        m.attrs.update(pit_file=f"{fa}/{fb}", pit_status="ok")
        m["x"] = m["value"] - (sma(m["value"], n) if kind == "sma" else m["value"].shift(n))
        return _sgn(asof(m, d.index, ["x"])["x"].set_axis(d.index), sign)
    return f


def eth_btc(kind, n):
    def f(d):
        e = series("yahoo/ETH-USD.csv", d.index, col) / d["close"]
        x = e - (sma(e, n) if kind == "sma" else e.shift(n))
        return _sgn(x, 1)
    return f


def net_liquidity(times):
    w = series("fred/WALCL.csv", times, col)
    return w - series("fred/WTREGEN.csv", times, col) - 1000 * series("fred/RRPONTSYD.csv", times, col)


def net_liq_up(d):
    x = net_liquidity(d.index)
    return b(x > x.shift(91), x.shift(91))


def vintage_growth(sid, months, accel):
    """Variazione su `months` mesi come nota allora; accel: confrontata con tre mesi prima."""
    def f(d):
        t = d.index[(d.index.weekday == 0) & (d.index.hour == 0)]
        lags = (0, months, 3, months + 3)
        k = as_known_at(f"alfred/{sid}_vintages.csv", t, lags=lags)
        g = k["value_lag0"] / k[f"value_lag{months}"] - 1
        x = g - (k["value_lag3"] / k[f"value_lag{months + 3}"] - 1) if accel else g
        x = pd.Series(x.to_numpy(float), index=t).reindex(d.index).ffill()
        return x
    return f


def m2_growth(d):
    x = vintage_growth("M2SL", 6, False)(d)
    return b(x > 0.02, x)       # più del 2% in sei mesi (circa 4% l'anno)


def cpi_cooling(d):
    x = vintage_growth("CPIAUCSL", 12, True)(d)
    return b(x < 0, x)


def fed_not_hiking(d):
    x = series("fred/DFEDTARU.csv", d.index, col)
    return b(x <= x.shift(90), x.shift(90))


def fed_easing(d):
    x = series("fred/DFEDTARU.csv", d.index, col)
    return b(x < x.shift(180), x.shift(180))


# derivati
def funding7(times):
    return series("binance/funding_btcusdt.csv", times, lambda x: x["funding_rate"].rolling(21).mean())


def funding_not_crowded(d):
    f = funding7(d.index)
    q = f.rolling(365, min_periods=180).quantile(0.8)
    return b(f <= q, q)


def funding_negative(d):
    f = funding7(d.index)
    return hold_n(f < 0, 7, f)


def funding_positive(d):
    f = funding7(d.index)
    return b(f > 0.0001, f)     # sopra il valore neutro di Binance (0,01% ogni 8 ore)


def metric(name, times):
    return series("binance/metrics_btcusdt_4h.csv", times, lambda x: x[name])


def oi_flush(d):
    x = metric("open_interest_btc", d.index)
    return hold_n(x / x.shift(3) - 1 < -0.10, 10, x.shift(3))


def oi_price_up(d):
    x = metric("open_interest_btc", d.index)
    return b((x > x.shift(7)) & (d["close"] > d["close"].shift(7)), x.shift(7))


def retail_ls_low(d):
    x = metric("account_ls_ratio", d.index)
    q = x.rolling(180, min_periods=90).median()
    return b(x < q, q)


def top_trader_high(d):
    x = metric("top_trader_position_ls_ratio", d.index)
    q = x.rolling(180, min_periods=90).median()
    return b(x > q, q)


def taker_buying(d):
    x = metric("taker_buy_sell_ratio_mean", d.index).rolling(7).mean()
    q = x.rolling(180, min_periods=90).median()
    return b(x > q, q)


def cvd_up(d):
    raise InputNotCleared("CVD Binance: OHLCV e provenienza non verificati")


def cot_rising(kind):
    def net(x):
        n = x[f"{kind}_positions_long"] - x[f"{kind}_positions_short"]
        r = n / x["open_interest_all"]
        return r - r.shift(4)
    return lambda d: _sgn(series("cftc/cot_cme_bitcoin.csv", d.index, net), 1)


# on-chain e sentiment
def fng(times):
    return series("alternative_me/fear_greed.csv", times, col)


def fng_fear_buy(d):
    x = fng(d.index)
    return hold(x < 25, x > 50, x)


def fng_greed_on(d):
    x = fng(d.index)
    return b(x > 50, x)


def fng_no_extreme(d):
    x = fng(d.index)
    return b(x <= 75, x)


def ext_cross(file, fast, slow, sign=1, allow=frozenset({"ok"})):
    return lambda d: _sgn(series(file, d.index, lambda x: sma(col(x), fast) - sma(col(x), slow), allow), sign)


def puell(lo_buy):
    def f(d):
        x = series("blockchain_com/miners-revenue.csv", d.index, lambda z: col(z) / sma(col(z), 365))
        return b(x < 0.6, x) if lo_buy else b(x < 2.5, x)
    return f


def mvrv(cap):
    def f(d):
        x = series("coinmetrics/CapMVRVCur.csv", d.index, col, ALL)
        return b(x < cap, x)
    return f


def netflow_out(d):
    i = series("coinmetrics/FlowInExNtv.csv", d.index, col, ALL)
    o = series("coinmetrics/FlowOutExNtv.csv", d.index, col, ALL)
    x = (i - o).rolling(7).sum()
    return b(x < 0, x)


# calendario (deterministico)
def weekday_only(d):
    # la posizione decisa a `t` rende nel giorno che inizia a t
    return b(pd.Series(d.index.weekday < 5, index=d.index))


def turn_of_month(d):
    t = d.index
    return b(pd.Series((t.day <= 3) | (t.day > t.days_in_month - 3), index=t))


def no_september(d):
    return b(pd.Series(d.index.month != 9, index=d.index))


def winter(d):
    return b(pd.Series((d.index.month >= 11) | (d.index.month <= 4), index=d.index))


def halving_window(d):
    x = series("eventi/giorni_dal_halving.csv", d.index, lambda z: z["days_since_halving"])
    return b(x <= 540, x)


def pre_fomc(d):
    raise InputNotCleared("Calendario FOMC: serve un export con vintage effettivamente noto a ogni decisione")


def moon(d):
    x = series("placebo/moon_phase.csv", d.index, col)
    return b(x > 0.5, x)


def sunspots(d):
    return ext_sma("placebo/sunspots_daily.csv", 1, 50, ALL)(d)


# ------------------------------------------------------------------ combinazioni (fissate prima)
TREND_PARTS = [above_sma(50), above_sma(100), above_sma(200), roc(30), roc(90), roc(180)]


def trend_vote(d):
    """Media di sei regole di trend: posizione da 0 a 1 in sesti."""
    return pd.concat([f(d) for f in TREND_PARTS], axis=1).mean(axis=1, skipna=False)


def trend_and(other):
    def f(d):
        v, o = b(trend_vote(d) > 0.5, trend_vote(d)), other(d)
        return (v * o)
    return f


def confluence(d):
    """Voto di sei blocchi diversi: trend, struttura (swing), azioni, dollaro, volatilità, liquidità. Dentro se >= 4."""
    parts = [b(trend_vote(d) > 0.5, trend_vote(d)), swing_break(5)(d), ext_sma("yahoo/_NDX.csv", 1)(d),
             ext_sma("yahoo/DX-Y.NYB.csv", -1)(d), ext_sma("yahoo/_VIX.csv", -1)(d), net_liq_up(d)]
    s = pd.concat(parts, axis=1).sum(axis=1, skipna=False)
    return b(s >= 4, s)


@dataclass
class Rule:
    id: str
    family: str
    name: str
    fn: Callable
    tf: str = "1d"
    status: str = "ok"


def _r(fam, *items, tf="1d", status="ok"):
    return [Rule(i, fam, n, f, tf, status) for i, n, f in items]


from backtest_engine import BTC  # noqa: E402
from point_in_time import ROOT as EXT  # noqa: E402

BINANCE_1D = BTC / "binance_btcusdt_1d.csv"

# (sigla, file, segno atteso per BTC, nome): il segno viene dalla teoria nel README, non dai dati
ASSETS = [
    ("ndx", "yahoo/_NDX.csv", 1, "Nasdaq 100"), ("spx", "yahoo/_GSPC.csv", 1, "S&P 500"),
    ("rut", "yahoo/_RUT.csv", 1, "Russell 2000"), ("sox", "yahoo/_SOX.csv", 1, "Semiconduttori"),
    ("stoxx", "yahoo/_STOXX50E.csv", 1, "Euro Stoxx 50"), ("n225", "yahoo/_N225.csv", 1, "Nikkei 225"),
    ("hsi", "yahoo/_HSI.csv", 1, "Hang Seng"), ("kospi", "yahoo/_KS11.csv", 1, "KOSPI"),
    ("dxy", "yahoo/DX-Y.NYB.csv", -1, "Dollaro (DXY)"), ("jpy", "yahoo/JPY_X.csv", 1, "USD/JPY"),
    ("cny", "yahoo/CNY_X.csv", -1, "USD/CNY"), ("gold", "yahoo/GC_F.csv", 1, "Oro"),
    ("copper", "yahoo/HG_F.csv", 1, "Rame"), ("wti", "yahoo/CL_F.csv", 1, "Petrolio WTI"),
    ("vix", "yahoo/_VIX.csv", -1, "VIX"), ("move", "yahoo/_MOVE.csv", -1, "MOVE"),
    ("hyg", "yahoo/HYG.csv", 1, "High yield (HYG)"), ("us10y", "fred/DGS10.csv", -1, "Treasury 10y"),
    ("us2y", "fred/DGS2.csv", -1, "Treasury 2y"), ("real10", "fred/DFII10.csv", -1, "Tasso reale 10y"),
    ("be10", "fred/T10YIE.csv", 1, "Breakeven 10y"), ("mstr", "yahoo/MSTR.csv", 1, "Strategy (MSTR)"),
    ("coin", "yahoo/COIN.csv", 1, "Coinbase (COIN)"), ("eth", "yahoo/ETH-USD.csv", 1, "Ether"),
]

PRICE_RULES = (
    _r("trend",
       ("sma20", "Prezzo > media 20g", above_sma(20)), ("sma50", "Prezzo > media 50g", above_sma(50)),
       ("sma100", "Prezzo > media 100g", above_sma(100)), ("sma140", "Prezzo > media 20 settimane", above_sma(140)),
       ("sma200", "Prezzo > media 200g", above_sma(200)), ("x20_100", "Media 20 > media 100", cross(20, 100)),
       ("golden", "Golden cross (media 50 > 200)", cross(50, 200)), ("ema_x", "EMA 50 > EMA 200", cross(50, 200, ema)),
       ("macd", "MACD 12/26/9 sopra il segnale", macd), ("roc30", "Rendimento 30g > 0", roc(30)),
       ("roc90", "Rendimento 90g > 0", roc(90)), ("roc180", "Rendimento 180g > 0", roc(180)),
       ("roc365", "Rendimento 365g > 0", roc(365)), ("don20", "Donchian 20/10", donchian(20, 10)),
       ("don55", "Donchian 55/20", donchian(55, 20)), ("supertrend", "Supertrend 10/3", supertrend),
       ("adx", "ADX > 25 e +DI > -DI", adx_di), ("ichimoku", "Prezzo sopra la nuvola Ichimoku", ichimoku))
    + _r("momentum e mean reversion",
         ("rsi50", "RSI 14 > 50", rsi_above()), ("rsi_rev", "Compra RSI < 30, esci > 50", rsi_revert),
         ("rsi_70", "Fuori quando RSI > 70", rsi_no_overbought), ("rsi2", "RSI 2 < 10 in trend rialzista", rsi2_pullback),
         ("bb_rev", "Compra sotto la banda di Bollinger inferiore", boll_revert),
         ("bb_brk", "Rottura della banda di Bollinger superiore", boll_break),
         ("squeeze", "Squeeze di Bollinger e rottura", boll_squeeze), ("stoch", "Stocastico: compra < 20, esci > 80", stoch),
         ("mayer_cap", "Fuori con Mayer multiple > 2,4", mayer_cap), ("mayer_low", "Dentro solo con Mayer < 0,8", mayer_low))
    + _r("volume e volatilità",
         ("obv", "OBV sopra la sua media 50", obv_trend), ("vwma50", "Prezzo > VWMA 50", vwma(50)),
         ("vol_brk", "Massimo a 20g con volume 1,5x", volume_break), ("vol_low", "Volatilità 30g sotto la mediana annua", vol_low),
         ("vol_tgt", "Esposizione per volatilità 40%", vol_target))
    + _r("candele",
         ("engulf", "Bullish engulfing, tieni 5g", engulfing), ("hammer", "Hammer sotto la media 20, tieni 5g", hammer),
         ("inside", "Rottura di inside bar, tieni 5g", inside_break))
    + _r("supporti e resistenze",
         ("sw_brk3", "Rottura resistenza swing N=3", swing_break(3)), ("sw_brk5", "Rottura resistenza swing N=5", swing_break(5)),
         ("sw_brk10", "Rottura resistenza swing N=10", swing_break(10)),
         ("sw_bnc3", "Rimbalzo su supporto swing N=3", swing_bounce(3)), ("sw_bnc5", "Rimbalzo su supporto swing N=5", swing_bounce(5)),
         ("sw_bnc10", "Rimbalzo su supporto swing N=10", swing_bounce(10)),
         ("near_ath", "Entro il 10% dal massimo storico", near_ath), ("ath_brk", "Nuovo massimo storico, tieni 20g", ath_break),
         ("round", "Rottura di un numero tondo, tieni 10g", round_break), ("m_open", "Sopra l'apertura del mese", period_open("M")),
         ("y_open", "Sopra l'apertura dell'anno", period_open("Y")), ("pm_high", "Rottura massimo del mese prima", prev_month("high")),
         ("fib618", "Rimbalzo sul ritracciamento 0,618", fib_bounce))
)

H4_RULES = _r("trend e livelli su 4h",
              ("h4_sma50", "4h: prezzo > media 50", above_sma(50)), ("h4_sma200", "4h: prezzo > media 200", above_sma(200)),
              ("h4_macd", "4h: MACD sopra il segnale", macd), ("h4_don20", "4h: Donchian 20/10", donchian(20, 10)),
              ("h4_don55", "4h: Donchian 55/20", donchian(55, 20)), ("h4_rsi_rev", "4h: compra RSI < 30, esci > 50", rsi_revert),
              ("h4_bb_rev", "4h: compra sotto Bollinger inferiore", boll_revert), ("h4_sw_brk5", "4h: rottura resistenza swing N=5", swing_break(5)),
              ("h4_sw_bnc5", "4h: rimbalzo su supporto swing N=5", swing_bounce(5, look=540)), tf="4h")

CROSS_RULES = (
    [Rule(f"{k}_sma", "altri asset", f"{n} {'sopra' if s > 0 else 'sotto'} la media 50", ext_sma(f, s)) for k, f, s, n in ASSETS]
    + [Rule(f"{k}_mom", "altri asset", f"{n} {'in salita' if s > 0 else 'in discesa'} su 20 sedute", ext_mom(f, s)) for k, f, s, n in ASSETS]
    + _r("altri asset",
         ("cugc", "Rame/oro in salita su 20 sedute", ratio("yahoo/HG_F.csv", "yahoo/GC_F.csv", 1, "mom", 20)),
         ("hygief", "HYG/IEF sopra la media 50", ratio("yahoo/HYG.csv", "yahoo/IEF.csv", 1, "sma", 50)),
         ("vixts", "VIX/VIX3M sotto la media 50", ratio("yahoo/_VIX.csv", "yahoo/_VIX3M.csv", -1, "sma", 50)),
         ("ethbtc_sma", "ETH/BTC sopra la media 50", eth_btc("sma", 50)), ("ethbtc_mom", "ETH/BTC in salita su 20g", eth_btc("mom", 20)))
)

DATA_RULES = (
    _r("macro e liquidità",
       ("netliq", "Liquidità netta Fed in aumento su 13 settimane", net_liq_up),
       ("walcl", "Bilancio Fed in aumento su 13 settimane", ext_mom("fred/WALCL.csv", 1, 13)),
       ("tga", "TGA in calo su 4 settimane", ext_mom("fred/WTREGEN.csv", -1, 4)),
       ("m2", "M2 USA > +2% in 6 mesi (versioni dell'epoca)", m2_growth),
       ("cpi", "Inflazione annua in calo su 3 mesi (versioni dell'epoca)", cpi_cooling),
       ("nohike", "Fed ferma o in taglio negli ultimi 90g", fed_not_hiking), ("ease", "Fed in taglio negli ultimi 180g", fed_easing))
    + _r("derivati e posizionamento",
         ("fund_cap", "Funding 7g non estremo (sotto l'80° percentile)", funding_not_crowded),
         ("fund_neg", "Funding 7g negativo, tieni 7g", funding_negative), ("fund_pos", "Funding 7g sopra il neutro", funding_positive),
         ("oi_flush", "Crollo OI > 10% in 3g, tieni 10g", oi_flush), ("oi_up", "OI e prezzo in salita su 7g", oi_price_up),
         ("retail", "Long/short retail sotto la mediana", retail_ls_low), ("top", "Long/short top trader sopra la mediana", top_trader_high),
         ("taker", "Taker buy/sell 7g sopra la mediana", taker_buying), ("cvd", "CVD Binance 20g positivo", cvd_up),
         ("cot_lev", "COT CME: hedge fund netti in aumento su 4 report", cot_rising("lev_money")),
         ("cot_am", "COT CME: asset manager netti in aumento su 4 report", cot_rising("asset_mgr")))
    + _r("on-chain e sentiment",
         ("fng_fear", "Fear & Greed: compra < 25, esci > 50", fng_fear_buy), ("fng_greed", "Fear & Greed > 50", fng_greed_on),
         ("fng_cap", "Fuori con Fear & Greed > 75", fng_no_extreme),
         ("ribbon", "Hash ribbon: hashrate media 30 > 60", ext_cross("blockchain_com/hash-rate.csv", 30, 60)),
         ("addr", "Indirizzi attivi: media 30 > 90", ext_cross("blockchain_com/n-unique-addresses.csv", 30, 90)),
         ("puell_low", "Puell multiple < 0,6", puell(True)), ("puell_cap", "Puell multiple < 2,5", puell(False)),
         ("wiki_up", "Wikipedia: visite media 7 > 90", ext_cross("altri/wikipedia_en_Bitcoin.csv", 7, 90)),
         ("wiki_dn", "Wikipedia: visite media 7 < 90", ext_cross("altri/wikipedia_en_Bitcoin.csv", 7, 90, -1)))
    + _r("on-chain e sentiment",
         ("mvrv1", "MVRV < 1", mvrv(1.0)), ("mvrv3", "MVRV < 3", mvrv(3.0)), ("netflow", "Deflusso netto dagli exchange su 7g", netflow_out),
         ("stable", "Stablecoin in aumento su 30g", ext_mom("defillama/stablecoins_total.csv", 1, 30, ALL)),
         ("dom", "Dominance BTC in aumento su 30g", lambda d: _sgn(series("cmc_global/dominance.csv", d.index, lambda x: x["btc_dom"] - x["btc_dom"].shift(30), ALL), 1)),
         status="esplorativa")
    + _r("calendario",
         ("weekday", "Solo lunedì-venerdì", weekday_only), ("tom", "Ultimi 3 e primi 3 giorni del mese", turn_of_month),
         ("no_sep", "Fuori a settembre", no_september), ("winter", "Solo novembre-aprile", winter),
         ("pre_fomc", "Giorno del FOMC e vigilia", pre_fomc))
    + _r("calendario", ("halving", "Primi 540 giorni dopo l'halving", halving_window), status="esplorativa")
    + _r("placebo", ("moon", "Luna illuminata oltre metà", moon), ("sun", "Macchie solari sopra la media 50", sunspots), status="placebo")
)

COMBO_RULES = _r("combinazioni",
                 ("vote", "Voto di 6 regole di trend (posizione 0-100%)", trend_vote),
                 ("vote_vol", "Voto di trend x volatilità 40%", lambda d: (trend_vote(d) * vol_target(d) * 10).round() / 10),
                 ("t_ndx", "Trend e Nasdaq sopra la media 50", trend_and(ext_sma("yahoo/_NDX.csv", 1))),
                 ("t_dxy", "Trend e dollaro sotto la media 50", trend_and(ext_sma("yahoo/DX-Y.NYB.csv", -1))),
                 ("t_vix", "Trend e VIX sotto la media 50", trend_and(ext_sma("yahoo/_VIX.csv", -1))),
                 ("t_liq", "Trend e liquidità netta in aumento", trend_and(net_liq_up)),
                 ("t_swing", "Trend e struttura swing N=5 rialzista", trend_and(swing_break(5))),
                 ("t_fund", "Trend e funding non estremo", trend_and(funding_not_crowded)),
                 ("conf", "Confluenza: almeno 4 blocchi su 6", confluence))

RULES = PRICE_RULES + H4_RULES + CROSS_RULES + DATA_RULES + COMBO_RULES
