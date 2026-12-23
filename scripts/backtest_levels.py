"""Supporti e resistenze: event study su ogni tocco, con livelli di controllo (README, sezione 9.4).

Domanda: quando il prezzo tocca un livello "vero", rimbalza più spesso che su un livello finto?

- Prezzi: mediana di Bitstamp, Bitfinex e Coinbase, così lo spike di una sola piattaforma non crea livelli.
- Ogni livello esiste solo da quando era noto (uno swing con N candele di conferma nasce N candele dopo)
  e scade dopo 90 giorni.
- Tocco: la candela prima ha chiuso ad almeno 0,5 ATR dal livello e questa lo raggiunge. Da sopra = supporto,
  da sotto = resistenza. Dopo un tocco lo stesso livello è ignorato per 5 candele.
- Esito: dal prezzo del livello, chi arriva prima tra +1 ATR (rimbalzo) e -1 ATR (rottura)? Se la stessa
  candela tocca entrambi conta come rottura; dopo 20 candele senza esito decide il close.
- Controllo: gli stessi livelli spostati di ±2 e ±3 ATR, trattati in modo identico (numeri tondi: spostati di
  0,25 / 0,4 / 0,6 / 0,75 del passo). Conta solo la DIFFERENZA tra livelli veri e finti.
- Errore standard: bootstrap a blocchi mensili, perché i tocchi arrivano a grappoli.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from backtest_engine import EVAL_START, load_bars
from backtest_signals import atr, sma, swings

LIFE_DAYS, COOL, HORIZON, GAP = 90, 5, 20, 0.5
SHIFTS = (-3.0, -2.0, 2.0, 3.0)
ROUND_SHIFTS = (0.25, 0.4, 0.6, 0.75)
NAMES = {"swing3": "Swing N=3", "swing5": "Swing N=5", "swing10": "Swing N=10", "tondo": "Numeri tondi",
         "mese_hl": "Massimo e minimo del mese prima", "poc": "POC del mese prima (volume profile)",
         "value_area": "Bordi della value area del mese prima", "ap_mese": "Apertura del mese", "ap_anno": "Apertura dell'anno",
         "ath": "Massimo storico precedente", "fib": "Fibonacci 0,382 / 0,5 / 0,618", "sma50": "Media 50", "sma100": "Media 100", "sma200": "Media 200"}


def consensus(tf: str) -> pd.DataFrame:
    parts = [load_bars(s, tf) for s in ("bitstamp_btcusd", "bitfinex_btcusd", "coinbase_btcusd")]
    base = parts[0]
    out = pd.DataFrame({"open_time": base["open_time"]})
    three = base.index >= parts[2].index[0] + pd.Timedelta(days=1)
    for c in ("open", "high", "low", "close"):
        med = pd.concat([p[c].reindex(base.index) for p in parts], axis=1).median(axis=1)
        out[c] = med.where(three, base[c])      # con due sole fonti la mediana non esclude nessuno
    out["high"] = out[["open", "high", "low", "close"]].max(axis=1)
    out["low"] = out[["open", "high", "low", "close"]].min(axis=1)
    out["volume"] = base["volume"]
    return out


def volume_profile(h1: pd.DataFrame) -> pd.DataFrame:
    """POC e value area (70% del volume) di ogni mese concluso, da candele orarie."""
    key = h1["open_time"].dt.tz_localize(None).dt.to_period("M")
    rows = []
    for m, g in h1.groupby(key.to_numpy()):
        month_start = m.start_time.tz_localize("UTC")
        month_end = (m + 1).start_time.tz_localize("UTC")
        expected = pd.date_range(month_start, month_end, freq="h", inclusive="left")
        if not pd.DatetimeIndex(g["open_time"]).equals(expected):
            continue
        x, v = np.log(((g["high"] + g["low"] + g["close"]) / 3).to_numpy()), g["volume"].to_numpy()
        if v.sum() <= 0:
            continue
        w, e = np.histogram(x, bins=50, weights=v)
        mid = (e[1:] + e[:-1]) / 2
        i = j = int(w.argmax())
        while w[i:j + 1].sum() < 0.7 * w.sum():
            lo, hi = w[i - 1] if i else -1, w[j + 1] if j < 49 else -1
            i, j = (i - 1, j) if lo >= hi else (i, j + 1)
        rows.append({"known": (m + 1).start_time.tz_localize("UTC"), "poc": np.exp(mid[w.argmax()]),
                     "val": np.exp(e[i]), "vah": np.exp(e[j + 1])})
    return pd.DataFrame(rows)


def catalog(d: pd.DataFrame, h1: pd.DataFrame, tf: str) -> dict[str, list[tuple[int, int, float]]]:
    """Livelli fissi: (prima candela in cui è attivo, ultima, prezzo)."""
    per = {"4h": 6, "1d": 1}[tf]
    life, n = LIFE_DAYS * per, len(d)
    out: dict[str, list] = {}
    for k in (3, 5, 10):
        hi, lo = swings(d, k)
        out[f"swing{k}"] = [(i + 1, min(n, i + 1 + life), float(x[i])) for x in (hi.to_numpy(), lo.to_numpy())
                            for i in np.flatnonzero(~np.isnan(x))]
    ot = d["open_time"].reset_index(drop=True)
    pm = ot.dt.tz_localize(None).dt.to_period("M")
    starts = np.flatnonzero((pm != pm.shift()).to_numpy())
    ends = np.append(starts[1:], n)
    H, L, O = d["high"].to_numpy(), d["low"].to_numpy(), d["open"].to_numpy()
    out["mese_hl"] = [(s, e, float(v)) for p, s, e in zip(starts[:-1], starts[1:], ends[1:]) for v in (H[p:s].max(), L[p:s].min())]
    out["ap_mese"] = [(s + 1, e, float(O[s])) for s, e in zip(starts, ends)]
    yr = ot.dt.year
    ys = np.flatnonzero((yr != yr.shift()).to_numpy())
    out["ap_anno"] = [(s + 1, e, float(O[s])) for s, e in zip(ys, np.append(ys[1:], n))]
    vp = volume_profile(h1)
    first = {t: i for i, t in enumerate(ot)}
    out["poc"], out["value_area"] = [], []
    for r in vp.itertuples():
        if r.known not in first:
            continue
        s = first[r.known]
        e = int(ends[starts == s][0])
        out["poc"].append((s, e, r.poc))
        out["value_area"] += [(s, e, r.vah), (s, e, r.val)]
    # massimo storico: confermato dopo 30 giorni senza superarlo, attivo finché non viene superato (+90 giorni)
    cm = np.maximum.accumulate(H)
    out["ath"] = []
    for i in np.flatnonzero(np.diff(cm, prepend=0) > 0):
        above = np.flatnonzero(H[i + 1:] > H[i])
        br = i + 1 + above[0] if len(above) else n
        if br - i > 30 * per:
            out["ath"].append((i + 30 * per, min(n, br + life), float(H[i])))
    # Fibonacci tra gli ultimi due swing N=10 confermati, fino al prossimo swing
    hi, lo = (x.to_numpy() for x in swings(d, 10))
    ev = np.flatnonzero(~np.isnan(hi) | ~np.isnan(lo))
    lh = ll = np.nan
    out["fib"] = []
    for j, i in enumerate(ev):
        up = not np.isnan(hi[i])
        lh, ll = (hi[i] if up else lh), (lo[i] if not np.isnan(lo[i]) else ll)
        e = min(n, i + 1 + life, (ev[j + 1] + 1) if j + 1 < len(ev) else n)
        if lh > ll:
            for f in (0.382, 0.5, 0.618):
                out["fib"].append((i + 1, e, lh - f * (lh - ll) if up else ll + f * (lh - ll)))
    # numeri tondi: passo = 10^(cifre del prezzo - 1), attivi quando il prezzo è nella stessa decade
    C = d["close"].to_numpy()
    dec = np.floor(np.log10(C))
    out["tondo"] = []
    # Una decade è attiva soltanto quando il close precedente la segnala.
    # Intervalli contigui: nessun ultimo ritorno nella decade deciso col futuro.
    starts = np.r_[0, np.flatnonzero(dec[1:] != dec[:-1]) + 1]
    ends = np.r_[starts[1:], n]
    for s, e in zip(starts, ends):
        for m in range(1, 11):
            out["tondo"].append((int(s) + 1, min(n, int(e) + 1), m * 10.0 ** dec[s]))
    return out


def touches(d: pd.DataFrame, A: np.ndarray, s: int, e: int, level) -> list[tuple]:
    """Tocchi ed esiti di un livello (numero o array) attivo sulle candele [s, e)."""
    H, L, C = d["_h"], d["_l"], d["_c"]
    s = max(s, 1)
    if e <= s:
        return []
    lv = np.full(e - s, level) if np.isscalar(level) else level[s:e]
    a, pc = A[s - 1:e - 1], C[s - 1:e - 1]     # ATR e close della candela PRIMA: noti al momento del tocco
    sup = (pc >= lv + GAP * a) & (L[s:e] <= lv)
    res = (pc <= lv - GAP * a) & (H[s:e] >= lv)
    out, last, n_prev = [], -COOL - 1, 0
    for k in np.flatnonzero(sup | res):
        if k - last <= COOL:
            continue
        last = k
        i, x, w, side = s + k, lv[k], a[k], (1 if sup[k] else -1)
        r = outcome(H, L, C, i, x, w, side)
        if r is not None:
            out.append((i, side, r[0], r[1], n_prev, x))
        n_prev += 1
    return out


def outcome(H, L, C, i, x, w, side):
    """(tiene?, risultato in ATR) seguendo il prezzo dal livello x. None se la finestra non finisce prima dell'holdout."""
    # Escludere TUTTI i tocchi senza orizzonte completo, anche se la rottura
    # sarebbe osservabile sulla prima candela: evitare censura asimmetrica.
    if not w > 0 or i + HORIZON >= len(C):
        return None
    good, bad = x + side * w, x - side * w
    # candela del tocco: oltre il livello ci si arriva per forza DOPO averlo toccato, quindi la rottura è certa
    if (L[i] <= bad) if side == 1 else (H[i] >= bad):
        return 0.0, -1.0
    for j in range(i + 1, i + HORIZON + 1):
        if (L[j] <= bad) if side == 1 else (H[j] >= bad):
            return 0.0, -1.0
        if (H[j] >= good) if side == 1 else (L[j] <= good):
            return 1.0, 1.0
    r = side * (C[i + HORIZON] - x) / w
    return float(r > 0), float(r)


