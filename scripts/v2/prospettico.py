"""Esperimento 5 (parte prospettica): specifica congelata, previsioni emesse prima dell'esito, esiti a parte.

I parametri vengono stimati UNA volta sul campione fino al 07/12/2025 e congelati in un file. All'emissione si
scaricano solo le ultime 230 chiusure, che servono allo stato dei modelli (medie, EWMA, varianza GARCH): nessun
parametro viene ristimato e nessun punteggio viene calcolato sui mesi successivi al cutoff.
Un file per giorno, creato in modo esclusivo: non si riscrive mai. Gli esiti vanno in file separati.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import forecast_integrity as FI

import barriere as B
import dati
import intervalli as I
import volatilita as V

VERSIONE = "v2.0"
FINESTRA = 230
CARTELLA = dati.BASE / "prospettico"
CODICE = ("dati.py", "volatilita.py", "intervalli.py", "barriere.py", "prospettico.py")
MODELLI_VOL = ("PERS", "PERS30", "MEDIA", "EWMA", "HAR", "GARCH")
VOL_PER_QUANTILI = {"EMP": None, "EMP_DERIVA": None, **{m: m for m in I.MODELLI_VOL}}


def hash_codice() -> str:
    h = hashlib.sha256()
    for f in CODICE:
        h.update((Path(__file__).parent / f).read_bytes())
    return h.hexdigest()


def congela(d: pd.DataFrame, sha_dati: str) -> dict:
    """Tutti i numeri che servono a emettere, stimati sul solo campione di addestramento."""
    c = d["close"]
    r2 = np.log(c).diff() ** 2
    sel = c.index >= V.ADDESTRA_DA
    q = r2[sel].to_numpy()
    x = pd.DataFrame({"v1": V.rv(r2, 1), "v7": V.rv(r2, 7), "v30": V.rv(r2, 30)}).clip(lower=V.PAVIMENTO)[sel]
    X = np.c_[np.ones(len(x)), np.log(x.to_numpy())]
    A, S = V.garch_stati(q)
    g, s2 = V.garch_stima(q, A, S, len(q))
    a, phi = V._griglia()
    prev = V.previsioni(c)
    spec = {"versione": VERSIONE, "stimata_fino_a": (c.index[-1] - pd.Timedelta(days=1)).date().isoformat(), "sha256_dati": sha_dati,
            "ewma_lambda": V.LAMBDA, "garch": {"alfa": float(a[g]), "beta": float(phi[g] - a[g]), "varianza_media_giornaliera": float(s2)},
            "har": {}, "media": {}, "quantili": {}, "barriere": {}}
    for h in V.ORIZZONTI:
        y = V.bersaglio(r2, h)[sel].to_numpy()
        ok = np.isfinite(y)
        beta = np.linalg.lstsq(X[ok], np.log(np.maximum(y[ok], V.PAVIMENTO)), rcond=None)[0]
        spec["har"][str(h)] = {"beta": beta.tolist(), "scala": float(np.mean(y[ok] / np.exp(X[ok] @ beta)))}
        spec["media"][str(h)] = float(np.nanmean(y))
        R = np.log(c.shift(-h) / c).reindex(prev[h].index)
        z = {"EMP": R, "EMP_DERIVA": R, **{m: R / np.sqrt(prev[h][m] * h / 365) for m in I.MODELLI_VOL}}
        qq = {m: np.nanquantile(v.to_numpy(), I.P) for m, v in z.items()}
        spec["quantili"][str(h)] = {m: (v if m == "EMP_DERIVA" else v - v[2]).tolist() for m, v in qq.items()}
        up, dn = (w[sel] for w in B.percorsi(d, h))
        t, _ = B.tavola(d, h)
        s, tr = t["s"].to_numpy()[:, None], t["trend"].to_numpy()
        for su, giu in B.COPPIE:
            st = B.stato(up / s, dn / s, su, giu)
            n = {k: np.bincount(st[(st >= 0) & (st < 3) & m], minlength=3) for k, m in (("tutte", tr >= 0), ("sotto_sma200", tr == 0), ("sopra_sma200", tr == 1))}
            F = n["tutte"] / n["tutte"].sum()
            T = {k: ((n[k] + B.PESO * F) / (n[k].sum() + B.PESO)).tolist() for k in ("sotto_sma200", "sopra_sma200")}
            spec["barriere"][f"{h}|{su}|{giu}"] = {"FREQ": F.tolist(), "TREND": T, "RW": B.prob_rw(su, giu)[0].tolist()}
    return spec


def varianze(c: pd.Series, spec: dict) -> dict[int, dict[str, float]]:
    """Varianze annualizzate all'ultima chiusura, con i soli parametri congelati."""
    r2 = np.log(c).diff() ** 2
    f = V.PAVIMENTO
    v = {n: max(float(V.rv(r2, n).iloc[-1]), f) for n in (1, 7, 30)}
    g, s = spec["garch"], spec["garch"]["varianza_media_giornaliera"]
    phi, v1 = g["alfa"] + g["beta"], s
    for x in r2.dropna().to_numpy():
        v1 = s * (1 - phi) + g["alfa"] * x + g["beta"] * v1
    X = np.r_[1, np.log([v[1], v[7], v[30]])]
    return {h: {"PERS": v[h], "PERS30": v[30], "MEDIA": spec["media"][str(h)], "EWMA": max(float(V.ewma(r2, spec["ewma_lambda"]).iloc[-1]), f),
                "HAR": max(float(np.exp(X @ spec["har"][str(h)]["beta"]) * spec["har"][str(h)]["scala"]), f),
                "GARCH": max(float(V.garch_h(v1, s, phi, h)), f)} for h in V.ORIZZONTI}


