"""Backtest V6: modelli che guardano tutti gli indicatori insieme, o un blocco alla volta (tecnica, notizie, aspettative, ...), sul mercato vero e su quelli finti.

Ogni modello parte dalla frequenza passata dell'esito e la sposta poco: a priori lo spostamento tipico è di 7 punti (varianza 0,005).
"""

from __future__ import annotations

import numpy as np

import motore as M

PRIORE = 0.005                                                                 # varianza a priori dello spostamento dalla frequenza passata
OGNI = 3                                                                       # i modelli non lineari imparano da un giorno su tre: gli esiti si sovrappongono
ANNI = {"frequenza: ultimi 2 anni": 2, "frequenza: ultimi 4 anni": 4}
SIMILI, LONTANI = 15, 30                                                       # quanti episodi passati, e quanti giorni almeno tra l'uno e l'altro


def distanza(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Media dei quadrati delle differenze: 2 tra due giorni presi a caso."""
    d = (a * a).sum(1)[:, None] + (b * b).sum(1)[None, :] - 2 * a @ b.T
    return np.maximum(d, 0) / a.shape[1]


def episodi(D: np.ndarray, passo: int = OGNI) -> np.ndarray:
    """Per ogni riga, le colonne dei SIMILI giorni passati più vicini, distanti tra loro almeno LONTANI giorni (-1 se finiscono)."""
    D, r = D.copy(), LONTANI // passo
    out = np.full((len(D), SIMILI), -1)
    righe, colonne = np.arange(len(D)), np.arange(D.shape[1])
    for k in range(SIMILI):
        c = D.argmin(1)
        buona = np.isfinite(D[righe, c])
        out[buona, k] = c[buona]
        D[np.abs(colonne[None, :] - c[:, None]) < r] = np.inf
    return out


def prevedi(A: np.ndarray, Y: np.ndarray, gruppi: dict[str, np.ndarray], pista: int, inizio: int, h: int, peso: int, da: int = 0, puliti: np.ndarray | None = None) -> tuple[dict[str, np.ndarray], np.ndarray, int]:
    """Spostamento dalla frequenza passata: giorni x mercati, per ogni modello. h: giorni perché l'esito sia noto. peso: giorni che un esito occupa in media.

    - «lineare»: regressione regolarizzata; il segnale atteso è lo stesso qualunque sia il numero di indicatori.
    - «simili»: processo gaussiano, conta di più ciò che accadde nei giorni più somiglianti.
    - «episodi»: la media dei 15 episodi passati più somiglianti.
    - «frequenza»: la sola frequenza degli ultimi 2 o 4 anni al posto di quella di tutta la storia.
    Si provano i gruppi uno alla volta, poi «tutto» e, se `puliti` (sì/no per indicatore) non è vero per tutti, «solo dati di allora».
    Nelle somiglianze di un insieme di gruppi ogni gruppo pesa allo stesso modo."""
    giorni = M.ristime(len(A), pista, inizio)
    a0, n, W, Y = giorni[0], len(A), Y.shape[1], Y.astype(np.float32)
    media = np.zeros((n - a0, W), np.float32)
    insiemi = {"tutto": np.ones(A.shape[1], bool)} | ({} if puliti is None or puliti.all() else {"solo dati di allora": puliti})
    nomi = [f"{m}: {g}" for g in [*gruppi, *insiemi] for m in ("lineare", "simili")] + [f"episodi: {g}" for g in insiemi] + list(ANNI)
    out = {k: np.zeros((n - a0, W), np.float32) for k in nomi}
    for _, i, f, fine, vivi, Z, nuovi in M.blocchi(A, giorni, h, da):
        m = Y[da:fine].mean(0) if fine > da else np.zeros(W, np.float32)
        s = slice(i - a0, f - a0)
        media[s] = m
        for k, anni in ANNI.items():
            if fine - da > 365 * anni:
                out[k][s] = Y[fine - 365 * anni:fine].mean(0) - m
        if not len(vivi):
            continue
        E = Y[da:fine] - m
        q = np.arange((fine - da - 1) % OGNI, fine - da, OGNI)                 # l'ultimo giorno con esito noto c'è sempre
        ZG, ZE, Zq, Eq = Z.T @ Z, Z.T @ E, Z[q], E[q]

        def lineare(g, c):
            H = ZG[np.ix_(c, c)].astype(float) + np.eye(len(c)) * 0.25 * peso * len(c) / PRIORE      # noqa: B023
            out[f"lineare: {g}"][s] = nuovi[:, c] @ np.linalg.solve(H, ZE[c]).astype(np.float32)      # noqa: B023

        def simili(g, T, N):
            P = np.exp(-T / 2).astype(float)
            P[np.diag_indices(len(P))] += 0.25 * peso / OGNI / PRIORE
            out[f"simili: {g}"][s] = np.exp(-N / 2) @ np.linalg.solve(P, Eq).astype(np.float32)      # noqa: B023

        D = {}
        for g, idx in gruppi.items():
            c = np.flatnonzero(np.isin(vivi, idx))
            if not len(c):
                continue
            D[g, "tutto"] = distanza(Zq[:, c], Zq[:, c]), distanza(nuovi[:, c], Zq[:, c])
            if len(insiemi) > 1:
                p = c[puliti[vivi[c]]]
                if len(p):
                    D[g, "solo dati di allora"] = D[g, "tutto"] if len(p) == len(c) else (distanza(Zq[:, p], Zq[:, p]), distanza(nuovi[:, p], Zq[:, p]))
            lineare(g, c)
            simili(g, *D[g, "tutto"])
        for g, buoni in insiemi.items():
            c = np.flatnonzero(buoni[vivi] & np.isin(vivi, np.concatenate(list(gruppi.values()))))
            if not len(c):
                continue
            T, N = (sum(v[k] for (_, u), v in D.items() if u == g) / sum(u == g for _, u in D) for k in (0, 1))
            k = episodi(N)
            v = np.where((k >= 0)[:, :, None], Eq[np.maximum(k, 0)], 0).sum(1)
            out[f"episodi: {g}"][s] = v / ((k >= 0).sum(1)[:, None] + 0.25 / PRIORE)
            lineare(g, c)
            simili(g, T, N)
    return out, media, int(a0)


def alberi(arg) -> np.ndarray:
    """Alberi decisionali in serie (gradient boosting) su tutti gli indicatori, per un mercato: spostamento dalla frequenza passata. Ristimati ogni sei mesi."""
    from sklearn.ensemble import HistGradientBoostingClassifier

    A, y, pista, inizio, h, da, seme = arg
    giorni = M.ristime(len(A), pista, inizio)
    x, modello = np.zeros(len(A) - giorni[0]), None
    for j, i, f, fine, vivi, Z, nuovi in M.blocchi(A, giorni, h, da):
        if i < inizio:
            continue
        if modello is None or j % 2 == 0:
            modello = HistGradientBoostingClassifier(max_iter=60, learning_rate=0.05, max_leaf_nodes=6, min_samples_leaf=max(60, 2 * h), l2_regularization=10.0, max_features=0.2, random_state=seme).fit(Z[::OGNI], y[da:fine][::OGNI])
            tenuti = vivi
        c = np.searchsorted(vivi, tenuti)
        x[i - giorni[0]:f - giorni[0]] = modello.predict_proba(nuovi[:, c])[:, 1] - y[da:fine].mean()
    return x.astype(np.float32)


# ---------------------------------------------------------------- misure, uguali per tutti i modelli
def punti(x: np.ndarray, media: np.ndarray, Y: np.ndarray) -> np.ndarray:
    """Errore quadratico tolto alla frequenza passata, per mercato: somma sui giorni con esito."""
    e = Y - media
    return (2 * x * e - x * x).sum(0, dtype=float)


def giudizio(P: np.ndarray, minimo: float) -> dict:
    """P: prove x mercati, il vero in colonna 0. z contro tutti i mercati insieme, p contro quelli finti."""
    z = (P - P.mean(1, keepdims=True)) / (P.std(1, keepdims=True) + minimo)
    return {"z": z, "p": (P >= P[:, :1] - 1e-9).sum(1) / P.shape[1]}


def corretto(z: np.ndarray, massimi: np.ndarray) -> np.ndarray:
    """Quota dei mercati (vero compreso) in cui la migliore di tutte le prove arriva almeno a z."""
    m = np.sort(np.r_[np.inf, massimi[1:]])
    return (len(m) - np.searchsorted(m, np.asarray(z, float) - 1e-6)) / len(m)


def classi(p: np.ndarray, y: np.ndarray, bordi=(0.0, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 1.0)) -> list[dict]:
    """Quando il modello dice tra a e b, quante volte succede davvero."""
    return [{"da": a, "a": b, "giorni": int(k.sum()), "detto": p[k].mean(), "successo": y[k].mean()} for a, b in zip(bordi[:-1], bordi[1:]) if (k := (p >= a) & (p < b)).any()]
