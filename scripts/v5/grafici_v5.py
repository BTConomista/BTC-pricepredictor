"""Grafici del Backtest V5 dai file pubblicati. Uso: python scripts/v5/grafici_v5.py"""

from __future__ import annotations

import itertools

import indicatori as I  # noqa: I001  (imposta i percorsi)
import grafici as G2  # stile e colori di V2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

R = I.BASE / "risultati"
BLU, ARANCIO, GRIGIO, INCHIOSTRO, GRIGLIA = G2.BLU, G2.ARANCIO, G2.GRIGIO, G2.INCHIOSTRO, G2.GRIGLIA
SENTIMENT = "Sentiment: Alternative.me, Crypto Fear & Greed Index. Posizioni: CFTC."
ORIZZONTI = (7, 30, 60, 90)
BREVE = {"zone di prezzo": "zone", "sentiment": "sentiment", "ciclo": "ciclo", "posizioni BTC": "posizioni"}
segno = lambda v: "0" if abs(v) < 0.5 else f"{v:+.0f}".replace("-", "−")  # noqa: E731


def insiemi(titolo: str, sotto: str):
    """I 15 sottoinsiemi dei quattro ingredienti, contro «sempre su»."""
    f = pd.read_csv(R / "famiglie.csv")
    f = f[f["arena"] == "dal 2021"].set_index(["h", "famiglie"])["punti"] * 100
    gruppi = [" + ".join(x) for n in (1, 2, 3, 4) for x in itertools.combinations(I.QUATTRO, n)]
    y, k = [], 0.0
    for g in gruppi:
        y.append(-k)
        k += 1
        if g in (gruppi[3], gruppi[9], gruppi[13]):
            k += 0.7                                                           # stacco tra uno, due, tre e quattro ingredienti
    fig, ax = plt.subplots(1, 4, figsize=(10, 7.4), sharey=True)
    for a, h in zip(ax, ORIZZONTI):
        v = np.array([f[(h, g)] for g in gruppi])
        a.axvline(0, color=GRIGIO, lw=1.2)
        a.barh(y, v, height=0.62, color=[BLU if x > 0 else ARANCIO for x in v])
        for b, x in zip(y, v):
            a.annotate(segno(x), (x, b), (4 if x >= 0 else -4, 0), textcoords="offset points", ha="left" if x >= 0 else "right", va="center", fontsize=8.5, color=INCHIOSTRO)
        a.set(xlim=(-33, 27), xticks=(-20, 0, 20), xlabel="Punti")
        a.set_title(f"{h} giorni", loc="left", fontsize=10.5, color=INCHIOSTRO)
        a.grid(axis="y", visible=False)
    ax[0].set_yticks(y, [" + ".join(BREVE[x] for x in g.split(" + ")) if g != gruppi[-1] else "tutti e quattro" for g in gruppi])
    G2.titolo(fig, titolo, sotto)
    fig.text(0.02, 0.032, SENTIMENT, fontsize=7.5, color=GRIGIO)
    fig.tight_layout(rect=(0, 0.05, 1, 0.92))
    fig.savefig(I.BASE / "insiemi.png", dpi=160)


def caso(titolo: str, sotto: str):
    """La migliore terna vera contro la migliore terna dei mercati finti, per orizzonte."""
    r = pd.read_csv(R / "riassunto.csv")
    r = r[r["gruppo"] == "terne"].set_index(["arena", "h"])
    fig, ax = plt.subplots(1, 2, figsize=(9, 4.8), sharey=True)
    for a, arena in zip(ax, ("dal 2021", "dal 2017")):
        z, x = r.loc[arena], np.arange(5)
        a.vlines(x, 100 * z["migliore_per_caso_mediana"], 100 * z["migliore_per_caso_95"], color=GRIGIO, lw=9, alpha=0.35, label="la più fortunata nei mercati finti (dalla metà dei casi a 5 su 100)")
        a.plot(x, 100 * z["migliore"], "o", color=BLU, ms=9, mec="white", mew=1.4, label="la migliore vera")
        for i, v in zip(x, 100 * z["migliore"]):
            a.annotate(segno(v), (i, v), (9, 0), textcoords="offset points", va="center", fontsize=9, color=INCHIOSTRO)
        a.set_xticks(x, z.index)
        a.set(xlabel="Orizzonte, giorni", ylim=(0, 22), yticks=range(0, 21, 5), xlim=(-0.5, 4.7))
        a.set_title(f"Valutate {arena}: {int(z['combinazioni'].iloc[0]):,} terne per orizzonte".replace(",", "."), loc="left", fontsize=10.5, color=INCHIOSTRO)
        a.grid(axis="x", visible=False)
    ax[0].set_ylabel("Punti sopra «sempre su»")
    fig.legend(*ax[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.90), ncol=2, frameon=False, fontsize=9)
    G2.titolo(fig, titolo, sotto)
    fig.texts[1].set_y(0.93)
    fig.tight_layout(rect=(0, 0.03, 1, 0.86))
    fig.savefig(I.BASE / "migliore_e_caso.png", dpi=160)


