"""Grafici del Backtest V9 dai file pubblicati in analysis/backtest-v9/risultati. Uso: python scripts/v9/grafici_v9.py"""

from __future__ import annotations

import argparse
import textwrap
from pathlib import Path

import giorni as G  # noqa: F401  (imposta i percorsi)
import grafici as G2  # stile e colori di V2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent.parent / "analysis" / "backtest-v9"
BLU, ARANCIO, ACQUA, GRIGIO, INCHIOSTRO, GRIGLIA = G2.BLU, G2.ARANCIO, G2.ACQUA, G2.GRIGIO, G2.INCHIOSTRO, G2.GRIGLIA
FONTE = "Dati: Explore21 (BTC/USD Bitstamp), CC BY 4.0. Elaborazione propria. Costi 0,10% per cambio di posizione."
GRUPPI = {"fissa": "Fisso", "probabilità": "In base alla probabilità di avere ragione", "ultimi risultati": "In base agli ultimi risultati", "rischio": "In base al rischio", "giocata": "Dentro la giocata (stop, obiettivi)", "climi": "Solo nei climi favorevoli al metodo", "mercato": "In base al mercato",
          "probabilità dei modelli": "In base ai modelli di probabilità", "notizie e sentiment": "In base a notizie e sentiment", "a caso": "Tirato a caso", "due insieme": "Due regole insieme", "meno cambi": "Meno cambi, meno costi", "tutte insieme": "Tutte le regole insieme"}


def numero(v: float, n: int = 0) -> str:
    v = round(float(v), n) + 0.0
    return f"{v:.{n}f}".replace(".", ",").replace("-", "−")


def _fine(fig, dove: Path, nome: str, t: str, s: str, alto: float, fonte: str = FONTE) -> None:
    H = fig.get_figheight()
    fig.text(0.02, 1 - 0.08 / H, t, fontsize=13, fontweight="bold", va="top")
    fig.text(0.02, 1 - 0.36 / H, s, fontsize=9.5, color=GRIGIO, va="top")
    fig.text(0.02, 0.10 / H, fonte, fontsize=7.5, color=GRIGIO)
    fig.tight_layout(rect=(0, 0.26 / H, 1, alto))
    fig.savefig(dove / nome, dpi=160)
    plt.close(fig)


def positivi(R: Path, dove: Path) -> None:
    """Quota di metodi in positivo dal 2023, per gruppo di regole: metodi veri e segnali tirati a caso."""
    d = pd.read_csv(R / "regole.csv")
    d = d[d["periodo"] == "dal 2023"].groupby("gruppo")[["in_positivo", "in_positivo_a_caso"]].mean() * 100
    d = d.sort_values("in_positivo")
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(9, 0.36 * len(d) + 1.9))
    ax.hlines(y, d.min(axis=1), d.max(axis=1), color=GRIGLIA, lw=3)
    ax.plot(d["in_positivo_a_caso"], y, "o", color=ARANCIO, ms=9, mec="white", mew=1.5, label="segnali tirati a caso")
    ax.plot(d["in_positivo"], y, "o", color=BLU, ms=9, mec="white", mew=1.5, label="metodi veri")
    for k, (a, b) in enumerate(zip(d["in_positivo"], d["in_positivo_a_caso"])):
        destra = a >= b
        ax.text(a + (0.5 if destra else -0.5), k, numero(a) + "%", va="center", ha="left" if destra else "right", fontsize=9)
    ax.set_yticks(y, [GRUPPI[k] for k in d.index])
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Metodi in guadagno dal 2023 al 7 dicembre 2025, dopo i costi")
    ax.xaxis.set_major_formatter(lambda v, _: numero(v) + "%")
    ax.margins(x=0.08)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 1 - 0.55 / fig.get_figheight()), ncol=2, frameon=False, fontsize=9)
    meglio = (d["in_positivo"] > d["in_positivo_a_caso"]).sum()
    t = "Quanto spesso si va in positivo con ogni tipo di budget"
    _fine(fig, dove, "positivi.png", t, f"I metodi veri battono i segnali tirati a caso in {meglio} tipi di regole su {len(d)}", 1 - 0.85 / fig.get_figheight())


