"""Backtest V9: due modi in più di ragionare sul budget, aggiunti dopo il protocollo.

Accumulo: 100 euro il primo di ogni mese. Quanti metterne subito in Bitcoin e quanti tenerne da parte lo dicono le stesse regole su mercato, ciclo, modelli, notizie e sentiment di contesto.py; quello che si è comprato non si vende più. Così ogni regola spende gli stessi soldi e si confronta con il versamento fisso.
Leva: usare più del 100% del capitale quando il metodo è convinto, con gli interessi sulla parte presa in prestito.

    python scripts/v9/altre_idee.py --v8 CARTELLA --lavoro CARTELLA
"""

from __future__ import annotations

import argparse
from pathlib import Path

import contesto as X
import giorni as G
import numpy as np
import pandas as pd
import tutti_i_budget as E

B, G1 = G.B, pd.Timedelta(days=1)
INIZI = {"2018": "2018-01-01", "2023": "2023-01-01", "2024": "2024-01-01", "dopo l'elezione di Trump": "2024-12-01", "con Trump in carica": "2025-02-01"}
FINESTRA = 36                                                                  # mesi: quanto dura ogni accumulo nella prova su partenze diverse
LEVE, PRESTITO = (1, 1.5, 2, 3, 5), 0.10                                       # quante volte la posizione del metodo; interesse annuo sulla parte presa in prestito


def prezzi(b: B.Banco, prima: int = 400) -> pd.Series:
    """Prezzo alle 00:00 UTC, dal 2017 per le medie."""
    return b.ore["close"].reindex(pd.date_range(B.DA - prima * G1, B.FINE, freq="D")).ffill()


def regole(b: B.Banco, lavoro: Path) -> dict[str, np.ndarray]:
    """Nome -> quota del denaro disponibile da mettere in Bitcoin, ogni giorno alle 00:00."""
    nomi, su, _, _ = X.carica(lavoro)
    o = {"accumulo: sempre tutto subito (versamento fisso)": np.ones(G.T)}
    S = prezzi(b)
    v = lambda x: np.asarray(x, float)[400:400 + G.T]  # noqa: E731
    giu, media = v(1 - S / S.rolling(365).max()), v(S < S.rolling(200).mean())
    for q in (0.10, 0.20, 0.30, 0.50):
        o[f"accumulo: aspetta un calo del {q:.0%} dal massimo di un anno"] = giu >= q
    o["accumulo: metà subito, tutto dopo un calo del 20%"] = np.where(giu >= 0.20, 1, 0.5)
    o["accumulo: metà subito, tutto sotto la media a 200 giorni"] = np.where(media > 0, 1, 0.5)
    o["accumulo: metà subito, il resto resta da parte"] = np.full(G.T, 0.5)
    return o | {n: su[:, i].astype(float) for i, n in enumerate(nomi)}


