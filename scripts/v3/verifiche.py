"""Verifiche AGGIUNTE DOPO I RISULTATI del Backtest V3. Servono a mettere in difficoltà l'unico candidato (la fase del ciclo).

1. Mercati finti più severi: blocchi lunghi di giorni veri, che conservano i trend di mesi ma non il calendario degli halving.
2. Risultato ciclo per ciclo e su tutte le partenze non sovrapposte.
3. Massimi e minimi definiti dal ribasso (il massimo storico prima di un crollo del 70-80%), non dall'epoca.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

import cicli as CI
import condizioni as K
import ricerca as R

BLOCCHI = (90, 180, 365)


def percorsi_a_blocchi(c: np.ndarray, S: int, media: int, seme: int = 11) -> np.ndarray:
    """Bootstrap stazionario dei rendimenti giornalieri: trend e volatilità restano dentro i blocchi."""
    r, g = np.diff(np.log(c)), np.random.default_rng(seme)
    n = len(r)
    nuovo = g.random((S, n)) < 1 / media
    nuovo[:, 0] = True
    inizio = g.integers(0, n, (S, n))
    ult = np.maximum.accumulate(np.where(nuovo, np.arange(n), 0), axis=1)
    i = (np.take_along_axis(inizio, ult, 1) + np.arange(n) - ult) % n
    return np.c_[np.zeros(S), np.cumsum(r[i], 1)]


def fase_severa(d: pd.DataFrame, S: int = 2000) -> pd.DataFrame:
    c, t, righe = d["close"].to_numpy(), d.index, []
    lc = np.log(c)[None, :]
    for L in BLOCCHI:
        F = percorsi_a_blocchi(c, S, L)
        for h in (30, 90, 180, 365):
            v = float(CI._vantaggio(CI.analogo(lc, t, h), lc, t, h)[1][0])
            f = CI._vantaggio(CI.analogo(F, t, h), F, t, h)[1]
            righe.append({"blocco_medio_giorni": L, "h": h, "vantaggio": v, "finti_mediana": np.median(f), "finti_95": np.quantile(f, 0.95), "p": (1 + (f >= v).sum()) / (S + 1)})
    return pd.DataFrame(righe)


def fase_per_ciclo(d: pd.DataFrame) -> pd.DataFrame:
    c, t, righe = d["close"].to_numpy(), d.index, []
    for h in (30, 90, 180, 365):
        y, p = K.esito(c, h), CI.analogo(np.log(c), t, h)
        m = (t >= R.VALUTAZIONE) & np.isfinite(y)
        partenze = [np.mean((p[i] > 0) == (y[i] > 0)) for i in (np.flatnonzero(m)[o::h] for o in range(h))]
        for e in (2, 3, 4):
            q = m & (np.searchsorted(K.HALVING, t, side="right") == e)
            for verso, z in (("su", 1), ("giù", -1)):
                w = q & (p == z)
                righe.append({"h": h, "epoca": e, "chiamata": verso, "giorni": int(w.sum()), "azzeccate": ((p[w] > 0) == (y[w] > 0)).mean() if w.any() else np.nan, "sempre_su_nell_epoca": y[q].mean(),
                              "partenze_mediana": np.median(partenze), "partenze_min": np.min(partenze), "partenze_max": np.max(partenze)})
    return pd.DataFrame(righe)


def crolli(lc: np.ndarray, soglia: float) -> list[list[tuple[int, int, bool]]]:
    """Per ogni percorso: (giorno del massimo storico, giorno del minimo, chiuso) dei ribassi oltre la soglia. Chiuso = nuovo massimo dopo."""
    lc = np.atleast_2d(lc)
    S, n = lc.shape
    ath, ia, basso, ib, conf = lc[:, 0].copy(), np.zeros(S, int), lc[:, 0].copy(), np.zeros(S, int), np.zeros(S, bool)
    out, lim = [[] for _ in range(S)], np.log(1 - soglia)
    for i in range(1, n):
        x = lc[:, i]
        su = x > ath
        for k in np.flatnonzero(su & conf):
            out[k].append((int(ia[k]), int(ib[k]), True))
        ath, ia = np.where(su, x, ath), np.where(su, i, ia)
        giu = su | (x < basso)
        basso, ib = np.where(giu, x, basso), np.where(giu, i, ib)
        conf = np.where(su, False, conf | (x - ath <= lim))
    for k in np.flatnonzero(conf):
        out[k].append((int(ia[k]), int(ib[k]), False))
    return out


def regolarita(ev: list[tuple[int, int, bool]]) -> tuple[float, float]:
    """Tra tre crolli consecutivi: di quanti giorni differiscono i due intervalli massimo-massimo e minimo-minimo. Il più regolare."""
    if len(ev) < 3:
        return np.nan, np.nan
    a, b = np.array([e[0] for e in ev]), np.array([e[1] for e in ev])
    return float(np.abs(np.diff(a, 2)).min()), float(np.abs(np.diff(b, 2)).min())


def tempi_crolli(d: pd.DataFrame, S: int = 3000):
    c, t = d["close"].to_numpy(), d.index
    g = lambda i: (t[i] - pd.Timedelta(days=1)).date()  # noqa: E731
    F = {"segno casuale": CI.percorsi_finti(c, S, 21), "blocchi da 180 giorni": percorsi_a_blocchi(c, S, 180, 22)}
    ev, pr = [], []
    for s in (0.6, 0.7, 0.75, 0.8):
        v = crolli(np.log(c), s)[0]
        for k, (a, b, chiuso) in enumerate(v):
            ev.append({"soglia": s, "massimo": g(a), "prezzo_massimo": round(c[a], 2), "minimo": g(b), "prezzo_minimo": round(c[b], 2), "ribasso_pct": 100 * (c[b] / c[a] - 1), "giorni_massimo_minimo": b - a,
                       "giorni_dal_massimo_prima": a - v[k - 1][0] if k else np.nan, "giorni_dal_minimo_prima": b - v[k - 1][1] if k else np.nan, "chiuso": chiuso})
        o = regolarita(v)
        for nome, f in F.items():
            z = [crolli(f[i:i + 1000], s) for i in range(0, S, 1000)]
            z = [e for b in z for e in b]
            q = np.array([regolarita(e) for e in z])
            ok = np.isfinite(q[:, 0])
            p = lambda m: (1 + m[ok].sum()) / (ok.sum() + 1)  # noqa: E731
            pr.append({"soglia": s, "crolli_osservati": len(v), "finti": nome, "finti_con_3_crolli": ok.mean(), "scarto_intervalli_massimi": o[0], "scarto_intervalli_minimi": o[1],
                       "mediana_finti_massimi": np.nanmedian(q[:, 0]) if ok.any() else np.nan, "mediana_finti_minimi": np.nanmedian(q[:, 1]) if ok.any() else np.nan,
                       "p_massimi": p(q[:, 0] <= o[0]), "p_minimi": p(q[:, 1] <= o[1]), "p_insieme": p((q[:, 0] <= o[0]) & (q[:, 1] <= o[1]))} if np.isfinite(o[0]) else {"soglia": s, "crolli_osservati": len(v), "finti": nome})
    return pd.DataFrame(ev), pd.DataFrame(pr)


# ---------------------------------------------------------------- filtri sulla fase (famiglia chiusa: 4 filtri x 3 orizzonti)
FILTRI = ("nessuno", "cicli passati unanimi", "trend SMA200 concorde", "unanimi e trend concorde")


def filtrate(lc: np.ndarray, t: pd.DatetimeIndex, h: int) -> dict[str, np.ndarray]:
    """lc: (percorsi x giorni). Chiamate della fase, tenute solo quando il filtro è d'accordo."""
    n, H = lc.shape[1], t.searchsorted(K.HALVING)
    fase, k = K.fase(t), np.searchsorted(H, np.arange(n), side="right") - 1
    segni, m = np.zeros(lc.shape), np.zeros(n)
    for j in range(len(H) - 1):
        q = np.flatnonzero(k > j)
        i = H[j] + fase[q].astype(int)
        ok = i + h <= q
        q, i = q[ok], i[ok]
        segni[:, q] += np.sign(lc[:, i + h] - lc[:, i])
        m[q] += 1
    p = CI.analogo(lc, t, h)
    un = np.where((np.abs(segni) == m) & (m > 0), p, 0)
    e = np.exp(lc - lc.max(1, keepdims=True))
    cs = np.cumsum(np.c_[np.zeros(len(e)), e], 1)
    sma = np.full(lc.shape, np.nan)
    sma[:, 199:] = (cs[:, 200:] - cs[:, :-200]) / 200
    tr = np.where(e > sma, 1, -1)
    return {"nessuno": p, "cicli passati unanimi": un, "trend SMA200 concorde": np.where(tr == p, p, 0), "unanimi e trend concorde": np.where(tr == un, un, 0)}


