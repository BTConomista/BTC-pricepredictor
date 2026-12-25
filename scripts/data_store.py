"""Salvataggio delle nuove serie: pubbliche (repository) o private (mai nel repository).

Regola del progetto (reports/data-publications): nel repository pubblico vanno solo dati con
diritti di riuso verificati (enti pubblici USA, BCE con attribuzione, calcoli nostri). I dati
di exchange, derivati, vendor e quelli con licenza "solo uso personale" si salvano in
`data/private/` (esclusa da git) o nella cartella indicata da BTC_PRIVATE_DIR.

Formato comune: `date` (inizio del periodo, UTC) e `available_at` (UTC, quando il valore
era noto). Le revisioni osservate sono registrate separatamente; il file dei valori può contenere la versione corrente.
Il registro di rilevazione non è una ricostruzione delle versioni storiche.
"""

from __future__ import annotations

import os
import threading
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
PUBLIC = REPO / "data" / "external"
REVISIONS = "revisioni.csv"   # in PUBLIC: valori sostituiti da una revisione, con l'ora in cui l'abbiamo vista
PRIVATE = Path(os.environ.get("BTC_PRIVATE_DIR", REPO / "data" / "private"))
PRIVATE_CATALOG = PRIVATE / "catalog.csv"
PRIVATE_PREFIX = "private/"

ISO = "%Y-%m-%dT%H:%M:%SZ"


def now_utc() -> pd.Timestamp:
    return pd.Timestamp(datetime.now(timezone.utc))


def freq_label(dates: pd.Series) -> str:
    """Frequenza dalla distanza mediana tra date uniche (ore per i dati intraday)."""
    d = pd.Series(pd.to_datetime(dates, utc=True).unique()).sort_values()
    if len(d) < 2:
        return "evento"
    gap = d.diff().median()
    hours = gap / pd.Timedelta(hours=1)
    for label, limit in (("1h", 1.5), ("4h", 6), ("8h", 12), ("giornaliera", 36), ("settimanale", 24 * 8),
                         ("mensile", 24 * 32), ("trimestrale", 24 * 95)):
        if hours <= limit:
            return label
    return "annuale"


def _fmt(df: pd.DataFrame) -> pd.DataFrame:
    """date/available_at in UTC: data semplice se tutte le date sono a mezzanotte."""
    out = df.copy()
    for col in ("date", "available_at"):
        if col not in out:
            continue
        ts = pd.to_datetime(out[col], utc=True)
        if col == "date" and (ts == ts.dt.normalize()).all():
            out[col] = ts.dt.strftime("%Y-%m-%d")
        else:
            out[col] = ts.dt.strftime(ISO)
    for col in out.select_dtypes("float"):   # interi grandi per esteso: "%.10g" li arrotonderebbe a 10 cifre
        v = out[col].dropna()
        if len(v) and v.abs().max() >= 1e10 and v.abs().max() < 2**53 and (v == v.round()).all():
            out[col] = out[col].astype("Int64")
    return out


def append_new(old: pd.DataFrame | None, new: pd.DataFrame, keys: list[str] | None = None) -> tuple[pd.DataFrame, int]:
    """Unisce senza riscrivere: le righe già salvate restano, si aggiungono solo chiavi nuove."""
    keys = keys or ["date"]
    new = new.copy()
    for k in keys:
        if k in ("date", "available_at"):
            new[k] = pd.to_datetime(new[k], utc=True)
    if old is None or old.empty:
        out = new.drop_duplicates(keys, keep="last")
        return out.sort_values(keys).reset_index(drop=True), len(out)
    old = old.copy()
    for k in keys:
        if k in ("date", "available_at"):
            old[k] = pd.to_datetime(old[k], utc=True)
    seen = pd.MultiIndex.from_frame(old[keys].astype(str))
    fresh = new[~pd.MultiIndex.from_frame(new[keys].astype(str)).isin(seen)].drop_duplicates(keys, keep="last")
    out = pd.concat([old, fresh], ignore_index=True)
    return out.sort_values(keys).reset_index(drop=True), len(fresh)


