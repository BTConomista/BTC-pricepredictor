"""Backtest V9: tutti i metodi, da qualunque parte arrivino, nella stessa forma. Una fonte ha metodi numerati; di un blocco di numeri dà i risultati giorno per giorno, da che parte sta ogni metodo, il nome.

Ogni metodo base si segue o si fa al contrario, e in tre versioni: compra e vende, solo compra, solo vende. Una seconda etichetta (`tipo`) dice quale verso e versione, o per i modelli in che modo la probabilità diventa posizione.
"""

from __future__ import annotations

import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import giorni as G
import numpy as np
import pandas as pd
import pronostici as Q

import combinazioni as K

B, T, F = G.B, G.T, np.float32
CAMPI = ("g", "x", "u", "s", "e")
TIPI = [f"{v}, {z}" for v in B.VERSIONI for z in B.VERSI]
SEGNO, LATO = np.array([1, -1], F), np.array([0, 1, -1], F)                    # verso; versione


def giornaliero(s: np.ndarray, r: np.ndarray) -> dict[str, np.ndarray]:
    """Posizioni decise alle 00:00 e tenute fino a sera."""
    s = s.astype(F)
    return {"g": s * r[:, None], "x": s, "u": np.zeros_like(s), "s": s, "e": s}


class Fonte:
    """`fam`: numero della famiglia di ogni metodo; `famiglie`: i nomi; `tipo`: seconda etichetta; `tipi`: i nomi."""
    fam: np.ndarray
    tipo: np.ndarray
    famiglie: list[str]
    tipi: list[str] = TIPI
    pacco = 256                                                                # metodi per blocco

    def __len__(self) -> int:
        return len(self.fam)

    def gruppi(self) -> dict[str, np.ndarray]:
        o = np.argsort(self.fam, kind="stable")
        f = self.fam[o]
        return {self.famiglie[f[a]]: o[a:z] for a, z in zip(*(lambda t: (np.r_[0, t], np.r_[t, len(f)]))(np.flatnonzero(np.diff(f)) + 1))} if len(f) else {}

    def prepara(self, i: np.ndarray) -> None:
        """Facoltativo: chiamata una volta con tutti i numeri di un lavoro, prima dei blocchi."""

    def blocco(self, i: np.ndarray) -> tuple[dict[str, np.ndarray], np.ndarray]:
        raise NotImplementedError

    def nome(self, i: int) -> str:
        raise NotImplementedError


def versi(d: dict[str, np.ndarray], z: np.ndarray) -> dict[str, np.ndarray]:
    """Il contrario: posizioni e guadagni col segno opposto, stessi cambi."""
    if z.any():
        k = SEGNO[z]
        for c in "gxse":
            d[c] = d[c] * k
    return d


