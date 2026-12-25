"""Backtest V4: comandi.

  python scripts/v4/esegui.py registra                                  # impronte di calendari e sentiment (una volta)
  python scripts/v4/esegui.py tocchi|eventi|economia --dati D --out C   # C: cartella fuori dal repository
  python scripts/v4/esegui.py ritocco|quattro|escursione --dati D --out C   # dopo «tocchi», nella stessa cartella
  python scripts/v4/esegui.py congela --dati D --out C                  # specifica prospettica v4.0 (una volta), dopo «tocchi»
  python scripts/v4/esegui.py dopo --dati D --out C                     # controlli aggiunti dopo i risultati, dopo «congela»

I prezzi si scaricano con scripts/v2/esperimenti.py e stanno fuori dal repository.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import tocchi as T  # noqa: I001  (imposta i percorsi)
import altri as A
import quattro as Q
import ritocco as R
import pandas as pd

import dati
import esperimenti as X

FONTI = T.BASE / "fonti.json"


def impronte() -> dict:
    return {"calendari": A.impronte(), "sentiment": Q.scheda()}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("comando", choices=["registra", "tocchi", "eventi", "economia", "ritocco", "quattro", "escursione", "congela", "dopo"])
    a.add_argument("--dati", type=Path)
    a.add_argument("--out", type=Path)
    x = a.parse_args()
    if x.comando == "registra":
        with FONTI.open("x") as f:
            f.write(json.dumps({"nota": "Prezzo: registro V2 (analysis/backtest-v2/fonti.json), stessa esportazione. COT: registro V3 (analysis/backtest-v3/fonti.json).", **impronte()}, indent=1, ensure_ascii=False) + "\n")
        return
    d, out = dati.carica(x.dati), dati.fuori_repo(x.out)
    out.mkdir(parents=True, exist_ok=True)
    metodo = T.ufficiale(pd.read_csv(out / "tocchi.csv")) if x.comando in ("ritocco", "quattro", "escursione", "congela", "dopo") else None
    if x.comando == "congela":
        import prospettico_v4 as P4
        return P4.scrivi_specifica(d, metodo, pd.read_csv(out / "tocchi_calibrazione.csv"))
    if {k: v for k, v in json.loads(FONTI.read_text()).items() if k != "nota"} != impronte():
        raise SystemExit("Calendari o sentiment diversi dal registro: fermarsi e verificare.")
    meta = out / f"meta_{x.comando}.json"
    if meta.exists():
        raise SystemExit("Risultati già presenti: usare una cartella nuova.")
    if x.comando == "tocchi":
        tab = dict(zip(("tocchi", "tocchi_calibrazione"), T.valuta(d)))
    elif x.comando == "ritocco":
        tab = {"ritocco": R.visitati(d, metodo), "crolli": R.crolli(d, LIVELLO_DOMANDA)}
    elif x.comando == "quattro":
        V, P = Q.variabili(d), ufficiali(d, metodo)
        tab = {"quattro_letture": Q.letture(d, V, P, sum(Q.FAMIGLIE.values(), [])), "quattro_modelli": Q.modelli(d, V, P)}
    elif x.comando == "escursione":
        import escursione as F
        tab = {"escursione": F.valuta(d, metodo)}
    elif x.comando == "dopo":
        import dopo as D
        import prospettico_v4 as P4
        oggi = [json.loads(z) for z in (P4.CARTELLA / "previsioni" / "2026-12-24.jsonl").read_text().splitlines()]
        tab = {"dopo_simili": D.simili(d, metodo, LIVELLO_DOMANDA, {r["horizon_days"]: r["forecast"]["45000"]["p"] for r in oggi}), "dopo_minimi": D.minimi(d, 45_000 / MINIMO_DICEMBRE)}
    else:
        tab = {x.comando: A.eventi(d) if x.comando == "eventi" else A.economia(d)}
    for k, v in tab.items():
        v.round(5).to_csv(out / f"{k}.csv", index=False)
    meta.write_text(json.dumps({"natura": "storico esplorativo", "comando": x.comando, "eseguito_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "commit": X.commit(),
                                "sha256_prezzo": dati.registro()[dati.SERIE]["sha256"], "ultimo_giorno_letto": dati.ULTIMO_GIORNO}, indent=1) + "\n")
    print("fatto:", x.comando)


LIVELLO_DOMANDA = 45_000 / 49_187 - 1          # la domanda del 25/12/2026: 45.000 $ con il prezzo a 49.187 $
MINIMO_DICEMBRE = 40_782.16                    # minimo del 05/12/2026


def ufficiali(d: pd.DataFrame, metodo: dict[int, str]) -> dict:
    """Probabilità del metodo ufficiale di A per il livello di E, a ogni data."""
    S, j = T.scale(d), T.DISTANZE.index(Q.LIVELLO)
    return {h: T.probabilita(d, h, S)[1][metodo[h]][:, j] for h in Q.ORIZZONTI}


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[1]))
    from forecast_integrity import block_legacy
    block_legacy("esegui.py")
    main()
