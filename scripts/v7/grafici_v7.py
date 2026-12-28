"""Grafici del Backtest V7 dai file pubblicati. Uso: python scripts/v7/grafici_v7.py [--previsione prospettico/previsioni/AAAA-MM-GG.json]"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import comune as C
import grafici as G2  # stile e colori di V2
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

R = C.BASE / "risultati"
BLU, ARANCIO, GRIGIO, INCHIOSTRO = G2.BLU, G2.ARANCIO, G2.GRIGIO, G2.INCHIOSTRO
numero = lambda v, n=1: f"{v:.{n}f}".replace(".", ",").replace("-", "−")  # noqa: E731
dollari = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731


def _fine(fig, nome: str, t: str, s: str, fonte: str, alto: float = 0.88) -> None:
    H = fig.get_figheight()
    fig.text(0.02, 1 - 0.08 / H, t, fontsize=13, fontweight="bold", va="top")
    fig.text(0.02, 1 - 0.36 / H, s, fontsize=9.5, color=GRIGIO, va="top")
    fig.text(0.02, 0.012, fonte, fontsize=7.5, color=GRIGIO)
    fig.tight_layout(rect=(0, 0.035, 1, alto))
    fig.savefig(C.BASE / nome, dpi=160)
    plt.close(fig)


def ore() -> None:
    """Quote di previsioni giuste del modello orario che va dal vivo, anno per anno, contro chi dice sempre «su»."""
    x = pd.read_csv(R / "controllo_alberi.csv")
    x = x[(x["modello"] == "dal vivo") & (x["borsa"] == "Bitstamp") & (x["ritardo_ore"] == 0) & (x["anno"] != "tutti")]
    fig, ax = plt.subplots(1, 2, figsize=(9, 4.4), sharey=True)
    for a, h in zip(ax, (1, 4)):
        z = x[x["ore"] == h]
        t = z["anno"].astype(int)
        for k, nome, col in (("azzeccate", "modello", BLU), ("sempre_su", "chi dice sempre «su»", ARANCIO)):
            a.plot(t, 100 * z[k], "-o", color=col, lw=2, ms=8, mec="white", mew=1.4, label=nome)
        v = 100 * z["azzeccate"].to_numpy()
        for j, i in enumerate(t):
            valle = (j == 0 or v[j - 1] > v[j]) and (j == len(v) - 1 or v[j + 1] > v[j])      # nei punti bassi l'etichetta va sotto, fuori dalla linea
            a.annotate(numero(v[j]), (i, v[j]), (0, -17 if valle else 9), textcoords="offset points", ha="center", fontsize=8.5, color=INCHIOSTRO)
        a.set_title("Più alto o più basso tra 1 ora" if h == 1 else "Più alto o più basso tra 4 ore", loc="left", fontsize=10.5, color=INCHIOSTRO)
        a.set(ylim=(48, 58.5), xticks=range(2018, 2026), yticks=(48, 50, 52, 54, 56, 58))
        a.grid(axis="x", visible=False)
    ax[0].set_ylabel("Previsioni giuste, %")
    fig.legend(*ax[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.88), ncol=2, frameon=False, fontsize=9)
    _fine(fig, "ore.png", "Nelle prossime ore un vantaggio c'è, piccolo e in calo", "Ogni anno previsto da un modello che conosceva solo gli anni precedenti, circa 70.000 ore in tutto", "Prezzi: Bitstamp BTC/USD, candele orarie. Elaborazione propria.", 0.81)


def secolo() -> None:
    """Borsa USA nei 365 giorni dopo ogni elezione di metà mandato, contro la media degli altri tre anni."""
    x = pd.read_csv(R / "secolo_cicli.csv")
    e = pd.read_csv(R / "secolo_elezioni.csv").iloc[0]
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.bar(x["anno"], 100 * x["dopo"], width=2.6, color=BLU, label=f"dopo le elezioni di metà mandato (media +{numero(100 * e['dopo_medio'])}%)")
    ax.axhline(0, color=GRIGIO, lw=1)
    ax.axhline(100 * e["altri_anni_medio"], color=ARANCIO, lw=2, label=f"media degli altri tre anni (+{numero(100 * e['altri_anni_medio'])}%)")
    for a, v in zip(x["anno"], 100 * x["dopo"]):
        ax.annotate(numero(v, 0), (a, v), (0, 3 if v >= 0 else -11), textcoords="offset points", ha="center", fontsize=8, color=INCHIOSTRO)
    ax.set(xticks=x["anno"][::2], ylabel="Rendimento, %")
    ax.grid(axis="x", visible=False)
    su = int((x["dopo"] > 0).sum())
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.885), ncol=2, frameon=False, fontsize=9)
    _fine(fig, "secolo.png", f"Dopo le elezioni di metà mandato la borsa USA è salita {su} volte su {len(x)}", "Rendimento nei 365 giorni dopo ogni elezione, dividendi compresi. L'ultima elezione è del 3 novembre 2026",
          "Fonte: Kenneth R. French Data Library (mercato USA). Elaborazione propria.", 0.83)


def fibonacci() -> None:
    """Quanto spesso il prezzo si gira a un rapporto di Fibonacci, rispetto agli altri rapporti."""
    x = pd.read_csv(R / "fibonacci.csv")
    x = x[x["rapporto"] != "tutti insieme"]
    righe = [("ritracciamento", r) for r in ("0.236", "0.382", "0.5", "0.618", "0.786")] + [("estensione", r) for r in ("1.0", "1.272", "1.618", "2.618")]
    y = {k: -i - (0.7 if k[0] == "estensione" else 0) for i, k in enumerate(righe)}
    fig, ax = plt.subplots(figsize=(8, 5))
    for dove, nome, col, dy in (("Bitcoin, candele orarie", "Bitcoin, candele orarie", BLU, 0.13), ("tutti i mercati, giornaliere", "126 mercati, candele giornaliere", ARANCIO, -0.13)):
        z = x[x["dove"] == dove]
        ax.plot(z["eccesso"], [y[k] + dy for k in zip(z["tipo"], z["rapporto"])], "o", color=col, ms=9, mec="white", mew=1.4, label=nome)
    ax.axvline(1, color=GRIGIO, lw=1.2)
    ax.set_yticks(list(y.values()), [f"{t} {r.replace('.', ',')}" for t, r in righe])
    ax.set(xlim=(0.45, 1.55), xlabel="Inversioni a quel rapporto, contro i rapporti vicini (1 = come un rapporto qualunque)")
    ax.xaxis.set_major_formatter(lambda v, _: numero(v))
    ax.grid(axis="y", visible=False)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.895), ncol=2, frameon=False, fontsize=9)
    _fine(fig, "fibonacci.png", "Fibonacci: il prezzo non si gira lì più che altrove", "Inversioni di prezzo confermate, tre ampiezze. Nessun rapporto supera il confronto con il caso", "Prezzi: Bitstamp e Yahoo Finance (solo per il calcolo). Elaborazione propria.", 0.85)


def previsione(file: Path) -> None:
    """Fasce di V3 e probabilità di toccare i livelli entro 90 giorni, dalla previsione pubblicata."""
    import previsione as F
    f = json.loads(file.read_text())
    p0, s = f["prezzo_usd"], json.loads(F.SPEC_V3.read_text())
    e = np.log(f["fasce_usd"]["7"]["70%"][1] / p0) / (s["quantili"]["7"]["chiusura"][F.V3.LIVELLI.index(0.85)] * np.sqrt(7))      # la volatilità usata nella previsione
    g = [0, *F.V3.ORIZZONTI]
    q = {z: [p0, *(p0 * np.exp(s["quantili"][str(h)]["chiusura"][F.V3.LIVELLI.index(z)] * e * np.sqrt(h)) for h in F.V3.ORIZZONTI)] for z in (0.10, 0.15, 0.85, 0.90)}
    t0 = pd.Timestamp(f["vale_da_utc"]).tz_localize(None)
    t = [t0 + pd.Timedelta(days=h) for h in g]
    fig, ax = plt.subplots(figsize=(9, 5.6))
    ax.fill_between(t, q[0.10], q[0.90], color=BLU, alpha=0.16, lw=0, label="8 volte su 10")
    ax.fill_between(t, q[0.15], q[0.85], color=BLU, alpha=0.32, lw=0, label="7 volte su 10")
    ax.plot(t[0], p0, "o", color=INCHIOSTRO, ms=8, mec="white", mew=1.4)
    ax.annotate(f"{dollari(p0)} $", (t[0], p0), (9, -9), textcoords="offset points", fontsize=9.5, fontweight="bold", color=INCHIOSTRO, path_effects=[pe.withStroke(linewidth=3, foreground="white")])
    for v in map(int, f["tocchi"]["30"]):
        ax.axhline(v, color=GRIGIO, lw=0.9, ls=(0, (4, 3)))
        T = f["tocchi"]
        ax.annotate(f"{dollari(v)} $: toccato entro 30 giorni {100 * T['30'][str(v)]['p']:.0f}%, entro 90 {100 * T['90'][str(v)]['p']:.0f}%", (1.01, v), xycoords=("axes fraction", "data"), va="center", fontsize=9, color=INCHIOSTRO, annotation_clip=False)
    ax.set_yscale("log")
    ax.set(xlim=(t[0] - pd.Timedelta(days=1), t[-1]), ylim=(min(q[0.10]) * 0.97, max(q[0.90]) * 1.03), ylabel="Dollari per bitcoin, scala logaritmica")
    ax.set_yticks([30000, 40000, 50000, 60000, 70000, 80000, 100000], [f"{x}.000" for x in (30, 40, 50, 60, 70, 80, 100)])
    ax.minorticks_off()
    ax.set_xticks([t[g.index(h)] for h in (0, 14, 30, 60, 90)], [f"{t[g.index(h)]:%d/%m}\n{'oggi' if h == 0 else f'{h} giorni'}" for h in (0, 14, 30, 60, 90)])
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.91), ncol=2, frameon=False, fontsize=9)
    _fine(fig, f"previsione_{file.stem}.png", "Dove può stare il prezzo nei prossimi 90 giorni", f"Previsione v7.0 emessa il {pd.Timestamp(f['emessa_utc']):%d/%m/%Y alle %H:%M} UTC. Le fasce non dicono la direzione", "Prezzo: Bitstamp BTC/USD. Fasce v3.0; tocchi: media tra v4.0 e simulatore. Ricerca, non un consiglio di investimento.", 0.85)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--previsione", type=Path)
    x = a.parse_args()
    if x.previsione:
        previsione(x.previsione)
    else:
        ore()
        secolo()
        fibonacci()
