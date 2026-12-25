"""Backtest V5: mercati finti completi di candele, per il tocco di un livello, per ricontrollare le letture di V4 e per tarare il metodo."""

from __future__ import annotations

import combina as C  # noqa: I001  (imposta i percorsi)
import finti as F
import indicatori as I
import numpy as np
import pandas as pd

import tocchi as T

TOCCO = (7, 30, 90)
CHIAVE = ["variabile", "misura", "h"]


def differenza(s: np.ndarray, y: np.ndarray, _scarto: int) -> tuple[float, float]:
    """La statistica di V4 (E1): esito medio nel terzo alto meno terzo basso. Il p si calcola altrove."""
    a, b = s > 0, s < 0
    return (y[a].mean() - y[b].mean() if a.any() and b.any() else np.nan), 1.0


def mondo(arg) -> tuple[dict[int, np.ndarray], pd.Series]:
    """Mercato numero `quale` (None = quello vero): errori della probabilità ufficiale di toccare -10% e letture di V4 rifatte da capo sui suoi prezzi."""
    d, quanti, quale, metodo = arg
    if quale is not None:
        d = F.candele(d, C.tagli(d.index), quanti, quale)
    S, j, P = T.scale(d), T.DISTANZE.index(I.Q.LIVELLO), {}
    for h in TOCCO:
        y, p = T.probabilita(d, h, S)
        P[h] = p[metodo[h]][:, j]
        P[f"errore {h}"] = y[:, j] - P[h]
    X = I.Q.variabili(d)
    r = I.Q.letture(d, X, {h: P[h] for h in I.Q.ORIZZONTI}, sum(I.Q.FAMIGLIE.values(), []), differenza)
    return {h: P[f"errore {h}"].astype(np.float32) for h in TOCCO}, r.set_index(CHIAVE)["alto_meno_basso"]


def letture_v4(serie: list[pd.Series], pubblicate: pd.DataFrame) -> pd.DataFrame:
    """Le 78 letture singole di V4 contro mercati finti con gli indicatori di prezzo ricalcolati. Due code."""
    D = pd.concat(serie, axis=1)
    if D.iloc[:, 0].isna().any() or len(D) != len(pubblicate):
        raise ValueError("Letture diverse da quelle di V4")
    m, s = D.iloc[:, 1:].mean(axis=1), D.iloc[:, 1:].std(axis=1, ddof=0)       # un mondo finto può non avere giorni in un terzo: per quella lettura non conta
    Z = D.sub(m, axis=0).div(s, axis=0).abs()
    r = pubblicate.set_index(CHIAVE)[["alto_meno_basso", "p", "p_holm"]].add_suffix("_v4").join(D.iloc[:, 0].rename("alto_meno_basso")).join(m.rename("media_finti")).join(s.rename("dispersione_finti"))
    r["p"] = (1 + (Z.iloc[:, 1:].ge(Z.iloc[:, 0], axis=0)).sum(axis=1)) / (1 + D.iloc[:, 1:].notna().sum(axis=1))
    r["p_corretto"] = F.corretto(Z.iloc[:, 0], Z.iloc[:, 1:].max().to_numpy())
    return r.reset_index()


def taratura(arg) -> dict:
    """Un mercato senza direzione trattato come vero: quanto spesso il metodo grida al risultato? Indicatori singoli, coppie e famiglie."""
    d, grezzi, quanti, quale, h, arena, mondi = arg
    f = F.candele(d, C.tagli(d.index), quanti, quale, seme=F.SEME + 1)
    o = C.direzione(f, I.tabella(f, grezzi), h, arena, mondi=mondi, fino_a=2)
    z = o["z_max"]
    r = {"mercato": quale, "arena": arena, "h": h, "indicatori": F.corretto([o["indicatori"]["z"].max()], z["indicatori"])[0], "famiglie": F.corretto([o["famiglie"]["z"].max()], z["famiglie"])[0], "scelte": F.corretto([o["scelte"]["z"].max()], z["scelte"])[0]}
    return r | {"singole_sotto_005": (o["riassunto"]["p_sotto_005"] * o["riassunto"]["combinazioni"]).sum() / o["riassunto"]["combinazioni"].sum()}
