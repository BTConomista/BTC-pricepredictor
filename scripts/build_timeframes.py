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
  `n` = numero di periodi inclusi;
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
HELPERS = {"release_uncertain", "release_time_verified", "vintage", "interval_hours", "split_after"}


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


def aggregate(df: pd.DataFrame, tf: str, by_end: pd.Timedelta | None = None) -> pd.DataFrame:
    """Aggrega una serie (già con available_at) nel timeframe tf.
    by_end: durata delle righe di partenza; se data, ogni riga va nel periodo che contiene la sua
    FINE (serve per le candele 1h di borse che aprono alla mezz'ora, es. 15:30-16:30 UTC)."""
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
    closed = (end <= pd.Timestamp.now(tz="UTC")) & (end <= covered_until(key))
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


def main() -> None:
    cat = pd.read_csv(ROOT / "catalog.csv")
    rows = []
    for _, r in cat.iterrows():
        f, src = r["file"], r["source"]
        if src in SKIP_SOURCES or f in SKIP_FILES:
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
            rows.append({**write(src, name, tf, aggregate(base, tf)), "base_file": f,
                         "base_frequency": r["frequency"], "pit_status": r["pit_status"], "kind": "derivato"})
    # candele orarie raccolte da Yahoo -> 4h
    for p in sorted((OUT / "yahoo").glob("*_1h.csv")):
        h = pd.read_csv(p)
        h["date"] = pd.to_datetime(h["date"], utc=True)
        h["available_at"] = pd.to_datetime(h["available_at"], utc=True)
        name = p.name.removesuffix("_1h.csv")
        base = f"yahoo/{name}.csv"
        status = cat.loc[cat["file"] == base, "pit_status"]
        status = status.iloc[0] if len(status) else "rischio_hindsight"
        rows.append({"file": f"timeframes/yahoo/{p.name}", "timeframe": "1h", "rows": len(h),
                     "first": h["date"].min().date(), "last": h["date"].max().date(), "base_file": base,
                     "base_frequency": "oraria", "pit_status": status, "kind": "raccolto (Yahoo, ultimi 730 giorni + archivio)"})
        rows.append({**write("yahoo", name, "4h", aggregate(h, "4h", by_end=pd.Timedelta(hours=1))),
                     "base_file": f"timeframes/yahoo/{p.name}", "base_frequency": "oraria",
                     "pit_status": status, "kind": "derivato"})
    tfcat = pd.DataFrame(rows).sort_values(["base_file", "timeframe"])
    tfcat.to_csv(OUT / "catalog.csv", index=False)
    print(f"{len(tfcat)} file di altri timeframe:", tfcat["timeframe"].value_counts().to_dict())


if __name__ == "__main__":
    main()
