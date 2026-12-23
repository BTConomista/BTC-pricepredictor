"""Controlli point-in-time strutturali e sintetici, senza leggere dati storici
di vendor o il campione holdout. Il controllo dei valori richiede fonti
e versioni autorizzate separatamente. Uso: python scripts/check_point_in_time.py.
"""
from __future__ import annotations

import sys
import pandas as pd

from point_in_time import ROOT, asof, cftc_release, yahoo_available_at

FAIL: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("OK   " if cond else "FAIL ") + msg)
    if not cond:
        FAIL.append(msg)


def main() -> None:
    FAIL.clear()
    cat = pd.read_csv(ROOT / "catalog.csv")
    check(cat["file"].is_unique and cat["pit_status"].notna().all(),
          "catalogo: percorsi univoci e stati PIT dichiarati")
    check(all((ROOT / f).is_file() for f in cat["file"]),
          f"catalogo: esistenza dei {len(cat)} file dichiarati (senza aprire le serie)")
    tfc = pd.read_csv(ROOT / "timeframes" / "catalog.csv")
    check(tfc["file"].is_unique and all((ROOT / f).is_file() for f in tfc["file"]),
          f"timeframe: {len(tfc)} percorsi univoci ed esistenti (copertura non certificata)")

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

    # Stessi casi limite del calendario/fuso, senza osservazioni di mercato.
    sidney = yahoo_available_at(pd.Series(pd.to_datetime(["2025-01-06"])),
                               "Australia/Sydney", "INDEX")
    check(sidney.iloc[0] == pd.Timestamp("2025-01-06 05:25", tz="UTC"),
          "data locale Sydney in estate australe: orario sintetico corretto")
    toy = pd.DataFrame({"available_at": pd.to_datetime(["2024-01-02", "2024-01-04"], utc=True),
                        "value": [10., 20.]})
    toy.attrs.update(pit_file="synthetic", pit_status="ok")
    t = pd.to_datetime(["2024-01-01", "2024-01-03", "2024-01-04"], utc=True)
    got = asof(toy, t, ["value"])
    check(pd.isna(got["value"].iloc[0]) and got["value"].iloc[1:].tolist() == [10., 20.]
          and (got["available_at"].dropna() <= got["available_at"].dropna().index).all(),
          "join asof sintetico: nessuna visibilità prima della pubblicazione")

    print("\nControlli di soli metadati/calendari e casi sintetici: NON attestano che")
    print("le serie storiche siano point-in-time, complete, con diritti verificati o utilizzabili.")
    print("Per regressioni sintetiche: python -m pytest -q tests/test_data_integrity.py.")
    if FAIL:
        sys.exit(1)


if __name__ == "__main__":
    main()
