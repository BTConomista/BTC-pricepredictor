"""Il modello orario che va dal vivo: solo candele Bitstamp, posti calcolati sugli ultimi 180 giorni, alberi congelati in un file di testo.

Scelto dopo i risultati di A: rispetto al modello provato lì perde il CVD e i segnali tecnici, che non si leggono in tempo reale. A parità di ore sbaglia uguale (controllo_alberi.csv).
"""

from __future__ import annotations

import comune as C
import numpy as np
import pandas as pd

import ore as O

POSTO = 180 * 24
ORIZZONTI = (1, 4)
SERVONO = POSTO + 720                                            # ore da leggere perché tutti gli ingredienti siano a regime
COLONNE = ["ore", "albero", "variabile", "soglia", "sinistra", "destra", "mancante_a_sinistra", "valore"]


def ingredienti(d: pd.DataFrame) -> pd.DataFrame:
    vuoto = pd.DataFrame(np.nan, d.index, ["taker_buy_volume", "volume"])
    K = O.continui(d, vuoto, POSTO)
    return K.loc[:, [c for c in K if "cvd" not in c]].assign(ora=d.index.hour, giorno=d.index.dayofweek).astype(np.float32)


def addestra(d: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float]]:
    """Alberi stimati su tutta la storia di `d`, una riga per nodo, e la base di ogni orizzonte."""
    X, righe, basi = ingredienti(d).to_numpy(), [], {}
    for h in ORIZZONTI:
        r = C.dopo(d["close"].to_numpy(float), h)
        q = np.isfinite(r) & np.asarray(d.index >= pd.Timestamp("2013-01-01", tz="UTC"))
        m = O.modello().fit(X[q], (r[q] > 0).astype(float))
        basi[str(h)] = {"base": float(m._baseline_prediction.ravel()[0]), "su": float((r[q] > 0).mean())}
        for k, (a,) in enumerate(m._predictors):
            n = a.nodes
            f = n["is_leaf"].astype(bool)
            righe.append(pd.DataFrame({"ore": h, "albero": k, "variabile": np.where(f, -1, n["feature_idx"].astype(int)), "soglia": np.where(f, 0.0, n["num_threshold"]), "sinistra": np.where(f, 0, n["left"].astype(int)),
                                       "destra": np.where(f, 0, n["right"].astype(int)), "mancante_a_sinistra": n["missing_go_to_left"].astype(int), "valore": np.where(f, n["value"], 0.0)}))
    return pd.concat(righe, ignore_index=True)[COLONNE], basi


def probabilita(X: np.ndarray, alberi: pd.DataFrame, h: int, base: float) -> np.ndarray:
    """P(prezzo più alto tra h ore) per ogni riga di X."""
    X, somma = np.asarray(X, np.float32).astype(float), np.full(len(X), base)
    for _, a in alberi[alberi["ore"] == h].groupby("albero", sort=False):
        v, s, sx, dx, mc, val = (a[k].to_numpy() for k in COLONNE[2:])
        n, righe = np.zeros(len(X), int), np.arange(len(X))
        while (v[n] >= 0).any():
            x = X[righe, np.maximum(v[n], 0)]
            a_sinistra = np.where(np.isnan(x), mc[n] == 1, x <= s[n])
            n = np.where(v[n] < 0, n, np.where(a_sinistra, sx[n], dx[n]))
        somma += val[n]
    return 1 / (1 + np.exp(-somma))
