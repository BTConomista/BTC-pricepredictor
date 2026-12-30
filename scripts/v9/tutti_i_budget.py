"""Backtest V9: ogni metodo con ognuna delle 164 regole di budget.

    export BTC_PRIVATE_DIR=...
    python scripts/v9/tutti_i_budget.py FONTE --v8 CARTELLA --lavoro CARTELLA          # FONTE: una di quelle in `apri`

Si lavora a blocchi: di ogni blocco restano le somme per famiglia e per regola, i migliori, il migliore per caso in 1.000 mercati a segni casuali, e chi era in testa a ogni giro di quattro settimane.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import multiprocessing
import pickle
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import giorni as G
import budget
import contesto as X
import conto as M
import fonti as FO
import numpy as np
import pandas as pd

B, F = G.B, np.float32
COSTO, RISPARMI = 0.001, (0.0, 0.0005, 0.001)                                  # costi: 0,10%, 0,05%, zero
PEZZI = [(0, 261), (261, 313), (313, 358), (358, 368), (368, 414)]             # settimane dal 01/01/2018
PERIODI = {"2018-22": slice(0, 1), "2018-23": slice(0, 2), "dal 2023": slice(1, 5), "dal 2024": slice(2, 5), "dall'elezione di Trump": slice(3, 5), "da Trump in carica": slice(4, 5), "otto anni": slice(0, 5)}
SOLO_PRIMA = {"fino all'elezione": slice(0, 3), "fino all'insediamento": slice(0, 4)}      # servono solo a scegliere la regola
PROVE = ("dal 2023", "dal 2024", "otto anni")
SCELTE = (("2018-22", "dal 2023"), ("2018-23", "dal 2024"), ("fino all'elezione", "dall'elezione di Trump"), ("fino all'insediamento", "da Trump in carica"))      # dove si sceglie la regola, dove la si prova
CASSE, LARGO, FONDO = 200, 0.04, -4.0                                          # istogramma del logaritmo della crescita
CIMA, IN_TESTA = 40, 400
OGNI, PASSATI = 4, (13, 26, 52, 104, None)                                     # uso reale: si sceglie ogni 4 settimane, guardando indietro 3, 6, 12, 24 mesi o tutto
GIRI = np.arange(261, B.SETTIMANE, OGNI)
_g: dict = {}


def tratto_del_giorno() -> np.ndarray:
    return np.repeat(np.searchsorted([a for a, _ in PEZZI], np.arange(B.SETTIMANE), side="right") - 1, 7).astype(np.int32)


def settimane(p: str) -> slice:
    s = (PERIODI | SOLO_PRIMA)[p]
    return slice(PEZZI[s.start][0], PEZZI[s.stop - 1][1])


def tenere(b: B.Banco, p: str) -> float:
    s = settimane(p)
    return float(np.prod(1 + b.r["1d"][s.start * 7:s.stop * 7]) * (1 - COSTO))


def cassa() -> np.ndarray:
    """Quanto rende in una settimana il denaro fermo se sta in titoli di Stato USA a 3 mesi: l'ultimo rendimento già pubblicato dal Tesoro quando la settimana comincia."""
    # Audit 30/12/2026: un indice -1 senza una quotazione passata leggeva
    # l'ultima riga futura. Il proxy Treasury resta sospeso, anche se chiamato direttamente.
    raise RuntimeError('V9 cassa sospesa: usare solo il riferimento sintetico con disponibilità verificata; vedi analysis/forecast-maintenance/v9-cash-asof.md')
    d = pd.read_csv(G.BASE.parent.parent / "data" / "external" / "treasury_curve" / "nominale.csv", usecols=["available_at", "m3"]).dropna()
    t = pd.DatetimeIndex(pd.to_datetime(d["available_at"], utc=True)).as_unit("ns")
    i = t.searchsorted(pd.date_range(B.DA, periods=B.SETTIMANE, freq="7D").as_unit("ns"), side="right") - 1
    return (1 + d["m3"].to_numpy(float)[i] / 100) ** (7 / 365) - 1


def finestre() -> np.ndarray:
    """Una riga per giro e per quanto si guarda indietro: settimana d'inizio e di fine (esclusa)."""
    return np.array([(0 if w is None else t - w, t) for t in GIRI for w in PASSATI])


