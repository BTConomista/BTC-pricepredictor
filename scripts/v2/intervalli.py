"""Esperimento 2A: quantili del prezzo terminale a 1, 7 e 30 giorni.

Centro = prezzo invariato. Benchmark EMP: quantili empirici dei rendimenti passati a h giorni già maturati.
Candidati: gli stessi residui divisi per la volatilità prevista allora e moltiplicati per quella prevista oggi.
Le perdite sono in percentuale del prezzo di partenza (BTC è passato da mille a centomila dollari).
"""

from __future__ import annotations

from statistics import NormalDist

import numpy as np
import pandas as pd

import statistica as st
import volatilita as V

P = np.array([0.05, 0.25, 0.50, 0.75, 0.95])
MODELLI_VOL = ("PERS30", "EWMA", "HAR", "GARCH")
CANDIDATI = ("EMP_DERIVA", *MODELLI_VOL)
DIAGNOSTICO = "EWMA_NORMALE"             # stessa scala di EWMA ma code gaussiane: mostra il costo dell'ipotesi
MIN_RESIDUI = 365


def quantili_maturati(z: np.ndarray, h: int, min_n: int = MIN_RESIDUI) -> np.ndarray:
    """Riga i: quantili di z[s] per i soli s con esito già noto a i (s + h <= i)."""
    out = np.full((len(z), len(P)), np.nan)
    for i in range(h, len(z)):
        w = z[:i - h + 1]
        w = w[np.isfinite(w)]
        if len(w) >= min_n:
            out[i] = np.quantile(w, P)
    return out


def previsioni(close: pd.Series, vol: dict[int, pd.DataFrame]) -> dict[int, dict]:
    """Quantili di log(P_T / P_t), per orizzonte e modello."""
    out = {}
    for h, f in vol.items():
        R = np.log(close.shift(-h) / close).reindex(f.index)
        q = {"EMP": None, "EMP_DERIVA": quantili_maturati(R.to_numpy(), h)}
        q["EMP"] = q["EMP_DERIVA"] - q["EMP_DERIVA"][:, [2]]
        for m in MODELLI_VOL:
            s = np.sqrt(f[m].to_numpy() * h / 365)
            z = quantili_maturati(R.to_numpy() / s, h)
            q[m] = (z - z[:, [2]]) * s[:, None]
        se = np.sqrt(f["EWMA"].to_numpy() * h / 365)
        q[DIAGNOSTICO] = np.outer(se, [NormalDist().inv_cdf(p) for p in P])
        out[h] = {"R": R, "q": {k: pd.DataFrame(v, index=f.index, columns=P) for k, v in q.items()}}
    return out


def pinball(y: np.ndarray, q: np.ndarray) -> np.ndarray:
    e = y[:, None] - q
    return np.maximum(P * e, (P - 1) * e)


def interval_score(y, lo, hi, alfa):
    return (hi - lo) + 2 / alfa * np.maximum(lo - y, 0) + 2 / alfa * np.maximum(y - hi, 0)


def perdite(o: dict) -> dict[str, pd.DataFrame]:
    """Perdite per data in % del prezzo iniziale, su date comuni a tutti i modelli."""
    ok = o["R"].notna() & (o["R"].index >= st.VALUTAZIONE)
    for q in o["q"].values():
        ok &= q.notna().all(axis=1)
    y = np.exp(o["R"][ok].to_numpy())
    out = {}
    for k, q in o["q"].items():
        Q = np.exp(q[ok].to_numpy())
        if (np.diff(Q, axis=1) < 0).any():
            raise ValueError("Quantili non monotoni")
        pb = pinball(y, Q)
        out[k] = pd.DataFrame({**{f"pin{int(p * 100):02d}": 100 * pb[:, j] for j, p in enumerate(P)}, "pin": 100 * pb.mean(1),
                               "is50": 100 * interval_score(y, Q[:, 1], Q[:, 3], 0.5), "is90": 100 * interval_score(y, Q[:, 0], Q[:, 4], 0.1),
                               "cop50": ((y >= Q[:, 1]) & (y <= Q[:, 3])).astype(float), "cop90": ((y >= Q[:, 0]) & (y <= Q[:, 4])).astype(float),
                               "amp50": 100 * (Q[:, 3] - Q[:, 1]), "amp90": 100 * (Q[:, 4] - Q[:, 0]),
                               **{f"sotto{int(p * 100):02d}": (y <= Q[:, j]).astype(float) for j, p in enumerate(P)}}, index=o["R"].index[ok])
    return out


def metriche(per: dict[str, pd.DataFrame], h: int) -> pd.DataFrame:
    rows = []
    for k, d in per.items():
        r = {"h": h, "modello": k, "n": len(d), "dal": d.index[0].date().isoformat(), "al": d.index[-1].date().isoformat(), **d.mean().to_dict()}
        s = st.per_periodo(d[["cop50", "cop90"]])
        r |= {f"{c}_{p}": s.loc[c, p] for c in s.index for p in s.columns}
        rows.append(r)
    return pd.DataFrame(rows)


def valuta(prev: dict[int, dict], B: int = st.REPLICHE) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Famiglia: 5 candidati x 3 orizzonti sulla pinball media. Promosso solo se anche la copertura regge."""
    met, conf, spa = [], [], []
    for h, o in prev.items():
        per = perdite(o)
        met.append(metriche(per, h))
        D = pd.DataFrame({m: per["EMP"]["pin"] - per[m]["pin"] for m in CANDIDATI})
        conf.append(st.tabella(D, h, B).rename_axis("modello").reset_index().assign(h=h, benchmark="EMP"))
        spa.append({"h": h, "benchmark": "EMP", "p_spa": st.spa(D, st.blocco(h), B)})
    met, conf = pd.concat(met, ignore_index=True), pd.concat(conf, ignore_index=True)
    conf["p_holm"] = st.holm(conf["p"])
    conf = conf.merge(met[["h", "modello", "cop50", "cop90"]], on=["h", "modello"])
    conf["copertura_ok"] = ((conf["cop50"] - 0.5).abs() <= 0.05) & ((conf["cop90"] - 0.9).abs() <= 0.05)
    conf["promosso"] = st.promosso(conf) & conf["copertura_ok"]
    return met, conf, pd.DataFrame(spa)