def emetti(d: pd.DataFrame, spec: dict, emesso: datetime, input_at: datetime, sha_input: str, commit: str) -> list[dict]:
    """Una riga per previsione. `d`: ultime barre chiuse; l'ultima è la chiusura di riferimento."""
    c = d["close"]
    t = c.index[-1]
    if len(c) < FINESTRA:
        raise ValueError("Finestra incompleta")
    FI.require_full_window(t, input_at, emesso)
    p0, v = float(c.iloc[-1]), varianze(c, spec)
    sopra = bool(p0 > c.iloc[-200:].mean())
    righe = []
    for h in V.ORIZZONTI:
        fine = t + pd.Timedelta(days=h)
        if pd.Timestamp(emesso) >= fine:
            raise ValueError(f"Emissione a {h} giorni tardiva: l'esito è già osservabile")
        com = {"version": spec["versione"], "code_sha256": hash_codice(), "code_commit": commit, "input_sha256": sha_input,
               "issued_at_utc": emesso.isoformat(), "input_available_at_utc": input_at.isoformat(), "origin_close_utc": t.isoformat(),
               "target_at_utc": fine.isoformat(), "horizon_days": h, "instrument": "BTC/USD Bitstamp (via Explore21)", "currency": "USD",
               "origin_price_usd": p0, "coverage": "ok"}
        for m in MODELLI_VOL:
            righe.append({"experiment_id": "V2-1-volatilita", "model_id": m, "baseline_id": "PERS30", **com, "forecast": {"vol_annua": round(float(np.sqrt(v[h][m])), 6)}})
        for m, sc in VOL_PER_QUANTILI.items():
            z = np.array(spec["quantili"][str(h)][m]) * (np.sqrt(v[h][sc] * h / 365) if sc else 1)
            righe.append({"experiment_id": "V2-2A-intervalli", "model_id": m, "baseline_id": "EMP", **com,
                          "forecast": {f"q{int(p * 100):02d}_usd": round(p0 * float(np.exp(x)), 2) for p, x in zip(I.P, z)}})
        s = float(np.sqrt(v[h]["EWMA"] * h / 365))
        for su, giu in B.COPPIE:
            k = spec["barriere"][f"{h}|{su}|{giu}"]
            pr = {"FREQ": k["FREQ"], "RW": k["RW"], "TREND": k["TREND"]["sopra_sma200" if sopra else "sotto_sma200"]}
            for m, w in pr.items():
                righe.append({"experiment_id": "V2-2B-barriere", "model_id": m, "baseline_id": "FREQ", **com,
                              "barriers": {"upper_usd": round(p0 * np.exp(su * s), 2), "lower_usd": round(p0 * np.exp(-giu * s), 2), "k_up": su, "k_down": giu},
                              "forecast": dict(zip(("p_upper_first", "p_lower_first", "p_none"), (round(float(x), 5) for x in w)))})
    return righe


def salva(righe: list[dict], cartella: Path) -> Path:
    giorno = (pd.Timestamp(righe[0]["origin_close_utc"]) - pd.Timedelta(days=1)).date().isoformat()
    f = Path(cartella) / f"{giorno}.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("x", encoding="utf-8") as h:                     # "x": fallisce se esiste già
        h.write("".join(json.dumps(r, allow_nan=False) + "\n" for r in righe))
    return f


def recenti(oggi: datetime, chiave: str | None = None) -> tuple[pd.DataFrame, str, datetime]:
    """Ultime barre chiuse dalla fonte registrata. Mai il giorno in corso."""
    import urllib.request
    da = (oggi.date() - pd.Timedelta(days=FINESTRA + 5))
    url = f"https://data.explore21.com/v1/metrics/bitcoin-price?format=csv&from={da}"
    q = urllib.request.Request(url, headers={"User-Agent": dati.UA, **({"X-Developer-Key": chiave} if chiave else {})})
    with urllib.request.urlopen(q, timeout=60) as r:
        raw = r.read()
    preso = datetime.now(timezone.utc)
    return barre_recenti(dati.canonico(raw), preso) + (preso,)


