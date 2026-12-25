"""Backtest V5: comandi.

  python scripts/v5/esegui_v5.py scarica  --dati D            # export on-chain già troncati alla fonte
  python scripts/v5/esegui_v5.py registra --dati D            # impronte (una volta, prima dei risultati)
  python scripts/v5/esegui_v5.py taratura --dati D --out C    # quante volte il metodo grida al lupo su mercati senza direzione
  python scripts/v5/esegui_v5.py tutto    --dati D --out C    # C: cartella nuova fuori dal repository

I prezzi si scaricano con scripts/v2/esperimenti.py nella stessa cartella D. Impostare OMP_NUM_THREADS=1: i processi sono già paralleli.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from functools import reduce
from pathlib import Path

import combina as C  # noqa: I001  (imposta i percorsi)
import controlli as K5
import finti as F
import indicatori as I
import numpy as np
import pandas as pd

import esperimenti as X2
import tocchi as T

V4 = I.dati.REPO / "analysis" / "backtest-v4" / "risultati"
SOGLIA = 0.01                                                                  # cinque ricerche distinte: 5% in tutto
METRO = {"indicatori": ("punti", "indipendenti"), "famiglie": ("punti", "indipendenti"), "scelte": ("punti", "indipendenti"), "tocco": ("tolto", "indipendenti"), "regole": ("vantaggio", "n_indip")}


def lavori() -> list[tuple]:
    """I più lunghi per primi."""
    return [("regole", h, 3) for h in I.ORIZZONTI] + [("direzione", h, a) for a in C.ARENE for h in I.ORIZZONTI] + [("tocco", h, a) for a in C.ARENE for h in K5.TOCCO] + [("regole", h, o) for o in (2, 1) for h in I.ORIZZONTI]


def lavoro(arg) -> dict:
    (cosa, h, k), d, tab, errori, in_piu, mondi, pochi = arg
    if cosa == "direzione":
        return C.direzione(d, tab, h, k, in_piu, mondi)
    if cosa == "tocco":
        return C.tocco(d, tab, errori[h], h, k, in_piu)
    return C.regole(d, tab, h, k, in_piu, pochi)


def giudica(parti: list[dict]) -> dict[str, pd.DataFrame]:
    """Unisce le celle, corregge per tutta la ricerca in una volta sola e applica la regola di promozione."""
    o = {k: pd.concat([x[k] for x in parti if k in x], ignore_index=True) for k in dict.fromkeys(k for x in parti for k in x) if k != "z_max"}
    for k in dict.fromkeys(k for x in parti for k in x["z_max"]):
        o[k]["p_corretto"] = F.corretto(o[k]["z"], reduce(np.maximum, [x["z_max"][k] for x in parti if k in x["z_max"]]))
    for k, (v, n) in METRO.items():
        if k in o:
            pref = {"vantaggio": "vant"}.get(v, v)
            def stable(r):
                periods = C.PERIODI.get(r.get("arena"), {})
                return bool(periods) and all(pd.notna(r.get(f"{pref}_{name}")) and r[f"{pref}_{name}"] > 0 for name in periods)
            o[k]["promosso"] = (o[k]["p_corretto"] < SOGLIA) & (o[k][v] > 0) & o[k].apply(stable, axis=1) & (o[k][n] >= 30)
    return o


def tutto(d: pd.DataFrame, tab: pd.DataFrame, in_piu: dict | None = None, mondi: int = C.MONDI, pochi: int = C.POCHI, processi: int = 4, cosa: tuple = ("direzione", "tocco", "regole")) -> dict[str, pd.DataFrame]:
    metodo = T.ufficiale(pd.read_csv(V4 / "tocchi.csv"))
    with ProcessPoolExecutor(processi) as e:
        errori, o = {}, {}
        if "tocco" in cosa:
            m = list(e.map(K5.mondo, [(d, pochi, k, metodo) for k in (None, *range(pochi))], chunksize=4))
            errori = {h: np.column_stack([x[0][h] for x in m]) for h in K5.TOCCO}
            o["letture_v4"] = K5.letture_v4([x[1] for x in m], pd.read_csv(V4 / "quattro_letture.csv"))
        parti = list(e.map(lavoro, [(k, d, tab, errori, in_piu, mondi, pochi) for k in lavori() if k[0] in cosa]))
    return giudica(parti) | o


def lineare_e_logistica(d: pd.DataFrame, tab: pd.DataFrame) -> pd.DataFrame:
    """La versione lineare dice le stesse cose della logistica di V4 (E2)?"""
    righe, t = [], d.index
    G, i0 = C.ristime(t, "dal 2021")
    for h in I.Q.ORIZZONTI:
        X, y, n = I.con_fase(tab, d, h), I.K.esito(d["close"].to_numpy(), h), len(t) - h
        for nome, v in ({"tutte e quattro": sum(I.QUATTRO.values(), [])} | I.QUATTRO).items():
            a = I.Q.cammina(X[v], y, h)[i0:n]
            b = C.cammina(X[v].to_numpy(float), np.nan_to_num(y)[:, None], [(nome, np.arange(len(v))[None, :])], G, i0, h, C.tagli(t)[0], quante=0)["previsioni"][i0:n, 0]
            ok = np.isfinite(a) & np.isfinite(b) & np.isfinite(y[i0:n])
            a, b, obs = a[ok] > .5, b[ok] > .5, y[i0:n][ok] > .5
            righe.append({"h": h, "famiglie": nome, "matched": int(ok.sum()), "coverage": float(ok.mean()),
                          "stessa_direzione": (a == b).mean() if len(a) else np.nan,
                          "azzeccate_logistica": (a == obs).mean() if len(a) else np.nan,
                          "azzeccate_lineare": (b == obs).mean() if len(b) else np.nan,
                          "sempre_su": obs.mean() if len(obs) else np.nan})
    return pd.DataFrame(righe)


def tarature(d: pd.DataFrame, grezzi: dict, quanti: int = 100, mondi: int = 200, processi: int = 4) -> pd.DataFrame:
    with ProcessPoolExecutor(processi) as e:
        return pd.DataFrame(e.map(K5.taratura, [(d, grezzi, quanti, k, h, "dal 2021", mondi) for h in I.Q.ORIZZONTI for k in range(quanti)], chunksize=4))


def scrivi(o: dict[str, pd.DataFrame], out: Path, nome: str) -> None:
    for k, v in o.items():
        v.round(5).to_csv(out / f"{k}.csv", index=False)
    (out / f"meta_{nome}.json").write_text(json.dumps({"natura": "storico esplorativo", "eseguito_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "commit": X2.commit(),
                                                       "sha256_prezzo": I.dati.registro()[I.dati.SERIE]["sha256"], "ultimo_giorno_letto": I.dati.ULTIMO_GIORNO}, indent=1) + "\n")
    print("fatto:", {k: len(v) for k, v in o.items()})


def main():
    a = argparse.ArgumentParser()
    a.add_argument("comando", choices=["scarica", "registra", "taratura", "tutto"])
    a.add_argument("--dati", type=Path, required=True)
    a.add_argument("--out", type=Path)
    x = a.parse_args()
    if x.comando == "scarica":
        for f in I.ONCHAIN.values():
            g = I.dati.fuori_repo(x.dati) / f"{f}.csv"
            if not g.exists():
                g.write_bytes(I.dati.scarica(I.indirizzo(f)))
        return
    if x.comando == "registra":
        with I.FONTI.open("x") as f:
            f.write(json.dumps({"nota": "Prezzo: registro V2. Dollaro, tassi, liquidità, COT Bitcoin: registro V3. Sentiment: registro V4. Impronte calcolate sulle sole righe note al 07/12/2025.", "file": I.scheda(x.dati)}, indent=1, ensure_ascii=False) + "\n")
        return
    d, g, out = I.dati.carica(x.dati), I.grezzi(x.dati), I.dati.fuori_repo(x.out)
    out.mkdir(parents=True, exist_ok=True)
    if (out / f"meta_{x.comando}.json").exists():
        raise SystemExit("Risultati già presenti: usare una cartella nuova.")
    if x.comando == "taratura":
        return scrivi({"taratura": tarature(d, g)}, out, x.comando)
    tab = I.tabella(d, g)
    scrivi(tutto(d, tab) | {"lineare_e_logistica": lineare_e_logistica(d, tab)}, out, x.comando)


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[1]))
    from forecast_integrity import block_legacy
    block_legacy("esegui_v5.py")
    main()
