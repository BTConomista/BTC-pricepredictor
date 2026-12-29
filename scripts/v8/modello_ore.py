"""Modello a ore V8, congelato: la media di 56 varianti dello stesso gradient boosting, otto orizzonti da 6 a 24 ore per sette soglie dal 2 all'8%.

    python scripts/v8/modello_ore.py --congela     # una volta sola: alberi stimati sulle candele fino al 07/12/2025
    python scripts/v8/modello_ore.py               # ogni giorno: posizione di adesso, giorni finiti nel registro, pagina da leggere

A ogni ora chiusa dice quanta parte del capitale tenere in Bitcoin, da 0 a 1; il resto fuori dal mercato. Legge solo candele Bitstamp. Niente si ristima, e il registro non si riscrive.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import json
from pathlib import Path

import apprendimento as A
import banco as B
import numpy as np
import ore_vive as OV
import pandas as pd
import previsione as V7

VERSIONE, CARTELLA = "v8.0", B.BASE / "prospettico"
ALBERI, SPEC, GIORNI, ULTIMA = (CARTELLA / f for f in ("alberi_v8.0.csv", "specifica_v8.0.json", "giorni_v8.0.csv", "ULTIMA.md"))
ORE_AVANTI, SOGLIE = (6, 8, 10, 12, 14, 16, 20, 24), (0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08)
COSTI = {"senza_costi": 0.0, "costi_0,05%": 0.0005, "costi_0,10%": 0.001}
INIZIO = pd.Timestamp("2026-12-30", tz="UTC")                                  # il primo giorno intero dopo il congelamento
ORA, GIORNO = pd.Timedelta(hours=1), pd.Timedelta(days=1)


def modello(seme: int = B.SEME):
    from sklearn.ensemble import HistGradientBoostingClassifier
    return HistGradientBoostingClassifier(max_iter=100, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=500, l2_regularization=10, random_state=seme)


def matrice(X: pd.DataFrame) -> np.ndarray:
    Z = X.fillna(0.0).to_numpy(np.float32)
    Z[:, [X.columns.get_loc("ora"), X.columns.get_loc("giorno")]] /= 24
    return Z


def nodi(m, h: int) -> pd.DataFrame:
    """Gli alberi di un modello, una riga per nodo, nel formato di V7."""
    righe = []
    for k, (a,) in enumerate(m._predictors):
        n = a.nodes
        f = n["is_leaf"].astype(bool)
        righe.append(pd.DataFrame({"ore": h, "albero": k, "variabile": np.where(f, -1, n["feature_idx"].astype(int)), "soglia": np.where(f, 0.0, n["num_threshold"]), "sinistra": np.where(f, 0, n["left"].astype(int)),
                                   "destra": np.where(f, 0, n["right"].astype(int)), "mancante_a_sinistra": n["missing_go_to_left"].astype(int), "valore": np.where(f, n["value"], 0.0)}))
    return pd.concat(righe, ignore_index=True)[OV.COLONNE]


def posizioni(ore: pd.DataFrame, k: dict) -> pd.Series:
    """Quota in Bitcoin decisa a ogni chiusura. Le prime ore, senza abbastanza storia, si buttano."""
    Z, tutte = matrice(OV.ingredienti(ore)), []
    for h in ORE_AVANTI:
        b = k["s"]["alberi"][str(h)]
        tutte += [np.maximum(x, 0) for x in A.letture(OV.probabilita(Z, k["alberi"], h, b["base"]) - b["su"], h, SOGLIE).values()]
    return pd.Series(np.mean(tutte, axis=0), ore.index).iloc[OV.SERVONO:]


def giorni(chiusure: pd.Series, P: pd.Series, da: pd.Timestamp) -> pd.DataFrame:
    """I giorni UTC finiti, da `da` in poi: la posizione decisa a ogni ora prende il rendimento dell'ora dopo."""
    x = pd.DataFrame({"p": P, "r": chiusure.shift(-1) / chiusure - 1, "c": P.diff().abs()}).dropna()
    x = x[x.index >= da]
    righe = []
    for g, d in x.groupby(x.index.floor("D")):
        if len(d) == 24:
            righe.append({"giorno": str(g.date()), "posizione_media": d["p"].mean(), "cambi": d["c"].sum()} | {n: np.prod(1 + d["p"] * d["r"] - f * d["c"]) - 1 for n, f in COSTI.items()} | {"comprare_e_tenere": np.prod(1 + d["r"]) - 1})
    return pd.DataFrame(righe, columns=["giorno", "posizione_media", "cambi", *COSTI, "comprare_e_tenere"]).round(6)


