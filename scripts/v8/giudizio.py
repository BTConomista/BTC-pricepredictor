"""Backtest V8: il giudizio. Quanti metodi sembrano buoni dal 2024, quanti ne sarebbero usciti per caso, e che fine fanno i migliori negli altri anni.

    python scripts/v8/giudizio.py --lavoro CARTELLA --out analysis/backtest-v8/risultati
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import json
import multiprocessing
import pickle
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import banco as B
import combinazioni as K
import numpy as np
import pandas as pd

import statistica as st

PARTI = ("prezzi", "orologio", "esterni", "posizioni", "apprendimento", "apprendimento_ore", "serie", "oracoli", "gestione")
TAGLI = {"2024-25": B.PROVA, "2018-23": B.PASSATO, "2024": B.ANNO24, "2025": B.ANNO25} | {k: v for k, v in B.BIENNI.items() if k != "2024-25"}
DUE = {"2024-25": B.PROVA, "2018-23": B.PASSATO}
LIVELLO, GIRI_GRUPPI, PRIMI = 2.5, 200, 50
COSTI = {"0,10%": 1.0, "0,05%": 0.5, "0,02%": 0.2, "nessuno": 0.0}                # quanto pesa ogni livello di costo rispetto allo 0,10%
F = np.float32


# ---------------------------------------------------------------- tutti i metodi insieme
class Piscina:
    """Regole semplici (con i loro numeri settimanali) e combinazioni (ricalcolabili). Z: guadagni in eccesso del 2024-25, normalizzati."""

    def __init__(self, base: B.Magazzino, s: np.ndarray, nomi: list[str], processi: int = 4):
        self.base, self.s, self.nomi = base, s, nomi
        e = base.eccesso(B.PROVA)
        Z, V, T, W = [B.normali(e)], [], [{k: base.punteggi(v) for k, v in TAGLI.items()}], [{k: B.guadagni(base.g[d], base.x[d], base.k[d]) for k, d in DUE.items()}]
        _g["b"], pezzi = base.b, K.prepara(s)
        with ProcessPoolExecutor(processi, mp_context=multiprocessing.get_context("fork")) as ex:
            for z, t, v, w in ex.map(_combina, pezzi, chunksize=4):
                W.append(w)
                Z.append(z)
                T.append(t)
                V.append(v)
        self.Z = np.concatenate(Z, axis=1)
        self.t = {k: np.concatenate([x[k][0] for x in T]).astype(F) for k in TAGLI}
        self.c = {k: np.concatenate([x[k][1] for x in T]).astype(F) for k in TAGLI}
        self.guadagno = {k: np.concatenate([x[k] for x in W], axis=1) for k in DUE}    # (segui o contrario, metodi)
        self.v = np.concatenate(V)                                             # combinazioni: i, j, k (o -1), tipo, versione

    def __len__(self) -> int:
        return self.Z.shape[1]

    def z(self, dove: str) -> np.ndarray:
        """Punteggio netto del verso migliore."""
        return np.abs(self.t[dove]) - self.c[dove]

    def nel_verso(self, dove: str, i, verso) -> np.ndarray:
        """Punteggio netto altrove, tenendo il verso scelto prima."""
        return verso * self.t[dove][i] - self.c[dove][i]

    def chi(self, i: int) -> tuple:
        a, b, c, tipo, _ = (int(x) for x in self.v[i - len(self.base)])
        return (a, b, tipo) if c < 0 else (a, b, c, tipo)

    def nome(self, i: int) -> str:
        return self.base.S["nome"].iloc[i] if i < len(self.base) else K.nome(self.chi(i), self.nomi)

    def famiglia(self, i: int) -> str:
        return self.base.S["famiglia"].iloc[i] if i < len(self.base) else ("coppie" if self.v[i - len(self.base), 2] < 0 else "terne")

    def versione(self, i: int) -> str:
        return self.base.S["versione"].iloc[i] if i < len(self.base) else B.VERSIONI[self.v[i - len(self.base), 4]]

    def magazzino(self, quali: np.ndarray) -> B.Magazzino:
        """I numeri settimanali di alcuni metodi, nell'ordine chiesto."""
        n, parti, dove = len(self.base), [], []
        q = np.flatnonzero(quali < n)
        if len(q):
            parti.append(self.base.scegli(quali[q]))
            dove.append(q)
        q = np.flatnonzero(quali >= n)
        if len(q):
            P = np.column_stack([versione(K.stato(self.chi(i), self.s), self.versione(i)) for i in quali[q]])
            G, X, C = self.base.b.settimane(P, "1d")
            parti.append(B.Magazzino(self.base.b, G.sum(1), X.sum(1), C.sum(1), pd.DataFrame({"famiglia": "combinazioni", "nome": [str(i) for i in quali[q]], "passo": "1d", "versione": ""})))
            dove.append(q)
        m = B.Magazzino.unisci(parti)
        return m.scegli(np.argsort(np.concatenate(dove)))


