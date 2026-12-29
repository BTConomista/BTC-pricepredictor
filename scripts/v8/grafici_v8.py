"""Grafici del Backtest V8 dai file pubblicati. Uso: python scripts/v8/grafici_v8.py [--lavoro CARTELLA]

`--lavoro` serve solo al grafico del modello a ore, che parte dalle posizioni ora per ora (non pubblicate).
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import json
from pathlib import Path

import banco as B
import grafici as G2  # stile e colori di V2
import matplotlib.dates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

R = B.BASE / "risultati"
BLU, ARANCIO, GRIGIO, INCHIOSTRO = G2.BLU, G2.ARANCIO, G2.GRIGIO, G2.INCHIOSTRO
BIANCO = {"facecolor": "white", "edgecolor": "none", "pad": 0.8}               # le etichette restano leggibili sopra le linee


def numero(v: float, n: int = 1) -> str:
    v = round(float(v), n) + 0.0
    return f"{v:.{n}f}".replace(".", ",").replace("-", "−")


migliaia = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731


def _fine(fig, nome: str, t: str, s: str, fonte: str, alto: float) -> None:
    H = fig.get_figheight()
    fig.text(0.02, 1 - 0.08 / H, t, fontsize=13, fontweight="bold", va="top")
    fig.text(0.02, 1 - 0.36 / H, s, fontsize=9.5, color=GRIGIO, va="top")
    fig.text(0.02, 0.10 / H, fonte, fontsize=7.5, color=GRIGIO)
    fig.tight_layout(rect=(0, 0.26 / H, 1, alto))
    fig.savefig(B.BASE / nome, dpi=160)
    plt.close(fig)


def caso() -> None:
    """A ogni livello di punteggio: gruppi di metodi trovati davvero, e quanti ne escono in un mercato a segni casuali."""
    q, r = pd.read_csv(R / "quota_falsi.csv"), json.loads((R / "riassunto.json").read_text())
    q = q[(q["trovati"] > 0) | (q["attesi_per_caso"] >= 0.05)]
    su = lambda x: np.maximum(x, 0.05)  # noqa: E731
    fig, ax = plt.subplots(figsize=(9, 4.8))
    ax.fill_between(q["livello"], su(q["caso_5"]), su(q["caso_95"]), color=ARANCIO, alpha=0.18, lw=0, label="per caso, 9 volte su 10")
    ax.plot(q["livello"], su(q["attesi_per_caso"]), color=ARANCIO, lw=2, label="per caso, in media")
    v = q[q["trovati"] > 0]
    ax.plot(v["livello"], v["trovati"], color=BLU, lw=2, marker="o", ms=5, mec="white", mew=1, label="trovati davvero")
    ax.set(yscale="log", xlabel="Punteggio minimo del metodo (abilità al netto dei costi, in errori standard)", ylabel="Gruppi di metodi diversi tra loro")
    ax.yaxis.set_major_formatter(lambda y, _: migliaia(y) if y >= 1 else numero(y, 1))
    ax.xaxis.set_major_formatter(lambda x, _: numero(x, 1))
    ax.set_xticks(np.arange(2.5, q["livello"].max() + 0.01, 0.5))
    ax.set_ylim(0.05, None)
    k = q[q["livello"] == 3.0].iloc[0]
    meno = k["trovati"] < k["attesi_per_caso"]
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.875), ncol=3, frameon=False, fontsize=9)
    _fine(fig, "caso.png", "I metodi buoni trovati sono " + ("meno" if meno else "più") + " di quelli che uscirebbero per caso", f"{migliaia(r['metodi'])} metodi provati da gennaio 2024 al 7 dicembre 2025. Il caso è un mercato con i segni delle settimane tirati a sorte", "Prezzi: Bitstamp BTC/USD. Elaborazione propria.", 0.83)


def famosi() -> None:
    """Guadagno dei metodi più conosciuti contro chi compra e tiene."""
    x = pd.read_csv(R / "famosi.csv").sort_values("guadagno 2024-25").reset_index(drop=True)
    tenere = 100 * x["tenere 2024-25"].median()
    fig, ax = plt.subplots(figsize=(9, 0.235 * len(x) + 1.5))
    v = 100 * x["guadagno 2024-25"]
    ax.barh(x.index, v, height=0.72, color=BLU)
    ax.axvline(0, color=GRIGIO, lw=1)
    ax.axvline(tenere, color=ARANCIO, lw=2)
    ax.annotate(f"comprare e tenere: +{numero(tenere, 0)}%", (tenere, len(x) - 0.2), (-5, 0), textcoords="offset points", fontsize=9, color=INCHIOSTRO, va="bottom", ha="right")
    for i, a in enumerate(v):
        ax.annotate(("+" if a > 0 else "") + numero(a, 0), (a, i), (3 if a >= 0 else -3, 0), textcoords="offset points", ha="left" if a >= 0 else "right", va="center", fontsize=8, color=INCHIOSTRO, bbox=BIANCO, zorder=5)
    su = int((v > tenere).sum())
    ax.set_yticks(x.index, x["metodo"], fontsize=8.5)
    ax.set(ylim=(-0.7, len(x) + 0.9), xlabel="Guadagno da gennaio 2024 al 7 dicembre 2025, dopo i costi, %")
    ax.grid(axis="y", visible=False)
    ax.margins(x=0.10)
    _fine(fig, "famosi.png", f"Da gennaio 2024 solo {su} metodi famosi su {len(x)} hanno battuto chi compra e tiene", "Sempre «dentro o fuori»: comprati quando il metodo lo dice, altrimenti senza Bitcoin. Elenco deciso prima di vedere i risultati", "Prezzi: Bitstamp BTC/USD. Costi: 0,10% per ogni acquisto o vendita. Elaborazione propria.", 1 - 0.55 / fig.get_figheight())


def altri_anni() -> None:
    """I 50 gruppi migliori di un periodo, seguiti in un altro: punteggio medio prima e dopo."""
    g = pd.read_csv(R / "gioco_ripetuto.csv")
    g = g.drop_duplicates(["da", "a"])
    g = g[g["punteggio_dopo"].notna()].iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(9, 0.32 * len(g) + 1.7))
    ax.hlines(g.index, g["punteggio_dopo"], g["punteggio_prima"], color=GRIGIO, lw=1.5, alpha=0.6)
    ax.plot(g["punteggio_prima"], g.index, "o", color=ARANCIO, ms=9, mec="white", mew=1.4, label="nel periodo in cui sono stati scelti")
    ax.plot(g["punteggio_dopo"], g.index, "o", color=BLU, ms=9, mec="white", mew=1.4, label="nell'altro periodo")
    for i, a in enumerate(g["punteggio_dopo"]):
        ax.annotate(numero(a), (a, i), (-9, 0), textcoords="offset points", ha="right", va="center", fontsize=8.5, color=INCHIOSTRO, bbox=BIANCO, zorder=5)
    ax.axvline(0, color=GRIGIO, lw=1)
    ax.set_yticks(g.index, [f"scelti nel {a}, provati nel {b}" for a, b in zip(g["da"], g["a"])], fontsize=9)
    ax.set(xlabel="Punteggio medio dei 50 migliori (abilità al netto dei costi, in errori standard)", xlim=(g["punteggio_dopo"].min() - 0.55, g["punteggio_prima"].max() + 0.35))
    ax.grid(axis="y", visible=False)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 1 - 0.52 / fig.get_figheight()), ncol=2, frameon=False, fontsize=9)
    _fine(fig, "altri_anni.png", "I migliori di un periodo, negli altri anni, quasi si annullano", "I 50 metodi migliori di ogni periodo, uno per gruppo di sosia, seguiti nello stesso verso in un altro periodo", "Prezzi: Bitstamp BTC/USD. Elaborazione propria.", 1 - 0.85 / fig.get_figheight())


def otto_anni() -> None:
    """Quanti metodi diversi superano ogni punteggio su 8 anni, contro quanti per caso, a ogni livello di costo."""
    q = pd.read_csv(R / "otto_anni_quota_falsi.csv")
    fig, ax = plt.subplots(1, 4, figsize=(11, 4.3), sharey=True)
    su = lambda x: np.maximum(x, 0.05)  # noqa: E731
    for x, (k, nome) in zip(ax, {"0,10%": "costo 0,10%", "0,05%": "costo 0,05%", "0,02%": "costo 0,02%", "nessuno": "senza costi"}.items()):
        d = q[(q["costo"] == k) & ((q["trovati"] > 0) | (q["attesi_per_caso"] >= 0.05))]
        x.fill_between(d["livello"], 0.05, su(d["caso_95"]), color=ARANCIO, alpha=0.18, lw=0, label="per caso, 95 volte su 100")
        x.plot(d["livello"], su(d["attesi_per_caso"]), color=ARANCIO, lw=2, label="per caso, in media")
        v = d[d["trovati"] > 0]
        x.plot(v["livello"], v["trovati"], color=BLU, lw=2, marker="o", ms=5.5, mec="white", mew=1, label="trovati davvero")
        for l, n in zip(v["livello"], v["trovati"]):
            x.annotate(str(int(n)), (l, n), (4, 5), textcoords="offset points", fontsize=8, color=INCHIOSTRO)
        x.set_title(nome, loc="left", fontsize=10.5, color=INCHIOSTRO)
        x.set(yscale="log", ylim=(0.05, 900), xlim=(2.85, 6.35), xticks=[3, 4, 5, 6])
    ax[0].yaxis.set_major_formatter(lambda y, _: migliaia(y) if y >= 1 else numero(y, 1))
    ax[0].set_ylabel("Gruppi di metodi diversi tra loro")
    fig.supxlabel("Punteggio minimo del metodo su 8 anni (abilità al netto dei costi, in errori standard)", fontsize=10, color=GRIGIO, y=0.075)
    fig.legend(*ax[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.865), ncol=3, frameon=False, fontsize=9)
    _fine(fig, "otto_anni.png", "Con otto anni qualcosa di vero si vede, soprattutto prima dei costi", "Regole semplici dal 2018 al 7 dicembre 2025: quante superano ogni punteggio, e quante ne uscirebbero per caso", "Prezzi: Bitstamp BTC/USD. Elaborazione propria.", 0.80)


def modello(lavoro: Path) -> None:
    """100 $ nel modello a ore e 100 $ in Bitcoin, dal 2018 e dal 2024."""
    b = B.Banco(B.C.orario())
    P, r, t = np.load(lavoro / "media_vivo.npy").astype(float), b.r["1h"], b.t["1h"]
    cambi = np.abs(np.diff(P, prepend=0.0))
    serie = {"comprare e tenere": (r, ARANCIO, "-"), "modello, costi 0,05%": (P * r - 0.0005 * cambi, BLU, (0, (4, 1.6))), "modello, costi 0,10%": (P * r - 0.001 * cambi, BLU, "-")}
    fig, ax = plt.subplots(1, 2, figsize=(10.5, 4.9), width_ratios=(1.5, 1))
    for x, da, tacche in ((ax[0], 0, (25, 50, 100, 200, 500, 1000, 2000)), (ax[1], B.PRIMA * 168, (75, 100, 150, 200, 300))):
        fine = []
        for n, (g, c, stile) in serie.items():
            y = 100 * np.cumprod(1 + g[da:])
            x.plot(t[da:][::24], y[::24], color=c, ls=stile, lw=1.8 if c == BLU else 1.4, label=n)
            fine.append((y[-1], n))
        for v, _ in fine:
            x.annotate(f"{migliaia(v)} $", (t[-1], v), (5, 0), textcoords="offset points", va="center", fontsize=9, color=INCHIOSTRO)
        x.set(yscale="log")
        x.set_yticks(tacche, [migliaia(v) for v in tacche])
        x.minorticks_off()
        x.margins(x=0.02)
        x.xaxis.set_major_locator(matplotlib.dates.YearLocator() if da == 0 else matplotlib.dates.MonthLocator((1, 7)))
        x.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y" if da == 0 else "%m/%Y"))
        x.set_title("100 $ dal 2018" if da == 0 else "100 $ da gennaio 2024", loc="left", fontsize=10.5, color=INCHIOSTRO)
    fig.legend(*ax[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.875), ncol=3, frameon=False, fontsize=9)
    _fine(fig, "modello.png", "Il modello a ore cade molto meno di Bitcoin, ma dal 2024 rende meno di chi tiene", "Media di 56 varianti, investita in media per il 18%. Ogni previsione usa solo il passato, ma il metodo è stato scelto dopo aver visto questi anni", "Prezzi: Bitstamp BTC/USD. Costi per ogni acquisto o vendita. Fino al 7 dicembre 2025. Elaborazione propria.", 0.83)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--lavoro", type=Path)
    lavoro = a.parse_args().lavoro
    for f in (caso, famosi, altri_anni, otto_anni):
        f()
    if lavoro:
        modello(lavoro)