class Semplici(Fonte):
    """Le regole di V8: numero = 2 x versione della libreria + verso."""

    def __init__(self, L: G.Libreria):
        self.L = L
        cod, nomi = pd.factorize(L.S["famiglia"])
        self.famiglie = [str(x) for x in nomi]
        self.fam = np.repeat(cod, 2).astype(np.int16)
        self.tipo = (2 * np.repeat(L.versione, 2) + np.tile([0, 1], len(L))).astype(np.int8)

    def blocco(self, i):
        j, z = i // 2, i % 2
        u, dove = np.unique(j, return_inverse=True)
        d = {k: v[:, dove] for k, v in self.L.blocco(u).items()}
        return versi(d, z), LATO[self.L.versione[j]] * SEGNO[z]

    def nome(self, i):
        r = self.L.S.iloc[i // 2]
        return f"{r['nome']} [{r['passo']}]"


class Stati(Fonte):
    """Metodi che decidono alle 00:00. S: giorni x regole, tra -1 e +1 (o int8 per cento). Numero = (regola x 3 + versione) x 2 + verso, senza le versioni sempre ferme e i doppioni."""

    def __init__(self, S: np.ndarray, scheda: pd.DataFrame, r: np.ndarray, versioni=(0, 1, 2), verso=(0, 1)):
        self.S, self.scheda, self.r = S, scheda.reset_index(drop=True), r.astype(F)
        su, giu = (S > 0).any(0), (S < 0).any(0)
        vive = np.stack([su & giu, su, giu], 1)                                # come in V8: chi non vende mai ha una versione sola
        vive[:, [v for v in range(3) if v not in versioni]] = False
        if 0 in versioni and 1 not in versioni:
            vive[:, 0] |= su | giu
        j, v = np.nonzero(vive)
        self.j, self.v = np.repeat(j, len(verso)), np.repeat(v, len(verso))
        self.z = np.tile(np.array(verso), len(j))
        cod, nomi = pd.factorize(self.scheda["famiglia"])
        self.famiglie, self.fam = [str(x) for x in nomi], cod[self.j].astype(np.int16)
        self.tipo = (2 * self.v + self.z).astype(np.int8)

    def stati(self, i):
        s = self.S[:, self.j[i]]
        s = s.astype(F) / 100 if s.dtype == np.int8 else s.astype(F)
        return G.versione(s, self.v[i]) * SEGNO[self.z[i]]

    def blocco(self, i):
        return giornaliero(self.stati(i), self.r), LATO[self.v[i]] * SEGNO[self.z[i]]

    def nome(self, i):
        return str(self.scheda["nome"].iloc[self.j[i]])


class Dentro(Fonte):
    """Metodi che cambiano posizione anche dentro la giornata: i cinque numeri del giorno sono già pronti, con parte comprata e parte venduta divise."""

    def __init__(self, d: dict[str, np.ndarray], scheda: pd.DataFrame, versioni=(0, 1, 2), verso=(0, 1)):
        self.d, self.scheda = d, scheda.reset_index(drop=True)
        x = d["u"].sum(1) + np.abs(d["x"]).sum(1)
        su, giu = x[0] > 0, x[1] > 0
        vive = np.stack([su & giu, su, giu], 1)
        vive[:, [v for v in range(3) if v not in versioni]] = False
        j, v = np.nonzero(vive)
        self.j, self.v = np.repeat(j, len(verso)), np.repeat(v, len(verso))
        self.z = np.tile(np.array(verso), len(j))
        cod, nomi = pd.factorize(self.scheda["famiglia"])
        self.famiglie, self.fam = [str(x) for x in nomi], cod[self.j].astype(np.int16)
        self.tipo = (2 * self.v + self.z).astype(np.int8)
        if "tipo" in self.scheda:
            c, self.tipi = pd.factorize(self.scheda["tipo"])
            self.tipi, self.tipo = [str(x) for x in self.tipi], c[self.j].astype(np.int8)

    def blocco(self, i):
        j, v = self.j[i], self.v[i]
        w = np.stack([v != 2, v != 1]).astype(F)
        o = {k: self.d[k][0][:, j] * w[0] + self.d[k][1][:, j] * w[1] for k in "gxu"}
        o |= {k: G.versione(self.d[k][:, j].astype(F) / 100, v) for k in "se"}
        return versi(o, self.z[i]), LATO[v] * SEGNO[self.z[i]]

    def nome(self, i):
        return str(self.scheda["nome"].iloc[self.j[i]])


# ---------------------------------------------------------------- coppie e terne
_c: dict = {}


def _vive(a) -> np.ndarray:
    P, _ = K.stati(a)
    su, giu = (P > 0).any(0), (P < 0).any(0)
    return np.stack([su & giu, su, giu], 1)


class Combinazioni(Fonte):
    """Le coppie e le terne di V8, nello stesso ordine: numero = (combinazione x 3 + versione) x 2 + verso, tra quelle vive."""

    def __init__(self, L: G.Libreria, processi: int = 4):
        i = K.rappresentanti(L.S0, L.base, K.COPPIE)
        s = np.sign(np.where(np.abs(L.S0[:, i]) >= 5, L.S0[:, i], 0)).astype(np.int8)
        self.s, self.nomi, self.r = s, [f"{n} [{p}]" for n, p in zip(L.base["nome"].iloc[i], L.base["passo"].iloc[i])], L.r
        pezzi = K.prepara(s)
        with ProcessPoolExecutor(processi, mp_context=multiprocessing.get_context("fork")) as ex:
            vive = np.concatenate(list(ex.map(_vive, pezzi, chunksize=8)))
        self.chi = np.concatenate([_chi(p) for p in pezzi])
        c, v = np.nonzero(vive)
        self.c, self.v, self.z = np.repeat(c, 2).astype(np.int32), np.repeat(v, 2).astype(np.int8), np.tile([0, 1], len(c)).astype(np.int8)
        self.famiglie = ["coppie", "terne"]
        self.fam = (self.chi[self.c, 2] >= 0).astype(np.int16)
        self.tipo = 2 * self.v + self.z

    def blocco(self, i):
        s = combina(self.s, self.chi[self.c[i]])
        return giornaliero(G.versione(s, self.v[i]) * SEGNO[self.z[i]], self.r), LATO[self.v[i]] * SEGNO[self.z[i]]

    def nome(self, i):
        a, b, c, t = (int(x) for x in self.chi[self.c[i]])
        return K.nome((a, b, t) if c < 0 else (a, b, c, t), self.nomi)


def _chi(pezzo) -> np.ndarray:
    """Chi c'è in un pezzo di combinazioni, senza rifarne gli stati."""
    tipo, a = pezzo
    if tipo == "coppie":
        J = np.arange(a + 1, K._s["s"].shape[1])
        return np.concatenate([np.column_stack([np.full(len(J), a), J, np.full(len(J), -1), np.full(len(J), t)]) for t in (0, 1)]).astype(np.int16)
    q = K._s["terne"][a:a + 1000]
    return np.concatenate([np.column_stack([q, np.full(len(q), v)]) for v in range(4)]).astype(np.int16)


def combina(s: np.ndarray, chi: np.ndarray) -> np.ndarray:
    """Stati di più combinazioni: coppie d'accordo (0) o contro (1), terne a maggioranza."""
    a, b, c, t = chi.T.astype(int)
    x, y = s[:, a], s[:, b]
    due = np.where(x == np.where(t == 0, y, -y), x, 0)
    if (c < 0).all():
        return due.astype(F)
    p, q = np.array(K.SEGNI3)[np.minimum(t, 3)].T
    tre = np.sign(x + p * y + q * s[:, np.maximum(c, 0)])
    return np.where(c < 0, due, tre).astype(F)


class Incroci(Fonte):
    """Coppie tra due gruppi di metodi giornalieri (notizie e metodi di V8): uno conferma l'altro, o gli va contro."""

    def __init__(self, a: np.ndarray, nomi_a: list[str], b: np.ndarray, nomi_b: list[str], r: np.ndarray, famiglia: str):
        self.a, self.b, self.na, self.nb, self.r = np.sign(a).astype(np.int8), np.sign(b).astype(np.int8), nomi_a, nomi_b, r.astype(F)
        i, j, t = (x.ravel() for x in np.meshgrid(np.arange(a.shape[1]), np.arange(b.shape[1]), [0, 1], indexing="ij"))
        self.i, self.k, self.t = i.astype(np.int16), j.astype(np.int16), t.astype(np.int8)
        su, giu = [], []
        for q in np.array_split(np.arange(len(i)), max(1, len(i) // 4000)):
            s = self._due(q)
            su.append((s > 0).any(0))
            giu.append((s < 0).any(0))
        su, giu = np.concatenate(su), np.concatenate(giu)
        c, v = np.nonzero(np.stack([su & giu, su, giu], 1))
        self.c, self.v, self.z = np.repeat(c, 2).astype(np.int32), np.repeat(v, 2).astype(np.int8), np.tile([0, 1], len(c)).astype(np.int8)
        self.famiglie, self.fam, self.tipo = [famiglia], np.zeros(len(self.c), np.int16), 2 * self.v + self.z

    def _due(self, q):
        x, y = self.a[:, self.i[q]], self.b[:, self.k[q]]
        return np.where(x == np.where(self.t[q] == 0, y, -y), x, 0).astype(np.int8)

    def blocco(self, i):
        return giornaliero(G.versione(self._due(self.c[i]).astype(F), self.v[i]) * SEGNO[self.z[i]], self.r), LATO[self.v[i]] * SEGNO[self.z[i]]

    def nome(self, i):
        q = self.c[i]
        return f"[{self.na[self.i[q]]}] " + ("d'accordo con" if self.t[q] == 0 else "contro") + f" [{self.nb[self.k[q]]}]"


# ---------------------------------------------------------------- probabilità
class Probabilita(Fonte):
    """Le probabilità dei modelli, lette in 16 modi. Numero = (serie x 16 + modo) x varianti + variante."""
    tipi = list(Q.MODI)

    def __init__(self, cartella: Path, nomi: list[str], b: B.Banco, varianti: list[tuple[int, int]] | None = None, pacco: int = 256):
        self.varianti = varianti or [(v, z) for v in range(3) for z in (0, 1)]      # (versione, verso)
        self.P, self.S, schede = [], [], []
        for n in nomi:
            p, s, q = Q.carica(cartella, n)
            schede.append(q.assign(file=len(self.P), colonna=np.arange(len(q))))
            self.P.append(p)
            self.S.append(s)
        self.scheda = pd.concat(schede, ignore_index=True)
        cod, f = pd.factorize(self.scheda["famiglia"])
        self.famiglie, m = [str(x) for x in f], len(Q.MODI) * len(self.varianti)
        self.fam = np.repeat(cod, m).astype(np.int16)
        self.tipo = np.tile(np.repeat(np.arange(len(Q.MODI)), len(self.varianti)), len(self.scheda)).astype(np.int8)
        self.r = b.r["1d"].astype(F)
        c = b.ore["close"].reindex(pd.date_range(B.DA - pd.Timedelta(days=60), B.FINE, freq="D")).to_numpy(float)
        self.chiusure = c[60:]
        self.vol = pd.Series(np.log(c)).diff().rolling(30).std().to_numpy()[60:-1]      # nota alle 00:00 di ogni giorno
        self.pacco, self.pronte = pacco, {}

    def prepara(self, i):
        m = len(Q.MODI) * len(self.varianti)
        self.pronte = {}
        s = np.unique(i // m)
        q = self.scheda.iloc[s]
        for (f, h), g in q.groupby(["file", "h"], sort=False):
            P = np.asarray(self.P[f][:, g["colonna"].to_numpy()], float)
            S = np.asarray(self.S[f][:, g["colonna"].to_numpy()] if self.S[f].shape[1] > 1 else self.S[f], float)
            tutti = np.stack([x for _, x in Q.modi(P, S, int(h), self.vol, self.chiusure)])      # modi x giorni x serie
            for k, j in enumerate(g.index):
                self.pronte[j] = tutti[:, :, k]

    def blocco(self, i):
        m = len(self.varianti)
        w, q = np.divmod(i, m)
        j, modo = np.divmod(w, len(Q.MODI))
        if any(x not in self.pronte for x in np.unique(j)):
            self.prepara(i)
        v, z = np.array(self.varianti)[q].T
        s = np.column_stack([self.pronte[a][b] for a, b in zip(j, modo)])
        return giornaliero(G.versione(s, v) * SEGNO[z], self.r), LATO[v] * SEGNO[z]

    def nome(self, i):
        w, q = divmod(int(i), len(self.varianti))
        j, modo = divmod(w, len(Q.MODI))
        v, z = self.varianti[q]
        return f"{self.scheda['nome'].iloc[j]}: {Q.MODI[modo]} ({B.VERSIONI[v]}{'' if z == 0 else ', al contrario'})"


class Unione(Fonte):
    """Alcuni metodi presi da più fonti: [(fonte, numeri)]."""

    def __init__(self, parti: list[tuple[Fonte, np.ndarray]]):
        self.parti = parti
        self.quale = np.repeat(np.arange(len(parti)), [len(i) for _, i in parti])
        self.numero = np.concatenate([i for _, i in parti])
        nomi = list(dict.fromkeys(f.famiglie[k] for f, i in parti for k in f.fam[i]))
        self.famiglie, self.fam = nomi, np.concatenate([np.array([nomi.index(f.famiglie[k]) for k in f.fam[i]]) for f, i in parti]).astype(np.int16)
        self.tipi, self.tipo = ["tutti"], np.zeros(len(self.fam), np.int8)

    def prepara(self, i):
        for k, (f, _) in enumerate(self.parti):
            j = self.numero[i[self.quale[i] == k]]
            if len(j):
                f.prepara(j)

    def blocco(self, i):
        d, lato = {c: np.empty((T, len(i)), F) for c in CAMPI}, np.empty(len(i), F)
        for k, (f, _) in enumerate(self.parti):
            m = np.flatnonzero(self.quale[i] == k)
            if len(m):
                x, lato[m] = f.blocco(self.numero[i[m]])
                for c in CAMPI:
                    d[c][:, m] = x[c]
        return d, lato

    def nome(self, i):
        return self.parti[self.quale[i]][0].nome(self.numero[i])


class Pesati(Fonte):
    """I metodi di un'altra fonte, con una quota di budget già decisa giorno per giorno (F: giorni x metodi)."""

    def __init__(self, base: Fonte, quali: np.ndarray, quote: np.ndarray, scheda: pd.DataFrame):
        """quote: (modi, giorni, metodi)."""
        self.base, self.quali, self.quote, self.scheda = base, quali, quote, scheda
        n = len(quali)
        self.m, self.k = (x.ravel() for x in np.meshgrid(np.arange(len(quote)), np.arange(n), indexing="ij"))
        cod, f = pd.factorize(scheda["famiglia"])
        self.famiglie, self.fam = [str(x) for x in f], cod[self.m].astype(np.int16)
        c, t = pd.factorize(scheda["tipo"])
        self.tipi, self.tipo = [str(x) for x in t], c[self.m].astype(np.int8)

    def blocco(self, i):
        d, lato = self.base.blocco(self.quali[self.k[i]])
        f = np.stack([self.quote[a][:, b] for a, b in zip(self.m[i], self.k[i])], 1).astype(F)
        return {k: v * f for k, v in d.items()}, lato

    def nome(self, i):
        return f"{self.base.nome(self.quali[self.k[i]])}: {self.scheda['nome'].iloc[self.m[i]]}"
