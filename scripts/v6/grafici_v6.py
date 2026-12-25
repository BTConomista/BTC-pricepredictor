"""Grafici del Backtest V6 dai file pubblicati. Uso: python scripts/v6/grafici_v6.py"""

from __future__ import annotations

import bersagli as B  # noqa: I001  (imposta i percorsi)
import grafici as G2  # stile e colori di V2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import tutti as A

BASE = A.REPO / "analysis" / "backtest-v6"
R = BASE / "risultati"
BLU, ARANCIO, GRIGIO, INCHIOSTRO, GRIGLIA = G2.BLU, G2.ARANCIO, G2.GRIGIO, G2.INCHIOSTRO, G2.GRIGLIA
FONTI = "Prezzo: Explore21, CC BY 4.0. Altri dati: vedi fonti.json. Elaborazione propria."
numero = lambda v, n=1: f"{v:.{n}f}".replace(".", ",").replace("-", "−")  # noqa: E731


def _titolo(fig, t: str, s: str) -> None:
    G2.titolo(fig, t, s)
    fig.texts[-1].set_text(FONTI)


def blocchi(titolo: str, sotto: str) -> None:
    """Quanto errore toglie ogni blocco di informazioni alla sola frequenza passata: vero contro mercati finti, per la gara principale."""
    r = pd.read_csv(R / "blocchi.csv")
    r = r[r["bersaglio"] == "45k o 55k"]
    arene, fondo = list(B.ARENE), {"controllo": "controllo (sole, luna, meteo)", "tutto": "tutti insieme", "solo dati di allora": "tutti, solo dati di allora"}
    media = r.groupby("blocco")["vero"].mean()
    nomi = [k for k in media.sort_values(ascending=False).index if k not in fondo]
    y = np.r_[-np.arange(len(nomi)), -len(nomi) - 0.6 - np.arange(len(fondo))]
    fig, ax = plt.subplots(1, 3, figsize=(10, 6.6), sharex=True, sharey=True)
    for a, arena in zip(ax, arene):
        z = r[r["arena"] == arena].set_index("blocco").reindex([*nomi, *fondo])
        a.hlines(y, z["caso_05"], z["caso_95"], color=GRIGIO, lw=9, alpha=0.3, label="mercati finti, 90 casi su 100")
        a.axvline(0, color=GRIGIO, lw=1.2)
        a.plot(z["vero"], y, "o", color=BLU, ms=8, mec="white", mew=1.3, label="mercato vero")
        for b, v in zip(y, z["vero"]):
            if np.isfinite(v):
                a.annotate(numero(v if abs(v) >= 0.05 else 0.0), (v, b), (0, 7), textcoords="offset points", ha="center", fontsize=8, color=INCHIOSTRO)
        a.set_title(f"Previsioni {arena}", loc="left", fontsize=10.5, color=INCHIOSTRO)
        a.set(xlabel="Errore tolto, %", xlim=(-1.5, 1.6), xticks=(-1, 0, 1), xticklabels=("−1", "0", "1"))
        a.grid(axis="y", visible=False)
    ax[0].set_yticks(y, [*nomi, *fondo.values()])
    fig.legend(*ax[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.915), ncol=2, frameon=False, fontsize=9)
    _titolo(fig, titolo, sotto)
    fig.tight_layout(rect=(0, 0.03, 1, 0.87))
    fig.savefig(BASE / "blocchi.png", dpi=160)