def versione(p: np.ndarray, quale: str) -> np.ndarray:
    return p if quale == B.VERSIONI[0] else np.maximum(p, 0) if quale == B.VERSIONI[1] else np.minimum(p, 0)


_g: dict = {}


def _combina(arg):
    P, chi = K.stati(arg)
    m = B.Magazzino.da(_g["b"], P, "1d", pd.DataFrame({"i": np.arange(P.shape[1])}))
    v = np.column_stack([chi[m.S["i"]], m.S["versione"].map({k: i for i, k in enumerate(B.VERSIONI)})]).astype(np.int16)
    return B.normali(m.eccesso(B.PROVA)), {k: tuple(q.astype(F) for q in m.punteggi(d)) for k, d in TAGLI.items()}, v, {k: B.guadagni(m.g[d], m.x[d], m.k[d]) for k, d in DUE.items()}


def carica(lavoro: Path, b: B.Banco) -> tuple[B.Magazzino, np.ndarray, pd.DataFrame]:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    parti, stati, basi = [], [], []
    for p in PARTI:
        f = lavoro / f"{p}.pkl"
        if not f.exists():
            print("manca", p)
            continue
        d = pickle.load(open(f, "rb"))
        parti.append(B.Magazzino(b, d["g"], d["x"], d["k"], d["S"].assign(parte=p)))
        if d["stati"] is not None:
            stati.append(d["stati"])
            basi.append(d["base"].assign(parte=p))
    m = B.Magazzino.unisci(parti)
    return m, np.concatenate(stati, axis=1), pd.concat(basi, ignore_index=True)


# ---------------------------------------------------------------- quanti per caso
def massimi(p: Piscina, E: np.ndarray, pezzo: int = 4000) -> dict[str, dict[str, np.ndarray]]:
    """Il miglior punteggio netto in ogni giro a segni casuali, per livello di costo: tra le regole semplici, le coppie, le terne, tutti."""
    n, c = len(p.base), np.nan_to_num(p.c["2024-25"], nan=np.inf)
    m = n + int((p.v[:, 2] < 0).sum())
    out = {q: {} for q in COSTI}
    for nome, da, al in (("regole semplici", 0, n), ("coppie", n, m), ("terne", m, len(p))):
        x = {q: np.full(len(E), -np.inf, F) for q in COSTI}
        for a in range(da, al, pezzo):
            z = np.arange(a, min(a + pezzo, al))
            z = z[np.isfinite(c[z])]
            if not len(z):
                continue
            A = np.abs(E @ p.Z[:, z])
            for q, f in COSTI.items():
                np.maximum(x[q], (A - f * c[z]).max(1), out=x[q])
        for q in COSTI:
            out[q][nome] = x[q]
    return {q: v | {"tutti": np.max(list(v.values()), axis=0)} for q, v in out.items()}


def quanti_battono(g24: np.ndarray, g18: np.ndarray, tenere24: float, tenere18: float) -> dict[str, float]:
    """Quota di metodi (nei due versi) che hanno guadagnato più di chi compra e tiene: dal 2024, nel 2018-23, in tutti e due i periodi."""
    a, z = g24.ravel(), g18.ravel()
    ok = np.isfinite(a)
    tutti = ok & np.isfinite(z)
    dopo = tutti & (a > tenere24)
    return {"metodi": int(ok.sum()), "battono_2024_25": float((a[ok] > tenere24).mean()), "guadagnano_2024_25": float((a[ok] > 0).mean()), "battono_2018_23": float((z[tutti] > tenere18).mean()), "battono_2018_23_chi_batte_dal_2024": float((z[dopo] > tenere18).mean()) if dopo.any() else np.nan,
            "in_perdita_2018_23_chi_batte_dal_2024": float((z[dopo] < 0).mean()) if dopo.any() else np.nan, "in_tutti_e_due": float((dopo & (z > tenere18)).sum() / tutti.sum()), "migliore_2024_25": float(np.nanmax(a))}


def oltre(p: Piscina, e: np.ndarray, livello: float) -> tuple[np.ndarray, np.ndarray]:
    z = np.abs(e @ p.Z) - np.nan_to_num(p.c["2024-25"], nan=np.inf)
    i = np.flatnonzero(z >= livello)
    return i, z[i]


