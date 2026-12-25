"""Backtest V5: che cosa dicono le combinazioni all'ultima chiusura. Pesi stimati solo fino al 07/12/2025; descrittivo, nessuna specifica prospettica.

  python scripts/v5/oggi.py --dati D --onchain O     # O: cartella con gli stessi due export on-chain, aggiornati a oggi
"""

from __future__ import annotations

import argparse
import itertools
import os
from datetime import datetime, timezone
from pathlib import Path

import combina as C  # noqa: I001  (imposta i percorsi)
import indicatori as I
import numpy as np
import pandas as pd

import prospettico as P


def adesso(d: pd.DataFrame, rec: pd.DataFrame, onchain: Path) -> pd.Series:
    """Gli stessi indicatori all'ultima chiusura di `rec` (ultime 230 barre), con i file di oggi. Manca solo la fase del ciclo."""
    est, t = I.dati.REPO / "data" / "external", rec.index
    u = pd.DataFrame(index=t)
    for k, f in I.K.UFFICIALI.items():
        u = u.join(I.K.allinea(pd.read_csv(est / f), t).add_prefix(k + "_"))
    k = int(np.argmax(d["high"].to_numpy()))
    c = I.K.caratteristiche(rec, u)
    g = {n: (est / f).read_bytes() for n, f in I.FILE.items()} | {n: (onchain / f"{f}.csv").read_bytes() for n, f in I.ONCHAIN.items()}
    X = I.Q.zone(rec, (float(d["high"].iloc[k]), d.index[k])).join(I.Q.sentiment(t, t[-1].date().isoformat())).join(I.Q.posizioni(u)).join(c[sum((I.ALTRE[n] for n in ("tendenza", "dollaro", "tassi", "liquidità Fed")), [])]).join(I.altri(t, g))
    return X.iloc[-1]


def leggi(d: pd.DataFrame, tab: pd.DataFrame, x: pd.Series, quando: pd.Timestamp, h: int, arena: str, in_piu: dict | None = None) -> pd.DataFrame:
    """Probabilità di rialzo di ogni famiglia o insieme di famiglie, e voto delle 25 migliori finora. L'ultima riga di d lascia il posto a oggi."""
    base, altre = C.colonne(arena, in_piu)
    fam = base | altre
    nomi, (G, i0), n = sum(fam.values(), []), C.ristime(d.index, arena), len(d)
    A = I.con_fase(tab, d, h)[nomi].to_numpy(float)
    A[-1] = pd.concat([x, pd.Series({"fase": float(I.Q.fase_oggi(d, quando, h))})])[nomi].to_numpy(float)
    if not np.isfinite(A[-1]).all():
        raise ValueError(f"Mancano: {[k for k, v in zip(nomi, A[-1]) if not np.isfinite(v)]}")
    quanti = lambda g: sum(len(fam[f]) for f in g)  # noqa: E731
    insiemi = sorted(C.per_famiglia(list(base), list(altre)), key=quanti)
    gruppi = C.per_indicatore(len(nomi)) + [("famiglie", np.array([[nomi.index(v) for f in g for v in fam[f]] for g in gg])) for _, gg in itertools.groupby(insiemi, key=quanti)]
    o = C.cammina(A, C.esiti(np.log(d["close"].to_numpy(float))[:, None], h), gruppi, np.append(G[G < n - 1], n - 1), i0, h, C.tagli(d.index)[0])
    p = o["previsioni"][-1, -len(insiemi):]
    r = [{"arena": arena, "h": h, "insieme": " + ".join(g), "p_rialzo": float(v), "dice": "giù" if v <= 0.5 else "su"} for g, v in zip(insiemi, p)]
    return pd.DataFrame(r + [{"arena": arena, "h": h, "insieme": f"voto delle {C.QUANTE} migliori: {g}", "p_rialzo": np.nan, "dice": "giù" if v["giu"][-1] else "su"} for g, v in o["scelte"].items()])


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[1]))
    from forecast_integrity import block_legacy
    block_legacy("oggi.py")
    a = argparse.ArgumentParser()
    a.add_argument("--dati", type=Path, required=True)
    a.add_argument("--onchain", type=Path, required=True)
    a.add_argument("--out", type=Path)
    z = a.parse_args()
    d, rec = I.dati.carica(z.dati), P.recenti(datetime.now(timezone.utc), os.environ.get("EXPLORE21_KEY"))[0]
    x, tab = adesso(d, rec, z.onchain), I.tabella(d, I.grezzi(z.dati))
    r = pd.concat([leggi(d, tab, x, rec.index[-1], h, arena) for arena in C.ARENE for h in I.ORIZZONTI], ignore_index=True)
    print("Chiusura del", (rec.index[-1] - pd.Timedelta(days=1)).date(), "\n", x.round(3).to_string())
    print(r[r["insieme"].isin([" + ".join(s) for n in (1, 2, 3, 4) for s in itertools.combinations(I.QUATTRO, n)]) | r["insieme"].str.startswith("voto")].round(3).to_string())
    if z.out:
        I.dati.fuori_repo(z.out).mkdir(parents=True, exist_ok=True)
        r.round(4).to_csv(I.dati.fuori_repo(z.out) / "oggi.csv", index=False)
