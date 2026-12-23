"""Motore di backtest: esecuzione, costi, statistiche e test contro il caso.

Convenzioni (fissate prima di vedere qualunque risultato, vedi analysis/backtest_protocollo.md):
- la decisione si prende alla CHIUSURA della candela i, con i soli dati già disponibili;
- si esegue all'APERTURA della candela i+1 e la posizione rende fino all'apertura della i+2;
- ogni variazione di posizione paga COST per lato (commissione + slippage);
- la liquidità fuori mercato rende zero;
- HOLDOUT_START è una data FISSA; si accettano solo esportazioni di addestramento separate e approvate.

Statistica principale: il rendimento "attivo", cioè la strategia meno una posizione COSTANTE con la
stessa esposizione media. Chi sta investito il 60% del tempo in un mercato salito 80 volte guadagna
comunque: quello che interessa è se ha scelto i giorni giusti.

Test contro il caso: la sequenza delle posizioni viene fatta scorrere in cerchio rispetto ai
rendimenti, per tutti gli spostamenti possibili. Ogni spostamento conserva esposizione, numero di
operazioni e durata delle posizioni, ma distrugge il legame temporale con il mercato.
"""

from __future__ import annotations

from pathlib import Path
import hashlib
import io

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
BTC = REPO / "data" / "btc"
# Cutoff storico fisso per questo studio; altri studi del repo hanno usato date diverse.
# Non è una garanzia che l'intero progetto non abbia già esplorato l'holdout.
HOLDOUT_START = pd.Timestamp("2025-12-08", tz="UTC")
EVAL_START = pd.Timestamp("2014-01-01", tz="UTC")   # prima i prezzi dipendono dalla fonte (data/btc/README.md)
COST = 0.0015           # 0,15% per lato: 0,10% commissione + 0,05% slippage
COST_STRESS = 0.0030
BAR = {"1h": pd.Timedelta(hours=1), "4h": pd.Timedelta(hours=4), "1d": pd.Timedelta(days=1)}
PERIODS = {"2014-19": ("2014-01-01", "2020-01-01"), "2020-23": ("2020-01-01", "2024-01-01"),
           "2024-25": ("2024-01-01", "2025-12-08")}


class InputNotCleared(RuntimeError):
    """Fonte non utilizzabile per la ricerca: fermarsi prima di leggere dati."""


# Registro volutamente vuoto finché non vengono verificati diritti, provenienza,
# disponibilità storica e separazione fisica dall'holdout di una specifica esportazione.
# Chiave = (source, timeframe); valore = (nome file, SHA256 esatto, URL/nota della
# verifica). Il solo nome del provider o un flag del catalogo non è un'autorizzazione.
APPROVED_TRAINING_EXPORTS: dict[tuple[str, str], tuple[str, str, str]] = {}
TRAINING_EXPORT_DIR: Path | None = None


def configure_training_exports(directory: Path):
    global TRAINING_EXPORT_DIR
    d = directory.resolve(strict=True)
    if not d.is_dir() or d == REPO or REPO in d.parents:
        raise InputNotCleared("Usare una directory separata dal repository e dall'holdout.")
    TRAINING_EXPORT_DIR = d


def validate_bars(d: pd.DataFrame, tf: str) -> pd.DataFrame:
    """OHLCV UTC, senza duplicati/gap, barre interamente chiuse entro il cutoff."""
    d = d.copy()
    d["open_time"] = pd.to_datetime(d["open_time"], utc=True, errors="raise")
    d = d.sort_values("open_time")
    utc = pd.DatetimeIndex(d["open_time"]).as_unit("ns")
    delta = BAR[tf]
    if len(utc) < 2 or utc.hasnans or utc.has_duplicates:
        raise ValueError("Barre assenti, non datate o duplicate.")
    if (utc.asi8 % delta.value != 0).any() or (utc[1:] - utc[:-1] != delta).any():
        raise ValueError("Serie OHLCV UTC non consecutiva/allineata: correggere i gap, non comprimere il tempo.")
    if utc[-1] + delta > HOLDOUT_START:
        raise InputNotCleared("Esportazione contaminata dall'holdout: non filtrare a posteriori.")
    values = d[["open", "high", "low", "close", "volume"]].to_numpy(float)
    if not np.isfinite(values).all() or (values[:, :4] <= 0).any() or (values[:, 4] < 0).any():
        raise ValueError("OHLCV non finiti o non validi.")
    if (d["high"] < d[["open", "close", "low"]].max(axis=1)).any() or (d["low"] > d[["open", "close", "high"]].min(axis=1)).any():
        raise ValueError("High/low incoerenti.")
    d["t"] = d["open_time"] + delta
    return d.set_index("t")


