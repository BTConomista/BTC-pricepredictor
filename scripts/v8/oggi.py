"""Backtest V8: che cosa dicono adesso i segnali lenti su tassi, inflazione e gas. Descrive il presente: non misura niente sui prezzi dopo il 07/12/2025.

    python scripts/v8/oggi.py --out analysis/backtest-v8/risultati

Per ogni segnale: la posizione che segue dall'ultimo dato già uscito, e da quando. Il modello a ore ha il suo comando, modello_ore.py.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import sys
from pathlib import Path

import banco as B
import esterni as X
import numpy as np
import pandas as pd

LENTI = [  # come si trova la serie, regola, verso, in parole
    ("fondi", "gestori su fed_funds", "alta (oltre il 50%) rispetto a 365 giorni", 1, "I grandi gestori puntano su tassi Fed in calo più del solito"),
    ("ecb/yc_aaa_5Y.csv", "value", "sale in 365 giorni", -1, "Tassi europei a 5 anni più bassi di un anno fa"),
    ("macro", "CPIAUCSL crescita annua", "alta (oltre il 50%) rispetto a 730 giorni", -1, "Inflazione USA sotto la metà degli ultimi due anni"),
    ("macro", "CPIAUCSL crescita annua", "sale in 90 giorni", -1, "Inflazione USA scesa negli ultimi 90 giorni"),
    ("yahoo/NG_F.csv", "close", "sale in 30 giorni", -1, "Gas naturale sceso negli ultimi 30 giorni"),
]


def lenti(adesso: pd.Timestamp) -> pd.DataFrame:
    B.C.leggi.__defaults__ = ((adesso + X.G1).strftime("%Y-%m-%d"),)               # qui servono i dati fino a oggi
    t = pd.date_range(pd.Timestamp("2015-12-01", tz="UTC"), adesso.floor("D"), freq="D").as_unit("ns")
    righe = []
    for dove, serie, regola, verso, parole in LENTI:
        if dove in ("fondi", "macro"):
            d, v = next((x[2], x[3]) for x in getattr(X, dove)() if x[1] == serie)
        else:
            d = X.tabella(dove)
            v = d[serie]
        x = X.nota(d, v, t)
        p = verso * X.giornaliere(x)[regola].astype(int)
        cambio = np.flatnonzero(np.diff(p))
        righe.append({"segnale": parole, "dice": {1: "compra", -1: "vendi", 0: "niente"}[int(p[-1])], "dal": t[cambio[-1] + 1].date() if len(cambio) else t[0].date(), "ultimo_dato_uscito": pd.DatetimeIndex(d["available_at"][np.asarray(pd.notna(v))]).max().date()})
    return pd.DataFrame(righe)


def main(out: Path) -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    adesso = pd.Timestamp.now(tz="UTC")
    q = lenti(adesso)
    print(q.to_string())
    q.assign(letto_utc=adesso.isoformat(timespec="seconds")).to_csv(out / "oggi_lenti.csv", index=False)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    sys.exit(main(a.parse_args().out))
