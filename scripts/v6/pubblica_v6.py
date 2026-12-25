"""Backtest V6: porta i risultati nel repository, alleggeriti. Non calcola niente di nuovo e non sovrascrive: rilanciato, aggiunge le tabelle che mancavano e si ferma se una già pubblicata è diversa.

  python scripts/v6/pubblica_v6.py --out C --oggi R --giorno AAAA-MM-GG      # C: cartella delle celle; R: cartella scritta da oggi_v6.py

Dei singoli resta una riga per indicatore con lo z di ogni cella; di coppie, terne e quaterne le migliori di ogni cella; dei voti di oggi solo le cinque celle principali.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import esegui_v6 as V  # noqa: I001  (imposta i percorsi)
import pandas as pd
import tutti as A

INTERI = ("riassunto", "scelte", "insieme", "regole", "segnali", "alberi", "taratura", "blocchi", "classi", "soldi", "basi", "dopo_tocco", "dopo_propri", "dopo_fasce", "dopo_anni", "dopo_gare", "dopo_classi", "dopo_quattro", "dopo_celle", "dopo_senno", "dopo_quaterne", "dopo_taratura")
OGGI = ("indicatori", "simili", "cammini", "basi", "oggi", "dopo_oggi", "dopo_gare", "dopo_vicino", "dopo_dati")


def singoli(c: pd.DataFrame) -> pd.DataFrame:
    """Una riga per indicatore: blocco, z medio e migliore, z in ogni cella (vuoto dove l'indicatore non entrava)."""
    u = c[c["quante_insieme"] == 1].assign(cella=lambda x: x["bersaglio"] + ", " + x["arena"])
    z = u.pivot_table(index="combinazione", columns="cella", values="z", sort=False).round(2)
    r = u.groupby("combinazione", sort=False).agg(blocco=("blocchi", "first"), di_allora=("di_allora", "first"), celle=("z", "size"), z_medio=("z", "mean"), z_migliore=("z", "max"), p_corretto=("p_corretto", "min")).round(4)
    return r.join(z).sort_values("z_medio", ascending=False).rename_axis("indicatore").reset_index()


def tabelle(out: Path, oggi: Path, giorno: str) -> dict[str, pd.DataFrame]:
    c = pd.read_csv(out / "combinazioni.csv")
    r = {k: pd.read_csv(out / f"{k}.csv") for k in INTERI if (out / f"{k}.csv").exists()} | {"singoli": singoli(c), "combinazioni": c[c["quante_insieme"] > 1].round(4)}
    r |= {f"{k}_{giorno}": pd.read_csv(oggi / f"{k}_{giorno}.csv") for k in OGGI}
    v, principali = pd.read_csv(oggi / f"voti_{giorno}.csv"), [V.nome(x).split(", ")[1:] for x in V.PRINCIPALI]
    r[f"voti_{giorno}"] = v[[[b, a] in principali for b, a in zip(v["bersaglio"], v["arena"])]]
    return r


def main(out: Path, oggi: Path, giorno: str, dove: Path) -> list[str]:
    """Scrive e restituisce i nomi delle tabelle non ancora calcolate."""
    r = {f"{k}.csv": v.to_csv(index=False) for k, v in tabelle(out, oggi, giorno).items()} | {"meta.json": (out / "meta.json").read_text()}
    diversi = [k for k, v in r.items() if (dove / k).exists() and (dove / k).read_text() != v]
    if diversi:
        raise FileExistsError(f"Già pubblicati e diversi: {diversi}")
    dove.mkdir(parents=True, exist_ok=True)
    for k, v in r.items():
        (dove / k).write_text(v)
    return [k for k in INTERI if f"{k}.csv" not in r]


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--oggi", type=Path, required=True)
    a.add_argument("--giorno", required=True)
    x = a.parse_args()
    print("Mancano:", main(x.out, x.oggi, x.giorno, A.REPO / "analysis" / "backtest-v6" / "risultati") or "niente")
