"""Specifica v3.1: segnale di forza. Se la chiusura supera di oltre 2 deviazioni standard la media a 50 giorni, dice «su» a 7, 14 e 30 giorni. Altrimenti tace.

Candidato scelto DOPO i risultati di V3, tra 141 condizioni: serve proprio per questo una prova su dati futuri. Un file per giorno, anche quando tace.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import condizioni as K  # noqa: E402
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import forecast_integrity as FI  # noqa: E402

import prospettico as P  # noqa: E402  (v2: salva)

VERSIONE = "v3.1"
CARTELLA = K.BASE / "prospettico" / "v3.1"
SPEC = CARTELLA / "specifica_v3.1.json"
ORIZZONTI, FINESTRA, SOGLIA = (7, 14, 30), 50, 2.0


def hash_codice() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def zeta(c: pd.Series) -> pd.Series:
    """Distanza dalla media a 50 giorni in deviazioni standard, come «Bollinger50» in condizioni.py."""
    return (c - c.rolling(FINESTRA).mean()) / c.rolling(FINESTRA).std()


def congela(d: pd.DataFrame, sha: str, storico: dict) -> dict:
    return {"versione": VERSIONE, "stimata_fino_a": (d.index[-1] - pd.Timedelta(days=1)).date().isoformat(), "sha256_dati": sha, "finestra": FINESTRA, "soglia": SOGLIA, "orizzonti": list(ORIZZONTI),
            "scelta": "dopo i risultati di V3, tra 141 condizioni e 7 orizzonti", "storico": storico}


def emetti(d: pd.DataFrame, spec: dict, emesso: datetime, input_at: datetime, sha_input: str, commit: str) -> list[dict]:
    c = d["close"]
    t = c.index[-1]
    FI.require_full_window(t, input_at, emesso)
    z = float(zeta(c).iloc[-1])
    acceso, righe = z > spec["soglia"], []
    for h in spec["orizzonti"]:
        s = spec["storico"][str(h)]
        righe.append({"experiment_id": "V3-E-forza", "model_id": "BOLLINGER50", "baseline_id": "SEMPRE_SU", "version": spec["versione"], "code_sha256": hash_codice(), "code_commit": commit, "input_sha256": sha_input,
                      "issued_at_utc": emesso.isoformat(), "input_available_at_utc": input_at.isoformat(), "origin_close_utc": t.isoformat(), "target_at_utc": (t + pd.Timedelta(days=h)).isoformat(), "horizon_days": h,
                      "instrument": "BTC/USD Bitstamp (via Explore21)", "currency": "USD", "origin_price_usd": float(c.iloc[-1]),
                      "forecast": {"direzione": "su" if acceso else None, "z50": round(z, 4), "p_su": s["azzeccate"] if acceso else None, "p_su_benchmark": s["sempre_su"]}})
    return righe


def esiti(righe: list[dict], d: pd.DataFrame, valutato: datetime) -> list[dict]:
    """Si registra l'esito anche dei giorni muti: servono come confronto."""
    out = []
    for r in righe:
        if not FI.comparable(r):
            continue
        t1 = pd.Timestamp(r["target_at_utc"])
        if t1 not in d.index or t1 > pd.Timestamp(valutato):
            continue
        c = float(d["close"].loc[t1])
        acceso = r["forecast"]["direzione"] == "su"
        out.append({k: r[k] for k in ("experiment_id", "model_id", "version", "origin_close_utc", "target_at_utc", "horizon_days")} |
                   {"scored_at_utc": valutato.isoformat(), "outcome": {"close_usd": c, "su": c > r["origin_price_usd"], "rendimento_pct": round(100 * (c / r["origin_price_usd"] - 1), 3)}, "acceso": acceso, "loss": {"giusta": c > r["origin_price_usd"]} if acceso else None})
    return out


def passo(d, sha, preso, ora, commit: str, cartella=CARTELLA) -> list[str]:
    spec, giorno, note = json.loads(SPEC.read_text()), (d.index[-1] - pd.Timedelta(days=1)).date().isoformat(), []
    if (cartella / "previsioni" / f"{giorno}.jsonl").exists():
        note.append(f"v3.1: previsione sulla chiusura del {giorno} già presente")
    else:
        P.salva(emetti(d, spec, ora or datetime.now(timezone.utc), preso, sha, commit), cartella / "previsioni")
        note.append(f"v3.1: emessa la previsione sulla chiusura del {giorno}")
    n = 0
    for f in sorted((cartella / "previsioni").glob("*.jsonl")):
        for r in map(json.loads, f.read_text().splitlines()):
            g = cartella / "esiti" / f"{f.stem}_h{r['horizon_days']:02d}.jsonl"
            e = [] if g.exists() else esiti([r], d, preso)
            if e:
                g.parent.mkdir(parents=True, exist_ok=True)
                with g.open("x") as k:
                    k.write(json.dumps(e[0]) + "\n")
                n += 1
    return note + [f"v3.1: {n} nuovi esiti"]


def stato(cartella=CARTELLA) -> list[str]:
    leggi = lambda c: [json.loads(z) for f in sorted(Path(c).glob("*.jsonl")) for z in f.read_text().splitlines()]  # noqa: E731
    r, e, spec = leggi(cartella / "previsioni"), leggi(cartella / "esiti"), json.loads(SPEC.read_text())
    e = FI.clean_outcomes(e, r)
    u = [x for x in r if x["origin_close_utc"] == max(z["origin_close_utc"] for z in r)]
    z, acceso = u[0]["forecast"]["z50"], u[0]["forecast"]["direzione"] == "su"
    v = lambda x, n=1: f"{x:.{n}f}".replace(".", ",")  # noqa: E731
    out = ["## Segnale di forza (v3.1)", "", f"Si accende quando il prezzo è oltre 2 deviazioni standard sopra la media a 50 giorni. Oggi: {v(z, 2)}. **{'ACCESO: su' if acceso else 'Spento: nessuna previsione'}.**", ""]
    for h in spec["orizzonti"]:
        s = spec["storico"][str(h)]
        k = [x for x in e if x["horizon_days"] == h and x["acceso"]]
        out.append(f"- {h} giorni: nel 2012-25 giusto nel {100 * s['azzeccate']:.0f}% dei giorni accesi, contro {100 * s['sempre_su']:.0f}% di «sempre su». Esiti veri finora: {sum(x['loss']['giusta'] for x in k)} giusti su {len(k)}.")
    return out
