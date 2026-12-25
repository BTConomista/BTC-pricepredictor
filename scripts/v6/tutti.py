"""Backtest V6: tutti gli indicatori in una tabella sola, senza doppioni. A ogni chiusura solo valori già noti."""

from __future__ import annotations

from pathlib import Path

import bersagli as B  # noqa: I001  (imposta i percorsi)
import fuori as U
import indicatori as I
import numpy as np
import pandas as pd
import tecnica as T

import cicli as CI
import esperimenti as X2

REPO = I.dati.REPO
# la risposta alle domande si dà per blocchi di famiglie
BLOCCHI = {
    "analisi tecnica": ("oscillatori", "medie e bande", "volatilità", "volumi", "cicli di TA-Lib", "statistica", "settimanale", "4 ore", "candele", "incroci", "figure", "armonici", "divergenze", "fibonacci",
                        "figure 4 ore", "armonici 4 ore", "divergenze 4 ore", "tendenza"),
    "zone di prezzo": ("livelli", "zone di prezzo"),
    "ciclo e modelli di prezzo": ("ciclo", "modelli di prezzo"),
    "sentiment e attenzione": ("sentiment e attenzione", "sentiment", "attenzione"),
    "politica e notizie": ("politica e notizie", "geopolitica"),
    "aspettative": ("aspettative", "volatilità attesa"),
    "posizioni long/short": ("posizioni COT", "derivati", "posizioni BTC", "posizioni Nasdaq", "posizioni S&P 500", "posizioni oro", "posizioni VIX"),
    "borse, oro, dollaro, tassi": ("azioni USA", "azioni mondo", "singole azioni", "oro e materie prime", "dollaro e cambi", "obbligazioni", "tassi", "dollaro", "legami con altri mercati"),
    "economia e liquidità": ("economia", "liquidità", "liquidità Fed"),
    "on-chain e altre cripto": ("on-chain", "altre cripto"),
    "stagione": ("stagione e calendario",),
    "controllo": ("controllo",)}
BLOCCO = {f: b for b, ff in BLOCCHI.items() for f in ff}
SPORCHE_V5 = ("sentiment", "on-chain", "geopolitica")                         # senza le versioni dell'epoca (vedi V5)
UGUALI, SIMILI = 0.95, 0.60                                                    # correlazione tra ranghi oltre la quale due indicatori dicono la stessa cosa (coppie), o quasi (terne)
QUOTA = 0.70                                                                   # parte della valutazione in cui un indicatore deve esserci


def candele(cartella: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Candele giornaliere e a 4 ore di Bitcoin fino alla fine del campione. Prezzi: Explore21 (Bitstamp). Volumi e 4 ore: Bitstamp."""
    raise I.dati.E.InputNotCleared("V6: volumi e 4h Bitstamp senza export ammesso fisicamente pre-cutoff")


def tabella(d: pd.DataFrame, quattro_ore: pd.DataFrame, cartella: Path | None, eventi: dict | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Valori e scheda (famiglia, blocco, se il dato è quello di allora). Gli indicatori di V5 vengono prima: tra due uguali resta il primo pulito."""
    parti = []
    if cartella is not None:
        v5 = I.tabella(d.drop(columns="volume"), I.grezzi(cartella))
        fam = {v: k for k, l in (I.QUATTRO | I.ALTRE).items() for v in l}
        v5 = v5[[c for c in fam if c in v5]]
        parti.append((v5, pd.DataFrame({"indicatore": list(v5), "famiglia": [fam[c] for c in v5], "file": "V5", "di_allora": [fam[c] not in SPORCHE_V5 for c in v5]})))
    parti.append(U.tabella(d["close"]))
    x, s = T.tabella(d, quattro_ore, eventi)
    parti.append((x, s.assign(file="candele di Bitcoin", di_allora=True)))
    X, S, visti = [], [], set()
    for x, s in parti:
        nuovi = {c: c if c not in visti else c + "_bis" for c in x}
        visti |= set(nuovi.values())
        X.append(x.rename(columns=nuovi))
        S.append(s.assign(indicatore=s["indicatore"].map(nuovi)))
    X, S = pd.concat(X, axis=1), pd.concat(S, ignore_index=True)
    S["blocco"] = S["famiglia"].map(BLOCCO)
    if S["blocco"].isna().any() or list(S["indicatore"]) != list(X):
        raise ValueError("Famiglia senza blocco o scheda disallineata")
    return X, S


def scelti(X: pd.DataFrame, S: pd.DataFrame, arena: str, soglia: float) -> list[str]:
    """Indicatori che in quell'arena ci sono per almeno il 70% del tempo, senza doppioni. Guarda solo gli indicatori, mai l'esito."""
    from forecast_integrity import training_only_selection
    da, _ = B.ARENE[arena]
    pulito = S.set_index("indicatore")["di_allora"]
    nomi = sorted(X.columns, key=lambda c: not pulito[c])
    return training_only_selection(X[nomi].loc[X.index >= pd.Timestamp(B.DA, tz="UTC")],
                                   pd.Timestamp(da, tz="UTC"), min_fraction=QUOTA, dedup=soglia)


def con_fase(X: pd.DataFrame, d: pd.DataFrame, h: int) -> pd.DataFrame:
    """Aggiunge la fase del ciclo di V3, che dipende dall'orizzonte."""
    return X.assign(fase=CI.analogo(np.log(d["close"].to_numpy()), d.index, h).astype(float))


def commit() -> str:
    return X2.commit()
