"""Esperimento 3: sorprese macro. Archivio prospettico delle aspettative ed event study.

Un'aspettativa entra solo se catturata PRIMA dell'uscita: mai consenso ricostruito, mai il dato precedente al
suo posto. Sorpresa = prima pubblicazione - ultima aspettativa archiviata dello stesso tipo, divisa per la
deviazione standard delle sole sorprese precedenti comparabili. Reazione (−5/+30/+60 minuti) e previsione
(24 ore dal primo prezzo dopo la disponibilità verificata) sono due studi separati. Serve un prezzo al minuto con diritti
verificati: oggi non c'è, quindi il codice è provato solo su dati inventati.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

TIPI = ("survey", "futures_impliciti", "previsione_ufficiale", "nowcast_modello")     # non sono intercambiabili
CAMPI = ("id", "evento", "periodo", "periodo_fine", "tipo", "valore", "unita", "fonte", "url", "diritti", "vintage_fonte",
         "catturato_at_utc", "evento_at_utc", "evento_verificato")
CAMPI_USCITA = ("id", "evento", "periodo", "valore", "unita", "fonte", "url", "uscita_at_utc", "catturato_at_utc")
MIN_PRECEDENTI = 8


def _utc(x) -> pd.Timestamp:
    t = pd.Timestamp(x)
    if t.tzinfo is None:
        raise ValueError(f"Istante senza fuso: {x}")
    return t.tz_convert("UTC")


def valida_aspettativa(r: dict) -> dict:
    if set(CAMPI) - set(r):
        raise ValueError(f"Campi mancanti: {sorted(set(CAMPI) - set(r))}")
    if r["tipo"] not in TIPI:
        raise ValueError(f"Tipo sconosciuto: {r['tipo']}")
    if not np.isfinite(float(r["valore"])) or not r["diritti"] or not r["url"]:
        raise ValueError("Valore, fonte e diritti sono obbligatori")
    preso = _utc(r["catturato_at_utc"])
    if r["evento_verificato"]:
        if preso >= _utc(r["evento_at_utc"]):
            raise ValueError("Catturata dopo l'uscita: non è un'aspettativa")
    elif preso >= _utc(r["periodo_fine"]):
        # Ora di uscita non verificata: è certamente ex ante solo se il periodo misurato non è ancora finito.
        raise ValueError("Ora di uscita non verificata e periodo già chiuso: non dimostrabile ex ante")
    return r


def leggi(f: Path) -> list[dict]:
    return [json.loads(x) for x in Path(f).read_text().splitlines() if x.strip()] if Path(f).exists() else []


def aggiungi(f: Path, r: dict, campi=CAMPI) -> None:
    """Solo in coda: un id già presente è un errore, non un aggiornamento."""
    if campi is CAMPI:
        valida_aspettativa(r)
    elif set(campi) - set(r):
        raise ValueError(f"Campi mancanti: {sorted(set(campi) - set(r))}")
    if any(x["id"] == r["id"] for x in leggi(f)):
        raise ValueError(f"Già archiviato: {r['id']}")
    Path(f).parent.mkdir(parents=True, exist_ok=True)
    with Path(f).open("a", encoding="utf-8") as h:
        h.write(json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n")


def sorprese(aspettative: list[dict], uscite: list[dict], minimo: int = MIN_PRECEDENTI) -> pd.DataFrame:
    """Prima pubblicazione meno ultima aspettativa precedente, per tipo. z solo con almeno `minimo` precedenti."""
    prime = {}
    for u in sorted(uscite, key=lambda u: _utc(u["uscita_at_utc"])):
        # Different units and release definitions are different series.
        key = (u["evento"], u["periodo"], u["unita"], u.get("fonte", ""))
        prime.setdefault(key, u)
    righe = []
    for (ev, per, unita, fonte), u in prime.items():
        t = _utc(u["uscita_at_utc"])
        if not u.get("catturato_at_utc"):
            continue  # no evidenced availability
        disponibile = max(t, _utc(u["catturato_at_utc"]))
        for tipo in TIPI:
            c = [a for a in aspettative if (a["evento"], a["periodo"], a["tipo"], a["unita"]) ==
                 (ev, per, tipo, unita) and _utc(a["catturato_at_utc"]) < t]
            if c:
                a = max(c, key=lambda a: _utc(a["catturato_at_utc"]))
                righe.append({"evento": ev, "periodo": per, "tipo": tipo, "unita": unita, "fonte_uscita": fonte,
                              "fonte_attesa": a.get("fonte", ""), "t": t, "available_at": disponibile,
                              "atteso": float(a["valore"]), "uscito": float(u["valore"]),
                              "sorpresa": float(u["valore"]) - float(a["valore"])})
    cols = ["evento", "periodo", "tipo", "unita", "fonte_uscita", "fonte_attesa", "t", "available_at",
            "atteso", "uscito", "sorpresa"]
    d = pd.DataFrame(righe, columns=cols).sort_values("available_at", ignore_index=True)
    d["z"] = np.nan
    for _, g in d.groupby(["evento", "tipo", "unita", "fonte_uscita", "fonte_attesa"]):
        for i, r in g.iterrows():
            past = g.loc[g["available_at"] < r["available_at"], "sorpresa"]
            if len(past) >= minimo and (sd := past.std()) > 0:
                d.loc[i, "z"] = r["sorpresa"] / sd
    return d


def _rend(p: pd.Series, da: pd.Timestamp, a: pd.Timestamp) -> float:
    """Rendimento tra due minuti esatti; NaN se manca un minuto della finestra (nessun riporto)."""
    w = p.reindex(pd.date_range(da, a, freq="min"))
    return np.log(w.iloc[-1] / w.iloc[0]) if w.notna().all() else np.nan


def event_study(minuti: pd.Series, eventi: pd.DatetimeIndex, prima: int = 5, dopo=(30, 60), giorni: int = 56) -> pd.DataFrame:
    """Descrittivo: ampiezza della reazione contro finestre senza eventi alla stessa ora e nello stesso giorno della settimana."""
    m, out = pd.Timedelta(minutes=1), []
    vietati = pd.DatetimeIndex(eventi)
    for t in eventi:
        for k in dopo:
            r = _rend(minuti, t - prima * m, t + k * m)
            c = [t + pd.Timedelta(days=7 * j) for j in range(-(giorni // 7), giorni // 7 + 1) if j]
            c = [x for x in c if (abs(vietati - x) > pd.Timedelta(hours=3)).all()]
            q = np.array([_rend(minuti, x - prima * m, x + k * m) for x in c])
            q = q[np.isfinite(q)]
            out.append({"t": t, "minuti_dopo": k, "rend": r, "controlli": len(q), "abs_controllo": np.abs(q).mean() if len(q) else np.nan,
                        "rango": (np.abs(q) < abs(r)).mean() if len(q) and np.isfinite(r) else np.nan})
    return pd.DataFrame(out)


def dopo_evento(minuti: pd.Series, s: pd.DataFrame, ore: int = 24) -> pd.DataFrame:
    """Predittivo: dal primo prezzo osservato DOPO l'uscita (entro 5 minuti) a `ore` ore più tardi."""
    out = []
    for r in s.itertuples():
        if not hasattr(r, "available_at") or pd.isna(r.available_at):
            continue
        a = max(_utc(r.t), _utc(r.available_at))
        w = minuti[(minuti.index > a) & (minuti.index <= a + pd.Timedelta(minutes=5))].dropna()
        fine = w.index[0] + pd.Timedelta(hours=ore) if len(w) else None
        ok = fine is not None and fine in minuti.index and np.isfinite(minuti.loc[fine])
        out.append({"t": r.t, "available_at": a, "z": r.z, "ingresso_at": w.index[0] if len(w) else pd.NaT, "rend": np.log(minuti.loc[fine] / w.iloc[0]) if ok else np.nan})
    return pd.DataFrame(out)
