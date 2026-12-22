"""Controllo di aggiornamento: per ogni file di dati, l'ultimo periodo presente contro quello che la fonte
dovrebbe aver già pubblicato adesso.

Copre: registro di copertura più recente (reports/data-publications/*-coverage.csv: data/btc, data/external,
timeframes), catalogo principale (anche le fonti nuove non ancora nel registro) e catalogo privato
(data/private/catalog.csv, se presente: i dati privati non sono nel repository, qui ne finiscono solo i metadati).

Per ogni file:
- passo = distanza mediana tra le ultime date (giorni lavorativi se il file non ha mai sabato e domenica);
- ritardo tipico = mediana di (available_at - date) sulle ultime righe (se manca available_at: un passo);
- prossima uscita attesa = ultima data + passo + ritardo tipico;
- in ritardo se adesso supera la prossima uscita attesa di più della tolleranza (1 giorno, o un quarto del passo
  se più lungo: il giro quotidiano gira una volta al giorno).
I file in ritardo sono classificati per motivo: sospesi dalla policy del repository (Yahoo, FRED/ALFRED, diritti
non verificati: dal registro di copertura), derivati da ingressi sospesi, probabilmente cessati (ultimo dato
oltre un anno fa), oppure da aggiornare (nessun motivo noto: vanno sistemati).

Uscite: reports/data-freshness/<data>.md e <data>.csv. Codice di uscita 0 anche con file in ritardo
(è un controllo descrittivo); --strict esce con 1 se ci sono file "da aggiornare".

Uso:  python3 check_freshness.py [--now 2026-12-15T18:00:00Z] [--strict]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import data_store as ds  # noqa: E402  (PRIVATE letto a ogni chiamata: BTC_PRIVATE_DIR o cartella di test)
from data_store import PRIVATE_PREFIX, PUBLIC, now_utc  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "reports" / "data-freshness"
POLICY = {
    "paused_collection_yahoo": "sospeso dalla policy: download automatico Yahoo non autorizzato",
    "paused_fred_alfred": "sospeso dalla policy: export FRED/ALFRED non usati (condizioni FRED)",
    "not_acquired_or_published_rights": "sospeso dalla policy: diritti di acquisizione/ripubblicazione non verificati",
    "rights_not_verified": "sospeso dalla policy: diritti di riuso non verificati",
    "legacy_not_updated_primary_available_separately": "legacy FRED non aggiornato: fonte primaria scaricata a parte",
    "derived_blocked_input": "derivato da un ingresso sospeso",
    "derived_not_regenerated": "derivato non rigenerato",
}
CALENDARS = ("eventi/fomc_meetings.csv", "eventi/calendario_btc.csv", "eventi/bea_release_times.csv")
# vincoli noti per fonte, oltre al registro di copertura (vedi reports/data-publications e sentiment/README.md)
SOURCE_NOTES = {
    "ecb": "in attesa di verifica di formato e metadati (policy BCE/Bundesbank)",
    "bundesbank": "in attesa di verifica di formato e metadati (policy BCE/Bundesbank)",
    "mcap": "usa prezzi Yahoo, sospesi dalla policy",
    "blockchain_com": "fonte ferma al 9/12/2026 (verifica 22/12/2026)",
    "ercot": "fonte storica annuale aggiornata a intervalli di alcuni giorni; il report giornaliero ERCOT non è integrato",
}

FILE_NOTES = {
    "data/external/altri/lightning_network.csv": "mempool.space non restituisce dati recenti: vuoti gli ultimi 3 mesi (verifica 22/12/2026)",
    "data/external/placebo/sunspots_daily.csv": "fonte pubblicata una volta al mese: già all'ultimo dato (verifica 22/12/2026)",
    "data/btc/blockchaincom_btc_priceavg_1d.csv": "fonte ferma al 9/12/2026 (verifica 22/12/2026)",
    "data/btc/quality/anomalies_1d.csv": "elenco di anomalie delle candele BTC, sospese dalla policy",
}


def latest_coverage() -> pd.DataFrame:
    files = sorted((REPO / "reports" / "data-publications").glob("*-coverage.csv"))
    if not files:
        return pd.DataFrame(columns=["path", "source", "status"])
    cov = pd.read_csv(files[-1])
    cov["registro"] = files[-1].name
    return cov


def universe() -> pd.DataFrame:
    """Tutti i file da controllare: percorso, gruppo (pubblico/privato), fonte, stato nel registro."""
    cov = latest_coverage()
    rows = [{"path": r.path, "gruppo": "pubblico", "source": r.source, "policy_status": r.status}
            for r in cov.itertuples()]
    seen = set(cov["path"])
    cat = pd.read_csv(PUBLIC / "catalog.csv")
    for r in cat.itertuples():
        p = f"data/external/{r.file}"
        if p not in seen:
            rows.append({"path": p, "gruppo": "pubblico", "source": r.source, "policy_status": "nuovo_non_nel_registro"})
            seen.add(p)
    if ds.PRIVATE_CATALOG.exists():
        for r in pd.read_csv(ds.PRIVATE_CATALOG).itertuples():
            rows.append({"path": r.file, "gruppo": "privato", "source": r.source, "policy_status": "privato"})
    return pd.DataFrame(rows)


def resolve(path: str) -> Path:
    if path.startswith(PRIVATE_PREFIX):
        return ds.PRIVATE / path.removeprefix(PRIVATE_PREFIX)
    return REPO / path


def read_dates(path: Path) -> tuple[pd.Series, pd.Series | None]:
    head = pd.read_csv(path, nrows=0).columns.tolist()
    dcol = next((c for c in ("date", "open_time", "Date", "observation_date") if c in head), head[0])
    cols = [dcol] + (["available_at"] if "available_at" in head else [])
    d = pd.read_csv(path, usecols=cols)
    date = pd.to_datetime(d[dcol], utc=True, errors="coerce", format="mixed")
    avail = pd.to_datetime(d["available_at"], utc=True, errors="coerce", format="mixed") if "available_at" in d else None
    ok = date.notna()
    return date[ok], (avail[ok] if avail is not None else None)


def assess(path: str, now: pd.Timestamp) -> dict:
    f = resolve(path)
    if not f.exists():
        return {"stato": "file mancante"}
    try:
        date, avail = read_dates(f)
    except Exception as e:   # file con formato diverso (es. vintage): segnalato, non interpretato
        return {"stato": "non leggibile", "nota": str(e)[:80]}
    if date.empty:
        return {"stato": "vuoto"}
    last = date.max()
    u = pd.Series(np.sort(date.unique()))[-120:]
    business = len(u) > 5 and not (pd.DatetimeIndex(u).dayofweek >= 5).any()
    step = pd.Series(u).diff().median() if len(u) > 2 else pd.Timedelta(days=1)
    if pd.isna(step) or step <= pd.Timedelta(0):
        step = pd.Timedelta(days=1)
    if avail is not None and avail.notna().any():
        tail = (avail - date)[date >= date.max() - 60 * step]
        lag = tail.median() if tail.notna().any() else step
    else:
        lag = step   # candele senza available_at: disponibili alla chiusura
    lag = max(lag, pd.Timedelta(0))
    if business and step <= pd.Timedelta(days=1):
        nxt = last + pd.offsets.BDay(1)
    elif step >= pd.Timedelta(days=27):   # mensile o più lungo: passo di calendario
        months = max(1, round(step / pd.Timedelta(days=30.44)))
        nxt = last + pd.DateOffset(months=months)
    else:
        nxt = last + step
    expected = nxt + lag
    tol = max(pd.Timedelta(days=1), step / 4)
    late = now - expected
    out = {"ultima_data": last.strftime("%Y-%m-%d %H:%M"), "passo": _fmt_td(step), "ritardo_tipico": _fmt_td(lag),
           "prossima_attesa": expected.strftime("%Y-%m-%d %H:%M"),
           "giorni_oltre_attesa": round(late / pd.Timedelta(days=1), 1)}
    if path.endswith(CALENDARS):
        out["stato"] = "calendario futuro" if last > now + pd.Timedelta(days=90) else "calendario da estendere"
    elif late <= tol:
        out["stato"] = "aggiornato"
    else:
        out["stato"] = "in ritardo"
    return out


def _fmt_td(td: pd.Timedelta) -> str:
    h = td / pd.Timedelta(hours=1)
    return f"{h:.0f}h" if h < 48 else f"{h / 24:.0f}g"


def reason(r: pd.Series, now: pd.Timestamp) -> str:
    if r["stato"] != "in ritardo":
        return ""
    if r["policy_status"] in POLICY:
        return POLICY[r["policy_status"]]
    if r["path"] in FILE_NOTES:
        return FILE_NOTES[r["path"]]
    src = str(r["path"]).removeprefix(PRIVATE_PREFIX).removeprefix("data/external/").split("/")[0]
    if src in SOURCE_NOTES:
        return SOURCE_NOTES[src]
    if pd.to_datetime(r["ultima_data"], utc=True) < now - pd.Timedelta(days=365):
        return "probabilmente cessata o spostata: ultimo dato oltre un anno fa"
    return "da aggiornare"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", default=None)
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    now = pd.Timestamp(a.now) if a.now else now_utc()
    now = now.tz_localize("UTC") if now.tzinfo is None else now.tz_convert("UTC")
    u = universe()
    res = pd.DataFrame([assess(p, now) for p in u["path"]])
    t = pd.concat([u.reset_index(drop=True), res], axis=1)
    t["motivo"] = t.apply(reason, axis=1, now=now)
    # i derivati si rigenerano a ogni giro: se sono indietro, la causa è l'ingresso
    late = set(t.loc[t["stato"] == "in ritardo", "path"])
    base = t["path"].str.replace("/timeframes/", "/", regex=False).str.replace(r"_(1h|4h|1d|1w|1M)\.csv$", ".csv", regex=True)
    derived = t["path"].str.contains("/timeframes/") & base.isin(late) & (t["policy_status"] == "derived_not_regenerated")
    t.loc[derived & (t["stato"] == "in ritardo"), "motivo"] = "derivato da un ingresso fermo"
    OUT.mkdir(parents=True, exist_ok=True)
    day = now.strftime("%Y-%m-%d")
    cols = ["path", "gruppo", "source", "policy_status", "stato", "motivo", "ultima_data", "passo", "ritardo_tipico",
            "prossima_attesa", "giorni_oltre_attesa", "nota"]
    t = t.reindex(columns=cols).sort_values(["stato", "motivo", "path"])
    t.to_csv(OUT / f"{day}.csv", index=False)

    lines = [f"# Controllo di aggiornamento dei dati, {day}", "",
             f"Eseguito il {now:%Y-%m-%d %H:%M} UTC con `scripts/check_freshness.py`. "
             "Un file è in ritardo se la prossima uscita attesa (ultima data + passo + ritardo tipico di pubblicazione) "
             "è passata da più della tolleranza (1 giorno, o un quarto del passo).", ""]
    for g in ("pubblico", "privato"):
        s = t[t["gruppo"] == g]
        if s.empty:
            continue
        lines.append(f"## File pubblici ({len(s)})" if g == "pubblico" else f"## Dati privati, solo metadati ({len(s)})")
        for stato, n in s["stato"].value_counts().items():
            lines.append(f"- {stato}: {n}")
        late = s[s["stato"] == "in ritardo"]
        for mot, grp in late.groupby("motivo"):
            lines.append(f"- in ritardo, {mot}: {len(grp)}")
        lines.append("")
    todo = t[(t["stato"] == "in ritardo") & (t["motivo"] == "da aggiornare")]
    lines.append(f"## Da aggiornare senza un motivo di policy ({len(todo)})")
    for r in todo.sort_values("giorni_oltre_attesa", ascending=False).itertuples():
        lines.append(f"- `{r.path}`: ultima data {r.ultima_data}, uscita attesa {r.prossima_attesa} "
                     f"(+{r.giorni_oltre_attesa} giorni)")
    gone = t[(t["stato"] == "in ritardo") & t["motivo"].str.startswith("probabilmente")]
    if len(gone):
        lines += ["", f"## Probabilmente cessate o spostate ({len(gone)})"]
        lines += [f"- `{r.path}`: ultima data {r.ultima_data}" for r in gone.itertuples()]
    other = t[t["stato"].isin(["file mancante", "non leggibile", "vuoto", "calendario da estendere"])]
    if len(other):
        lines += ["", f"## Altri problemi ({len(other)})"]
        lines += [f"- `{r.path}`: {r.stato}" for r in other.itertuples()]
    lines += ["", "Elenco completo con stato, motivo e date: il CSV con lo stesso nome."]
    (OUT / f"{day}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:40]))
    if a.strict and len(todo):
        sys.exit(1)


if __name__ == "__main__":
    main()
