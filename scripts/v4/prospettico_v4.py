"""Specifica v4.0: probabilità che il prezzo tocchi i livelli tondi (ogni 5.000 $) entro h giorni.

Metodo per orizzonte scelto dal protocollo V4; quantili e parametri congelati su dati fino al 07/12/2025. Un file per giorno, mai riscritto.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import tocchi as T  # noqa: I001  (imposta i percorsi)
import numpy as np
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import forecast_integrity as FI

import dati
import prospettico as P  # v2: salva
import volatilita as V

VERSIONE = "v4.0"
CARTELLA = T.BASE / "prospettico"
SPEC = CARTELLA / "specifica_v4.0.json"
ORIZZONTI, STORICI = (1, 3, 7, 14, 30, 60, 90), ("FREQ", "EWMA", "GARCH")
PASSO_USD, AMPIEZZA, GRIGLIA = 5000, 0.40, np.linspace(0, 1, 1001)


def hash_codice() -> str:
    return hashlib.sha256(b"".join(f.read_bytes() for f in (Path(__file__), T.QUI / "tocchi.py", T.QUI.parent / "v2" / "volatilita.py"))).hexdigest()


def congela(d: pd.DataFrame, metodo: dict[int, str], calibrazione: pd.DataFrame) -> dict:
    S, a, q = T.scale(d), d.index.searchsorted(T.DA), {}
    r2 = (np.log(d["close"]).diff() ** 2).to_numpy()[a:]
    A, G = V.garch_stati(r2)
    k, s2 = V.garch_stima(r2, A, G, len(r2))
    for h in ORIZZONTI:
        giu, su = T.estremi(d, h)
        for m in STORICI:
            for lato, e in (("sotto", giu), ("sopra", su)):
                z = (e / S[m][h])[a:]
                q[f"{h}|{m}|{lato}"] = [round(float(x), 6) for x in np.quantile(z[np.isfinite(z)], GRIGLIA)]
    c = calibrazione.set_index(["h", "metodo"])
    return {"versione": VERSIONE, "stimata_fino_a": dati.ULTIMO_GIORNO, "sha256_dati": dati.registro()[dati.SERIE]["sha256"], "code_sha256": hash_codice(),
            "metodo": {str(h): metodo[h] for h in ORIZZONTI}, "garch": {"indice": int(k), "s2": float(s2)}, "passo_usd": PASSO_USD, "ampiezza": AMPIEZZA,
            "scarto_storico": {str(h): round(float(c.loc[(h, metodo[h]), "scarto"]), 4) for h in ORIZZONTI}, "quantili": q}


def scrivi_specifica(d, metodo, calibrazione) -> None:
    CARTELLA.mkdir(parents=True, exist_ok=True)
    with SPEC.open("x") as f:
        f.write(json.dumps(congela(d, metodo, calibrazione), indent=None, separators=(",", ":")) + "\n")
    print("congelata:", SPEC)


def scale_oggi(d: pd.DataFrame, spec: dict) -> dict[str, dict[int, float]]:
    r2 = np.log(d["close"]).diff() ** 2
    e = float(np.sqrt(max(V.ewma(r2).iloc[-1], V.PAVIMENTO) / 365))
    A, G = V.garch_stati(r2.to_numpy()[1:])
    k, s2 = spec["garch"]["indice"], spec["garch"]["s2"]
    v1, phi = s2 * A[-1, k] + G[-1, k], V._griglia()[1][k]
    return {"FREQ": {h: 1.0 for h in ORIZZONTI}, "EWMA": {h: e * np.sqrt(h) for h in ORIZZONTI},
            "GARCH": {h: float(np.sqrt(max(V.garch_h(v1, s2, phi, h), V.PAVIMENTO) / 365 * h)) for h in ORIZZONTI}}


def probabilita(p0: float, livello: float, h: int, spec: dict, S: dict) -> dict[str, float]:
    """Tutti i metodi e quello ufficiale («p») per un livello qualsiasi."""
    k, lato = abs(np.log(livello / p0)), "sotto" if livello < p0 else "sopra"
    o = {m: float(1 - np.interp(k / S[m][h], spec["quantili"][f"{h}|{m}|{lato}"], GRIGLIA, left=0.0, right=1.0)) for m in STORICI}
    o["MEDIA"], o["BROWN"] = sum(o.values()) / 3, float(T.brown(k / S["EWMA"][h]))
    return o | {"p": o[spec["metodo"][str(h)]]}


def livelli(p0: float, spec: dict) -> list[int]:
    a, u = spec["ampiezza"], spec["passo_usd"]
    return [x for x in range(int(p0 * (1 - a) // u + 1) * u, int(p0 * (1 + a) // u) * u + 1, u) if x != p0]


def emetti(d: pd.DataFrame, spec: dict, emesso: datetime, input_at: datetime, sha_input: str, commit: str) -> list[dict]:
    t, p0 = d.index[-1], float(d["close"].iloc[-1])
    FI.require_full_window(t, input_at, emesso)
    S, righe = scale_oggi(d, spec), []
    for h in ORIZZONTI:
        p = {str(x): probabilita(p0, x, h, spec, S) for x in livelli(p0, spec)}
        righe.append({"experiment_id": "V4-A-tocco", "model_id": spec["metodo"][str(h)], "baseline_id": "FREQ", "version": spec["versione"], "code_sha256": hash_codice(), "code_commit": commit, "input_sha256": sha_input,
                      "issued_at_utc": emesso.isoformat(), "input_available_at_utc": input_at.isoformat(), "origin_close_utc": t.isoformat(), "target_at_utc": (t + pd.Timedelta(days=h)).isoformat(), "horizon_days": h,
                      "instrument": "BTC/USD Bitstamp (via Explore21)", "currency": "USD", "origin_price_usd": p0,
                      "forecast": {x: {"p": round(v["p"], 4), "min": round(min(v.values()), 4), "max": round(max(v.values()), 4), "freq": round(v["FREQ"], 4)} for x, v in p.items()}})
    return righe


def esiti(righe: list[dict], d: pd.DataFrame, valutato: datetime) -> list[dict]:
    """Solo a finestra completa, anche se il livello è stato toccato prima."""
    out = []
    for r in righe:
        if not FI.comparable(r):
            continue
        t0, t1 = pd.Timestamp(r["origin_close_utc"]), pd.Timestamp(r["target_at_utc"])
        w = d.loc[t0:t1].iloc[1:]
        if t0 not in d.index or t1 not in d.index or len(w) != r["horizon_days"] or t1 > pd.Timestamp(valutato) or not FI.contiguous_window(d, t0, t1):
            continue
        lo, hi = float(w["low"].min()), float(w["high"].max())
        tocco = {x: lo <= float(x) if float(x) < r["origin_price_usd"] else hi >= float(x) for x in r["forecast"]}
        b = lambda k: round(float(np.mean([(v[k] - tocco[x]) ** 2 for x, v in r["forecast"].items()])), 5)  # noqa: B023, E731
        out.append({k: r[k] for k in ("experiment_id", "model_id", "version", "origin_close_utc", "target_at_utc", "horizon_days")} |
                   {"scored_at_utc": valutato.isoformat(), "outcome": {"minimo_usd": lo, "massimo_usd": hi, "toccati": [x for x, v in tocco.items() if v]}, "loss": {"brier": b("p"), "brier_freq": b("freq")}})
    return out


def passo(d, sha, preso, ora, commit: str, cartella=CARTELLA) -> list[str]:
    spec, giorno, note = json.loads(SPEC.read_text()), (d.index[-1] - pd.Timedelta(days=1)).date().isoformat(), []
    if (cartella / "previsioni" / f"{giorno}.jsonl").exists():
        note.append(f"v4.0: previsione sulla chiusura del {giorno} già presente")
    else:
        P.salva(emetti(d, spec, ora or datetime.now(timezone.utc), preso, sha, commit), cartella / "previsioni")
        note.append(f"v4.0: emessa la previsione sulla chiusura del {giorno}")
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
    return note + [f"v4.0: {n} nuovi esiti"]


def stato(cartella=CARTELLA) -> list[str]:
    leggi = lambda c: [json.loads(z) for f in sorted(Path(c).glob("*.jsonl")) for z in f.read_text().splitlines()]  # noqa: E731
    r, e = leggi(cartella / "previsioni"), leggi(cartella / "esiti")
    e = FI.clean_outcomes(e, r)
    u = {x["horizon_days"]: x for x in r if x["origin_close_utc"] == max(z["origin_close_utc"] for z in r)}
    p0 = u[7]["origin_price_usd"]
    k = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731
    pct = lambda v: "<1%" if v < 0.01 else ">99%" if v > 0.99 else f"{100 * v:.0f}%"  # noqa: E731
    out = ["## Probabilità di toccare un livello (v4.0)", "", f"Prezzo di partenza: {k(p0)} $. Conta anche un tocco di un istante. Tra parentesi il minimo e il massimo tra cinque metodi.", ""]
    for x in u[7]["forecast"]:
        f = {h: u[h]["forecast"][x] for h in (1, 7, 30, 90)}
        out.append(f"- **{k(float(x))} $** ({100 * (float(x) / p0 - 1):+.0f}%): " + "; ".join(f"{h} {'giorno' if h == 1 else 'giorni'} {pct(v['p'])} ({pct(v['min'])}-{pct(v['max'])})" for h, v in f.items()) + ".")
    out += ["", "Esiti finora, errore di Brier contro la semplice frequenza storica (più basso è meglio):", ""]
    for h in ORIZZONTI:
        z = [x["loss"] for x in e if x["horizon_days"] == h]
        if z:
            out.append(f"- {h} giorni: {np.mean([x['brier'] for x in z]):.3f} contro {np.mean([x['brier_freq'] for x in z]):.3f} ({len(z)} esiti)")
    return out + ([] if e else ["- nessun esito maturato"])