def impianto(b: B.Banco, lavoro: Path) -> dict:
    """Tutto quello che non dipende dal metodo."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    nomi, su, giu, climi = X.carica(lavoro)
    R = budget.elenco(nomi)
    budget.controlla(R, len(nomi))
    pubblicate = pd.read_csv(G.BASE / "regole_budget.csv")
    if list(R["nome"]) != list(pubblicate["nome"]) or not np.allclose(R[["a", "b", "k", "j1", "j2"]], pubblicate[["a", "b", "k", "j1", "j2"]]):
        raise ValueError("Le regole non sono quelle pubblicate")
    r = b.r["1d"]
    mu = {p: float(r[settimane(p).start * 7:settimane(p).stop * 7].mean()) for p in (*PERIODI, *SOLO_PRIMA)}
    fin, fermo = finestre(), 1 + cassa()
    return {"R": R, "contesto": (su, giu), "climi": climi, "calendario": X.calendario(b.t["1d"]), "tratto": tratto_del_giorno(), "mu": mu, "tenere": {p: tenere(b, p) for p in PERIODI}, "cassa": {p: float(np.prod(fermo[settimane(p)])) for p in PERIODI}, "fin": fin,
            "mu_fin": np.array([r[a * 7:z * 7].mean() for a, z in fin]), "caso": M.Caso([(settimane(p).start, settimane(p).stop) for p in PROVE], [mu[p] for p in PROVE], B.SETTIMANE),
            "scelta": (R["gruppo"] != "a caso").to_numpy(), "pure": budget.solo_metodo(R)}


class Conto:
    """Le somme di una famiglia: sempre regola x periodo."""

    def __init__(self, R: int, tipi: int):
        P = len(PERIODI)
        z = lambda *f: np.zeros(f)  # noqa: E731
        self.n = z(P)                                                          # metodi che nel periodo fanno qualcosa
        self.su, self.fermi, self.batte = z(3, R, P), z(R, P), z(R, P)
        self.oltre, self.salvati = z(R, P), z(R, P)                             # rendono più dei titoli di Stato; in perdita con il 100% fisso e in guadagno con questa regola
        self.somme = {k: z(R, P) for k in ("log", "t", "dt", "capitale", "cambi", "caduta")}
        self.casse = np.zeros((R, P, CASSE), np.int32)
        self.tn, self.tsu, self.tt, self.tdt = z(tipi, P), z(tipi, R, P), z(tipi, R, P), z(tipi, R, P)      # per seconda etichetta
        # colonne: budget fisso; poi la regola scelta per guadagno passato e per abilità passata tra tutte, e tra quelle che guardano solo il metodo
        self.scelte = {k: z(len(SCELTE), 5) for k in ("n", "su", "log", "meglio", "t", "dt", "batte", "oltre", "salvati", "persi", "fermi", "caduta")}
        self.quali = z(len(SCELTE), 4, R)
        self.con_senno = z(len(SCELTE), 2)                                      # metodi che hanno almeno una regola in positivo, col senno di poi: tra tutte, e tra quelle che guardano solo il metodo
        self.cima = {(p, c): np.zeros((0, 4)) for p in PROVE for c in ("guadagno", "abilità")}      # valore, metodo, regola, valore nel periodo prima
        self.caso = np.full((len(PROVE), 1000), -99, F)
        self.metodi = 0

    def aggiungi(self, i: np.ndarray, tipo: np.ndarray, o: np.ndarray, C: np.ndarray, g: dict) -> None:
        self.metodi += len(i)
        E = np.zeros((len(i), len(self.tn)))
        E[np.arange(len(i)), tipo] = 1
        q = {}
        for p, (nome, s) in enumerate(PERIODI.items()):
            x = M.periodo(o, s, g["mu"][nome], COSTO)
            w = settimane(nome)
            giorni = (w.stop - w.start) * 7
            cap = C[:, s].sum(1) / giorni
            viva = cap[0] > 1e-6
            cresce, t = x["cresce"], np.nan_to_num(x["t"])
            lg = np.log(np.maximum(cresce[0], 1e-9))
            q[nome] = (cresce[0], t, viva, x["caduta"])
            su = (cresce > 1 + 1e-6) & viva
            self.n[p] += viva.sum()
            self.su[:, :, p] += su.sum(2)
            self.fermi[:, p] += ((np.abs(cresce[0] - 1) <= 1e-6) & viva).sum(1)
            self.batte[:, p] += ((cresce[0] > g["tenere"][nome]) & viva).sum(1)
            self.oltre[:, p] += ((cresce[0] > g["cassa"][nome]) & viva).sum(1)
            self.salvati[:, p] += (su[0] & ~su[0, 0]).sum(1)
            dt = t - t[0]
            for k, v in (("log", lg), ("t", t), ("dt", dt), ("capitale", cap), ("cambi", x["cambi"] * 365 / giorni), ("caduta", x["caduta"])):
                self.somme[k][:, p] += v @ viva
            c = np.clip((lg - FONDO) / LARGO, 0, CASSE - 1).astype(int) + np.arange(len(lg))[:, None] * CASSE
            self.casse[:, p] += np.bincount(c[:, viva].ravel(), minlength=len(lg) * CASSE).reshape(-1, CASSE).astype(np.int32)
            V = E * viva[:, None]
            self.tn[:, p] += V.sum(0)
            for k, v in ((self.tsu, su[0].astype(float)), (self.tt, t), (self.tdt, dt)):
                k[:, :, p] += (v @ V).T
        for nome, s in SOLO_PRIMA.items():
            x = M.periodo(o, s, g["mu"][nome], COSTO)
            q[nome] = (x["cresce"][0], np.nan_to_num(x["t"]), C[0, s].sum(0) > 1e-6 * 7 * settimane(nome).stop, x["caduta"])
        ok, pure = g["scelta"][:, None], g["pure"][:, None]
        for j, (prima, dopo) in enumerate(SCELTE):
            (c0, t0, v0, _), (c1, t1, v1, giu) = q[prima], q[dopo]
            su0 = c1[0] > 1 + 1e-6
            v = v0 & v1
            m = np.arange(len(i))
            for k, r in enumerate((np.zeros(len(i), int), *(np.where(chi, y, -99).argmax(0) for chi in (ok, pure) for y in (c0, t0)))):
                a, z = c1[r, m], t1[r, m]
                for nome, y in (("n", v), ("su", (a > 1 + 1e-6) & v), ("log", np.log(np.maximum(a, 1e-9)) * v), ("meglio", (a > c1[0] * (1 + 1e-6)) & v), ("t", z * v), ("dt", (z - t1[0]) * v),
                                ("batte", (a > g["tenere"][dopo]) & v), ("oltre", (a > g["cassa"][dopo]) & v), ("salvati", (a > 1 + 1e-6) & ~su0 & v), ("persi", (a <= 1 + 1e-6) & su0 & v), ("fermi", (np.abs(a - 1) <= 1e-6) & v), ("caduta", giu[r, m] * v)):
                    self.scelte[nome][j, k] += y.sum()
                if k:
                    self.quali[j, k - 1] += np.bincount(r[v], minlength=len(c0))
            self.con_senno[j] += [(((c1 > 1 + 1e-6) & chi).any(0) & v).sum() for chi in (ok, pure)]
        for (p, c), vecchi in self.cima.items():
            v = (q[p][0] if c == "guadagno" else q[p][1])
            r = np.where(ok, v, -99).argmax(0)
            m = np.arange(len(i))
            prima = {"dal 2023": "2018-22", "dal 2024": "2018-23", "otto anni": "otto anni"}[p]
            self.cima[p, c] = cima(np.vstack([vecchi, np.column_stack([v[r, m], i, r, q[prima][0][r, m]])]))

    def unisci(self, x: Conto) -> None:
        self.metodi += x.metodi
        for k in ("n", "su", "fermi", "batte", "oltre", "salvati", "casse", "tn", "tsu", "tt", "tdt", "quali", "con_senno"):
            getattr(self, k)[...] += getattr(x, k)
        for d, e in ((self.somme, x.somme), (self.scelte, x.scelte)):
            for k in d:
                d[k] += e[k]
        for k in self.cima:
            self.cima[k] = cima(np.vstack([self.cima[k], x.cima[k]]))
        np.maximum(self.caso, x.caso, out=self.caso)


def cima(v: np.ndarray) -> np.ndarray:
    return v[np.argsort(-v[:, 0], kind="stable")[:CIMA]]


# ---------------------------------------------------------------- uso reale: chi era in testa a ogni giro
class Testa:
    """Per ogni giro, finestra passata e criterio, i 400 migliori tentativi visti finora."""

    def __init__(self):
        self.soglie = np.full((len(finestre()), 2), -1e9, F)
        self.chi, self.v = np.zeros((0, 4), np.int64), np.zeros(0, F)
        self.nuovi: list = []

    def guarda(self, A, Be, K, i, g) -> None:
        if self.soglie[0, 0] < -1e8:                                           # la prima volta bastano poche regole per farsi un'idea delle soglie
            for a in range(0, 40, 8):
                self._cerca(A[a:a + 8], Be[a:a + 8], K[a:a + 8], i, g, a)
                self.stringi()
            self.chi, self.v = self.chi[:0], self.v[:0]
        self._cerca(A, Be, K, i, g, 0)
        if sum(len(v) for _, v in self.nuovi) > 400_000:
            self.stringi()

    def _cerca(self, A, Be, K, i, g, da) -> None:
        c, v = M.scorri(A, Be, K, g["fin"], g["mu_fin"], COSTO, self.soglie)
        ok = g["scelta"][c[:, 2] + da]
        self.nuovi.append((np.column_stack([c[ok, 0], c[ok, 1], c[ok, 2] + da, i[c[ok, 3]]]).astype(np.int64), v[ok]))

    def stringi(self) -> None:
        c = np.concatenate([self.chi, *(x for x, _ in self.nuovi)])
        v = np.concatenate([self.v, *(x for _, x in self.nuovi)])
        g = c[:, 0] * 2 + c[:, 1]
        o = np.lexsort((-v, g))
        c, v, g = c[o], v[o], g[o]
        inizio = np.r_[0, np.flatnonzero(np.diff(g)) + 1]
        posto = np.arange(len(g)) - np.repeat(inizio, np.diff(np.r_[inizio, len(g)]))
        ultimo = posto == IN_TESTA - 1
        s = self.soglie.reshape(-1)
        s[g[ultimo]] = np.maximum(s[g[ultimo]], v[ultimo])
        self.chi, self.v, self.nuovi = c[posto < IN_TESTA], v[posto < IN_TESTA], []

    def svuota(self) -> tuple[np.ndarray, np.ndarray]:
        self.stringi()
        chi, v = self.chi, self.v
        self.chi, self.v = chi[:0], v[:0]
        return chi, v


def lavora(arg):
    fam, ids = arg
    g, f = _g, _g["fonte"]
    o = Conto(len(g["R"]), len(f.tipi))
    teste = g.setdefault("teste", (Testa(), Testa()))                          # con tutte le regole; con il solo budget fisso
    f.prepara(ids)
    q = None
    for a in range(0, len(ids), f.pacco):
        i = ids[a:a + f.pacco]
        d, lato = f.blocco(i)
        q = M.corri(d, g["R"], g["contesto"], g["calendario"], g["climi"], COSTO, lato, g["tratto"], q if q and q[0].shape[2] == len(i) else None)
        A, Be, K, C = q
        o.aggiungi(i, f.tipo[i], M.tratti(A, Be, K, PEZZI, COSTO, RISPARMI), C, g)
        g["caso"].massimi(A, Be, o.caso)
        teste[0].guarda(A, Be, K, i, g)
        teste[1].guarda(A[:1], Be[:1], K[:1], i, g)
    return fam, o, [t.svuota() for t in teste]


def conta(fonte: FO.Fonte, g: dict, processi: int = 4, lavoro: int = 8, limite: int | None = None, dico=print) -> dict:
    """Passa tutti i metodi di una fonte. `limite`: solo i primi blocchi di ogni famiglia, per le prove."""
    _g.clear()
    _g.update(g, fonte=fonte)
    n = fonte.pacco * lavoro
    lavori = [(k, i[a:a + n].copy()) for k, i in ((k, np.sort(i)) for k, i in fonte.gruppi().items()) for a in range(0, len(i) if limite is None else min(len(i), limite), n)]      # copie: una vista terrebbe in memoria tutto l'elenco
    fam: dict[str, Conto] = {}
    teste, ora, fatti, tot = (Testa(), Testa()), time.time(), 0, sum(len(i) for _, i in lavori)
    M.libreria()
    with ProcessPoolExecutor(processi, mp_context=multiprocessing.get_context("fork")) as ex:
        for k, (nome, o, trovati) in enumerate(ex.map(lavora, lavori)):
            if nome in fam:
                fam[nome].unisci(o)
            else:
                fam[nome] = o
            for t, x in zip(teste, trovati):
                t.nuovi.append(x)
                t.stringi()
            fatti += o.metodi
            if k % max(1, len(lavori) // 20) == 0:
                dico(f"[{time.time() - ora:.0f}s] {fatti} di {tot}", flush=True)
    return {"famiglie": fam, "testa": (teste[0].chi, teste[0].v), "testa fissa": (teste[1].chi, teste[1].v), "tipi": list(fonte.tipi)}


# ---------------------------------------------------------------- le fonti
def apri(nome: str, b: B.Banco, v8: Path, lavoro: Path) -> FO.Fonte:
    """Le stesse fonti, negli stessi numeri, per chiunque le riapra."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    lib = lambda: G.Libreria(v8, lavoro / "giorni", b)  # noqa: E731
    p = lavoro / "p"
    if nome == "semplici":
        return FO.Semplici(lib())
    if nome == "combinazioni":
        return FO.Combinazioni(lib())
    if nome == "modelli":
        return FO.Probabilita(p, ["ml", "ml_notizie", "insiemi", "scelte", "regole3", "modelli3", "logistiche4", "oracoli"], b)
    if nome == "indicatori":
        return FO.Probabilita(p, [f"combinazioni_{a}_{h}" for a in ("2017", "2021") for h in (7, 14, 30, 60, 90)], b, varianti=[(0, 0), (1, 0)])
    if nome == "notizie":
        z = np.load(lavoro / "notizie_stati.npy", mmap_mode="r")
        return FO.Stati(z, pd.read_pickle(lavoro / "notizie_scheda.pkl"), b.r["1d"])
    if nome == "incroci":
        L = lib()
        i = FO.K.rappresentanti(L.S0, L.base, FO.K.COPPIE)
        s = np.sign(np.where(np.abs(L.S0[:, i]) >= 5, L.S0[:, i], 0))
        z, q = np.load(lavoro / "notizie_stati.npy", mmap_mode="r"), pd.read_pickle(lavoro / "notizie_scheda.pkl")
        k = FO.K.rappresentanti(np.asarray(z), q, 100)
        zk = np.sign(np.where(np.abs(z[:, k]) >= 5, z[:, k], 0))
        return FO.Incroci(zk, list(q["nome"].iloc[k]), s, [f"{n} [{x}]" for n, x in zip(L.base["nome"].iloc[i], L.base["passo"].iloc[i])], b.r["1d"], "notizie insieme ai metodi di V8")
    if nome in ("ore", "scommesse", "caso_ore"):
        return FO.Dentro({c: np.load(lavoro / f"{nome}_{c}.npy", mmap_mode="r") for c in FO.CAMPI}, pd.read_pickle(lavoro / f"{nome}_scheda.pkl"))
    if nome == "giudice":
        import giudice
        U = giudice.scelti(b, v8, lavoro)
        return FO.Pesati(U, np.arange(len(U)), np.load(lavoro / "giudice_quote.npy", mmap_mode="r"), pd.read_pickle(lavoro / "giudice_scheda.pkl"))
    if nome == "caso_giorni":
        return FO.Stati(np.load(lavoro / "caso_giorni_stati.npy", mmap_mode="r"), pd.read_pickle(lavoro / "caso_giorni_scheda.pkl"), b.r["1d"])
    if nome == "portafogli":
        return FO.Stati(np.load(lavoro / "portafogli_stati.npy", mmap_mode="r"), pd.read_pickle(lavoro / "portafogli_scheda.pkl"), b.r["1d"], verso=(0,))
    raise ValueError(nome)


def main() -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    a = argparse.ArgumentParser()
    a.add_argument("fonte")
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--processi", type=int, default=4)
    a.add_argument("--limite", type=int)
    x = a.parse_args()
    b = B.Banco(B.C.orario())
    g = impianto(b, x.lavoro)
    f = apri(x.fonte, b, x.v8, x.lavoro)
    print(x.fonte, len(f), "metodi,", len(g["R"]), "regole", flush=True)
    r = conta(f, g, x.processi, limite=x.limite)
    out = x.lavoro / ("prove" if x.limite else "conti")
    out.mkdir(exist_ok=True)
    with open(out / f"{x.fonte}.pkl", "wb") as h:
        pickle.dump(r, h)
    print("fatto", x.fonte, flush=True)


if __name__ == "__main__":
    import tutti_i_budget as io                                                # così gli oggetti salvati portano il nome del modulo e si riaprono da qualunque parte
    io.main()