def fiducia(titolo: str, sotto: str) -> None:
    """Quando il modello dice tra a e b, quante volte il livello sopra arriva davvero prima. Solo classi con almeno 150 giorni, cinque finestre indipendenti."""
    r = pd.read_csv(R / "classi.csv")
    r = r[(r["tipo"] == "gara") & (r["bersaglio"] == "45k o 55k") & (r["giorni"] >= 150)]
    modelli = [("media: tutto", "tutti i dati insieme", BLU), ("le 25 migliori, media di tutti i gruppi", "le 25 combinazioni migliori fino a quel giorno", ARANCIO)]
    fig, ax = plt.subplots(1, 3, figsize=(10, 4.9), sharex=True, sharey=True)
    for a, arena in zip(ax, B.ARENE):
        a.plot([25, 75], [25, 75], color=GRIGIO, lw=1.2, ls=(0, (4, 3)))
        for m, nome, col in modelli:
            z = r[(r["arena"] == arena) & (r["modello"] == m)]
            a.plot(100 * z["detto"], 100 * z["successo"], "-", color=col, lw=2)
            a.scatter(100 * z["detto"], 100 * z["successo"], s=30 + z["giorni"] / 8, color=col, edgecolor="white", lw=1.3, zorder=3, label=nome)
        a.set(xlim=(35, 72), ylim=(25, 75), xlabel="Il modello dice: 55k prima, %")
        a.set_title(f"Ogni giorno {arena}", loc="left", fontsize=10.5, color=INCHIOSTRO)
    ax[0].annotate("se i modelli\navessero ragione", (63, 63), (-6, 2), textcoords="offset points", fontsize=8, color=GRIGIO, ha="right", va="bottom")
    ax[0].set_ylabel("È successo, % delle volte")
    leg = fig.legend(*ax[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.905), ncol=2, frameon=False, fontsize=9)
    for x in leg.legend_handles:
        x.set_sizes([60])
    _titolo(fig, titolo, sotto)
    fig.tight_layout(rect=(0, 0.03, 1, 0.86))
    fig.savefig(BASE / "fiducia.png", dpi=160)


def power_law(titolo: str, sotto: str) -> None:
    """Quanto conta la distanza del prezzo dalla Power Law: probabilità ufficiale di scendere contro quello che è successo, e quale livello è arrivato prima."""
    r = pd.read_csv(R / "dopo_fasce.csv")
    bordi = {"(, -0.9]": "oltre −59%", "(-0.9, -0.6]": "−59/−45%", "(-0.6, -0.3]": "−45/−26%", "(-0.3, 0.0]": "−26/0%", "(0.0, 0.4]": "0/+49%", "(0.4, ]": "oltre +49%"}
    t = r[(r["tipo"] == "tocco") & (r["bersaglio"] == "-10% entro 30 giorni")].set_index("fascia").reindex(bordi)
    g = r[(r["tipo"] == "gara") & (r["bersaglio"] == "45k o 55k")].set_index("fascia")
    solito, g, x = 100 * g.loc["tutti", "successo"], g.reindex(bordi), np.arange(len(bordi))
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 5.2), sharey=True)
    a.vlines(x, 100 * t[["detto", "successo"]].min(axis=1), 100 * t[["detto", "successo"]].max(axis=1), color=GRIGIO, lw=1.5, alpha=0.6)
    a.plot(x, 100 * t["detto"], "o", color=ARANCIO, ms=9, mec="white", mew=1.3, label="detto dal metodo ufficiale")
    a.plot(x, 100 * t["successo"], "o", color=BLU, ms=9, mec="white", mew=1.3, label="successo davvero")
    for k, (p, y) in enumerate(zip(100 * t["detto"], 100 * t["successo"])):
        for v, altro in ((p, y), (y, p)):
            dove = {"xytext": (9, 0), "ha": "left", "va": "center"} if v < 8 else {"xytext": (0, 8 if v >= altro else -9), "ha": "center", "va": "bottom" if v >= altro else "top"}      # vicino allo zero il numero va di lato
            a.annotate(f"{v:.0f}", (k, v), textcoords="offset points", fontsize=8.5, color=INCHIOSTRO, **dove)
    a.legend(loc="upper left", frameon=False, fontsize=9)
    a.set_title("Tocca −10% entro 30 giorni, dal 2017", loc="left", fontsize=10.5, color=INCHIOSTRO)
    b.axhline(solito, color=GRIGIO, lw=1.2, ls=(0, (4, 3)))
    b.annotate(f"sempre: {solito:.0f}%", (5.45, solito), (0, 4), textcoords="offset points", ha="right", fontsize=8.5, color=GRIGIO)
    b.plot(x, 100 * g["successo"], "o", color=BLU, ms=9, mec="white", mew=1.3)
    for k, v in enumerate(100 * g["successo"]):
        b.annotate(f"{v:.0f}", (k, v), (0, 8), textcoords="offset points", ha="center", va="bottom", fontsize=8.5, color=INCHIOSTRO)
    b.set_title("+11,8% prima di −8,5%, dal 2013", loc="left", fontsize=10.5, color=INCHIOSTRO)
    for ax, z in ((a, t), (b, g)):
        ax.set_xticks(x, [f"{n}\n{int(q)} giorni" for n, q in zip(bordi.values(), z["giorni"])], fontsize=8)
        ax.set(ylim=(0, 100), xlim=(-0.55, 5.55), xlabel="Prezzo rispetto alla Power Law stimata fino a quel giorno")
        ax.grid(axis="x", visible=False)
    a.set_ylabel("% delle volte")
    _titolo(fig, titolo, sotto)
    fig.tight_layout(rect=(0, 0.03, 1, 0.90))
    fig.savefig(BASE / "power_law.png", dpi=160)


