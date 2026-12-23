"""Motore di backtest: esecuzione, costi, statistiche e test contro il caso.

Convenzioni (fissate prima di vedere qualunque risultato, vedi analysis/backtest_protocollo.md):
- la decisione si prende alla CHIUSURA della candela i, con i soli dati già disponibili;
- si esegue all'APERTURA della candela i+1 e la posizione rende fino all'apertura della i+2;
- ogni variazione di posizione paga COST per lato (commissione + slippage);
- la liquidità fuori mercato rende zero;
- HOLDOUT_START è una data FISSA: nessuna candela aperta da quel giorno in poi viene letta.

Statistica principale: il rendimento "attivo", cioè la strategia meno una posizione COSTANTE con la
stessa esposizione media. Chi sta investito il 60% del tempo in un mercato salito 80 volte guadagna
comunque: quello che interessa è se ha scelto i giorni giusti.

Test contro il caso: la sequenza delle posizioni viene fatta scorrere in cerchio rispetto ai
rendimenti, per tutti gli spostamenti possibili. Ogni spostamento conserva esposizione, numero di
operazioni e durata delle posizioni, ma distrugge il legame temporale con il mercato.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
BTC = REPO / "data" / "btc"
# Il primo degli studi del repo (medie mobili) ha letto dati fino all'8/12/2025: da lì in poi nessuno
# ha mai guardato. La data è fissa: con "oggi meno 12 mesi" l'holdout si consumerebbe a ogni rilancio.
HOLDOUT_START = pd.Timestamp("2025-12-08", tz="UTC")
EVAL_START = pd.Timestamp("2014-01-01", tz="UTC")   # prima i prezzi dipendono dalla fonte (data/btc/README.md)
COST = 0.0015           # 0,15% per lato: 0,10% commissione + 0,05% slippage
COST_STRESS = 0.0030
BAR = {"1h": pd.Timedelta(hours=1), "4h": pd.Timedelta(hours=4), "1d": pd.Timedelta(days=1)}
PERIODS = {"2014-19": ("2014-01-01", "2020-01-01"), "2020-23": ("2020-01-01", "2024-01-01"),
           "2024-25": ("2024-01-01", "2025-12-08")}


def load_bars(source: str = "bitstamp_btcusd", tf: str = "1d") -> pd.DataFrame:
    """Candele chiuse prima dell'holdout; `t` = chiusura della candela = istante di decisione."""
    d = pd.read_csv(BTC / f"{source}_{tf}.csv")
    d["open_time"] = pd.to_datetime(d["open_time"], utc=True)
    d = d.sort_values("open_time")
    d["t"] = d["open_time"] + BAR[tf]
    d = d[d["t"] <= HOLDOUT_START]
    return d.set_index("t")


def forward_returns(bars: pd.DataFrame, delay: int = 0) -> pd.Series:
    """Rendimento da apertura i+1 ad apertura i+2 (più `delay` candele di ritardo nell'esecuzione)."""
    o = bars["open"]
    return o.shift(-2 - delay) / o.shift(-1 - delay) - 1


def bars_per_year(index: pd.DatetimeIndex) -> float:
    return len(index) / ((index[-1] - index[0]).total_seconds() / 86400 / 365.25)


def align(pos: pd.Series, ret: pd.Series, start=EVAL_START) -> tuple[np.ndarray, np.ndarray, pd.DatetimeIndex]:
    """Dal primo istante in cui la regola è definita (e non prima di `start`)."""
    x = pd.DataFrame({"p": pos.reindex(ret.index), "r": ret})
    x = x[(x.index >= start) & x["r"].notna()]
    first = x["p"].first_valid_index()
    if first is None:
        return np.array([]), np.array([]), x.index[:0]
    x = x.loc[first:]
    return x["p"].fillna(0).to_numpy(float), x["r"].to_numpy(float), x.index


def costs(p: np.ndarray, cost: float) -> np.ndarray:
    """Costo pagato a ogni candela: variazione di posizione, ingresso iniziale compreso."""
    return np.abs(np.diff(p, prepend=0.0)) * cost


def curve_stats(net: np.ndarray, ppy: float) -> dict:
    eq = np.cumprod(1 + net)
    dd = eq / np.maximum.accumulate(np.concatenate([[1.0], eq]))[1:] - 1
    sd = net.std(ddof=1)
    return {"cagr": eq[-1] ** (ppy / len(net)) - 1, "vol": sd * np.sqrt(ppy),
            "sharpe": net.mean() / sd * np.sqrt(ppy) if sd > 0 else np.nan, "mdd": dd.min()}