def load_bars(source: str = "bitstamp_btcusd", tf: str = "1d") -> pd.DataFrame:
    """Solo export fisicamente pre-cutoff, verificato e registrato prima di leggerlo."""
    spec = APPROVED_TRAINING_EXPORTS.get((source, tf))
    if spec is None or TRAINING_EXPORT_DIR is None:
        raise InputNotCleared(f"{source}/{tf}: nessun export OHLCV con diritti e cutoff verificati.")
    name, expected, review = spec
    path = (TRAINING_EXPORT_DIR / name).resolve(strict=True)
    if not review or path.parent != TRAINING_EXPORT_DIR or REPO in path.parents:
        raise InputNotCleared("Percorso di ricerca o attestazione non valida.")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise InputNotCleared("Digest differente dall'esportazione fisicamente segregata verificata.")
    return validate_bars(pd.read_csv(io.BytesIO(raw)), tf)


def forward_returns(bars: pd.DataFrame, delay: int = 0, tf: str = "1d", *, delay_hours: int | None = None) -> pd.Series:
    """Decisione a t; open a t+ritardo e open dopo una barra.
    Il ritardo è in numero di barre oppure esplicitamente ore; mai righe sopravvissute a un filtro.
    """
    dt = BAR[tf]
    lag = pd.Timedelta(hours=delay_hours) if delay_hours is not None else delay * dt
    if delay < 0 or lag < pd.Timedelta(0) or lag % dt:
        raise ValueError("Ritardo non allineato alla granularità.")
    t = bars.index
    if not t.is_unique or not t.is_monotonic_increasing:
        raise ValueError("Indice non ordinato/univoco.")
    # indice delle aperture = indice di decisione meno durata della barra
    o = bars["open"].set_axis(t - dt)
    entry = o.reindex(t + lag).set_axis(t)
    exit_ = o.reindex(t + lag + dt).set_axis(t)
    # Richiedere l'intero percorso fino all'uscita, anche con ritardo.
    valid = pd.Series(True, index=t)
    for k in range(1, int(lag / dt) + 2):
        valid &= pd.Series((t + k * dt).isin(t), index=t)
    result = (exit_ / entry - 1).where(valid)
    result.attrs["bar_delta"] = dt
    return result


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
    # Un valore assente non è una posizione flat. Sospendere la regola anziché
    # simulare uscite/ingressi inventati o concatenare tratti sconnessi.
    dt = ret.attrs.get("bar_delta")
    if dt is None and len(ret.index) > 1:
        dt = (ret.index[1:] - ret.index[:-1]).min()
    if (x["p"].isna().any() or not np.isfinite(x[["p", "r"]]).all().all()
            or (len(x) > 1 and (dt is None or dt <= pd.Timedelta(0)
                                or (x.index[1:] - x.index[:-1] != dt).any()))):
        return np.array([]), np.array([]), x.index[:0]
    return x["p"].to_numpy(float), x["r"].to_numpy(float), x.index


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
    if ret_delay is not None:
        common = ret.notna() & ret_delay.reindex(ret.index).notna()
        ret, ret_delay = ret.where(common), ret_delay.reindex(ret.index).where(common)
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
        p2, r2, idx2 = align(pos, ret_delay, start)
        if len(p2) != len(p) or not idx2.equals(idx):
            return None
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
