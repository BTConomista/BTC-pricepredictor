"""Backtest V5, aggiunta G: decisa dopo i risultati principali, regole scritte nel protocollo prima di eseguirla. Non promuove niente, serve a capire.

  python scripts/v5/aggiunte.py --dati D --out C [--solo-anni]     # C: cartella nuova fuori dal repository. Con OMP_NUM_THREADS=1

G1: le letture singole e le tre regole economiche di V4 rifatte da capo su 1.000 mercati finti.
G2: quanto aggiunge ogni altra famiglia a ciascun ingrediente, contro la stessa famiglia con le date rimescolate.
G3: ciclo, dollaro e ciclo + dollaro anno per anno. Aggiunto dopo i risultati: la regola pura del ciclo (V3), con e senza gli anni di ribasso.
"""

from __future__ import annotations

import argparse
import itertools
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import combina as C  # noqa: I001  (imposta i percorsi)
import controlli as K5
import esegui_v5 as X5
import finti as F
import indicatori as I
import numpy as np
import pandas as pd

import altri as A4
import cicli as CI
import tocchi as T

ESTERNE = ("geopolitica", "dollaro", "tassi", "liquidità Fed", "posizioni Nasdaq", "posizioni S&P 500", "posizioni oro", "posizioni VIX")      # le famiglie che non dipendono dal prezzo di BTC
COSTI, BLOCCO, QUANTI = (0.001, 0.003), 180, 1000


# ---------------------------------------------------------------- G1
def resa(d: pd.DataFrame) -> pd.Series:
    """Sharpe di ogni regola di V3 meno quello di comprare e tenere, stesso mercato e stesso costo (conto di V4)."""
    c = d["close"].to_numpy()
    r = np.r_[c[1:] / c[:-1] - 1, np.nan]
    v = (d.index >= T.VALUTAZIONE) & np.isfinite(r)
    s = {(k, z): A4.metriche(A4.conto(p[v], r[v], z))["sharpe"] for k, p in A4.posizioni(d).items() for z in COSTI}
    return pd.Series({x: v - s["comprare e tenere", x[1]] for x, v in s.items() if x[0] != "comprare e tenere"})


def rifai(quale: int | None, d: pd.DataFrame, quanti: int, metodo: dict) -> tuple[pd.Series, pd.Series]:
    f = d if quale is None else F.candele(d, C.tagli(d.index), quanti, quale)
    return K5.mondo((f, 1, None, metodo))[1], resa(f)


def economia(serie: list[pd.Series]) -> pd.DataFrame:
    """Una coda: la regola batte comprare e tenere più di quanto capiti quando la direzione è imprevedibile?"""
    D = pd.concat(serie, axis=1)
    x = F.contro_il_caso(D.to_numpy(float), 1e-9)
    r = pd.DataFrame(D.index.tolist(), columns=["regola", "costo_pct"]).assign(sharpe_in_piu=D.iloc[:, 0].to_numpy(), media_finti=D.iloc[:, 1:].mean(axis=1).to_numpy(), finti_95=D.iloc[:, 1:].quantile(0.95, axis=1).to_numpy(), z=x["z"], p=x["p"])
    return r.assign(costo_pct=100 * r["costo_pct"], p_corretto=F.corretto(x["z"], x["z_max"]))


# ---------------------------------------------------------------- G2
def aggiunge(cella: tuple[str, int], d: pd.DataFrame, tab: pd.DataFrame, esterne: dict[str, list[str]], quanti: int = QUANTI) -> dict:
    """Punti di «ingrediente + altra famiglia» meno punti dell'ingrediente da solo. Finti: le righe dell'altra famiglia rimescolate a blocchi, prezzo e ingrediente veri."""
    arena, h = cella
    base, _ = C.colonne(arena)
    nomi, fuori = sum(base.values(), []), sum(esterne.values(), [])
    t, (G, i0), n = d.index, C.ristime(d.index, arena), len(d) - h
    X = I.con_fase(tab, d, h)
    B, E, da = X[nomi].to_numpy(float), X[fuori].to_numpy(float), C.tagli(t)[0]
    if not np.isfinite(E[da:]).all():
        raise ValueError("Una famiglia esterna comincia dopo l'inizio della storia usata")
    colonna = {v: j for j, v in enumerate(nomi + fuori)}
    coppie = sorted(itertools.product(base, esterne), key=lambda x: len(base[x[0]]) + len(esterne[x[1]]))
    gruppi = [(k, np.array([[colonna[v] for v in base[k]]])) for k in base]
    gruppi += [("coppia", np.array([[colonna[v] for v in base[a] + esterne[b]] for a, b in g])) for _, g in itertools.groupby(coppie, key=lambda x: len(base[x[0]]) + len(esterne[x[1]]))]
    Y, G = C.esiti(np.log(d["close"].to_numpy(float))[:, None], h), G[G >= i0]
    K = F.indici(len(d) + 1, [da, len(d)], quanti, F.SEME, BLOCCO)                # stesso rimescolamento per ogni famiglia, orizzonte e arena: si corregge una volta sola
    fam, U = list(base), np.zeros((len(coppie), quanti + 1), np.float32)
    for w in range(quanti + 1):
        p = C.cammina(np.column_stack([B, E if w == 0 else E[K[:, w - 1]]]), Y, gruppi, G, i0, h, da, quante=0)["punti"][:, 0]
        U[:, w] = p[len(fam):] - p[[fam.index(a) for a, _ in coppie]]
        if w == 0:
            veri = p.copy()
    x = F.contro_il_caso(U, h)
    r = pd.DataFrame([{"arena": arena, "h": h, "giorni": n - i0, "ingrediente": a, "con": b, "punti_da_solo": veri[fam.index(a)] / (n - i0), "punti_insieme": veri[len(fam) + j] / (n - i0), "aggiunti": U[j, 0] / (n - i0),
                       "aggiunti_finti_media": U[j, 1:].mean() / (n - i0), "aggiunti_finti_95": np.quantile(U[j, 1:], 0.95) / (n - i0), "z": x["z"][j], "p": x["p"][j]} for j, (a, b) in enumerate(coppie)])
    return {"aggiunge": r, "z_max": {"aggiunge": x["z_max"]}}


