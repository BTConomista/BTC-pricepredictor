"""Backtest V6, aggiunte DOPO i risultati: la distanza dai modelli di prezzo (Power Law e simili) corregge le probabilità più semplici?

  OMP_NUM_THREADS=1 python scripts/v6/aggiunte_v6.py --out C [--oggi R --giorno AAAA-MM-GG]      # C: cartella delle celle; R: cartella scritta da oggi_v6.py

Scrive in C:
- dopo_tocco.csv: probabilità ufficiale di toccare un livello (V4) più lo spostamento del gruppo «ciclo e modelli di prezzo», contro i mercati finti della ricerca (indicatori veri);
- dopo_propri.csv: la prova più severa. In ogni mercato finto gli indicatori si ricalcolano dal suo prezzo: conta solo ciò che non nasce da sé in un mercato che sale quanto quello vero. Solo la regressione;
- dopo_fasce.csv: conteggio diretto, senza modelli, per fascia di distanza dalla Power Law;
- dopo_anni.csv: 45k o 55k, anno per anno, quando il prezzo era molto sotto la Power Law e per terzi della curva dei tassi USA tra 5 e 30 anni;
- dopo_gare.csv: quale livello arriva prima secondo i due metodi semplici, gli stessi due corretti con la distanza dalla Power Law, e la media dei quattro: errore per periodo, e quante volte succede quello che dicono;
- dopo_celle.csv: in quante celle la migliore combinazione batte il 95% dei mercati finti, e quanto spesso succede per fortuna in tutte le celle insieme;
- dopo_senno.csv: gli indicatori migliori guardando solo il passato restano i migliori dopo?
- dopo_taratura.csv: perché nella taratura i segnali tecnici sembrano funzionare troppo spesso. Stessa prova con i segnali di un altro mercato, e su mercati con i giorni rimescolati uno alla volta;
- dopo_quattro.csv: la media dei quattro contro la fortuna. In ogni mercato finto i quattro metodi si rifanno da capo sul suo prezzo: giorni indovinati, e che cosa succede quando dice più o meno di 50%;
- con --oggi, dopo_oggi_<data>.csv: gli spostamenti all'ultima chiusura, pesi fermi al 07/12/2025, dopo_gare_<data>.csv: le probabilità dei cinque metodi; dopo_vicino_<data>.csv: che cosa è successo nei giorni passati in cui la media dei quattro diceva quasi lo stesso (entro 2 punti);
dopo_dati_<data>.csv: se gli altri dati migliorano la media dei quattro, scelti guardando solo il passato oppure col senno di poi, e che cosa direbbero oggi.
"""

from __future__ import annotations

import argparse
import pickle
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import bersagli as B  # noqa: I001  (imposta i percorsi)
import esegui_v6 as V
import insieme as Z
import leggi_v6 as L
import motore as M
import numpy as np
import pandas as pd
import regole as R
import tutti as A

import cicli as CI

PREZZO = ["fase", "g_ath", "dd", "power_law", "rainbow"]
MODELLI = ["stock_to_flow", "difficolta", "metcalfe"]
INSIEMI = {"solo prezzo e calendario": PREZZO, "fase del ciclo": ["fase"], "tempo e distanza dal massimo storico": ["g_ath", "dd"], "Power Law e Rainbow": ["power_law", "rainbow"],
           "Stock-to-Flow, difficoltà, Metcalfe": MODELLI, "tutto il gruppo": PREZZO + MODELLI + ["puell_cm", "hash_ribbon", "scambi_su_valore"]}
PROPRI = {k: [x for x in v if x in PREZZO + MODELLI] for k, v in INSIEMI.items()}                                      # quelli che si possono ricalcolare in un mercato finto
CORREZIONE = "Power Law e Rainbow"
FASCE = (-9.0, -0.9, -0.6, -0.3, 0.0, 0.4, 9.0)
PARTENZE = {"gara": ("solo distanze", "tendenza di 4 anni"), "tocco": ("probabilità ufficiale",)}


