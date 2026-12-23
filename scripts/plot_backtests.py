"""Grafici dei backtest, dai CSV in analysis/backtest/.   Uso:  python scripts/plot_backtests.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

D = Path(__file__).resolve().parent.parent / "analysis" / "backtest"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#9c9c9c"
plt.rcParams.update({"font.size": 13, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "axes.edgecolor": GRID,
                     "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True, "ytick.major.size": 0, "xtick.major.size": 0})


def curves():
    c = pd.read_csv(D / "curve.csv", parse_dates=["t"], index_col="t")
    fig, (a, b) = plt.subplots(2, 1, figsize=(8, 9), sharex=True, height_ratios=[3, 2], layout="constrained")
    items = [("compra e tieni", GRAY, "Compra e tieni"), ("voto di trend", BLUE, "Voto di trend"),
             ("costante stessa esposizione", ORANGE, "Costante, stessa esposizione")]
    for k, col, lab in items:
        a.plot(c[k], color=col, lw=2, label=lab)
        b.plot(100 * (c[k] / np.maximum(c[k].cummax(), 1) - 1), color=col, lw=1.6 if col != GRAY else 1.2)
        a.annotate(f"{c[k].iloc[-1]:.0f}x", (c.index[-1], c[k].iloc[-1]), xytext=(6, 0), textcoords="offset points", va="center", color=INK)
    a.set_yscale("log")
    a.set_yticks([1, 10, 100], ["1x", "10x", "100x"])
    a.minorticks_off()
    a.legend(frameon=False, loc="upper left")
    a.set_title("Il trend ha reso di più, ma non è sceso di meno", loc="left", fontweight="bold", fontsize=15)
    a.set_ylabel("Capitale, scala logaritmica")
    b.set_ylabel("Distanza dal massimo, %")
    fig.savefig(D / "curve.png", dpi=160, facecolor="white")


def rules():
    r = pd.read_csv(D / "regole.csv")
    crit = json.loads((D / "meta.json").read_text())["t_crit_5pct"]
    fam = r.groupby("family")["t"].median().sort_values().index
    fig, a = plt.subplots(figsize=(8, 8.5), layout="constrained")
    g = np.random.default_rng(0)
    for i, f in enumerate(fam):
        x = r.loc[r["family"] == f, "t"]
        a.scatter(x, i + g.uniform(-0.2, 0.2, len(x)), s=64, color=BLUE, alpha=0.75, edgecolor="white", linewidth=1)
        a.plot([x.median()] * 2, [i - 0.34, i + 0.34], color=INK, lw=2.5)
    a.axvline(0, color=MUTED, lw=1)
    a.axvline(crit, color=ORANGE, lw=2)
    a.text(crit - 0.08, -0.75, f"soglia: {crit:.1f}".replace(".", ","), ha="right", va="center", color=INK)
    a.set_yticks(range(len(fam)), [f"{f[0].upper()}{f[1:]} ({(r['family'] == f).sum()})" for f in fam])
    a.set_ylim(-1.1, len(fam) - 0.4)
    a.grid(axis="y", visible=False)
    a.set_xlabel("t dell'alpha di timing (punto = regola, tratto = mediana)", x=0.3)
    fig.suptitle(f"Nessuna delle {len(r)} regole supera la soglia\ncorretta per il numero di tentativi", x=0.02, ha="left", fontweight="bold", fontsize=15)
    fig.savefig(D / "regole.png", dpi=160, facecolor="white")


if __name__ == "__main__":
    curves()
    rules()
