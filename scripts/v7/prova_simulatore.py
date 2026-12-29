"""Backtest V7, E: il simulatore alla prova, una partenza ogni 7 giorni dal 2017, sempre con i soli dati precedenti."""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import comune as C
import numpy as np
import pandas as pd
import simulatore as S

import dati
import statistica as st
import tocchi as T

DISTANZE = T.DISTANZE
ORIZZONTI = (1, 3, 7, 14, 30, 60, 90)
UFFICIALE = {1: "EWMA", 3: "EWMA", 7: "EWMA", 14: "EWMA", 30: "MEDIA", 60: "FREQ", 90: "FREQ"}      # v4.0
OGGI = 48724.03                                                  # ultimo prezzo alle 21:41 UTC del 28/12/2026
GARE = {f"{a} o {b}": (a * 1000 / OGGI - 1, b * 1000 / OGGI - 1) for a, b in ((45, 55), (40, 55), (45, 60), (40, 60))}
DIREZIONI, LUNGHE = (7, 30, 90), (180, 365)
QUANTILI = (0.05, 0.15, 0.25, 0.50, 0.75, 0.85, 0.95)
DA, PASSO, TEMPO, PERCORSI = "2017-01-01", 7, 90, 4000
FASCE = {"50%": (0.25, 0.75), "70%": (0.15, 0.85), "90%": (0.05, 0.95)}


def partenze(t: pd.DatetimeIndex, tempo: int = TEMPO) -> np.ndarray:
    return np.arange(t.searchsorted(pd.Timestamp(DA, tz="UTC")), len(t) - tempo, PASSO)


def scala_opzioni(s: S.Stato, dvol: pd.Series) -> np.ndarray:
    """Quanto alzare o abbassare la volatilità simulata perché i prossimi 30 giorni valgano quanto dicono le opzioni, corretto per il loro errore medio passato."""
    v = (dvol.reindex(s.t).to_numpy() / 100) ** 2 / 365
    vera = pd.Series(s.r ** 2)[::-1].rolling(30).mean()[::-1].shift(-1).to_numpy()
    out = np.full(len(v), np.nan)
    for i in range(len(v)):
        q = np.isfinite(v[:max(i - 29, 0)]) & np.isfinite(vera[:max(i - 29, 0)])
        if q.sum() >= 180 and np.isfinite(v[i]):
            g = s.scelta(i)
            f, L, h = S.GRIGLIA_F[g], s.L[i], s.h[i + 1, g]
            out[i] = v[i] * vera[:i - 29][q].mean() / v[:i - 29][q].mean() / (L + (h - L) * (1 - f ** 30) / (30 * (1 - f)))
    return out


def _pezzo(arg) -> dict:
    """Tutte le probabilità per un gruppo di partenze."""
    d, ore, quale, dvol, I, giorni, quanti = arg
    s = S.Stato(d, "orario" if quale == "opzioni" else quale, ore)
    scala = scala_opzioni(s, dvol) if quale == "opzioni" else np.ones(len(d))
    out = {"tocchi": [], "gare": [], "su": [], "quantili": []}
    for i in I:
        p = s.passato(i)
        x = S.percorsi(p, giorni, quanti, np.random.default_rng([C.SEME, i]), scala[i] if np.isfinite(scala[i]) else 1.0)
        th = s.spinte(i, giorni, p["g"])
        W = {k: S.con_spinta(x, v) for k, v in th.items()}
        if giorni == TEMPO:
            out["tocchi"].append([S.tocchi(W[k][1], W[k][2], DISTANZE, ORIZZONTI) for k in S.SPINTE])
            out["gare"].append([[S.gara(W[k][1], W[k][2], W[k][3], *g) for g in GARE.values()] for k in S.SPINTE])
            out["quantili"].append([[np.quantile(W[k][0][h - 1], QUANTILI) for h in DIREZIONI] for k in S.SPINTE])
        out["su"].append([[(W[k][0][h - 1] > 0).mean() for h in (DIREZIONI if giorni == TEMPO else LUNGHE)] for k in S.SPINTE])
    return {k: np.array(v) for k, v in out.items() if v}


