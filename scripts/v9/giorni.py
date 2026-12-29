"""Backtest V9: i metodi della V8 giorno per giorno. Le regole sul budget decidono alle 00:00 UTC, quindi di ogni metodo servono i risultati di ogni giorno, non solo di ogni settimana.

    export BTC_PRIVATE_DIR=...
    python scripts/v9/giorni.py --v8 CARTELLA_V8 --lavoro CARTELLA            # rifà gli stati di V8 e salva i giorni

Per chi decide alle 00:00 basta la posizione. Per chi decide dentro la giornata si salvano guadagno, esposizione media e cambi del giorno, e la posizione all'inizio e alla fine, divisi tra parte comprata e parte venduta.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import multiprocessing
import pickle
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI.parent / "v8")]
import banco as B  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

BASE = B.C.REPO / "analysis" / "backtest-v9"
T = B.SETTIMANE * 7                                                            # giorni dal 01/01/2018 al 07/12/2025
F = np.float32
CAMPI = ("g", "x", "u")                                                        # guadagno lordo, esposizione media, cambi dentro la giornata
PARTI = ("prezzi", "orologio", "esterni", "posizioni", "apprendimento", "apprendimento_ore", "serie", "oracoli", "gestione")      # l'ordine di V8


def a_giorni(P: np.ndarray, r: np.ndarray, m: int, pezzo: int = 256) -> dict[str, np.ndarray]:
    """P: posizioni su candele più corte del giorno, m al giorno. Prima la parte comprata, poi quella venduta."""
    n = P.shape[1]
    o = {k: np.empty((2, T, n), F) for k in CAMPI} | {k: np.empty((T, n), np.int8) for k in "se"}
    r = r.reshape(T, m, 1).astype(F)
    for a in range(0, n, pezzo):
        p = np.nan_to_num(P[:, a:a + pezzo].astype(F)).reshape(T, m, -1)
        z = slice(a, a + p.shape[2])
        o["s"][:, z], o["e"][:, z] = np.round(100 * p[:, 0]), np.round(100 * p[:, -1])
        for j, q in enumerate((np.maximum(p, 0), np.minimum(p, 0))):
            o["g"][j, :, z], o["x"][j, :, z], o["u"][j, :, z] = (q * r).sum(1), q.mean(1), np.abs(np.diff(q, axis=1)).sum(1)
    return o


def pacchi(parte: str, b: B.Banco, v8: Path, passo: str | None = None):
    """Gli stessi pacchi di `esegui_v8.calcola`, nello stesso ordine: famiglia, nomi, posizioni, passo, serie rivista."""
    import esegui_v8 as E
    if parte == "prezzi":
        for f, n, X in E.pacchi_prezzi(b, passo):
            yield f, n, X, passo, False
    elif parte == "orologio":
        import orologio as R
        for f in (R.calendario, R.eventi):
            for x in f(b):
                yield (*x, False)
    elif parte == "posizioni":
        import esterni as X
        for x in X.orarie_tutte(b):
            yield x if len(x) == 5 else (*x, False)
    elif parte == "apprendimento_ore":
        import apprendimento as A
        yield ("apprendimento automatico", *A.orari(b, pd.read_pickle(v8 / "indizi_ore.pkl"), 1), "1h", False)
    elif parte in ("serie", "oracoli"):
        import serie as Z
        for x in (Z.tutte(b) if parte == "serie" else Z.oracoli(b, v8)):
            yield (*x, False)
    elif parte == "gestione":
        import gestione as G
        for x in G.tutte(b):
            yield (*x, False)


def _lavoro(arg):
    parte, passo, v8, out = arg
    b = B.Banco(B.C.orario())
    schede, raccolte = [], []
    for fam, nomi, P, p, _ in pacchi(parte, b, v8, passo):
        if p in ("1d", "1w") or not len(nomi):
            continue
        raccolte.append(a_giorni(P, b.r[p], B.PASSI[p] // 7))
        schede.append(pd.DataFrame({"famiglia": fam, "nome": nomi, "passo": p}))
    if not schede:
        return parte, passo, 0
    k = f"{parte}_{passo or 'tutto'}"
    for c in (*CAMPI, "s", "e"):
        np.save(out / f"{k}_{c}.npy", np.concatenate([x[c] for x in raccolte], axis=-1))
    pd.concat(schede, ignore_index=True).to_pickle(out / f"{k}_scheda.pkl")
    return parte, passo, sum(map(len, schede))


def salva(v8: Path, out: Path, quali: list[str] | None = None, processi: int = 4) -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    lavori = [("prezzi", p, v8, out) for p in ("1h", "2h", "4h", "6h", "8h", "12h")] + [(k, None, v8, out) for k in ("gestione", "posizioni", "apprendimento_ore", "orologio", "serie", "oracoli")]
    lavori = [x for x in lavori if quali is None or x[0] in quali]
    with ProcessPoolExecutor(processi, mp_context=multiprocessing.get_context("spawn")) as ex:
        for x in ex.map(_lavoro, lavori):
            print(*x, flush=True)


# ---------------------------------------------------------------- lettura a blocchi
class Libreria:
    """Le regole semplici di V8, nello stesso ordine e nelle stesse versioni, un blocco alla volta."""

    def __init__(self, v8: Path, lavoro: Path, b: B.Banco | None = None):
        # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
        raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
        import orologio as R
        self.b = b or B.Banco(B.C.orario())
        self.r = self.b.r["1d"].astype(F)
        self.rh = self.b.r["1h"].reshape(T, 24).astype(F)
        self.disegni = R.disegni()[0]                                          # 168 ore x schemi settimanali
        self.stati, self.dove, schede, parti = [], {}, [], []
        for p in PARTI:
            with open(v8 / f"{p}.pkl", "rb") as f:
                d = pickle.load(f)
            parti.append(d["S"].assign(parte=p))
            self.stati.append(d["stati"])
            schede.append(d["base"].assign(parte=p, colonna=np.arange(len(d["base"]))))
        self.S = pd.concat(parti, ignore_index=True)
        self.base = pd.concat(schede, ignore_index=True)
        chiave = {x: j for j, x in enumerate(zip(self.base["parte"], self.base["famiglia"], self.base["nome"], self.base["passo"]))}
        self.regola = np.array([chiave.get(x, -1) for x in zip(self.S["parte"], self.S["famiglia"], self.S["nome"], self.S["passo"])])
        fam = self.S["famiglia"].isin(("finestre della settimana", "ore del giorno", "giorni della settimana")) & (self.regola < 0)
        self.schema = np.full(len(self.S), -1)
        self.schema[fam.to_numpy()] = np.arange(int(fam.sum()))
        if (self.regola[~fam] < 0).any() or fam.sum() != self.disegni.shape[1]:
            raise ValueError("Regole di V8 non ritrovate")
        self.versione = self.S["versione"].map({k: i for i, k in enumerate(B.VERSIONI)}).to_numpy(int)
        self.S0 = np.concatenate(self.stati, axis=1)
        self.dentro = {}                                                        # regola -> file e colonna, per chi decide dentro la giornata
        self.file = {}
        for f in sorted(lavoro.glob("*_scheda.pkl")):
            k = f.name[:-len("_scheda.pkl")]
            q = pd.read_pickle(f)
            self.file[k] = {c: np.load(lavoro / f"{k}_{c}.npy", mmap_mode="r") for c in (*CAMPI, "s", "e")}
            p = k.rsplit("_", 1)[0]
            for j, x in enumerate(zip(q["famiglia"], q["nome"], q["passo"])):
                self.dentro[chiave[(p, *x)]] = (k, j)

    def __len__(self) -> int:
        return len(self.S)

    def blocco(self, i: np.ndarray) -> dict[str, np.ndarray]:
        """Guadagno lordo, esposizione, cambi interni, posizione alle 00:00 e a fine giornata: (giorni, metodi)."""
        n = len(i)
        o = {k: np.zeros((T, n), F) for k in ("g", "x", "u", "s", "e")}
        v = self.versione[i]
        q = np.flatnonzero(self.schema[i] >= 0)
        if len(q):
            D = self.disegni[:, self.schema[i[q]]].astype(F).reshape(7, 24, -1)
            rh = self.rh.reshape(B.SETTIMANE, 7, 24)
            o["g"][:, q] = np.einsum("wdh,dhn->wdn", rh, D).reshape(T, -1)
            for k, y in (("x", D.mean(1)), ("u", np.abs(np.diff(D, axis=1)).sum(1)), ("s", D[:, 0]), ("e", D[:, -1])):
                o[k][:, q] = np.tile(y, (B.SETTIMANE, 1))
        altri = np.flatnonzero(self.schema[i] < 0)
        reg = self.regola[i[altri]]
        interna = np.array([x in self.dentro for x in reg], bool)
        q = altri[~interna]
        if len(q):
            s = versione(self.S0[:, reg[~interna]].astype(F) / 100, v[q])
            o["s"][:, q] = o["e"][:, q] = o["x"][:, q] = s
            o["g"][:, q] = s * self.r[:, None]
        q = altri[interna]
        if len(q):
            per: dict[str, list] = {}
            for z, x in zip(q, reg[interna]):
                k, j = self.dentro[x]
                per.setdefault(k, []).append((z, j))
            for k, l in per.items():
                f, z, j = self.file[k], np.array([a for a, _ in l]), np.array([c for _, c in l])
                w = np.stack([(v[z] != 2), (v[z] != 1)]).astype(F)            # versione 0: tutte e due le parti; 1: comprata; 2: venduta
                for c in CAMPI:
                    y = f[c][:, :, j]
                    o[c][:, z] = y[0] * w[0] + y[1] * w[1]
                for c in "se":
                    o[c][:, z] = versione(f[c][:, j].astype(F) / 100, v[z])
        return o


def versione(s: np.ndarray, v: np.ndarray) -> np.ndarray:
    return np.where(v == 0, s, np.where(v == 1, np.maximum(s, 0), np.minimum(s, 0))).astype(F)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--parti", nargs="*")
    x = a.parse_args()
    x.lavoro.mkdir(parents=True, exist_ok=True)
    salva(x.v8, x.lavoro, x.parti)
