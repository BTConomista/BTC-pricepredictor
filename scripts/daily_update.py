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

Passi SOSPESI dalla policy del repository (registro reports/data-publications/*-coverage.csv,
sentiment/README.md): non girano se non con --include-paused, che resta una scelta esplicita.
  btc         candele BTC dalle piattaforme (diritti di ripubblicazione non verificati)
  external_all tutti i gruppi di download_external.py (anche FRED, Yahoo, Coin Metrics, DefiLlama, CMC e i
              file che il processo di pubblicazione aggiorna a mano: Fear & Greed, Wikipedia, MoF, debito USA)
  alfred      versioni storiche ALFRED (condizioni FRED)
  binance     funding e open interest pubblici dall'archivio Binance (sostituiti dalla copia privata)
  intraday    candele orarie Yahoo (download automatico Yahoo non autorizzato)

L'archivio delle risposte grezze (collect_btc_priority.py) è separato: si aggiunge con
--archive-out <cartella privata>.

Uso:  python scripts/daily_update.py [--only polymarket,features,...] [--skip deribit] [--include-paused]
                                     [--archive-out DIR]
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
PAUSED = {   # motivo dal registro di copertura; girano solo con --include-paused
    "btc": ([["download_btc_history.py"], ["download_btc_sources.py"]], "not_acquired_or_published_rights"),
    "external_all": ([["download_external.py"]], "paused_collection_yahoo / paused_fred_alfred / diritti"),
    "alfred": ([["download_alfred.py"]], "paused_fred_alfred"),
    "binance": ([["download_binance.py"]], "not_acquired_or_published_rights"),
    "intraday": ([["download_intraday.py"]], "paused_collection_yahoo"),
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
    ap.add_argument("--include-paused", action="store_true",
                    help="esegue anche i passi sospesi dalla policy (Yahoo, FRED/ALFRED, diritti non verificati)")
    a = ap.parse_args()
    steps = [s for s in a.only.split(",") if s and s not in a.skip.split(",")]
    unknown = set(steps) - set(STEPS) - set(PAUSED)
    if unknown:
        sys.exit(f"passi sconosciuti: {sorted(unknown)}")
    if a.include_paused:
        STEPS.update({k: v[0] for k, v in PAUSED.items()})
        steps = [k for k in PAUSED if k not in a.skip.split(",") and k not in steps] + steps
    for s in [s for s in steps if s in PAUSED and s not in STEPS]:
        print(f"[SALTATO] {s}: sospeso dalla policy ({PAUSED[s][1]}); usare --include-paused per eseguirlo")
    steps = [s for s in steps if s in STEPS]
    before = snapshot()
    results = []
    hourly = []
    with tempfile.TemporaryDirectory() as scratch:
        report = Path(scratch) / "intraday.json"
        for s in steps:
            for args in STEPS[s]:
                call = [*args, "--report", str(report)] if s == "intraday" else args
                ok, sec, tail = run(call)
                if s == "intraday" and report.exists():
                    hourly = json.loads(report.read_text(encoding="utf-8"))
                results.append((s, " ".join(args), ok, sec, tail))
                print(f"[{'OK' if ok else 'ERRORE'}] {s:13s} {' '.join(args):55s} {sec:6.0f} s", flush=True)
                if not ok:
                    print("    " + tail.replace("\n", "\n    "))
    if a.archive_out:
        ok, sec, tail = run(["collect_btc_priority.py", "--out", str(a.archive_out)])
        results.append(("archivio", "collect_btc_priority.py", ok, sec, tail))
        print(f"[{'OK' if ok else 'ERRORE'}] archivio    collect_btc_priority.py {sec:6.0f} s\n    {tail}")

    after = snapshot()
    m = after.merge(before, on="file", how="left", suffixes=("", "_prima"))
    new_rows = (m["rows"] - m["rows_prima"].fillna(0)).clip(lower=0)
    print("\nRiepilogo serie del catalogo:")
    is_tf = m["frequency"].str.startswith("timeframe")
    print(f"- {int((~is_tf).sum())} serie inventariate e {int(is_tf.sum())} file di altri timeframe "
          f"({len(after) - len(before):+d} file rispetto a prima)")
    changed = m["checksum"].notna() & m["checksum"].ne(m["checksum_prima"])
    print(f"- serie base: {int((~is_tf & (new_rows > 0)).sum())} con più righe, "
          f"{int((~is_tf & changed & (new_rows == 0)).sum())} con file cambiato senza crescita, "
          f"{int((~is_tf & ~changed & m['checksum'].notna()).sum())} con file invariato (pubblicazione non verificata dal confronto), "
          f"{int((~is_tf & m['checksum'].isna()).sum())} senza file")
    print(f"- altri timeframe: {int((is_tf & changed).sum())} file cambiati (inclusi i ricalcoli)")
    if hourly:
        counts = {status: sum(row["status"] == status for row in hourly)
                  for status in ("updated", "verified_no_new", "unverified")}
        print(f"- Yahoo 1h: {counts['updated']} aggiornati, {counts['verified_no_new']} verificati senza novità, "
              f"{counts['unverified']} non verificati")
        for row in hourly:
            if row["status"] == "unverified":
                print(f"    {row['ticker']}: {row['reason']}")
    daily = m[m["frequency"] == "giornaliera"].copy()
    daily["last"] = pd.to_datetime(daily["last"])
    stale = daily[daily["last"] < pd.Timestamp.now().normalize() - pd.Timedelta(days=7)]
    if len(stale):
        print(f"- {len(stale)} serie giornaliere ferme da più di 7 giorni (ultima data utile):")
        for _, r in stale.sort_values("last").iterrows():
            print(f"    {r['file']}: {r['last']:%d/%m/%Y}")
    failed = [r for r in results if not r[2]]
    print(f"\nPassi: {len(results) - len(failed)} riusciti, {len(failed)} in errore")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