def abilita(R: Path, dove: Path) -> None:
    """Le 164 regole: abilità aggiunta prima e dopo il 2023."""
    d = pd.read_csv(R / "regole.csv")
    x = d.pivot(index="n", columns="periodo", values="abilita_in_piu")
    s = d.drop_duplicates("n").set_index("n")
    caso = s["gruppo"] == "a caso"
    fig, (ax, di_lato) = plt.subplots(1, 2, figsize=(9, 5.6), width_ratios=(1.45, 1))
    ax.axhline(0, color=GRIGIO, lw=1)
    ax.axvline(0, color=GRIGIO, lw=1)
    ax.plot(x.loc[~caso, "2018-22"], x.loc[~caso, "dal 2023"], "o", color=BLU, ms=8, mec="white", mew=1, label="regole di budget")
    ax.plot(x.loc[caso, "2018-22"], x.loc[caso, "dal 2023"], "o", color=ARANCIO, ms=8, mec="white", mew=1, label="budget tirati a caso")
    q = x[~caso]
    buone, cattive = q["otto anni"].nlargest(6).index, q["otto anni"].nsmallest(3).index
    di_lato.axis("off")
    riga = 0.99
    for titolo, chi, da in (("Aiutano di più in otto anni", buone, 1), ("Fanno più danni in otto anni", cattive, len(buone) + 1)):   # un numero vicino al punto, il nome qui di fianco
        di_lato.text(0, riga, titolo, fontsize=9, fontweight="bold", va="top", transform=di_lato.transAxes)
        riga -= 0.055
        for n, k in enumerate(chi, da):
            ax.annotate(str(n), (x.loc[k, "2018-22"], x.loc[k, "dal 2023"]), xytext=(6, 3), textcoords="offset points", fontsize=9, fontweight="bold", color=INCHIOSTRO)
            righe = textwrap.wrap(s.loc[k, "regola"], 40)
            di_lato.text(0, riga, f"{n}", fontsize=8.5, fontweight="bold", va="top", transform=di_lato.transAxes)
            di_lato.text(0.07, riga, "\n".join(righe), fontsize=8.5, va="top", linespacing=1.25, transform=di_lato.transAxes)
            riga -= 0.043 * len(righe) + 0.022
        riga -= 0.03
    passo = 0.5 if np.ptp(q["2018-22"]) < 4 else 1
    for asse in (ax.xaxis, ax.yaxis):
        asse.set_major_locator(plt.MultipleLocator(passo))
        asse.set_major_formatter(lambda v, _: numero(v, 1))
    ax.margins(0.08)
    ax.set(xlabel="Abilità aggiunta rispetto al budget fisso, 2018-2022", ylabel="Abilità aggiunta, dal 2023")
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.905), ncol=2, frameon=False, fontsize=9)
    tutte = int(((q["2018-22"] > 0) & (q["dal 2023"] > 0)).sum())
    _fine(fig, dove, "abilita.png", "Poche regole di budget aiutano sia prima sia dopo il 2023" if tutte < 40 else "Le regole di budget che aiutano prima e dopo il 2023", f"In alto a destra quelle che aiutano in tutti e due i periodi: {tutte} su {len(q)}. Media tra le famiglie di metodi, in errori standard", 0.86)


