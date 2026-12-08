"""Medie mobili e indicatori derivati per BTC su tutti i timeframe.

Fonte: CoinMarketCap (aggregato di molti exchange; la serie più lunga, dal 2010; 4h e 1h dal 2013).
Ogni riga è una candela CHIUSA: `available_at` = fine della candela, quindi gli indicatori
sono noti solo da quell'istante (nessun dato dal futuro).

Colonne principali (n = 20, 50, 100, 200 e altri periodi usati dai trader):
- sma_n, ema_n: media semplice ed esponenziale delle chiusure;
- vwma_n: media ponderata per il volume (50 e 200);
- dist_sma_n: distanza percentuale del prezzo dalla media (close / sma - 1);
- slope_sma_n: pendenza, variazione % della media nelle ultime 10 candele;
- above_sma_n: 1 se la chiusura è sopra la media;
- cross_50_200: +1 il giorno del golden cross (sma50 supera sma200), -1 il death cross;
- cross_ema_50_200: lo stesso con le medie esponenziali;
- align_50_100_200: +1 se 50 > 100 > 200 (trend rialzista ordinato), -1 se 50 < 100 < 200;
- specifici del giornaliero: mayer_multiple (close / sma200), sma_1400 (~ 200 settimane),
  pi_cycle (sma111 / (2 * sma350): > 1 ha segnato i massimi del 2013, 2017, 2021);
- specifici del settimanale: sma_200 (la "200 week"), banda di supporto del mercato rialzista
  (sma_20 e ema_21 settimanali).

Uso:  python scripts/build_indicators.py
Output: data/btc/indicators/btc_<tf>.csv
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

BTC = Path(__file__).resolve().parent.parent / "data" / "btc"
OUT = BTC / "indicators"
BAR = {"1h": pd.Timedelta(hours=1), "4h": pd.Timedelta(hours=4), "1d": pd.Timedelta(days=1),
       "1w": pd.Timedelta(weeks=1), "1M": None}
PERIODS = [9, 20, 21, 50, 100, 200]
EXTRA = {"1d": [111, 350, 1400], "1w": [], "4h": [], "1h": [], "1M": []}


def load(tf: str) -> pd.DataFrame:
    df = pd.read_csv(BTC / f"coinmarketcap_btcusd_{tf}.csv")
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True)
    df = df.sort_values("open_time").drop_duplicates("open_time").reset_index(drop=True)
    if BAR[tf] is None:  # mensile: la candela finisce all'inizio del mese successivo
        df["available_at"] = df["open_time"] + pd.offsets.MonthBegin(1)
    else:
        df["available_at"] = df["open_time"] + BAR[tf]
    return df.rename(columns={"volume_usd": "volume"})


def crosses(fast: pd.Series, slow: pd.Series) -> pd.Series:
    up = (fast > slow) & (fast.shift() <= slow.shift())
    down = (fast < slow) & (fast.shift() >= slow.shift())
    return up.astype(int) - down.astype(int)


def build(tf: str) -> pd.DataFrame:
    df = load(tf)
    c, v = df["close"], df["volume"]
    out = df[["open_time", "available_at", "open", "high", "low", "close", "volume"]].copy()
    for n in PERIODS + EXTRA[tf]:
        out[f"sma_{n}"] = c.rolling(n, min_periods=n).mean()
        out[f"ema_{n}"] = c.ewm(span=n, adjust=False, min_periods=n).mean()
    for n in (50, 200):
        out[f"vwma_{n}"] = (c * v).rolling(n, min_periods=n).sum() / v.rolling(n, min_periods=n).sum()
    for n in (20, 50, 100, 200):
        s = out[f"sma_{n}"]
        out[f"dist_sma_{n}"] = c / s - 1
        out[f"slope_sma_{n}"] = s.pct_change(10)
        out[f"above_sma_{n}"] = np.where(s.notna(), (c > s).astype(int), np.nan)
    out["cross_50_200"] = crosses(out["sma_50"], out["sma_200"]).where(out["sma_200"].notna(), 0)
    out["cross_ema_50_200"] = crosses(out["ema_50"], out["ema_200"]).where(out["ema_200"].notna(), 0)
    a, b, d = out["sma_50"], out["sma_100"], out["sma_200"]
    out["align_50_100_200"] = np.select([(a > b) & (b > d), (a < b) & (b < d)], [1, -1], 0)
    out.loc[d.isna(), "align_50_100_200"] = np.nan
    if tf == "1d":
        out["mayer_multiple"] = c / out["sma_200"]
        out["dist_sma_1400"] = c / out["sma_1400"] - 1
        out["pi_cycle"] = out["sma_111"] / (2 * out["sma_350"])
    if tf == "1w":
        out["dist_sma_200w"] = c / out["sma_200"] - 1
        out["bull_band_low"] = out[["sma_20", "ema_21"]].min(axis=1)
        out["bull_band_high"] = out[["sma_20", "ema_21"]].max(axis=1)
    return out


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for tf in ["1M", "1w", "1d", "4h"]:  # 1h: si costruisce al bisogno (file molto grande)
        df = build(tf)
        df.to_csv(OUT / f"btc_{tf}.csv", index=False, float_format="%.8g",
                  date_format="%Y-%m-%dT%H:%M:%SZ")
        print(f"{tf}: {len(df):,} candele, {df.shape[1]} colonne -> {OUT / f'btc_{tf}.csv'}")


if __name__ == "__main__":
    main()
