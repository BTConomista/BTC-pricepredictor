"""Backtest V7: controlli aggiunti DOPO aver visto i risultati, per capire se quelli positivi sono veri. Non decidono niente di ciò che il protocollo aveva già fissato.

1. Il modello orario: anno per anno, su altre borse, entrando un'ora dopo, per grado di convinzione, al netto delle commissioni; e la versione ridotta che va dal vivo.
2. I segnali tecnici significativi negli altri mercati: per tipo di mercato, e rifatti senza i cambi.
3. Le gare: frequenze storiche con la loro incertezza.
4. Le fasce di prezzo: simulatore, simulatore allargato, V3, quantili storici.
5. I tocchi: la media tra v4.0 e il simulatore; e chi aveva ragione quando i due vedevano volatilità molto diverse.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import comune as C
import mercati as M
import numpy as np
import ore as O
import ore_vive as OV
import pandas as pd
import prova_simulatore as Q
import simulatore as S

import dati
import statistica as st
import tocchi as T
import volatilita as V

BORSE = {"Bitstamp": "bitstamp_btcusd", "Binance": "binance_btcusdt", "Coinbase": "coinbase_btcusd", "Bitfinex": "bitfinex_btcusd"}
COSTI = (0.0, 0.0002, 0.0005, 0.001)                             # per ogni cambio di posizione da 0 a 1
CAMBI_X = "_X"


# ---------------------------------------------------------------- 1. ore
def orario_nei_dettagli(d: pd.DataFrame, F: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    t, c, tab, conv, net = d.index, d["close"].to_numpy(float), [], [], []
    X = {n: np.log(C.orario(k)["close"].reindex(t)) for n, k in BORSE.items()}
    rb = X["Binance"].ffill().diff().shift(-1).fillna(0).to_numpy()
    dal = np.asarray(t.year >= 2018)
    for modello, Z in (("completo", F), ("dal vivo", OV.ingredienti(d))):
        for h in OV.ORIZZONTI:
            P, base = O.previsioni(t, Z.to_numpy(np.float32), C.dopo(c, h), h)
            for n, l in X.items():
                for rit in (0, 1):
                    r = (l.shift(-h - rit) - l.shift(-rit)).to_numpy()
                    q = np.isfinite(P) & np.isfinite(r)
                    ok, su = pd.Series((P[q] > 0.5) == (r[q] > 0), t[q].year), pd.Series(r[q] > 0, t[q].year)
                    tab += [{"modello": modello, "ore": h, "borsa": n, "ritardo_ore": rit, "anno": a, "casi": len(x), "azzeccate": x.mean(), "sempre_su": y.mean()}
                            for a, x, y in [("tutti", ok, su), *((str(a), ok[ok.index == a], su[su.index == a]) for a in range(2018, 2026))]]
            r = (X["Binance"].shift(-h) - X["Binance"]).to_numpy()
            q, f, z = np.isfinite(P) & np.isfinite(r), np.abs(P - base), np.sign(P - base)
            for lo, hi in ((0, 0.05), (0.05, 0.10), (0.10, 0.15), (0.15, 1)):
                for da in (2018, 2023):
                    k = q & (f >= lo) & (f < hi) & np.asarray(t.year >= da)
                    conv.append({"modello": modello, "ore": h, "distanza_da": lo, "distanza_a": hi, "dal": da, "casi": int(k.sum()), "azzeccate": (z[k] * r[k] > 0).mean(), "guadagno_lordo_pct": 100 * (z[k] * r[k]).mean()})
            for soglia in (0.0, 0.05, 0.10):
                for corto in (True, False):
                    pos = pd.Series(np.where(P > 0.5 + soglia, 1.0, np.where(P < 0.5 - soglia, -1.0 if corto else 0.0, np.nan)), t)[dal].ffill().fillna(0)
                    cambi = pos.diff().abs().fillna(0)
                    v = {"modello": modello, "ore": h, "soglia": soglia, "anche_al_ribasso": corto, "cambi_al_giorno": 24 * cambi.mean()}
                    for k in COSTI:
                        g = pos * rb[dal] - k * cambi
                        g = g.groupby(g.index.floor("D")).sum()
                        v |= {f"annuo_pct_costo_{100 * k:.2f}": 365 * 100 * g.mean(), f"sharpe_costo_{100 * k:.2f}": np.sqrt(365) * g.mean() / g.std()}
                    net.append(v)
    g = pd.Series(rb[dal], t[dal]).groupby(t[dal].floor("D")).sum()
    net.append({"modello": "comprare e tenere", "annuo_pct_costo_0.00": 365 * 100 * g.mean(), "sharpe_costo_0.00": np.sqrt(365) * g.mean() / g.std()})
    return pd.DataFrame(tab), pd.DataFrame(conv), pd.DataFrame(net)


# ---------------------------------------------------------------- 2. altri mercati
def tipo(n: str) -> str:
    return "cambi" if n.endswith(CAMBI_X) else "future" if n.endswith("_F") or n == "DX-Y.NYB" else "indici" if n.startswith("_") or n in ("000001.SS", "FTSEMIB.MI") else "azioni ed ETF"


def senza_cambi(x: pd.DataFrame, nomi: list[str], processi: int = 4) -> tuple[pd.DataFrame, pd.DataFrame]:
    """x: mercati_segnali.csv. I segnali giornalieri che lì superano la correzione, divisi per tipo di mercato; e tutte le prove giornaliere rifatte senza i cambi."""
    _, orizz, passo, lam = M.TEMPI["giornaliere"]
    with ProcessPoolExecutor(processi) as e:
        R = dict(zip(nomi, e.map(M.misura, map(C.mercato, nomi), [orizz] * len(nomi), [passo] * len(nomi), [lam] * len(nomi), chunksize=4)))
    segnali = R[nomi[0]]["nomi"]
    somma = lambda g: {k: np.sum([R[n][k] for n in g], 0) for k in ("S", "casi", "vinti")}  # noqa: E731
    sig = x[(x["gruppo"] == "altri mercati") & (x["p_corretto"] < 0.05)][["segnale", "orizzonte"]]
    per_tipo = []
    for g in ("azioni ed ETF", "indici", "future", "cambi"):
        q = somma([n for n in nomi if tipo(n) == g])
        T = q["S"].sum(0) / np.sqrt((q["S"] ** 2).sum(0))
        per_tipo += [{"segnale": s, "orizzonte": h, "tipo": g, "mercati": sum(tipo(n) == g for n in nomi), "casi": int(q["casi"][i, j]), "azzeccate": q["vinti"][i, j] / max(q["casi"][i, j], 1), "t": T[i, j]}
                     for s, h in sig.itertuples(index=False) for i, j in [(segnali.index(s), orizz.index(h))]]
    q = somma([n for n in nomi if tipo(n) != "cambi"])
    n = q["casi"].ravel()
    y = pd.DataFrame({"segnale": np.repeat(segnali, len(orizz)), "orizzonte": np.tile(orizz, len(segnali)), "casi": n, "azzeccate": q["vinti"].ravel() / np.maximum(n, 1)})
    B = q["S"].reshape(len(q["S"]), -1).copy()
    B[:, n < 30] = 0
    y["t"], y["p"], y["p_corretto"] = C.cambi_di_segno(B)
    chiave = ["segnale", "orizzonte"]
    for g in ("Bitcoin", "altre cripto"):
        y = y.merge(x[(x["gruppo"] == g) & (x["candele"] == "giornaliere")][[*chiave, "t"]].rename(columns={"t": f"t {g}"}), on=chiave, how="left")
    y["regge"] = (y["p_corretto"] < 0.05) & (np.sign(y["t"]) == np.sign(y["t Bitcoin"])) & (np.sign(y["t"]) == np.sign(y["t altre cripto"]))
    return pd.DataFrame(per_tipo), y.sort_values("p_corretto", kind="stable").reset_index(drop=True)


# ---------------------------------------------------------------- 3. gare
def gare(x: pd.DataFrame, B: int = st.REPLICHE) -> pd.DataFrame:
    """x: simulatore_esiti_gare.csv. Quante volte ha vinto il lato alto, con l'intervallo al 95% (blocchi di 13 settimane)."""
    anno, tab = pd.to_datetime(x["partenza"]).dt.year, []
    for g in x.columns[1:]:
        s = (x[g] == 0).astype(float)
        lo, hi = np.quantile(st.medie_bootstrap(s.to_numpy(), 13, B), [0.025, 0.975])
        tab.append({"gara": g, "partenze": len(x), "prima_su": s.mean(), "ic_basso": lo, "ic_alto": hi, "prima_giu": (x[g] == 1).mean(), "nessuno": (x[g] == 2).mean(),
                    **{f"prima_su_{k}": s[(anno >= int(a[:4])) & (anno <= int(k[:2] + k[-2:]))].mean() for k, (a, _) in st.PERIODI.items()}})
    return pd.DataFrame(tab)


