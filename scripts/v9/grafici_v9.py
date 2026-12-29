"""Grafici del Backtest V9 dai file pubblicati in analysis/backtest-v9/risultati. Uso: python scripts/v9/grafici_v9.py"""

from __future__ import annotations

import argparse
import textwrap
from pathlib import Path

import giorni as G  # noqa: F401  (imposta i percorsi)
import grafici as G2  # stile e colori di V2
import matplotlib.colors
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
    """Dal 2023, per gruppo di regole: quanti metodi sono in guadagno, fermi, in perdita. La lineetta: i segnali tirati a caso in guadagno."""
    d = pd.read_csv(R / "regole.csv")
    d = d[d["periodo"] == "dal 2023"].groupby("gruppo")[["in_positivo", "fermi", "in_positivo_a_caso"]].mean() * 100
    d["in_perdita"] = 100 - d["in_positivo"] - d["fermi"]
    d = d.sort_values("in_positivo")
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(9, 0.38 * len(d) + 1.9))
    da = np.zeros(len(d))
    for k, (c, nome, colore) in enumerate((("in_positivo", "in guadagno", BLU), ("fermi", "mai investiti nel periodo", GRIGLIA), ("in_perdita", "in perdita", ARANCIO))):
        ax.barh(y, d[c], 0.66, left=da, color=colore, edgecolor="white", linewidth=1.5, label=nome)
        for q, (x, v, lineetta) in enumerate(zip(da, d[c], d["in_positivo_a_caso"])):
            pezzi = [(x, v)] if not (k == 1 and x < lineetta < x + v) else [(x, lineetta - x), (lineetta, x + v - lineetta)]      # la scritta sta dove la lineetta non la copre
            z, largo = max(pezzi, key=lambda t: t[1])
            if largo >= 5:
                ax.text(z + 1 if k == 0 else z + largo - 1 if k == 2 else z + largo / 2, q, numero(v) + "%", ha=("left", "center", "right")[k], va="center", fontsize=8.5, color="white" if k == 0 else INCHIOSTRO, fontweight="bold" if k == 0 else None)
        da = da + d[c].to_numpy()
    ax.vlines(d["in_positivo_a_caso"], y - 0.42, y + 0.42, color=INCHIOSTRO, lw=2, label="segnali tirati a caso in guadagno")
    ax.set_yticks(y, [GRUPPI[k] for k in d.index])
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.6, len(d) - 0.4)
    ax.grid(visible=False)
    ax.spines["bottom"].set_visible(False)
    ax.set_xticks([])
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 1 - 0.55 / fig.get_figheight()), ncol=4, frameon=False, fontsize=9)
    meglio = int((d["in_positivo"] > d["in_positivo_a_caso"]).sum())
    _fine(fig, dove, "positivi.png", "Quanto spesso si va in positivo con ogni tipo di budget", f"Dal 2023 al 7 dicembre 2025, dopo i costi. Meglio dei segnali tirati a caso in {meglio} tipi di regole su {len(d)}", 1 - 0.85 / fig.get_figheight())


