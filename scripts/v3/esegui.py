"""Backtest V3: direzione, cicli e fasce al 70%.

  python scripts/v3/esegui.py prova                                  # dati inventati
  python scripts/v3/esegui.py registra                               # scrive le impronte dei dati ufficiali (una volta)
  python scripts/v3/esegui.py regole|modelli|cicli|fasce --dati D --out CARTELLA_NUOVA
  python scripts/v3/esegui.py finti --dati D --out CARTELLA --da 0 --quanti 50    # mercati finti, a pezzi
  python scripts/v3/esegui.py giudica --out CARTELLA                 # unisce regole e mercati finti
  python scripts/v3/esegui.py verifiche --dati D --out CARTELLA      # aggiunte dopo i risultati: prove più severe sulla fase del ciclo
  python scripts/v3/esegui.py congela --dati D                       # specifica prospettica v3.0 (una volta)
  python scripts/v3/esegui.py congela31 --dati D                     # specifica prospettica v3.1 (una volta)

D e' la cartella creata da `scripts/v2/esperimenti.py prepara`. Protocollo: analysis/backtest-v3/protocollo.md.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import argparse  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from concurrent.futures import ProcessPoolExecutor  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import condizioni as K  # noqa: E402  (aggiunge v2 e scripts al percorso)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import cicli as CI  # noqa: E402
import dati  # noqa: E402
import fasce as F  # noqa: E402
import modelli as M  # noqa: E402
import prospettico_v3 as P3  # noqa: E402
import prospettico_v31 as P31  # noqa: E402
import ricerca as R  # noqa: E402
import verifiche as W  # noqa: E402


def commit() -> str:
    g = lambda *a: subprocess.run(["git", "-C", str(dati.REPO), *a], capture_output=True, text=True).stdout.strip()  # noqa: E731
    return g("rev-parse", "HEAD") + ("+modifiche" if g("status", "--porcelain", "--", "scripts") else "")


def scrivi(out: Path, nome: str, tavole: dict, d: pd.DataFrame):
    for k, v in tavole.items():
        v.round(5).to_csv(out / f"{k}.csv", index=False)
    (out / f"meta_{nome}.json").write_text(json.dumps({"natura": "storico esplorativo", "comando": nome, "eseguito_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "commit": commit(),
                                                      "sha256_prezzo": dati.registro()[dati.SERIE]["sha256"], "ultimo_giorno_letto": (d.index[-1] - pd.Timedelta(days=1)).date().isoformat(),
                                                      "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__}, indent=1) + "\n")
    print("fatto:", nome, flush=True)


def regole(d, uff, **_):
    C = K.condizioni(K.caratteristiche(d, uff))
    r = R.esegui(d, C)
    s, e = R.divisione(d, C)
    return {"regole": r, "divisione": s, "divisione_migliori": e, "condizioni": pd.DataFrame({"condizione": C.columns, "giorni": C.sum().to_numpy()})}


def modelli(d, uff, B=M.st.REPLICHE, orizzonti=K.ORIZZONTI, lavori=4):
    X, c, t = K.caratteristiche(d, uff), d["close"].to_numpy(), d.index
    insiemi = {"prezzo": K.PER_MODELLI} | ({"prezzo e macro": K.PER_MODELLI + K.PER_MODELLI_UFF} if uff is not None else {})
    lav = [(i, (X[k].to_numpy(), c, t, h, f, g)) for i, k in insiemi.items() for h in orizzonti for f, g in R.FINESTRE.items()]
    with ProcessPoolExecutor(lavori) as ex:
        P = {(h, f, i): (y, p) for (i, _), (h, f, y, p) in zip(lav, ex.map(M.lavoro, [x for _, x in lav]))}
    return {"modelli": M.valuta(P, t, B), "modelli_calibrazione": M.calibrazione(P, t)}


def cicli(d, uff, S=(10_000, 2000)):
    ev, pr = CI.tempi(d, S[0])
    return {"cicli_eventi": ev, "cicli_prove": pr, "cicli_direzione": CI.direzione(d, S[1]), "cicli_periodi_alternativi": CI.periodi_alternativi(d),
            "tassi_base": CI.tassi_base(d), "cicli_segnali": CI.segnali(d, K.caratteristiche(d, uff))}


def fasce(d, uff):
    return {"fasce": F.valuta(F.previsioni(d), d.index)}


def verifiche(d, uff):
    ev, pr = W.tempi_crolli(d)
    return {"dopo_fase_severa": W.fase_severa(d), "dopo_fase_per_ciclo": W.fase_per_ciclo(d), "dopo_fase_filtrata": W.fase_filtrata(d), "dopo_crolli": ev, "dopo_crolli_prove": pr,
            "dopo_calendario": W.calendario_crolli(d), "dopo_quattro_anni_fissi": W.quattro_anni_fissi(d), "dopo_un_giorno": W.un_giorno(d, uff), "dopo_senza_halving": W.senza_halving(d, uff), "dopo_regole_scelte_14": W.regole_scelte(d, uff), "dopo_forza": W.forza(d, uff), "dopo_condizioni_singole": W.condizioni_singole(d, uff), "dopo_segnale_forza": W.segnale_forza(d, uff)}


def congela(d):
    c, t = d["close"].to_numpy(), d.index
    st = {}
    for h in P3.ORIZZONTI:
        z = R.punteggio(CI.analogo(np.log(c), t, h), K.esito(c, h), t, h)
        st[h] = (round(float(z["azzeccate"]), 4), round(float(z["sempre_su"]), 4))
    cal = W.calendario_crolli(d)
    cal = [{"evento": r.evento, "data_attesa": str(r.previsto)} for r in cal[cal["reale"].isna()].itertuples()]
    P3.SPEC.parent.mkdir(parents=True, exist_ok=True)
    with P3.SPEC.open("x") as f:
        f.write(json.dumps(P3.congela(d, dati.registro()[dati.SERIE]["sha256"], st, cal)) + "\n")
    print(P3.SPEC, st, cal)


def congela31(d):
    r = W.segnale_forza(d, K.ufficiali(d.index))
    r = r[r["periodo"] == "2012-25"].set_index("h")
    st = {str(h): {"azzeccate": round(float(r["azzeccate"][h]), 4), "sempre_su": round(float(r["sempre_su"][h]), 4)} for h in P31.ORIZZONTI}
    P31.SPEC.parent.mkdir(parents=True, exist_ok=True)
    with P31.SPEC.open("x") as f:
        f.write(json.dumps(P31.congela(d, dati.registro()[dati.SERIE]["sha256"], st), indent=1, ensure_ascii=False) + "\n")
    print(P31.SPEC, st)


COMANDI = {"regole": regole, "modelli": modelli, "cicli": cicli, "fasce": fasce, "verifiche": verifiche}


def registra():
    f = K.BASE / "fonti.json"
    if f.exists():
        raise SystemExit("Registro già presente: non si riscrive.")
    f.write_text(json.dumps({
        "nota": "Prezzo: registro V2 (analysis/backtest-v2/fonti.json), stessa esportazione. Qui le serie ufficiali aggiunte in V3.",
        "ufficiali": {k: {"file": f"data/external/{K.UFFICIALI[k]}", "sha256": h, "hash_di": "righe con available_at <= 2025-12-08T00:00Z, testo originale"} for k, h in K.impronte().items()},
        "diritti": "Opere del governo federale USA (Tesoro, Federal Reserve Board, CFTC): pubblico dominio. Verifica del repo in data/external/README.md.",
        "disponibilita": "Colonna available_at dei file: ora di uscita prudente, mai quella dell'osservazione. Durante gli shutdown il COT resta vecchio finché non esce davvero; oltre 21 giorni diventa mancante.",
        "verifica": "Curva nominale 2011 e 2025 riscaricata dal Tesoro il 23/12/2026: 499 giorni, 3 scadenze, nessuna differenza. Le altre serie: confronto con FRED già registrato nel README dei dati.",
        "limite": "Nessuna prova di vintage prima della cattura: l'ipotesi è che tassi, cambi, bilancio della Fed e COT non siano stati corretti dopo la pubblicazione.",
        "escluse": ["Azioni, oro, ETF, altre crypto: fonti con diritti non verificati", "M2, CPI, PIL: rivisti senza vintage ammesso", "MVRV, realized cap, difficulty, Puell: nessun vintage prima del 18/11/2026", "Funding, open interest e liquidazioni degli exchange: diritti non verificati"],
    }, indent=1, ensure_ascii=False) + "\n")
    print(f)


def prova():
    d = K.segno_casuale(dati.sintetiche(5226), 1)
    C = K.condizioni(K.caratteristiche(d)).iloc[:, :12]
    print(len(R.esegui(d, C, terne=True)), len(R.divisione(d, C)[0]), {k: len(v) for k, v in cicli(d, None, (50, 50)).items()}, {k: len(v) for k, v in fasce(d, None).items()})
    print(json.dumps({"solo_dati_inventati": True}))


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("comando", choices=["prova", "registra", *COMANDI, "finti", "giudica", "congela", "congela31"])
    a.add_argument("--dati", type=Path)
    a.add_argument("--out", type=Path)
    a.add_argument("--da", type=int, default=0)
    a.add_argument("--quanti", type=int, default=50)
    x = a.parse_args(argv)
    if x.comando == "prova":
        return prova()
    if x.comando == "registra":
        return registra()
    if x.comando == "congela":
        return congela(dati.carica(x.dati))
    if x.comando == "congela31":
        return congela31(dati.carica(x.dati))
    out = dati.fuori_repo(x.out)
    out.mkdir(parents=True, exist_ok=True)
    if x.comando == "giudica":
        V = [np.load(f) for f in sorted(out.glob("finti_*.npz"))]
        V, S = np.concatenate([v["v"] for v in V]), np.concatenate([v["s"] for v in V])
        r = pd.read_csv(out / "regole.csv")
        g = R.giudica(r, V[:, :, 0])
        g["finti_dal2022_95"] = np.quantile(V[:, :, 1], 0.95, axis=0)
        g["dal2022_p"] = (1 + (V[:, :, 1] >= r["dal2022_vantaggio"].to_numpy()).sum(0)) / (len(V) + 1)
        s = pd.read_csv(out / "divisione.csv")
        s["finti_mediana_al_70"], s["finti_95_al_70"] = np.median(S[:, :, 0], axis=0), np.quantile(S[:, :, 0], 0.95, axis=0)
        s["p_numero_al_70"] = (1 + (S[:, :, 0] >= s["al_70_nel_passato"].to_numpy()).sum(0)) / (len(S) + 1)
        g.round(5).to_csv(out / "regole_giudizio.csv", index=False)
        s.round(5).to_csv(out / "divisione_giudizio.csv", index=False)
        print("mercati finti:", len(V))
        return
    d = dati.carica(x.dati)
    uff = K.ufficiali(d.index)
    if x.comando == "finti":
        f = out / f"finti_{x.da:05d}.npz"
        if f.exists():
            raise SystemExit(f"{f} esiste già")
        with ProcessPoolExecutor(4) as ex:
            z = list(ex.map(R.finto, [(d, uff, 10_000 + i, True) for i in range(x.da, x.da + x.quanti)]))
        np.savez(f, v=np.array([a for a, _ in z]), s=np.array([b for _, b in z]))
        print("fatto: finti", x.da, x.quanti)
        return
    if (out / f"meta_{x.comando}.json").exists():
        raise SystemExit("Risultati già presenti: usare una cartella nuova.")
    scrivi(out, x.comando, COMANDI[x.comando](d, uff), d)


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[1]))
    from forecast_integrity import block_legacy
    block_legacy("esegui.py")
    main()
