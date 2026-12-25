"""Backtest V5, motore: tutte le combinazioni di uno, due e tre indicatori, e di famiglie intere.

Ogni combinazione è una regressione lineare regolarizzata come la logistica di V4 (E2), ristimata ogni 91 giorni su esiti già maturi.
Dice «giù» quando la probabilità di rialzo stimata non supera il 50%, altrimenti «su». Il metro è «sempre su».
La stessa ricerca, dall'inizio alla fine, si ripete su mercati finti in cui la direzione è imprevedibile: così si sa quanto
arriva lontano, per puro caso, la migliore di migliaia di combinazioni.
"""

from __future__ import annotations

import itertools
from math import comb

import indicatori as I  # noqa: I001  (imposta i percorsi)
import finti as F
import numpy as np
import pandas as pd

import ricerca as R
import statistica as st
import tocchi as T

PASSO, MINIMO, QUANTE, MONDI, POCHI = 91, 365, 25, 1000, 200                      # POCHI: mondi finti per tocco e regole, più lenti
RIDGE = 400.0                                                                  # 100 / 0,25: la regolarizzazione di V4 vista dalla regressione lineare
ARENE = {"dal 2017": ("2017-01-01", "2015-01-01"), "dal 2021": ("2021-01-01", "2019-10-01")}      # inizio della valutazione, inizio della pista
PERIODI = {"dal 2017": dict(st.PERIODI), "dal 2021": {"2021-22": ("2021-01-01", "2023-01-01"), "2023-25": ("2023-01-01", "2025-12-09")}}
GRUPPI = ("singoli", "coppie", "terne")


def riga(t: pd.DatetimeIndex, giorno: str) -> int:
    return int(t.searchsorted(pd.Timestamp(giorno, tz="UTC")))


# ---------------------------------------------------------------- insiemi di indicatori
def per_indicatore(k: int) -> list[tuple[str, np.ndarray]]:
    return [(n, np.array(list(itertools.combinations(range(k), s)))) for s, n in enumerate(GRUPPI, 1)]


def per_famiglia(base: list[str], altre: list[str]) -> list[tuple[str, ...]]:
    """Tutti i sottoinsiemi delle famiglie di base; poi una di base con una o due altre, e due di base con una altra."""
    out = [x for s in range(1, len(base) + 1) for x in itertools.combinations(base, s)]
    out += [(a, b) for a in base for b in altre]
    out += [(*a, b) for a in itertools.combinations(base, 2) for b in altre]
    return out + [(a, *b) for a in base for b in itertools.combinations(altre, 2)]


def tagli(t: pd.DatetimeIndex) -> list[int]:
    """Tratti dentro cui si rimescolano i rendimenti: prima della valutazione, 2017-20, dal 2021."""
    return [riga(t, str(I.DA.date())), *(riga(t, a) for a, _ in ARENE.values()), len(t) - 1]


def esiti(L: np.ndarray, h: int) -> np.ndarray:
    """1 se tra h giorni il prezzo è più alto. Le ultime h righe, senza esito, valgono 0 e non si usano mai."""
    y = np.zeros(L.shape, np.float32)
    y[:-h] = L[h:] > L[:-h]
    return y


