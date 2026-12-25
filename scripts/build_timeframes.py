"""Costruisce le altre scale temporali (timeframe) di ogni serie, come per BTC: 1h, 4h, 1d, 1w, 1M.

Stesse convenzioni dei prezzi BTC (data/btc/README.md):
- candele settimanali dal lunedì 00:00 UTC, mensili dal giorno 1 alle 00:00 UTC;
- candele 4h allineate a 00, 04, 08, 12, 16, 20 UTC, come quelle di BTC;
- si salvano solo i periodi CHIUSI: finiti E coperti dai dati fino in fondo. Se una fonte si ferma a metà
  settimana, quella settimana non esce finché non arrivano i giorni mancanti (o un dato successivo).

Cosa si costruisce, a partire da cosa:
- serie giornaliere (Yahoo, FRED, on-chain, stablecoin, tassi esteri, dominance, ...): 1w e 1M;
- serie settimanali (FRED, COT): 1M;
- candele orarie Yahoo (scripts/download_intraday.py): 4h;
- Binance: funding (8 ore) e open interest (4 ore): 1d, 1w e 1M.
Le serie mensili o più lente non hanno timeframe più brevi: nessun dato li può creare.

Come si aggrega:
- candele (open, high, low, close): apertura del primo periodo, massimo, minimo, chiusura
  dell'ultimo; volume sommato;
- serie a valore singolo (`value`): open, high, low, close del valore nel periodo;
- altre colonne numeriche: ultimo valore; `*_mean` media; `n_obs` somma; `funding_rate`
  somma (costo totale del periodo) e media;
- `available_at` = massimo fra chiusura del periodo e disponibilità di tutti i dati inclusi;
  `n` = numero di periodi inclusi, `coverage_status` = complete / gap / calendar_unverified;
  solo una griglia di calendario esplicita e verificata può certificare che non mancano osservazioni.
  Le sedute/ferie sconosciute non vengono classificate falsamente come buchi; restano non verificate.
- stato point-in-time: lo stesso della serie di partenza (una serie rivista resta rivista).

Output: data/external/timeframes/<fonte>/<nome>_<tf>.csv e il catalogo
data/external/timeframes/catalog.csv. I file 1w/1M/1d/4h sono DERIVATI: si rigenerano interi a
ogni esecuzione. Le candele 1h di Yahoo sono raccolte (download_intraday.py) e non si toccano.
Uso:  python scripts/build_timeframes.py
"""

from __future__ import annotations

import pandas as pd

from point_in_time import BAR_SPANS, ROOT, load_pit, timeframe_end

OUT = ROOT / "timeframes"
ALL = {"ok", "serve_vintage", "rivista_senza_vintage", "rischio_hindsight"}
SKIP_SOURCES = {"alfred", "placebo", "treasurydirect", "eventi"}   # versioni, placebo, aste e calendari (più righe per data)
SKIP_FILES = {"altri/fdic_bank_failures.csv", "treasury_fiscale/buybacks.csv"}   # elenchi di eventi, non serie numeriche
HELPERS = {"release_uncertain", "release_time_verified", "vintage", "interval_hours", "split_after", "coverage_status"}
# Non viene letta, rigenerata o cancellata: ferma alla fonte e con vintage non verificati.
QUARANTINED_SOURCES = {"blockchain_com", "yahoo", "fred", "alfred", "binance", "coinmetrics",
                       "defillama", "cmc_global", "mcap"}
# Questi conteggi sono definiti su giorni UTC consecutivi, indipendentemente
# dalle sedute di mercato. Non inferire calendari di borsa da giorni osservati.
UTC_DAILY_SOURCES = {"wikimedia", "alternative_me"}


def period_start(dates: pd.Series, tf: str) -> pd.Series:
    d = dates.dt.tz_convert("UTC")
    if tf == "1M":
        return d.dt.tz_localize(None).dt.to_period("M").dt.start_time.dt.tz_localize("UTC")
    if tf == "1w":
        day = d.dt.floor("D")
        return day - pd.to_timedelta(day.dt.weekday, unit="D")
    return d.dt.floor(BAR_SPANS[tf])


def covered_until(dates: pd.Series) -> pd.Timestamp:
    """Istante fino a cui la serie è completa = quando è attesa la prossima osservazione.
    Serie giornaliera senza sabati e domeniche: il prossimo giorno lavorativo; altrimenti il passo più breve
    tra le ultime osservazioni. Con una sola osservazione il passo è ignoto: vale solo la fine del periodo."""
    d = dates.drop_duplicates().sort_values().tail(15)
    if len(d) < 2:
        return pd.Timestamp.max.tz_localize("UTC")
    step = d.diff().min()
    if step == pd.Timedelta(days=1) and (d.dt.weekday < 5).all():
        return d.iloc[-1] + pd.offsets.BDay(1)
    return d.iloc[-1] + step


