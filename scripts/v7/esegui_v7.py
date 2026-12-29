"""Backtest V7: tutte le prove, una dopo l'altra, e le impronte dei dati usati.

Servono i prezzi giornalieri verificati (vedi analysis/backtest-v2) e, per la prova con le opzioni, il DVOL dell'archivio privato.
    python scripts/v7/esegui_v7.py --dati CARTELLA_DATI --out CARTELLA [--dvol dvol_btc_1h.csv]
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import hashlib
import json
from pathlib import Path

import comune as C
import controlli
import mercati
import ore
import prova_simulatore
import secolo


def impronte(dvol: Path | None) -> dict:
    """SHA-256 delle sole righe lette (fino al 07/12/2025) di ogni file."""
    def h(f, colonna):
        return hashlib.sha256(C.leggi(f, colonna).to_csv(index=False).encode()).hexdigest()
    b, y = C.REPO / "data" / "btc", C.REPO / "data" / "external" / "yahoo"
    out = {f"data/btc/{n}": h(b / n, "open_time") for n in ("bitstamp_btcusd_1h.csv", "binance_btcusdt_1h.csv")}
    out |= {f"data/external/yahoo/{n}.csv": h(y / f"{n}.csv", "date") for n in C.altri_mercati()}
    return out | ({"dvol_btc_1h.csv (archivio privato)": h(dvol, "date")} if dvol else {})


def main(out: Path, cartella: Path, dvol: Path | None) -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    out.mkdir(parents=True, exist_ok=True)
    (out / "fonti.json").write_text(json.dumps({"ultimo_giorno": "2025-12-07", "righe_lette_sha256": impronte(dvol), "borsa_usa": secolo.URL}, indent=1) + "\n")
    ore.main(out)
    mercati.main(out)
    secolo.main(out)
    prova_simulatore.main(out, cartella, dvol)
    controlli.main(out, cartella, ["ore", "mercati", "gare", "tocchi"])      # aggiunti dopo i risultati


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--dati", type=Path, required=True)
    a.add_argument("--dvol", type=Path)
    x = a.parse_args()
    main(x.out, x.dati, x.dvol)