def valore_aggiunto(d: pd.DataFrame, tab: pd.DataFrame, esterne: dict[str, list[str]], quanti: int = QUANTI, processi: int = 4) -> pd.DataFrame:
    with ProcessPoolExecutor(processi) as e:
        parti = list(e.map(partial(aggiunge, d=d, tab=tab, esterne=esterne, quanti=quanti), [(a, h) for a in C.ARENE for h in I.ORIZZONTI]))
    return pd.concat([x["aggiunge"] for x in parti], ignore_index=True).assign(p_corretto=lambda r: F.corretto(r["z"], np.max([x["z_max"]["aggiunge"] for x in parti], axis=0)))


# ---------------------------------------------------------------- G3
def anno_per_anno(d: pd.DataFrame, tab: pd.DataFrame, arena: str = "dal 2017") -> pd.DataFrame:
    fam, t, (G, i0), righe = {"ciclo": I.QUATTRO["ciclo"], "dollaro": I.ALTRE["dollaro"]}, d.index, C.ristime(d.index, arena), []
    fam["ciclo + dollaro"] = sum(fam.values(), [])
    for h in I.ORIZZONTI:
        X, y, n = I.con_fase(tab, d, h), C.esiti(np.log(d["close"].to_numpy(float))[:, None], h), len(t) - h
        su = {k: C.cammina(X[v].to_numpy(float), y, [(k, np.arange(len(v))[None, :])], G[G >= i0], i0, h, C.tagli(t)[0], quante=0)["previsioni"][i0:n, 0] > 0.5 for k, v in fam.items()}
        q = pd.DataFrame({"sempre su": y[i0:n, 0] > 0.5} | {k: v == (y[i0:n, 0] > 0.5) for k, v in su.items()} | {f"quota_giu {k}": ~v for k, v in su.items()}).astype(float)
        a = q.groupby(t[i0:n].year).agg(["mean"]).droplevel(1, axis=1)
        righe.append(pd.concat([a.rename_axis("anno").reset_index(), q.mean().to_frame().T.assign(anno="tutti")]).assign(h=h))
    return pd.concat(righe, ignore_index=True)[["h", "anno", *q.columns]]


def regola_del_ciclo(d: pd.DataFrame) -> pd.DataFrame:
    """La regola congelata in v3.0 (segno medio dei cicli passati alla stessa distanza dall'halving) anno per anno, e senza gli anni di ribasso."""
    t, lc, i0, righe = d.index, np.log(d["close"].to_numpy()), C.riga(d.index, "2017-01-01"), []
    for h in (90, 180, 365):
        n = len(t) - h
        su, p, a = lc[h:] > lc[:-h], CI.analogo(lc, t, h)[:n] >= 0, t[:n].year
        q = np.arange(n) >= i0
        for nome, m in [(str(x), a == x) for x in sorted(set(a[q]))] + [("tutti", q), ("senza 2022", a != 2022), ("senza 2018 e 2022", ~np.isin(a, (2018, 2022)))]:
            m = m & q
            righe.append({"h": h, "anni": nome, "giorni": int(m.sum()), "sempre_su": su[m].mean(), "regola": (p == su)[m].mean(), "quota_giu": 1 - p[m].mean()})
    return pd.DataFrame(righe)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--dati", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--solo-anni", action="store_true")
    x = a.parse_args()
    d, out, nome = I.dati.carica(x.dati), I.dati.fuori_repo(x.out), "anni" if x.solo_anni else "aggiunte"
    out.mkdir(parents=True, exist_ok=True)
    if (out / f"meta_{nome}.json").exists():
        raise SystemExit("Risultati già presenti: usare una cartella nuova.")
    tab = I.tabella(d, I.grezzi(x.dati))
    if x.solo_anni:
        return X5.scrivi({"dopo_ciclo_dollaro": anno_per_anno(d, tab), "dopo_regola_ciclo": regola_del_ciclo(d)}, out, nome)
    metodo = T.ufficiale(pd.read_csv(X5.V4 / "tocchi.csv"))
    o = {"dopo_aggiunge": valore_aggiunto(d, tab, {k: I.ALTRE[k] for k in ESTERNE}), "dopo_ciclo_dollaro": anno_per_anno(d, tab)}
    with ProcessPoolExecutor(4) as e:
        m = list(e.map(partial(rifai, d=d, quanti=QUANTI, metodo=metodo), (None, *range(QUANTI)), chunksize=8))
    X5.scrivi(o | {"dopo_letture_v4": K5.letture_v4([a for a, _ in m], pd.read_csv(X5.V4 / "quattro_letture.csv")), "dopo_economia_v4": economia([b for _, b in m])}, out, "aggiunte")


if __name__ == "__main__":
    main()