# ---------------------------------------------------------------- 4. fasce
def _finali(a) -> np.ndarray:
    d, ore, I = a
    s, out = S.Stato(d, "orario", ore), []
    for i in I:
        p = s.passato(i)
        w = S.con_spinta(S.percorsi(p, 90, 4000, np.random.default_rng([C.SEME, i])), s.spinte(i, 90, p["g"])["storica"])[0]
        out.append(np.sort(w[[6, 29, 89]], 1))
    return np.array(out)


def fasce(d: pd.DataFrame, ore: pd.DataFrame, processi: int = 4) -> pd.DataFrame:
    """Quanto spesso la chiusura cade nella fascia, e punteggio d'intervallo (più basso è meglio). Partenze settimanali; quelle dal 2013 al 2016 servono solo a tarare."""
    t, c = d.index, np.log(d["close"].to_numpy(float))
    I = np.arange(t.searchsorted(pd.Timestamp("2013-06-01", tz="UTC")), len(t) - 90, 7)
    with ProcessPoolExecutor(processi) as e:
        W = np.concatenate(list(e.map(_finali, [(d, ore, J) for J in np.array_split(I, 3 * processi) if len(J)])))
    s = np.sqrt(V.ewma(np.log(d["close"]).diff() ** 2, V.LAMBDA).clip(lower=V.PAVIMENTO) / 365).to_numpy()
    a0, anno, tab = t.searchsorted(pd.Timestamp("2014-01-01", tz="UTC")), t[I].year, []
    for j, h in enumerate((7, 30, 90)):
        y, R = c[I + h] - c[I], C.dopo(d["close"].to_numpy(float), h)
        med = np.median(W[:, j], 1)
        for livello in (0.5, 0.7, 0.9):
            al, F = 1 - livello, {}
            L0, H0 = np.quantile(W[:, j], [al / 2, 1 - al / 2], axis=1)
            F["simulatore"] = L0, H0
            q, lo, hi = np.where(y > med, (y - med) / (H0 - med), (med - y) / (med - L0)), np.full(len(I), np.nan), np.full(len(I), np.nan)
            for k in range(len(I)):
                v = q[:max(0, k - int(np.ceil(h / 7)) + 1)]     # solo esiti già noti
                if len(v) >= 100:
                    f = np.quantile(v, livello)
                    lo[k], hi[k] = med[k] - f * (med[k] - L0[k]), med[k] + f * (H0[k] - med[k])
            F["simulatore allargato"] = lo, hi
            for nome, w in (("V3", s * np.sqrt(h)), ("quantili storici", np.ones(len(c)))):
                z = R / w
                F[nome] = tuple(np.array([np.quantile(z[a0:i - h + 1], [al / 2, 1 - al / 2]) * w[i] if i - h - a0 >= 300 else [np.nan, np.nan] for i in I]).T)
            for nome, (lo, hi) in F.items():
                m = (anno >= 2017) & np.isfinite(lo)
                dentro = (y >= lo) & (y <= hi)
                punti = (hi - lo) + 2 / al * (np.maximum(lo - y, 0) + np.maximum(y - hi, 0))
                tab.append({"giorni": h, "fascia": f"{livello:.0%}", "metodo": nome, "partenze": int(m.sum()), "dentro": dentro[m].mean(),
                            **{f"dentro_{k}": dentro[m & (anno >= int(a[:4])) & (anno <= int(k[:2] + k[-2:]))].mean() for k, (a, _) in st.PERIODI.items()}, "punteggio": punti[m].mean(),
                            "da_pct_mediana": 100 * np.expm1(np.median(lo[m])), "a_pct_mediana": 100 * np.expm1(np.median(hi[m]))})
    return pd.DataFrame(tab)