def giro_a_caso(p: Piscina, e: np.ndarray, e18: np.ndarray, livelli: np.ndarray, quanti: int = PRIMI) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Mercato coi segni cambiati a caso settimana per settimana: gruppi trovati a ogni livello, e punteggi 2024-25 e 2018-23 dei primi."""
    i, z = oltre(p, e, LIVELLO)
    if not len(i):
        return np.zeros(len(livelli), int), np.empty(0), np.empty(0)
    o = np.argsort(-z)
    i, z = i[o], z[o]
    g = B.sosia(p.Z[:, i])
    trovati = (B.Gruppi(g).massimo(z)[:, None] >= livelli).sum(0)
    capi = np.unique(g, return_index=True)[1][:quanti]
    i, z = i[capi], z[capi]
    z18 = np.sign(e @ p.Z[:, i]) * (e18 @ B.normali(p.magazzino(i).eccesso(B.PASSATO))) - p.c["2018-23"][i]
    return trovati, z, z18


def _giri(arg):
    e, e18, livelli = arg
    return [giro_a_caso(_g["p"], x, y, livelli) for x, y in zip(e, e18)]


def giri_a_caso(p: Piscina, E: np.ndarray, livelli: np.ndarray, processi: int = 4) -> list:
    _g["p"], E18 = p, B.segni(len(E), B.PRIMA, B.SEME + 3)
    with ProcessPoolExecutor(processi, mp_context=multiprocessing.get_context("fork")) as ex:
        return [x for l in ex.map(_giri, [(E[a:a + 5], E18[a:a + 5], livelli) for a in range(0, len(E), 5)]) for x in l]


def di_partenza(prima: np.ndarray, livelli: np.ndarray, z: np.ndarray) -> np.ndarray:
    k = np.searchsorted(livelli, z + 1e-6, side="right") - 1
    return np.where(k >= 0, prima[np.maximum(k, 0)], 0.0)


def se_niente_fosse_vero(giri: list, livelli: np.ndarray) -> pd.DataFrame:
    """La stessa formula su mercati senza niente di vero: che probabilità darebbe ai primi?"""
    caso, righe = np.array([g[0] for g in giri]), []
    for j, (trovati, z, z18) in enumerate(giri):
        attesi = (caso.sum(0) - caso[j]) / (len(caso) - 1)
        if not len(z):
            righe.append({"piu_alta": 0.0, "sopra_50": 0, "media_primi_10": 0.0})
            continue
        v = B.aggiorna(di_partenza(B.prima_del_passato(trovati, attesi), livelli, z), z, z18)
        righe.append({"piu_alta": v.max(), "sopra_50": int((v >= 0.5).sum()), "media_primi_10": v[:10].mean()})
    return pd.DataFrame(righe)


# ---------------------------------------------------------------- chi era primo lo resta?
def primi_gruppi(p: Piscina, dove: str, quanti: int, candidati: int = 6000) -> np.ndarray:
    """I migliori metodi di un periodo, uno per gruppo di sosia (gruppi fatti sulle settimane di quel periodo)."""
    z = np.nan_to_num(p.z(dove), nan=-np.inf)
    i = np.argpartition(-z, candidati)[:candidati]
    i = i[np.argsort(-z[i])]
    g = B.sosia(B.normali(p.magazzino(i).eccesso(TAGLI[dove])))
    return i[np.unique(g, return_index=True)[1]][:quanti]


def altrove(p: Piscina, i: np.ndarray, da: str, a: str, giri: int = 4999) -> dict[str, float]:
    """I primi di un periodo in un altro: quanti guadagnano ancora (netti, in eccesso), e quanti ne uscirebbero col mercato a segni casuali."""
    v = np.sign(p.t[da][i])
    ok = np.isfinite(p.t[a][i])
    i, v = i[ok], v[ok]
    if len(i) < 5:
        return {"da": da, "a": a, "metodi": len(i)}
    m = p.magazzino(i)
    e, c = m.eccesso(TAGLI[a]), p.c[a][i]
    T = B.segni(giri, len(e), B.SEME + 1) @ B.normali(e) - c
    z = v * p.t[a][i] - c
    return {"da": da, "a": a, "metodi": len(i), "punteggio_prima": (np.abs(p.t[da][i]) - p.c[da][i]).mean(), "punteggio_dopo": z.mean(), "punteggio_caso": T.mean(), "p": (1 + (T.mean(1) >= z.mean()).sum()) / (giri + 1),
            "guadagnano": (z > 0).mean(), "guadagnano_caso": (T > 0).mean(), "p_quanti": (1 + ((T > 0).mean(1) >= (z > 0).mean() - 1e-9).sum()) / (giri + 1)}


def rotazione(m: B.Magazzino, periodi: dict[str, slice], passati=(13, 26, 52, 104), quanti=(1, 50), ogni: int = 4) -> pd.DataFrame:
    """Ogni 4 settimane si prendono i metodi col miglior Sharpe netto delle ultime settimane e si seguono fino al giro dopo. Guadagni veri, non in eccesso."""
    somma = lambda x: np.concatenate([np.zeros((1, x.shape[1]), F), np.cumsum(x, axis=0, dtype=F)])  # noqa: E731
    sg, sk, s2, sx = somma(m.g), somma(m.k), somma(m.g ** 2 + m.k ** 2), somma(m.g * m.k)
    r, righe = m.b.r["1w"], []
    for nome, d in periodi.items():
        for w in passati:
            x = {n: [] for n in quanti}
            inizio = max(d.start, w)
            for t in range(inizio, d.stop, ogni):
                f, voti = slice(t, min(t + ogni, d.stop)), []
                for v in (1, -1):
                    media = (v * (sg[t] - sg[t - w]) - (sk[t] - sk[t - w])) / w
                    var = (s2[t] - s2[t - w] - 2 * v * (sx[t] - sx[t - w])) / w - media ** 2
                    s = np.where(var > 1e-10, media / np.sqrt(np.maximum(var, 1e-10)), -np.inf)
                    i = np.argpartition(-s, max(quanti))[:max(quanti)]
                    voti += [(s[j], v, j) for j in i]
                voti.sort(reverse=True)
                for n in quanti:
                    x[n] += list(np.mean([v * m.g[f, j] - m.k[f, j] for _, v, j in voti[:n]], axis=0))
            q = r[inizio:d.stop]
            for n in quanti:
                y = np.array(x[n])
                e = np.cumprod(1 + y)
                righe.append({"periodo": nome, "settimane_guardate": w, "metodi": n, "guadagno": e[-1] - 1, "tenere": np.prod(1 + q) - 1, "sharpe": y.mean() / y.std() * np.sqrt(52.18), "sharpe_tenere": q.mean() / q.std() * np.sqrt(52.18),
                              "caduta": (e / np.maximum.accumulate(np.r_[1.0, e])[1:] - 1).min()})
    return pd.DataFrame(righe)


def indovini(b: B.Banco, soglia: float, quante: int = 400) -> pd.DataFrame:
    """Il metodo di prova messo alla prova: chi indovina davvero una certa quota di giorni (o di settimane) si farebbe notare?"""
    g, righe = np.random.default_rng(B.SEME), []
    n = B.PRIMA * 7
    for candela, passo in ((1, "giorni"), (7, "settimane")):
        r = b.r["1d"].reshape(-1, candela)
        v = np.sign(np.prod(1 + r, axis=1) - 1)
        for q in (0.53, 0.55, 0.57, 0.60, 0.65, 0.70):
            P = np.repeat(np.where(g.random((len(v), quante)) < q, v[:, None], -v[:, None]), candela, axis=0).astype(np.int8)
            m = B.Magazzino.da(b, P, "1d", pd.DataFrame({"nome": np.arange(quante)}))
            m = m.scegli((m.S["versione"] == B.VERSIONI[0]).to_numpy())
            x = np.mean([B.racconto(b, P[:, j], "1d", B.PROVA)["guadagno"] for j in range(0, quante, 10)])
            righe.append({"indovina": q, "ogni": passo, "punteggio": m.netti(B.PROVA)[0].mean(), "riconosciuto": (m.netti(B.PROVA)[0] >= soglia).mean(), "guadagno": x, "casi": len(v) - n // candela})
    return pd.DataFrame(righe)


# ---------------------------------------------------------------- racconto dei finalisti
def _ritrova(arg) -> dict[tuple, np.ndarray]:
    parte, passo, serve = arg
    import esegui_v8 as V
    import esterni as X
    import gestione as G
    import orologio as R
    import serie as Z
    b, out = _g["b"], {}
    def prendi(sorgente):
        for f, n, P, q, *_ in sorgente:
            for j, k in enumerate(n):
                if (parte, f, k, q) in serve:
                    out[parte, f, k, q] = np.asarray(P[:, j], F)
    if parte == "prezzi":
        prendi((f, n, P, passo) for f, n, P in V.pacchi_prezzi(b, passo, any(x[0] == parte and x[3] == passo and x[1] in V.CLASSICHE for x in serve)))
    elif parte == "orologio":
        D, nomi, fam = R.disegni()
        prendi((f, [k], np.tile(D[:, j], B.SETTIMANE)[:, None], "1h") for j, (k, f) in enumerate(zip(nomi, fam)) if (parte, f, k, "1h") in serve)
        prendi(x for g in (R.calendario, R.eventi) for x in g(b))
    else:
        prendi({"posizioni": X.orarie_tutte, "serie": Z.tutte, "gestione": G.tutte}[parte](b))
    return out


def ritrova(b: B.Banco, S: pd.DataFrame, stati: np.ndarray, basi: pd.DataFrame, lavoro: Path, processi: int = 4) -> dict[tuple, np.ndarray]:
    """Rifà gli stati di poche regole semplici, partendo da famiglia, nome e passo. Chi decide alle 00:00 UTC si legge dagli stati salvati."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    serve, out = set(zip(S["parte"], S["famiglia"], S["nome"], S["passo"])), {}
    chiave = {(p, f, n, q): j for j, (p, f, n, q) in enumerate(zip(basi["parte"], basi["famiglia"], basi["nome"], basi["passo"]))}
    for x in serve:
        if x[3] == "1d" and x in chiave:
            out[x] = stati[:, chiave[x]].astype(F) / 100
    serve -= set(out)
    lavori = [("prezzi", q, serve) for q in sorted({x[3] for x in serve if x[0] == "prezzi"})] + [(k, "", serve) for k in ("orologio", "posizioni", "serie", "gestione") if any(x[0] == k for x in serve)]
    _g["b"] = b
    with ProcessPoolExecutor(processi, mp_context=multiprocessing.get_context("fork")) as ex:
        for x in ex.map(_ritrova, lavori):
            out |= x
    ore = {x for x in serve if x[0] == "apprendimento_ore"}
    if ore:
        import apprendimento as A
        nomi, P = A.orari(b, pd.read_pickle(lavoro / "indizi_ore.pkl"), processi, {(x[2].split(" sulle ore, a ")[0], int(x[2].split(" sulle ore, a ")[1].split(" ")[0])) for x in ore})
        out |= {x: P[:, nomi.index(x[2])] for x in ore}
    if serve - set(out):
        print("stati non ritrovati:", serve - set(out))
    return out