def abilita(R: Path, dove: Path) -> None:
    """Le 164 regole: abilità aggiunta prima e dopo il 2023. In evidenza quelle che superano anche il controllo della fortuna."""
    d = pd.read_csv(R / "regole.csv")
    x = d.pivot(index="n", columns="periodo", values="abilita_in_piu")
    s = d.drop_duplicates("n").set_index("n")
    caso, serve = s["gruppo"] == "a caso", s["serve"].astype(bool)
    fig, (ax, di_lato) = plt.subplots(1, 2, figsize=(9, 5.6), width_ratios=(1.45, 1))
    ax.axhline(0, color=GRIGIO, lw=1)
    ax.axvline(0, color=GRIGIO, lw=1)
    for chi, colore, nome in ((~caso & ~serve, "#A9A8A3", "potrebbe essere fortuna"), (serve, BLU, "supera il primo controllo della fortuna"), (caso, ARANCIO, "budget tirati a caso")):
        if chi.any():
            ax.plot(x.loc[chi, "2018-22"], x.loc[chi, "dal 2023"], "o", color=colore, ms=8, mec="white", mew=1, label=nome)
    q = x[~caso]
    c = pd.read_csv(R / "controllo_in_piu.csv").set_index(["controllo", "periodo"])["p_contando_tutto"] if serve.sum() == 2 else {}
    y = pd.read_csv(R / "regole_spostate.csv").query("periodo == 'otto anni'") if serve.sum() == 2 else None
    severo = y.loc[y["regola"].str.contains("halving"), "p_contando_tutte"].iloc[0] if serve.sum() == 2 else 0
    solo_halving = len(c) and c["ogni mese la regola migliore finora: senza l'halving", "otto anni"] > 0.05      # l'altra regola che passa può scegliere l'halving, e senza non passa più
    buone, cattive = q["otto anni"].nlargest(6).index, q["otto anni"].nsmallest(3).index
    di_lato.axis("off")
    ax.margins(0.08)
    fig.canvas.draw()
    dove_sono, messi = ax.transData.transform(x[["2018-22", "dal 2023"]].to_numpy()) * 72 / fig.dpi, []

    def angolo(k: int) -> tuple[int, int]:
        """Da che parte del punto scrivere il numero: la prima abbastanza lontana dagli altri punti e dagli altri numeri."""
        j = x.index.get_loc(k)
        altri = np.vstack([np.delete(dove_sono, j, 0), *messi])
        o = max(((6, 3), (-12, 3), (6, -10), (-12, -10)), key=lambda z: min(9, np.hypot(*(altri - dove_sono[j] - z - np.array([3, 3])).T).min()))
        messi.append((dove_sono[j] + o + np.array([3, 3]))[None])
        return o

    riga = 0.99
    for titolo, chi, da in (("Aiutano di più in otto anni", buone, 1), ("Fanno più danni in otto anni", cattive, len(buone) + 1)):   # un numero vicino al punto, il nome qui di fianco
        di_lato.text(0, riga, titolo, fontsize=9, fontweight="bold", va="top", transform=di_lato.transAxes)
        riga -= 0.055
        for n, k in enumerate(chi, da):
            ax.annotate(str(n), (x.loc[k, "2018-22"], x.loc[k, "dal 2023"]), xytext=angolo(k), textcoords="offset points", fontsize=9, fontweight="bold", color=INCHIOSTRO)
            nota = "" if not solo_halving or not serve[k] else ": senza la regola dell'halving non passa più" if "halving" not in s.loc[k, "regola"] else ": con il controllo più severo non passa" if severo > 0.05 else ""
            righe = textwrap.wrap(s.loc[k, "regola"] + nota, 40)
            di_lato.text(0, riga, f"{n}", fontsize=8.5, fontweight="bold", va="top", transform=di_lato.transAxes)
            di_lato.text(0.07, riga, "\n".join(righe), fontsize=8.5, va="top", linespacing=1.25, transform=di_lato.transAxes)
            riga -= 0.043 * len(righe) + 0.022
        riga -= 0.03
    passo = 0.5 if np.ptp(q["2018-22"]) < 4 else 1
    for asse in (ax.xaxis, ax.yaxis):
        asse.set_major_locator(plt.MultipleLocator(passo))
        asse.set_major_formatter(lambda v, _: numero(v, 1))
    ax.set(xlabel="Abilità aggiunta rispetto al budget fisso, 2018-2022", ylabel="Abilità aggiunta, dal 2023")
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.905), ncol=3, frameon=False, fontsize=9)
    tutte, vere = int(((q["2018-22"] > 0) & (q["dal 2023"] > 0)).sum()), int(serve.sum())
    titolo = "Nessuna regola di budget aiuta più di quanto farebbe la fortuna" if not vere else "Una sola regola di budget aiuta più di quanto farebbe la fortuna" if vere == 1 else f"{vere} regole di budget su {len(q)} aiutano più di quanto farebbe la fortuna"
    if solo_halving:
        titolo = "Solo il ciclo dell'halving supera il primo controllo della fortuna"
    _fine(fig, dove, "abilita.png", titolo, f"In alto a destra quelle che migliorano i metodi sia prima sia dopo il 2023: {tutte} su {len(q)}. Media tra le famiglie, in errori standard", 0.86)


