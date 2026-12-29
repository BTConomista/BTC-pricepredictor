"""Backtest V8: calcola una parte dei metodi e la salva nella cartella di lavoro (fuori dal repository: contiene risultati per ogni metodo, non serie di dati).

    export BTC_PRIVATE_DIR=...                                                  # archivio privato
    python scripts/v8/esegui_v8.py prezzi --lavoro CARTELLA                     # poi: orologio, esterni, posizioni, apprendimento, apprendimento_ore, serie, oracoli, gestione
    python scripts/v8/giudizio.py --lavoro CARTELLA --out analysis/backtest-v8/risultati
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

import banco as B
import numpy as np
import pandas as pd

CLASSICHE = {"candele giapponesi", "incroci e rotture", "figure", "armonici", "divergenze", "Fibonacci"}
LUNGO = {"1h": 720, "2h": 720, "4h": 720, "6h": 500, "8h": 500, "12h": 400, "1d": 400, "1w": 100}


def candele(ore: pd.DataFrame, passo: str) -> pd.DataFrame:
    """Candele più lunghe; l'indice è la chiusura. La settimana finisce la domenica a mezzanotte UTC."""
    if passo == "1h":
        return ore
    if passo == "1w":
        import tecnica as T
        w = T.settimanali(candele(ore, "1d"))
        return w.set_axis(w.index.as_unit("ns"))
    g = ore.index.ceil(pd.Timedelta(hours=168 // B.PASSI[passo]))
    x = ore.groupby(g).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    n = ore["close"].groupby(g).size()
    return x[n == n.max()]


def base(passo: str, storia: pd.DataFrame) -> pd.DataFrame:
    """Le candele con la storia che serve: per le medie più lunghe, non di più."""
    d = candele(storia, passo)
    return d if passo in ("1d", "1w") else d.loc["2016-06-01":]


class Raccolta:
    """Mette insieme i pacchi di stati di una parte: numeri settimanali per versione, e stato alle 00:00 UTC per le combinazioni."""

    def __init__(self, b: B.Banco):
        self.b, self.parti, self.stati, self.schede = b, [], [], []

    def metti(self, famiglia: str, nomi: list[str], P: np.ndarray, passo: str, rivista: bool = False) -> None:
        if not len(nomi):
            return
        S = pd.DataFrame({"famiglia": famiglia, "nome": nomi, "rivista": rivista})
        self.parti.append(B.Magazzino.da(self.b, P, passo, S))
        self.stati.append(np.round(100 * np.nan_to_num(self.b.su(P, self.b.t[passo], "1d").astype(np.float32))).astype(np.int8))
        self.schede.append(S.assign(passo=passo))

    def chiudi(self) -> dict:
        m = B.Magazzino.unisci(self.parti)
        return {"g": m.g, "x": m.x, "k": m.k, "S": m.S, "stati": np.concatenate(self.stati, axis=1) if self.stati else None, "base": pd.concat(self.schede, ignore_index=True) if self.schede else None}


def pacchi_prezzi(b: B.Banco, passo: str, figure: bool = True):
    """Tutti gli stati tecnici di una durata di candela: famiglia, nomi, stati sulla griglia di decisione."""
    import prezzi as P
    import tecnica as T
    warnings.simplefilter("ignore")
    d = base(passo, b.ore)
    for f, n, X in P.tutte(d, LUNGO[passo]):
        if n:
            yield f, n, b.su(X, d.index, passo)
    if passo == "1h":
        for f, n, X in P.giornata(d):
            yield f, n, b.su(X, d.index, passo)
    if not figure:
        return
    e = d.tz_convert(None).tz_localize("UTC")
    E = T.segnali(e.iloc[-3000:] if passo == "1h" else e)
    if passo == "1h":                                                          # troppe candele per i cicli di V6 in un colpo solo: a pezzi, come in V7
        import ore as O
        gruppi = {c: k for k, x in E.items() for c in x}
        X = O.segnali(d, processi=1)
        E = {k: X[[c for c in X if gruppi[c] == k]] for k in E}
    for f, n, X in P.classiche(d, E):
        if n:
            yield f, n, b.su(X, d.index, passo)


def _prezzi(passo: str) -> dict:
    b = B.Banco(B.C.orario())
    r = Raccolta(b)
    for f, n, X in pacchi_prezzi(b, passo):
        r.metti(f, n, X, passo)
    return r.chiudi()


def unisci(parti: list[dict]) -> dict:
    return {k: np.concatenate([p[k] for p in parti], axis=1) for k in ("g", "x", "k", "stati")} | {k: pd.concat([p[k] for p in parti], ignore_index=True) for k in ("S", "base")}


def calcola(parte: str, lavoro: Path) -> dict:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    b = B.Banco(B.C.orario())
    r = Raccolta(b)
    if parte == "prezzi":
        with ProcessPoolExecutor(4) as e:
            return unisci(list(e.map(_prezzi, ("1h", "2h", "4h", "6h", "8h", "12h", "1d", "1w"))))
    if parte == "orologio":
        import orologio as R
        for f in (R.calendario, R.eventi):
            for x in f(b):
                r.metti(*x)
        out = r.chiudi()
        m = R.settimanali(b)
        return out | {k: np.concatenate([out[k], getattr(m, k)], axis=1) for k in "gxk"} | {"S": pd.concat([out["S"], m.S.assign(rivista=False)], ignore_index=True)}
    if parte == "finti":
        import orologio as R
        for x in R.finti(b):
            r.metti(*x)
    elif parte in ("esterni", "posizioni"):
        import esterni as X
        for x in (X.giornaliere_tutte if parte == "esterni" else X.orarie_tutte)(b):
            r.metti(*x)
    elif parte == "apprendimento":
        import apprendimento as A
        r.metti("apprendimento automatico", *A.giornalieri(b), "1d")
    elif parte == "apprendimento_ore":
        import apprendimento as A
        import ore as O
        F = lavoro / "indizi_ore.pkl"
        if not F.exists():
            O.carica()[2].to_pickle(F)
        r.metti("apprendimento automatico", *A.orari(b, pd.read_pickle(F)), "1h")
    elif parte in ("serie", "oracoli"):
        import serie as Z
        for x in (Z.tutte(b) if parte == "serie" else Z.oracoli(b, lavoro)):
            r.metti(*x)
    elif parte == "gestione":
        import gestione as G
        for x in G.tutte(b):
            r.metti(*x)
    else:
        raise ValueError(parte)
    return r.chiudi()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("parti", nargs="+")
    a.add_argument("--lavoro", type=Path, required=True)
    x = a.parse_args()
    x.lavoro.mkdir(parents=True, exist_ok=True)
    for p in x.parti:
        d = calcola(p, x.lavoro)
        with open(x.lavoro / f"{p}.pkl", "wb") as f:
            pickle.dump(d, f, protocol=5)
        print(p, len(d["base"]) if d["base"] is not None else 0, "regole,", len(d["S"]), "versioni", flush=True)