def registra(nuovi: pd.DataFrame, f: Path) -> pd.DataFrame:
    """Aggiunge solo giorni mai scritti."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    vecchi = pd.read_csv(f) if f.exists() else nuovi.iloc[:0]
    tutti = pd.concat([vecchi, nuovi[~nuovi["giorno"].isin(vecchi["giorno"])]], ignore_index=True) if len(vecchi) else nuovi
    if len(tutti) > len(vecchi):
        tutti.to_csv(f, index=False)
    return tutti


def pagina(adesso: pd.Timestamp, p: pd.Series, reg: pd.DataFrame, s: dict) -> str:
    pct = lambda v, n=0: f"{100 * v:+.{n}f}%".replace(".", ",").replace("-", "−")  # noqa: E731
    righe = ["# Modello a ore V8, dal vivo", "", f"Letto il {adesso:%d/%m/%Y alle %H:%M} UTC. Ultima ora chiusa: {p.index[-1]:%d/%m alle %H:%M}.", "", f"- **Quota in Bitcoin adesso: {100 * p.iloc[-1]:.0f}%.** Media delle ultime 24 ore: {100 * p.iloc[-24:].mean():.0f}%. In passato: {100 * s['quota_media_2018_25']:.0f}%.",
             "- Il modello non vende mai allo scoperto: quando non è convinto sta fuori."]
    if len(reg):
        tot = {c: float(np.prod(1 + reg[c]) - 1) for c in (*COSTI, "comprare_e_tenere")}
        righe += [f"- **Dal {reg['giorno'].iloc[0]} al {reg['giorno'].iloc[-1]}, {len(reg)} giorni:** {pct(tot['senza_costi'], 1)} senza costi, {pct(tot['costi_0,05%'], 1)} con lo 0,05%, {pct(tot['costi_0,10%'], 1)} con lo 0,10%. Comprare e tenere: {pct(tot['comprare_e_tenere'], 1)}."]
    else:
        righe += [f"- Il registro parte dal {INIZIO:%d/%m/%Y}: ancora nessun giorno finito."]
    return "\n".join([*righe, "", "Come è nato e quanto fidarsi: [`../README.md`](../README.md). È ricerca, non un consiglio di investimento.", ""])


def congela(cartella: Path = CARTELLA) -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    if (cartella / SPEC.name).exists():
        raise SystemExit("Già congelato: non si rifà")
    ore = B.C.orario()
    X = OV.ingredienti(ore).loc[A.INIZIO:]
    Z, c, alberi, basi = matrice(X), ore["close"].reindex(X.index).to_numpy(float), [], {}
    for h in ORE_AVANTI:
        y = (np.log(c[h:] / c[:-h]) > 0).astype(int)
        m = modello().fit(Z[:-h], y)
        alberi.append(nodi(m, h))
        basi[str(h)] = {"base": float(m._baseline_prediction.ravel()[0]), "su": float(y.mean())}
    cartella.mkdir(parents=True, exist_ok=True)
    pd.concat(alberi, ignore_index=True).to_csv(cartella / ALBERI.name, index=False)
    s = {"versione": VERSIONE, "congelato_utc": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), "candele": "Bitstamp BTC/USD, un'ora", "addestrato_dal": str(X.index[0]), "addestrato_al": str(X.index[-1]), "orizzonti_ore": ORE_AVANTI, "soglie": SOGLIE, "ingredienti": list(X.columns),
         "quota_media_2018_25": 0.182, "alberi": basi, "sha256_alberi": V7.impronta(cartella / ALBERI.name)}
    (cartella / SPEC.name).write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def carica(cartella: Path = CARTELLA) -> dict:
    s = json.loads((cartella / SPEC.name).read_text(encoding="utf-8"))
    if V7.impronta(cartella / ALBERI.name) != s["sha256_alberi"]:
        raise ValueError("Gli alberi congelati sono cambiati")
    return {"s": s, "alberi": pd.read_csv(cartella / ALBERI.name)}


def main() -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    k, adesso = carica(), pd.Timestamp.now(tz="UTC")
    ore = V7.scarica(adesso)
    chiuse = ore[ore.index <= adesso]
    P = posizioni(chiuse, k)
    reg = registra(giorni(chiuse["close"], P, INIZIO), GIORNI)
    ULTIMA.write_text(pagina(adesso, P, reg, k["s"]), encoding="utf-8")
    print(ULTIMA.read_text(encoding="utf-8"))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--congela", action="store_true")
    congela() if a.parse_args().congela else main()
