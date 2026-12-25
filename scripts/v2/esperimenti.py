"""Backtest V2: un comando per ogni esperimento.

  python scripts/v2/esperimenti.py prova                                   # dati inventati, nessuna lettura o scrittura
  python scripts/v2/esperimenti.py prepara   --dati /percorso/dati         # scarica l'esportazione troncata e ne verifica l'hash
  python scripts/v2/esperimenti.py volatilita|intervalli|barriere|modelli|blocchi --dati /percorso/dati --out /percorso/nuovo
  python scripts/v2/esperimenti.py tutto     --dati /percorso/dati --out /percorso/nuovo     # i cinque sopra, in parallelo
  python scripts/v2/esperimenti.py fotografie --out /percorso/nuovo  # punteggio degli snapshot gia' archiviati in models/
  python scripts/v2/esperimenti.py congela   --dati /percorso/dati         # scrive la specifica prospettica (una volta per versione)
  python scripts/v2/esperimenti.py emetti                                  # previsioni di oggi, file nuovo, mai riscritto
  python scripts/v2/esperimenti.py esiti                                   # punteggi delle previsioni maturate

Protocollo: analysis/backtest-v2/protocollo.md. `--out` deve essere una cartella nuova fuori dal repository.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import barriere as B  # noqa: E402
import dati  # noqa: E402
import intervalli as I  # noqa: E402
import modelli_btc as MB  # noqa: E402
import prospettico as P  # noqa: E402
import statistica as st  # noqa: E402
import volatilita as V  # noqa: E402

warnings.filterwarnings("ignore", category=RuntimeWarning)


def volatilita(d, B_=st.REPLICHE):
    p = V.previsioni(d["close"])
    met = pd.concat([V.metriche(f, h) for h, f in p.items()], ignore_index=True)
    con, spa = V.confronti(p, B_)
    per = pd.concat([st.per_periodo(pd.DataFrame({m: V.qlike(g["y"], g[m]) for m in g.columns[1:]})).rename_axis("modello").reset_index().assign(h=h)
                     for h, g in ((h, V.eleggibili(f)) for h, f in p.items())], ignore_index=True)
    return {"volatilita_metriche": met, "volatilita_confronti": con, "volatilita_spa": spa, "volatilita_qlike_periodi": per,
            "volatilita_convenzione_storica": V.convenzione_storica(d["close"]),
            "volatilita_aggiunte_dopo": V.aggiunte_dopo_i_risultati(p, B_)}


def intervalli(d, B_=st.REPLICHE):
    met, con, spa = I.valuta(I.previsioni(d["close"], V.previsioni(d["close"])), B_)
    return {"intervalli_metriche": met, "intervalli_confronti": con, "intervalli_spa": spa}


def barriere(d, B_=st.REPLICHE):
    met, con, cal = B.valuta(B.previsioni(d), B_)
    return {"barriere_metriche": met, "barriere_confronti": con, "barriere_calibrazione": cal,
            "supporti_resistenze": B.valuta_livelli(B.supporti_resistenze(d), B_)}


def modelli(d, B_=st.REPLICHE):
    met, con = MB.valuta_prezzo(MB.previsioni_prezzo(d["close"]), B_)
    return {"modelli_metriche": met, "modelli_confronti": con}


def blocchi(d, B_=st.REPLICHE):
    a, b = MB.valuta_blocchi(MB.blocchi(d), B_)
    return {"blocchi_contro_base": a, "rendimenti_contro_prezzo_invariato": b}


ESPERIMENTI = {"volatilita": volatilita, "intervalli": intervalli, "barriere": barriere, "modelli": modelli, "blocchi": blocchi}


def _uno(nome, d, B_):
    return {k: v.round(6) for k, v in ESPERIMENTI[nome](d, B_).items()}


def commit() -> str:
    g = lambda *a: subprocess.run(["git", "-C", str(dati.REPO), *a], capture_output=True, text=True).stdout.strip()  # noqa: E731
    return g("rev-parse", "HEAD") + ("+modifiche" if g("status", "--porcelain", "--", "scripts") else "")


def esegui(nomi, cartella_dati: Path, out: Path):
    out = dati.fuori_repo(out)
    d = dati.carica(cartella_dati)
    out.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(max_workers=min(4, len(nomi))) as ex:
        fut = {n: ex.submit(_uno, n, d, st.REPLICHE) for n in nomi}
        for n, f in fut.items():
            for k, t in f.result().items():
                t.to_csv(out / f"{k}.csv", index=False)
            print("fatto:", n, flush=True)
    meta = {"natura": "storico esplorativo", "esperimenti": list(nomi), "eseguito_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "commit": commit(), "sha256_dati": dati.registro()[dati.SERIE]["sha256"], "ultimo_giorno_letto": (d.index[-1] - pd.Timedelta(days=1)).date().isoformat(),
            "valutazione_dal": st.VALUTAZIONE.date().isoformat(), "repliche_bootstrap": st.REPLICHE, "seme": st.SEME,
            "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__}
    (out / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n")


def prova():
    d = dati.sintetiche(3400)
    for n in ESPERIMENTI:
        print(n, {k: len(v) for k, v in _uno(n, d, 200).items()}, flush=True)
    print(json.dumps({"solo_dati_inventati": True, "file_letti_o_scritti": 0}))


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("comando", choices=["prova", "prepara", *ESPERIMENTI, "tutto", "fotografie", "congela", "emetti", "esiti"])
    a.add_argument("--dati", type=Path)
    a.add_argument("--out", type=Path)
    x = a.parse_args(argv)
    if x.comando in ("emetti", "esiti", "fotografie"):
        from forecast_integrity import block_legacy
        block_legacy(x.comando)
    spec = P.CARTELLA / f"specifica_{P.VERSIONE}.json"
    if x.comando == "prova":
        return prova()
    if x.comando in ("prepara", "congela", *ESPERIMENTI, "tutto") and not x.dati:
        a.error("serve --dati")
    if x.comando == "prepara":
        print(dati.prepara(x.dati))
    elif x.comando in (*ESPERIMENTI, "tutto"):
        if not x.out:
            a.error("serve --out, una cartella nuova fuori dal repository")
        esegui(list(ESPERIMENTI) if x.comando == "tutto" else [x.comando], x.dati, x.out)
    elif x.comando == "fotografie":
        if not x.out:
            a.error("serve --out")
        dati.fuori_repo(x.out).mkdir(parents=True, exist_ok=False)
        P.fotografie(dati.REPO / "models" / "snapshots").round(4).to_csv(x.out / "fotografie_modelli.csv", index=False)
    elif x.comando == "congela":
        s = P.congela(dati.carica(x.dati), dati.registro()[dati.SERIE]["sha256"])
        spec.parent.mkdir(parents=True, exist_ok=True)
        with spec.open("x") as f:
            f.write(json.dumps(s, indent=1) + "\n")
        print(spec)
    else:
        ora = datetime.now(timezone.utc)
        d, sha, preso = P.recenti(ora, os.environ.get("EXPLORE21_KEY"))
        if x.comando == "emetti":
            print(P.salva(P.emetti(d, json.loads(spec.read_text()), datetime.now(timezone.utc), preso, sha, commit()), P.CARTELLA / "previsioni"))
            return
        dest = P.CARTELLA / "esiti"
        for f in sorted((P.CARTELLA / "previsioni").glob("*.jsonl")):
            r = [json.loads(z) for z in f.read_text().splitlines()]
            for h in V.ORIZZONTI:
                g = dest / f"{f.stem}_h{h:02d}.jsonl"
                e = [] if g.exists() else P.esiti([z for z in r if z["horizon_days"] == h], d, ora)
                if e:
                    dest.mkdir(parents=True, exist_ok=True)
                    with g.open("x") as k:
                        k.write("".join(json.dumps(z) + "\n" for z in e))
                    print(g)


if __name__ == "__main__":
    main()
