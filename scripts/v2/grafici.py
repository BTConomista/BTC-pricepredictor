"""Grafici del Backtest V2 dai CSV pubblicati. Uso: python scripts/v2/grafici.py"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

BASE = Path(__file__).resolve().parent.parent.parent / "analysis" / "backtest-v2"
R = BASE / "risultati"
BLU, ARANCIO, ACQUA = "#257de0", "#f47230", "#00b894"
INCHIOSTRO, GRIGIO, GRIGLIA = "#191919", "#666666", "#e6e6e6"
FONTE = "Dati: Explore21 (BTC/USD Bitstamp), CC BY 4.0. Elaborazione propria."
plt.rcParams.update({"font.size": 10, "font.family": "DejaVu Sans", "text.color": INCHIOSTRO, "axes.labelcolor": GRIGIO, "xtick.color": GRIGIO, "ytick.color": INCHIOSTRO,
                     "axes.edgecolor": GRIGLIA, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRIGLIA, "axes.axisbelow": True})
GIORNI = {1: "1 giorno", 7: "7 giorni", 30: "30 giorni"}


def titolo(fig, t, s):
    fig.text(0.02, 0.985, t, fontsize=13, fontweight="bold", va="top")
    fig.text(0.02, 0.945, s, fontsize=9.5, color=GRIGIO, va="top")
    fig.text(0.02, 0.012, FONTE, fontsize=7.5, color=GRIGIO)


def volatilita():
    c = pd.read_csv(R / "volatilita_confronti.csv")
    c = c[(c["benchmark"] == "PERS30") | (c["h"] == 30)]
    a = pd.read_csv(R / "volatilita_aggiunte_dopo.csv")
    fig, ax = plt.subplots(3, 1, figsize=(7.2, 7), sharex=True)
    for x, h in zip(ax, GIORNI):
        for d, col, dy, nome in ((c, BLU, 0.14, "contro la volatilità degli ultimi 30 giorni"), (a, ARANCIO, -0.14, "contro la media storica (confronto aggiunto dopo)")):
            t = d[d["h"] == h].set_index("modello").loc[["GARCH", "HAR", "EWMA"]]
            y = [k + dy for k in range(3)]
            x.hlines(y, t["ic_basso"], t["ic_alto"], color=col, lw=2)
            x.plot(t["diff"], y, "o", color=col, ms=8, mec="white", mew=1.5, label=nome)
        x.axvline(0, color=GRIGIO, lw=1)
        x.set_yticks(range(3), ["GARCH", "HAR", "EWMA"])
        x.set_ylim(-0.5, 2.5)
        x.grid(axis="y", visible=False)
        x.set_title(GIORNI[h], loc="left", fontsize=10.5, color=INCHIOSTRO)
    ax[-1].xaxis.set_major_formatter(lambda v, _: f"{v:.1f}".replace(".", ","))
    ax[-1].set_xlabel("Riduzione dell'errore (QLIKE) con intervallo al 95%. A destra dello zero il modello è migliore")
    fig.legend(*ax[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.925), ncol=2, frameon=False, fontsize=9)
    titolo(fig, "Volatilità: HAR e GARCH aiutano a 1 e 7 giorni", "A 30 giorni nessuno batte con certezza la semplice media storica. Previsioni 2017-2025")
    fig.tight_layout(rect=(0, 0.03, 1, 0.885))
    fig.savefig(BASE / "volatilita.png", dpi=160)


def intervalli():
    m = pd.read_csv(R / "intervalli_metriche.csv").set_index(["h", "modello"])
    serie = (("EMP", "frequenze storiche (benchmark)", ARANCIO), ("GARCH", "scala GARCH", BLU))
    fig, ax = plt.subplots(2, 3, figsize=(9, 6.4))
    P = [5, 25, 50, 75, 95]
    per = ["2017-19", "2020-22", "2023-25"]
    for j, h in enumerate(GIORNI):
        u, v = ax[0, j], ax[1, j]
        u.plot([0, 100], [0, 100], color=GRIGIO, lw=1)
        for k, nome, col in serie:
            u.plot(P, [100 * m.loc[(h, k), f"sotto{p:02d}"] for p in P], "o-", color=col, lw=2, ms=7, mec="white", mew=1.2, label=nome)
            v.plot(per, [100 * m.loc[(h, k), f"cop90_{p}"] for p in per], "o-", color=col, lw=2, ms=7, mec="white", mew=1.2)
        v.axhline(90, color=GRIGIO, lw=1)
        u.set(xlim=(0, 100), ylim=(0, 100), xticks=P, yticks=P)
        v.set(ylim=(78, 101))
        v.set_xlim(-0.3, 2.3)
        u.set_title(GIORNI[h], loc="left", fontsize=10.5)
    ax[0, 0].set_ylabel("Esiti sotto il quantile, %")
    ax[0, 1].set_xlabel("Quantile previsto, % (sulla diagonale = calibrato)")
    ax[1, 0].set_ylabel("Esiti nell'intervallo al 90%, %")
    ax[1, 1].set_xlabel("Periodo (linea grigia = 90% promesso)")
    fig.legend(*ax[0, 0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.92), ncol=2, frameon=False, fontsize=9)
    titolo(fig, "Intervalli di prezzo: giusti in media, ma quelli fissi invecchiano", "Le frequenze storiche davano intervalli troppo stretti nel 2017-19 e troppo larghi nel 2023-25")
    fig.tight_layout(rect=(0, 0.03, 1, 0.875))
    fig.savefig(BASE / "intervalli.png", dpi=160)


def barriere():
    c = pd.read_csv(R / "barriere_calibrazione.csv")
    fig, ax = plt.subplots(figsize=(6.2, 5.6))
    ax.plot([0, 100], [0, 100], color=GRIGIO, lw=1)
    for k, nome, col in (("RW", "moto browniano (formula)", ARANCIO), ("FREQ", "frequenze storiche (benchmark)", BLU)):
        t = c[c["modello"] == k].assign(a=lambda x: x["p_media"] * x["n"], b=lambda x: x["freq"] * x["n"]).groupby("fascia")[["a", "b", "n"]].sum()
        t = t[t["n"] >= 50]
        ax.plot(100 * t["a"] / t["n"], 100 * t["b"] / t["n"], "o-", color=col, lw=2, ms=8, mec="white", mew=1.2, label=nome)
    ax.set(xlim=(0, 80), ylim=(0, 80), xlabel="Probabilità prevista, %", ylabel="Frequenza osservata, %")
    ax.legend(loc="upper left", bbox_to_anchor=(0, 1.02), frameon=False, fontsize=9)
    titolo(fig, "Barriere: le frequenze storiche sono ben calibrate", "Tre orizzonti, tre coppie di distanze, tre classi insieme. Fasce con almeno 50 casi")
    fig.tight_layout(rect=(0, 0.03, 1, 0.92))
    fig.savefig(BASE / "barriere.png", dpi=160)


def previsione(f: Path):
    r = [json.loads(x) for x in f.read_text().splitlines()]
    q = [x for x in r if x["experiment_id"] == "V2-2A-intervalli"]
    p0, giorno = q[0]["origin_price_usd"], f.stem
    fig, ax = plt.subplots(figsize=(7.2, 5))
    for m, nome, col, dx in (("EMP", "frequenze storiche (benchmark)", ARANCIO, -0.14), ("GARCH", "scala GARCH", BLU, 0.14)):
        for i, h in enumerate(GIORNI):
            v = next(x["forecast"] for x in q if x["model_id"] == m and x["horizon_days"] == h)
            ax.vlines(i + dx, v["q05_usd"], v["q95_usd"], color=col, lw=2, label=nome if i == 0 else None)
            ax.vlines(i + dx, v["q25_usd"], v["q75_usd"], color=col, lw=9)
            for k, va, s in (("q05_usd", "top", -4), ("q95_usd", "bottom", 4)):
                ax.annotate(f"{v[k] / 1000:.1f}".replace(".", ","), (i + dx, v[k]), xytext=(0, s), textcoords="offset points", ha="center", va=va, fontsize=8.5)
    ax.axhline(p0, color=GRIGIO, lw=1)
    ax.annotate(f"chiusura {p0:,.0f} $".replace(",", "."), (0.5, p0), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8.5, color=GRIGIO)
    ax.set_xticks(range(3), [f"{GIORNI[h]}\n{pd.Timestamp(giorno) + pd.Timedelta(days=h):%d/%m/%Y}" for h in GIORNI])
    ax.set_xlim(-0.45, 2.45)
    ax.margins(y=0.09)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v / 1000:.0f}")
    ax.set_ylabel("Migliaia di dollari")
    ax.grid(axis="x", visible=False)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    titolo(fig, f"Prima previsione vera, dalla chiusura del {pd.Timestamp(giorno):%d/%m/%Y}", "Barra spessa: 50% di probabilità. Linea sottile: 90%. Nessuna stima della direzione")
    fig.tight_layout(rect=(0, 0.03, 1, 0.9))
    fig.savefig(BASE / "prima_previsione.png", dpi=160)


if __name__ == "__main__":
    volatilita()
    intervalli()
    barriere()
    f = sorted((BASE / "prospettico" / "previsioni").glob("*.jsonl"))
    if f:
        previsione(f[0])