# ---------------------------------------------------------------- previsioni fuori campione
def ristime(t: pd.DatetimeIndex, arena: str) -> tuple[np.ndarray, int]:
    """Giorni di ristima, ancorati all'inizio della valutazione e portati indietro fino alla pista. Ritorna anche l'inizio."""
    i, p = (riga(t, x) for x in ARENE[arena])
    return np.arange(i - (i - p) // PASSO * PASSO, len(t), PASSO), i


def cammina(A: np.ndarray, Y: np.ndarray, gruppi: list[tuple[str, np.ndarray]], giorni: np.ndarray, inizio: int, h: int, da: int = 0, quante: int = QUANTE, blocco: int = 48, correzione: bool = False) -> dict:
    """La ricerca completa su più mondi insieme: la colonna 0 di Y è il mercato vero, le altre sono finte.

    A ogni ristima i si imparano i pesi sulle partenze fino a i - h (esito già noto a i) e si prevedono i 91 giorni dopo.
    La storia di un insieme comincia quando esistono tutti i suoi indicatori, mai prima della riga `da`; servono almeno MINIMO esiti.
    previsioni: mercato vero, giorni x insiemi, NaN se mancano. punti: insiemi x mondi, giorni guadagnati su «sempre su» da `inizio` in poi.
    scelte: per gruppo, il voto delle `quante` combinazioni che fino a quel giorno avevano guadagnato di più (0 = non calcolarle).
    correzione: Y è l'errore di una probabilità già data; la previsione lo corregge e i punti sono la perdita quadratica tolta."""
    n, W, M = len(A), Y.shape[1], sum(len(S) for _, S in gruppi)
    if h > PASSO:
        raise ValueError("Orizzonte più lungo della distanza tra due ristime")
    primo = np.array([max(da, np.flatnonzero(np.isfinite(a))[0]) if np.isfinite(a).any() else n for a in A.T])
    if any(not np.isfinite(a[k:]).all() for a, k in zip(A.T, primo)):
        raise ValueError("Un indicatore ha buchi dopo il suo primo valore")
    Y = Y.astype(np.float32)
    E = Y.copy() if correzione else 1 - 2 * Y
    E[n - h:] = 0
    P, punti = np.full((n, M), np.nan, np.float32), np.zeros((M, W), np.float32)
    maturi, resto = np.zeros((M, W), np.float32), np.zeros((M, W), np.float32)
    etichetta = np.repeat([g for g, _ in gruppi], [len(S) for _, S in gruppi])
    nomi = list(dict.fromkeys(etichetta)) if quante else []
    voti = {g: {"giu": np.zeros(n, bool), "punti": np.zeros(W)} for g in nomi}
    pari = np.concatenate([np.arange((etichetta == g).sum()) for g in dict.fromkeys(etichetta)])[:, None] * (0.5 / M)      # a pari punti vince la prima dell'elenco
    for i, f in zip(giorni, np.append(giorni[1:], n)):
        fine, noti = i - h + 1, max(0, f - h + 1 - i)                          # noti: giorni di questo tratto con esito già noto alla prossima ristima
        scelta, conta = [], {}
        if i >= inizio:
            for g in nomi:
                q = np.flatnonzero(etichetta == g)
                k = np.argpartition(pari[q] - maturi[q].astype(float), min(quante, len(q)) - 1, axis=0)[:quante]
                buona = np.take_along_axis(maturi[q], k, 0) > 0
                scelta.append((q[k][buona], np.broadcast_to(np.arange(W), k.shape)[buona], g))
                conta[g] = [np.zeros((W, f - i), np.float32), buona.sum(0)]
        nuovi, a0 = [np.zeros((M, W), np.float32), np.zeros((M, W), np.float32)], 0
        stime = {}
        for _, S in gruppi:
            parte = primo[S].max(1)
            for g in np.unique(parte):
                if fine - g < MINIMO:
                    continue
                if g not in stime:
                    c = np.flatnonzero(primo <= g)
                    pos = np.full(A.shape[1], -1)
                    pos[c] = np.arange(len(c))
                    Z = A[g:fine][:, c]
                    m, s = Z.mean(0), Z.std(0)
                    s = np.where(s > 1e-12, s, np.inf)
                    Z, N = (Z - m) / s, np.clip((A[i:f][:, c] - m) / s, -5, 5)
                    stime[g] = pos, Z.T @ Z, (Z.T @ Y[g:fine]).astype(np.float32), N.astype(np.float32), Y[g:fine].mean(0, dtype=float)
                pos, G, B, N, media = stime[g]
                chi = np.flatnonzero(parte == g)
                for b in range(0, len(chi), blocco):
                    k = chi[b:b + blocco]
                    q = pos[S[k]]
                    H = np.linalg.inv(G[q[:, :, None], q[:, None, :]] + RIDGE * np.eye(S.shape[1])).astype(np.float32)
                    x = np.matmul(N[:, q].transpose(1, 0, 2), np.matmul(H, B[q]))      # insiemi x giorni x mondi, senza la media
                    P[i:f, a0 + k] = (x[:, :, 0] + media[0]).T
                    if correzione:
                        x += media.astype(np.float32)
                        u = min(f, n - h) - i
                        if u > 0:
                            nuovi[0][a0 + k] = 2 * np.einsum("ktr,tr->kr", x[:, :u], E[i:i + u]) - np.einsum("ktr,ktr->kr", x[:, :u], x[:, :u])
                        continue
                    giu = (x <= (0.5 - media).astype(np.float32)).astype(np.float32)
                    for v, (u1, u2) in zip(nuovi, ((0, noti), (noti, f - i))):
                        if u2 > u1:
                            v[a0 + k] = np.einsum("ktr,tr->kr", giu[:, u1:u2], E[i + u1:i + u2])
                    for r, mondo, gruppo in scelta:
                        j = np.minimum(np.searchsorted(k, r - a0), len(k) - 1)
                        z = np.flatnonzero(k[j] == r - a0)                      # le scelte che stanno in questo blocco
                        np.add.at(conta[gruppo][0], mondo[z], giu[j[z], :, mondo[z]])
            a0 += len(S)
        if i >= inizio:
            punti += nuovi[0] + nuovi[1]
            for g, (somma, quanti) in conta.items():
                v = somma > quanti[:, None] / 2
                voti[g]["giu"][i:f] = v[0]
                voti[g]["punti"] += (v * E[i:f].T).sum(1)
        maturi, resto = maturi + resto + nuovi[0], nuovi[1]
    return {"previsioni": P, "punti": punti, "scelte": voti}


# ---------------------------------------------------------------- misure
def misura(giu: np.ndarray, y: np.ndarray, r: np.ndarray, t: pd.DatetimeIndex, arena: str) -> dict:
    """«Giù» quando giu, altrimenti «su»: azzeccate, punti sopra «sempre su» in tutto e per periodo, rendimento medio dopo un «su» e dopo un «giù»."""
    e, g = 1 - 2 * y, giu > 0
    o = {"azzeccate": y.mean() + (giu * e).mean(), "sempre_su": y.mean(), "punti": (giu * e).mean(), "quota_giu": giu.mean(),
         "rend_dopo_su": r[~g].mean() if (~g).any() else np.nan, "rend_dopo_giu": r[g].mean() if g.any() else np.nan}
    for k, (a, b) in PERIODI[arena].items():
        q = (t >= pd.Timestamp(a, tz="UTC")) & (t < pd.Timestamp(b, tz="UTC"))
        o[f"punti_{k}"] = (giu[q] * e[q]).mean() if q.any() else np.nan
    return o


def colonne(arena: str, in_piu: dict[str, list[str]] | None = None) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    tieni = lambda f: {k: v for k, v in f.items() if arena != "dal 2017" or k not in I.BREVI}  # noqa: E731
    return tieni(I.QUATTRO), tieni(I.ALTRE | (in_piu or {}))


# ---------------------------------------------------------------- una cella: arena x orizzonte


def direzione(d: pd.DataFrame, X: pd.DataFrame, h: int, arena: str, in_piu: dict | None = None, mondi: int = MONDI, righe: int = 40, fino_a: int = 3) -> dict:
    """Direzione a h giorni: tutte le combinazioni di indicatori (fino a `fino_a` insieme) e di famiglie, nel mercato vero e in quelli finti."""
    base, altre = colonne(arena, in_piu)
    fam = base | altre
    nomi = sum(fam.values(), [])
    dove = {v: k for k, l in fam.items() for v in l}
    t, (G, i0) = d.index, ristime(d.index, arena)
    n = len(t) - h
    L = np.column_stack([np.log(d["close"].to_numpy(float)), F.mercati(d["close"].to_numpy(float), tagli(t), mondi)])      # gli stessi mercati finti in ogni cella
    Y = esiti(L, h)
    quanti = lambda g: sum(len(fam[f]) for f in g)  # noqa: E731
    ind, insiemi = per_indicatore(len(nomi))[:fino_a], sorted(per_famiglia(list(base), list(altre)), key=quanti)
    intere = [("famiglie", np.array([[nomi.index(v) for f in g for v in fam[f]] for g in gg])) for _, gg in itertools.groupby(insiemi, key=quanti)]
    o = cammina(I.con_fase(X, d, h)[nomi].to_numpy(float), Y, ind + intere, G, i0, h, tagli(t)[0])
    m = sum(len(S) for _, S in ind)
    etichetta = np.repeat([g for g, _ in ind], [len(S) for _, S in ind])
    giu = (np.nan_to_num(o["previsioni"], nan=1.0) <= 0.5)[i0:n]                # senza previsione si dice «su»
    y, r, tv = Y[i0:n, 0].astype(float), (L[h:, 0] - L[:-h, 0])[i0:n], t[i0:n]
    comune, gg = {"arena": arena, "h": h, "giorni": n - i0, "indipendenti": (n - i0) // h}, n - i0
    out = {}

    # indicatori: singoli, coppie e terne giudicati insieme
    PI = o["punti"][:m]
    x, punti = F.contro_il_caso(PI, h), PI[:, 0] / gg
    tab, k0 = [], 0
    for g, S in ind:
        q = slice(k0, k0 + len(S))
        tieni = set(np.argsort(-punti[q], kind="stable")[:righe]) | set(np.argsort(-x["z"][q], kind="stable")[:righe])
        for j in sorted(range(len(S)) if g == "singoli" else tieni, key=lambda j: (-punti[k0 + j], j)):
            tab.append({**comune, "gruppo": g, "combinazione": " + ".join(nomi[v] for v in S[j]), "famiglie": " + ".join(dict.fromkeys(dove[nomi[v]] for v in S[j])),
                        **misura(giu[:, k0 + j].astype(float), y, r, tv, arena), "z": x["z"][k0 + j], "p": x["p"][k0 + j]})
        k0 += len(S)
    out["indicatori"], tab = pd.DataFrame(tab), []
    for g, S in ind:
        q = etichetta == g
        z = PI[q][:, 1:].max(0)
        tab.append({**comune, "gruppo": g, "combinazioni": len(S), "sempre_su": y.mean(), "mediana_punti": np.median(punti[q]), "quota_meglio_di_su": (punti[q] > 0).mean(), "quota_meglio_di_su_per_caso": (PI[q][:, 1:] > 0).mean(),
                    "p_sotto_005": (x["p"][q] < 0.05).mean(), "migliore": punti[q].max(), "migliore_per_caso_mediana": np.median(z) / gg, "migliore_per_caso_95": np.quantile(z, 0.95) / gg, "p_migliore": (1 + (z >= PI[q][:, 0].max()).sum()) / (mondi + 1)})
    out["riassunto"] = pd.DataFrame(tab)
    if fino_a > 1:
        a, b = np.triu_indices(len(nomi), 1)
        out["coppie_tutte"] = pd.DataFrame({**comune, "a": [nomi[v] for v in a], "b": [nomi[v] for v in b], "punti": punti[etichetta == "coppie"], "punti_a": punti[a], "punti_b": punti[b]})

    # famiglie intere
    f, q = F.contro_il_caso(o["punti"][m:], h), np.clip(o["previsioni"][i0:n, m:], 0, 1)
    out["famiglie"] = pd.DataFrame([{**comune, "famiglie": " + ".join(g), "quante": len(g), **misura(giu[:, m + j].astype(float), y, r, tv, arena), "brier": np.nanmean((q[:, j] - y) ** 2), "z": f["z"][j], "p": f["p"][j]} for j, g in enumerate(insiemi)])

    # il voto delle migliori, scelte solo sul passato
    V = np.array([v["punti"] for v in o["scelte"].values()])
    s = F.contro_il_caso(V, h)
    out["scelte"] = pd.DataFrame([{**comune, "gruppo": g, "regola": f"voto delle {QUANTE} migliori fino a quel giorno", **misura(v["giu"][i0:n].astype(float), y, r, tv, arena),
                                   "per_caso_mediana": np.median(V[j, 1:]) / gg, "per_caso_95": np.quantile(V[j, 1:], 0.95) / gg, "z": s["z"][j], "p": s["p"][j]} for j, (g, v) in enumerate(o["scelte"].items())])
    return out | {"z_max": {"indicatori": x["z_max"], "famiglie": f["z_max"], "scelte": s["z_max"]}}


def tocco(d: pd.DataFrame, X: pd.DataFrame, errori: np.ndarray, h: int, arena: str, in_piu: dict | None = None, righe: int = 20) -> dict:
    """Le combinazioni correggono la probabilità ufficiale (V4) di toccare -10% entro h giorni?

    errori: tocco avvenuto (0/1) meno probabilità ufficiale, giorni x mondi, il vero in colonna 0; NaN dove manca uno dei due."""
    base, altre = colonne(arena, in_piu)
    nomi = sum((base | altre).values(), [])
    t, (G, i0) = d.index, ristime(d.index, arena)
    n = len(t) - h
    A = I.con_fase(X, d, h)[nomi].to_numpy(float)
    prima = int(np.flatnonzero(np.isfinite(errori[:, 0]))[0])
    if not np.isfinite(errori[prima:n]).all():
        raise ValueError("Probabilità ufficiale mancante")
    A[:prima] = np.nan                                                         # la correzione si impara solo dove c'è la probabilità da correggere
    ind = per_indicatore(len(nomi))
    o = cammina(A, np.nan_to_num(errori), ind, G, i0, h, tagli(t)[0], quante=0, correzione=True)
    x, e, gg = F.contro_il_caso(o["punti"], 0.01 * h), errori[i0:n, 0].astype(float), n - i0
    comune = {"arena": arena, "h": h, "giorni": gg, "indipendenti": gg // h, "brier_ufficiale": (e ** 2).mean()}
    tab, somma, k0 = [], [], 0
    for g, S in ind:
        q = slice(k0, k0 + len(S))
        P, z = o["punti"][q], o["punti"][q][:, 1:].max(0)
        somma.append({**comune, "gruppo": g, "combinazioni": len(S), "quota_migliora": (P[:, 0] > 0).mean(), "migliore": P[:, 0].max() / gg, "migliore_per_caso_mediana": np.median(z) / gg, "migliore_per_caso_95": np.quantile(z, 0.95) / gg,
                      "p_migliore": (1 + (z >= P[:, 0].max()).sum()) / P.shape[1]})
        for j in np.argsort(-P[:, 0], kind="stable")[:righe]:
            D = e ** 2 - (e - np.nan_to_num(o["previsioni"][i0:n, k0 + j].astype(float))) ** 2
            tab.append({**comune, "gruppo": g, "combinazione": " + ".join(nomi[v] for v in S[j]), "tolto": D.mean(), "z": x["z"][k0 + j], "p": x["p"][k0 + j]}
                       | {f"tolto_{k}": D[(t[i0:n] >= pd.Timestamp(a, tz="UTC")) & (t[i0:n] < pd.Timestamp(b, tz="UTC"))].mean() for k, (a, b) in PERIODI[arena].items()})
        k0 += len(S)
    return {"tocco": pd.DataFrame(tab), "tocco_riassunto": pd.DataFrame(somma), "z_max": {"tocco": x["z_max"]}}


# ---------------------------------------------------------------- regole sì/no
def condizioni(X: pd.DataFrame, nomi: list[str]) -> pd.DataFrame:
    """Per ogni indicatore: è nel terzo basso, è nel terzo alto della propria storia passata. La fase del ciclo: su, giù."""
    C = {}
    for k in nomi:
        s = np.sign(X[k].to_numpy()) if k == "fase" else I.Q.terzi(X[k].to_numpy(float))
        C[f"{k} {'giù' if k == 'fase' else 'basso'}"], C[f"{k} {'su' if k == 'fase' else 'alto'}"] = s < 0, s > 0
    return pd.DataFrame(C, index=X.index)


def guadagno(pred: np.ndarray, y: np.ndarray) -> float:
    """Giorni azzeccati in più di chi fa le stesse chiamate in giorni a caso (il doppio, come somma di ±1)."""
    e = 2.0 * y - 1
    return float((pred * e).sum() - pred.sum() * e.mean())


def regole(d: pd.DataFrame, X: pd.DataFrame, h: int, ordine: int, in_piu: dict | None = None, mondi: int = POCHI, elenco: int = 15) -> dict:
    """Regole «A e B (e C)»: scelte ogni trimestre sul solo passato (procedura di V3); e le migliori col senno di poi. Contro gli stessi mercati finti."""
    t = d.index
    Y = esiti(np.column_stack([np.log(d["close"].to_numpy(float)), F.mercati(d["close"].to_numpy(float), tagli(t), mondi)]), h)
    y, n = I.K.esito(d["close"].to_numpy(), h), len(t) - h
    tab, liste, massimi = [], [], {"regole": np.full(mondi, -np.inf), "regole_migliori": np.full(mondi, -np.inf)}
    for arena, (da, _) in ARENE.items():
        base_f, extra_f = colonne(arena, in_piu)
        C = condizioni(I.con_fase(X, d, h), sum((base_f | extra_f).values(), []))
        conta = R.Conta(C.to_numpy(), ordine)
        corse = [R.cammina(conta, Y[:, w], t, h, None) for w in range(mondi + 1)]
        pred, prom, amm = corse[0]
        i0 = riga(t, da)
        a, U = pred[i0:n], np.array([guadagno(p[i0:n], Y[i0:n, w]) for w, (p, *_) in enumerate(corse)])
        x = F.contro_il_caso(U[None, :], h)
        massimi["regole"] = np.maximum(massimi["regole"], x["z_max"])
        o = {"arena": arena, "h": h, "condizioni": ordine, "regole": sum(comb(C.shape[1], k) for k in range(1, ordine + 1)), **R.punteggio(pred, y, t, h, pd.Timestamp(da, tz="UTC")),
             "promesse": np.nanmean(np.where(a != 0, prom[i0:n], np.nan)) if (a != 0).any() else np.nan, "ammesse_medie": amm, "z": x["z"][0], "p": x["p"][0]}
        for k, (x1, x2) in PERIODI[arena].items():
            z = R.punteggio(pred, y, t, h, pd.Timestamp(x1, tz="UTC"), pd.Timestamp(x2, tz="UTC"))
            o |= {f"vant_{k}": z["vantaggio"], f"nind_{k}": z["n_indip"]}
        # col senno di poi, dentro la valutazione
        N = np.asarray(conta.tratto(Y[:, 0], i0, n)[0], float)
        ok = np.flatnonzero(N >= R.minimo(h))
        if len(ok):
            S, N = np.array([conta.tratto(Y[:, w], i0, n)[1][ok] for w in range(mondi + 1)], np.float32).T, N[ok]
            base = Y[i0:n].mean(0, dtype=float)
            D = S - N[:, None] * base                                           # rialzi in più del solito
            m, s = D[:, 1:].mean(1), np.maximum(D[:, 1:].std(1), h)
            z = (D - m[:, None]) / s[:, None]
            massimi["regole_migliori"] = np.maximum(massimi["regole_migliori"], np.abs(z[:, 1:]).max(0))
            q = S / N[:, None]
            for j in np.argsort(-np.abs(z[:, 0]), kind="stable")[:elenco]:
                su = z[j, 0] > 0
                liste.append({"arena": arena, "h": h, "condizioni": ordine, "regola": conta.nome(ok[j], list(C.columns)), "verso": "su" if su else "giù", "giorni": int(N[j]), "azzeccate": q[j, 0] if su else 1 - q[j, 0],
                              "base": base[0] if su else 1 - base[0], "z": abs(z[j, 0])})
            q = np.maximum(q, 1 - q).max(0)
            o |= {"regole_con_dati": len(ok), "migliore_vera": q[0], "migliore_per_caso_mediana": np.median(q[1:])}
        tab.append(o)
    return {"regole": pd.DataFrame(tab), "regole_migliori": pd.DataFrame(liste), "z_max": massimi}
