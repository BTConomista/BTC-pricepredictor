"""Grafici del Backtest V4 dai file pubblicati. Uso: python scripts/v4/grafici_v4.py [--zone]   (--zone scarica le ultime barre pubbliche)"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone

import tocchi as T  # noqa: I001  (imposta i percorsi)
import grafici as G2  # stile e colori di V2
import matplotlib.dates as md
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE, R, GIORNO = T.BASE, T.BASE / "risultati", "2026-12-24"
BLU, ARANCIO, GRIGIO, INCHIOSTRO = G2.BLU, G2.ARANCIO, G2.GRIGIO, G2.INCHIOSTRO
k = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731


def domanda():
    f = {r["horizon_days"]: r["forecast"]["45000"] for r in map(json.loads, (BASE / "prospettico" / "previsioni" / f"{GIORNO}.jsonl").read_text().splitlines())}
    c, h = pd.read_csv(R / "crolli.csv"), list(f)
    x = np.arange(len(h))
    fig, ax = plt.subplots(figsize=(7.2, 5.2))
    ax.vlines(x, [100 * f[i]["min"] for i in h], [100 * f[i]["max"] for i in h], color=BLU, lw=7, alpha=0.22, label="dal metodo più basso al più alto (cinque)")
    ax.plot(x, [100 * f[i]["p"] for i in h], "o", color=BLU, ms=9, mec="white", mew=1.4, label="stima ufficiale")
    q = [i for i in h if f"tocca_{i}" in c]
    ax.plot([h.index(i) + 0.22 for i in q], [100 * c[f"tocca_{i}"].mean() for i in q], "D", color=ARANCIO, ms=7, mec="white", mew=1.2, label="com'è andata dopo 27 crolli dal 2011, alla stessa distanza")
    for a, i in zip(x, h):
        ax.annotate(f"{100 * f[i]['p']:.0f}%", (a, 100 * f[i]["p"]), (-9, 0), textcoords="offset points", ha="right", va="center", fontsize=10, fontweight="bold", color=INCHIOSTRO)
    ax.set_xticks(x, ["1 giorno", *[f"{i} giorni" for i in h[1:]]])
    ax.set(ylim=(0, 100), xlim=(-0.6, len(h) - 0.5), ylabel="Probabilità, %")
    ax.grid(axis="x", visible=False)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.92), ncol=1, frameon=False, fontsize=9)
    G2.titolo(fig, "Quanto è probabile che BTC tocchi di nuovo 45.000 $", "Dalla chiusura del 24/12/2026 (49.187 $). Basta un tocco di un istante entro il numero di giorni indicato")
    fig.tight_layout(rect=(0, 0.03, 1, 0.80))
    fig.savefig(BASE / "tocco_45000.png", dpi=160)


def calibrazione():
    c, t = pd.read_csv(R / "tocchi_calibrazione.csv").set_index(["h", "metodo"]), T.ufficiale(pd.read_csv(R / "tocchi.csv"))
    fig, ax = plt.subplots(1, 3, figsize=(9, 4.2), sharey=True)
    for a, h in zip(ax, (7, 30, 90)):
        r = c.loc[(h, t[h])]
        a.plot([0, 100], [0, 100], color=GRIGIO, lw=1)
        for col, m, lato, nome in ((BLU, "o", "-", "livelli sotto il prezzo"), (ARANCIO, "D", "+", "livelli sopra il prezzo")):
            z = [f"{lato}{i}%" for i in (2, 5, 10, 15, 20, 30)]
            a.plot([100 * r[f"p_{i}"] for i in z], [100 * r[f"vero_{i}"] for i in z], m, color=col, ms=8, mec="white", mew=1.3, label=nome)
        a.set(xlim=(0, 100), ylim=(0, 100), aspect="equal", xlabel="Probabilità dichiarata, %")
        a.set_title(f"{h} giorni", loc="left", fontsize=10.5, color=INCHIOSTRO)
    ax[0].set_ylabel("Quante volte è successo, %")
    fig.legend(*ax[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.89), ncol=2, frameon=False, fontsize=9)
    G2.titolo(fig, "Le probabilità dichiarate assomigliano a quelle vere", "Sulla linea grigia dichiarato e successo coincidono. Livelli a 2, 5, 10, 15, 20 e 30% dal prezzo, ogni giorno dal 2017 al 2025")
    fig.texts[1].set_y(0.925)   # figura bassa: il sottotitolo scende per non toccare il titolo
    fig.tight_layout(rect=(0, 0.03, 1, 0.86))
    fig.savefig(BASE / "calibrazione.png", dpi=160)


def ingredienti():
    m = pd.read_csv(R / "quattro_modelli.csv")
    m = m[m["misura"] == "rialzo"].set_index(["h", "famiglie"])
    righe = {"tutte": "tutti e quattro insieme", "zone": "zone di prezzo", "sentiment": "sentiment", "posizioni": "posizioni (COT)", "ciclo": "ciclo"}
    fig, ax = plt.subplots(1, 3, figsize=(9, 5.4), sharey=True)
    y = np.arange(len(righe))[::-1]
    for a, h in zip(ax, (7, 30, 90)):
        r = m.loc[h].loc[list(righe)]
        base = 100 * r["azzeccate_benchmark"].iloc[0]
        a.axvline(base, color=GRIGIO, lw=1.2, label="dire sempre «su»")
        a.hlines(y, base, 100 * r["azzeccate"], color=G2.GRIGLIA, lw=3)
        a.plot(100 * r["azzeccate"], y, "o", color=BLU, ms=9, mec="white", mew=1.4, label="modello con quel solo ingrediente")
        for b, v in zip(y, 100 * r["azzeccate"]):
            a.annotate(f"{v:.0f}%", (v, b), (9 if v > base else -9, 0), textcoords="offset points", ha="left" if v > base else "right", va="center", fontsize=9, color=INCHIOSTRO)
        a.set(xlim=(30, 80), ylim=(-0.6, 4.7), xlabel="Direzioni giuste, %")
        a.set_title(f"{h} giorni", loc="left", fontsize=10.5, color=INCHIOSTRO)
        a.grid(axis="y", visible=False)
    ax[0].set_yticks(y, righe.values())
    fig.legend(*ax[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.92), ncol=2, frameon=False, fontsize=9)
    G2.titolo(fig, "Dei quattro ingredienti, solo il ciclo a 3 mesi fa meglio di «sempre su»", "Direzione prevista ogni giorno dal 2021 al 2025. Anche il ciclo non supera la correzione per il numero di prove")
    fig.text(0.02, 0.034, "Sentiment: Alternative.me, Crypto Fear & Greed Index. COT: CFTC.", fontsize=7.5, color=GRIGIO)
    fig.tight_layout(rect=(0, 0.06, 1, 0.87))
    fig.savefig(BASE / "ingredienti.png", dpi=160)


def zone():
    import prospettico as P
    d, _, _ = P.recenti(datetime.now(timezone.utc), os.environ.get("EXPLORE21_KEY"))
    g = d[d.index <= pd.Timestamp(GIORNO, tz="UTC") + pd.Timedelta(days=1)].copy()
    g.index = g.index - pd.Timedelta(days=1)
    b = np.arange(38_000, 70_000, 1000)
    giorni = np.array([((g["low"] < x + 1000) & (g["high"] > x)).sum() for x in b])
    fig, (ax, h) = plt.subplots(1, 2, figsize=(9, 5.6), sharey=True, width_ratios=(4, 1))
    v = g.loc["2026-10-08":]
    ax.vlines(v.index, v["low"], v["high"], color=GRIGIO, lw=1, alpha=0.6)
    ax.plot(v.index, v["close"], color=INCHIOSTRO, lw=1.8)
    fine = v.index[-1] + pd.Timedelta(days=1)
    for lo, hi, col, testo, y in ((61_400, 65_600, ARANCIO, "61.400-65.600: massimi di giugno-dicembre", 65_900), (55_000, 58_100, ARANCIO, "55.000-58.100: vecchi minimi, rotti il 3 dicembre", 58_350), (50_800, 51_400, ARANCIO, "51.086: massimo del 9 dicembre", 51_650),
                                  (43_000, 48_000, BLU, "43.000-48.000: 19 chiusure su 21 dal 4 dicembre", 48_250), (42_150, 42_750, BLU, "42.456: minimo del 16 dicembre", None), (40_480, 41_080, BLU, "40.782: minimo del 5 dicembre", None)):
        ax.axhspan(lo, hi, color=col, alpha=0.18, lw=0)
        ax.annotate(testo, (v.index[0], y or (lo + hi) / 2), (4, 0), textcoords="offset points", va="bottom" if y else "center", fontsize=8.5, color=INCHIOSTRO)
    ax.axhline(45_000, color=INCHIOSTRO, lw=1, ls=(0, (4, 3)))
    ax.annotate("45.000", (v.index[0], 45_000), (4, 3), textcoords="offset points", fontsize=8.5, fontweight="bold")
    ax.plot(v.index[-1], v["close"].iloc[-1], "o", color=INCHIOSTRO, ms=7, mec="white", mew=1.3)
    ax.annotate(k(v["close"].iloc[-1]), (v.index[-1], v["close"].iloc[-1]), (-7, 7), textcoords="offset points", ha="right", fontsize=9, fontweight="bold")
    ax.set(ylim=(39_000, 68_000), xlim=(v.index[0], fine))
    ax.xaxis.set_major_locator(md.DayLocator((1, 15)))
    ax.xaxis.set_major_formatter(md.DateFormatter("%d/%m"))
    ax.yaxis.set_major_formatter(lambda x, _: k(x))
    ax.grid(axis="x", visible=False)
    h.barh(b + 500, giorni, height=820, color=GRIGIO, alpha=0.55)
    h.set_title("Giorni in cui è\npassato di lì", loc="left", fontsize=9, color=GRIGIO)
    h.grid(axis="y", visible=False)
    G2.titolo(fig, "45.000 $ sta in mezzo alla zona in cui il prezzo è rimasto da inizio dicembre", "Arancio: ostacoli sopra il prezzo. Blu: zone di appoggio sotto. A destra gli ultimi 230 giorni")
    fig.tight_layout(rect=(0, 0.03, 1, 0.90))
    fig.savefig(BASE / f"zone_{GIORNO}.png", dpi=160)
    return g, dict(zip(b.tolist(), giorni.tolist()))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--zone", action="store_true")
    if a.parse_args().zone:
        zone()
    else:
        domanda(), calibrazione(), ingredienti()
