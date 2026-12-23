"""Grafici del Backtest V3. Uso: python scripts/v3/grafici_v3.py --dati D   (D serve solo per la linea del prezzo)"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import condizioni as K  # noqa: E402
import grafici as G2  # noqa: E402  (stile e colori di V2)
import matplotlib.dates as md  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import cicli as CI  # noqa: E402
import dati  # noqa: E402
import verifiche as W  # noqa: E402

BASE, R = K.BASE, K.BASE / "risultati"
BLU, ARANCIO, GRIGIO = G2.BLU, G2.ARANCIO, G2.GRIGIO
NOMI = {1: "1 giorno", 3: "3 giorni", 7: "1 settimana", 14: "2 settimane", 30: "1 mese", 60: "2 mesi", 90: "3 mesi", 180: "6 mesi", 365: "1 anno"}


def promesse():
    r = pd.read_csv(R / "regole_giudizio.csv")
    r = r[(r["condizioni"] == 2) & (r["finestra"] == "tutto il passato")].set_index("h")
    fig, ax = plt.subplots(figsize=(7.2, 5.4))
    y = np.arange(len(r))[::-1]
    ax.hlines(y, 100 * r["azzeccate"], 100 * r["promesse"], color=G2.GRIGLIA, lw=3)
    ax.plot(100 * r["promesse"], y, "o", color=ARANCIO, ms=9, mec="white", mew=1.4, label="promesso: quanto azzeccavano nel passato")
    ax.plot(100 * r["azzeccate"], y, "o", color=BLU, ms=9, mec="white", mew=1.4, label="realtà: quanto hanno azzeccato dopo")
    ax.plot(100 * r["sempre_su"], y, "|", color=G2.INCHIOSTRO, ms=16, mew=2, label="dire sempre «su»")
    ax.axvline(70, color=GRIGIO, lw=1)
    ax.set_yticks(y, [NOMI[h] for h in r.index])
    ax.set(xlim=(40, 95), xlabel="Previsioni giuste, % (linea grigia = 70%)")
    ax.grid(axis="y", visible=False)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.92), ncol=1, frameon=False, fontsize=9)
    G2.titolo(fig, "Le regole tecniche promettono il 70% e non lo mantengono", "Le migliori coppie di condizioni, riscelte ogni trimestre e provate nel trimestre dopo, 2017-2025")
    fig.tight_layout(rect=(0, 0.03, 1, 0.80))
    fig.savefig(BASE / "promesse.png", dpi=160)


def ciclo(d: pd.DataFrame):
    c, t = d["close"], d.index
    p = CI.analogo(np.log(c.to_numpy()), t, 180)
    ev = [e for e in W.crolli(np.log(c.to_numpy()), 0.75)[0] if t[e[0]] >= pd.Timestamp("2013-06-01", tz="UTC")]
    fig, ax = plt.subplots(figsize=(9, 5.4))
    m = t >= pd.Timestamp("2013-01-01", tz="UTC")
    ax.semilogy(t[m], c[m], color=G2.INCHIOSTRO, lw=1.2)
    giu = (p < 0) & (t >= pd.Timestamp("2017-01-01", tz="UTC"))
    bordi = np.flatnonzero(np.diff(np.r_[0, giu.astype(int), 0]))
    for i, (a, b) in enumerate(zip(bordi[::2], bordi[1::2])):
        ax.axvspan(t[a], t[b - 1], color=ARANCIO, alpha=0.22, lw=0, label="la regola dice «giù» a 6 mesi (dal 2017)" if i == 0 else None)
    for e, (nome, col, su) in ((0, ("massimo prima di un crollo oltre il 75%", BLU, 1)), (1, ("minimo del crollo", "#00b894", -1))):
        x = [v[e] for v in ev]
        ax.plot(t[x], c.iloc[x], "o", color=col, ms=9, mec="white", mew=1.4, label=nome)
        for i in x:
            ax.annotate(f"{t[i] - pd.Timedelta(days=1):%m/%Y}", (t[i], c.iloc[i]), xytext=(0, 11 * su), textcoords="offset points", ha="center", va="bottom" if su > 0 else "top", fontsize=8.5)
    for h in K.HALVING:
        ax.axvline(h, color=GRIGIO, lw=1, ls=(0, (4, 3)), label="halving" if h == K.HALVING[0] else None)
    ax.set(ylim=(8, 400_000), ylabel="BTC/USD, chiusura (scala logaritmica)")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:,.0f}".replace(",", "."))
    ax.xaxis.set_major_locator(md.YearLocator())
    ax.xaxis.set_major_formatter(md.DateFormatter("%Y"))
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.92), ncol=2, frameon=False, fontsize=9)
    G2.titolo(fig, "L'unico schema che regge è il ciclo di quattro anni", "Massimi distanti 1.473 e 1.423 giorni, minimi 1.431 e 1.437. Ma i cicli completi sono solo tre")
    fig.tight_layout(rect=(0, 0.03, 1, 0.83))
    fig.savefig(BASE / "ciclo.png", dpi=160)


def orizzonti():
    r = pd.read_csv(R / "cicli_direzione.csv")
    r = r[(r["regola"] == "stessa fase dei cicli passati") & (r["h"] <= 365)]
    fig, ax = plt.subplots(figsize=(7.2, 5))
    y = np.arange(len(r))[::-1]
    ax.hlines(y, 100 * r["sempre_su"], 100 * r["azzeccate"], color=G2.GRIGLIA, lw=3)
    ax.plot(100 * r["sempre_su"], y, "o", color=ARANCIO, ms=9, mec="white", mew=1.4, label="dire sempre «su»")
    ax.plot(100 * r["azzeccate"], y, "o", color=BLU, ms=9, mec="white", mew=1.4, label="fase del ciclo")
    for k, v, b, n in zip(y, r["azzeccate"], r["sempre_su"], r["n_indip"]):
        ax.annotate(f"{100 * v:.0f}%  ({n} previsioni indipendenti)", (100 * max(v, b), k), xytext=(9, 0), textcoords="offset points", va="center", fontsize=9)
    ax.axvline(70, color=GRIGIO, lw=1)
    ax.set_yticks(y, [NOMI[h] for h in r["h"]])
    ax.set(xlim=(50, 108), ylim=(-0.6, len(r) - 0.4), xlabel="Previsioni giuste 2017-2025, % (linea grigia = 70%)", xticks=range(50, 101, 10))
    ax.grid(axis="y", visible=False)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.90), ncol=2, frameon=False, fontsize=9)
    G2.titolo(fig, "Dai 3 mesi in su la fase del ciclo arriva al 70%", "«Com'è andata nello stesso punto dei cicli passati?» A un mese non aiuta")
    fig.tight_layout(rect=(0, 0.04, 1, 0.84))
    fig.savefig(BASE / "fase_ciclo.png", dpi=160)


def forza():
    r = pd.read_csv(R / "dopo_segnale_forza.csv")
    r = r[(r["h"] == 14) & r["periodo"].isin([n for n, *_ in W.TRATTI])]
    fig, ax = plt.subplots(figsize=(7.2, 5))
    y = np.arange(len(r))[::-1]
    ax.hlines(y, 100 * r["sempre_su"], 100 * r["azzeccate"], color=G2.GRIGLIA, lw=3)
    ax.plot(100 * r["sempre_su"], y, "o", color=ARANCIO, ms=9, mec="white", mew=1.4, label="dire sempre «su»")
    ax.plot(100 * r["azzeccate"], y, "o", color=BLU, ms=9, mec="white", mew=1.4, label="solo quando il segnale è acceso")
    for k, v, g, n in zip(y, r["azzeccate"], r["giorni"], r["indipendenti"]):
        ax.annotate(f"{100 * v:.0f}%  ({g} giorni, {n} episodi)", (100 * v, k), xytext=(9, 0), textcoords="offset points", va="center", fontsize=9)
    ax.axvline(70, color=GRIGIO, lw=1)
    ax.set_yticks(y, r["periodo"])
    ax.set(xlim=(45, 100), ylim=(-0.6, len(r) - 0.4), xlabel="Prezzo più alto dopo 2 settimane, % (linea grigia = 70%)")
    ax.grid(axis="y", visible=False)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.90), ncol=2, frameon=False, fontsize=9)
    G2.titolo(fig, "Sul breve il candidato migliore è la forza del prezzo", "Chiusura oltre 2 deviazioni standard sopra la media a 50 giorni: si accende 1 giorno su 7")
    fig.tight_layout(rect=(0, 0.04, 1, 0.84))
    fig.savefig(BASE / "forza.png", dpi=160)


def fasce():
    f = sorted((BASE / "prospettico" / "previsioni").glob("*.jsonl"))
    if not f:
        return
    q = [x for x in map(json.loads, f[0].read_text().splitlines()) if x["experiment_id"] == "V3-D-fasce70"]
    p0, x = q[0]["origin_price_usd"], np.arange(len(q))
    fig, ax = plt.subplots(figsize=(7.2, 5))
    a, b = (np.array([z["forecast"][k] for z in q]) / 1000 for k in ("fascia_da_usd", "fascia_a_usd"))
    s, u = (np.array([z["forecast"][k] for z in q]) / 1000 for k in ("non_tocca_sotto_usd", "non_tocca_sopra_usd"))
    ax.vlines(x, a, b, color=BLU, lw=12, label="chiude qui dentro: 70%")
    ax.plot(x, s, "_", color=ARANCIO, ms=26, mew=3, label="non lo tocca nel frattempo: 70% per ciascun livello")
    ax.plot(x, u, "_", color=ARANCIO, ms=26, mew=3)
    for i in x:
        ax.annotate(f"{b[i]:.1f}".replace(".", ","), (i, max(b[i], u[i])), xytext=(0, 6), textcoords="offset points", ha="center", va="bottom", fontsize=8.5)
        ax.annotate(f"{a[i]:.1f}".replace(".", ","), (i, min(a[i], s[i])), xytext=(0, -6), textcoords="offset points", ha="center", va="top", fontsize=8.5)
    ax.axhline(p0 / 1000, color=GRIGIO, lw=1)
    ax.set_xticks(x, [f"{NOMI[z['horizon_days']]}\n{pd.Timestamp(z['target_at_utc']) - pd.Timedelta(days=1):%d/%m/%y}" for z in q])
    ax.set(ylabel="Migliaia di dollari", xlim=(-0.5, len(q) - 0.5))
    ax.margins(y=0.1)
    ax.grid(axis="x", visible=False)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.01, 0.92), ncol=1, frameon=False, fontsize=9, markerscale=0.5)
    G2.titolo(fig, f"Fasce vere 7 volte su 10, dalla chiusura del {pd.Timestamp(f[0].stem):%d/%m/%Y}", f"Partenza {p0:,.0f} $. I numeri sono gli estremi della barra blu".replace(",", "."))
    fig.tight_layout(rect=(0, 0.03, 1, 0.83))
    fig.savefig(BASE / "fasce_70.png", dpi=160)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--dati", type=Path, required=True)
    x = a.parse_args()
    promesse()
    ciclo(dati.carica(x.dati))
    orizzonti()
    forza()
    fasce()