def famiglie(R: Path, dove: Path) -> None:
    """Per tipo di metodo: in positivo dal 2024 con budget fisso e con la regola scelta sul solo passato."""
    d = pd.read_csv(R / "famiglie.csv")
    d = d[d["periodo"] == "dal 2024"].groupby("fonte")[["in_positivo_budget_100", "scelta_prima_per_abilita_in_positivo"]].mean() * 100
    d = d.sort_values("in_positivo_budget_100")
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(9, 0.4 * len(d) + 1.9))
    a, b = d.iloc[:, 0], d.iloc[:, 1]
    ax.hlines(y, d.min(axis=1), d.max(axis=1), color=GRIGLIA, lw=3)
    ax.plot(a, y, "o", color=GRIGIO, ms=9, mec="white", mew=1.5, label="budget fisso, 100%")
    ax.plot(b, y, "o", color=BLU, ms=9, mec="white", mew=1.5, label="regola di budget scelta guardando solo fino al 2023")
    for k, (u, v) in enumerate(zip(a, b)):
        ax.text(max(u, v) + 1.2, k, f"{numero(u)}% → {numero(v)}%", va="center", fontsize=9)
    ax.set_yticks(y, [x[0].upper() + x[1:] for x in d.index])
    ax.grid(axis="y", visible=False)
    ax.set_xlim(right=max(a.max(), b.max()) + 16)
    ax.set_ylim(-0.6, len(d) - 0.4)
    ax.xaxis.set_major_formatter(lambda v, _: numero(v) + "%")
    ax.set_xlabel("Metodi in guadagno da gennaio 2024 al 7 dicembre 2025, dopo i costi")
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 1 - 0.55 / fig.get_figheight()), ncol=2, frameon=False, fontsize=9)
    _fine(fig, dove, "famiglie.png", "In positivo dal 2024: budget fisso e budget scelto sul passato", "Media tra le famiglie di metodi di ogni tipo. «A caso» sono segnali tirati a sorte", 1 - 0.85 / fig.get_figheight())


def uso_reale(R: Path, dove: Path) -> None:
    """Seguire chi era in testa: guadagno dal 2023, contro tenere Bitcoin."""
    d = pd.read_csv(R / "uso_reale.csv")
    d = d[(d["scelta"] == "metodo e regola di budget") & (d["criterio"] == "guadagno")]
    ordine, quanti = ["3 mesi", "6 mesi", "12 mesi", "24 mesi", "tutto il passato"], (1, 10, 50)
    fig, assi = plt.subplots(1, 2, figsize=(9, 4.6), sharey=True)
    for ax, p in zip(assi, ("dal 2023", "dal 2024")):
        for j, (q, c) in enumerate(zip(quanti, (BLU, ARANCIO, ACQUA))):
            z = d[d["quanti"] == q].set_index("guarda").loc[ordine, f"guadagno {p}"] * 100
            ax.plot(np.arange(5) + (j - 1) * 0.16, z, "o", color=c, ms=9, mec="white", mew=1.5, label={1: "il primo", 10: "i primi 10", 50: "i primi 50"}[q])
        t = d[f"tenere {p}"].iloc[0] * 100
        ax.axhline(t, color=INCHIOSTRO, lw=1.5)
        ax.text(4.45, t, f"tenere Bitcoin {numero(t)}%", ha="right", va="bottom", fontsize=9)
        ax.axhline(0, color=GRIGIO, lw=1)
        ax.set_xticks(range(5), ["3 mesi", "6 mesi", "12 mesi", "24 mesi", "tutto"])
        ax.set_xlim(-0.5, 4.5)
        ax.grid(axis="x", visible=False)
        ax.set_title("Dal " + p[4:], loc="left", fontsize=10.5, color=INCHIOSTRO)
        ax.set_xlabel("Quanto passato si guarda per scegliere")
        ax.yaxis.set_major_formatter(lambda v, _: numero(v) + "%")
    fig.legend(*assi[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.875), ncol=3, frameon=False, fontsize=9)
    _fine(fig, dove, "uso_reale.png", "Seguire ogni mese chi era in testa", "Metodo e regola di budget migliori per guadagno passato, cambiati ogni 4 settimane. Risultato fino al 7 dicembre 2025", 0.82)


