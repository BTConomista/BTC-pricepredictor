"""Backtest V9: le probabilità di salita di tutti i modelli da V3 a V8, giorno per giorno, e i 16 modi di trasformarle in budget.

    python scripts/v9/pronostici.py ml|ml_notizie|insiemi|combinazioni|regole3|modelli3|logistiche4|oracoli|ore --v8 CARTELLA --v6 CARTELLA --lavoro CARTELLA

Ogni modello è rifatto con il suo codice originale, sul solo passato, e questa volta si salva la probabilità, non solo il verso. Ogni gruppo di modelli diventa un file: P (giorni x modelli) = probabilità che tra h giorni il prezzo sia più alto;
S = quella «solita», cioè la frequenza nel passato su cui il modello ha imparato; una scheda con famiglia, nome e orizzonte h.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import pickle
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import giorni as G
import numpy as np
import pandas as pd

import apprendimento as A

B, F = G.B, np.float32
N = B.SETTIMANE * 7
ORIZZONTI_V6 = (7, 14, 30, 60, 90)


def salva(out: Path, nome: str, P: np.ndarray, S: np.ndarray, scheda: pd.DataFrame) -> None:
    """S può avere una colonna sola, se la frequenza solita è la stessa per tutti."""
    if P.shape[1] != len(scheda) or S.shape not in (P.shape, (len(P), 1)):
        raise ValueError("Forme disallineate")
    np.save(out / f"p_{nome}_P.npy", P.astype(F))
    np.save(out / f"p_{nome}_S.npy", S.astype(F))
    scheda.reset_index(drop=True).to_pickle(out / f"p_{nome}.pkl")
    print(nome, P.shape, "coperti", round(float(np.isfinite(P[-1000:]).mean()), 3), flush=True)


def carica(out: Path, nome: str) -> tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    s = pd.read_pickle(out / f"p_{nome}.pkl")
    if (out / f"p_{nome}.npz").exists():
        z = np.load(out / f"p_{nome}.npz")
        return z["P"], z["S"], s
    return np.load(out / f"p_{nome}_P.npy", mmap_mode="r"), np.load(out / f"p_{nome}_S.npy", mmap_mode="r"), s


# ---------------------------------------------------------------- V8: 15 algoritmi, giornalieri
def cammina(Z: np.ndarray, y: np.ndarray, h: int, inizio: int, fine: int, finestra: int | None, modello, ogni: int) -> tuple[np.ndarray, np.ndarray]:
    """Come `apprendimento.cammina`, ma tiene la probabilità e la frequenza solita invece della sola differenza."""
    p, base = np.full(len(y), np.nan), np.full(len(y), np.nan)
    for a in range(inizio, fine, ogni):
        i = slice(max(0, a - h - finestra) if finestra else 0, a - h + 1)
        Zi, yi = Z[i], y[i]
        if len(yi) < A.PRONTO or yi.min() == yi.max():
            continue
        m = modello().fit(Zi, yi)
        z = Z[a:min(a + ogni, fine)]
        base[a:a + len(z)] = yi.mean()
        p[a:a + len(z)] = m.predict_proba(z)[:, 1] if hasattr(m, "predict_proba") else yi.mean() + np.tanh(m.decision_function(z)) * 0.1
    return p[inizio:fine], base[inizio:fine]


def _ml(arg):
    Z, r, t0, t1, insieme, h, nome_f, finestra = arg
    warnings.simplefilter("ignore")
    y = (r > 0).astype(int)
    return [((f"{nome} su {insieme}, a {h} giorni, {nome_f}", h), *cammina(Z, y, h, t0, t1, finestra, m, ogni)) for nome, (m, ogni) in A.modelli().items()]


def con_notizie(T: pd.DataFrame, insiemi: dict[str, list[str]]) -> tuple[pd.DataFrame, dict[str, list[str]]]:
    """Le serie di notizie, sentiment e politica dentro gli stessi 15 algoritmi: da sole, con il prezzo, con tutto il resto. Restano fuori le serie riviste in seguito; delle più rumorose si usa la media di 7 giorni."""
    import notizie as NO
    D, riviste = NO.tabella(T.index)
    lisce = {k for k in D if f"{k}, media di 7 giorni" in D and k not in ("tono", "tono su Bitcoin")}
    D = A.posto(D[[k for k in D if not riviste[k] and k not in lisce]]).add_prefix("notizie: ")
    T = pd.concat([T, D], axis=1).replace([np.inf, -np.inf], 0.0).fillna(0.0)
    return T, {"solo notizie": list(D), "prezzo e notizie": insiemi["prezzo"] + list(D), "tutto e notizie": insiemi["tutto"] + list(D)}


def ml(b: B.Banco, T: pd.DataFrame, insiemi: dict[str, list[str]], processi: int, famiglia: str = "apprendimento automatico") -> tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    c = b.ore["close"].reindex(T.index).to_numpy(float)
    i0 = T.index.get_loc(B.DA)
    lavori = [(T[col].to_numpy(F), np.r_[np.log(c[h:] / c[:-h]), np.zeros(h)], i0, i0 + N, k, h, n, f) for h in A.ORIZZONTI for k, col in insiemi.items() for n, f in A.FINESTRE.items()]
    lavori.sort(key=lambda x: -x[0].shape[1])
    righe = []
    with ProcessPoolExecutor(processi) as ex:
        for k, x in enumerate(ex.map(_ml, lavori)):
            righe += x
            print(k + 1, "di", len(lavori), flush=True)
    return np.column_stack([p for _, p, _ in righe]), np.column_stack([s for *_, s in righe]), pd.DataFrame([k for k, *_ in righe], columns=["nome", "h"]).assign(famiglia=famiglia)


# ---------------------------------------------------------------- V8: modelli già addestrati, e modelli a ore di V7 e V8
def solita(su: np.ndarray, h: int) -> np.ndarray:
    """Quante volte finora il prezzo è salito in h candele: solo esiti già noti."""
    return pd.Series(np.asarray(su, float)).expanding().mean().shift(h).to_numpy()


def oracoli(b: B.Banco, v8: Path) -> tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    """Questi modelli danno il movimento mediano previsto. Diviso per la volatilità degli ultimi 30 giorni diventa una probabilità (curva normale)."""
    from scipy.special import ndtr
    t = pd.date_range(A.INIZIO, B.FINE, freq="D")
    c = np.log(b.ore["close"].reindex(t).to_numpy(float))
    vol = pd.Series(c).diff().rolling(30).std().to_numpy()
    q = slice(t.get_loc(B.DA), len(t) - 1)
    P, S, righe = [], [], []
    for f in sorted(v8.glob("oracolo_*.npz")):
        z = np.load(f)
        m, passo = z["mediana"], str(z["passo"])
        for h, x in ([(1, m[::6, 5])] if passo == "4h" else [(h, m[:, h - 1]) for h in (1, 2, 3, 5, 7)]):      # sulle 4 ore: la previsione delle 00:00, sei candele avanti
            P.append(ndtr(x / (vol[q] * np.sqrt(h))))
            S.append(solita(np.r_[c[h:] > c[:-h], np.zeros(h)], h)[q])
            righe.append((f"{z['nome']} su candele da {passo}, a {h} giorni", h))
    return np.column_stack(P), np.column_stack(S), pd.DataFrame(righe, columns=["nome", "h"]).assign(famiglia="modelli già addestrati")


def _ora(arg):
    """Lo stesso modello a ore di V8: qui si tiene la probabilità invece della posizione."""
    preso, vera = [], A.cammina

    def spia(Z, y, h, inizio, fine, finestra, modello, ogni):
        preso.append(cammina(Z, y, h, inizio, fine, finestra, modello, ogni))
        return np.r_[np.full(inizio, np.nan), preso[0][0] - preso[0][1], np.full(len(y) - fine, np.nan)]
    A.cammina = spia
    try:
        A._ora(arg)
    finally:
        A.cammina = vera
    return preso[0]


def _a_giorni(arg):
    nomi, famiglia, X, r = arg
    return G.a_giorni(X, r, 24), pd.DataFrame({"famiglia": famiglia, "nome": [n for n, _ in nomi], "tipo": [t for _, t in nomi]})


def ore(b: B.Banco, v8: Path, v7: Path, processi: int) -> tuple[dict[str, np.ndarray], pd.DataFrame]:
    """I 25 modelli a ore di V8, i due di V7 e il modello a ore che V8 ha congelato, con le posizioni decise ogni ora."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    T = pd.read_pickle(v8 / "indizi_ore.pkl").loc["2013-06-01":]
    c = b.ore["close"].reindex(T.index).to_numpy(float)
    Z = T.fillna(0.0).to_numpy(F)
    Z[:, [T.columns.get_loc("ora"), T.columns.get_loc("giorno")]] /= 24
    i0, n = T.index.get_loc(B.DA), N * 24
    chi = [(k, h) for k in ("rete neurale", "gradient boosting", "logistica", "analisi discriminante", "Bayes ingenuo") for h in (1, 4, 12, 24, 72)]
    with ProcessPoolExecutor(processi) as ex:
        serie = [(f"{k} sulle ore, a {h} ore", h, *x) for (k, h), x in zip(chi, ex.map(_ora, [(Z, np.r_[np.log(c[h:] / c[:-h]), np.zeros(h)], h, i0, i0 + n, k) for k, h in chi]))]
        griglia = pd.date_range(pd.Timestamp("2011-09-01 01:00", tz="UTC"), B.FINE, freq="h").get_loc(B.DA)
        serie += [(f"modello di V7, a {h} ore", h, *(np.asarray(x, float)[griglia:griglia + n] for x in v)) for h, v in pd.read_pickle(v7).items()]
        chiusure = np.r_[c[i0:i0 + n], b.ore["close"].reindex([B.FINE]).to_numpy(float)]
        vol = pd.Series(np.log(c)).diff().rolling(720).std().to_numpy()[i0:i0 + n]
        lavori = []
        for h in sorted({h for _, h, *_ in serie}):
            q = [x for x in serie if x[1] == h]
            for modo, X in modi(np.column_stack([x[2] for x in q]), np.column_stack([x[3] for x in q]), h, vol, chiusure, 24):
                lavori.append(([(x[0], modo) for x in q], "modelli a ore", X, b.r["1h"]))
        vivo = [("modello a ore di V8", np.load(v8 / "media_vivo.npy")), ("modello a ore di V8, con i parametri vicini", np.load(v8 / "media_vicini.npy"))]
        lavori.append(([(n, "così com'è") for n, _ in vivo], "modello a ore di V8", np.column_stack([x for _, x in vivo]).astype(F), b.r["1h"]))
        fatti = list(ex.map(_a_giorni, lavori))
    return {k: np.concatenate([x[k] for x, _ in fatti], axis=-1) for k in ("g", "x", "u", "s", "e")}, pd.concat([s for _, s in fatti], ignore_index=True)


