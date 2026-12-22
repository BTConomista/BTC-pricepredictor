"""Controllo di qualità dei file pubblici: cerca errori nei VALORI, non nei ritardi (per quelli c'è check_freshness.py).

Non corregge nulla: elenca i casi da escludere o verificare prima di usare una serie.
- date doppie in una serie che dovrebbe avere una riga per data;
- picchi isolati nelle chiusure Yahoo (oltre 3 volte la seduta prima e quella dopo, o meno di un terzo): quasi
  sempre errori della fonte;
- salti permanenti nelle chiusure Yahoo (oltre 3 volte da una seduta all'altra): spesso uno split o un
  raggruppamento non rettificato, a volte un movimento vero;
- candele incoerenti: massimo sotto l'apertura o la chiusura, o minimo sopra;
- buchi oltre 12 giorni nelle serie giornaliere di mercato;
- catalogo non allineato al file.

Uscite: reports/data-quality/<data>.md e <data>.csv.
Uso:  python scripts/check_data_quality.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from data_store import PUBLIC, now_utc

OUT = Path(__file__).resolve().parent.parent / "reports" / "data-quality"
MANY_PER_DATE = ("alfred", "treasurydirect", "eventi")        # più righe per data per costruzione
MANY_FILES = ("altri/fdic_bank_failures.csv", "treasury_fiscale/buybacks.csv")
EVENTS = (*MANY_PER_DATE, "nyfed_mercati")                     # senza cadenza fissa: i buchi sono normali
KNOWN = {   # casi verificati a mano
    ("yahoo/CAN.csv", "2026-12-04"): "raggruppamento ADS 1 a 25 annunciato per il 4/12/2026 (Canaan, 6-K SEC): i prezzi "
                                     "precedenti non sono rettificati, dividere o escludere",
}


def price_jumps(close: pd.Series) -> tuple[list[int], list[int]]:
    """Posizioni dei picchi isolati e dei salti permanenti (fattore 3) in una serie di chiusure."""
    c = close.where(close > 0)
    prev, nxt = c.ffill().shift(1), c.bfill().shift(-1)
    r1, r2 = np.log(c / prev), np.log(c / nxt)
    limit = np.log(3)
    spike = (r1.abs() > limit) & (r2.abs() > limit) & (np.sign(r1) == np.sign(r2))
    # il ritorno dal picco non è un secondo salto
    jump = (r1.abs() > limit) & ~spike & ~spike.shift(1, fill_value=False)
    return list(np.flatnonzero(spike)), list(np.flatnonzero(jump))


def ohlc_errors(d: pd.DataFrame) -> pd.Series:
    tol = 1e-6 * d["close"].abs()
    return (d["high"] < d[["open", "close", "low"]].max(axis=1) - tol) | (d["low"] > d[["open", "close"]].min(axis=1) + tol)


def inspect(row) -> list[tuple]:
    path = PUBLIC / row.file
    if not path.exists():
        return [(row.file, "file mancante", "", "")]
    d = pd.read_csv(path, low_memory=False)
    if "date" not in d or d.empty:
        return []
    out, day = [], d["date"].astype(str).str[:10]
    if len(d) != row.rows or day.max() != str(row.last)[:10]:
        out.append((row.file, "catalogo non allineato", day.max(), f"righe {row.rows} nel catalogo, {len(d)} nel file"))
    if row.source not in MANY_PER_DATE and row.file not in MANY_FILES and d["date"].duplicated().any():
        out.append((row.file, "date doppie", d.loc[d["date"].duplicated(), "date"].iloc[-1], f"{int(d['date'].duplicated().sum())} righe"))
    if row.frequency == "giornaliera" and row.source not in EVENTS and row.file not in MANY_FILES:
        gap = pd.to_datetime(day).sort_values().diff().dt.days
        if (gap > 12).any():
            out.append((row.file, "buchi oltre 12 giorni", day[gap[gap > 12].index[-1]], f"{int((gap > 12).sum())} buchi, il più lungo di {int(gap.max())} giorni"))
    if row.source == "yahoo" and "close" in d:
        spikes, jumps = price_jumps(pd.to_numeric(d["close"], errors="coerce"))
        for kind, idx in (("picco isolato", spikes), ("salto permanente", jumps)):
            out += [(row.file, kind, day[i], KNOWN.get((row.file, day[i]), f"{d['close'][i - 1]:.6g} -> {d['close'][i]:.6g}")) for i in idx]
        if {"open", "high", "low"} <= set(d):
            bad = ohlc_errors(d)
            if bad.any():
                out.append((row.file, "candele incoerenti", day[bad[bad].index[-1]], f"{int(bad.sum())} su {len(d)} ({bad.mean():.1%})"))
    return out


def main() -> None:
    cat = pd.read_csv(PUBLIC / "catalog.csv")
    t = pd.DataFrame([x for r in cat.itertuples() for x in inspect(r)], columns=["file", "problema", "ultima_data", "dettaglio"])
    OUT.mkdir(parents=True, exist_ok=True)
    day = f"{now_utc():%Y-%m-%d}"
    t.sort_values(["problema", "file", "ultima_data"]).to_csv(OUT / f"{day}.csv", index=False)
    lines = [f"# Controllo di qualità dei dati, {day}", "",
             f"{len(cat)} serie controllate con `scripts/check_data_quality.py`. È un elenco di casi da verificare o escludere: "
             "nessun valore è stato corretto. I file Yahoo sono fermi per policy, quindi i loro errori restano finché non "
             "si usa un'altra fonte.", ""]
    for kind, g in t.groupby("problema"):
        lines.append(f"## {kind.capitalize()} ({g['file'].nunique()} file)")
        lines += [f"- `{r.file}`, {r.ultima_data}: {r.dettaglio}" for r in g.head(40).itertuples()]
        if len(g) > 40:
            lines.append(f"- altri {len(g) - 40}: vedere il CSV")
        lines.append("")
    (OUT / f"{day}.md").write_text("\n".join(lines), encoding="utf-8")
    print(t.groupby("problema")["file"].agg(["size", "nunique"]).to_string() if len(t) else "nessun problema")


if __name__ == "__main__":
    main()