def famiglie(R: Path, dove: Path) -> None:
    """Per tipo di metodo: in positivo dal 2024 con budget fisso e con la regola scelta sul solo passato, tra quelle che guardano solo il metodo e tra tutte."""
    d = pd.read_csv(R / "famiglie.csv")
    voci = {"in_positivo_budget_100": ("budget fisso al 100%", GRIGIO, "fisso"), "scelta_prima_solo_metodo_per_guadagno_in_positivo": ("regola scelta tra quelle che guardano solo il metodo", BLU, "solo\nmetodo"),
            "scelta_prima_per_guadagno_in_positivo": ("regola scelta tra tutte, anche halving e notizie", ARANCIO, "tutte")}
    d = d[d["periodo"] == "dal 2024"].groupby("fonte")[list(voci)].mean() * 100
    d = d.sort_values("in_positivo_budget_100")
    y = np.arange(len(d))
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(d) + 2.2))
    ax.hlines(y, d.min(axis=1), d.max(axis=1), color=GRIGLIA, lw=3)
    for k, (c, (nome, colore, corto)) in enumerate(voci.items()):
        ax.plot(d[c], y, "o", color=colore, ms=9, mec="white", mew=1.5, label=nome)
        x = 1.05 + 0.085 * k                                                    # i numeri in colonna, di fianco
        ax.text(x, len(d) - 0.35, corto, transform=ax.get_yaxis_transform(), ha="center", va="bottom", fontsize=8.5, color=GRIGIO, linespacing=1.1)
        for q, v in enumerate(d[c]):
            ax.text(x, q, numero(v) + "%", transform=ax.get_yaxis_transform(), ha="center", va="center", fontsize=9)
    ax.set_yticks(y, [x[0].upper() + x[1:] for x in d.index])
    ax.grid(axis="y", visible=False)
    ax.set_ylim(-0.6, len(d) - 0.4)
    ax.xaxis.set_major_formatter(lambda v, _: numero(v) + "%")
    ax.set_xlabel("Metodi in guadagno da gennaio 2024 al 7 dicembre 2025, dopo i costi")
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 1 - 0.55 / fig.get_figheight()), ncol=3, frameon=False, fontsize=8.5)
    _fine(fig, dove, "famiglie.png", "Scegliere il budget guardando solo fino al 2023: quanti vanno in positivo dopo", "Se una regola fa salire anche i segnali «a caso», non migliora il metodo: aggiunge una sua previsione sul mercato", 1 - 0.95 / fig.get_figheight())


COLONNE = {"tutto, sempre": "tutto il\nbudget,\nsempre", "fissa": "quota\nfissa", "probabilità": "probabi-\nlità", "ultimi risultati": "ultimi\nrisultati", "rischio": "rischio", "giocata": "stop e\nobiettivi", "climi": "climi\nadatti", "mercato": "mercato", "probabilità dei modelli": "modelli",
           "notizie e sentiment": "notizie", "due insieme": "due\nregole", "meno cambi": "meno\ncambi", "tutte insieme": "tutte le\nregole\ninsieme"}
SCALA = ("#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e")      # una tinta sola, dal chiaro allo scuro


