"""Controlli automatici contro il look-ahead bias nei dati esterni.

Da eseguire dopo ogni download:  python scripts/check_point_in_time.py
Termina con errore se un controllo fallisce.
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from point_in_time import ROOT, SAME_RELEASE, asof, available_at, cftc_release, first_release_times, load_pit

ALL_STATUSES = {"ok", "serve_vintage", "rivista_senza_vintage", "rischio_hindsight", "vintage"}

FAIL: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("OK   " if cond else "FAIL ") + msg)
    if not cond:
        FAIL.append(msg)


def main() -> None:
    cat = pd.read_csv(ROOT / "catalog.csv")
    now = pd.Timestamp.now(tz="UTC")

    # 1. ogni dato diventa disponibile DOPO (o insieme a) la sua data di riferimento
    bad = []
    for f in cat["file"]:
        df = load_pit(f, allow=ALL_STATUSES)  # solo per controllare i timestamp di tutte le serie
        if df["available_at"].isna().any():
            bad.append(f"{f}: available_at mancante")
            continue
        if not f.startswith("placebo/moon"):
            # data di riferimento = inizio del periodo -> disponibilità strettamente successiva
            early = (df["available_at"] <= df["date"]).sum()
            if early:
                bad.append(f"{f}: {early} righe disponibili prima/alla data di riferimento")
        if f.startswith("yahoo/") and (df["available_at"] > now).any():
            bad.append(f"{f}: candela non ancora chiusa salvata")
    check(not bad, f"disponibilità coerente per tutte le {len(cat)} serie" + ("" if not bad else f": {bad[:5]}"))

    # 2. regola COT confrontata con il calendario ufficiale CFTC 2026
    sched = {1: [5, 9, 16, 23, 30], 2: [6, 13, 20, 27], 3: [6, 13, 20, 27], 4: [3, 10, 17, 24],
             5: [1, 8, 15, 22, 29], 6: [5, 12, 22, 26], 7: [6, 10, 17, 24, 31], 8: [7, 14, 21, 28],
             9: [4, 11, 18, 25], 10: [2, 9, 16, 23, 30], 11: [6, 16, 20, 30], 12: [4, 11, 18, 28]}
    official = sorted(pd.Timestamp(2026, m, d) for m, ds in sched.items() for d in ds)
    official = [d for d in official if d <= pd.Timestamp("2026-12-11")]   # poi due uscite a settimana
    tues = pd.Series(pd.date_range("2025-12-30", "2026-12-08", freq="W-TUE"))
    got = cftc_release(tues)[0].dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    check(list(got) == official, f"date di uscita COT = calendario ufficiale CFTC 2026 ({len(tues)} settimane)")
    #    dal 14/12/2026 (comunicato CFTC 9336-26): lunedì -> mercoledì e mercoledì -> venerdì, 15:30 ET
    semi = [pd.Timestamp(d) for d in (
        "2026-12-16 2026-12-18 2026-12-23 2026-12-30 2027-01-04 2027-01-06 2027-01-08 2027-01-13 2027-01-15 2027-01-20 "
        "2027-01-22 2027-01-27 2027-01-29 2027-02-03 2027-02-05 2027-02-10 2027-02-12 2027-02-17 2027-02-19 2027-02-24 "
        "2027-02-26").split()]
    days = pd.Series([d for d in pd.date_range("2026-12-14", "2027-02-24") if d.weekday() in (0, 2)
                      and d != pd.Timestamp("2026-12-23")])   # nessuna uscita in calendario per il 23/12
    got = cftc_release(days)[0].dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    check(list(got) == semi, f"date di uscita COT = calendario ufficiale CFTC a due uscite ({len(semi)} fino a febbraio 2027)")

    # 3. Yahoo: data di seduta locale (Sydney, estate australe)
    ax = load_pit("yahoo/_AXJO.csv").set_index("date")
    d = pd.Timestamp("2025-01-06", tz="UTC")
    check(d in ax.index and ax.loc[d, "available_at"] == pd.Timestamp("2025-01-06 05:25", tz="UTC"),
          "ASX 200 del 06/01/2025 datato 06/01 e disponibile alle 05:25 UTC")

    # 4. COT: il dato del martedì non è mai visibile prima del venerdì; dal 14/12/2026 bastano due giorni
    cot = load_pit("cftc/cot_cme_bitcoin.csv")
    minimum = np.where(cot["date"] >= pd.Timestamp("2026-12-14", tz="UTC"), 2, 3)
    check((cot["available_at"] - cot["date"] >= pd.to_timedelta(minimum, unit="D")).all(),
          "COT bitcoin: almeno 3 giorni tra data dei dati e pubblicazione (2 dal 14/12/2026)")

    # 5. as-of join: su istanti casuali, nessun valore usato è disponibile dopo l'istante
    rng = np.random.default_rng(0)
    times = pd.to_datetime(rng.integers(pd.Timestamp("2011-01-01").value, now.value, 2000), utc=True)
    leaks = 0
    for f in ["fred/DGS10.csv", "fred/DEXUSEU.csv", "cftc/cot_cme_bitcoin.csv", "yahoo/_GSPC.csv"]:
        df = load_pit(f)
        col = "value" if "value" in df else df.columns[1]
        out = asof(df, times, [col])
        leaks += int((out["available_at"] > out.index).sum())
    check(leaks == 0, "as-of join: nessun valore preso dal futuro su 2.000 istanti casuali")

    # 6. regole mensili confrontate con le uscite reali (ALFRED): la regola di riserva
    #    non deve mai rendere un dato disponibile prima della sua prima pubblicazione
    #    Eccezione nota: ad ALFRED manca la versione dei claims del 22/03/2018, quindi la settimana
    #    del 17/03/2018 risulta uscita il 29/03 (data ALFRED in ritardo, non regola in anticipo).
    known_gaps = {"ICSA": [pd.Timestamp("2018-03-17", tz="UTC")]}
    for sid in sorted(set(SAME_RELEASE.values())):
        rel = first_release_times(sid)
        if rel is None:
            continue
        rel = rel.drop(known_gaps.get(sid, []), errors="ignore")
        rule = available_at(f"fred/{sid}.csv", pd.Series(rel.index), releases=False)[0]
        early = int((rule.values < rel.values).sum())
        check(early == 0, f"{sid}: regola mai in anticipo sull'uscita reale ALFRED ({early} periodi su {len(rel)})")

    # 7. versioni ALFRED: ora segnata come assegnata (non verificata), in tutti i file
    alf = [f for f in cat["file"] if f.startswith("alfred/")]
    unmarked = [f for f in alf if pd.read_csv(ROOT / f, usecols=lambda c: c == "release_time_verified")
                .get("release_time_verified", pd.Series([True])).astype(bool).any()]
    check(not unmarked, f"versioni ALFRED: ora marcata come non verificata in tutti i {len(alf)} file"
          + ("" if not unmarked else f": {unmarked}"))

    # 8. Binance: periodi di funding contigui, barre di 4 ore chiuse e senza fotografie a zero
    fr = load_pit("binance/funding_btcusdt.csv")
    gaps = int((fr["available_at"].diff().dt.total_seconds().div(3600) > fr["interval_hours"] + 0.1).sum())
    check(gaps == 0, f"funding Binance: nessun periodo mancante ({len(fr)} periodi)")
    mt = load_pit("binance/metrics_btcusdt_4h.csv")
    check((mt["available_at"] - mt["date"] == pd.Timedelta(hours=4)).all() and (mt["available_at"] <= now).all()
          and not (mt["open_interest_btc"] <= 0).any(),
          "open interest Binance: barre di 4 ore chiuse, nessun valore a zero")

    # 9. altri timeframe: candele chiuse, note dopo l'inizio del periodo, coerenti con la serie giornaliera
    tfc = pd.read_csv(ROOT / "timeframes" / "catalog.csv")
    from point_in_time import timeframe_end
    bad = []
    for f, tf in zip(tfc["file"], tfc["timeframe"]):
        df = load_pit(f, allow=ALL_STATUSES)
        if df.empty:
            continue
        end = timeframe_end(df["date"], tf)
        if (df["available_at"] < end).any() or not (end <= now).all() \
                or df["available_at"].isna().any() or df["date"].duplicated().any() \
                or (tf in ("1h", "4h") and (df["available_at"] > now).any()):
            bad.append(f)
    check(not bad, f"altri timeframe: {len(tfc)} file con candele chiuse e disponibilità coerente"
          + ("" if not bad else f": {bad[:5]}"))
    d = load_pit("yahoo/_GSPC.csv").set_index("date")
    w = load_pit("timeframes/yahoo/_GSPC_1w.csv").set_index("date")
    wk = d.loc["2024-01-08":"2024-01-12"]
    row = w.loc[pd.Timestamp("2024-01-08", tz="UTC")]
    check(row["close"] == wk["close"].iloc[-1] and row["high"] == wk["high"].max() and row["n"] == 5,
          "S&P 500 settimana dell'08/01/2024: chiusura, massimo e sedute uguali al giornaliero")

    # 10. esempio leggibile: CPI di ottobre 2026 (caricato solo in modalità esplorativa)
    cpi = load_pit("fred/CPIAUCSL.csv", allow=ALL_STATUSES).set_index("date")
    oct26 = pd.Timestamp("2026-10-01", tz="UTC")
    if oct26 in cpi.index:
        print(f"     esempio: CPI di ottobre 2026 -> disponibile dal {cpi.loc[oct26, 'available_at']:%d/%m/%Y %H:%M} UTC")

    print("\nStato point-in-time del catalogo:")
    print(cat["pit_status"].value_counts().to_string())
    if FAIL:
        sys.exit(1)


if __name__ == "__main__":
    main()