# ---------------------------------------------------------------- 5. tocchi
def media_dei_tocchi(d: pd.DataFrame, ore: pd.DataFrame, B: int = st.REPLICHE) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Stesse partenze e distanze della prova principale: v4.0, simulatore (volatilità oraria, spinta storica) e la loro media semplice."""
    I, scala = Q.partenze(d.index), T.scale(d)
    X = [T.probabilita(d, h, scala) for h in Q.ORIZZONTI]
    Y = np.stack([x[0][I] for x in X], 1)
    P = {"v4.0": np.stack([x[1][Q.UFFICIALE[h]][I] for h, x in zip(Q.ORIZZONTI, X)], 1), "simulatore": Q.simula(d, ore, "orario", I)["tocchi"][:, S.SPINTE.index("storica")]}
    P["media"] = (P["v4.0"] + P["simulatore"]) / 2
    E = {k: ((p - Y) ** 2).mean(2) for k, p in P.items()}
    tab = pd.DataFrame([{"giorni": h, "metodo": k, "partenze": len(I), "brier": E[k][:, j].mean(), "scarto": T.calibrazione(P[k][:, j], Y[:, j])} for j, h in enumerate(Q.ORIZZONTI) for k in P])
    coppie = (("media", "v4.0"), ("media", "simulatore"), ("simulatore", "v4.0"))
    D = pd.DataFrame({f"{a} contro {b}": (E[b] - E[a]).mean(1) for a, b in coppie}, index=d.index[I])
    return tab, st.tabella(D, 13, B).rename_axis("confronto").reset_index()


def _brevi(a) -> list:
    d, ore, I = a
    s, out = S.Stato(d, "orario", ore), []
    for i in I:
        p = s.passato(i)
        w = S.con_spinta(S.percorsi(p, 14, 4000, np.random.default_rng([C.SEME, i])), s.spinte(i, 14, p["g"])["storica"])
        out.append((p["h"], S.tocchi(w[1], w[2], T.DISTANZE, (1, 3, 7, 14))))
    return out


def disaccordo(d: pd.DataFrame, ore: pd.DataFrame, processi: int = 4) -> pd.DataFrame:
    """Una partenza ogni 2 giorni. Livelli vicini (±5% fino a 3 giorni, ±5 e 10% e +15% dopo): quanto dicono i due metodi e quanto è successo, secondo il rapporto tra volatilità EWMA e del simulatore."""
    t, scala, tab = d.index, T.scale(d), []
    I = np.arange(t.searchsorted(pd.Timestamp("2017-01-01", tz="UTC")), len(t) - 14, 2)
    with ProcessPoolExecutor(processi) as e:
        R = [y for x in e.map(_brevi, [(d, ore, J) for J in np.array_split(I, 4 * processi) if len(J)]) for y in x]
    ew = V.ewma(np.log(d["close"]).diff() ** 2).to_numpy()[I] / 365
    rap, P, lc = np.sqrt(ew / np.array([x[0] for x in R])), np.array([x[1] for x in R]), np.log(d["close"].to_numpy(float))
    for j, g in enumerate((1, 3, 7, 14)):
        y, U = T.probabilita(d, g, scala)
        q = [T.DISTANZE.index(x) for x in ((-0.05, 0.05) if g < 7 else (-0.10, -0.05, 0.05, 0.10, 0.15))]
        z, w = C.dopo(d["close"].to_numpy(float), g), np.sqrt(V.ewma(np.log(d["close"]).diff() ** 2).to_numpy() * g / 365)
        a0 = t.searchsorted(pd.Timestamp("2014-01-01", tz="UTC"))
        F = np.array([np.quantile(z[a0:i - g + 1] / w[a0:i - g + 1], [0.15, 0.85]) * w[i] for i in I])
        dentro = (lc[I + g] - lc[I] >= F[:, 0]) & (lc[I + g] - lc[I] <= F[:, 1])
        for nome, m in (("tutti i giorni", rap > 0), ("EWMA oltre 1,25 volte il simulatore", rap > 1.25), ("EWMA sotto 0,80 volte il simulatore", rap < 0.80)):
            tab.append({"giorni": g, "quando": nome, "partenze": int(m.sum()), "successo": y[I][m][:, q].mean(), "v4.0": U["EWMA"][I][m][:, q].mean(), "simulatore": P[m, j][:, q].mean(),
                        "brier_v4": ((U["EWMA"][I][m] - y[I][m]) ** 2).mean(), "brier_simulatore": ((P[m, j] - y[I][m]) ** 2).mean(), "brier_media": (((U["EWMA"][I][m] + P[m, j]) / 2 - y[I][m]) ** 2).mean(), "dentro_fascia_v3_al_70": dentro[m].mean()})
    return pd.DataFrame(tab)


def main(out: Path, cartella: Path, quali: list[str]) -> None:
    if "ore" in quali:
        d, _, F = O.carica()
        for n, x in zip(("controllo_alberi", "controllo_convinzione", "controllo_costi"), orario_nei_dettagli(d, F)):
            x.to_csv(out / f"{n}.csv", index=False)
    if "mercati" in quali:
        a, b = senza_cambi(pd.read_csv(out / "mercati_segnali.csv"), [n for n in C.altri_mercati() if n not in C.CRIPTO])
        a.to_csv(out / "controllo_tipi_di_mercato.csv", index=False)
        b.to_csv(out / "controllo_senza_cambi.csv", index=False)
        print("senza i cambi:", int((b["p_corretto"] < 0.05).sum()), "sotto 0,05;", int(b["regge"].sum()), "reggono")
    if "gare" in quali:
        gare(pd.read_csv(out / "simulatore_esiti_gare.csv")).to_csv(out / "controllo_gare.csv", index=False)
        d = dati.carica(cartella)
        d.index = d.index.as_unit("ns")
        fasce(d, C.orario()).to_csv(out / "controllo_fasce.csv", index=False)
    if "tocchi" in quali:
        d = dati.carica(cartella)
        d.index = d.index.as_unit("ns")
        a, b = media_dei_tocchi(d, C.orario())
        a.to_csv(out / "controllo_tocchi.csv", index=False)
        b.to_csv(out / "controllo_tocchi_confronti.csv", index=False)
        disaccordo(d, C.orario()).to_csv(out / "controllo_disaccordo.csv", index=False)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--dati", type=Path, required=True)
    a.add_argument("--quali", nargs="+", default=["ore", "mercati", "gare", "tocchi"])
    x = a.parse_args()
    main(x.out, x.dati, x.quali)
