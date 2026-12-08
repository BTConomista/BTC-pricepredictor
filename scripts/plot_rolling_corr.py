"""Grafico della correlazione mobile a 52 settimane (da analysis/rolling52_principali.csv).

Uso:  python scripts/plot_rolling_corr.py   (dopo explore_correlations.py)
"""
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

A = Path(__file__).resolve().parent.parent / "analysis"
NAMES = {"yahoo/_NDX.csv": "Nasdaq 100", "yahoo/GC_F.csv": "Oro", "yahoo/DX-Y.NYB.csv": "Dollaro (DXY)",
         "fred/DGS10.csv": "Treasury 10 anni (variazione del rendimento)"}

r = pd.read_csv(A / "rolling52_principali.csv", parse_dates=["date"]).set_index("date")
r = r[r.index >= "2014-01-01"]
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#cccccc", "xtick.color": "#666666",
                     "ytick.color": "#666666"})
fig, axs = plt.subplots(2, 2, figsize=(10, 6.4), sharex=True, sharey=True)
for ax, (f, n) in zip(axs.flat, NAMES.items()):
    ax.axhspan(-0.27, 0.27, color="#efefef", zorder=0, lw=0)
    ax.axhline(0, color="#999999", lw=0.8, zorder=1)
    ax.plot(r.index, r[f], color="#257de0", lw=2, zorder=2)
    ax.set_title(n, loc="left", color="#191919", fontsize=11)
    ax.set_ylim(-0.7, 0.7)
    ax.grid(axis="y", color="#eeeeee", lw=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
fig.suptitle(f"Correlazione mobile a 52 settimane con BTC (rendimenti settimanali), 2014 – {r.index[-1]:%m/%Y}",
             x=0.01, ha="left", color="#191919", fontsize=12)
fig.text(0.01, 0.01, "Fascia grigia: |r| < 0,27, compatibile con il caso su 52 settimane. "
         "Ultimi 12 mesi esclusi (holdout). Fonti: CoinMarketCap, Yahoo, FRED.", color="#666666", fontsize=8.5)
fig.tight_layout(rect=(0, 0.03, 1, 0.95))
fig.savefig(A / "correlazione_mobile_52s.png", dpi=200, facecolor="white")
print(A / "correlazione_mobile_52s.png")