def modello_a_ore(R: Path, dove: Path) -> None:
    """Il modello a ore di V8 con le 164 regole: guadagno all'anno e caduta peggiore in otto anni."""
    d, h = (pd.read_csv(R / f"{n}.csv") for n in ("modello_a_ore", "tenere_bitcoin"))
    anno = lambda x: (np.power(1 + x["guadagno otto anni"], 1 / (414 * 7 / 365.25)) - 1) * 100  # noqa: E731
    fig, ax = plt.subplots(figsize=(9, 5.4))
    ax.plot(-100 * h["caduta otto anni"], anno(h), "o", color=ARANCIO, ms=7, mec="white", mew=1, label="tenere Bitcoin, con le 164 regole")
    ax.plot(-100 * d["caduta otto anni"], anno(d), "o", color=BLU, ms=7, mec="white", mew=1, label="modello a ore di V8, con le 164 regole")
    for x, chi, dove_scritta in ((d, "modello a ore, sempre 100%", (-6, 26)), (h, "tenere, sempre 100%", (-70, 40))):
        ax.annotate(chi, (-100 * x["caduta otto anni"].iloc[0], anno(x).iloc[0]), xytext=dove_scritta, textcoords="offset points", fontsize=9, arrowprops={"arrowstyle": "-", "color": GRIGIO, "lw": 1, "shrinkA": 0, "shrinkB": 5})
    ax.axhline(0, color=GRIGIO, lw=1)
    ax.xaxis.set_major_formatter(lambda v, _: numero(v) + "%")
    ax.yaxis.set_major_formatter(lambda v, _: numero(v) + "%")
    ax.set(xlabel="Caduta peggiore dal massimo, 2018-2025", ylabel="Guadagno medio all'anno, dopo i costi")
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.90), ncol=2, frameon=False, fontsize=9)
    _fine(fig, dove, "modello_a_ore.png", "Lo stesso metodo con 164 budget diversi", "In alto a sinistra è meglio: più guadagno con cadute più piccole", 0.85)


def fortuna(R: Path, dove: Path) -> None:
    """Il migliore di ogni tipo di metodo e la probabilità che sia fortuna."""
    d = pd.read_csv(R / "migliori.csv")
    d = d[(d["criterio"] == "abilità") & (d["posto"] == 1)]
    d = d.sort_values("p_tutti_i_tentativi").drop_duplicates(["fonte", "periodo"])
    ordine = d[d["periodo"] == "dal 2024"].set_index("fonte")["p_tutti_i_tentativi"].sort_values(ascending=False).index
    y = np.arange(len(ordine))
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(y) + 1.9))
    for j, (p, c) in enumerate((("dal 2024", BLU), ("otto anni", ARANCIO))):
        v = d[d["periodo"] == p].set_index("fonte").loc[ordine, "p_tutti_i_tentativi"] * 100
        ax.plot(v, y + (0.13 if j == 0 else -0.13), "o", color=c, ms=8, mec="white", mew=1.2, label={"dal 2024": "dal 2024", "otto anni": "otto anni, 2018-2025"}[p])
    ax.axvline(5, color=INCHIOSTRO, lw=1.2, ls="--")
    ax.text(6, len(y) - 0.45, "sotto il 5%: non è fortuna", fontsize=9, va="bottom")
    ax.set_yticks(y, [x[0].upper() + x[1:] for x in ordine])
    ax.set_xlim(0, 103)
    ax.set_ylim(-0.6, len(y) + 0.1)
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(lambda v, _: numero(v) + "%")
    ax.set_xlabel("Probabilità di trovare per fortuna un migliore così, contando tutti i tentativi")
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 1 - 0.55 / fig.get_figheight()), ncol=2, frameon=False, fontsize=9)
    _fine(fig, dove, "fortuna.png", "Il migliore di ogni tipo di metodo, con la sua regola di budget migliore", "Quanto è facile trovarne uno altrettanto abile in un mercato dove nessuno ha ragione", 1 - 0.85 / fig.get_figheight())


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--risultati", type=Path, default=BASE / "risultati")
    a.add_argument("--dove", type=Path, default=BASE)
    x = a.parse_args()
    for f in (positivi, abilita, famiglie, uso_reale, modello_a_ore, fortuna):
        f(x.risultati, x.dove)
        print(f.__name__, flush=True)