def matrice(R: Path, dove: Path) -> None:
    """Ogni tipo di metodo con ogni tipo di budget: quanti in guadagno dal 2023, media tra le famiglie e tra le regole del gruppo."""
    d = pd.read_csv(R / "famiglie_e_regole.csv")
    d = d[d["famiglia"] != "luna"]
    d["gruppo"] = d["regola"].map(pd.read_csv(R / "regole.csv").drop_duplicates("regola").set_index("regola")["gruppo"])
    q = d.pivot_table(index="fonte", columns="gruppo", values="in_positivo dal 2023")
    q["tutto, sempre"] = d[d["regola"] == "fissa 100%"].groupby("fonte")["in_positivo dal 2023"].mean()
    q = q[list(COLONNE)].sort_values("tutto, sempre", ascending=False) * 100
    q = pd.concat([q.drop(index="a caso"), q.loc[["a caso"]]])
    y, x = np.arange(len(q)) + np.r_[np.zeros(len(q) - 1), 0.25], np.arange(q.shape[1]) + np.r_[0, np.full(q.shape[1] - 1, 0.15)]      # staccati i segnali a caso e il budget pieno
    colore = matplotlib.colors.LinearSegmentedColormap.from_list("blu", SCALA)
    fig, ax = plt.subplots(figsize=(9, 0.4 * len(q) + 2.0))
    for i, riga in enumerate(q.to_numpy()):
        for j, v in enumerate(riga):
            ax.add_patch(plt.Rectangle((x[j] - 0.48, y[i] - 0.46), 0.96, 0.92, color=colore(v / 100), lw=0))
            ax.text(x[j], y[i], numero(v), ha="center", va="center", fontsize=9, color="white" if v > 58 else INCHIOSTRO)
    ax.set_xlim(-0.5, x[-1] + 0.5)
    ax.set_ylim(y[-1] + 0.5, -0.5)
    ax.set_yticks(y, ["Segnali tirati a caso" if k == "a caso" else k[0].upper() + k[1:] for k in q.index])
    ax.set_xticks(x, [COLONNE[k] for k in q.columns], fontsize=8, linespacing=1.05, va="baseline")
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    ax.grid(visible=False)
    ax.spines[:].set_visible(False)
    _fine(fig, dove, "matrice.png", "Ogni tipo di metodo con ogni tipo di budget: quanti vanno in guadagno", "Su 100 metodi, dal 2023 al 7 dicembre 2025, dopo i costi. Chi resta sempre fermo non conta tra i guadagni", 1 - 0.62 / fig.get_figheight())


CORTI = {"Prezzo sopra la media a 200 giorni": "Media 200", "MACD 12-26-9 giornaliero": "MACD", "RSI 14 giornaliero": "RSI", "Supertrend 10/3 giornaliero": "Supertrend", "Nasdaq sopra la media a 200 giorni": "Nasdaq forte", "Dollaro sotto la media a 200 giorni": "dollaro debole",
         "M2 globale in crescita 12 settimane prima": "M2", "Stessa fase dei cicli dell'halving, 90 giorni": "fase dell'halving", "Notizie: titoli più buoni del solito": "notizie buone", "Compra la paura (Fear & Greed basso)": "paura", "MVRV basso rispetto agli ultimi 2 anni": "MVRV basso",
         "VIX in calo da 30 giorni": "VIX in calo", "Twitter più rialzista del solito": "Twitter rialzista"}


