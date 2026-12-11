"""Scarica da ALFRED le versioni storiche (vintage) delle serie macro USA principali:
CPI, CPI core, payrolls, disoccupazione, M2, PCE, PCE core, PIL reale, jobless claims,
produzione industriale, vendite al dettaglio.

Per ogni osservazione si salvano tre informazioni:
- `date`: il periodo di riferimento (inizio del mese o del trimestre; per i claims, la
  settimana che termina il sabato indicato);
- `available_at`: data della versione (da ALFRED) + ora del comunicato ASSEGNATA per serie
  (ALFRED_RELEASE_TIME in point_in_time.py), convertita in UTC;
- `release_time_verified`: sempre False. La data viene da ALFRED, l'ora no: è l'orario
  abituale del comunicato, non verificato uscita per uscita (conta nei test intraday);
- `value`: il valore come pubblicato in quel momento.

Si salva una riga solo quando il valore cambia (prima pubblicazione o revisione), come
il formato "realtime period" di ALFRED. Il valore noto all'istante t per il periodo d è
l'ultima riga di (d) con available_at <= t: vedi point_in_time.as_known_at().

Output:
- data/external/alfred/<ID>_vintages.csv     tutte le versioni (stato pit: "vintage");
- data/external/alfred/<ID>_first_release.csv solo la prima pubblicazione di ogni mese
  (stato pit: "ok", utilizzabile con load_pit() e asof()).

Nessuna chiave API: si usa l'export CSV pubblico di ALFRED.
Uso:  python scripts/download_alfred.py [CPIAUCSL,PAYEMS,...]
"""

from __future__ import annotations

import io
import re
import time

import pandas as pd
import requests

from download_external import ROOT, store, CATALOG
from point_in_time import ALFRED_RELEASE_TIME, annotate_catalog

UA = {"User-Agent": requests.utils.default_user_agent()}
FROM_VINTAGE = "2004-01-01"   # versioni pubblicate da qui in poi (bastano per decisioni dal 2010)
FROM_OBS = "1995-01-01"       # periodi di riferimento: servono anni prima per le variazioni annue
SERIES = {  # ora del comunicato: ALFRED_RELEASE_TIME (assegnata, non verificata)
    "CPIAUCSL": "CPI, indice dei prezzi al consumo (destagionalizzato)",
    "CPILFESL": "CPI core, esclusi alimentari ed energia (destagionalizzato)",
    "PAYEMS": "Occupati non agricoli (payrolls, migliaia)",
    "UNRATE": "Tasso di disoccupazione USA (%)",
    "M2SL": "M2 USA (miliardi di USD, destagionalizzato)",
    "PCEPI": "Deflatore dei consumi PCE (indice)",
    "PCEPILFE": "Deflatore PCE core, esclusi alimentari ed energia (indice)",
    "GDPC1": "PIL reale USA (miliardi di USD 2017, trimestrale, tasso annualizzato)",
    "ICSA": "Richieste iniziali di sussidi di disoccupazione (settimanali, destagionalizzate)",
    "INDPRO": "Produzione industriale USA (indice)",
    "RSAFS": "Vendite al dettaglio e ristorazione USA (milioni di USD)",
}


def get(url: str, params: dict | None = None) -> requests.Response:
    for attempt in range(5):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=120)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(5 * 2 ** attempt)
    raise RuntimeError(url)


def vintage_dates(sid: str) -> list[str]:
    html = get("https://alfred.stlouisfed.org/series/downloaddata", {"seid": sid}).text
    dates = sorted(set(re.findall(r'<option value="(\d{4}-\d{2}-\d{2})"', html)))
    return [d for d in dates if d >= FROM_VINTAGE]


def fetch(sid: str, vintages: list[str], batch: int = 12) -> pd.DataFrame:
    """Tabella larga: una colonna per versione. ALFRED restituisce al massimo 12 versioni per richiesta."""
    parts = []
    for i in range(0, len(vintages), batch):
        vs = vintages[i:i + batch]
        r = get("https://alfred.stlouisfed.org/graph/alfredgraph.csv",
                {"id": ",".join([sid] * len(vs)), "vintage_date": ",".join(vs), "cosd": FROM_OBS})
        w = pd.read_csv(io.StringIO(r.text), na_values=["."])
        if w.shape[1] - 1 != len(vs):
            raise RuntimeError(f"{sid}: chieste {len(vs)} versioni, ricevute {w.shape[1] - 1}")
        parts.append(w.set_index("observation_date"))
        time.sleep(1)
    wide = pd.concat(parts, axis=1)
    wide = wide.loc[:, ~wide.columns.duplicated()]
    wide.index = pd.to_datetime(wide.index)
    return wide


def to_long(wide: pd.DataFrame, sid: str, hhmm: str) -> pd.DataFrame:
    """Da una colonna per versione a una riga per (periodo, versione) quando il valore cambia."""
    cols = sorted(wide.columns, key=lambda c: c.rsplit("_", 1)[1])
    long = wide[cols].stack().dropna().rename("value").reset_index()
    long.columns = ["date", "vintage", "value"]
    long["vintage"] = pd.to_datetime(long["vintage"].str.rsplit("_", n=1).str[1], format="%Y%m%d")
    long = long[long["date"] >= pd.Timestamp(FROM_OBS)]
    long = long.sort_values(["date", "vintage"])
    changed = long.groupby("date")["value"].diff().fillna(1) != 0
    long = long[changed].copy()
    h, m = map(int, hhmm.split(":"))
    long["available_at"] = ((long["vintage"] + pd.Timedelta(hours=h, minutes=m))
                            .dt.tz_localize("America/New_York").dt.tz_convert("UTC"))
    long["date"] = long["date"].dt.tz_localize("UTC")
    # un periodo già presente nella prima versione disponibile su ALFRED era uscito prima, in un
    # momento ignoto (es. jobless claims: versioni solo dal 28/05/2009): nessuna "prima uscita"
    first_vintage = long["vintage"].min()
    long["first_release"] = ~long.duplicated("date") & (long["vintage"] > first_vintage)
    long["release_time_verified"] = False   # data da ALFRED, ora assegnata per serie
    return long[["date", "value", "available_at", "release_time_verified", "first_release", "vintage"]]


def main(only: list[str] | None = None) -> None:
    for sid, desc in SERIES.items():
        if only and sid not in only:
            continue
        hhmm = ALFRED_RELEASE_TIME[sid]
        vs = vintage_dates(sid)
        print(f"{sid}: {len(vs)} versioni dal {vs[0]} al {vs[-1]}")
        long = to_long(fetch(sid, vs), sid, hhmm)
        # le osservazioni già presenti nella prima versione scaricata restano nella tabella delle
        # versioni (note almeno da quella data, prudente) ma non hanno una "prima uscita"
        store("alfred", f"{sid}_vintages", long.drop(columns="first_release"), "vintage",
              f"{desc}: tutte le versioni pubblicate (ALFRED)")
        first = long[long["first_release"]].drop(columns="first_release")
        store("alfred", f"{sid}_first_release", first, "vintage",
              f"{desc}: prima pubblicazione di ogni periodo (ALFRED)")
    cat_file = ROOT / "catalog.csv"
    new = pd.DataFrame(CATALOG)
    old = pd.read_csv(cat_file)
    old = old[~old["file"].isin(new["file"])]
    pd.concat([old, new]).sort_values(["source", "category", "series"]).to_csv(cat_file, index=False)
    annotate_catalog()


if __name__ == "__main__":
    import sys
    main(sys.argv[1].split(",") if len(sys.argv) > 1 else None)