def barre_recenti(raw: bytes, preso: datetime) -> tuple[pd.DataFrame, str]:
    import io
    d = pd.read_csv(io.BytesIO(raw)).rename(columns=lambda c: c.removeprefix("btc_").removesuffix("_usd"))
    d.index = pd.to_datetime(d.pop("date"), utc=True) + pd.Timedelta(days=1)
    d = d[d.index <= pd.Timestamp(preso)].sort_index().iloc[-FINESTRA:].astype(float)
    if len(d) < FINESTRA or (np.diff(d.index) != np.timedelta64(1, "D")).any() or not (d > 0).all().all():
        raise ValueError("Barre recenti mancanti, non consecutive o non valide")
    if pd.Timestamp(preso) - d.index[-1] > pd.Timedelta(days=1):
        raise ValueError("Manca l'ultima chiusura: non si emette su dati vecchi")
    return d.rename_axis("t"), hashlib.sha256(d.to_csv().encode()).hexdigest()


def esiti(righe: list[dict], d: pd.DataFrame, valutato: datetime) -> list[dict]:
    """Esito e perdita delle sole previsioni maturate. La previsione originale non viene toccata."""
    lc = np.log(d["close"])
    out = []
    for r in righe:
        if not FI.comparable(r):
            continue
        t0, t1, h = pd.Timestamp(r["origin_close_utc"]), pd.Timestamp(r["target_at_utc"]), r["horizon_days"]
        if t1 not in d.index or t0 not in d.index or t1 > pd.Timestamp(valutato):
            continue
        w = d.loc[t0:t1]
        if not FI.contiguous_window(d, t0, t1) or len(w) != h + 1:
            continue
        o = {k: r[k] for k in ("experiment_id", "model_id", "version", "origin_close_utc", "target_at_utc", "horizon_days")}
        o |= {"scored_at_utc": valutato.isoformat()}
        f = r["forecast"]
        if "vol_annua" in f:
            if float(w["close"].iloc[0]) != r["origin_price_usd"]:
                continue  # origin revised: do not compare a different price vintage
            y = float(365 / h * (lc.loc[t0:t1].diff().dropna() ** 2).sum())
            o |= {"outcome": {"vol_annua": np.sqrt(y)}, "loss": {"qlike": float(V.qlike(y, f["vol_annua"] ** 2))}}
        elif "q50_usd" in f:
            q = np.array([[f[f"q{int(p * 100):02d}_usd"] for p in I.P]]) / r["origin_price_usd"]
            y = np.array([float(w["close"].iloc[-1]) / r["origin_price_usd"]])
            o |= {"outcome": {"close_usd": float(w["close"].iloc[-1])}, "loss": {"pinball_pct": float(100 * I.pinball(y, q).mean())}}
        else:
            b, st = r["barriers"], "p_none"
            for x in w.iloc[1:].itertuples():
                su, giu = x.high >= b["upper_usd"], x.low <= b["lower_usd"]
                if su or giu:
                    st = "ambigua" if su and giu else "p_upper_first" if su else "p_lower_first"
                    break
            o |= {"outcome": {"stato": st}, "loss": {"brier": None if st == "ambigua" else float(sum((p - (k == st)) ** 2 for k, p in f.items()))}}
        o["k"] = [r["barriers"]["k_up"], r["barriers"]["k_down"]] if "barriers" in r else None
        out.append(o)
    return out


# ------------------------------------------------------------------ fotografie già archiviate dei quattro modelli
def fotografie(cartella: Path) -> pd.DataFrame:
    """Valuta gli snapshot di models/ con la chiusura che gli snapshot successivi riportano. Nessun dato nuovo."""
    s = [json.loads(f.read_text()) for f in sorted(Path(cartella).glob("*.json"))]
    chiuse = {x["closed_day_utc"]: x["forecasts"][0]["unchanged_price_baseline_usd"] for x in s}
    nomi = {"POWER_LAW": "power_law_usd", "S2F": "stock_to_flow_constant_ratio_usd", "RAINBOW": "rainbow_hpr_mid_usd", "CYCLE": "cycle_repeat_scenario_usd"}
    out = []
    for x in s:
        for f in x["forecasts"]:
            g = f["target_close_day_utc"]
            if g not in chiuse:
                continue
            if pd.Timestamp(x["issued_at_utc"]) >= pd.Timestamp(g, tz="UTC") + pd.Timedelta(days=1):
                continue                       # emessa a esito già osservabile
            p0, pt = f["unchanged_price_baseline_usd"], chiuse[g]
            for m, k in nomi.items():
                out.append({"h": f["horizon_calendar_days_from_observation"], "modello": m, "origine": x["closed_day_utc"], "err_pct": 100 * abs(f[k] - pt) / pt,
                            "err_pct_invariato": 100 * abs(p0 - pt) / pt, "direzione_ok": float((f[k] > p0) == (pt > p0)), "su": float(pt > p0)})
    d = pd.DataFrame(out)
    return d.groupby(["h", "modello"]).agg(n=("err_pct", "size"), dal=("origine", "min"), al=("origine", "max"), mae_pct=("err_pct", "mean"),
                                           mae_pct_invariato=("err_pct_invariato", "mean"), hit=("direzione_ok", "mean"), hit_sempre_su=("su", "mean")).reset_index()
