"""Backtest V9: quanto conta la fortuna nelle regole di budget, rifacendo davvero il conto.

    python scripts/v9/caso_esatto.py --v8 CARTELLA --lavoro CARTELLA

In ogni mercato finto il guadagno in più di ogni settimana cambia segno a caso, uguale per tutti i metodi; le posizioni restano quelle vere. Le regole di budget dipendono da come è andata prima, quindi si rifà tutto, giorno per giorno.
Il mercato 0 è quello vero. Per ogni famiglia di metodi un campione fissato a sorte.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import multiprocessing
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import conto as M
import contesto as X
import giorni as G
import numpy as np
import pandas as pd
import tutti_i_budget as E

B, T, F = G.B, G.T, np.float32
MONDI, QUANTI = 200, 64
FONTI = ("semplici", "combinazioni", "modelli", "indicatori", "notizie", "incroci", "ore", "scommesse", "portafogli", "caso_giorni", "caso_ore")
STATI = ("t", "dt", "su", "log")                                               # abilità, abilità in più rispetto al budget fisso, quota in positivo, logaritmo della crescita
_d: dict = {}


def finto(d: dict[str, np.ndarray], segni: np.ndarray, mu: float) -> dict[str, np.ndarray]:
    """G* = mu X + segno (G − mu X), un segno a settimana."""
    s = np.repeat(segni, 7).astype(F)[:, None]
    m = F(mu) * d["x"]
    return {**d, "g": m + s * (d["g"] - m)}


def _famiglia(k: int):
    d, lato = _d["dati"][k]
    g, W, r, avanti = _d["g"], _d["segni"], _d["r"], _d["avanti"]
    mu, q = float(r.mean()), None
    out = np.empty((len(W), len(STATI), len(g["R"]), len(E.PERIODI)), F)
    for w, segni in enumerate(W):
        rf = mu + np.repeat(segni, 7) * (r - mu)
        contesto = tuple(np.roll(v, 7 * avanti[w], axis=0) for v in g["contesto"]) if avanti[w] else g["contesto"]
        q = M.corri(finto(d, segni, mu), g["R"], contesto, g["calendario"], g["climi"], E.COSTO, lato, g["tratto"], q)
        o = M.tratti(*q[:3], E.PEZZI, E.COSTO)
        for p, (nome, s) in enumerate(E.PERIODI.items()):
            z = E.settimane(nome)
            x = M.periodo(o, s, float(rf[z.start * 7:z.stop * 7].mean()), E.COSTO)
            viva = q[3][0, s].sum(0) > 1e-6
            t, c = np.nan_to_num(x["t"])[:, viva], x["cresce"][0][:, viva]
            if viva.any():
                out[w, :, :, p] = t.mean(1), (t - t[0]).mean(1), (c > 1 + 1e-6).mean(1), np.log(np.maximum(c, 1e-9)).mean(1)
            else:
                out[w, :, :, p] = 0
    return out


def senza_halving(g: dict) -> dict:
    """La regola dell'halving diventa «tutto il budget, sempre»: chi sceglie tra le regole non la può più usare."""
    R = g["R"]
    via = R.loc[(R["tipo"] == M.TIPI.index("contesto")) & R["nome"].str.contains("halving"), "j1"].to_numpy()
    su, giu = (np.array(c, copy=True) for c in g["contesto"])
    su[:, via], giu[:, via] = 1, 1
    return {**g, "contesto": (su, giu)}


MESI = [(v, c) for v in (12, 14, 16, 17, 18, 19, 20, 22, 24) for c in (24, 26, 28, 30, 32, 34, 36) if c - v >= 6]


