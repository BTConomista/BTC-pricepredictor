"""Backtest V7: letture che si fermano prima dei prezzi messi da parte, e correzione per il numero di prove."""

from __future__ import annotations

import io
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), *(str(QUI.parent / v) for v in ("v6", "v4", "v3", "v2")), str(QUI.parent)]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

REPO = QUI.parent.parent
BASE = REPO / "analysis" / "backtest-v7"
FINE = "2025-12-08"                    # la prima data che non si legge
SEME, GIRI = 20261228, 4999
OHLC = ["open", "high", "low", "close"]
# misure di volatilità, stablecoin e liquidità non sono prezzi su cui si fa analisi tecnica; fondi e future su Bitcoin ed Ethereum sarebbero doppioni
ESCLUSI = {"_VIX", "_VIX3M", "_VVIX", "_MOVE", "_SKEW", "USDT-USD", "BIL", "BTC_F", "GBTC", "BITO", "IBIT", "FBTC", "ETH_F"}
CRIPTO = ("ETH-USD", "LTC-USD", "XRP-USD", "DOGE-USD", "SOL-USD")


def leggi(file: Path, colonna: str, fine: str = FINE) -> pd.DataFrame:
    """Riga per riga, in ordine di data: alla prima data vietata si smette, quindi le righe successive non vengono mai lette."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    with open(file, encoding="utf-8") as f:
        testa = next(f)
        k, righe, prima = testa.strip().split(",").index(colonna), [], ""
        for r in f:
            g = r.split(",", k + 1)[k].strip()
            if g[:10] >= fine:
                break
            if g < prima:
                raise ValueError(f"{Path(file).name}: date non in ordine")
            righe.append(r)
            prima = g
    return pd.read_csv(io.StringIO(testa + "".join(righe)))


def orario(borsa: str = "bitstamp_btcusd", cartella: Path = REPO / "data" / "btc") -> pd.DataFrame:
    """Candele a un'ora di Bitcoin. Indice: istante di chiusura."""
    d = leggi(cartella / f"{borsa}_1h.csv", "open_time")
    d.index = pd.to_datetime(d.pop("open_time"), utc=True).dt.as_unit("ns") + pd.Timedelta(hours=1)
    return d.astype(float).rename_axis("t")


def mercato(nome: str, cartella: Path = REPO / "data" / "external" / "yahoo") -> pd.DataFrame:
    """Candele giornaliere di un altro mercato, con massimi e minimi coerenti. Indice: giorno."""
    d = leggi(cartella / f"{nome}.csv", "date")
    d.index = pd.to_datetime(d.pop("date"), utc=True).dt.as_unit("ns")
    d = d[[*OHLC, "volume"]].astype(float)
    d = d[(d[OHLC] > 0).all(axis=1) & ~d.index.duplicated()]
    return d.assign(high=d[OHLC].max(axis=1), low=d[OHLC].min(axis=1), volume=d["volume"].fillna(0.0))


def altri_mercati(cartella: Path = REPO / "data" / "external" / "yahoo") -> list[str]:
    return [p.stem for p in sorted(cartella.glob("*.csv")) if p.stem not in ESCLUSI]


def raggruppa(d: pd.DataFrame, passo: str, fine: str = FINE) -> pd.DataFrame:
    """Candele più lunghe ("4h", "D", "W-SUN", "M"). L'ultima si tiene solo se è finita. L'indice di `d` è la chiusura per ore e giorni UTC, il giorno stesso per gli altri mercati."""
    r = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    if passo in ("4h", "D"):
        x = d.groupby(d.index.ceil(passo)).agg(r)
        n = d["close"].groupby(d.index.ceil(passo)).size()
        return x[n == n.max()]
    g = d.index.tz_localize(None).to_period(passo)
    x = d.groupby(g).agg(r)
    x = x[x.index.end_time < pd.Timestamp(fine)]
    x.index = x.index.end_time.normalize().tz_localize("UTC").as_unit("ns")
    return x


def ewma_vol(c: np.ndarray, lam: float) -> np.ndarray:
    """Volatilità per candela, nota alla chiusura di ognuna."""
    r2 = np.r_[np.nan, np.diff(np.log(c)) ** 2]
    return np.sqrt(pd.Series(r2).ewm(alpha=1 - lam, min_periods=30).mean().to_numpy())


def dopo(c: np.ndarray, h: int) -> np.ndarray:
    """Rendimento logaritmico delle h candele successive."""
    x = np.log(c)
    return np.r_[x[h:] - x[:-h], np.full(h, np.nan)]


def a_blocchi(P: np.ndarray, u: np.ndarray, blocco: np.ndarray, quanti: int) -> np.ndarray:
    """Somma di posizione x rendimento standardizzato in ogni blocco di calendario (blocchi x segnali)."""
    X = np.nan_to_num(P) * np.nan_to_num(u)[:, None]
    out = np.zeros((quanti, P.shape[1]))
    np.add.at(out, blocco, X)
    return out


def cambi_di_segno(S: np.ndarray, giri: int = GIRI, seme: int = SEME) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """S: blocchi x prove. t di ogni prova, p a due code e p corretto per tutte: quota di giri a segni casuali (uguali per tutte le prove) in cui la migliore arriva almeno lì."""
    g = np.random.default_rng(seme)
    s = np.sqrt((S ** 2).sum(0))
    Z = np.divide(S, s, out=np.zeros_like(S, dtype=float), where=s > 0)
    t = Z.sum(0)
    massimo, conta = np.empty(giri), np.zeros(S.shape[1])
    for k in range(0, giri, 500):
        E = g.choice([-1.0, 1.0], (min(500, giri - k), len(S)))
        T = np.abs(E @ Z)
        massimo[k:k + len(E)] = T.max(1)
        conta += (T >= np.abs(t) - 1e-9).sum(0)
    massimo.sort()
    return t, (1 + conta) / (giri + 1), (1 + giri - np.searchsorted(massimo, np.abs(t) - 1e-9, side="left")) / (giri + 1)
