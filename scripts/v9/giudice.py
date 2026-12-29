"""Backtest V9: un modello che giudica i metodi. Ogni giorno alle 00:00 stima la probabilità che il segnale di un metodo sia giusto nei cinque giorni dopo, e su quella decide quanto budget dargli.

    python scripts/v9/giudice.py --v8 CARTELLA --lavoro CARTELLA

Guarda come è andato il metodo di recente, com'è il mercato e, in una seconda versione, notizie e sentiment. Impara da 2.200 metodi insieme, presi a sorte da tutte le famiglie, e si riaddestra ogni sei mesi sul solo passato.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import contesto as X
import fonti as FO
import giorni as G
import notizie as N
import numpy as np
import pandas as pd
import tutti_i_budget as E

B, T, F = G.B, G.T, np.float32
AVANTI, OGNI, PRIMA = 5, 26 * 7, 52 * 7                                        # giorni da indovinare; ogni quanto si riaddestra; quando si comincia
QUANTI = {"semplici": 1000, "combinazioni": 200, "modelli": 400, "notizie": 200, "ore": 100, "scommesse": 100, "caso_giorni": 200}
GIUDICI = ("alberi", "logistica")
LETTURE = ("tutto se la probabilità supera il 50%", "tutto se supera il solito", "in proporzione: niente al 50%, tutto al 60%", "solo il 20% delle volte più convinte dell'ultimo anno", "Kelly")


def campione(fonte: FO.Fonte, quanti: int, g: np.random.Generator) -> np.ndarray:
    """Un po' da ogni famiglia: a turno, finché ce n'è."""
    code = [g.permutation(i) for i in fonte.gruppi().values()]
    presi: list[int] = []
    for k in range(max(map(len, code))):
        for c in code:
            if k < len(c) and len(presi) < quanti:
                presi.append(int(c[k]))
        if len(presi) >= quanti:
            break
    return np.sort(np.array(presi))


def scelti(b: B.Banco, v8: Path, lavoro: Path) -> FO.Unione:
    g = np.random.default_rng(B.SEME)
    parti = []
    for nome, n in QUANTI.items():
        f = E.apri(nome, b, v8, lavoro)
        parti.append((f, campione(f, n, g)))
    return FO.Unione(parti)


def scorre(x: np.ndarray, n: int | None) -> np.ndarray:
    """Somma degli n giorni prima di ognuno (None: tutti)."""
    c = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(x, axis=0, dtype=float)])
    t = np.arange(len(x))
    return c[t] - c[np.maximum(0, t - n) if n else 0 * t]


def passato(d: dict[str, np.ndarray], costo: float = B.COSTO) -> dict[str, np.ndarray]:
    """Che cosa si sa di ogni metodo alle 00:00: (giorni, metodi)."""
    ep = np.vstack([np.zeros((1, d["e"].shape[1])), d["e"][:-1]])
    n = d["g"] - costo * (np.abs(d["s"] - ep) + d["u"])
    viva = (np.abs(d["x"]) > 1e-6) | (d["u"] > 1e-6)
    o = {}
    for k in (7, 30, 90, 365):
        o[f"risultato in {k} giorni"] = scorre(n, k) / np.sqrt(scorre(n ** 2, k) + 1e-9)
    for k in (90, 365):
        a = scorre(viva, k)
        o[f"giorni azzeccati in {k} giorni"] = (scorre(viva & (n > 0), k) + 15) / (a + 30)
    c = np.cumsum(np.log(np.maximum(0.05, 1 + n)), axis=0)
    c = np.vstack([np.zeros((1, c.shape[1])), c[:-1]])
    o["distanza dal massimo"] = c - np.maximum.accumulate(c, axis=0)
    s = np.sign(d["s"])
    nuova = np.vstack([np.ones((1, s.shape[1]), bool), (s[1:] != np.sign(d["e"][:-1])) | (d["u"][:-1] > 1e-6)])
    i = np.maximum.accumulate(np.where(nuova, np.arange(T)[:, None], 0), axis=0)
    o["da quanto dura la giocata"] = np.log1p(np.arange(T)[:, None] - i)
    o["come va la giocata"] = c - np.take_along_axis(c, i, axis=0)
    t = np.arange(1, T + 1)[:, None]
    o["quanto sta comprato di solito"] = scorre(d["x"], None) / t
    o["quanto investe di solito"] = scorre(np.abs(d["x"]), None) / t
    o["quante giocate fa"] = np.log1p(365 * scorre(nuova, None) / t)
    o["lato"] = s
    return {k: v.astype(F) for k, v in o.items()}


def mondo(b: B.Banco, lavoro: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Il mercato e, a parte, notizie e sentiment. Le colonne che dicono da che parte stare si moltiplicano poi per il lato del metodo."""
    t = X.griglia()
    k = slice(int(t.get_loc(B.DA)), None)
    lc = pd.Series(np.log(b.ore["close"].reindex(t).ffill().to_numpy(float)))
    vol = lc.diff().rolling(30).std()
    nomi, su, _, _ = X.carica(lavoro)
    c = lambda n: su[:, nomi.index(n)]  # noqa: E731
    M = pd.DataFrame({f"verso: {n} giorni": (lc.diff(n) / (vol * np.sqrt(n))).to_numpy()[k] for n in (1, 7, 30, 90)})
    M["verso: media di 200 giorni"] = ((lc - np.log(np.exp(lc).rolling(200).mean())) / vol).to_numpy()[k] / 10
    M["quanto si muove"] = X.posto(vol)[k]
    M["VIX"] = c("mercato: meno budget quando la borsa ha paura (15 diviso VIX)")
    M["verso: funding"] = 2 * c("mercato: contro la folla dei futures (funding)") - 1
    D = N.tabella(t)[0]
    S = pd.DataFrame({"verso: Fear & Greed": 2 * c("notizie e sentiment: Fear & Greed: con la folla") - 1, "verso: tono delle notizie": 2 * c("notizie e sentiment: titoli delle notizie: con il tono") - 1,
                      "verso: umore dei social": 2 * c("notizie e sentiment: social: con l'umore") - 1, "verso: giornali di economia": 2 * c("notizie e sentiment: giornali di economia: con il tono") - 1,
                      "verso: piccoli investitori": 1 - 2 * c("notizie e sentiment: contro i piccoli investitori (AAII)"), "incertezza": c("notizie e sentiment: più budget con politica, guerre e dazi incerti"),
                      "post di Trump": np.log1p(D["post di Trump, tutti"].fillna(0).to_numpy()[k]), "verso: tono sui dazi": 2 * X.posto(D["tono quando si parla di Trump e dazi, media di 7 giorni"])[k] - 1})
    return M, S