# ---------------------------------------------------------------- V6: insiemi di tutti gli indicatori
PESO_GARA = 30                                                                 # il peso usato quando V6 fu eseguito (portato a 90 dopo, con i risultati già pubblicati)


def _nome6(k: str, tipo: str, q, arena: str) -> str:
    return k if tipo == "tocco" else f"{k}, a {q} giorni, {arena}" if tipo == "direzione" else f"{k}, {q}, {arena}"


def _insieme(arg):
    """Le previsioni salvate da V6 si fermano h giorni prima della fine, dove l'esito non c'e' ancora. Gli ultimi giorni si aggiungono qui, rifacendo solo le ultime ristime con lo stesso codice.
    arg: cartella di V6, tipo (direzione, gara, tocco), che cosa, da quando."""
    import bersagli as BE
    import esegui_v6 as E6
    import insieme as I6
    import tutti as T6
    f, *quale = arg
    tipo, q, arena = quale
    with open(f / "preparato.pkl", "rb") as x:
        P = pickle.load(x)
    c = next(c for c in (pickle.loads(g.read_bytes()) for g in sorted(f.glob("cella_*.pkl"))) if c["cella"] == (tipo, q, arena))
    d, X, S = P["d"], P["X"], P["S"]
    Y, h, peso, prima = E6.bersaglio({k: v[:, :1] for k, v in P["m"].items()}, P["errori"][..., :1], tipo, q)
    peso = PESO_GARA if tipo == "gara" else peso
    if c["comune"]["indipendenti"] != c["comune"]["giorni"] // peso:
        raise ValueError("Non è il peso usato allora")
    # come in esegui_v6: la fase del ciclo insieme agli altri indicatori, poi si tolgono i doppioni guardando solo gli indicatori
    X = T6.con_fase(X, d, peso)[["fase", *X]]
    S = pd.concat([pd.DataFrame([{"indicatore": "fase", "famiglia": "ciclo", "file": "V3", "di_allora": True, "blocco": "ciclo e modelli di prezzo"}]), S], ignore_index=True)
    S = S.set_index("indicatore")
    uno = c["combinazioni"]
    usati = set(uno.loc[uno["quante_insieme"] == 1, "combinazione"])           # gli indicatori usati allora in questa cella, già senza doppioni
    nomi = [k for k in sorted(X.columns, key=lambda k: not S["di_allora"][k]) if k in usati]
    if len(nomi) != len(usati):
        raise ValueError("Indicatori di V6 non ritrovati")
    gruppi = {k: v for k in T6.BLOCCHI if len(v := np.flatnonzero(S.loc[nomi, "blocco"].to_numpy() == k))}
    i, p = (BE.riga(d.index, x) for x in BE.ARENE[arena])
    n, tutte = len(d), I6.M.ristime
    try:
        I6.M.ristime = lambda *a: (g := np.asarray(tutte(*a)))[max(0, np.searchsorted(g, n - h, side="right") - 2):]
        o, media, a0 = I6.prevedi(X[nomi].to_numpy(float), Y, gruppi, p, i, h, peso, max(BE.riga(d.index, BE.DA), prima), S.loc[nomi, "di_allora"].to_numpy(bool))
    finally:
        I6.M.ristime = tutte
    o |= {f"media: {g}": np.mean(v, axis=0) for g in ("tutto", "solo dati di allora") if (v := [v for k, v in o.items() if k.endswith(f": {g}")])}
    righe, scarto = [], 0.0
    for k, v in o.items():
        vecchia, nuova = np.asarray(c["previsioni insieme"][k], float), media[:, 0] + v[:, 0]
        scarto = max(scarto, np.abs(nuova[:n - h - a0] - vecchia[a0 - i:]).max())
        y = np.r_[vecchia[:a0 - i], nuova]
        righe.append(((_nome6(k, tipo, q, arena), h), pd.Series(y, d.index[i:]), pd.Series(np.r_[c["base"][:a0 - i], media[:, 0]], d.index[i:])))
    print(f"insiemi: {tipo} {q}, {arena}: {len(o)} modelli, {n - h - a0} giorni in comune, scarto massimo {scarto:.5f}", flush=True)
    if scarto > 0.002:
        raise ValueError("Le previsioni rifatte non coincidono con quelle di V6")
    return righe