def mappa(titolo: str, sotto: str):
    """Ogni ingrediente insieme a ognuna delle altre famiglie."""
    f = pd.read_csv(R / "famiglie.csv")
    f = f[f["arena"] == "dal 2021"].set_index(["h", "famiglie"])["punti"] * 100
    scala = LinearSegmentedColormap.from_list("bg", [ARANCIO, "#f2f2f2", BLU])
    righe, col = list(I.QUATTRO), ["da solo", *I.ALTRE]
    fig, ax = plt.subplots(4, 1, figsize=(9, 9.2), sharex=True)
    for a, h in zip(ax, ORIZZONTI):
        M = np.array([[f[(h, r if c == "da solo" else f"{r} + {c}")] for c in col] for r in righe])
        a.imshow(M, cmap=scala, norm=TwoSlopeNorm(0, -20, 20), aspect="auto")
        for i, j in itertools.product(range(len(righe)), range(len(col))):
            a.text(j, i, segno(M[i, j]), ha="center", va="center", fontsize=9, color=INCHIOSTRO)
        a.set_yticks(range(4), [BREVE[r] for r in righe])
        a.set_xticks(range(len(col)), [c.replace("posizioni ", "posizioni\n").replace("liquidità ", "liquidità\n") for c in col], fontsize=8)
        a.set_title(f"{h} giorni", loc="left", fontsize=10.5, color=INCHIOSTRO)
        a.set_xticks(np.arange(-0.5, len(col)), minor=True)
        a.set_yticks(np.arange(-0.5, 4), minor=True)
        a.grid(visible=False)
        a.grid(which="minor", color="white", lw=2)
        a.tick_params(which="both", length=0)
        a.spines[:].set_visible(False)
        a.axvline(0.5, color=INCHIOSTRO, lw=1)
    G2.titolo(fig, titolo, sotto)
    fig.text(0.02, 0.032, SENTIMENT + " Dollaro, tassi, liquidità: Fed e Tesoro USA. Geopolitica: Caldara e Iacoviello, CC BY.", fontsize=7.5, color=GRIGIO)
    fig.tight_layout(rect=(0, 0.05, 1, 0.925))
    fig.savefig(I.BASE / "mappa.png", dpi=160)


def per_anno(titolo: str, sotto: str):
    """Regola pura del ciclo (V3) e ciclo + dollaro a 90 giorni: punti sopra «sempre su», anno per anno."""
    c, d = pd.read_csv(R / "dopo_regola_ciclo.csv"), pd.read_csv(R / "dopo_ciclo_dollaro.csv")
    c = c[(c["h"] == 90) & c["anni"].str.isdigit()].set_index("anni")
    d = d[(d["h"] == 90) & (d["anno"].astype(str) != "tutti")].set_index("anno")
    x = np.arange(len(c))
    fig, ax = plt.subplots(figsize=(9, 5))
    for dx, v, col, nome in ((-0.2, 100 * (c["regola"] - c["sempre_su"]).to_numpy(), BLU, "regola del ciclo, quella emessa ogni giorno"), (0.2, 100 * (d["ciclo + dollaro"] - d["sempre su"]).to_numpy(), ARANCIO, "ciclo + dollaro")):
        ax.bar(x + dx, v, width=0.36, color=col, label=nome)
        for a, b in zip(x + dx, v):
            ax.annotate(segno(b), (a, b), (0, 4 if b >= 0 else -4), textcoords="offset points", ha="center", va="bottom" if b >= 0 else "top", fontsize=9, color=INCHIOSTRO)
    ax.axhline(0, color=GRIGIO, lw=1.2)
    ax.set_xticks(x, c.index)
    ax.set(ylim=(-42, 70), ylabel="Punti sopra o sotto «sempre su»")
    ax.grid(axis="x", visible=False)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.91), ncol=2, frameon=False, fontsize=9)
    G2.titolo(fig, titolo, sotto)
    fig.texts[1].set_y(0.935)
    fig.texts[2].set_text(G2.FONTE.replace(" Elaborazione", " Dollaro: Fed. Elaborazione"))
    fig.tight_layout(rect=(0, 0.03, 1, 0.87))
    fig.savefig(I.BASE / "per_anno.png", dpi=160)


if __name__ == "__main__":
    insiemi("Tra i quattro ingredienti aiuta solo il ciclo, e solo da due mesi in su", "Direzioni giuste in più o in meno di «sempre su», previste ogni giorno dal 2021 al 2025")
    caso("Fino a un mese la migliore terna vale quanto una terna fortunata", "Punti in più di «sempre su» della migliore tra migliaia. A 2 e 3 mesi la vera è appena sopra la fascia del caso")
    mappa("Il compagno migliore del ciclo è il dollaro", "Direzioni giuste in più (blu) o in meno (arancio) di «sempre su», in punti percentuali. Ogni giorno dal 2021 al 2025")
    per_anno("Il ciclo batte «sempre su» grazie a due anni di ribasso, 2018 e 2022", "Direzioni giuste a 90 giorni in più o in meno di «sempre su», per anno di partenza. Il 2025 è parziale")
