"""Scrive data/PRIVATE_DATASETS.md: l'elenco dei dati PRIVATI (solo metadati: percorso, copertura, diritti,
regola di disponibilità, stato point-in-time). I dati restano in data/private/ (o BTC_PRIVATE_DIR), esclusi da git.

Se il catalogo privato non esiste (copia del repository senza dati privati) il file non viene toccato.

Uso:  python3 make_private_inventory.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_store as ds  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "data" / "PRIVATE_DATASETS.md"
# fonti che non conservano lo storico: se il giro quotidiano salta un giorno, quel giorno è perso
NO_HISTORY = {
    "private/deribit/options_btc_by_expiry.csv": "istantanea: la catena opzioni non ha storico gratuito",
    "private/deribit/options_btc_by_strike.csv": "istantanea: la catena opzioni non ha storico gratuito",
    "private/deribit/futures_btc_basis.csv": "istantanea: i futures scaduti spariscono dall'API",
    "private/okx/funding_btcusdt_swap.csv": "l'API conserva circa 3 mesi",
    "private/okx/oi_volume_btc_1d.csv": "l'API conserva circa 180 giorni",
    "private/okx/oi_volume_btc_1h.csv": "l'API conserva circa 30 giorni",
    "private/okx/long_short_ratio_btc_1d.csv": "l'API conserva circa 180 giorni",
    "private/okx/long_short_ratio_btc_1h.csv": "l'API conserva circa 30 giorni",
    "private/okx/taker_volume_btc_1d.csv": "l'API conserva circa 70 giorni",
    "private/okx/taker_volume_btc_1h.csv": "l'API conserva circa 3 giorni",
    "private/polymarket/prices_1h.csv.gz": "l'API conserva il dettaglio orario per circa un mese",
}

HEADER = """# Dati privati (non pubblicati)

Generato da `scripts/make_private_inventory.py`: solo metadati. I file sono in `data/private/`
(o nella cartella indicata da `BTC_PRIVATE_DIR`), esclusa da git con `.gitignore`: dati di exchange e
derivati, licenze "solo uso personale", dati di terzi o con permesso richiesto non si ripubblicano
in questo repository pubblico (vedi `reports/data-publications/` e `sentiment/README.md`).

**Vanno aggiornati OGNI GIORNO** con `python scripts/daily_update.py` (passi `binance_extra`, `deribit`,
`crypto_markets`, `polymarket`, `private_macro`, `private_flows`, `features`). Le fonti segnate "senza storico" conservano
solo pochi giorni o mesi, o sono istantanee: un giorno saltato non si recupera più.

Il container cloud in cui sono stati scaricati la prima volta è temporaneo: per conservarli serve
una copia privata fuori dal repository (disco locale o archivio privato), oppure riscaricarli con
gli stessi script.

Caricamento: `load_pit("private/<percorso>")` con lo stesso controllo fail-closed dei dati pubblici
(stati: `ok` ammesso; `rivista_senza_vintage` e `ora_non_verificata` rifiutati per default).
"""


def main() -> None:
    if not ds.PRIVATE_CATALOG.exists():
        print("catalogo privato assente: PRIVATE_DATASETS.md non modificato")
        return
    cat = pd.read_csv(ds.PRIVATE_CATALOG).sort_values("file")
    lines = [HEADER, f"Aggiornato al {ds.now_utc():%Y-%m-%d %H:%M} UTC: {len(cat)} file.", ""]
    late = cat[cat["file"].isin(NO_HISTORY)]
    lines += [f"## Senza storico alla fonte ({len(late)}): non saltare un giorno", ""]
    lines += [f"- `{r.file}`: {NO_HISTORY[r.file]}" for r in late.itertuples()]
    lines.append("")
    cat["fonte"] = cat["file"].str.removeprefix(ds.PRIVATE_PREFIX).str.split("/").str[0]
    for src, g in cat.groupby("fonte", sort=True):
        lines += [f"## {src}", f"Diritti: {g['rights'].iloc[0]}", ""]
        for r in g.itertuples():
            tag = " (senza storico)" if r.file in NO_HISTORY else ""
            lines.append(f"- `{r.file}`{tag}: {r.description}")
            n = f"{r.rows:,}".replace(",", ".")
            lines.append(f"  - {r.frequency}, {r.first} → {r.last}, {n} righe")
            lines.append(f"  - disponibilità: {r.availability_rule}; stato point-in-time: {r.pit_status}")
        lines.append("")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"{OUT}: {len(cat)} file privati")


if __name__ == "__main__":
    main()