def scheda(p: Piscina, i: np.ndarray, verso: np.ndarray, trovate: dict, dove: dict[str, slice], costo: float = B.COSTO) -> pd.DataFrame:
    righe = []
    for k, v in zip(i, verso):
        r = {"metodo": p.nome(k), "famiglia": p.famiglia(k), "versione": p.versione(k), "verso": B.VERSI[0] if v > 0 else B.VERSI[1]}
        if k < len(p.base):
            s = p.base.S.iloc[k]
            P, passo = trovate.get((s["parte"], s["famiglia"], s["nome"], s["passo"])), s["passo"]
        else:
            P, passo = K.stato(p.chi(k), p.s).astype(F), "1d"
        r["passo"] = passo
        if P is not None:
            P = v * versione(P, p.versione(k))
            for n, d in dove.items():
                r |= {f"{x} {n}": y for x, y in B.racconto(p.base.b, P, passo, d, costo).items()}
        righe.append(r)
    return pd.DataFrame(righe)


def famosi(base: B.Magazzino) -> pd.DataFrame:
    """I metodi più conosciuti (elenco fissato prima dei risultati), sempre «dentro o fuori»."""
    from noti import FAMOSI
    righe = []
    for etichetta, parte, fam, nome, passo, verso in FAMOSI:
        vers = B.VERSIONI[1] if verso == B.VERSI[0] else B.VERSIONI[2]              # il contrario di «solo vende» è «compra quando la regola direbbe di vendere»
        q = base.S[(base.S["parte"] == parte) & (base.S["famiglia"] == fam) & (base.S["nome"] == nome) & (base.S["passo"] == passo) & (base.S["versione"] == vers)]
        if not len(q):
            print("metodo famoso non trovato:", etichetta)
            continue
        righe.append({"etichetta": etichetta, "indice": q.index[0], "v": 1 if verso == B.VERSI[0] else -1})
    return pd.DataFrame(righe)