def active(p: np.ndarray, r: np.ndarray, cost: float) -> np.ndarray:
    return (p - p.mean()) * r - costs(p, cost)


def tstat(a: np.ndarray) -> float:
    sd = a.std(ddof=1)
    return a.mean() / sd * np.sqrt(len(a)) if sd > 0 else 0.0


def shift_tstats(p: np.ndarray, r: np.ndarray, cost: float) -> np.ndarray:
    """t del rendimento attivo per TUTTI gli spostamenti circolari (indice 0 = regola vera)."""
    n = len(r)
    q, c = p - p.mean(), costs(p, cost)
    fr, fr2 = np.fft.rfft(r), np.fft.rfft(r * r)

    def xc(a, fb):   # somma_i a[i-s] * b[i] per ogni s
        return np.fft.irfft(np.conj(np.fft.rfft(a)) * fb, n)

    s1 = xc(q, fr) - c.sum()
    s2 = xc(q * q, fr2) - 2 * xc(q * c, fr) + (c * c).sum()
    m = s1 / n
    var = np.maximum((s2 - n * m * m) / (n - 1), 1e-18)
    return m / np.sqrt(var / n)


def evaluate(pos: pd.Series, ret: pd.Series, ret_delay: pd.Series | None = None, start=EVAL_START) -> dict | None:
    """Tutte le misure di una regola. None se la storia è più corta di due anni o la posizione è costante."""
    p, r, idx = align(pos, ret, start)
    if len(p) < 50 or (idx[-1] - idx[0]).days < 730 or p.std() == 0:
        return None
    ppy = bars_per_year(idx)
    net = p * r - costs(p, COST)
    a = active(p, r, COST)
    bh = curve_stats(r, ppy)
    out = {"from": idx[0].date().isoformat(), "n": len(p), "exposure": p.mean(),
           "trades_yr": np.abs(np.diff(p, prepend=0.0)).sum() / 2 / len(p) * ppy,
           **curve_stats(net, ppy), "bh_cagr": bh["cagr"], "bh_sharpe": bh["sharpe"], "bh_mdd": bh["mdd"],
           "alpha": a.mean() * ppy, "t": tstat(a),
           "alpha_stress": active(p, r, COST_STRESS).mean() * ppy}
    for k, (b, e) in PERIODS.items():
        m = (idx >= pd.Timestamp(b, tz="UTC")) & (idx < pd.Timestamp(e, tz="UTC"))
        # almeno un anno di dati e una posizione non costante nel periodo
        out[f"alpha_{k}"] = active(p[m], r[m], COST).mean() * ppy if m.sum() > ppy * 0.9 and p[m].std() > 0 else np.nan
    if ret_delay is not None:
        p2, r2, _ = align(pos, ret_delay, start)
        out["alpha_delay"] = active(p2, r2, COST).mean() * ppy
    ts = shift_tstats(p, r, COST)
    out["p"] = float((ts >= ts[0] - 1e-9).mean())
    out["_shifts"] = ts
    return out


def add_multiple_testing(res: pd.DataFrame, shifts: list[np.ndarray], n_draws: int = 5000, seed: int = 0) -> pd.DataFrame:
    """p corretto per il numero di regole provate.

    p_fwer: probabilità che, a caso, ALMENO UNA delle regole provate faccia un t così alto. Lo stesso
    spostamento (in frazione della storia) è applicato a tutte, così le regole simili restano simili.
    q_bh: quota attesa di falsi positivi tra le regole con p uguale o più basso (Benjamini-Hochberg).
    """
    u = np.random.default_rng(seed).random(n_draws)
    mx = np.max([s[(u * len(s)).astype(int)] for s in shifts], axis=0)
    res = res.copy()
    res["p_fwer"] = [(1 + (mx >= t).sum()) / (n_draws + 1) for t in res["t"]]
    res.attrs["t_crit_5pct"] = float(np.quantile(mx, 0.95))     # t che la regola più fortunata supera nel 5% dei casi
    # aggiunto DOPO aver visto i risultati (fuori protocollo): lo stesso controllo sul lato opposto,
    # per le regole che scelgono i giorni peggio del caso
    mn = np.min([s[(u * len(s)).astype(int)] for s in shifts], axis=0)
    res["p_fwer_neg"] = [(1 + (mn <= t).sum()) / (n_draws + 1) for t in res["t"]]
    p = res["p"].to_numpy()
    o = np.argsort(p)
    q = np.minimum.accumulate((p[o] * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
    res.loc[res.index[o], "q_bh"] = np.minimum(q, 1)
    return res
