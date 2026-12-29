"""Fasce per le prossime ore: dove resta il prezzo 7 e 9 volte su 10. Aggiunte il 29/12/2026, dopo i risultati di V7.

    python scripts/v7/fasce_ore.py                    # le fasce di adesso, dal prezzo di adesso (non scrive niente)
    python scripts/v7/fasce_ore.py --out CARTELLA     # quante volte hanno funzionato, anno per anno

Il rendimento a h ore si divide per la volatilità oraria recente (metà ultime 24 ore, metà ultime 168). I quantili vengono dal passato, fino al 07/12/2025.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from pathlib import Path

import comune as C
import numpy as np
import pandas as pd

ORIZZONTI = (1, 4, 8, 12, 24)
FASCE = {"70%": (0.15, 0.85), "90%": (0.05, 0.95)}
DAL = pd.Timestamp("2015-01-01", tz="UTC")


def volatilita(close: pd.Series) -> pd.Series:
    """Deviazione standard di un'ora, dalle sole ore già chiuse."""
    r2 = np.log(close).diff() ** 2
    return np.sqrt((r2.rolling(24).mean() + r2.rolling(168).mean()) / 2)


def normalizzati(close: pd.Series, h: int) -> pd.Series:
    """Rendimento delle h ore successive in unità della volatilità nota all'inizio."""
    p = np.log(close)
    return ((p.shift(-h) - p) / (volatilita(close) * np.sqrt(h))).replace([np.inf, -np.inf], np.nan)


def quantili(close: pd.Series, h: int, fino_a: pd.Timestamp) -> dict[str, tuple[float, float]]:
    """Solo rendimenti già conclusi a `fino_a`."""
    z = normalizzati(close, h)
    z = z[(z.index >= DAL) & (z.index <= fino_a - h * pd.Timedelta(hours=1))].dropna()
    return {n: tuple(np.quantile(z, q)) for n, q in FASCE.items()}


def prova(close: pd.Series, anni=range(2018, 2026)) -> pd.DataFrame:
    """Ogni anno con i quantili stimati sugli anni prima."""
    out = []
    for h in ORIZZONTI:
        z = normalizzati(close, h)
        for a in anni:
            inizio = pd.Timestamp(f"{a}-01-01", tz="UTC")
            q, x = quantili(close, h, inizio), z[(z.index >= inizio) & (z.index < pd.Timestamp(f"{a + 1}-01-01", tz="UTC"))].dropna()
            out.append({"ore": h, "anno": str(a), "casi": len(x)} | {f"dentro_{n}": ((x >= b) & (x <= c)).mean() for n, (b, c) in q.items()})
    d = pd.DataFrame(out)
    tutti = d.groupby("ore")[["casi", *(f"dentro_{n}" for n in FASCE)]].apply(lambda g: pd.Series({"casi": g["casi"].sum()} | {c: np.average(g[c], weights=g["casi"]) for c in g if c != "casi"}))
    return pd.concat([tutti.reset_index().assign(anno="tutti").astype({"casi": int}), d], ignore_index=True)[["ore", "anno", "casi", *(f"dentro_{n}" for n in FASCE)]]


def adesso(close: pd.Series, chiuse: pd.Series, p0: float) -> dict[int, dict[str, tuple[float, float]]]:
    """`close`: storia fino al 07/12/2025, per i quantili. `chiuse`: ultime ore finite, per la volatilità di oggi."""
    s = float(volatilita(chiuse).iloc[-1])
    return {h: {n: tuple(p0 * float(np.exp(x * s * np.sqrt(h))) for x in q) for n, q in quantili(close, h, close.index[-1]).items()} for h in ORIZZONTI}


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path)
    x = a.parse_args()
    close = C.orario()["close"]
    if x.out:
        prova(close).to_csv(x.out / "controllo_fasce_ore.csv", index=False)
        return
    import previsione as P
    ora = pd.Timestamp.now(tz="UTC").as_unit("ns")
    v = P.scarica(ora)
    p0 = float(v["close"].iloc[-1])
    print(f"{ora:%d/%m/%Y %H:%M} UTC, prezzo {P.numero(p0)} $")
    for h, q in adesso(close, v["close"][v.index <= ora], p0).items():
        print(f"entro {h} ore: " + "; ".join(f"{n} tra {P.numero(b)} e {P.numero(c)} $" for n, (b, c) in q.items()))


if __name__ == "__main__":
    main()
