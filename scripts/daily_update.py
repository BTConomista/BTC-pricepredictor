"""Aggiornamento quotidiano: esegue in ordine tutti gli script di raccolta, poi i controlli.

Ogni passo gira da solo: se uno fallisce, gli altri proseguono e il file precedente resta.
Alla fine stampa un riepilogo:
- esito e durata di ogni passo;
- per ogni serie del catalogo, se ha dati nuovi rispetto a prima del giro;
- le serie giornaliere ferme da più di 7 giorni (fonte in ritardo, sospesa o in errore).

Passi (nell'ordine):
  btc         candele BTC da tutte le piattaforme (1h, 4h, 1d, 1w, 1M)
  external    serie esterne (FRED, Yahoo giornaliero, on-chain, COT, tassi, dominance, ...)
  alfred      versioni storiche ALFRED
  binance     funding e open interest dall'archivio pubblico Binance (incrementale)
  intraday    candele orarie Yahoo (incrementale: conserva lo storico oltre i 730 giorni di Yahoo)
  timeframes  1w e 1M di ogni serie giornaliera, 4h dalle candele orarie, 1d/1w/1M di Binance
  indicators  medie mobili e indicatori di BTC
  inventory   catalogo point-in-time e data/INVENTARIO.md
  checks      controlli point-in-time e test

L'archivio delle risposte grezze (collect_btc_priority.py) è separato: si aggiunge con
--archive-out <cartella privata>.

Uso:  python scripts/daily_update.py [--only intraday,timeframes,...] [--skip btc] [--archive-out DIR]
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
    "btc": [["download_btc_history.py"], ["download_btc_sources.py"]],
    "external": [["download_external.py"]],
    "alfred": [["download_alfred.py"]],
    "binance": [["download_binance.py"]],
    "intraday": [["download_intraday.py"]],
    "timeframes": [["build_timeframes.py"]],
    "indicators": [["build_indicators.py"]],
    "inventory": [["point_in_time.py"], ["make_inventory.py"]],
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
    a = ap.parse_args()
    steps = [s for s in a.only.split(",") if s and s not in a.skip.split(",")]
    unknown = set(steps) - set(STEPS)
    if unknown:
        sys.exit(f"passi sconosciuti: {sorted(unknown)}")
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
                print(f"[{'OK' if ok else 'ERRORE'}] {s:11s} {' '.join(args):40s} {sec:6.0f} s")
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