def simili(titolo: str, sotto: str, giorno: str, prezzo: float) -> None:
    """Il cammino del prezzo dopo i 15 giorni passati più simili a oggi, riportato al prezzo di oggi."""
    c, r = pd.read_csv(R / f"cammini_{giorno}.csv", index_col=0), pd.read_csv(R / f"simili_{giorno}.csv")
    x, V, su = c.index.to_numpy(), prezzo * (1 + c.to_numpy()) / 1000, r["45k o 55k"].to_numpy() > 0.5
    fig, ax = plt.subplots(figsize=(9, 5.6))
    for v, s in zip(V.T, su):
        ax.plot(x, v, color=BLU if s else ARANCIO, lw=1.1, alpha=0.55)
    for liv in (40, 45, 55, 60):
        ax.axhline(liv, color=GRIGIO, lw=1, ls=(0, (4, 3)), zorder=1)
        ax.annotate(f"{liv}.000 $", (91, liv), (2, 3), textcoords="offset points", fontsize=8.5, color=GRIGIO)
    for nome, col in ((f"55.000 $ arrivato prima di 45.000: {su.sum()} volte", BLU), (f"45.000 $ prima: {(~su).sum()} volte", ARANCIO)):
        ax.plot([], [], color=col, lw=2, label=nome)
    ax.plot(x, np.median(V, 1), color=INCHIOSTRO, lw=2.4, label="mediana")
    ax.set(xlim=(0, 99), xticks=range(0, 91, 15), xlabel="Giorni dopo", ylabel="Migliaia di dollari")
    ax.grid(axis="x", visible=False)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.91), ncol=3, frameon=False, fontsize=9)
    _titolo(fig, titolo, sotto)
    fig.tight_layout(rect=(0, 0.03, 1, 0.87))
    fig.savefig(BASE / f"simili_{giorno}.png", dpi=160)


if __name__ == "__main__":
    blocchi("45k o 55k: nessun gruppo di dati toglie più dell'1,3% dell'errore",
            "+11,8% o −8,5%, quale arriva prima. Errore tolto alla sola frequenza passata, contro 207 mercati finti")
    fiducia("Un vantaggio piccolo non è affidabile: detto 55-60%, è successo il 38-51% delle volte",
            "+11,8% prima di −8,5%, ogni giorno fino al 2025. Punti più grandi = più giorni; classi con almeno 150 giorni")
    power_law("Quando il prezzo era molto sotto la sua tendenza, è sceso meno di quanto dicevano i calcoli",
              "Distanza dalla Power Law, la retta di lungo periodo del prezzo. Oggi: −69%, più in basso di ogni giorno dal 2016")
    simili("Dopo i 15 giorni passati più simili a oggi, 55.000 $ è arrivato prima 10 volte su 15",
           "Il prezzo nei 90 giorni dopo, riportato ai 49.187 $ del 24/12/2026. In passato questo metodo non ha battuto la frequenza storica", "2026-12-24", 49186.63)