def main(lavoro: Path, out: Path, prova: bool = False) -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    ora = time.time()
    dico = lambda *x: print(f"[{time.time() - ora:5.0f}s]", *x, flush=True)  # noqa: E731
    out.mkdir(parents=True, exist_ok=True)
    b = B.Banco(B.C.orario())
    base, stati, basi = carica(lavoro, b)
    rap = K.rappresentanti(stati, basi, 60 if prova else K.COPPIE)
    s = np.sign(np.where(np.abs(stati[:, rap]) >= 5, stati[:, rap], 0)).astype(np.int8)
    if prova:
        K.TERNE = 20
    p = Piscina(base, s, [f"{basi['nome'].iloc[k]}, {basi['passo'].iloc[k]}" for k in rap])
    dico(f"{len(basi) + sum(base.S['famiglia'].isin(['finestre della settimana', 'ore del giorno', 'giorni della settimana']))} regole, {len(base)} versioni, {len(p)} con le combinazioni, {2 * len(p)} metodi con i due versi")
    E, z = B.segni(B.GIRI, B.SETTIMANE - B.PRIMA), p.z("2024-25")
    MC = massimi(p, E)
    MM = MC["0,10%"]
    M = MM["tutti"]
    dico("massimi per caso", np.quantile(M, [0.05, 0.5, 0.95]).round(2), "migliore", np.nanmax(z).round(2), "p", B.p_tutti(M, np.nanmax(z)))
    # quota di falsi
    livelli = np.round(np.arange(LIVELLO, 9, 0.1), 1)
    trovati = giro_a_caso(p, np.ones(E.shape[1], F), np.ones(B.PRIMA, F), livelli)[0]
    giri = giri_a_caso(p, E[:20 if prova else GIRI_GRUPPI], livelli)
    caso = np.array([g[0] for g in giri])
    prima = B.prima_del_passato(trovati, caso.mean(0))
    niente = se_niente_fosse_vero(giri, livelli)
    niente.to_csv(out / "se_niente_fosse_vero.csv", index=False)
    q = pd.DataFrame({"livello": livelli, "trovati": trovati, "attesi_per_caso": caso.mean(0), "caso_5": np.quantile(caso, 0.05, 0), "caso_95": np.quantile(caso, 0.95, 0), "p": (1 + (caso >= trovati).sum(0)) / (len(caso) + 1), "probabilita_vero": prima})
    q.to_csv(out / "quota_falsi.csv", index=False)
    dico("quota di falsi\n", q.iloc[::5].round(3).to_string(), "\nse niente fosse vero\n", niente.describe().round(3).to_string())
    # e con costi più bassi?
    righe, n = [], len(base)
    for q, f in COSTI.items():
        y = np.nan_to_num(np.abs(p.t["2024-25"]) - f * p.c["2024-25"], nan=-np.inf)
        for tipo, i in (("regole semplici", slice(0, n)), ("tutti", slice(0, len(p)))):
            j = int(y[i].argmax())
            v = np.sign(p.t["2024-25"][j])
            righe.append({"costo": q, "metodi": tipo, "migliore": p.nome(j), "famiglia": p.famiglia(j), "passo": base.S["passo"].iloc[j] if j < n else "1d", "versione": p.versione(j), "verso": B.VERSI[0] if v > 0 else B.VERSI[1], "punteggio": y[j], "caso_mediana": np.median(MC[q][tipo]), "caso_95": np.quantile(MC[q][tipo], 0.95),
                          "p": B.p_tutti(MC[q][tipo], y[j]), "punteggio_2018_23": v * p.t["2018-23"][j] - f * p.c["2018-23"][j]})
    co = pd.DataFrame(righe)
    co.to_csv(out / "costi.csv", index=False)
    dico("costi\n", co.round(3).to_string())
    # chi batte il semplice tenere, e i primi per guadagno
    tenere = {k: float(np.prod(1 + b.r["1w"][d]) - 1) for k, d in DUE.items()}
    d = pickle.load(open(lavoro / "finti.pkl", "rb"))
    caso_f = d["S"]["famiglia"].to_numpy() == "a caso"
    gf = {k: B.guadagni(d["g"][q][:, caso_f], d["x"][q][:, caso_f], d["k"][q][:, caso_f]) for k, q in DUE.items()}
    qb = pd.DataFrame([{"insieme": nome} | quanti_battono(x["2024-25"], x["2018-23"], tenere["2024-25"], tenere["2018-23"]) for nome, x in (("regole semplici", {k: v[:, :n] for k, v in p.guadagno.items()}), ("tutti i metodi", p.guadagno), ("segnali tirati a sorte", gf))])
    qb.to_csv(out / "battere_tenere.csv", index=False)
    dico("chi batte tenere\n", qb.round(4).T.to_string())
    y = np.nan_to_num(p.guadagno["2024-25"], nan=-1).max(0)
    i = np.argpartition(-y, 3000)[:3000]
    i = i[np.argsort(-y[i])]
    i = i[np.unique(B.sosia(p.Z[:, i]), return_index=True)[1]][:PRIMI]
    v = p.guadagno["2024-25"][:, i].argmax(0)
    pg = pd.DataFrame({"metodo": [p.nome(j) for j in i], "famiglia": [p.famiglia(j) for j in i], "versione": [p.versione(j) for j in i], "verso": [B.VERSI[k] for k in v], "guadagno_2024_25": p.guadagno["2024-25"][v, i], "guadagno_2018_23": p.guadagno["2018-23"][v, i], "punteggio": np.where(v == 0, 1, -1) * p.t["2024-25"][i] - p.c["2024-25"][i]})
    pg["p_tutti"] = B.p_tutti(M, pg["punteggio"])
    pg.to_csv(out / "primi_per_guadagno.csv", index=False)
    dico("primi per guadagno\n", pg.head(20).round(3).to_string())
    # famiglie
    righe = []
    fam = base.S["famiglia"].to_numpy()
    for f in pd.unique(fam):
        i = np.flatnonzero(fam == f)
        i = i[np.isfinite(z[i])]
        mf = base.scegli(i)
        x = B.massimi(mf.eccesso(B.PROVA), mf.k[B.PROVA], E[:1999])
        j = i[z[i].argmax()]
        v = np.sign(p.t["2024-25"][j])
        righe.append({"famiglia": f, "metodi": 2 * len(i), "migliore": p.nome(j), "versione": p.versione(j), "verso": B.VERSI[0] if v > 0 else B.VERSI[1], "passo": base.S["passo"].iloc[j], "punteggio": z[j], "p_famiglia": B.p_tutti(x, z[j]), "punteggio_2018_23": p.nel_verso("2018-23", j, v), "indice": j})
    for f, da, al in (("coppie", len(base), len(base) + int((p.v[:, 2] < 0).sum())), ("terne", len(base) + int((p.v[:, 2] < 0).sum()), len(p))):
        j = da + int(np.nan_to_num(z[da:al], nan=-np.inf).argmax())
        v = np.sign(p.t["2024-25"][j])
        righe.append({"famiglia": f, "metodi": 2 * (al - da), "migliore": p.nome(j), "versione": p.versione(j), "verso": B.VERSI[0] if v > 0 else B.VERSI[1], "passo": "1d", "punteggio": z[j], "p_famiglia": B.p_tutti(MM[f], z[j]), "punteggio_2018_23": p.nel_verso("2018-23", j, v), "indice": j})
    fa = pd.DataFrame(righe)
    fa["p_holm"] = st.holm(fa["p_famiglia"])
    primi = primi_gruppi(p, "2024-25", PRIMI)
    noti = famosi(base)
    semplici = np.r_[primi, fa["indice"], noti["indice"]].astype(int)
    trovate = ritrova(b, base.S.iloc[semplici[semplici < len(base)]], stati, basi, lavoro)
    sc = scheda(p, fa["indice"].to_numpy(), np.where(fa["verso"] == B.VERSI[0], 1, -1), trovate, {"2024-25": B.PROVA, "2018-23": B.PASSATO})
    fa = pd.concat([fa.drop(columns="indice"), sc[[c for c in sc if c.startswith(("guadagno", "sharpe", "caduta", "operazioni"))]]], axis=1).sort_values("p_famiglia")
    fa.to_csv(out / "famiglie.csv", index=False)
    dico("famiglie\n", fa.round(3).to_string())
    # finalisti
    verso = np.sign(p.t["2024-25"][primi])
    m = p.magazzino(primi)
    e = m.eccesso(B.PROVA) * verso
    z24, z18 = z[primi], p.nel_verso("2018-23", primi, verso)
    e18, solo18 = m.eccesso(B.PASSATO) * verso, np.full(len(primi), np.nan)
    ok = np.isfinite(z18)
    solo18[ok] = B.p_solo(e18[:, ok], m.k[B.PASSATO][:, ok], B.segni(B.GIRI, B.PRIMA, B.SEME + 2), z18[ok])
    partenza = di_partenza(prima, livelli, z24)
    fin = scheda(p, primi, verso, trovate, {"2024-25": B.PROVA, "2018-23": B.PASSATO, "2024": B.ANNO24, "2025": B.ANNO25})
    fin = fin.assign(punteggio=z24, p_solo=B.p_solo(e, m.k[B.PROVA], E, z24), p_tutti=B.p_tutti(M, z24), vero_prima=partenza, punteggio_2018_23=z18, p_2018_23=solo18, vero=B.aggiorna(partenza, z24, z18),
                     rivista=[bool(base.S["rivista"].iloc[i]) if i < len(base) else False for i in primi])
    fin.to_csv(out / "finalisti.csv", index=False)
    dico("finalisti\n", fin[["metodo", "versione", "verso", "passo", "guadagno 2024-25", "tenere 2024-25", "punteggio", "p_solo", "p_tutti", "vero_prima", "punteggio_2018_23", "p_2018_23", "vero"]].head(25).round(3).to_string())
    # i metodi famosi
    i, v = noti["indice"].to_numpy(), noti["v"].to_numpy()
    m = base.scegli(i)
    z1, z2 = p.nel_verso("2024-25", i, v), p.nel_verso("2018-23", i, v)
    no = scheda(p, i, v, trovate, {"2024-25": B.PROVA, "2018-23": B.PASSATO, "2024": B.ANNO24, "2025": B.ANNO25}).drop(columns=["metodo", "versione", "verso"])
    no.insert(0, "metodo", noti["etichetta"])
    lordi = {k: scheda(p, i, v, trovate, {k: d}, 0.0)[f"guadagno {k}"] for k, d in DUE.items()}
    no = no.assign(**{f"guadagno senza costi {k}": x for k, x in lordi.items()})
    no = no.assign(punteggio=z1, p_solo=B.p_solo(m.eccesso(B.PROVA) * v, m.k[B.PROVA], E, z1), punteggio_2018_23=z2)
    no["p_holm"] = st.holm(no["p_solo"])
    no = no.sort_values("punteggio", ascending=False)
    no.to_csv(out / "famosi.csv", index=False)
    dico("famosi\n", no[["metodo", "guadagno 2024-25", "guadagno senza costi 2024-25", "caduta 2024-25", "nel_mercato 2024-25", "punteggio", "p_solo", "p_holm", "punteggio_2018_23"]].round(3).to_string())
    # il gioco ripetuto
    righe = [altrove(p, primi_gruppi(p, da, PRIMI), da, a) for da, a in [("2024-25", "2018-23"), ("2018-23", "2024-25"), ("2024", "2025"), ("2025", "2024")] + [(x, y) for x in B.BIENNI for y in B.BIENNI if x != y]]
    gioco = pd.DataFrame(righe)
    gioco.to_csv(out / "gioco_ripetuto.csv", index=False)
    dico("gioco ripetuto\n", gioco.round(3).to_string())
    # overfitting
    c = np.nan_to_num(p.c["2024-25"], nan=np.inf)
    vivi = np.isfinite(c)
    of = {k: B.pbo(p.Z[:, i], np.broadcast_to((c[i] / len(p.Z)).astype(F), (len(p.Z), len(i))), quante=100) for k, i in (("regole semplici", np.flatnonzero(vivi[:len(base)])), ("con le combinazioni", np.flatnonzero(vivi)))}
    dico("overfitting", of)
    # uso reale
    ro = rotazione(base, {"2024-25": B.PROVA, "2020-23": slice(104, B.PRIMA)})
    ro.to_csv(out / "rotazione.csv", index=False)
    dico("rotazione\n", ro.round(3).to_string())
    # controlli finti
    d = pickle.load(open(lavoro / "finti.pkl", "rb"))
    fi = B.Magazzino(b, d["g"], d["x"], d["k"], d["S"])
    zf, v = fi.netti(B.PROVA), []
    for f, i in fi.S.groupby("famiglia").groups.items():
        j = i[zf[:, i].max(0).argmax()]
        w = 1 if zf[0, j] >= zf[1, j] else -1
        jb = np.flatnonzero((d["base"]["nome"] == fi.S["nome"][j]) & (d["base"]["famiglia"] == f))[0]
        P = w * versione(d["stati"][:, jb].astype(F) / 100, fi.S["versione"][j])
        v.append({"famiglia": f, "metodi": 2 * len(i), "migliore": fi.S["nome"][j], "versione": fi.S["versione"][j], "verso": B.VERSI[0] if w > 0 else B.VERSI[1], "punteggio": zf[:, j].max(), "p_tutti": B.p_tutti(M, zf[:, j].max()),
                  "guadagno": B.racconto(b, P, "1d", B.PROVA)["guadagno"] if fi.S["passo"][j] == "1d" else np.nan, "punteggio_2018_23": fi.netti(B.PASSATO)[0 if w > 0 else 1, j]})
    fi = pd.DataFrame(v)
    fi.to_csv(out / "controlli_finti.csv", index=False)
    ind = indovini(b, float(np.quantile(M, 0.95)))
    ind.to_csv(out / "indovini.csv", index=False)
    dico("finti\n", fi.round(3).to_string(), "\nindovini\n", ind.round(3).to_string())
    json.dump({"regole": int(len(basi) + base.S["famiglia"].isin(["finestre della settimana", "ore del giorno", "giorni della settimana"]).sum()), "versioni": len(base), "combinazioni": len(p) - len(base), "metodi": 2 * len(p),
               "soglia_95": float(np.quantile(M, 0.95)), "mediana_del_migliore_per_caso": float(np.median(M)), "migliore": float(np.nanmax(z)), "p_migliore": float(B.p_tutti(M, np.nanmax(z))),
               "se_niente_fosse_vero": {"almeno_uno_sopra_50": float((niente["sopra_50"] > 0).mean()), "probabilita_piu_alta_mediana": float(niente["piu_alta"].median()), "giri": len(niente)},
               "tenere_2024_25": float(np.prod(1 + b.r["1d"][B.PRIMA * 7:]) - 1), "tenere_2018_23": float(np.prod(1 + b.r["1d"][:B.PRIMA * 7]) - 1), "pbo": of}, open(out / "riassunto.json", "w"), indent=1)
    mille = np.argsort(-np.nan_to_num(z, nan=-9))[:1000]
    pd.DataFrame({"metodo": [p.nome(i) for i in mille], "famiglia": [p.famiglia(i) for i in mille], "versione": [p.versione(i) for i in mille], "verso": np.where(p.t["2024-25"][mille] > 0, *B.VERSI), "punteggio": z[mille], "punteggio_2018_23": p.nel_verso("2018-23", mille, np.sign(p.t["2024-25"][mille]))}).to_csv(out / "primi_1000.csv", index=False)
    dico("fine")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--prova", action="store_true", help="giro veloce con poche combinazioni")
    x = a.parse_args()
    main(x.lavoro, x.out, x.prova)