def _scelte_di(arg):
    """Le medie delle 25 migliori combinazioni, scelte da V6 ogni volta sul passato. Negli ultimi h giorni non ci sono: lì il metodo sta fermo."""
    f, inizio = arg
    with open(f, "rb") as x:
        c = pickle.load(x)
    tipo, q, arena = c["cella"]
    t = pd.date_range(pd.Timestamp(inizio[arena], tz="UTC"), periods=len(c["base"]), freq="D")
    return c["cella"], [((_nome6(k, tipo, q, arena), q if tipo == "direzione" else 0), pd.Series(v, t), pd.Series(c["base"], t)) for k, v in c["previsioni scelte"].items()]


def unisci(righe, famiglia: str, griglia: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray, pd.DataFrame]:
    q = lambda s: s.reindex(griglia).to_numpy(float)  # noqa: E731
    return np.column_stack([q(p) for _, p, _ in righe]), np.column_stack([q(s) for *_, s in righe]), pd.DataFrame([k for k, *_ in righe], columns=["nome", "h"]).assign(famiglia=famiglia)


# ---------------------------------------------------------------- V5: tutte le combinazioni di uno, due, tre indicatori
def _combinazioni(arg):
    import bersagli  # noqa: F401  (mette V5 tra i percorsi)
    import combina as C5
    import indicatori as I5
    f, h, arena = arg
    with open(f / "preparato.pkl", "rb") as x:
        P = pickle.load(x)
    d, S = P["d"], P["S"]
    X = P["X"][S.loc[S["file"] == "V5", "indicatore"]]
    base, altre = C5.colonne(arena)
    nomi = sum((base | altre).values(), [])
    X = I5.con_fase(X, d, h)[nomi]
    t, (giorni, i0) = d.index, C5.ristime(d.index, arena)
    ind = C5.per_indicatore(len(nomi))
    Y = C5.esiti(np.log(d["close"].to_numpy(float))[:, None], h)
    o = C5.cammina(X.to_numpy(float), Y, ind, giorni, i0, h, C5.tagli(t)[0], quante=0)
    k = t.get_indexer(pd.date_range(B.DA, periods=N, freq="D"))
    # la frequenza solita: gli esiti già noti a ogni ristima, dall'inizio della storia
    s, a = np.full(len(t), np.nan), C5.tagli(t)[0]
    for i, j in zip(giorni, np.append(giorni[1:], len(t))):
        s[i:j] = Y[a:i - h + 1, 0].mean()
    p = o["previsioni"][k]
    p[:max(0, i0 - k[0])] = np.nan                                              # prima dell'inizio dell'arena non si valuta
    scheda = pd.DataFrame({"nome": [" + ".join(nomi[v] for v in riga) + f", a {h} giorni, {arena}" for _, q in ind for riga in q], "h": h, "famiglia": [f"combinazioni di indicatori: {g}" for g, q in ind for _ in q]})
    return h, arena, p.astype(F), s[k][:, None].astype(F), scheda