def aggregate(df: pd.DataFrame, tf: str, by_end: pd.Timedelta | None = None, *,
              calendar: str = "unknown", step: pd.Timedelta | None = None,
              holidays: set | None = None) -> pd.DataFrame:
    """Aggrega una serie (già con available_at) nel timeframe tf.
    by_end: durata delle righe di partenza; assegna ogni riga per fine barra.
    calendar="continuous": griglia UTC senza interruzioni, con passo esplicito.
    calendar="weekdays": solo giornaliero e festività esplicite; non è un
    calendario universale di borsa. Se manca il calendario non si dichiara
    completa la candela, ma si mantiene il dato descrittivo.
    """
    if calendar not in ("unknown", "continuous", "weekdays"):
        raise ValueError(f"calendario non supportato: {calendar}")
    if calendar == "continuous" and (step is None or step <= pd.Timedelta(0) or by_end is not None):
        raise ValueError("calendario continuo: serve il passo UTC positivo delle date di inizio")
    if calendar == "weekdays" and (step != pd.Timedelta(days=1) or holidays is None or by_end is not None):
        raise ValueError("calendario lavorativo: serve il passo giornaliero e l'elenco delle festività")
    df = df.sort_values("date")
    key = df["date"] + by_end - pd.Timedelta(seconds=1) if by_end is not None else df["date"]
    g = df.assign(_p=period_start(key, tf)).groupby("_p")
    cols = [c for c in df.columns if c not in HELPERS | {"date", "available_at"}]
    out = {}
    if {"open", "high", "low", "close"} <= set(cols):
        out.update(open=g["open"].first(), high=g["high"].max(), low=g["low"].min(), close=g["close"].last())
        if "volume" in cols:
            out["volume"] = g["volume"].sum(min_count=1)
        cols = [c for c in cols if c not in {"open", "high", "low", "close", "volume"}]
    elif "value" in cols:
        out.update(open=g["value"].first(), high=g["value"].max(), low=g["value"].min(), close=g["value"].last())
        cols.remove("value")
    for c in cols:
        if df[c].dtype == bool:
            out[c] = g[c].any()
        elif not pd.api.types.is_numeric_dtype(df[c]):
            continue
        elif c == "funding_rate":
            out["funding_rate_sum"], out["funding_rate_mean"] = g[c].sum(min_count=1), g[c].mean()
        elif c.endswith("_mean"):
            out[c] = g[c].mean()
        elif c == "n_obs":
            out[c] = g[c].sum()
        else:
            out[c] = g[c].last()
    res = pd.DataFrame(out)
    res["n"] = g.size()
    res["available_at"] = g["available_at"].max()
    res.index.name = "date"
    res = res.reset_index()
    end = timeframe_end(res["date"], tf)
    res["available_at"] = res["available_at"].mask(res["available_at"] < end, end)
    # Per ogni periodo confronta le timestamp attese con quelle effettive.
    # Gli scambi chiusi per ferie non sono buchi: o conosciamo il calendario,
    # oppure dichiariamo "calendar_unverified", non "complete".
    def coverage(row) -> str:
        part = g.get_group(row["date"])
        actual = pd.DatetimeIndex(part["date"])
        essential = [c for c in ("value", "open", "high", "low", "close", "funding_rate") if c in part]
        if actual.has_duplicates or (essential and part[essential].isna().any().any()):
            return "gap"
        if calendar == "unknown":
            return "calendar_unverified"
        finish = timeframe_end(pd.Series([row["date"]]), tf).iloc[0]
        expected = pd.date_range(row["date"], finish, freq=step, inclusive="left")
        if calendar == "weekdays":
            expected = expected[(expected.weekday < 5) & ~expected.normalize().isin(
                pd.to_datetime(list(holidays), utc=True))]
        return "complete" if actual.equals(expected) else "gap"
    if calendar == "unknown" and not res.empty:                                # stessa regola di coverage(), senza passare riga per riga
        essential = [c for c in ("value", "open", "high", "low", "close", "funding_rate") if c in df]
        bad = df["date"].duplicated(keep=False) | (df[essential].isna().any(axis=1) if essential else False)
        gap = bad.groupby(period_start(key, tf)).any().reindex(res["date"]).to_numpy(bool)
        res["coverage_status"] = pd.Series(gap, res.index).map({True: "gap", False: "calendar_unverified"})
    else:
        res["coverage_status"] = res.apply(coverage, axis=1) if not res.empty else pd.Series(dtype=str)
    # A verified complete grid is sufficient even if the last open day
    # precedes a holiday or the source has not yet produced its next row.
    closed = (end <= pd.Timestamp.now(tz="UTC")) & ((end <= covered_until(key)) |
                                                    res["coverage_status"].eq("complete"))
    return res[closed & res["available_at"].notna()]


