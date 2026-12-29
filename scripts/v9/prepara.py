"""Backtest V9: prepara le fonti che non sono modelli.

    python scripts/v9/prepara.py notizie|caso|contesto --v8 CARTELLA --lavoro CARTELLA

notizie: le regole su notizie, sentiment e politica. caso: i 4.000 segnali tirati a sorte e la luna di V8, giorno per giorno. contesto: quello che guardano le regole di budget; controlla che ne esca l'elenco pubblicato.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from pathlib import Path

import budget
import contesto as X
import giorni as G
import notizie as N
import numpy as np
import pandas as pd
import pronostici as Q

B = G.B


def notizie(b: B.Banco, lavoro: Path) -> None:
    S, schede = [], []
    for fam, nomi, P, _, rivista in N.regole(b):
        S.append((100 * P).astype(np.int8))
        schede.append(pd.DataFrame({"famiglia": fam + (" (serie riviste in seguito)" if rivista else ""), "nome": nomi}))
    np.save(lavoro / "notizie_stati.npy", np.concatenate(S, axis=1))
    d = pd.concat(schede, ignore_index=True)
    d.to_pickle(lavoro / "notizie_scheda.pkl")
    print("notizie", d.groupby("famiglia").size().to_dict(), flush=True)


def caso(b: B.Banco, lavoro: Path) -> None:
    import orologio as R
    giorni, dentro = [], []
    for fam, nomi, P, passo in R.finti(b):
        s = pd.DataFrame({"famiglia": fam if fam == "luna" else f"a caso, ogni {'4 ore' if passo == '4h' else 'giorno'}", "nome": nomi})
        if passo == "1d":
            giorni.append(((100 * P).astype(np.int8), s))
        else:
            dentro.append((G.a_giorni(P, b.r[passo], B.PASSI[passo] // 7), s))
    np.save(lavoro / "caso_giorni_stati.npy", np.concatenate([x for x, _ in giorni], axis=1))
    pd.concat([s for _, s in giorni], ignore_index=True).to_pickle(lavoro / "caso_giorni_scheda.pkl")
    for k in ("g", "x", "u", "s", "e"):
        np.save(lavoro / f"caso_ore_{k}.npy", np.concatenate([d[k] for d, _ in dentro], axis=-1))
    pd.concat([s for _, s in dentro], ignore_index=True).to_pickle(lavoro / "caso_ore_scheda.pkl")
    print("caso", [x.shape for x, _ in giorni], [len(s) for _, s in dentro], flush=True)


def contesto(b: B.Banco, v8: Path, lavoro: Path) -> None:
    P, S, s = Q.carica(lavoro / "p", "ml")
    X.salva(lavoro, v8, b, G.Libreria(v8, lavoro / "giorni", b), np.nanmean(P - S, axis=1))
    R, vecchie = budget.elenco(X.carica(lavoro)[0]), pd.read_csv(G.BASE / "regole_budget.csv")
    if list(R["nome"]) != list(vecchie["nome"]) or not np.allclose(R[["a", "b", "k", "j1", "j2"]], vecchie[["a", "b", "k", "j1", "j2"]]):
        raise ValueError("Le regole non sono quelle pubblicate")
    print("contesto", len(R), "regole, media di", len(s), "modelli", flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("cosa", choices=["notizie", "caso", "contesto"])
    a.add_argument("--v8", type=Path)
    a.add_argument("--lavoro", type=Path, required=True)
    x = a.parse_args()
    banco = B.Banco(B.C.orario())
    if x.cosa == "contesto":
        contesto(banco, x.v8, x.lavoro)
    else:
        {"notizie": notizie, "caso": caso}[x.cosa](banco, x.lavoro)