# ---------------------------------------------------------------- 1. indicatori veri, mercati finti della ricerca
def cella(arg: tuple) -> tuple[list[dict], np.ndarray]:
    quale, d, X, Y, h, da = arg
    t, n, arena = d.index, len(d), quale[2]
    pista, inizio = (B.riga(t, x) for x in B.ARENE[arena][::-1])
    X = A.con_fase(X, d, h)
    nomi = INSIEMI["tutto il gruppo"]
    P, _, a0 = Z.prevedi(X[nomi].to_numpy(float), Y, {g: np.array([nomi.index(v) for v in vv]) for g, vv in INSIEMI.items()}, pista, inizio, h, h, da)
    s, y, tv, r, massimi = slice(inizio - a0, n - h - a0), Y[inizio:n - h], t[inizio:n - h], [], []
    for g in INSIEMI:
        x = np.mean([P[f"{m}: {g}"][s] for m in ("lineare", "simili")], 0)
        riga, z = giudica(x, y, tv)
        massimi.append(z)
        r.append({"bersaglio": V.nome(quale).split(", ")[1], "arena": arena, "giorni": len(y), "indipendenti": len(y) // h, "insieme": g, "errore_di_partenza": (y[:, 0] ** 2).mean(), **riga})
    return r, np.max(massimi, 0)


def giudica(x: np.ndarray, y: np.ndarray, t: pd.DatetimeIndex) -> tuple[dict, np.ndarray]:
    """y: esito meno probabilità di partenza. x: spostamento. Errore (Brier) tolto alla probabilità di partenza così com'è; z e p contro gli altri mercati."""
    punti = Z.punti(x, np.zeros_like(x), y)
    z = (punti - punti.mean()) / punti.std()
    r = {"tolto": punti[0] / len(y), "tolto_per_caso_95": np.quantile(punti[1:], 0.95) / len(y), "z": z[0], "p": (punti >= punti[0] - 1e-9).mean()}
    for k, (a, b) in V.PERIODI.items():
        q = np.asarray((t >= pd.Timestamp(a, tz="UTC")) & (t < pd.Timestamp(b, tz="UTC")))
        if q.any():
            r[f"tolto_{k}"] = (2 * x[q, 0] * y[q, 0] - x[q, 0] ** 2).mean()
    return r, z


# ---------------------------------------------------------------- 2. in ogni mercato finto i suoi indicatori
def residui(Y: np.ndarray, x: np.ndarray, minimo: int = 730) -> np.ndarray:
    """Come fuori.residuo, su tutti i mercati insieme: quanto ogni colonna di Y sta sopra la retta su x stimata sul solo passato."""
    ok = np.isfinite(x)
    a, b, n = np.where(ok, x, 0.0)[:, None], np.where(ok[:, None], Y, 0.0), ok.cumsum()[:, None].astype(float)
    sx, sxx, sy, sxy = a.cumsum(0), (a * a).cumsum(0), b.cumsum(0), (a * b).cumsum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        q = (n * sxy - sx * sy) / (n * sxx - sx**2)
        return np.where(ok[:, None] & (n >= minimo), b - (sy - q * sx) / n - q * a, np.nan)


def spiega(t: pd.DatetimeIndex) -> dict[str, np.ndarray]:
    """Le variabili su cui poggiano le rette dei modelli di prezzo, come in fuori.modelli."""
    n = lambda f: A.U.nota(f"coinmetrics/{f}.csv", "value", t)  # noqa: E731
    return {"power_law": np.log((t - pd.Timestamp("2009-01-03", tz="UTC")).days.to_numpy(float)), "stock_to_flow": np.log(n("SplyCur") / (n("IssTotNtv").rolling(28).mean() * 365)).to_numpy(),
            "difficolta": np.log(n("HashRate").rolling(28).mean()).to_numpy(), "metcalfe": np.log(n("AdrActCnt").rolling(28).mean()).to_numpy()}


def indicatori(m: dict[str, np.ndarray], t: pd.DatetimeIndex) -> dict[str, np.ndarray]:
    """Giorni x mercati per ogni indicatore che dipende dal prezzo; la fase del ciclo dipende dall'orizzonte e si aggiunge dopo."""
    lc, su = m["close"], np.maximum.accumulate(m["high"], 0)
    X = {k: residui(lc, x) for k, x in spiega(t).items()}
    X["rainbow"] = X["power_law"] / pd.DataFrame(X["power_law"]).expanding(365).std().to_numpy()
    righe = np.arange(len(t))[:, None]
    X["dd"], X["g_ath"] = np.expm1(lc - su), (righe - np.maximum.accumulate(np.where(m["high"] >= su, righe, 0), 0)).astype(float)
    return X


def lineare(X: np.ndarray, Y: np.ndarray, gruppi: dict[str, np.ndarray], pista: int, inizio: int, h: int, peso: int, da: int) -> tuple[dict[str, np.ndarray], int]:
    """La regressione «lineare» di insieme.prevedi quando ogni mercato ha i suoi indicatori. X: giorni x indicatori x mercati. Spostamento dalla media passata dell'esito."""
    n, giorni = len(X), M.ristime(len(X), pista, inizio)
    ok = np.isfinite(X[:, :, 0])
    primo = np.where(ok.any(0), ok.argmax(0), n)
    out = {g: np.zeros((n - giorni[0], X.shape[2]), np.float32) for g in gruppi}
    for j, i in enumerate(giorni):
        f, fine = giorni[j + 1] if j + 1 < len(giorni) else n, i - h + 1
        vivi = np.flatnonzero(fine - np.maximum(primo, da) >= M.MINIMO)
        if not len(vivi):
            continue
        T, m = X[da:fine][:, vivi], ok[da:fine][:, vivi][:, :, None]
        V0 = np.where(m, T, 0.0)
        medie = V0.sum(0) / m.sum(0)
        s = np.sqrt(np.where(m, (V0 - medie) ** 2, 0).sum(0) / m.sum(0))
        s = np.where(s > 1e-9, s, np.inf)
        z = np.where(m, np.clip((V0 - medie) / s, -M.TAGLIO, M.TAGLIO), 0).astype(np.float32)
        nuovi = np.clip((X[i:f][:, vivi] - medie) / s, -M.TAGLIO, M.TAGLIO).astype(np.float32)
        E = Y[da:fine] - Y[da:fine].mean(0)
        ZG, ZE = np.einsum("tkw,tjw->wkj", z, z, optimize=True), np.einsum("tkw,tw->wk", z, E, optimize=True)
        for g, idx in gruppi.items():
            c = np.flatnonzero(np.isin(vivi, idx))
            if len(c):
                H = ZG[:, c][:, :, c].astype(float) + np.eye(len(c)) * 0.25 * peso * len(c) / Z.PRIORE
                b = np.linalg.solve(H, ZE[:, c].astype(float)[:, :, None])[:, :, 0]
                out[g][i - giorni[0]:f - giorni[0]] = np.einsum("tkw,wk->tw", nuovi[:, c], b.astype(np.float32), optimize=True)
    return out, int(giorni[0])


def partenza(m: dict[str, np.ndarray], a: float, b: float, quale: str) -> np.ndarray:
    """Probabilità di partenza della gara, senza indicatori: contano solo le distanze, oppure anche la tendenza di 4 anni e la volatilità di 90 giorni di quel mercato."""
    if quale == "solo distanze":
        return np.full(m["close"].shape, float(L.con_tendenza(0.0, 1.0, a, b)))
    r = pd.DataFrame(m["close"]).diff()
    return np.nan_to_num(L.con_tendenza(r.rolling(4 * 365, min_periods=365).mean().to_numpy(), r.rolling(90).var().to_numpy(), a, b), nan=float(L.con_tendenza(0.0, 1.0, a, b)))


def esito(m: dict, errori: np.ndarray | None, quale: tuple, base: str) -> tuple[np.ndarray, int, int, int]:
    """Esito meno probabilità di partenza, giorni di attesa, giorni che occupa, prima riga utile."""
    Y, h, peso, prima = V.bersaglio(m, errori, *quale[:2])
    if quale[0] == "gara":
        Y = Y - partenza(m, *B.GARE[quale[1]], base)
        Y[len(Y) - h:] = 0
    return Y.astype(np.float32), h, peso, prima


def cella_propri(arg: tuple) -> tuple[list[dict], np.ndarray, np.ndarray]:
    quale, base, t, X, Y, h, peso, da = arg
    n, arena = len(t), quale[2]
    pista, inizio = (B.riga(t, x) for x in B.ARENE[arena][::-1])
    nomi = PREZZO + MODELLI
    P, a0 = lineare(X, Y, {g: np.array([nomi.index(v) for v in vv]) for g, vv in PROPRI.items()}, pista, inizio, h, peso, da)
    y, r, massimi = Y[inizio:n - h], [], []
    for g in PROPRI:
        riga, z = giudica(P[g][inizio - a0:n - h - a0], y, t[inizio:n - h])
        massimi.append(z)
        r.append({"tipo": quale[0], "bersaglio": V.nome(quale).split(", ")[1], "arena": arena, "si_parte_da": base, "giorni": len(y), "indipendenti": len(y) // peso, "insieme": g, "errore_di_partenza": (y[:, 0] ** 2).mean(), **riga})
    return r, np.max(massimi, 0), np.stack([P[g][:, 0] for g in PROPRI], 1)


def propri(dati: dict) -> pd.DataFrame:
    m, t = dati["m"], dati["d"].index
    X = indicatori(m, t)
    for k in ("power_law", "rainbow", "dd", "g_ath", *MODELLI):                # nel mercato vero devono essere quelli della ricerca
        a, b = X[k][:, 0], dati["X"][k].to_numpy(float)
        q = np.isfinite(a) & np.isfinite(b)
        if q.sum() < 3000 or np.abs(a[q] - b[q]).max() > 1e-6 * max(1, np.abs(b[q]).max()):
            raise ValueError(f"{k}: indicatore diverso da quello della ricerca")
    prove, fasi = [], {}
    for c in V.CELLE:
        for base in PARTENZE.get(c[0], ()):
            Y, h, peso, prima = esito(m, dati["errori"], c, base)
            if peso not in fasi:
                fasi[peso] = np.stack([CI.analogo(m["close"].T, t, peso).T if k == "fase" else X[k] for k in PREZZO + MODELLI], 1).astype(np.float32)
            prove.append((c, base, t, fasi[peso], Y, h, peso, max(B.riga(t, B.DA), prima)))
    with ProcessPoolExecutor(4) as e:
        r = list(e.map(cella_propri, prove))
    tab = pd.DataFrame([x for a, _, _ in r for x in a])
    tab["p_corretto"] = Z.corretto(tab["z"], np.max([v for _, v, _ in r], 0))
    return tab


# ---------------------------------------------------------------- 3. conteggio diretto
def fasce(dati: dict) -> pd.DataFrame:
    """Per fascia di distanza dalla Power Law (logaritmo del prezzo meno la retta stimata fin lì): quante volte arriva prima ogni livello sopra dal 2013, e probabilità ufficiale detta contro tocchi avvenuti dal 2017."""
    d, m, t = dati["d"], {k: v[:, :1] for k, v in dati["m"].items()}, dati["d"].index
    f = pd.cut(dati["X"]["power_law"], FASCE).astype(str).str.replace("(-9.0, ", "(, ", regex=False).str.replace(", 9.0]", ", ]", regex=False)
    tab, n = [], len(d)
    for g, (a, b) in B.GARE.items():
        y = pd.Series(B.gara_proxy_legacy(m, a, b)[0][:, 0], t)[f.notna() & (t >= pd.Timestamp("2013-01-01", tz="UTC")) & (np.arange(n) < n - B.TEMPO)]
        tab += [{"tipo": "gara", "bersaglio": g, "fascia": k, "giorni": len(v), "anni": " ".join(str(x) for x in sorted(set(v.index.year))), "successo": v.mean()} for k, v in y.groupby(f)] + [{"tipo": "gara", "bersaglio": g, "fascia": "tutti", "giorni": len(y), "successo": y.mean()}]
    lo, hi, c = (pd.Series(m[k][:, 0], t) for k in ("low", "high", "close"))
    for h in B.TOCCO:
        for v in B.LIVELLI:
            y = (lo[::-1].rolling(h).min()[::-1].shift(-1) - c <= np.log1p(v) if v < 0 else hi[::-1].rolling(h).max()[::-1].shift(-1) - c >= np.log1p(v)).astype(float).iloc[:n - h]
            e = pd.Series(dati["errori"][:, B.TOCCO.index(h), B.LIVELLI.index(v), 0], t).iloc[:n - h]
            q = pd.DataFrame({"y": y, "p": y - e})[lambda x: x["p"].notna() & (x.index >= pd.Timestamp("2017-01-01", tz="UTC"))]
            tab += [{"tipo": "tocco", "bersaglio": f"{v:+.0%} entro {h} giorni", "fascia": k, "giorni": len(x), "anni": " ".join(str(z) for z in sorted(set(x.index.year))), "successo": x["y"].mean(), "detto": x["p"].mean()} for k, x in q.groupby(f)]
    return pd.DataFrame(tab)


def anni(dati: dict) -> pd.DataFrame:
    """Quante volte +11,8% arriva prima di −8,5%, anno per anno dal 2013: nei giorni con il prezzo almeno il 45% sotto la Power Law, e nei terzi della variazione a 91 giorni della curva 5-30 anni (soglie del solo passato)."""
    t, n, tab = dati["d"].index, len(dati["d"]), []
    y = pd.Series(B.gara_proxy_legacy({k: v[:, :1] for k, v in dati["m"].items()}, *B.GARE["45k o 55k"])[0][:, 0], t)[(t >= pd.Timestamp("2013-01-01", tz="UTC")) & (np.arange(n) < n - B.TEMPO)]
    c, pl = dati["terzi"]["curva5_30_91"].reindex(y.index), dati["X"]["power_law"].reindex(y.index)
    for nome, q in {"prezzo almeno il 45% sotto la Power Law": pl <= -0.6, "curva 5-30: terzo basso": c == -1, "curva 5-30: terzo medio": c == 0, "curva 5-30: terzo alto": c == 1, "tutti i giorni": y.notna()}.items():
        tab += [{"giorni_di": nome, "anno": a, "giorni": int(k.sum()), "successo": y[k].mean()} for a, k in [("dal 2013", q), *((str(b), q & (y.index.year == b)) for b in range(2013, 2026))] if k.any()]
    return pd.DataFrame(tab)


# ---------------------------------------------------------------- 4. quale livello arriva prima: cinque metodi
def metodi(dati: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Previsioni giorno per giorno dal 2014 sul mercato vero: errore (Brier; una moneta fa 0,25) per periodo, e quante volte succede quando il metodo dice tra a e b."""
    d, t, m, nomi, tab, cl = dati["d"], dati["d"].index, {k: v[:, :1] for k, v in dati["m"].items()}, PREZZO + MODELLI, [], []
    n, (inizio, pista) = len(d), (B.riga(t, x) for x in B.ARENE["dal 2014"])
    X = A.con_fase(dati["X"], d, V.PESO_GARA)[nomi].to_numpy(float)[:, :, None].astype(np.float32)
    s = slice(inizio, n - B.TEMPO)
    for g in B.GARE:
        y, P = B.gara_proxy_legacy(m, *B.GARE[g])[0][s, 0], {}
        for base in PARTENZE["gara"]:
            Y, h, peso, prima = esito(m, None, ("gara", g, "dal 2014"), base)
            p0 = partenza(m, *B.GARE[g], base)[s, 0]
            x, a0 = lineare(X, Y, {CORREZIONE: np.array([nomi.index(v) for v in PROPRI[CORREZIONE]])}, pista, inizio, h, peso, max(B.riga(t, B.DA), prima))
            P |= {base: p0, f"{base} + {CORREZIONE}": p0 + x[CORREZIONE][inizio - a0:n - h - a0, 0]}
        P["media dei quattro"] = np.mean(list(P.values()), 0)
        for k, p in P.items():
            r = {"bersaglio": g, "metodo": k, "giorni": len(y)} | {f"errore {a}": ((p - y)[t[s] >= pd.Timestamp(x, tz="UTC")] ** 2).mean() for a, (x, _) in B.ARENE.items()}
            for q, (a, b) in V.PERIODI.items():
                r[f"errore {q}"] = ((p - y)[(t[s] >= pd.Timestamp(a, tz="UTC")) & (t[s] < pd.Timestamp(b, tz="UTC"))] ** 2).mean()
            tab.append(r)
            cl += [{"bersaglio": g, "metodo": k, **c} for c in Z.classi(p, y)]
    return pd.DataFrame(tab), pd.DataFrame(cl)


def media_dei_quattro(m: dict[str, np.ndarray], t: pd.DatetimeIndex, X: np.ndarray, gara: str) -> tuple[np.ndarray, np.ndarray, slice]:
    """La stessa previsione di metodi(), su tutti i mercati insieme, ognuno con le sue Power Law e Rainbow (X: giorni x 2 x mercati). Probabilità del livello sopra, esito, righe."""
    n, (inizio, pista), P = len(t), (B.riga(t, x) for x in B.ARENE["dal 2014"]), []
    s = slice(inizio, n - B.TEMPO)
    for base in PARTENZE["gara"]:
        Y, h, peso, prima = esito(m, None, ("gara", gara, "dal 2014"), base)
        p0 = partenza(m, *B.GARE[gara], base)[s]
        x, a0 = lineare(X, Y, {CORREZIONE: np.arange(2)}, pista, inizio, h, peso, max(B.riga(t, B.DA), prima))
        P += [p0, p0 + x[CORREZIONE][inizio - a0:n - h - a0]]
    return np.mean(P, 0), B.gara_proxy_legacy(m, *B.GARE[gara])[0][s], s


def quattro(dati: dict, minimo: int = L.MINIMI) -> pd.DataFrame:
    """Quanto indovina la media dei quattro, e quante volte la fortuna fa almeno altrettanto."""
    m, t, tab = dati["m"], dati["d"].index, []
    X = indicatori(m, t)
    X = np.stack([X[k] for k in PROPRI[CORREZIONE]], 1).astype(np.float32)
    for gara, (a, b) in B.GARE.items():
        P, y, s = media_dei_quattro(m, t, X, gara)
        g = L.guadagni(m, a, b)[s]
        for arena, (da, _) in B.ARENE.items():
            q = t[s] >= pd.Timestamp(da, tz="UTC")
            p, yy, gg, k = P[q], y[q], g[q], P[q] > 0.5
            su, giu = k.sum(0), (~k).sum(0)
            with np.errstate(invalid="ignore", divide="ignore"):
                succ, resa = ((np.where(k, v, 0).sum(0) / su, np.where(k, 0, v).sum(0) / giu) for v in (yy, gg))
            due = np.minimum(su, giu) >= minimo                                # con pochi giorni da una parte il confronto non dice niente
            prove = {"giusti_in_piu": (k == (yy > 0.5)).mean(0) - np.maximum(yy.mean(0), 1 - yy.mean(0)), "differenza": np.where(due, succ[0] - succ[1], 0.0), "tolto_a_una_moneta": 0.25 - ((p - yy) ** 2).mean(0)}
            tab.append({"bersaglio": gara, "arena": arena, "giorni": len(p), "giusti": (k == (yy > 0.5))[:, 0].mean(), "scelta_fissa": max(yy[:, 0].mean(), 1 - yy[:, 0].mean()), "quota_sopra_50": k[:, 0].mean(),
                        "successo_se_sopra_50": succ[0][0], "successo_se_sotto_50": succ[1][0], "resa_se_sopra_50": resa[0][0], "resa_se_sotto_50": resa[1][0], "resa_sempre": gg[:, 0].mean(),
                        **{k2: v[0] for k2, v in prove.items()}, **{f"p_{k2}": (v >= v[0] - 1e-9).mean() for k2, v in prove.items()}, **{f"{k2}_per_caso": np.median(v[1:]) for k2, v in prove.items()}})
    return pd.DataFrame(tab)


def vicino(dati: dict, detto: pd.Series, entro: float = 0.02) -> pd.DataFrame:
    """Giorni passati in cui la media dei quattro stava entro 2 punti da quella di oggi (detto: una per gara): quante volte è arrivato prima il livello sopra, in tutto e per periodo."""
    m, t, tab = {k: v[:, :1] for k, v in dati["m"].items()}, dati["d"].index, []
    X = indicatori(m, t)
    X = np.stack([X[k] for k in PROPRI[CORREZIONE]], 1).astype(np.float32)
    for gara, p in detto.items():
        P, y, s = media_dei_quattro(m, t, X, gara)
        for nome, (a, b) in {"tutti": ("2014-01-01", "2026-01-01"), **V.PERIODI}.items():
            q = (np.abs(P[:, 0] - p) <= entro) & np.asarray((t[s] >= pd.Timestamp(a, tz="UTC")) & (t[s] < pd.Timestamp(b, tz="UTC")))
            tab.append({"bersaglio": gara, "oggi": p, "periodo": nome, "giorni": int(q.sum()), "successo": y[q, 0].mean() if q.any() else np.nan})
    return pd.DataFrame(tab)


def celle(out: Path) -> pd.DataFrame:
    """Celle in cui la migliore di tutte supera il 95% dei mercati, contate allo stesso modo anche nei finti: una fortuna sola può riempirne molte, perché le celle si somigliano."""
    parti, tab = [pickle.loads(f.read_bytes())["massimi"] for f in sorted(out.glob("cella_*.pkl"))], []
    for s in (1, 2, 3):
        z = np.array([x[f"combinazioni {s}"] for x in parti])
        n = ((z[:, :, None] <= z[:, None, :] + 1e-6).mean(2) < 0.05).sum(0)
        tab.append({"quante_insieme": s, "celle": len(z), "sotto_5": n[0], "sotto_5_per_caso": n[1:].mean(), "sotto_5_per_caso_95": np.quantile(n[1:], 0.95), "p": (n >= n[0]).mean()})
    return pd.DataFrame(tab)


def con_i_dati(dati: dict, valori: pd.Series, quando: pd.Timestamp, detto: pd.Series, quanti: tuple = (1, 5, 25, 100)) -> pd.DataFrame:
    """Gli altri dati migliorano la media dei quattro? Si corregge il suo errore con i migliori indicatori fino a quel giorno, oppure con il migliore scelto col senno di poi, come abbiamo fatto noi.
    Anche ogni mercato finto sceglie il suo migliore: si vede quanto fa il solo senno di poi. Colonna `oggi`: la probabilità all'ultima chiusura,
    da `valori` (gli indicatori quel giorno) e da `detto` (la media dei quattro quel giorno, una per gara). Chi oggi non ha un valore prende la sua media, cioè pesa zero."""
    d, m, t = dati["d"], dati["m"], dati["d"].index
    n, h, (inizio, pista), da, I = len(d), B.TEMPO, (B.riga(t, x) for x in B.ARENE["dal 2014"]), B.riga(t, B.DA), indicatori(m, t)
    X2 = np.stack([I[k] for k in PROPRI[CORREZIONE]], 1).astype(np.float32)
    X = A.con_fase(dati["X"], d, V.PESO_GARA)[["fase", *dati["X"]]]
    S = pd.concat([pd.DataFrame([{"indicatore": "fase", "famiglia": "ciclo", "di_allora": True, "blocco": A.BLOCCO["ciclo"]}]), dati["S"]], ignore_index=True)
    nomi = A.scelti(X, S, "dal 2014", V.SOGLIE[1])
    v = X[nomi].to_numpy(float).copy()
    v[-1] = [float(A.I.Q.fase_oggi(d, quando, V.PESO_GARA)) if k == "fase" else float(valori.get(k, np.nan)) for k in nomi]      # l'ultima riga non serve né per imparare né per giudicare
    v[-1] = np.where(np.isfinite(v[-1]), v[-1], np.nanmean(v[da:n - h], 0))
    K, tab = np.arange(len(nomi)), []
    for gara in B.GARE:
        P, y, s = media_dei_quattro(m, t, X2, gara)
        Y, base = B.gara_proxy_legacy(m, *B.GARE[gara])[0], np.mean([partenza(m, *B.GARE[gara], k) for k in PARTENZE["gara"]], 0)
        senza = base[s].copy()
        base[s] = P
        E = (Y - base).astype(np.float32)
        E[n - h:] = 0
        c = M.prepara(v, Y, pista, inizio, h, V.REGOLA * V.PESO_GARA, da)      # il migliore di ogni mercato, con la stessa z della ricerca
        g, q = c.G[K, K][:, c.j0:, None], c.N[K, K][:, c.j0:, None]
        b = c.B[:, c.j0:] / g
        tot = (2 * b * c.C[:, c.j0:] - q * b * b).sum(1)
        z = (tot - tot.mean(1, keepdims=True)) / (tot.std(1, keepdims=True) + M.dispersione(c))
        primo, x = z.argmax(0), np.zeros((n - inizio, P.shape[1]))
        for w in range(P.shape[1]):
            r, a0 = lineare(v[:, [primo[w]]][:, :, None].astype(np.float32), E[:, [w]], {"x": np.array([0])}, pista, inizio, h, V.PESO_GARA, da)
            x[:, w] = r["x"][inizio - a0:, 0]
        giunte = {"niente": np.zeros_like(x), f"col senno di poi: {nomi[primo[0]]}": x}
        c = M.prepara(v, E, pista, inizio, h, V.REGOLA * V.PESO_GARA, da)
        for k in quanti:
            giunte[f"fino a quel giorno: {k}"] = M.media_scelte(c, M.cerca(c, 1, quante=k, elenco=10)["scelte"])[inizio - c.primo:]
        prove = {"i due conti senza Power Law": (senza, np.nan)} | {k: (P + x[:n - h - inizio], float(x[-1, 0])) for k, x in giunte.items()}
        for arena, (quale, _) in B.ARENE.items():
            u = t[s] >= pd.Timestamp(quale, tz="UTC")
            fissa, e0 = np.maximum(y[u].mean(0), 1 - y[u].mean(0)), ((P[u] - y[u]) ** 2).mean(0)
            for nome, (p, sposta) in prove.items():
                e, giusti = ((p[u] - y[u]) ** 2).mean(0), ((p[u] > 0.5) == (y[u] > 0.5)).mean(0)
                tab.append({"bersaglio": gara, "arena": arena, "aggiunta": nome, "errore": e[0], "tolto_alla_media": (e0 - e)[0], "p_tolto": (e0 - e >= (e0 - e)[0] - 1e-9).mean(), "giusti": giusti[0], "scelta_fissa": fissa[0], "giusti_finti": np.median(giusti[1:]),
                            "p_giusti_in_piu": (giusti - fissa >= (giusti - fissa)[0] - 1e-9).mean(), "oggi": detto[gara] + sposta})
    return pd.DataFrame(tab)


def senno(singoli: pd.DataFrame, t: pd.DatetimeIndex, chi: str = "curva5_30_91") -> pd.DataFrame:
    """Chi era primo guardando solo il passato lo è rimasto dopo? Per ogni domanda dal 2014 e a fine 2016, 2020 e 2022: posto di `chi`, errore tolto dopo dai primi della classifica, correlazione tra prima e dopo su tutti gli indicatori."""
    tab, colonne = [], [f"tolto_{k}" for k in V.PERIODI]
    for (tipo, b), q in singoli[singoli["arena"] == "dal 2014"].groupby(["tipo", "bersaglio"], sort=False):
        fine = t[len(t) - (B.TEMPO if tipo == "gara" else int(b.split()[0]))]
        gg = np.array([((t >= pd.Timestamp(x, tz="UTC")) & (t < min(pd.Timestamp(y, tz="UTC"), fine))).sum() for x, y in V.PERIODI.values()])
        T = q.set_index("combinazione")[colonne].fillna(0).to_numpy() * gg
        for i, nome in enumerate(list(V.PERIODI)[:-1], 1):
            prima, dopo = pd.Series(T[:, :i].sum(1) / gg[:i].sum(), q["combinazione"]), pd.Series(T[:, i:].sum(1) / gg[i:].sum(), q["combinazione"])
            ordine = prima.sort_values(ascending=False, kind="stable").index
            tab.append({"bersaglio": b, "scelta_a_fine": nome[:2] + nome[-2:], "indicatori": len(q), "posto": int(ordine.get_loc(chi)) + 1, "posto_dopo": int(dopo.rank(ascending=False)[chi]), "prima_e_dopo": prima.corr(dopo, method="spearman"),
                        **{f"dopo_i_primi_{k}": dopo[ordine[:k]].mean() for k in (1, 10, 25, 100)}, "dopo_tutti": dopo.mean()})
    return pd.DataFrame(tab)


# ---------------------------------------------------------------- 5. falsi allarmi dei segnali tecnici
TARATE = (("gara", "45k o 55k", "dal 2017"), ("direzione", 30, "dal 2017"))    # le due domande della taratura


def inventato(d: pd.DataFrame, quale: int, media: int) -> pd.DataFrame:
    """Il mercato senza direzione della taratura (V.finto), fatto con pezzi di storia vera lunghi in media `media` giorni. Con 1 ogni giorno è pescato da solo: dai giorni prima non si può capire niente."""
    seme = B.F.SEME + 1
    K, m = B.F.indici(len(d), B.tagli(d.index), quale + 1, seme, media)[:, quale], B.mondi(d, quale + 1, seme, media)
    return pd.DataFrame({k: np.exp(m[k][:, quale + 1]) for k in ("open", "high", "low", "close")} | {"volume": np.r_[d["volume"].iloc[0], d["volume"].to_numpy()[1:][K]]}, d.index)


def _inventati(arg) -> tuple[pd.DataFrame, list]:
    """I segnali di un mercato inventato, e per ogni domanda gli esiti: i suoi e quelli dei suoi mercati finti."""
    d, quale, media, mondi = arg
    f = inventato(d, quale, media)
    m = B.mondi(f, mondi, B.F.SEME + 2)
    return pd.concat(list(A.T.segnali(f).values()), axis=1), [V.bersaglio(m, None, *c[:2])[:3] for c in TARATE]


def falsi_allarmi(d: pd.DataFrame, quanti: int = 40, mondi: int = 99, processi: int = 4) -> pd.DataFrame:
    """Quante volte il migliore dei segnali tecnici sembra funzionare in mercati dove non dovrebbe: con i segnali del mercato stesso e con quelli di un altro (il primo e il settimo dopo)."""
    t, tab = d.index, []
    for media in (B.F.BLOCCO, 1):
        with ProcessPoolExecutor(processi) as e:
            L_ = list(e.map(_inventati, [(d, k, media, mondi) for k in range(quanti)]))
        for i, c in enumerate(TARATE):
            inizio = B.riga(t, B.ARENE[c[2]][0])
            for di_chi, passi in (("propri", (0,)), ("di un altro mercato", (1, 7))):
                p = []
                for passo in passi:
                    for k in range(quanti):
                        Y, h, peso = L_[k][1][i]
                        z = R.dopo_i_segnali(L_[(k + passo) % quanti][0].iloc[inizio:len(t) - h], Y[inizio:len(t) - h], peso).attrs["massimi"]
                        p.append((z >= z[0] - 1e-9).mean())
                p = np.array(p)
                tab.append({"giorni_per_pezzo": media, "bersaglio": V.nome(c).split(", ")[1], "segnali": di_chi, "prove": len(p), "sotto_5": (p <= 0.05).mean(), "sotto_1": (p <= 0.01).mean(), "p_medio": p.mean()})
    return pd.DataFrame(tab)


# ---------------------------------------------------------------- 6. oggi
def oggi(dati: dict, valori: pd.Series, quando: pd.Timestamp) -> pd.DataFrame:
    """Spostamento all'ultima chiusura, sul mercato vero e con i pesi stimati fino al 07/12/2025; `fuori`: gli indicatori oltre i valori da cui si è imparato."""
    d, t, m, tab, nomi = dati["d"], dati["d"].index, {k: v[:, :1] for k, v in dati["m"].items()}, [], PREZZO + MODELLI
    n = len(d)
    for c in V.CELLE:
        for base in PARTENZE.get(c[0], ()):
            if c[2] != "dal 2017":
                continue
            Y, h, peso, prima = esito(m, dati["errori"][:, :, :, :1], c, base)
            da = max(B.riga(t, B.DA), prima)
            X = A.con_fase(dati["X"][[k for k in nomi if k != "fase"]], d, peso)[nomi]
            x = pd.Series({k: float(A.I.Q.fase_oggi(d, quando, peso)) if k == "fase" else float(valori[k]) for k in nomi})
            S = X.iloc[da:n - h]
            W = X.to_numpy(float)[:, :, None].copy()
            W[-1, :, 0] = x[nomi]
            P, _ = lineare(W.astype(np.float32), Y, {g: np.array([nomi.index(v) for v in vv]) for g, vv in PROPRI.items()}, n - 1, n - 1, h, peso, da)
            tab += [{"tipo": c[0], "bersaglio": V.nome(c).split(", ")[1], "si_parte_da": base, "insieme": g, "spostamento": float(P[g][-1, 0]), "fuori": " ".join(k for k in vv if x[k] < S[k].min() or x[k] > S[k].max())} for g, vv in PROPRI.items()]
    return pd.DataFrame(tab)


def gare_oggi(spostamenti: pd.DataFrame, basi: pd.DataFrame) -> pd.DataFrame:
    """Le probabilità dei cinque metodi all'ultima chiusura. basi: scritto da oggi_v6.py."""
    nomi, tab = {"solo distanze": "solo distanze, nessuna tendenza", "tendenza di 4 anni": "tendenza di 4 anni e volatilità di 90 giorni"}, []
    b, s = basi.set_index(["bersaglio", "metodo"])["p"], spostamenti[spostamenti["insieme"] == CORREZIONE].set_index(["bersaglio", "si_parte_da"])["spostamento"]
    for g in B.GARE:
        P = {}
        for k, lungo in nomi.items():
            P |= {k: b[g, lungo], f"{k} + {CORREZIONE}": b[g, lungo] + s[g, k]}
        P["media dei quattro"] = np.mean(list(P.values()))
        tab += [{"bersaglio": g, "metodo": k, "p": float(v)} for k, v in P.items()]
    return pd.DataFrame(tab)


def main(out: Path, letti: Path | None, giorno: str | None) -> None:
    dati, prove = V.leggi(out), []
    d, X = dati["d"], dati["X"]
    for c in V.CELLE:
        if c[0] == "tocco":
            Y, h, _, prima = V.bersaglio(dati["m"], dati["errori"], *c[:2])
            prove.append((c, d, X[INSIEMI["tutto il gruppo"][1:]], Y, h, max(B.riga(d.index, B.DA), prima)))
    if letti:
        valori, quando = pd.read_csv(letti / f"indicatori_{giorno}.csv").set_index("indicatore")["valore"], pd.Timestamp(giorno, tz="UTC") + pd.Timedelta(days=1)
        r = oggi(dati, valori, quando)
        r.round(5).to_csv(letti / f"dopo_oggi_{giorno}.csv", index=False)
        g = gare_oggi(r, pd.read_csv(letti / f"basi_{giorno}.csv"))
        g.round(5).to_csv(letti / f"dopo_gare_{giorno}.csv", index=False)
        detto = g[g["metodo"] == "media dei quattro"].set_index("bersaglio")["p"]
        vicino(dati, detto).round(5).to_csv(letti / f"dopo_vicino_{giorno}.csv", index=False)
        con_i_dati(dati, valori, quando, detto).round(5).to_csv(letti / f"dopo_dati_{giorno}.csv", index=False)
    for nome, v in zip(("dopo_gare", "dopo_classi"), metodi(dati)):
        v.round(5).to_csv(out / f"{nome}.csv", index=False)
    c = pd.read_csv(out / "combinazioni.csv")
    senno(c[(c["quante_insieme"] == 1) & (c["tipo"] != "tocco")], d.index).round(5).to_csv(out / "dopo_senno.csv", index=False)
    celle(out).round(5).to_csv(out / "dopo_celle.csv", index=False)
    falsi_allarmi(d).round(5).to_csv(out / "dopo_taratura.csv", index=False)
    quattro(dati).round(5).to_csv(out / "dopo_quattro.csv", index=False)
    fasce(dati).round(5).to_csv(out / "dopo_fasce.csv", index=False)
    anni(dati).round(5).to_csv(out / "dopo_anni.csv", index=False)
    propri(dati).round(5).to_csv(out / "dopo_propri.csv", index=False)
    with ProcessPoolExecutor(4) as e:
        r = list(e.map(cella, prove))
    tab = pd.DataFrame([x for a, _ in r for x in a])
    tab["p_corretto"] = Z.corretto(tab["z"], np.max([v for _, v in r], 0))
    tab.round(5).to_csv(out / "dopo_tocco.csv", index=False)


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[1]))
    from forecast_integrity import block_legacy
    block_legacy("aggiunte_v6.py")
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--oggi", type=Path)
    a.add_argument("--giorno")
    z = a.parse_args()
    main(A.I.dati.fuori_repo(z.out), z.oggi, z.giorno)
