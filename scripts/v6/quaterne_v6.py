"""Backtest V6, aggiunta DOPO i risultati: l'indicatore migliore insieme a ogni terna degli altri.

  python scripts/v6/quaterne_v6.py --out C      # C: cartella delle celle; scrive dopo_quaterne.csv

La variazione a 91 giorni della curva dei tassi USA tra 5 e 30 anni, il miglior indicatore da solo, era rimasta fuori dalle quaterne: somiglia (correlazione oltre 0,40 a catena) a indicatori
che venivano prima nell'elenco. Qui si aggiunge a tutte le terne possibili nell'elenco delle terne, più lungo (doppioni tolti oltre 0,70). Il resto è uguale: stesse cinque celle, stesso motore,
stessi mercati finti. Le quaterne senza la curva erano già state provate dalla ricerca principale.
"""

from __future__ import annotations

import argparse
import pickle
import tempfile
import time
from math import comb
from pathlib import Path

import bersagli as B  # noqa: I001  (imposta i percorsi)
import esegui_v6 as V
import insieme as Z
import motore as M
import numpy as np
import pandas as pd
import tutti as A

PRIMO = "curva5_30_91"
GIRO = "for (int q = 0; q < K * K; q++)"                                       # nel motore: q / K è il primo indicatore, q % K il secondo


def elenchi(X: pd.DataFrame, S: pd.DataFrame, arena: str) -> tuple[list[str], list[str]]:
    """Gli indicatori della ricerca (doppioni tolti oltre 0,95) e quelli delle terne (oltre 0,70) con PRIMO davanti a tutti: restano fuori quelli che gli somigliano."""
    tutti = A.scelti(X, S, arena, V.SOGLIE[1])
    terne = A.scelti(X[[PRIMO, *(k for k in X if k != PRIMO)]], S, arena, V.SOGLIE[3])
    if PRIMO not in tutti or terne[0] != PRIMO:
        raise ValueError(f"{arena}: {PRIMO} non c'è")
    return tutti, [k for k in terne if k in tutti]


def cerca_col_primo(c: M.Cella, **altro) -> dict:
    """M.cerca a quattro con il primo indicatore sempre dentro: del motore cambia solo dove finisce il giro esterno."""
    s, vero = M.SORGENTE.read_text(), M.SORGENTE
    if s.count(GIRO) != 1:
        raise ValueError("Il motore è cambiato")
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "motore_col_primo.c"
        f.write_text(s.replace(GIRO, GIRO.replace("K * K", "K")))
        try:
            M.SORGENTE = f
            r = M.cerca(c, 4, **altro)
        finally:
            M.SORGENTE = vero
    return {**r, "quante": comb(len(c.G) - 1, 3)}


def cella(quale: tuple, dati: dict, elenco: int = 500) -> tuple[dict, pd.DataFrame, np.ndarray]:
    """Come la ricerca 1 di esegui_v6, solo per le quaterne con PRIMO."""
    tipo, q, arena = quale
    d, X, S = dati["d"], dati["X"], dati["S"]
    t, n = d.index, len(d)
    pista, inizio = (B.riga(t, x) for x in B.ARENE[arena][::-1])
    Y, h, peso, prima = V.bersaglio(dati["m"], dati["errori"], tipo, q)
    da = max(B.riga(t, B.DA), prima)
    X = A.con_fase(X, d, peso)[["fase", *X]]
    S = pd.concat([pd.DataFrame([{"indicatore": "fase", "famiglia": "ciclo", "di_allora": True, "blocco": A.BLOCCO["ciclo"]}]), S], ignore_index=True)
    tutti, quali = elenchi(X, S, arena)
    c = M.prepara(X[tutti].to_numpy(float), Y, pista, inizio, h, V.REGOLA * peso, da)
    s0, i0, fine, tv = M.dispersione(c), inizio - c.primo, n - h - c.primo, t[inizio:n - h]
    cs = M.parte(c, np.array([tutti.index(k) for k in quali]))
    r = cerca_col_primo(cs, elenco=elenco, s0=s0)
    base = c.media[np.repeat(np.arange(len(c.media)), np.diff(c.inizio))][i0:fine, 0]
    y, gg = Y[inizio:n - h, 0], n - h - inizio
    comune = {"tipo": tipo, "bersaglio": V.nome(quale).split(", ")[1], "arena": arena, "giorni": gg, "indipendenti": gg // peso}
    P = M.previsione(cs, r["migliori"][:60])[i0:fine]
    blocco, pulito = S.set_index("indicatore")["blocco"], S.set_index("indicatore")["di_allora"]
    tab = []
    for k in range(P.shape[1]):
        v = [quali[j] for j in r["migliori"][k]]
        tab.append({**comune, "combinazione": " + ".join(v), "blocchi": " + ".join(dict.fromkeys(blocco[v])), "di_allora": bool(pulito[v].all()), "z": r["z"][k], **V.misura(P[:, k], base, y, tv, tipo)})
    somma = {**comune, "indicatori": len(quali), "combinazioni": r["quante"], "p_migliore": (r["zmax"] >= r["zmax"][0] - 1e-6).mean()}
    return somma, pd.DataFrame(tab), r["zmax"]


def main(out: Path) -> None:
    dati, tab, massimi = V.leggi(out), [], []
    for i in range(len(V.CELLE)):                                              # la soglia della fortuna conta anche tutte le prove già fatte
        with (out / f"cella_{i:02d}.pkl").open("rb") as f:
            massimi += [v for k, v in pickle.load(f)["massimi"].items() if k.startswith("combinazioni")]
    for c in V.PRINCIPALI:
        t = time.time()
        s, r, z = cella(c, dati)
        tab.append(r.assign(indicatori=s["indicatori"], combinazioni=s["combinazioni"], p_migliore=s["p_migliore"]))
        massimi.append(z)
        print(f"{V.nome(c)}: {s}, {time.time() - t:.0f} s", flush=True)
    r = pd.concat(tab, ignore_index=True)
    r["p_corretto"] = Z.corretto(r["z"], np.max(massimi, 0))
    r.round(5).to_csv(out / "dopo_quaterne.csv", index=False)
    print(r.groupby(["bersaglio", "arena"], sort=False).agg(combinazioni=("combinazioni", "first"), p_cella=("p_migliore", "first"), p_corretto=("p_corretto", "min"), tolto=("tolto", "first")).to_string())


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[1]))
    from forecast_integrity import block_legacy
    block_legacy("quaterne_v6.py")
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    main(A.I.dati.fuori_repo(a.parse_args().out))