def altri_mesi(g: dict) -> dict:
    """Solo la regola dell'halving, con tutte le coppie di mesi provate (vende al mese v, ricompra al mese c). I mesi 18 e 30 li ha scelti chi conosceva già i cicli: qui si contano tutte le scelte possibili."""
    R = g["R"]
    t = pd.date_range(B.DA, periods=T, freq="D").as_unit("ns")
    mesi = X.leggi(t, "eventi/giorni_dal_halving.csv", "days_since_halving").to_numpy(float) / 30.44
    su = np.stack([(mesi < v) | (mesi >= c) for v, c in MESI], 1).astype(F)
    riga = R[R["nome"].str.contains("halving")].iloc[0]
    regole = pd.concat([R.iloc[:1], pd.DataFrame([{**riga, "nome": f"halving: vende al mese {v}, ricompra al mese {c}", "j1": j} for j, (v, c) in enumerate(MESI)])], ignore_index=True).astype(R.dtypes)
    return {**g, "R": regole, "contesto": (su, 1 - su)}


def solo_mercato(g: dict) -> dict:
    """Solo le regole su mercato, notizie e modelli: il loro budget dipende dalla data e non dal metodo, quindi si può spostare nel tempo."""
    R = g["R"]
    return {**g, "R": R[(np.arange(len(R)) == 0) | (R["tipo"] == M.TIPI.index("contesto")) & (R["gruppo"] != "a caso")].reset_index(drop=True)}


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--mesi", action="store_true", help="controllo in più: la regola dell'halving con tutte le coppie di mesi")
    a.add_argument("--senza-halving", action="store_true", help="controllo in più: chi sceglie tra le regole non può usare quella dell'halving")
    a.add_argument("--spostati", action="store_true", help="controllo in più: mercato vero, budget delle regole su mercato, notizie e modelli spostati nel tempo di 1, 2, ... 413 settimane")
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--processi", type=int, default=4)
    x = a.parse_args()
    b = B.Banco(B.C.orario())
    g, caso = E.impianto(b, x.lavoro), np.random.default_rng([B.SEME, 9])
    if x.senza_halving:
        g = senza_halving(g)
    if x.mesi:
        g = altri_mesi(g)
    if x.spostati:
        g = solo_mercato(g)
    dati, nomi = [], []
    for fonte in FONTI:
        f = E.apri(fonte, b, x.v8, x.lavoro)
        for fam, i in f.gruppi().items():
            i = np.sort(caso.permutation(i)[:QUANTI])
            f.prepara(i)
            dati.append(f.blocco(i))
            nomi.append((fonte, fam, len(i)))
        del f
        print(fonte, len(nomi), flush=True)
    segni = np.random.default_rng([B.SEME, 91]).choice([-1.0, 1.0], (MONDI, B.SETTIMANE))
    segni = np.vstack([np.ones((1, B.SETTIMANE)), segni]) if not x.spostati else np.ones((B.SETTIMANE, B.SETTIMANE))
    _d.update(dati=dati, g=g, segni=segni, avanti=np.arange(B.SETTIMANE) if x.spostati else np.zeros(len(segni), int), r=b.r["1d"])
    M.libreria()
    with ProcessPoolExecutor(x.processi, mp_context=multiprocessing.get_context("fork")) as ex:
        o = np.stack(list(ex.map(_famiglia, range(len(dati)))))
    if x.spostati:
        np.savez_compressed(x.lavoro / "caso_esatto_spostati.npz", valori=o, regole=g["R"]["nome"].to_numpy(str))
        return print("fatto spostati", o.shape, flush=True)
    if x.mesi:
        np.savez_compressed(x.lavoro / "caso_esatto_mesi.npz", valori=o)
        return print("fatto mesi", o.shape, flush=True)
    if x.senza_halving:
        i = np.flatnonzero(g["R"]["tipo"].isin([M.TIPI.index("migliore"), M.TIPI.index("media")]))
        np.savez_compressed(x.lavoro / "caso_esatto_senza_halving.npz", valori=o[:, :, :, i], regole=i)
        return print("fatto senza halving", o.shape, flush=True)
    np.savez_compressed(x.lavoro / "caso_esatto.npz", valori=o, periodi=np.array(list(E.PERIODI)), stati=np.array(STATI))
    pd.DataFrame(nomi, columns=["fonte", "famiglia", "metodi"]).to_csv(x.lavoro / "caso_esatto_famiglie.csv", index=False)
    print("fatto", o.shape, flush=True)


if __name__ == "__main__":
    main()
