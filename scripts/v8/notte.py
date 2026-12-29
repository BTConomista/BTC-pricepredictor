"""Backtest V8, aggiunto dopo aver visto i risultati: comprare alle 21 UTC e vendere alle 23, ogni giorno. È l'unico dei metodi famosi che si muove troppo per essere un caso, ma si paga ogni giorno il costo di entrata e uscita.

    python scripts/v8/notte.py --out analysis/backtest-v8/risultati

L'effetto era già stato descritto da altri su dati fino al 2021-22: il 2018-23 non è quindi una prova nuova, il 2024-25 sì.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from pathlib import Path

import banco as B
import numpy as np
import pandas as pd

BORSE = {"Bitstamp": "bitstamp_btcusd", "Binance": "binance_btcusdt", "Coinbase": "coinbase_btcusd", "Bitfinex": "bitfinex_btcusd"}      # come in V7
COSTI = (0.0, 0.0002, 0.0005, 0.001)                                            # per ogni acquisto e per ogni vendita
PERIODI = {str(a): (f"{a}-01-01", f"{a + 1}-01-01") for a in range(2018, 2025)} | {"2025": ("2025-01-01", "2025-12-08"), "2018-23": ("2018-01-01", "2024-01-01"), "2024-25": ("2024-01-01", "2025-12-08")}


def finestra(c: pd.Series, da: int, ore: int) -> pd.Series:
    """Rendimento di ogni giorno comprando alla chiusura delle `da` UTC e vendendo dopo `ore` ore. Indice: il giorno dell'acquisto."""
    giorni = pd.date_range(B.DA, B.FINE - pd.Timedelta(days=1), freq="D")
    a, z = (c.reindex(giorni + pd.Timedelta(hours=h)).to_numpy(float) for h in (da, da + ore))
    return pd.Series(z / a - 1, giorni).dropna()


def riga(r: pd.Series, periodo: str) -> dict[str, float]:
    a, z = (pd.Timestamp(d, tz="UTC") for d in PERIODI[periodo])
    x = r[(r.index >= a) & (r.index < z)].to_numpy()
    q = {"giorni": len(x), "media_per_giorno": x.mean(), "t": x.mean() / x.std(ddof=1) * np.sqrt(len(x)), "giorni_su": (x > 0).mean()}
    return q | {f"guadagno_costo_{c:.2%}".replace(".", ","): np.prod((1 + x) * (1 - c) ** 2) - 1 for c in COSTI}


def main(out: Path) -> None:
    c = B.C.orario()["close"]
    r = finestra(c, 21, 2)
    righe = [{"borsa": "Bitstamp", "periodo": k} | riga(r, k) for k in PERIODI]
    for n, f in BORSE.items():
        if n != "Bitstamp":
            r = finestra(B.C.orario(f)["close"], 21, 2)
            righe += [{"borsa": n, "periodo": k} | riga(r, k) for k in ("2018-23", "2024-25")]
    q = pd.DataFrame(righe)
    q.to_csv(out / "notte.csv", index=False)
    print(q.round(4).to_string())
    righe = []
    for da in range(24):                                                         # tutte le finestre di 2 ore: quella delle 21 è un picco isolato o fa parte di un rilievo?
        r = finestra(c, da, 2)
        x, y = r[: "2023-12-31"], r["2024-01-01":]
        righe.append({"dalle": da, "media_2018_23": x.mean(), "t_2018_23": x.mean() / x.std() * len(x) ** 0.5, "media_2024_25": y.mean(), "t_2024_25": y.mean() / y.std() * len(y) ** 0.5})
    q = pd.DataFrame(righe)
    q.to_csv(out / "notte_ore.csv", index=False)
    print(q.round(5).to_string(), "\nsomiglianza tra i due periodi", q["media_2018_23"].corr(q["media_2024_25"]).round(2), q["media_2018_23"].corr(q["media_2024_25"], method="spearman").round(2))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    main(a.parse_args().out)