def famosi(R: Path, dove: Path) -> None:
    """I metodi più conosciuti, uno per riga: dal 2023 con budget fisso e con la regola scelta guardando solo il 2018-22."""
    d = pd.read_csv(R / "famosi.csv")
    tenere = d.loc[d["metodo"] == "Comprare e tenere", "fisso dal 2023"].iloc[0]
    voci = (("fisso dal 2023", "budget fisso al 100%", GRIGIO), ("scelta solo metodo dal 2023", "regola scelta sul 2018-22 tra quelle che guardano solo il metodo", BLU), ("scelta tutte dal 2023", "regola scelta sul 2018-22 tra tutte", ARANCIO))
    d = d[d["tipo"] != "riferimenti"]
    fig, ax = plt.subplots(figsize=(9, 0.205 * (len(d) + 3 * d["tipo"].nunique()) + 1.6))
    posto, nomi = 0.0, []
    for tipo, x in d.groupby("tipo", sort=False):
        ax.text(-0.012, posto, tipo[0].upper() + tipo[1:], transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=9.5, fontweight="bold")
        for _, q in x.sort_values("fisso dal 2023", ascending=False).iterrows():
            posto -= 1
            v = np.array([1 + q[c] for c, _, _ in voci])
            ax.hlines(posto, v.min(), v.max(), color=GRIGLIA, lw=2.5, zorder=1)
            for w, (_, _, colore), largo in zip(v, voci, (7, 9, 5)):              # se due punti coincidono, quello sotto resta visibile come un anello
                ax.plot(w, posto, "o", color=colore, ms=largo, mec="white", mew=0.8, zorder=3)
            nome = q["metodo"]
            if tipo == "combinazioni classiche":
                for a, b in CORTI.items():
                    nome = nome.replace(a, b)
                nome = nome[0].upper() + nome[1:]
            nomi.append((posto, nome))
        posto -= 2
    for _, nome, colore in voci:
        ax.plot([], [], "o", color=colore, ms=7, label=nome)
    ax.axvline(1, color=GRIGIO, lw=1)
    ax.axvline(1 + tenere, color=INCHIOSTRO, lw=1.5)
    ax.text(1 + tenere, 0.9, f"tenere +{numero(100 * tenere)}%", fontsize=9, ha="center", va="bottom")
    ax.set_xscale("log")
    passi = (0.25, 0.5, 1, 2, 4, 7)
    ax.set_xticks(passi, [("+" if q > 1 else "") + numero(100 * (q - 1)) + "%" for q in passi])
    ax.xaxis.minorticks_off()
    ax.set_yticks([p for p, _ in nomi], [n for _, n in nomi], fontsize=8)
    ax.set_ylim(posto + 1.3, 0.8)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Guadagno dal 2023 al 7 dicembre 2025, dopo i costi")
    H = fig.get_figheight()
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 1 - 0.55 / H), ncol=1, frameon=False, fontsize=9)
    peggio = int((d["scelta solo metodo dal 2023"] < d["fisso dal 2023"] - 1e-6).sum())
    _fine(fig, dove, "famosi.png", f"La regola di budget scelta sul passato peggiora {peggio} metodi su {len(d)}", "Metodi conosciuti, sempre «dentro o fuori»: comprati quando il metodo lo dice, altrimenti senza Bitcoin", 1 - 1.15 / H)