def fase_filtrata(d: pd.DataFrame, S: int = 2000) -> pd.DataFrame:
    c, t, righe, nulli = d["close"].to_numpy(), d.index, [], []
    lc = np.log(c)[None, :]
    F = np.concatenate([percorsi_a_blocchi(c, S // 2, 180, 31), CI.percorsi_finti(c, S - S // 2, 32) - np.log(c[0])])
    for h in (90, 180, 365):
        y, a, b = K.esito(c, h), filtrate(lc, t, h), filtrate(F, t, h)
        for f in FILTRI:
            r = {"filtro": f, "h": h, **R.punteggio(a[f][0], y, t, h)}
            for n, x, z in R.PERIODI:
                w = R.punteggio(a[f][0], y, t, h, pd.Timestamp(x, tz="UTC"), pd.Timestamp(z, tz="UTC"))
                r |= {f"azz_{n}": w["azzeccate"], f"vant_{n}": w["vantaggio"], f"nind_{n}": w["n_indip"]}
            v = CI._vantaggio(b[f], F, t, h)[1]
            nulli.append(v)
            righe.append(r | {"finti_95": np.quantile(v, 0.95), "p": (1 + (v >= r["vantaggio"]).sum()) / (len(v) + 1)})
    V, r = np.array(nulli).T, pd.DataFrame(righe)
    s = V.std(0)
    r["p_corretto"] = (1 + ((V / s).max(1)[:, None] >= r["vantaggio"].to_numpy() / s).sum(0)) / (len(V) + 1)
    return r


# ---------------------------------------------------------------- calendario dei crolli, previsto con i soli cicli precedenti
def calendario_crolli(d: pd.DataFrame, soglia: float = 0.75, da: str = "2013-06-01") -> pd.DataFrame:
    """Massimo atteso = massimo prima + intervallo medio tra massimi. Minimo atteso = massimo + durata media. Livello del minimo = ribasso medio."""
    c, t = d["close"].to_numpy(), d.index
    ev = [e for e in crolli(np.log(c), soglia)[0] if t[e[0]] >= pd.Timestamp(da, tz="UTC")]
    g = lambda i: (t[0] + pd.Timedelta(days=float(i) - 1)).date()  # noqa: E731
    A, B = [e[0] for e in ev], [e[1] for e in ev]
    ult = int(np.argmax(c))
    out = []
    for k in range(1, len(ev) + 1):
        a = A[k] if k < len(ev) else ult                                       # l'ultimo massimo è provvisorio: nessun crollo del 75% nei dati
        dur, rib = np.mean([B[j] - A[j] for j in range(k)]), np.mean([c[B[j]] / c[A[j]] for j in range(k)])
        if k >= 2:
            x = A[k - 1] + np.mean(np.diff(A[:k]))
            out.append({"evento": "massimo", "previsto": g(x), "reale": g(a), "errore_giorni": a - x, "provvisorio": k == len(ev), "prezzo_reale": c[a]})
        x = a + dur
        r = {"evento": "minimo", "previsto": g(x), "prezzo_previsto": c[a] * rib}
        out.append(r | ({"reale": g(B[k]), "errore_giorni": B[k] - x, "provvisorio": False, "prezzo_reale": c[B[k]], "errore_prezzo_pct": 100 * (c[a] * rib / c[B[k]] - 1)} if k < len(ev) else {"provvisorio": True}))
    A.append(ult)
    top = ult + np.mean(np.diff(A))
    dur = np.mean([b - a for a, b in zip(A, B)])
    out += [{"evento": "prossimo massimo", "previsto": g(top)}, {"evento": "minimo successivo", "previsto": g(top + dur)}, {"evento": "minimo, da minimo a minimo", "previsto": g(B[-1] + np.mean(np.diff(B)))}]
    return pd.DataFrame(out)


def quattro_anni_fissi(d: pd.DataFrame) -> pd.DataFrame:
    """La stessa regola senza halving: com'è andata 1.461, 2.922 e 4.383 giorni fa. Più il solo periodo dal 2022."""
    c, t, righe = d["close"].to_numpy(), d.index, []
    lc, i = np.log(c), np.arange(len(c))
    for h in (90, 180, 365):
        s = np.zeros(len(c))
        for k in (1, 2, 3):
            q = i - k * 1461
            ok = (q >= 0) & (q + h <= i)
            s[ok] += lc[q[ok] + h] - lc[q[ok]]
        y = K.esito(c, h)
        for nome, p in (("fase dall'halving", CI.analogo(lc, t, h)), ("quattro anni fissi", np.sign(s))):
            for periodo, da in (("dal 2017", R.VALUTAZIONE), ("dal 2022", R.DAL_2022)):
                righe.append({"regola": nome, "h": h, "periodo": periodo, **R.punteggio(p, y, t, h, da)})
    return pd.DataFrame(righe)


# ---------------------------------------------------------------- il 54% a un giorno dei modelli: basta a coprire i costi?
UN_GIORNO = (("FORESTA", "prezzo", "ultimi 4 anni", 0.5), ("FORESTA", "prezzo e macro", "tutto il passato", 0.5), ("FORESTA", "prezzo e macro", "ultimi 4 anni", 0.5), ("BOOST", "prezzo", "tutto il passato", 0.6))


def _un_giorno(a):
    import modelli as M
    return M.lavoro(a)


def un_giorno(d: pd.DataFrame, uff: pd.DataFrame, lavori: int = 3) -> pd.DataFrame:
    """Le quattro celle promosse, più la regola banale «il contrario di ieri». Rendimenti medi per giorno, in punti base; costo per ogni cambio di posizione."""
    from concurrent.futures import ProcessPoolExecutor

    import modelli as M
    X, c, t = K.caratteristiche(d, uff), d["close"].to_numpy(), d.index
    ins, y = {"prezzo": K.PER_MODELLI, "prezzo e macro": K.PER_MODELLI + K.PER_MODELLI_UFF}, K.esito(c, 1)
    chiavi = list(dict.fromkeys((i, f) for _, i, f, _ in UN_GIORNO))
    with ProcessPoolExecutor(lavori) as ex:
        P = dict(zip(chiavi, ex.map(_un_giorno, [(X[ins[i]].to_numpy(), c, t, 1, f, R.FINESTRE[f]) for i, f in chiavi])))
    r1 = np.r_[np.diff(np.log(c)), np.nan]
    m = (t >= R.VALUTAZIONE) & np.isfinite(y)
    casi = {}
    for modello, i, f, soglia in UN_GIORNO:
        x = np.nan_to_num(P[i, f][3][:, M.NOMI.index(modello)], nan=0.5)
        casi[f"{modello} | {i} | {f} | {soglia}"] = np.where(x >= soglia, 1, np.where(1 - x >= soglia, -1, 0))
    casi["il contrario di ieri"] = -np.sign(np.r_[0, r1[:-1]])
    casi["come ieri"] = np.sign(np.r_[0, r1[:-1]])
    casi["sempre su"] = np.ones(len(c))
    righe = []
    for nome, p in casi.items():
        p = np.where(m, np.nan_to_num(p), 0)
        for per, da in (("dal 2017", R.VALUTAZIONE), ("dal 2022", R.DAL_2022)):
            q = m & (t >= da)
            s, u = p[q], r1[q]
            lordo, giri = (s * u).mean(), np.abs(np.diff(np.r_[0, s])).mean()
            righe.append({"regola": nome, "periodo": per, "giorni": int((s != 0).sum()), "azzeccate": ((s > 0) == (u > 0))[s != 0].mean(), "lordo_bp_giorno": 1e4 * lordo, "cambi_per_giorno": giri,
                          "netto_bp_costo_10": 1e4 * lordo - 10 * giri, "netto_bp_costo_30": 1e4 * lordo - 30 * giri, "costo_di_pareggio_bp": 1e4 * lordo / giri if giri else np.nan})
    return pd.DataFrame(righe)


def senza_halving(d: pd.DataFrame, uff: pd.DataFrame) -> pd.DataFrame:
    """La stessa ricerca di regole (1 e 2 condizioni) togliendo le condizioni sul semestre dall'halving."""
    C = K.condizioni(K.caratteristiche(d, uff))
    via = [c for c in C.columns if "halving" in c]
    r = R.esegui(d, C.drop(columns=via), False)
    return r.assign(condizioni_tolte=len(via))


def regole_scelte(d: pd.DataFrame, uff: pd.DataFrame, h: int = 14, anni: str = "ultimi 4 anni") -> pd.DataFrame:
    """Quali condizioni singole sono state scelte, in quanti trimestri, e come sono andate nei trimestri in cui erano in uso."""
    C, y, t = K.condizioni(K.caratteristiche(d, uff)), np.nan_to_num(K.esito(d["close"].to_numpy(), h)), d.index
    ok, A, Q, a0, g = np.isfinite(K.esito(d["close"].to_numpy(), h)), C.to_numpy() > 0, R.trimestri(t), t.searchsorted(R.INIZIO), R.FINESTRE[anni]
    righe = []
    for q, qf in zip(Q[:-1], Q[1:]):
        f = max(q - h + 1, a0)
        s = a0 if g is None else max(a0, q - g)
        if f - s < 365:
            continue
        k, v, _, _ = R.scegli(A[s:f].sum(0).astype(float), (A[s:f] * y[s:f, None]).sum(0), y[s:f].mean(), h)
        for i, z in zip(k, v):
            w = np.flatnonzero(A[q:qf, i] & ok[q:qf]) + q
            righe.append({"regola": C.columns[i], "verso": "su" if z > 0 else "giù", "giorni": len(w), "giuste": int(((y[w] > 0) == (z > 0)).sum())})
    r = pd.DataFrame(righe).groupby(["regola", "verso"]).agg(trimestri=("giorni", "size"), giorni=("giorni", "sum"), giuste=("giuste", "sum")).reset_index()
    return r.assign(h=h, azzeccate=r["giuste"] / r["giorni"].where(r["giorni"] > 0)).sort_values("giorni", ascending=False)


FORZA = ("entro 3% dalla resistenza 20g", "entro 3% dalla resistenza 90g", "Bollinger50 > 2", "RSI7 > 80", "RSI14 > 70", "rottura massimo 20g")


def forza(d: pd.DataFrame, uff: pd.DataFrame) -> pd.DataFrame:
    """Le condizioni di forza scelte più spesso a 14 giorni, guardate anno per anno. Descrizione: sono state scelte su questi stessi dati."""
    C, t, righe = K.condizioni(K.caratteristiche(d, uff)), d.index, []
    for h in (7, 14, 30):
        y = K.esito(d["close"].to_numpy(), h)
        for k in FORZA:
            p = np.where(C[k].to_numpy() > 0, 1, 0)
            for n, a, b in (("2012-16", "2012-01-01", "2017-01-01"), ("2017-21", "2017-01-01", "2022-01-01"), ("2022-23", "2022-01-01", "2024-01-01"), ("2024-25", "2024-01-01", "2026-01-01")):
                z = R.punteggio(p, y, t, h, pd.Timestamp(a, tz="UTC"), pd.Timestamp(b, tz="UTC"))
                righe.append({"h": h, "condizione": k, "periodo": n, **{q: z[q] for q in ("n", "n_indip", "azzeccate", "sempre_su")}})
    return pd.DataFrame(righe)


# ---------------------------------------------------------------- tutte le condizioni singole, giudicate insieme
TRATTI = (("2012-16", "2012-01-01", "2017-01-01"), ("2017-21", "2017-01-01", "2022-01-01"), ("2022-23", "2022-01-01", "2024-01-01"), ("2024-25", "2024-01-01", "2026-01-01"))
FAMIGLIE = {"2012-25": (0, 1, 2, 3), "2017-25": (1, 2, 3), "2022-25": (2, 3)}
BREVI = tuple(h for h in K.ORIZZONTI if h <= 90)


def _conti(d: pd.DataFrame, uff: pd.DataFrame):
    """(orizzonti x tratti x condizioni): giorni attivi, rialzi; e (orizzonti x tratti): tasso di base."""
    A, c, t = K.condizioni(K.caratteristiche(d, uff)).to_numpy(np.float32), d["close"].to_numpy(), d.index
    N, U, B = [], [], []
    for h in BREVI:
        y = K.esito(c, h)
        for _, a, b in TRATTI:
            q = (t >= pd.Timestamp(a, tz="UTC")) & (t < pd.Timestamp(b, tz="UTC")) & np.isfinite(y)
            N.append(A[q].sum(0)), U.append(y[q].astype(np.float32) @ A[q]), B.append(y[q].mean())
    f = (len(BREVI), len(TRATTI))
    return np.array(N, float).reshape(*f, -1), np.array(U, float).reshape(*f, -1), np.array(B).reshape(f)


def _finto_conti(a):
    d, uff, seme = a
    return _conti(K.segno_casuale(d, seme), uff)


def _forza_statistica(N, U, B, tratti):
    """Rialzi oltre il tasso di base del proprio tratto, per radice dei giorni attivi. Il segno dice il verso."""
    i = list(tratti)
    n = N[..., i, :].sum(-2)
    with np.errstate(invalid="ignore", divide="ignore"):
        return n, np.where(n > 0, (U[..., i, :] - B[..., i, None] * N[..., i, :]).sum(-2) / np.sqrt(n), 0.0)


def condizioni_singole(d: pd.DataFrame, uff: pd.DataFrame, S: int = 400, lavori: int = 4) -> pd.DataFrame:
    from concurrent.futures import ProcessPoolExecutor
    nomi = list(K.condizioni(K.caratteristiche(d, uff)).columns)
    N, U, B = _conti(d, uff)
    with ProcessPoolExecutor(lavori) as ex:
        F = [np.array(z) for z in zip(*ex.map(_finto_conti, [(d, uff, 50_000 + s) for s in range(S)], chunksize=10))]
    out = []
    for fam, tr in FAMIGLIE.items():
        n, z = _forza_statistica(N, U, B, tr)
        _, fz = _forza_statistica(*F, tr)
        sd = fz.std(0)
        ok = (n >= np.maximum(40, 3 * np.array(BREVI))[:, None]) & (sd > 0)
        zs, fs = np.where(ok, z / np.where(sd > 0, sd, 1), 0), np.where(ok, fz / np.where(sd > 0, sd, 1), 0)
        massimo = np.abs(fs).reshape(S, -1).max(1)
        for i, h in enumerate(BREVI):
            for j in np.flatnonzero(ok[i]):
                su = z[i, j] > 0
                r = {"famiglia": fam, "celle_provate": int(ok.sum()), "h": h, "condizione": nomi[j], "verso": "su" if su else "giù", "giorni": int(n[i, j]),
                     "p": (1 + (np.abs(fz[:, i, j]) >= abs(z[i, j])).sum()) / (S + 1), "p_corretto": (1 + (massimo >= abs(zs[i, j])).sum()) / (S + 1)}
                u = U[i, list(tr), j].sum() / n[i, j]
                r["azzeccate"] = u if su else 1 - u
                for k in tr:
                    b, w = B[i, k], N[i, k, j]
                    r |= {f"azz_{TRATTI[k][0]}": np.nan if not w else (U[i, k, j] / w if su else 1 - U[i, k, j] / w), f"base_{TRATTI[k][0]}": b if su else 1 - b, f"giorni_{TRATTI[k][0]}": int(w)}
                out.append(r)
    return pd.DataFrame(out).sort_values(["famiglia", "p_corretto", "p"]).reset_index(drop=True)


def segnale_forza(d: pd.DataFrame, uff: pd.DataFrame, nome: str = "Bollinger50 > 2") -> pd.DataFrame:
    """Il candidato breve: quanto spesso si accende, quanto rende e che cosa succede quando sbaglia. Un episodio = giorni accesi a meno di h giorni."""
    a, c, t, righe = K.condizioni(K.caratteristiche(d, uff))[nome].to_numpy() > 0, d["close"].to_numpy(), d.index, []
    for h in (7, 14, 30):
        r = np.r_[c[h:] / c[:-h] - 1, np.full(h, np.nan)]
        for n, x, z in (("2012-25", "2012-01-01", "2026-01-01"), *TRATTI, ("2022-25", "2022-01-01", "2026-01-01")):
            m = (t >= pd.Timestamp(x, tz="UTC")) & (t < pd.Timestamp(z, tz="UTC")) & np.isfinite(r)
            q = m & a
            i = R.indipendenti(np.flatnonzero(q), h)
            righe.append({"h": h, "periodo": n, "giorni": int(q.sum()), "quota_giorni": q.sum() / m.sum(), "indipendenti": len(i), "azzeccate": (r[q] > 0).mean(), "azzeccate_indipendenti": (r[i] > 0).mean(), "sempre_su": (r[m] > 0).mean(),
                          "medio_pct": 100 * r[q].mean(), "mediano_pct": 100 * np.median(r[q]), "medio_sempre_pct": 100 * r[m].mean(), "medio_quando_sbaglia_pct": 100 * r[q & (r < 0)].mean(), "peggiore_pct": 100 * r[q].min()})
    return pd.DataFrame(righe)