def _giudica(arg):
    """Un addestramento: su tutto il passato già noto, poi la probabilità per i sei mesi dopo."""
    warnings.simplefilter("ignore")
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    chi, a, f = arg
    A, y = _d["A"][f], _d["y"]
    righe = np.arange(30, a - AVANTI + 1, AVANTI)                              # un giorno ogni cinque: esiti che non si accavallano, tutti già noti il giorno a
    m = _d["vivo"][righe]
    Z, w = A[righe][m], y[righe][m]
    M = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=2000, l2_regularization=100, random_state=B.SEME) if chi == "alberi" else make_pipeline(StandardScaler(), LogisticRegression(C=0.01, max_iter=200))
    M.fit(Z, w)
    s = slice(a, min(T, a + OGNI))
    v = _d["vivo"][s]
    p = np.full(v.shape, np.nan, F)
    p[v] = M.predict_proba(A[s][v])[:, 1]
    return chi, f, a, p, float(w.mean())


_d: dict = {}


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--processi", type=int, default=4)
    x = a.parse_args()
    b = B.Banco(B.C.orario())
    U = scelti(b, x.v8, x.lavoro)
    d = {k: [] for k in FO.CAMPI}
    for i in np.array_split(np.arange(len(U)), max(1, len(U) // 256)):
        U.prepara(i)
        for k, v in U.blocco(i)[0].items():
            d[k].append(v)
    d = {k: np.concatenate(v, axis=1) for k, v in d.items()}
    P, (M, S) = passato(d), mondo(b, x.lavoro)
    lato = P["lato"]
    lc = np.log(b.ore["close"].reindex(pd.date_range(B.DA, B.FINE, freq="D")).to_numpy(float))
    dopo = np.r_[lc[AVANTI:] - lc[:-AVANTI], np.zeros(AVANTI)][:T]
    colonne = lambda D: [(lato * D[c].to_numpy(F)[:, None] if c.startswith("verso") else np.repeat(D[c].to_numpy(F)[:, None], lato.shape[1], 1)) for c in D]  # noqa: E731
    base = [*P.values(), *colonne(M)]
    _d.update(A={"mercato": np.stack(base, axis=2), "mercato e notizie": np.stack([*base, *colonne(S)], axis=2)}, y=(lato * dopo[:, None] > 0).astype(np.int8), vivo=lato != 0)
    lavori = [(chi, t, f) for t in range(PRIMA, T, OGNI) for f in ("mercato e notizie", "mercato") for chi in GIUDICI]
    p = {(chi, f): np.full(lato.shape, np.nan, F) for chi in GIUDICI for f in ("mercato", "mercato e notizie")}
    solito = {k: np.full(T, np.nan) for k in p}
    import multiprocessing
    with ProcessPoolExecutor(x.processi, mp_context=multiprocessing.get_context("fork")) as ex:
        for chi, f, t, q, m in ex.map(_giudica, lavori[::-1]):
            p[chi, f][t:t + len(q)], solito[chi, f][t:t + len(q)] = q, m
    vol = pd.Series(np.r_[np.nan, np.diff(lc)]).rolling(30).std().to_numpy()[:T]
    from scipy.special import ndtri
    quote, scheda, pagella = [], [], []
    for (chi, f), q in p.items():
        sa = np.isfinite(q)
        anno = np.array([np.nanquantile(q[max(0, t - 365):t:5], 0.8) if t > PRIMA + 90 else np.nan for t in range(T)])
        with np.errstate(invalid="ignore"):
            L = (q > 0.5, q > solito[chi, f][:, None], np.clip((q - 0.5) / 0.10, 0, 1), q > anno[:, None], np.clip(ndtri(np.clip(q, 0.01, 0.99)) / (vol[:, None] * np.sqrt(AVANTI)), 0, 1))
        ya, fuori = _d["y"][sa], np.arange(T)[:, None].repeat(q.shape[1], 1)[sa] < T - AVANTI
        pagella.append({"giudice": chi, "guarda": f, "giudizi": int(fuori.sum()), "azzeccati": float(((q[sa] > 0.5) == ya)[fuori].mean()), "solito": float(ya[fuori].mean()), "brier": float(((q[sa] - ya)[fuori] ** 2).mean()),
                        "brier_solito": float(((np.broadcast_to(solito[chi, f][:, None], q.shape)[sa] - ya)[fuori] ** 2).mean())})
        for n, v in zip(LETTURE, L):
            v = np.where(sa, np.nan_to_num(v.astype(F)), 0)
            v[:PRIMA] = 1                                                      # nel primo anno non c'è ancora nessun giudizio
            quote.append(v.astype(np.float16))
            scheda.append({"famiglia": f"un modello giudica i metodi: {chi}, guarda {f}", "nome": n, "tipo": n})
    quote.append(np.ones(lato.shape, np.float16))
    scheda.append({"famiglia": "gli stessi metodi, senza giudice", "nome": "sempre", "tipo": "sempre"})
    np.save(x.lavoro / "giudice_quote.npy", np.stack(quote))
    pd.DataFrame(scheda).to_pickle(x.lavoro / "giudice_scheda.pkl")
    pd.DataFrame(pagella).to_csv(x.lavoro / "giudice_pagella.csv", index=False)
    print(pd.DataFrame(pagella).to_string(), flush=True)


if __name__ == "__main__":
    main()
