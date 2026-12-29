"""Backtest V9: le scommesse con due livelli, da V4, V6 e V7. Si compra quando il livello sopra è più probabile di quanto dica il caso, si vende quando lo è quello sotto, e si chiude al primo dei due.

    python scripts/v9/scommesse.py --v6 CARTELLA --lavoro CARTELLA

Tre fonti di probabilità: le gare di V6 (quattro coppie di livelli, 90 giorni), i tocchi di V6 (la probabilità di V4 corretta con tutti gli indicatori: quanto è più probabile toccare +x che −x), il simulatore di V7 con le sue cinque spinte.
Una scommessa alla volta, aperta alle 00:00 UTC. Le uscite si guardano ora per ora; se nella stessa ora si toccano tutti e due i livelli, vale quello peggiore.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import pickle
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import giorni as G
import numpy as np
import pandas as pd
import pronostici as Q

B, T, F = G.B, G.T, np.float32
GIORNI, PERCORSI = 90, 4000
LETTURE = ("qualunque vantaggio", "vantaggio oltre 3 punti", "vantaggio oltre 5 punti", "vantaggio oltre 10 punti", "in proporzione al vantaggio, tutto a 10 punti", "Kelly", "un quarto di Kelly", "rispetto al solito")


def letture(p: np.ndarray, solita: np.ndarray, giu: float, su: float) -> dict[str, np.ndarray]:
    """p: probabilità che arrivi prima il livello sopra. Con un prezzo che va a caso vale a / (a + b), con a e b le distanze sotto e sopra. Da −1 (vende tutto) a +1 (compra tutto)."""
    a, b = -giu, su
    v = p - a / (a + b)
    k = p / a - (1 - p) / b                                                    # Kelly: positivo se conviene comprare, negativo se conviene vendere
    X = (np.sign(v), *(np.sign(v) * (np.abs(v) > q) for q in (0.03, 0.05, 0.10)), v / 0.10, k, k / 4, np.sign(p - solita))
    return {n: np.clip(np.nan_to_num(x), -1, 1).astype(F) for n, x in zip(LETTURE, X)}


class Uscite:
    """Per ogni 00:00: quando e a che prezzo finisce una scommessa aperta lì."""

    def __init__(self, b: B.Banco, giu: float, su: float, giorni: int):
        o = b.ore.reindex(pd.date_range(B.DA + pd.Timedelta(hours=1), B.FINE, freq="h"))
        apre, alto, basso = (o[k].to_numpy(float) for k in ("open", "high", "low"))
        self.p0 = b.ore["close"].reindex(pd.date_range(B.DA, B.FINE, freq="D")).to_numpy(float)
        n = T * 24
        self.ora = np.empty(T, int)                                            # prima ora in cui si tocca un livello; −1: scade senza toccarne nessuno
        self.fine = np.minimum(np.arange(T) + giorni, T)                       # giorno in cui scade
        self.prezzo = np.full((2, T), np.nan)                                  # riga 0: chi ha comprato; riga 1: chi ha venduto
        for d in range(T):
            w = slice(d * 24, min(n, (d + giorni) * 24))
            s, g = self.p0[d] * (1 + su), self.p0[d] * (1 + giu)
            sopra, sotto = alto[w] >= s, basso[w] <= g
            q = sopra | sotto
            if not q.any():
                self.ora[d] = -1
                continue
            h = int(q.argmax())
            self.ora[d] = w.start + h
            x = apre[w.start + h]
            for i, peggio in enumerate((g, s)):
                livello = peggio if sopra[h] and sotto[h] else s if sopra[h] else g
                self.prezzo[i, d] = max(x, livello) if livello == s and x > s else min(x, livello) if livello == g and x < g else livello      # se apre già oltre, si esce all'apertura


def simula(q: np.ndarray, u: Uscite) -> dict[str, np.ndarray]:
    """Una scommessa alla volta, grande q (−1..+1) decisa alle 00:00. I cinque numeri del giorno, come in giorni.a_giorni, ma senza dividere le due parti."""
    o = {k: np.zeros(T, F) for k in ("g", "x", "u", "s", "e")}
    r = u.p0[1:] / u.p0[:-1] - 1
    d = 0
    attive = np.flatnonzero(q)
    while True:
        k = np.searchsorted(attive, d)
        if k == len(attive):
            return o
        d = int(attive[k])
        v, h = float(q[d]), int(u.ora[d])
        z = u.fine[d] if h < 0 else h // 24                                    # primo giorno non più intero
        o["g"][d:z], o["x"][d:z], o["s"][d:z], o["e"][d:z] = v * r[d:z], v, v, v
        if h >= 0:
            o["g"][z] = v * (u.prezzo[0 if v > 0 else 1, d] / u.p0[z] - 1)
            o["x"][z], o["u"][z], o["s"][z] = v * (h % 24 + 0.5) / 24, abs(v), v
            z += 1
        d = z


def _gioca(arg):
    """Un gruppo di serie con gli stessi livelli: tutte le letture. Parte comprata e parte venduta divise."""
    P, S, giu, su, giorni = arg
    b = B.Banco(B.C.orario())
    u = Uscite(b, giu, su, giorni)
    M = P.shape[1] * len(LETTURE)
    o = {k: np.zeros((2, T, M), F) for k in G.CAMPI} | {k: np.zeros((T, M), np.int8) for k in "se"}
    for j in range(P.shape[1]):
        for i, q in enumerate(letture(P[:, j], S[:, j], giu, su).values()):
            x, m = simula(q, u), j * len(LETTURE) + i
            for k, (c, parte) in enumerate(((1, x["x"] > 0), (-1, x["x"] < 0))):      # noqa: B007
                for f in G.CAMPI:
                    o[f][k, :, m] = np.where(parte, x[f], 0)
            for f in "se":
                o[f][:, m] = np.round(100 * x[f])
    return o


# ---------------------------------------------------------------- le probabilità
def _gara7(arg):
    """Simulatore di V7: per ogni giorno 4.000 percorsi di 90 giorni e, con ognuna delle cinque spinte, chi arriva prima."""
    import simulatore as S7
    righe, coppie = arg
    b = B.Banco(B.C.orario())
    st = S7.Stato(B.C.raggruppa(b.ore, "D"), "orario", b.ore)
    out = np.empty((len(righe), len(S7.SPINTE), len(coppie)))
    for n, t in enumerate(righe):
        i = int(st.t.get_loc(t))
        p = st.passato(i)
        x = S7.percorsi(p, GIORNI, PERCORSI, np.random.default_rng([B.SEME, i]))
        for j, th in enumerate(st.spinte(i, GIORNI, p["g"]).values()):
            _, alto, basso, prima = S7.con_spinta(x, th)
            for k, (giu, su) in enumerate(coppie):
                a, z, _ = S7.gara(alto, basso, prima, giu, su)
                out[n, j, k] = a / max(a + z, 1e-9)
    return out


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--v6", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--processi", type=int, default=4)
    x = a.parse_args()
    import bersagli as BE
    import simulatore as S7
    griglia = pd.date_range(B.DA, periods=T, freq="D")
    gruppi, schede = [], []

    def aggiungi(famiglia, nomi, P, S, giu, su, giorni):
        gruppi.append((P, S, giu, su, giorni))
        schede.append(pd.DataFrame({"famiglia": famiglia, "nome": [n for n in nomi for _ in LETTURE], "tipo": list(LETTURE) * len(nomi)}))

    with ProcessPoolExecutor(x.processi) as ex:
        celle = [("gara", q, k) for q in BE.GARE for k in BE.ARENE] + [("tocco", (h, v), k) for h in BE.TOCCO for v in BE.LIVELLI for k in ("dal 2017", "dal 2021")]
        righe = dict(zip(celle, ex.map(Q._insieme, [(x.v6, *c) for c in celle])))
        inizio = {k: v[0] for k, v in BE.ARENE.items()}
        file = sorted(x.v6.glob("cella_*.pkl"))
        for (cella, r) in ex.map(Q._scelte_di, [(f, inizio) for f in file]):
            if cella in righe:
                righe[cella] = righe[cella] + r
        for (tipo, q, _), r in righe.items():
            if tipo == "gara":
                P, S, s = Q.unisci(r, "", griglia)
                aggiungi("scommesse: le gare di V6", s["nome"], P, S, *BE.GARE[q], BE.TEMPO)
        for h in BE.TOCCO:
            for v in (0.10, 0.20):
                for k in ("dal 2017", "dal 2021"):
                    su, giu = ({n[0]: p - s for n, p, s in righe["tocco", (h, w), k]} for w in (v, -v))
                    nomi = [n for n in su if n in giu]
                    solita_su, solita_giu = (righe["tocco", (h, w), k][0][2] for w in (v, -v))
                    solita = 0.5 + ((solita_su - solita_giu).reindex(griglia).to_numpy(float)) / 2
                    P = solita[:, None] + np.column_stack([((su[n] - giu[n]).reindex(griglia).to_numpy(float)) / 2 for n in nomi])
                    aggiungi("scommesse: i tocchi di V4 corretti da V6", [f"{n}, ±{v:.0%} in {h} giorni, {k}" for n in nomi], P, np.repeat(solita[:, None], len(nomi), 1), -v, v, h)
        coppie = list(BE.GARE.values())
        p7 = np.concatenate(list(ex.map(_gara7, [(r, coppie) for r in np.array_split(griglia, 4 * x.processi)])))
        for k, (nome, (giu, su)) in enumerate(BE.GARE.items()):
            P = p7[:, :, k]
            aggiungi("scommesse: il simulatore di V7", [f"spinta {s}, {nome}" for s in S7.SPINTE], P, pd.DataFrame(P).expanding(30).mean().shift(1).to_numpy(), giu, su, BE.TEMPO)
        with open(x.lavoro / "p" / "gare.pkl", "wb") as f:
            pickle.dump((gruppi, schede), f)
        scheda = pd.concat(schede, ignore_index=True)
        forme = {k: (2, T, len(scheda)) for k in G.CAMPI} | {k: (T, len(scheda)) for k in "se"}
        file = {k: np.lib.format.open_memmap(x.lavoro / f"scommesse_{k}.npy", "w+", np.int8 if k in "se" else F, z) for k, z in forme.items()}
        n = 0
        for o in ex.map(_gioca, gruppi):
            m = o["s"].shape[1]
            for k, v in o.items():
                file[k][..., n:n + m] = v
            n += m
    scheda.to_pickle(x.lavoro / "scommesse_scheda.pkl")
    print("scommesse", len(scheda), scheda.groupby("famiglia").size().to_dict(), flush=True)


if __name__ == "__main__":
    main()