def write(src: str, name: str, tf: str, df: pd.DataFrame) -> dict:
    d = OUT / src
    d.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    fmt = "%Y-%m-%d" if tf in ("1d", "1w", "1M") else "%Y-%m-%dT%H:%M:%SZ"
    out["date"] = out["date"].dt.strftime(fmt)
    out["available_at"] = out["available_at"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    path = d / f"{name}_{tf}.csv"
    out.to_csv(path, index=False, float_format="%.10g")
    return {"file": f"timeframes/{src}/{name}_{tf}.csv", "timeframe": tf, "rows": len(df),
            "first": df["date"].min().date() if len(df) else None,
            "last": df["date"].max().date() if len(df) else None}


def conteggi(a: pd.DataFrame) -> dict:
    return {"complete_periods": int(a["coverage_status"].eq("complete").sum()), "gap_periods": int(a["coverage_status"].eq("gap").sum()),
            "unverified_periods": int(a["coverage_status"].eq("calendar_unverified").sum())}


def orarie(cat: pd.DataFrame) -> list[dict]:
    """Candele orarie: non leggere fonti sospese."""
    if "yahoo" in QUARANTINED_SOURCES:
        return []
    rows = []
    for p in sorted((OUT / "yahoo").glob("*_1h.csv")):
        h = pd.read_csv(p)
        h["date"], h["available_at"] = (pd.to_datetime(h[c], utc=True) for c in ("date", "available_at"))
        name = p.name.removesuffix("_1h.csv")
        base = f"yahoo/{name}.csv"
        status = cat.loc[cat["file"] == base, "pit_status"]
        status = status.iloc[0] if len(status) else "rischio_hindsight"
        rows.append({"file": f"timeframes/yahoo/{p.name}", "timeframe": "1h", "rows": len(h), "first": h["date"].min().date(), "last": h["date"].max().date(),
                     "base_file": base, "base_frequency": "oraria", "pit_status": status, "kind": "raccolto (Yahoo, ultimi 730 giorni + archivio)"})
        q = aggregate(h, "4h", by_end=pd.Timedelta(hours=1))
        rows.append({**write("yahoo", name, "4h", q), "base_file": f"timeframes/yahoo/{p.name}", "base_frequency": "oraria", "pit_status": status, "kind": "derivato", **conteggi(q)})
    return rows


def main() -> None:
    cat = pd.read_csv(ROOT / "catalog.csv")
    previous = pd.read_csv(OUT / "catalog.csv") if (OUT / "catalog.csv").exists() else pd.DataFrame()
    rows = []
    for _, r in cat.iterrows():
        f, src = r["file"], r["source"]
        if src in SKIP_SOURCES | QUARANTINED_SOURCES or f in SKIP_FILES:
            continue
        tfs = {"giornaliera": ["1w", "1M"], "settimanale": ["1M"],
               "8 ore": ["1d", "1w", "1M"], "4 ore": ["1d", "1w", "1M"]}.get(r["frequency"], [])
        if not tfs:
            continue
        # Propagate is_estimate with any() for the whole bar: dropping input rows
        # first would present a partial funding sum as a complete official one.
        base = load_pit(f, allow=ALL, include_estimates=True,
                        unverified_time="end_of_day")
        name = f.split("/", 1)[1].removesuffix(".csv")
        for tf in tfs:
            continuous = src in UTC_DAILY_SOURCES and r["frequency"] == "giornaliera"
            agg = aggregate(base, tf, calendar="continuous" if continuous else "unknown",
                            step=pd.Timedelta(days=1) if continuous else None)
            rows.append({**write(src, name, tf, agg), "base_file": f,
                         "base_frequency": r["frequency"], "pit_status": r["pit_status"], "kind": "derivato", **conteggi(agg)})
    if "yahoo" not in QUARANTINED_SOURCES:
        rows += orarie(cat)
    # Mantieni le righe storiche non rigenerate.
    new = pd.DataFrame(rows)
    if new.empty:
        print("Nessuna serie rigenerata")
        return
    if not previous.empty:
        previous = previous.loc[~previous["file"].isin(new["file"])]
    tfcat = pd.concat([previous, new], ignore_index=True).sort_values(["base_file", "timeframe"])
    tfcat.to_csv(OUT / "catalog.csv", index=False)
    print(f"{len(tfcat)} file di altri timeframe:", tfcat["timeframe"].value_counts().to_dict())


if __name__ == "__main__":
    main()