def study(tf: str) -> pd.DataFrame:
    d, h1 = consensus(tf), consensus("1h")
    A = atr(d).to_numpy()
    arr = {"_h": d["high"].to_numpy(), "_l": d["low"].to_numpy(), "_c": d["close"].to_numpy()}
    t = d.index
    rows = []
    fixed = catalog(d, h1, tf)
    for typ, lv in fixed.items():
        for s, e, x in lv:
            w = A[min(s, len(A) - 1) - 1] if s else np.nan
            if np.isnan(w):
                continue
            if typ == "tondo":
                step = 10 ** np.floor(np.log10(x * 0.999))
                alt = [x + (f - 1) * step for f in ROUND_SHIFTS]
            else:
                alt = [x + k * w for k in SHIFTS]
            for real, xx in [(1, x)] + [(0, y) for y in alt if y > 0]:
                rows += [(typ, real, *z) for z in touches(arr, A, s, e, xx)]
    for n in (50, 100, 200):
        m = sma(d["close"], n).shift().to_numpy()     # media nota alla chiusura precedente
        a1 = np.roll(A, 1)
        s0 = int(np.flatnonzero(~np.isnan(m))[0])
        rows += [(f"sma{n}", 1, *z) for z in touches(arr, A, s0, len(d), m)]
        for k in SHIFTS:
            rows += [(f"sma{n}", 0, *z) for z in touches(arr, A, s0, len(d), m + k * a1)]
    ev = pd.DataFrame(rows, columns=["type", "real", "i", "side", "hold", "pnl", "prior", "level"])
    ev["t"] = t[ev["i"]]
    ev = ev[ev["t"] >= EVAL_START]
    ev["cost_atr"] = 2 * 0.0015 * ev["level"] / A[ev["i"] - 1]
    ev["tf"] = tf
    # confluenza: quanti ALTRI tipi di livello veri sono attivi entro 0,5 ATR dal prezzo toccato
    # (swing N=3, 5 e 10 sono lo stesso tipo: spesso coincidono)
    group = {k: "swing" if k.startswith("swing") else k for k in fixed}
    conf = {g: np.zeros(len(ev), bool) for g in set(group.values())}
    I, X = ev["i"].to_numpy(), ev["level"].to_numpy()
    tol = 0.5 * A[I - 1]
    for typ, lv in fixed.items():
        if not lv:
            continue
        S, E, V = (np.array(z) for z in zip(*lv))
        for q in range(0, len(ev), 2000):
            sl = slice(q, q + 2000)
            near = ((S <= I[sl, None]) & (E > I[sl, None]) & (np.abs(V - X[sl, None]) <= tol[sl, None])).any(axis=1)
            conf[group[typ]][sl] |= near
    own = ev["type"].map(lambda z: group.get(z, z)).to_numpy()
    ev["confluence"] = sum((v & (own != g)).astype(int) for g, v in conf.items())
    return ev


