"""Backtest V2: unica porta d'ingresso ai dati di prezzo. Fail-closed.

Il registro (analysis/backtest-v2/fonti.json) elenca le sole esportazioni con licenza, provenienza,
vintage, cutoff e SHA-256 verificati. L'esportazione si scarica già troncata dalla fonte (parametro `to`):
le righe dell'holdout non arrivano mai su disco. I CSV del repository non vengono letti.
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import backtest_engine as E  # noqa: E402

REPO = E.REPO
BASE = REPO / "analysis" / "backtest-v2"
REGISTRO = BASE / "fonti.json"
SERIE = "explore21_btcusd_1d"
COLONNE = ["date", "btc_open_usd", "btc_high_usd", "btc_low_usd", "btc_close_usd"]
ULTIMO_GIORNO = (E.HOLDOUT_START - pd.Timedelta(days=1)).date().isoformat()   # 2025-12-07
UA = "backtest-research/2.0"


def canonico(raw: bytes) -> bytes:
    """Solo data e OHLC in USD, testo originale: una colonna aggiunta dalla fonte non cambia l'hash."""
    d = pd.read_csv(io.BytesIO(raw), dtype=str)
    if not set(COLONNE) <= set(d.columns):
        raise ValueError(f"Colonne cambiate alla fonte: {list(d.columns)}")
    return d[COLONNE].to_csv(index=False, lineterminator="\n").encode()


def scarica(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
        return r.read()


def registro() -> dict:
    if not REGISTRO.exists():
        raise E.InputNotCleared("Registro delle fonti V2 assente.")
    return json.loads(REGISTRO.read_text())["esportazioni"]


def fuori_repo(d: Path) -> Path:
    d = Path(d).resolve()
    if d == REPO or REPO in d.parents:
        raise E.InputNotCleared("I dati di addestramento stanno fuori dal repository.")
    return d


def prepara(cartella: Path) -> Path:
    """Scarica l'esportazione troncata alla fonte e la salva solo se coincide con il registro."""
    spec = registro()[SERIE]
    raw = canonico(scarica(spec["url"]))
    if hashlib.sha256(raw).hexdigest() != spec["sha256"]:
        raise E.InputNotCleared("Hash diverso dal registro: la fonte ha rivisto la storia. Fermarsi e verificare.")
    d = fuori_repo(cartella)
    d.mkdir(parents=True, exist_ok=True)
    f = d / spec["file"]
    f.write_bytes(raw)
    return f


def barre(raw: bytes) -> pd.DataFrame:
    """OHLC validate (griglia UTC completa, prezzi coerenti, nulla oltre il cutoff). Indice = istante di chiusura."""
    d = pd.read_csv(io.BytesIO(raw)).rename(columns=lambda c: c.removeprefix("btc_").removesuffix("_usd"))
    d = d.rename(columns={"date": "open_time"})
    # La fonte non dà il volume: il controllo comune lo richiede, quindi un segnaposto subito tolto.
    b = E.validate_bars(d.assign(volume=0.0), "1d")
    return b[["open", "high", "low", "close"]].astype(float).rename_axis("t")


def carica(cartella: Path) -> pd.DataFrame:
    spec = registro().get(SERIE)
    if not spec or not spec.get("verifica"):
        raise E.InputNotCleared(f"{SERIE}: nessuna esportazione verificata.")
    raw = (fuori_repo(cartella) / spec["file"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != spec["sha256"]:
        raise E.InputNotCleared("Digest diverso da quello registrato.")
    return barre(raw)


def sintetiche(n: int = 5200, seme: int = 7, inizio: str = "2011-08-18") -> pd.DataFrame:
    """Prezzi INVENTATI con volatilità a grappoli (GARCH) e code spesse, per i test. Non sono dati di mercato."""
    import numpy as np
    g = np.random.default_rng(seme)
    e = g.standard_t(5, n) / np.sqrt(5 / 3)
    r, v = np.empty(n), 0.0012
    for i in range(n):
        r[i] = np.sqrt(v) * e[i]
        v = 0.0012 * 0.03 + 0.10 * r[i] ** 2 + 0.87 * v
    c = 100 * np.exp(np.cumsum(r))
    o = np.r_[100.0, c[:-1]]
    w = np.exp(np.abs(g.normal(0, 0.012, (2, n))))
    t = pd.date_range(inizio, periods=n, freq="D", tz="UTC") + pd.Timedelta(days=1)
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * w[0], "low": np.minimum(o, c) / w[1], "close": c}, index=t.rename("t"))
