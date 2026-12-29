"""Backtest V9: alcuni numeri del rapporto rifatti da zero con pandas, senza passare dal motore. Dal motore arrivano solo i prezzi.

    python scripts/v9/a_mano.py                                               # confronta con famosi.csv e tenere_bitcoin.csv
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import sys

import giorni as G
import numpy as np
import pandas as pd

COSTO = 0.001
DA = {"dal 2023": "2023-01-02", "dal 2024": "2024-01-01", "dall'elezione di Trump": "2024-11-11", "da Trump in carica": "2025-01-20", "otto anni": "2018-01-01"}
FINE = "2025-12-08"
HALVING = ("2016-07-09 16:46", "2020-05-11 19:23", "2024-04-20 00:09")


def conto(c: pd.Series, s: pd.Series, da: str) -> float:
    """c: prezzo a ogni mezzanotte; s: quota decisa a quella mezzanotte. Si comincia da fermi il giorno `da`; ogni cambio costa lo 0,10%."""
    m = (c.index >= da) & (c.index < FINE)
    r, q = (c.shift(-1) / c - 1)[m], s.astype(float)[m].fillna(0)
    return float((1 + q * r - COSTO * q.diff().fillna(q).abs()).prod() - 1)


def rsi(c: pd.Series, n: int) -> pd.Series:
    media = lambda x: x.ewm(alpha=1 / n, adjust=False).mean()  # noqa: E731
    d = c.diff()
    return 100 - 100 / (1 + media(d.clip(lower=0)) / media(-d.clip(upper=0)))


def quote(c: pd.Series) -> dict[tuple[str, str], pd.Series]:
    """(tabella, nome in quella tabella) -> quota di ogni giorno."""
    media, esp = (lambda n: c.rolling(n).mean()), (lambda x, n: x.ewm(span=n, adjust=False).mean())
    macd, x, uno = esp(c, 12) - esp(c, 26), rsi(c, 14), pd.Series(1.0, c.index)
    h = pd.DatetimeIndex(HALVING, tz="UTC")
    mesi = np.array([(t - h[h <= t][-1]) / pd.Timedelta(days=30.44) if t >= h[0] else 0 for t in c.index])
    oscilla = np.log(c).diff().rolling(30).std() * np.sqrt(365)
    return {("tenere_bitcoin", "fissa 100%"): uno, ("tenere_bitcoin", "fissa 50%"): uno / 2,
            ("tenere_bitcoin", "con la tendenza dei 50 giorni"): c > media(50),
            ("tenere_bitcoin", "con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)"): pd.Series((mesi < 18) | (mesi >= 30), c.index),
            ("tenere_bitcoin", "oscillazioni di Bitcoin al 40% l'anno"): (0.40 / oscilla).clip(upper=1),
            ("famosi", "Prezzo sopra la media a 50 giorni"): c > media(50), ("famosi", "Prezzo sopra la media a 200 giorni"): c > media(200),
            ("famosi", "Incrocio d'oro: media 50 giorni sopra la 200"): media(50) > media(200),
            ("famosi", "MACD 12-26-9 giornaliero"): macd > esp(macd, 9),
            ("famosi", "RSI 14 giornaliero: compra sotto 30, vendi sopra 70"): pd.Series(np.where(x < 30, 1.0, np.where(x > 70, 0.0, np.nan)), c.index).ffill()}


def main() -> None:
    o = G.B.C.orario()["close"]
    c, tab = o[o.index.hour == 0], {}
    for n, k in (("famosi", "metodo"), ("tenere_bitcoin", "regola")):
        f = G.BASE / "risultati" / f"{n}.csv"
        tab[n] = pd.read_csv(f).set_index(k) if f.exists() else None
    scarti = []
    for (n, nome), s in quote(c).items():
        if tab[n] is None:
            continue
        print(nome)
        for p, da in DA.items():
            io, loro = conto(c, s, da), float(tab[n].loc[nome, f"{'fisso' if n == 'famosi' else 'guadagno'} {p}"])
            scarti.append(abs(np.log((1 + io) / (1 + loro))))
            print(f"    {p:24s} rifatto {100 * io:+9.1f}%   nel rapporto {100 * loro:+9.1f}%")
    print(f"Differenza più grande sul capitale finale: {100 * (np.exp(max(scarti)) - 1):.1f}%")
    if max(scarti) > 0.01:
        sys.exit("I numeri rifatti a mano non coincidono con quelli del rapporto")


if __name__ == "__main__":
    main()