def compare(real: pd.DataFrame, ctrl: pd.DataFrame, col: str = "hold", draws: int = 2000, seed: int = 0) -> dict:
    """Differenza vero - controllo con errore standard da bootstrap a blocchi mensili."""
    both = pd.concat([real.assign(g=1), ctrl.assign(g=0)])
    m = both["t"].dt.tz_localize(None).dt.to_period("M").astype(str)
    s = both.assign(m=m).pivot_table(index="m", columns="g", values=col, aggfunc=["sum", "count"], fill_value=0)
    S1, S0 = s[("sum", 1)].to_numpy(float), s[("sum", 0)].to_numpy(float)
    N1, N0 = s[("count", 1)].to_numpy(float), s[("count", 0)].to_numpy(float)
    w = np.random.default_rng(seed).multinomial(len(s), np.full(len(s), 1 / len(s)), size=draws).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        dd = (w @ S1) / (w @ N1) - (w @ S0) / (w @ N0)
    diff = real[col].mean() - ctrl[col].mean()
    se = np.nanstd(dd, ddof=1)
    return {"n": len(real), "n_ctrl": len(ctrl), "real": real[col].mean(), "ctrl": ctrl[col].mean(), "diff": diff,
            "z": diff / se if se > 0 else np.nan}


def norm_p(z: float) -> float:
    """p a due code dalla normale."""
    from math import erfc, sqrt
    return erfc(abs(z) / sqrt(2)) if np.isfinite(z) else np.nan