# ---------------------------------------------------------------- V3 e V4
def _v3(arg):
    import condizioni as K3
    import modelli as M3
    import ricerca as R3
    cosa, f, h, finestra, extra = arg
    with open(f / "preparato.pkl", "rb") as x:
        d = pickle.load(x)["d"]
    d = d[d.index >= pd.Timestamp("2011-09-02", tz="UTC")]
    uff = K3.ufficiali(d.index)
    X, c, t, giorni = K3.caratteristiche(d, uff), d["close"].to_numpy(float), d.index, R3.FINESTRE[finestra]
    y = K3.esito(c, h)
    a0 = t.searchsorted(R3.INIZIO)
    solita = pd.Series(np.nan_to_num(y), t).iloc[a0:].expanding().mean().shift(h).reindex(t)
    if cosa == "regole":
        pred, prom, _ = R3.cammina(R3.Conta(K3.condizioni(X).to_numpy(), extra), np.nan_to_num(y), t, h, giorni)
        p = np.where(pred > 0, prom, np.where(pred < 0, 1 - prom, np.nan))
        return [((f"regole da {extra} condizioni, a {h} giorni, {finestra}", h), pd.Series(p, t), solita)]
    col = K3.PER_MODELLI + (K3.PER_MODELLI_UFF if extra else [])
    p = M3.probabilita(X[col].to_numpy(float), np.nan_to_num(y), t, h, giorni)
    return [((f"{n.lower()} V3 su {'prezzo e dati ufficiali' if extra else 'prezzo'}, a {h} giorni, {finestra}", h), pd.Series(p[:, i], t), solita) for i, n in enumerate(M3.NOMI)]


