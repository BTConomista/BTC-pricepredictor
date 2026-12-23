"""Polymarket: probabilità implicite dei mercati su livelli di prezzo di BTC (dati PRIVATI, mai nel repository).

Serie scaricate (Gamma API, parametro series_id), dalla più utile per l'obiettivo "range toccati":
- 10016 btc-monthly-prices       "What price will Bitcoin hit in <mese>?"  tocco di livelli nel mese (↑ / ↓), dal 2024-10
- 10151 bitcoin-hit-price-weekly "What price will Bitcoin hit <settimana>?" tocco nella settimana, dal 2025-07
- 10200 bitcoin-hit-price-daily  "What price will Bitcoin hit on <giorno>?" tocco nel giorno, dal 2025-08
- 45    btc-weeklies             "Bitcoin above ___ on <data>?"             prezzo sopra soglia a data/ora, dal 2020-10
- 10041 btc-weekly-brackets      "Bitcoin price on <data>?"                 fasce di prezzo, dal 2025-02
Esclusi: "Up or Down" (15 minuti / 1 ora) e le soglie orarie (bitcoin-multi-strikes-hourly): troppi e rumorosi.

Uscite in data/private/polymarket/:
- markets.csv        inventario operativo corrente, NON utilizzabile point-in-time
- markets_snapshots.csv  istantanee append-only dei mercati raccolte realmente a ogni giro;
                         date/available_at = acquisizione, start/end = termini del mercato.
                         Non retrodatare volume, stato, esito o altri metadati alla data di apertura.
- prices_12h.csv.gz  storico completo a 12 ore del primo esito (di solito "Yes") = probabilità implicita
- prices_1h.csv.gz   dettaglio orario: l'API lo conserva solo per circa un mese (prima risponde vuoto),
                     quindi lo storico orario esiste solo da quando il download gira ogni giorno
date = etichetta del bucket; available_at = date + durata del bucket (prudente: l'etichetta può essere l'inizio)

Storico prezzi: data-api.polymarket.com/v2/prices-history (tokenId; bucketSeconds=43200 con interval=max per
tutto lo storico; bucketSeconds=3600 a finestre di massimo 15 giorni). Il vecchio endpoint CLOB risponde 410.
Ogni giro riprende dai mercati non ancora completi: va eseguito OGNI GIORNO, altrimenti il dettaglio orario
dei mercati aperti si perde (l'API non lo conserva).

Uso:  python3 download_polymarket.py [--series 10016,10151] [--max-markets N] [--workers 4]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from data_store import append_new, now_utc, private_path, read, write_private  # noqa: E402

GAMMA = "https://gamma-api.polymarket.com/"
HISTORY = "https://data-api.polymarket.com/v2/prices-history"
SERIES = {10016: "hit_mensile", 10151: "hit_settimanale", 10200: "hit_giornaliero",
          45: "sopra_soglia", 10041: "fasce_prezzo"}
WINDOW = pd.Timedelta(days=15)
RIGHTS = "API pubblica Polymarket; uso privato, ripubblicazione non verificata"
S = requests.Session()
S.headers["User-Agent"] = "research-data-client/1.0"


def get(url: str, params: dict) -> object:
    for attempt in range(6):
        try:
            r = S.get(url, params=params, timeout=60)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 + 5 * attempt)
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if attempt == 5:
                raise
            time.sleep(2 + 5 * attempt)
    raise RuntimeError(f"{url}: troppi errori")


def series_events(sid: int) -> list[dict]:
    out, off = [], 0
    while True:
        page = get(GAMMA + "events", {"series_id": sid, "limit": 100, "offset": off,
                                      "order": "startDate", "ascending": "true"})
        if not page:
            break
        out += page
        off += len(page)
        if len(page) < 100:
            break
    return out


NUM = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*([kKmM])?")


def _num(txt: str) -> list[float]:
    vals = []
    for n, suf in NUM.findall(txt or ""):
        v = float(n.replace(",", ""))
        vals.append(v * {"k": 1e3, "m": 1e6}.get((suf or "").lower(), 1))
    return vals


def parse_level(kind: str, title: str, question: str) -> tuple[str, float | None, float | None]:
    """Direzione e livelli (low, high) dal titolo del mercato nel gruppo, es. '↑ 100,000', '47,000', '86,000-88,000'."""
    t = title or question or ""
    nums = [v for v in _num(t) if v >= 100]   # scarta giorni/ore
    if "↑" in t or kind.startswith("hit") and re.search(r"\b(reach|above|high)\b", question or "", re.I):
        return "su", (nums[0] if nums else None), None
    if "↓" in t or kind.startswith("hit") and re.search(r"\b(dip|below|low)\b", question or "", re.I):
        return "giu", None, (nums[0] if nums else None)
    if kind == "fasce_prezzo":
        if t.strip().startswith(("<", "less", "Less", "under", "Under")) or "below" in t.lower():
            return "fascia", None, (nums[0] if nums else None)
        if t.strip().startswith((">", "more", "More", "over", "Over")) or "above" in t.lower():
            return "fascia", (nums[0] if nums else None), None
        if len(nums) >= 2:
            return "fascia", nums[0], nums[1]
    if kind == "sopra_soglia":
        return "sopra", (nums[0] if nums else None), None
    return "altro", (nums[0] if nums else None), (nums[1] if len(nums) > 1 else None)


def markets_of(sid: int) -> pd.DataFrame:
    kind = SERIES[sid]
    rows = []
    for e in series_events(sid):
        for m in e.get("markets") or []:
            if "up or down" in (m.get("question") or "").lower():
                continue
            try:
                toks = json.loads(m.get("clobTokenIds") or "[]")
                outs = json.loads(m.get("outcomes") or "[]")
                prices = json.loads(m.get("outcomePrices") or "[]")
            except (TypeError, ValueError):
                continue
            if not toks:
                continue
            direction, lo, hi = parse_level(kind, m.get("groupItemTitle"), m.get("question"))
            closed = bool(m.get("closed"))
            rows.append({
                "market_id": str(m["id"]), "series": kind, "series_id": sid, "event_slug": e.get("slug"),
                "event_title": e.get("title"), "question": m.get("question"), "group_title": m.get("groupItemTitle"),
                "direction": direction, "level_low": lo, "level_high": hi,
                "start": m.get("startDate") or e.get("startDate"), "end": m.get("endDate") or e.get("endDate"),
                "closed_time": m.get("closedTime"), "closed": closed,
                "outcome_0": outs[0] if outs else None,
                "resolved_0": float(prices[0]) if closed and prices else None,
                "volume": pd.to_numeric(m.get("volume"), errors="coerce"),
                "token_0": toks[0],
            })
    df = pd.DataFrame(rows)
    for c in ("start", "end", "closed_time"):
        if c in df:
            df[c] = pd.to_datetime(df[c], utc=True, errors="coerce", format="mixed")
    return df


HOURLY_KEPT = pd.Timedelta(days=30)   # l'API restituisce il dettaglio orario solo per l'ultimo mese circa


def history_12h(token: str) -> list[tuple[int, float]]:
    js = get(HISTORY, {"tokenId": token, "interval": "max", "bucketSeconds": 43200})
    return [(p["timestamp"], p["price"]) for p in (js.get("data") or [])]


def history_1h(token: str, start: pd.Timestamp, end: pd.Timestamp) -> list[tuple[int, float]]:
    pts, t = [], start
    while t < end:
        t2 = min(t + WINDOW, end)
        js = get(HISTORY, {"tokenId": token, "bucketSeconds": 3600,
                           "start": int(t.timestamp()), "end": int(t2.timestamp())})
        pts += [(p["timestamp"], p["price"]) for p in (js.get("data") or [])]
        t = t2
    return pts


def _store(rel: str, rows: list, old: pd.DataFrame | None, bucket: pd.Timedelta, now: pd.Timestamp, label: str) -> None:
    px = pd.DataFrame(rows, columns=["market_id", "ts", "price"])
    px["date"] = pd.to_datetime(px["ts"], unit="s", utc=True)
    px["available_at"] = px["date"] + bucket
    px = px[px["available_at"] <= now][["date", "available_at", "market_id", "price"]]
    if old is not None and len(old):
        old["market_id"] = old["market_id"].astype(str)
    else:
        old = None
    out, n = append_new(old, px, keys=["market_id", "date"])
    if out.empty:
        print(f"  {rel}: nessun punto")
        return
    write_private(rel, out, source="polymarket", category="derivati_crypto", compress=True,
                  description=f"Polymarket: prezzo {label} (probabilità implicita del primo esito) dei mercati BTC su "
                              "livelli di prezzo: tocco nel mese/settimana/giorno, sopra soglia, fasce",
                  rights=RIGHTS, availability_rule="fine del bucket (date + durata)")
    print(f"    +{n:,} punti")


def capture_market_snapshots(fresh: pd.DataFrame, now: pd.Timestamp) -> pd.DataFrame:
    """Timestamp del riscontro effettivo (non della creazione o chiusura del mercato).
    Conserva anche le modifiche a domanda, termini, esito e volume, senza affermare di
    conoscere a posteriori le versioni storiche. Una riga per mercato per acquisizione."""
    stamp = pd.Timestamp(now).ceil("s")
    out = fresh.copy()
    out["date"] = stamp
    out["available_at"] = stamp
    return out


def save_market_metadata(meta: pd.DataFrame, fresh_ids: set[str], old_meta: pd.DataFrame | None,
                         captured: pd.Timestamp) -> None:
    # Inventario storico preesistente: mantieni ciò che non abbiamo osservato oggi
    # (anche data/available_at originali, NON PIT), senza trasformarlo in nuovi vintage.
    rel = "polymarket/markets.csv"
    legacy = private_path(rel)
    backup = private_path("polymarket/markets_legacy_unverified.csv")
    if legacy.exists() and not backup.exists():
        # Non distruggere le precedenti rilevazioni grezze: conservare byte per
        # byte la versione non verificata prima di migrare l'inventario.
        shutil.copyfile(legacy, backup)
    fresh = capture_market_snapshots(meta[meta["market_id"].astype(str).isin(fresh_ids)], captured)
    if old_meta is not None:
        unchanged = old_meta[~old_meta["market_id"].astype(str).isin(fresh_ids)].copy()
        latest = pd.concat([unchanged, fresh], ignore_index=True)
    else:
        latest = fresh
    if not latest.empty:
        write_private(rel, latest, source="polymarket", category="derivati_crypto",
                      description="Polymarket: inventario operativo corrente (non point-in-time)",
                      rights=RIGHTS, availability_rule="inventario operativo; vintage storici non verificati",
                      pit_status="rischio_hindsight")
    if fresh.empty:
        return
    snapshots_rel = "polymarket/markets_snapshots.csv"
    old = read(private_path(snapshots_rel))
    fresh["market_id"] = fresh["market_id"].astype(str)
    if old is not None:
        old["market_id"] = old["market_id"].astype(str)
    out, _ = append_new(old, fresh, keys=["market_id", "available_at"])
    write_private(snapshots_rel, out, source="polymarket", category="derivati_crypto",
                  description="Polymarket: osservazioni dei metadati a ogni acquisizione; filtrare per mercato",
                  rights=RIGHTS, availability_rule="acquisizione effettiva; nessuna retrodatazione",
                  pit_status="ok")

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", default=",".join(map(str, SERIES)))
    ap.add_argument("--max-markets", type=int, default=0, help="limite per giro (0 = tutti)")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    now = now_utc()
    meta_rel, rel12, rel1 = "polymarket/markets.csv", "polymarket/prices_12h.csv.gz", "polymarket/prices_1h.csv.gz"
    old_meta = read(private_path(meta_rel))
    old12, old1 = read(private_path(rel12)), read(private_path(rel1))
    done = set(old_meta.loc[old_meta["history_complete"].astype(str).str.strip().str.lower().eq("true"), "market_id"].astype(str)) if old_meta is not None else set()
    last1 = old1.groupby(old1["market_id"].astype(str))["date"].max() if old1 is not None and len(old1) else pd.Series(dtype=object)

    metas = []
    for sid in map(int, args.series.split(",")):
        m = markets_of(sid)
        print(f"{SERIES[sid]}: {len(m)} mercati")
        metas.append(m)
    meta = pd.concat(metas, ignore_index=True).drop_duplicates("market_id")
    fresh_ids = set(meta["market_id"].astype(str))
    if old_meta is not None:   # i mercati di serie non richieste in questo giro restano nell'elenco
        keep = old_meta[~old_meta["market_id"].astype(str).isin(meta["market_id"])].copy()
        keep["market_id"] = keep["market_id"].astype(str)
        meta = pd.concat([meta, keep.drop(columns=["date", "available_at", "history_complete"], errors="ignore")],
                         ignore_index=True)
    todo = meta[~meta["market_id"].isin(done) & meta["start"].notna() & meta["series_id"].isin(map(int, args.series.split(",")))]
    if args.max_markets:
        todo = todo.head(args.max_markets)
    print(f"da scaricare: {len(todo)} mercati (già completi: {len(done)})")

    def job(r) -> tuple[str, list, list, bool]:
        stop = now if pd.isna(r.end) else min(now, r.end + pd.Timedelta(days=1))
        if pd.notna(r.closed_time):
            stop = min(stop, r.closed_time + pd.Timedelta(hours=2))
        start1 = max(r.start.floor("h"), now - HOURLY_KEPT)
        if r.market_id in last1.index:
            start1 = max(start1, last1[r.market_id] - pd.Timedelta(hours=2))
        try:
            p12 = history_12h(r.token_0)
            p1 = history_1h(r.token_0, start1, stop) if start1 < stop else []
        except Exception as e:   # un mercato fallito non ferma gli altri: si riprende al giro dopo
            print(f"  ! {r.market_id}: {e}")
            return r.market_id, [], [], False
        complete = bool(r.closed) and pd.notna(r.closed_time) and now >= r.closed_time + pd.Timedelta(hours=12)
        return r.market_id, p12, p1, complete

    rows12, rows1, complete_ids, t0 = [], [], set(), time.time()
    with ThreadPoolExecutor(args.workers) as ex:
        for i, (mid, p12, p1, complete) in enumerate(ex.map(job, todo.itertuples(index=False)), 1):
            rows12 += [(mid, ts, p) for ts, p in p12]
            rows1 += [(mid, ts, p) for ts, p in p1]
            if complete:
                complete_ids.add(mid)
            if i % 500 == 0:
                print(f"  {i}/{len(todo)} mercati, {len(rows12):,} punti 12h, {len(rows1):,} punti 1h, {time.time() - t0:.0f}s")

    _store(rel12, rows12, old12, pd.Timedelta(hours=12), now, "a 12 ore")
    _store(rel1, rows1, old1, pd.Timedelta(hours=1), now, "orario (solo ultimo mese per giro)")
    meta["history_complete"] = meta["market_id"].isin(done | complete_ids)
    # Il timestamp è dopo le richieste API e il calcolo di history_complete.
    save_market_metadata(meta, fresh_ids, old_meta, now_utc())



if __name__ == "__main__":
    main()