def summarize(ev: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (tf, typ, side), g in ev.groupby(["tf", "type", "side"]):
        r, c = g[g["real"] == 1], g[g["real"] == 0]
        if len(r) < 30:
            continue
        x = compare(r, c)
        net = (r["pnl"] - r["cost_atr"]).mean()
        row = {"tf": tf, "type": typ, "side": "supporto" if side == 1 else "resistenza", **x, "p": norm_p(x["z"]),
               "net_atr": net, "net_atr_ctrl": (c["pnl"] - c["cost_atr"]).mean()}
        for k, (b0, e0) in {"2014-19": ("2014", "2020"), "2020-23": ("2020", "2024"), "2024-25": ("2024", "2026")}.items():
            f = lambda z: z[(z["t"] >= pd.Timestamp(b0, tz="UTC")) & (z["t"] < pd.Timestamp(e0, tz="UTC"))]["hold"]
            row[f"diff_{k}"] = f(r).mean() - f(c).mean() if len(f(r)) >= 10 else np.nan
        rows.append(row)
    s = pd.DataFrame(rows).sort_values("p").reset_index(drop=True)
    m = len(s)
    s["p_holm"] = np.minimum(1, np.maximum.accumulate(s["p"] * (m - np.arange(m))))
    return s


def buckets(ev: pd.DataFrame) -> pd.DataFrame:
    """Confluenza e numero di tocchi precedenti: i livelli "forti" tengono di più?"""
    rows = []
    ev = ev[~ev["type"].isin(["swing3", "swing10"])]     # doppioni di swing N=5
    for tf, g in ev.groupby("tf"):
        r, c = g[g["real"] == 1], g[g["real"] == 0]
        for lab, m in [("confluenza 0", r.confluence == 0), ("confluenza 1", r.confluence == 1), ("confluenza 2", r.confluence == 2),
                       ("confluenza 3+", r.confluence >= 3)]:
            rows.append({"tf": tf, "gruppo": lab, **compare(r[m], c[c.confluence == 0])})
        for lab, f in [("primo tocco", lambda z: z.prior == 0), ("secondo tocco", lambda z: z.prior == 1), ("terzo o oltre", lambda z: z.prior >= 2)]:
            rows.append({"tf": tf, "gruppo": lab, **compare(r[f(r)], c[f(c)])})
    return pd.DataFrame(rows)