def _v4(arg):
    import cicli as CI
    import condizioni as K3
    import quattro as Q4
    f, h, inizio = arg
    with open(f / "preparato.pkl", "rb") as x:
        P = pickle.load(x)
    d, X = P["d"], P["X"]
    y = K3.esito(d["close"].to_numpy(float), h)
    X = X.assign(fase=CI.analogo(np.log(d["close"].to_numpy(float)), d.index, h).astype(float))
    s = pd.Series(Q4.frequenza(y, h), d.index)
    return [((f"logistica V4 su {n}, a {h} giorni, dal {inizio[:4]}", h), pd.Series(Q4.cammina(X[v], y, h, pd.Timestamp(inizio, tz="UTC")), d.index), s) for n, v in ({"tutto": sum(Q4.FAMIGLIE.values(), [])} | Q4.FAMIGLIE).items()]


# ---------------------------------------------------------------- dalle probabilità al budget: 16 modi
MODI = ("tutto sul lato più probabile", "tutto, rispetto al solito", "solo oltre il 52%", "solo oltre il 55%", "solo oltre il 60%", "solo se si scosta dal solito di 3 punti", "solo se si scosta dal solito di 5 punti",
        "in proporzione: niente al 50%, tutto al 60%", "in proporzione allo scostamento dal solito, tutto a 10 punti", "Kelly", "mezzo Kelly", "un quarto di Kelly", "un decimo di Kelly",
        "in proporzione al posto nell'ultimo anno", "corretta con i risultati passati, in proporzione", "solo il 20% dei giorni più convinti dell'ultimo anno")