def accumula(quote: np.ndarray, prezzo: np.ndarray, fine: float, cassa: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """quote: mesi x regole (quota del denaro disponibile da investire); prezzo: mesi. Rende quanto vale tutto alla fine per ogni euro versato, e la quota media rimasta ferma."""
    n, k = quote.shape
    soldi, btc, ferma = np.zeros(k), np.zeros(k), np.zeros(k)
    for m in range(n):
        soldi = soldi * (1 if cassa is None or m == 0 else cassa[m - 1]) + 1
        x = quote[m] * soldi
        btc, soldi = btc + x * (1 - E.COSTO) / prezzo[m], soldi - x
        ferma += soldi / (soldi + btc * prezzo[m]) / n
    return (soldi * (1 if cassa is None else cassa[n - 1]) + btc * fine) / n, ferma


def accumulo(b: B.Banco, lavoro: Path) -> pd.DataFrame:
    """Guadagno sui soldi versati, per ogni regola e partenza; quante volte batte il versamento fisso partendo in ogni mese dal 2018 al 2022; quante volte ci riesce la stessa regola con le date spostate."""
    R, giorni = regole(b, lavoro), pd.date_range(B.DA, B.FINE, freq="D")
    Q, p = np.column_stack(list(R.values())), prezzi(b).to_numpy(float)[400:]
    mesi = np.flatnonzero(giorni[:-1].day == 1)
    rende = np.cumprod(np.r_[1, np.repeat((1 + E.cassa()) ** (1 / 7), 7)])
    o = pd.DataFrame({"gruppo": [n.split(": ", 1)[0] for n in R], "regola": [n.split(": ", 1)[1] for n in R]})
    giri = np.arange(7, G.T, 7)
    for nome, da in INIZI.items():
        m = mesi[giorni[mesi] >= pd.Timestamp(da, tz="UTC")]
        titoli = np.r_[rende[m[1:]], rende[-1]] / rende[m]
        o[f"guadagno dal {nome}" if nome[0] == "2" else f"guadagno {nome}"], ferma = accumula(Q[m], p[m], p[-1])
        o.iloc[:, -1] -= 1
        o[f"con titoli di Stato {nome}"] = accumula(Q[m], p[m], p[-1], titoli)[0] - 1
        if nome in ("2018", "2023"):
            o[f"fermo in media {nome}"] = ferma
            finti = np.stack([accumula(Q[(m - g) % G.T], p[m], p[-1])[0] for g in giri])
            vero = o[f"guadagno dal {nome}"].to_numpy() + 1
            z = lambda a: (a - finti.mean(0)) / np.maximum(finti.std(0), 1e-9)  # noqa: E731, B023
            mossa = finti.std(0) > 1e-6
            o[f"p date spostate {nome}"] = np.where(mossa, (1 + (finti >= vero).sum(0)) / (len(giri) + 1), 1)
            o[f"p date spostate, tutte le regole {nome}"] = np.where(mossa, (1 + (np.where(mossa, z(finti), -9).max(1)[:, None] >= z(vero)).sum(0)) / (len(giri) + 1), 1)
    partenze = [i for i in range(len(mesi)) if i + FINESTRA < len(mesi) and giorni[mesi[i]].year <= 2022]
    v = np.stack([accumula(Q[mesi[i:i + FINESTRA]], p[mesi[i:i + FINESTRA]], p[mesi[i + FINESTRA]])[0] for i in partenze])
    o[f"batte il fisso, {len(partenze)} partenze da {FINESTRA} mesi"] = (v > v[:, :1] * (1 + 1e-9)).mean(0)
    o["in positivo in quelle partenze"] = (v > 1).mean(0)
    o["rispetto al fisso, in media"] = (v / v[:, :1]).mean(0) - 1
    return o


def leva(b: B.Banco, v8: Path) -> pd.DataFrame:
    """Il modello a ore di V8, e chi tiene, con la posizione moltiplicata. Ora per ora: guadagno, costi dello 0,10% su ogni cambio (compreso quello per riportare la quota al suo posto), interessi sulla parte sopra il 100%."""
    r, h = b.r["1h"].astype(float), len(b.r["1h"])
    i = b.ore.index.get_loc(b.t["1h"][0]) + 1
    basso = (b.ore["low"].to_numpy(float)[i:i + h] / b.ore["close"].to_numpy(float)[i - 1:i - 1 + h]) - 1
    righe = []
    for chi, q in (("modello a ore", np.load(v8 / "media_vivo.npy").astype(float)), ("tenere Bitcoin", np.ones(h))):
        for k in LEVE:
            x = k * q
            if chi == "tenere Bitcoin":                                         # la quota si rimette a posto una volta al giorno
                x = np.empty(h)
                for a in range(24):
                    cresce = np.cumprod(1 + r.reshape(-1, 24), axis=1)[:, a - 1] if a else np.ones(h // 24)
                    x[a::24] = k * cresce / (1 + k * (cresce - 1))
            n = 1 + x * r - PRESTITO / 8766 * np.maximum(0, x - 1)
            dopo = np.r_[0, (x * (1 + r) / n)[:-1]]                             # la quota a cui si è arrivati, prima di ribilanciare
            n = n - E.COSTO * np.abs(x - dopo)
            y = {"metodo": chi, "leva": k, "in media": x.mean(), "ore oltre il 100%": (x > 1).mean(), "ora peggiore": (x * basso).min()}
            for p in E.PERIODI:
                z = E.settimane(p)
                w = np.cumprod(np.maximum(n[z.start * 168:z.stop * 168], 1e-9))
                y |= {f"guadagno {p}": w[-1] - 1, f"caduta {p}": (w / np.maximum(1, np.maximum.accumulate(w)) - 1).min()}
            righe.append(y)
    return pd.DataFrame(righe)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--risultati", type=Path, default=G.BASE / "risultati")
    x = a.parse_args()
    x.risultati.mkdir(parents=True, exist_ok=True)
    banco = B.Banco(B.C.orario())
    for nome, d in (("accumulo", accumulo(banco, x.lavoro)), ("leva", leva(banco, x.v8))):
        d.to_csv(x.risultati / f"{nome}.csv", index=False, float_format="%.5g")
        print(nome, d.shape, flush=True)