def read(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_csv(path, float_precision="round_trip")
    for col in ("date", "available_at"):
        if col in df:
            df[col] = pd.to_datetime(df[col], utc=True)
    return df


def _check(df: pd.DataFrame, name: str, known_in_advance: bool = False) -> None:
    """available_at >= date, salvo i calendari di eventi fissati da regole note in anticipo."""
    if not {"date", "available_at"} <= set(df.columns):
        raise ValueError(f"{name}: servono le colonne date e available_at")
    d = pd.to_datetime(df["date"], utc=True)
    a = pd.to_datetime(df["available_at"], utc=True)
    if d.isna().any() or a.isna().any():
        raise ValueError(f"{name}: date o available_at mancante")
    if known_in_advance:
        return
    if (a < d).any():
        raise ValueError(f"{name}: available_at precede la data di riferimento")


# ------------------------------------------------------------------ privato
def private_path(rel: str) -> Path:
    return PRIVATE / rel


def write_private(rel: str, df: pd.DataFrame, *, source: str, category: str, description: str,
                  rights: str, availability_rule: str, revised: bool = False,
                  pit_status: str | None = None, compress: bool = False, known_in_advance: bool = False) -> dict:
    """Scrive un file privato e aggiorna data/private/catalog.csv."""
    _check(df, rel, known_in_advance)
    path = PRIVATE / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    df = df.sort_values([c for c in ("date", "available_at") if c in df]).reset_index(drop=True)
    _fmt(df).to_csv(path, index=False, compression="gzip" if compress else None)
    if (PRIVATE / ".gitignore").exists() is False:
        (PRIVATE / ".gitignore").write_text("*\n")   # protezione anche se BTC_PRIVATE_DIR è nel repo
    status = pit_status or ("rivista_senza_vintage" if revised else "ok")
    row = {"file": PRIVATE_PREFIX + rel, "source": source, "category": category, "description": description,
           "frequency": freq_label(df["date"]),
           "first": pd.to_datetime(df["date"], utc=True).min().strftime("%Y-%m-%d"),
           "last": pd.to_datetime(df["date"], utc=True).max().strftime("%Y-%m-%d %H:%M"),
           "rows": len(df), "availability_rule": availability_rule, "revised": revised,
           "pit_status": status, "rights": rights, "updated_at_utc": now_utc().strftime(ISO)}
    cat = pd.read_csv(PRIVATE_CATALOG) if PRIVATE_CATALOG.exists() else pd.DataFrame()
    if not cat.empty:
        cat = cat[cat["file"] != row["file"]]
    cat = pd.concat([cat, pd.DataFrame([row])], ignore_index=True).sort_values("file")
    cat.to_csv(PRIVATE_CATALOG, index=False)
    print(f"  privato  {rel:48s} {len(df):>8,d} righe  {row['first']} -> {row['last']}")
    return row


# ------------------------------------------------------------------ pubblico
_LOCK = threading.Lock()
NOT_VALUES = {"available_at", "release_time_verified", "release_uncertain", "noto_dal"}


def _same_value(a, b) -> bool:
    """Compare represented values without a relative tolerance or float coercion.

    Decimal strings that differ only in formatting describe the same value.
    A change after parsing cannot restore source precision already lost.
    """
    if pd.isna(a) or pd.isna(b):
        return bool(pd.isna(a) and pd.isna(b))
    if isinstance(a, (bool, np.bool_)) or isinstance(b, (bool, np.bool_)):
        return isinstance(a, (bool, np.bool_)) and isinstance(b, (bool, np.bool_)) and bool(a == b)
    try:
        x, y = Decimal(str(a)), Decimal(str(b))
        if x.is_finite() and y.is_finite():
            return x == y
    except (InvalidOperation, ValueError):
        pass
    return str(a) == str(b)


def keep_history(file: str, old: pd.DataFrame | None, new: pd.DataFrame, keys: list[str],
                 log_revisions: bool = True) -> pd.DataFrame:
    """Unisce la nuova versione a quella salvata senza perdere nulla:
    - le righe che la fonte non restituisce più restano (una risposta troncata non cancella lo storico);
    - i valori cambiati vengono aggiornati, e quello precedente va in data/external/revisioni.csv."""
    def norm(x):
        if not {"date", *keys} <= set(x.columns) or "date" not in keys:
            raise ValueError(f"{file}: chiavi mancanti o senza date")
        x = x.assign(date=pd.to_datetime(x["date"], utc=True))
        if x[keys].isna().any().any() or x.duplicated(keys).any():
            raise ValueError(f"{file}: chiavi {keys} mancanti o non univoche")
        return x
    new = norm(new)
    if old is None or old.empty:
        return new
    o, n = norm(old).set_index(keys), new.set_index(keys)
    # Treat a blank/NA as missing, not as a withdrawal. Preserve columns absent
    # from a partial response, too. Explicit withdrawals require a separate
    # source-specific event; inferring one here would destroy the last value.
    for table in (o, n):
        for c in table.select_dtypes(include=["object", "string"]).columns:
            blank = table[c].map(lambda v: isinstance(v, str) and not v.strip())
            table[c] = table[c].mask(blank)
    both = o.index.intersection(n.index)
    common_values = [c for c in o.columns if c in n.columns and c not in NOT_VALUES]
    changed = pd.Series(False, index=both)
    rows = []
    for c in common_values:
        a, b = o.loc[both, c], n.loc[both, c]
        # combine_first also handles a text column returned entirely as NA
        # (which pandas otherwise infers as float64).
        n[c] = n[c].combine_first(o[c].reindex(n.index))
        b = n.loc[both, c]
        # A relative tolerance of 1e-9 hides meaningful small revisions on
        # large series (e.g. tens of thousands of USD on national debt).
        same = pd.Series((_same_value(x, y) for x, y in zip(a, b)), index=both, dtype=bool)
        revised = ~same
        changed |= revised
        if log_revisions:
            for i in np.flatnonzero(revised.to_numpy()):
                k = both[i] if isinstance(both[i], tuple) else (both[i],)
                stamp = pd.Timestamp(k[keys.index("date")])
                rows.append({"file": file, "date": stamp.strftime(ISO) if stamp != stamp.normalize() else stamp.strftime("%Y-%m-%d"),
                             "key": "|".join(str(x) for x, name in zip(k, keys) if name != "date"), "column": c,
                             "old_value": a.iloc[i], "new_value": b.iloc[i]})
    # New fields added to an already-known date have no proven vintage;
    # record first observed non-null values in the revision log as well.
    for c in [c for c in n.columns if c not in o and c not in NOT_VALUES]:
        b = n.loc[both, c]
        known = b.notna()
        changed |= known
        if log_revisions:
            for i in np.flatnonzero(known.to_numpy()):
                k = both[i] if isinstance(both[i], tuple) else (both[i],)
                stamp = pd.Timestamp(k[keys.index("date")])
                rows.append({"file": file, "date": stamp.strftime(ISO) if stamp != stamp.normalize() else stamp.strftime("%Y-%m-%d"),
                             "key": "|".join(str(x) for x, name in zip(k, keys) if name != "date"), "column": c,
                             "old_value": np.nan, "new_value": b.iloc[i]})
    # Keep omitted old columns as well as complete old rows. Do not silently
    # change old availability metadata solely because a partial fetch omitted
    # a value. A genuinely changed row has only been verified at capture.
    for c in o.columns:
        if c not in n:
            n[c] = o[c].reindex(n.index)
        elif c in NOT_VALUES:
            n.loc[both, c] = n.loc[both, c].where(n.loc[both, c].notna(), o.loc[both, c])
    # Re-observing identical values does not justify rewriting the old
    # availability metadata (either earlier or later). Corrections to the
    # release clock require an independently evidenced migration.
    unchanged = both[~changed]
    for c in (set(o.columns) & set(n.columns) & NOT_VALUES):
        n.loc[unchanged, c] = o.loc[unchanged, c].combine_first(n.loc[unchanged, c])
    if changed.any() and not log_revisions:
        raise ValueError(f"{file}: revisione non registrabile; rifiutata")
    # Leave provider-reported release times untouched in the value table; the
    # revision log records detection time, and such sources still need vintages.
    if rows:
        log = pd.DataFrame(rows).assign(detected_at_utc=now_utc().isoformat())
        path = PUBLIC / REVISIONS
        with _LOCK:
            log.to_csv(path, mode="a", header=not path.exists(), index=False)
        print(f"  ~ {file}: {len(rows)} valori rivisti, versione precedente in {REVISIONS}")
    gone = o.index.difference(n.index)
    if len(gone):
        print(f"  ~ {file}: {len(gone)} righe non più restituite dalla fonte, conservate")
    out = pd.concat([n, o.loc[gone]]).reset_index() if len(gone) else n.reset_index()
    return out[[*new.columns, *[c for c in out.columns if c not in new.columns]]]


def write_public(source: str, key: str, df: pd.DataFrame, *, category: str, description: str,
                 known_in_advance: bool = False, keys: list[str] | None = None, log_revisions: bool = True,
                 replace: bool = False) -> dict:
    """Scrive data/external/<source>/<key>.csv e aggiorna il catalogo principale (con stato PIT).
    keys: colonne che identificano la riga (predefinito: date). replace=True solo per i calendari,
    dove un evento spostato deve sparire dalla data vecchia."""
    _check(df, f"{source}/{key}", known_in_advance)
    d = PUBLIC / source
    d.mkdir(parents=True, exist_ok=True)
    if not replace:
        df = keep_history(f"{source}/{key}.csv", read(d / f"{key}.csv"), df, keys or ["date"], log_revisions)
        _check(df, f"{source}/{key}", known_in_advance)
    df = df.sort_values(keys or ["date"]).reset_index(drop=True)
    _fmt(df).to_csv(d / f"{key}.csv", index=False)
    dates = pd.to_datetime(df["date"], utc=True)
    freq = freq_label(dates)
    freq = {"1h": "oraria", "4h": "4 ore", "8h": "8 ore"}.get(freq, freq)
    row = {"source": source, "series": key, "file": f"{source}/{key}.csv", "category": category,
           "description": description, "frequency": freq,
           "first": dates.min().strftime("%Y-%m-%d"), "last": dates.max().strftime("%Y-%m-%d"), "rows": len(df)}
    print(f"  pubblico {source}/{key:40s} {len(df):>8,d} righe  {row['first']} -> {row['last']}")
    return row


def update_public_catalog(rows: list[dict]) -> None:
    """Aggiunge o sostituisce righe del catalogo principale, poi ricalcola regole e stati PIT."""
    if not rows:
        return
    from point_in_time import annotate_catalog
    cat_file = PUBLIC / "catalog.csv"
    new = pd.DataFrame(rows)
    if cat_file.exists():
        old = pd.read_csv(cat_file)
        old = old[~old["file"].isin(new["file"])]
        new = pd.concat([old, new], ignore_index=True)
    new.sort_values(["source", "category", "series"]).to_csv(cat_file, index=False)
    annotate_catalog()
