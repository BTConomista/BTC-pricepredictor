"""Specifica v3.0: direzione dalla fase del ciclo (90, 180, 365 giorni) e fasce di prezzo al 70%. Congelata sui dati fino al 07/12/2025.

Come in V2: un file per giorno, creato una volta sola, esiti a parte. Nessuna ristima.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import condizioni as K  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import forecast_integrity as FI  # noqa: E402

import fasce as F  # noqa: E402
import prospettico as P  # noqa: E402  (v2: salva, FINESTRA)
import volatilita as V  # noqa: E402

VERSIONE = "v3.0"
CARTELLA = K.BASE / "prospettico"
SPEC = CARTELLA / f"specifica_{VERSIONE}.json"
ORIZZONTI, FASE_MAX = (90, 180, 365), 1499
CODICE = ("condizioni.py", "fasce.py", "prospettico_v3.py")


def hash_codice() -> str:
    h = hashlib.sha256()
    for f in CODICE:
        h.update((Path(__file__).parent / f).read_bytes())
    return h.hexdigest()


def congela(d: pd.DataFrame, sha: str, storico: dict, calendario: list[dict]) -> dict:
    """storico: {h: (azzeccate, sempre_su)} fuori campione. calendario: date attese dei prossimi estremi."""
    lc, H = np.log(d["close"].to_numpy()), d.index.searchsorted(K.HALVING)
    fase = {str(h): [[round(float(lc[H[j] + g + h] - lc[H[j] + g]), 5) for j in range(3)] for g in range(FASE_MAX + 1)] for h in ORIZZONTI}
    r2 = np.log(d["close"]).diff() ** 2
    s = np.sqrt(V.ewma(r2, V.LAMBDA).clip(lower=V.PAVIMENTO) / 365)
    q, a = {}, d.index >= F.DA
    for h in F.ORIZZONTI:
        y = F.bersagli(d, h)
        q[str(h)] = {k: np.nanquantile((y[k] / (s * np.sqrt(h)))[a].to_numpy(), F.LIVELLI).tolist() for k in y}
    return {"versione": VERSIONE, "stimata_fino_a": (d.index[-1] - pd.Timedelta(days=1)).date().isoformat(), "sha256_dati": sha, "ewma_lambda": V.LAMBDA, "livelli": list(F.LIVELLI), "quantili": q,
            "storico": {str(h): {"azzeccate": x, "sempre_su": z} for h, (x, z) in storico.items()}, "calendario": calendario,
            "fase_descrizione": "rendimento logaritmico a h giorni nella stessa fase (giorni dall'halving) dei cicli 2012, 2016, 2020", "fase": fase}


def emetti(d: pd.DataFrame, spec: dict, emesso: datetime, input_at: datetime, sha_input: str, commit: str) -> list[dict]:
    c = d["close"]
    t = c.index[-1]
    FI.require_full_window(t, input_at, emesso)
    p0, g = float(c.iloc[-1]), int(K.fase(c.index[-1:])[0])
    com = lambda h: {"version": spec["versione"], "code_sha256": hash_codice(), "code_commit": commit, "input_sha256": sha_input, "issued_at_utc": emesso.isoformat(), "input_available_at_utc": input_at.isoformat(),  # noqa: E731
                     "origin_close_utc": t.isoformat(), "target_at_utc": (t + pd.Timedelta(days=h)).isoformat(), "horizon_days": h, "instrument": "BTC/USD Bitstamp (via Explore21)", "currency": "USD", "origin_price_usd": p0}
    righe = []
    for h in ORIZZONTI:
        x, s = spec["fase"][str(h)][g], spec["storico"][str(h)]
        su = sum(x) > 0
        righe.append({"experiment_id": "V3-C-fase", "model_id": "FASE", "baseline_id": "SEMPRE_SU", **com(h),
                      "forecast": {"direzione": "su" if su else "giu", "p_su": round(s["azzeccate"] if su else 1 - s["azzeccate"], 4), "p_su_benchmark": round(s["sempre_su"], 4),
                                   "giorni_da_halving": g, "cicli_concordi": sum((v > 0) == su for v in x)}})
    s = float(np.sqrt(max(float(V.ewma(np.log(c).diff() ** 2, spec["ewma_lambda"]).iloc[-1]), V.PAVIMENTO) / 365))
    L = {p: i for i, p in enumerate(spec["livelli"])}
    for h in F.ORIZZONTI:
        z = {k: p0 * np.exp(np.array(v) * s * np.sqrt(h)) for k, v in spec["quantili"][str(h)].items()}
        righe.append({"experiment_id": "V3-D-fasce70", "model_id": "EWMA", "baseline_id": None, **com(h),
                      "forecast": {k: round(float(v), 2) for k, v in (("fascia_da_usd", z["chiusura"][L[0.15]]), ("fascia_a_usd", z["chiusura"][L[0.85]]), ("chiude_sopra_usd", z["chiusura"][L[0.30]]),
                                                                    ("chiude_sotto_usd", z["chiusura"][L[0.70]]), ("non_tocca_sotto_usd", z["minimo"][L[0.30]]), ("non_tocca_sopra_usd", z["massimo"][L[0.70]]))}})
    return righe


def esiti(righe: list[dict], d: pd.DataFrame, valutato: datetime) -> list[dict]:
    """Per la fase basta la chiusura alla scadenza: il prezzo di partenza è già nella previsione."""
    out = []
    for r in righe:
        if not FI.comparable(r):
            continue
        t0, t1, h, f = pd.Timestamp(r["origin_close_utc"]), pd.Timestamp(r["target_at_utc"]), r["horizon_days"], r["forecast"]
        if t1 not in d.index or t1 > pd.Timestamp(valutato):
            continue
        o = {k: r[k] for k in ("experiment_id", "model_id", "version", "origin_close_utc", "target_at_utc", "horizon_days")} | {"scored_at_utc": valutato.isoformat()}
        c = float(d["close"].loc[t1])
        if "direzione" in f:
            su = c > r["origin_price_usd"]
            o |= {"outcome": {"close_usd": c, "su": su}, "loss": {"giusta": (f["direzione"] == "su") == su, "giusta_benchmark": su, "brier": (f["p_su"] - su) ** 2, "brier_benchmark": (f["p_su_benchmark"] - su) ** 2}}
        else:
            w = d.loc[t0 + pd.Timedelta(days=1):t1]
            if len(w) != h or not w.index.equals(pd.date_range(t0 + pd.Timedelta(days=1), t1, freq="D")):
                continue
            lo, hi = float(w["low"].min()), float(w["high"].max())
            o |= {"outcome": {"close_usd": c, "low_usd": lo, "high_usd": hi}, "loss": {"dentro_fascia": f["fascia_da_usd"] <= c <= f["fascia_a_usd"], "chiude_sopra": c >= f["chiude_sopra_usd"], "chiude_sotto": c <= f["chiude_sotto_usd"],
                                                                                    "non_tocca_sotto": lo > f["non_tocca_sotto_usd"], "non_tocca_sopra": hi < f["non_tocca_sopra_usd"]}}
        out.append(o)
    return out


def passo(d, sha, preso, ora, commit: str, cartella=CARTELLA) -> list[str]:
    spec, giorno, note = json.loads(SPEC.read_text()), (d.index[-1] - pd.Timedelta(days=1)).date().isoformat(), []
    if (cartella / "previsioni" / f"{giorno}.jsonl").exists():
        note.append(f"v3.0: previsione sulla chiusura del {giorno} già presente")
    else:
        P.salva(emetti(d, spec, ora or datetime.now(timezone.utc), preso, sha, commit), cartella / "previsioni")
        note.append(f"v3.0: emessa la previsione sulla chiusura del {giorno}")
    n = 0
    for f in sorted((cartella / "previsioni").glob("*.jsonl")):
        r = [json.loads(z) for z in f.read_text().splitlines()]
        for h in sorted({z["horizon_days"] for z in r}):
            g = cartella / "esiti" / f"{f.stem}_h{h:03d}.jsonl"
            e = [] if g.exists() else esiti([z for z in r if z["horizon_days"] == h], d, preso)
            if e:
                g.parent.mkdir(parents=True, exist_ok=True)
                with g.open("x") as k:
                    k.write("".join(json.dumps(z) + "\n" for z in e))
                n += 1
    return note + [f"v3.0: {n} nuovi gruppi di esiti"]


def stato(cartella=CARTELLA) -> list[str]:
    leggi = lambda c: [json.loads(z) for f in sorted(Path(c).glob("*.jsonl")) for z in f.read_text().splitlines()]  # noqa: E731
    r, e, spec = leggi(cartella / "previsioni"), leggi(cartella / "esiti"), json.loads(SPEC.read_text())
    e = FI.clean_outcomes(e, r)
    u = [x for x in r if x["origin_close_utc"] == max(z["origin_close_utc"] for z in r)]
    k, g = lambda v: f"{v:,.0f}".replace(",", "."), lambda x: f"{pd.Timestamp(x['target_at_utc']) - pd.Timedelta(days=1):%d/%m/%Y}"  # noqa: E731
    out = ["## Direzione dalla fase del ciclo (v3.0)", "", f"Prezzo di partenza: {k(u[0]['origin_price_usd'])} $. Giorni dall'halving: {u[0]['forecast']['giorni_da_halving']}.", ""]
    for x in (x for x in u if x["experiment_id"] == "V3-C-fase"):
        f, s = x["forecast"], spec["storico"][str(x["horizon_days"])]
        out.append(f"- **{x['horizon_days']} giorni** (chiusura del {g(x)}): **{'più alto' if f['direzione'] == 'su' else 'più basso'}** di oggi. Cicli passati concordi: {f['cicli_concordi']} su 3. "
                   f"Regola giusta nel {100 * s['azzeccate']:.0f}% dei giorni 2017-25, contro {100 * s['sempre_su']:.0f}% di «sempre su».")
    out += ["", "## Fasce al 70% (v3.0)", "", "Ogni affermazione è costruita per essere vera circa 7 volte su 10. Non dicono la direzione.", ""]
    for x in (x for x in u if x["experiment_id"] == "V3-D-fasce70"):
        f = x["forecast"]
        out.append(f"- **{x['horizon_days']} {'giorno' if x['horizon_days'] == 1 else 'giorni'}** ({g(x)}): chiude tra {k(f['fascia_da_usd'])} e {k(f['fascia_a_usd'])} $; non tocca {k(f['non_tocca_sotto_usd'])} $; non tocca {k(f['non_tocca_sopra_usd'])} $.")
    out += ["", "Esiti finora:", ""]
    a, b = [x for x in e if x["experiment_id"] == "V3-C-fase"], [x for x in e if x["experiment_id"] == "V3-D-fasce70"]
    for h in sorted({x["horizon_days"] for x in a}):
        z = [x["loss"] for x in a if x["horizon_days"] == h]
        out.append(f"- direzione a {h} giorni: {sum(v['giusta'] for v in z)} giuste su {len(z)}, «sempre su» {sum(v['giusta_benchmark'] for v in z)}")
    for h in sorted({x["horizon_days"] for x in b}):
        z = [x["loss"]["dentro_fascia"] for x in b if x["horizon_days"] == h]
        out.append(f"- fascia a {h} giorni: {sum(z)} giuste su {len(z)}")
    return out + ([] if e else ["- nessun esito maturato"])