def simula(d: pd.DataFrame, ore: pd.DataFrame, quale: str, I: np.ndarray, dvol=None, giorni: int = TEMPO, quanti: int = PERCORSI, processi: int = 4) -> dict:
    with ProcessPoolExecutor(processi) as e:
        R = list(e.map(_pezzo, [(d, ore, quale, dvol, J, giorni, quanti) for J in np.array_split(I, processi * 3) if len(J)]))
    return {k: np.concatenate([r[k] for r in R]) for k in R[0]}


def esiti_gare(d: pd.DataFrame, ore: pd.DataFrame, I: np.ndarray) -> np.ndarray:
    """0 prima sopra, 1 prima sotto, 2 nessuno, 3 ordine non osservabile (stessa ora). Partenze x gare."""
    H, L, o = np.log(ore["high"].to_numpy(float)), np.log(ore["low"].to_numpy(float)), ore.index
    Y = np.empty((len(I), len(GARE)), int)
    for j, i in enumerate(I):
        a = o.searchsorted(d.index[i], side="right")
        q = slice(a, a + TEMPO * 24)
        if len(H[q]) < TEMPO * 24:
            raise ValueError("Finestra oraria incompleta")
        p = np.log(d["close"].iloc[i])
        for k, (giu, su) in enumerate(GARE.values()):
            s, z = S.primo((H[q] >= p + np.log1p(su))[:, None])[0], S.primo((L[q] <= p + np.log1p(giu))[:, None])[0]
            Y[j, k] = 2 if s == z == TEMPO * 24 else 3 if s == z else 0 if s < z else 1
    return Y


def perdita_log(p: np.ndarray, quanti: int = PERCORSI) -> np.ndarray:
    """-log della probabilità data all'esito vero, mai infinita: il simulatore non distingue sotto mezzo percorso."""
    return -np.log((p * quanti + 0.5) / (quanti + 1))


def perdite_spinta(R: dict, Yg: np.ndarray, r: np.ndarray) -> np.ndarray:
    """Partenze x spinte x bersagli (4 gare, 3 direzioni)."""
    n, K = len(Yg), len(S.SPINTE)
    out = np.full((n, K, len(GARE) + len(DIREZIONI)), np.nan)
    for j in range(len(GARE)):
        ok = Yg[:, j] < 3
        out[ok, :, j] = perdita_log(R["gare"][ok, :, j][np.arange(ok.sum()), :, Yg[ok, j]])
    for j in range(len(DIREZIONI)):
        p = R["su"][:, :, j]
        out[:, :, len(GARE) + j] = perdita_log(np.where(r[:, [j]] > 0, p, 1 - p))
    return out


