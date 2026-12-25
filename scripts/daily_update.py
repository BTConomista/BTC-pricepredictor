"""Aggiornamento quotidiano: esegue in ordine tutti gli script di raccolta, poi i controlli.

Ogni passo gira da solo: se uno fallisce, gli altri proseguono e il file precedente resta.
Alla fine stampa un riepilogo:
- esito e durata di ogni passo;
- per ogni serie del catalogo, se ha dati nuovi rispetto a prima del giro;
- le serie giornaliere ferme da più di 7 giorni (fonte in ritardo, sospesa o in errore);
- il controllo di aggiornamento completo (reports/data-freshness/<data>.md).

Passi predefiniti (nell'ordine):
  public_macro  aste del Tesoro, TIC, Fed H.10/H.6, M2 BCE, NOAA, EIA-861M, orari BEA, calendario BTC (pubblici)
  official      liquidità Fed (H.4.1), TGA, reverse repo, SOFR/EFFR, curve del Tesoro, PCE e PIL, Census,
                BCE, gas EIA, Wikimedia (pubblici: download_official_sources.py)
  external      gruppi di download_external.py con riuso verificato (cftc, sce, fomc, fdic, GPR in CC BY) e la
                fase lunare calcolata; blockchain.com resta fuori finché il registro non ne verifica i diritti
  markets       FRED, Yahoo, Coin Metrics, DefiLlama, BCE e Bundesbank, dominance, capitalizzazioni
  alfred        versioni storiche ALFRED: solo quelle uscite dopo l'ultima salvata
  btc           candele BTC dalle piattaforme
  binance       funding e open interest pubblici dall'archivio Binance
  intraday      candele orarie Yahoo
  binance_extra perpetuo e spot 1h, book depth, BVOL, funding e open interest (archivio Binance, PRIVATO)
  deribit       DVOL, funding, istantanea di opzioni e futures (PRIVATO)
  crypto_markets Bitfinex margin, OKX, Upbit, Coinbase, mempool.space (PRIVATO)
  polymarket    probabilità dei mercati su livelli di prezzo di BTC (PRIVATO)
  private_macro Atlanta Fed MPT, SF Fed USMPD, M2 Giappone, prezzi ERCOT, M2 globale (PRIVATO)
  private_flows flussi degli ETF spot BTC, liquidazioni e open interest di Kraken Futures (PRIVATO)
  features      variabili derivate dai dati privati: premi, basis, IV-RV, volatilità, Puell, drawdown (PRIVATO)
  timeframes    1w e 1M di ogni serie giornaliera, 4h dalle candele orarie, 1d/1w/1M di Binance
  indicators    medie mobili e indicatori di BTC
  inventory     catalogo point-in-time, data/INVENTARIO.md e data/PRIVATE_DATASETS.md (solo metadati)
  freshness     controllo di aggiornamento di tutti i file (pubblici e privati) e di qualità dei valori
  checks        controlli point-in-time e test

I dati PRIVATI vanno in data/private/ (o in BTC_PRIVATE_DIR): esclusi da git, non si pubblicano.
Le istantanee senza storico alla fonte (catena opzioni e futures Deribit, finestre brevi OKX, dettaglio
orario Polymarket) esistono solo se il giro gira OGNI GIORNO: un giorno saltato è perso per sempre.

Dal 25/12/2026 la raccolta massiva resta sospesa: usare soltanto le routine di pubblicazione singolarmente verificate. Il piano non scarica o legge dati.

L'archivio delle risposte grezze (collect_btc_priority.py) è separato: si aggiunge con
--archive-out <cartella privata>.

Uso:  python scripts/daily_update.py [--only polymarket,features,...] [--skip deribit] [--archive-out DIR]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
import sys
import time
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
CATALOG = REPO / "data" / "external" / "catalog.csv"
PY = sys.executable

STEPS = {
    "public_macro": [["download_public_macro.py"]],
    "official": [["download_official_sources.py"]],
    "external": [["download_external.py", "--only", "cftc,sce,fomc,gpr,fdic,moon"]],
    "markets": [["download_external.py", "--only", "fred,yahoo,coinmetrics,llama,ecb,dominance,mcap"]],
    "alfred": [["download_alfred.py"]],
    "btc": [["download_btc_history.py"], ["download_btc_sources.py"]],
    "binance": [["download_binance.py"]],
    "intraday": [["download_intraday.py"]],
    "binance_extra": [["download_binance_extra.py"]],
    "deribit": [["download_deribit.py"]],
    "crypto_markets": [["download_crypto_markets.py"]],
    "polymarket": [["download_polymarket.py"]],
    "private_macro": [["download_private_macro.py"]],
    "private_flows": [["download_private_flows.py"]],
    "features": [["build_private_features.py"]],
    "timeframes": [["build_timeframes.py"]],
    "indicators": [["build_indicators.py"]],
    "inventory": [["point_in_time.py"], ["make_inventory.py"], ["make_private_inventory.py"]],
    "freshness": [["check_freshness.py"], ["check_data_quality.py"]],
    "checks": [["check_point_in_time.py"], ["-m", "pytest", "-q", str(REPO / "tests")]],
}


def run(args: list[str]) -> tuple[bool, float, str]:
    t0 = time.time()
    cmd = [PY, *args] if args[0] == "-m" else [PY, str(HERE / args[0]), *args[1:]]
    p = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True)
    tail = "\n".join((p.stdout + p.stderr).strip().splitlines()[-3:])
    return p.returncode == 0, time.time() - t0, tail


def snapshot() -> pd.DataFrame:
    """Catalogo principale + catalogo degli altri timeframe (file, frequenza, ultima data, righe)."""
    parts = []
    if CATALOG.exists():
        parts.append(pd.read_csv(CATALOG, usecols=["file", "frequency", "last", "rows"]))
    tf = CATALOG.parent / "timeframes" / "catalog.csv"
    if tf.exists():
        t = pd.read_csv(tf, usecols=["file", "timeframe", "last", "rows"])
        parts.append(t.assign(frequency="timeframe " + t.pop("timeframe")))
    data = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["file", "frequency", "last", "rows"])
    def digest(file: str) -> str | None:
        path = CATALOG.parent / file
        if not path.is_file():
            return None
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    data["checksum"] = data["file"].map(digest)
    return data


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(STEPS))
    ap.add_argument("--skip", default="")
    ap.add_argument("--archive-out", type=Path)
    ap.add_argument("--include-paused", action="store_true", help="Non autorizza fonti sospese")
    ap.add_argument("--plan", action="store_true", help="Mostra i passi senza leggere o scaricare dati")
    a = ap.parse_args()
    steps = [s for s in a.only.split(",") if s and s not in a.skip.split(",")]
    unknown = set(steps) - set(STEPS)
    if unknown:
        sys.exit(f"passi sconosciuti: {sorted(unknown)}")
    if a.plan and not a.archive_out:
        print("\n".join(f"{step}: sospeso, richiede verifica individuale" for step in steps))
        return
    raise SystemExit("Raccolta massiva sospesa: nessuna fonte autorizzata per questo runner. Usare --plan; non scavalcare diritti e vintage.")


if __name__ == "__main__":
    main()