def uso_reale(R: Path, dove: Path) -> None:
    """Seguire chi era in testa: guadagno dal 2023, contro tenere Bitcoin."""
    d = pd.read_csv(R / "uso_reale.csv")
    d = d[(d["scelta"] == "metodo e regola di budget") & (d["criterio"] == "guadagno")]
    meta = pd.read_csv(R / "tenere_bitcoin.csv").set_index("regola").loc["fissa 50%"]
    ordine, quanti = ["3 mesi", "6 mesi", "12 mesi", "24 mesi", "tutto il passato"], (1, 10, 50)
    fig, assi = plt.subplots(1, 2, figsize=(9, 4.6), sharey=True)
    for ax, p in zip(assi, ("dal 2023", "dal 2024")):
        for j, (q, c) in enumerate(zip(quanti, (BLU, ARANCIO, ACQUA))):
            z = d[d["quanti"] == q].set_index("guarda").loc[ordine, f"guadagno {p}"] * 100
            ax.plot(np.arange(5) + (j - 1) * 0.16, z, "o", color=c, ms=9, mec="white", mew=1.5, label={1: "il primo", 10: "i primi 10", 50: "i primi 50"}[q])
        t = d[f"tenere {p}"].iloc[0] * 100
        ax.axhline(t, color=INCHIOSTRO, lw=1.5)
        ax.text(-0.42, t, f"tenere Bitcoin: +{numero(t)}%", ha="left", va="bottom", fontsize=9)
        ax.axhline(m := 100 * meta[f"guadagno {p}"], color=INCHIOSTRO, lw=1.2, ls="--")
        ax.text(-0.42, m, f"tenerne metà: +{numero(m)}%", ha="left", va="bottom", fontsize=9)
        ax.axhline(0, color=GRIGIO, lw=1)
        ax.set_xticks(range(5), ["3 mesi", "6 mesi", "12 mesi", "24 mesi", "tutto"])
        ax.set_xlim(-0.5, 4.5)
        ax.grid(axis="x", visible=False)
        ax.set_title("Dal " + p[4:], loc="left", fontsize=10.5, color=INCHIOSTRO)
        ax.set_xlabel("Quanto passato si guarda per scegliere")
        ax.yaxis.set_major_formatter(lambda v, _: numero(v) + "%")
    assi[0].margins(y=0.09)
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


TEMPO = {"6 mesi": "#84b9f3", "1 anno": "#338ced", "2 anni": "#1b64be", "3 anni": "#0e3d7e"}                    # più passa il tempo, più è scuro
SCELTE = {"tenere Bitcoin": "Tenere Bitcoin", "metà Bitcoin, metà titoli di Stato": "Metà Bitcoin, metà titoli di Stato", "un quarto Bitcoin, il resto titoli di Stato": "Un quarto Bitcoin, il resto titoli di Stato",
          "metà Bitcoin, metà modello a ore, il fermo in titoli di Stato": "Metà Bitcoin, metà modello a ore", "modello a ore di V8, il fermo in titoli di Stato": "Modello a ore, il fermo in titoli di Stato", "i 73 metodi conosciuti, tutto il budget": "I 73 metodi conosciuti"}


def partenze(R: Path, dove: Path) -> None:
    """Quante volte si è in guadagno cominciando in una settimana qualunque, dopo 6 mesi, 1, 2 e 3 anni."""
    d = pd.read_csv(R / "partenze.csv").pivot(index="che cosa", columns="dopo", values="in guadagno").loc[list(SCELTE), list(TEMPO)] * 100
    y = np.arange(len(d))[::-1]
    fig, ax = plt.subplots(figsize=(9, 0.56 * len(d) + 1.8))
    ax.hlines(y, d.min(axis=1), d.max(axis=1), color=GRIGLIA, lw=3, zorder=1)
    for k, c in TEMPO.items():
        ax.plot(d[k], y, "o", color=c, ms=10, mec="white", mew=1.2, label=f"dopo {k}", zorder=3)
        for x, q in zip(d[k], y):
            ax.annotate(numero(x), (x, q), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=8.5)
    ax.axvline(50, color=INCHIOSTRO, lw=1, ls="--")
    ax.set_yticks(y, list(SCELTE.values()))
    ax.set_xlim(48, 102)
    ax.set_ylim(-0.5, len(d) - 0.35)
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(lambda v, _: numero(v) + "%")
    ax.set_xlabel("Partenze finite in guadagno, su 100")
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 1 - 0.55 / fig.get_figheight()), ncol=4, frameon=False, fontsize=9)
    _fine(fig, dove, "partenze.png", "Il tempo conta più della quota", "Quante volte si è in guadagno cominciando in una settimana qualunque dal 2018, fino al 7 dicembre 2025", 1 - 0.85 / fig.get_figheight())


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
    for f in (positivi, abilita, famiglie, matrice, famosi, uso_reale, modello_a_ore, partenze, fortuna):
        f(x.risultati, x.dove)
        print(f.__name__, flush=True)