def main(out: Path, cartella: Path, file_dvol: Path | None, B: int = st.REPLICHE) -> None:
    out.mkdir(parents=True, exist_ok=True)
    d, ore = dati.carica(cartella), C.orario()
    d.index = d.index.as_unit("ns")
    I, t = partenze(d.index), d.index
    scala, V4 = T.scale(d), {}
    for h in ORIZZONTI:
        y, P = T.probabilita(d, h, scala)
        V4[h] = (y[I], {k: P[k][I] for k in ("FREQ", UFFICIALE[h])})
    Y = np.stack([V4[h][0] for h in ORIZZONTI], 1)               # partenze x orizzonti x distanze
    U = np.stack([V4[h][1][UFFICIALE[h]] for h in ORIZZONTI], 1)
    Q = np.stack([V4[h][1]["FREQ"] for h in ORIZZONTI], 1)
    R = {m: simula(d, ore, m, I) for m in S.MISURE}
    st_ = S.SPINTE.index("storica")
    brier = lambda P: ((P - Y) ** 2).mean(2)  # noqa: E731       partenze x orizzonti
    E = {"v4.0": brier(U), "conteggio": brier(Q), **{m: brier(R[m]["tocchi"][:, st_]) for m in S.MISURE}}

    # scelta della volatilità
    D = pd.DataFrame({m: (E["v4.0"] - E[m]).mean(1) for m in S.MISURE}, index=t[I])
    x = st.tabella(D, 13, B).rename_axis("misura").reset_index()
    x["p_holm"] = st.holm(x["p"])
    x["brier"], x["brier_v4"] = [E[m].mean() for m in x["misura"]], E["v4.0"].mean()
    x["sostituisce_v4"] = (x["p_holm"] < 0.05) & (x[[f"diff_{k}" for k in st.PERIODI]] > 0).all(axis=1)
    x.to_csv(out / "simulatore_volatilita.csv", index=False)
    vince = x.loc[x["brier"].idxmin(), "misura"]
    tab = []
    for m, e in E.items():
        for j, h in enumerate(ORIZZONTI):
            P = {"v4.0": U, "conteggio": Q}.get(m)
            P = R[m]["tocchi"][:, st_, j] if P is None else P[:, j]
            tab.append({"metodo": m, "giorni": h, "partenze": len(I), "brier": e[:, j].mean(), "errore_tolto_al_conteggio": 1 - e[:, j].mean() / E["conteggio"][:, j].mean(), "scarto": T.calibrazione(P, Y[:, j]),
                        **{f"scarto_{k}": T.calibrazione(P[q], Y[q, j]) for k, (a, b) in st.PERIODI.items() for q in [(t[I] >= pd.Timestamp(a, tz="UTC")) & (t[I] < pd.Timestamp(b, tz="UTC"))]}})
    pd.DataFrame(tab).to_csv(out / "simulatore_tocchi.csv", index=False)

    # scelta della spinta, con la volatilità che vince
    c = np.log(d["close"].to_numpy(float))
    r = np.column_stack([c[I + h] - c[I] for h in DIREZIONI])
    Yg = esiti_gare(d, ore, I)
    W = perdite_spinta(R[vince], Yg, r)
    tot = np.nanmean(W, 2)
    D = pd.DataFrame({k: tot[:, st_] - tot[:, j] for j, k in enumerate(S.SPINTE) if k != "storica"}, index=t[I])
    y = st.tabella(D, 13, B).rename_axis("spinta").reset_index()
    y["p_holm"] = st.holm(y["p"])
    y["meglio_sempre"] = (y[[f"diff_{k}" for k in st.PERIODI]] > 0).all(axis=1)
    y["sostituisce_storica"] = (y["p_holm"] < 0.05) & y["meglio_sempre"]
    y.to_csv(out / "simulatore_spinte.csv", index=False)
    nomi, tab = [*GARE, *(f"direzione {h} giorni" for h in DIREZIONI)], []
    for j, k in enumerate(S.SPINTE):
        for b, n in enumerate(nomi):
            v = {"spinta": k, "bersaglio": n, "perdita": np.nanmean(W[:, j, b])}
            if b < len(GARE):
                p, ok = R[vince]["gare"][:, j, b], Yg[:, b] < 2
                v |= {"casi": int(ok.sum()), "nessuno": (Yg[:, b] == 2).mean(), "ordine_ignoto": (Yg[:, b] == 3).mean(), "previsto_sopra": (p[ok, 0] / p[ok, :2].sum(1)).mean(), "successo_sopra": (Yg[ok, b] == 0).mean(), "azzeccate": ((p[ok, 0] > p[ok, 1]) == (Yg[ok, b] == 0)).mean()}
            else:
                p, su = R[vince]["su"][:, j, b - len(GARE)], r[:, b - len(GARE)] > 0
                v |= {"casi": len(su), "previsto_sopra": p.mean(), "successo_sopra": su.mean(), "azzeccate": ((p > 0.5) == su).mean()}
            tab.append(v)
    pd.DataFrame(tab).to_csv(out / "simulatore_bersagli.csv", index=False)
    pd.DataFrame(np.column_stack([np.tile(t[I].strftime("%Y-%m-%d"), 1), Yg]), columns=["partenza", *GARE]).to_csv(out / "simulatore_esiti_gare.csv", index=False)

    # affidabilità delle gare e degli intervalli
    tab, cop = [], []
    for j, k in enumerate(S.SPINTE):
        for b, n in enumerate(GARE):
            ok = Yg[:, b] < 2
            p = R[vince]["gare"][ok, j, b]
            q, y1 = p[:, 0] / p[:, :2].sum(1), Yg[ok, b] == 0
            f = pd.cut(q, np.arange(0, 1.01, 0.1))
            tab += [{"spinta": k, "gara": n, "il_modello_dice": str(z), "casi": len(v), "previsto": q[v].mean(), "successo": y1[v].mean()} for z, v in pd.Series(np.arange(len(q))).groupby(f, observed=True)]
        for b, h in enumerate(DIREZIONI):
            q = R[vince]["quantili"][:, j, b]
            for n, (a, z) in FASCE.items():
                dentro = (r[:, b] >= q[:, QUANTILI.index(a)]) & (r[:, b] <= q[:, QUANTILI.index(z)])
                cop.append({"spinta": k, "giorni": h, "intervallo": n, "dentro": dentro.mean(), **{x_: dentro[(t[I] >= pd.Timestamp(a_, tz="UTC")) & (t[I] < pd.Timestamp(b_, tz="UTC"))].mean() for x_, (a_, b_) in st.PERIODI.items()},
                            "ampiezza_media": np.expm1(np.median(q[:, QUANTILI.index(z)] - q[:, QUANTILI.index(a)]))})
    pd.DataFrame(tab).to_csv(out / "simulatore_affidabilita.csv", index=False)
    pd.DataFrame(cop).to_csv(out / "simulatore_intervalli.csv", index=False)

    # opzioni, dal 2022
    if file_dvol:
        v = C.leggi(file_dvol, "date")
        v = pd.Series(v["close"].to_numpy(float), pd.to_datetime(v["available_at"], utc=True).dt.as_unit("ns"))
        J = I[t[I] >= pd.Timestamp("2022-01-01", tz="UTC")]
        O = simula(d, ore, "opzioni", J, v)
        q, y2 = np.isin(I, J), Y[np.isin(I, J)]
        e = {"opzioni": ((O["tocchi"][:, st_] - y2) ** 2).mean(2), **{k: E[k][q] for k in E}}
        D = pd.DataFrame({f"{h} giorni": e[vince][:, j] - e["opzioni"][:, j] for j, h in enumerate(ORIZZONTI)} | {"tutti": (e[vince] - e["opzioni"]).mean(1)}, index=t[J])
        z = st.confronto(D, 26, B).rename_axis("orizzonte").reset_index().assign(contro=vince, partenze=len(J))
        z["brier_opzioni"], z["brier_senza"] = [*e["opzioni"].mean(0), e["opzioni"].mean()], [*e[vince].mean(0), e[vince].mean()]
        z.to_csv(out / "simulatore_opzioni.csv", index=False)

    # sei mesi e un anno: solo descrittivo
    K = partenze(d.index, max(LUNGHE))
    G = simula(d, ore, vince, K, giorni=max(LUNGHE), quanti=1500)
    tab = []
    for j, k in enumerate(S.SPINTE):
        for b, h in enumerate(LUNGHE):
            p, su = G["su"][:, j, b], c[K + h] > c[K]
            tab.append({"spinta": k, "giorni": h, "partenze": len(K), "previsto": p.mean(), "successo": su.mean(), "azzeccate": ((p > 0.5) == su).mean(), "perdita": perdita_log(np.where(su, p, 1 - p), 1500).mean()})
    pd.DataFrame(tab).to_csv(out / "simulatore_lungo.csv", index=False)
    print("volatilità:", vince, "| spinte che sostituiscono la storica:", list(y.loc[y["sostituisce_storica"], "spinta"]))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--dati", type=Path, required=True)
    a.add_argument("--dvol", type=Path)
    main(**{{"dati": "cartella", "dvol": "file_dvol"}.get(k, k): v for k, v in vars(a.parse_args()).items()})
