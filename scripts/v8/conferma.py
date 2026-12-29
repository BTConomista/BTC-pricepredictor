"""Backtest V8: la prova di conferma sui prezzi messi da parte. Una volta sola, con le regole di analysis/backtest-v8/protocollo_conferma.md.

    python scripts/v8/conferma.py --apri --out analysis/backtest-v8/risultati     # solo con il via libera dell'utente
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from pathlib import Path

import banco as B
import modello_ore as M
import numpy as np
import pandas as pd

import statistica as st

GIRI = 99_999
COSTI = {"0,02%": 0.0002, "0,05%": 0.0005, "0,10%": 0.001}


def sera(c: pd.Series, solo_dopo_un_calo: bool) -> pd.Series:
    """Comprati dalle 21 alle 23 UTC; volendo solo se dalle 13 alle 21 si è scesi."""
    h = c.index.hour
    p = pd.Series(np.where((h == 21) | (h == 22), 1.0, 0.0), c.index)
    if solo_dopo_un_calo:
        calo = pd.Series(np.where(h == 21, c.to_numpy() < c.shift(8).to_numpy(), np.nan), c.index).ffill(limit=1)
        p *= calo.fillna(0.0)
    return p


def giudica(p: np.ndarray, r: np.ndarray, giri: int = GIRI) -> dict[str, float]:
    """p: posizione decisa a ogni ora; r: rendimento dell'ora dopo. Settimane intere, una dopo l'altra."""
    w = len(r) // 168
    cambi = np.abs(np.diff(p, prepend=0.0))
    e, k = (p * (r - r.mean())).reshape(w, 168).sum(1), cambi.reshape(w, 168).sum(1)
    s, g = np.sqrt((e ** 2).sum()), np.random.default_rng(B.SEME)
    caso = np.concatenate([g.choice([-1.0, 1.0], (min(10_000, giri - a), w)) @ e for a in range(0, giri, 10_000)])
    q = {"settimane": w, "nel_mercato": p.mean(), "cambi": cambi.sum(), "punteggio": e.sum() / s, "p": (1 + (caso >= e.sum() - 1e-12).sum()) / (giri + 1), "senza_costi": np.prod(1 + p * r) - 1, "comprare_e_tenere": np.prod(1 + r) - 1}
    for n, c in COSTI.items():
        x = np.cumprod(1 + p * r - c * cambi)
        q |= {f"punteggio {n}": (e.sum() - c * k.sum()) / s, f"guadagno {n}": x[-1] - 1, f"caduta {n}": (x / np.maximum.accumulate(np.r_[1.0, x])[1:] - 1).min()}
    return q


def main(out: Path) -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    f = out / "conferma.csv"
    if f.exists():
        raise SystemExit("Già fatta: si fa una volta sola")
    k, fine = M.carica(), pd.Timestamp.now(tz="UTC").floor("D")
    fine -= pd.Timedelta(days=fine.dayofweek)                                    # lunedì alle 00:00 UTC: settimane intere, come nel backtest
    B.C.leggi.__defaults__ = (fine.strftime("%Y-%m-%d"),)
    ore = B.C.orario()
    ore = ore[ore.index >= B.FINE - (M.OV.SERVONO + 48) * M.ORA]
    t = pd.date_range(B.FINE, fine, freq="h")
    c = ore["close"].reindex(t).to_numpy(float)
    if not np.isfinite(c).all():
        raise SystemExit("Mancano candele orarie")
    P = {"modello a ore v8.0": M.posizioni(ore, k), "dalle 21 alle 23 UTC": sera(ore["close"], False), "dalle 21 alle 23 UTC dopo un calo": sera(ore["close"], True)}
    q = pd.DataFrame([{"metodo": n, "dal": str(t[0].date()), "al": str(t[-1].date())} | giudica(p.reindex(t[:-1]).to_numpy(float), c[1:] / c[:-1] - 1) for n, p in P.items()])
    q["p_corretto"] = np.r_[q["p"].iloc[0], st.holm(q["p"].iloc[1:].to_numpy())]
    q.to_csv(f, index=False)
    print(q.T.to_string())


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--apri", action="store_true", required=True, help="serve il via libera: usa i prezzi messi da parte")
    a.add_argument("--out", type=Path, required=True)
    main(a.parse_args().out)