def corretta(p: np.ndarray, su: np.ndarray, h: int, minimo: int = 200) -> np.ndarray:
    """Quando finora il modello diceva circa così, quante volte è salito davvero? Gruppi da 5 punti, con 50 giorni di partenza alla frequenza generale; solo esiti già noti (h candele prima)."""
    n, M = p.shape
    out, k = np.full((n, M), np.nan, F), np.clip(np.nan_to_num(p * 20, nan=0).astype(int), 0, 19)
    volte, vinte, tot, vin = np.zeros((20, M)), np.zeros((20, M)), np.zeros(M), np.zeros(M)
    j = np.arange(M)
    for t in range(n):
        if t >= h:
            ok = np.isfinite(p[t - h])
            volte[k[t - h][ok], j[ok]] += 1
            vinte[k[t - h][ok], j[ok]] += su[t - h]
            tot += ok
            vin += ok * su[t - h]
        q = (tot >= minimo) & np.isfinite(p[t])
        if q.any():
            f = vin[q] / tot[q]
            out[t, q] = (vinte[k[t][q], j[q]] + 50 * f) / (volte[k[t][q], j[q]] + 50)
    return out


def modi(P: np.ndarray, S: np.ndarray, h: int, vol: np.ndarray, chiusure: np.ndarray, al_giorno: int = 1):
    """P, S: probabilità e frequenza solita (candele x modelli) dello stesso orizzonte h, in candele. vol: volatilità di una candela, nota alla decisione. chiusure: prezzo a ogni decisione, più l'ultimo.
    Escono 16 posizioni tra -1 e +1. Con un orizzonte lungo, ogni candela decide su 1/h del budget e lo tiene per h candele."""
    from scipy.special import ndtri
    e, d = P - 0.5, P - S
    anno = 365 * al_giorno
    c = np.log(chiusure)
    su = np.r_[(c[h:] > c[:-h]), np.zeros(h)][:len(P)]
    with np.errstate(invalid="ignore"):
        k = ndtri(np.clip(P, 0.01, 0.99)) / (vol[:, None] * np.sqrt(h))
        r = pd.DataFrame(P).rolling(anno, min_periods=anno // 4).rank(pct=True).to_numpy()
        forte = pd.DataFrame(np.abs(d)).rolling(anno, min_periods=anno // 4).rank(pct=True).to_numpy() > 0.8
        g = [np.sign(e), np.sign(d), *(np.sign(e) * (np.abs(e) > q) for q in (0.02, 0.05, 0.10)), *(np.sign(d) * (np.abs(d) > q) for q in (0.03, 0.05)), e / 0.10, d / 0.10, k, k / 2, k / 4, k / 10, 2 * r - 1, (corretta(P, su, h) - 0.5) / 0.10, np.sign(d) * forte]
    for nome, x in zip(MODI, g):
        x = np.clip(np.nan_to_num(x), -1, 1).astype(F)
        if h > 1:
            s = np.cumsum(x, axis=0, dtype=float)
            x = ((s - np.vstack([np.zeros((h, x.shape[1])), s[:-h]])) / h).astype(F)      # nelle prime h candele il resto del budget è fermo
        yield nome, x


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("cosa", choices=["ml", "ml_notizie", "insiemi", "combinazioni", "regole3", "modelli3", "logistiche4", "oracoli", "ore"])
    a.add_argument("--v8", type=Path)
    a.add_argument("--v7", type=Path, help="le probabilità a 1 e 4 ore di V7 (prob.pkl)")
    a.add_argument("--v6", type=Path)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--processi", type=int, default=4)
    x = a.parse_args()
    griglia = pd.date_range(B.DA, periods=N, freq="D")
    corri = lambda f, lavori: [y for z in ProcessPoolExecutor(x.processi).map(f, lavori) for y in z]  # noqa: E731
    if x.cosa in ("ml", "ml_notizie"):
        b = B.Banco(B.C.orario())
        T, insiemi = A.indizi(b.ore)
        if x.cosa == "ml":
            salva(x.lavoro, "ml", *ml(b, T, insiemi, x.processi))
        else:
            salva(x.lavoro, "ml_notizie", *ml(b, *con_notizie(T, insiemi), x.processi, "apprendimento automatico con le notizie"))
    elif x.cosa == "oracoli":
        salva(x.lavoro, "oracoli", *oracoli(B.Banco(B.C.orario()), x.v8))
    elif x.cosa == "ore":
        d, scheda = ore(B.Banco(B.C.orario()), x.v8, x.v7, x.processi)
        for k, v in d.items():
            np.save(x.lavoro.parent / f"ore_{k}.npy", v)
        scheda.to_pickle(x.lavoro.parent / "ore_scheda.pkl")
        print("ore", len(scheda), flush=True)
    elif x.cosa == "insiemi":
        import bersagli as BE
        salva(x.lavoro, "insiemi", *unisci(corri(_insieme, [(x.v6, "direzione", h, k) for h in ORIZZONTI_V6 for k in BE.ARENE]), "insieme di tutti gli indicatori", griglia))
        inizio = {k: v[0] for k, v in BE.ARENE.items()}
        salva(x.lavoro, "scelte", *unisci([y for f in sorted(x.v6.glob("cella_*.pkl")) for z in [_scelte_di((f, inizio))] if z[0][0] == "direzione" for y in z[1]], "le migliori combinazioni di V6", griglia))
    elif x.cosa == "combinazioni":
        with ProcessPoolExecutor(x.processi) as ex:
            for h, arena, P, S, s in ex.map(_combinazioni, [(x.v6, h, k) for k in ("dal 2017", "dal 2021") for h in ORIZZONTI_V6]):
                salva(x.lavoro, f"combinazioni_{arena[-4:]}_{h}", P, S, s)
    elif x.cosa == "regole3":
        import condizioni as K3
        import ricerca as R3
        salva(x.lavoro, "regole3", *unisci(corri(_v3, [("regole", x.v6, h, k, o) for o in (3, 2, 1) for h in K3.ORIZZONTI for k in R3.FINESTRE]), "regole di V3", griglia))
    elif x.cosa == "modelli3":
        import condizioni as K3
        import ricerca as R3
        salva(x.lavoro, "modelli3", *unisci(corri(_v3, [("modelli", x.v6, h, k, u) for u in (True, False) for h in K3.ORIZZONTI for k in R3.FINESTRE]), "modelli di V3", griglia))
    else:
        salva(x.lavoro, "logistiche4", *unisci(corri(_v4, [(x.v6, h, i) for h in (7, 30, 90) for i in ("2018-01-01", "2021-01-01")]), "logistiche di V4", griglia))


if __name__ == "__main__":
    main()
