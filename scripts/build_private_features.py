"""Variabili derivate dai dati privati (data/private/derivati/, mai nel repository).

Regola point-in-time: ogni riga ha available_at = il massimo delle disponibilità degli ingressi usati;
i cambi H.10 entrano solo quando sono stati pubblicati (merge "asof" su available_at), mai prima.

- premio_coinbase_1h   Coinbase BTC-USD contro Binance BTCUSDT: grezzo e corretto per USDT/USD (Coinbase USDT-USD)
- premio_kimchi_1h     Upbit KRW-BTC contro Coinbase BTC-USD × KRW/USD (H.10 della Fed, con il ritardo di pubblicazione)
- perp_basis_1h        Binance perpetuo: mark/index, perpetuo/spot, funding pagato su 7 e 30 giorni
- iv_rv_1h             DVOL Deribit (volatilità implicita a 30 giorni) meno volatilità realizzata degli ultimi 7/30 giorni
- volatilita_btc_<tf>  volatilità realizzata (20 periodi, annualizzata) e ATR(14) su 1h, 4h, 1d, 1w, 1M (da Coinbase)
- miner_1d             Puell multiple, hashprice (USD per PH/s al giorno), quota fee, emissione giornaliera
- etf_emissione_1d     flussi degli ETF spot USA in BTC contro l'emissione giornaliera dei miner (144 blocchi × sussidio)
- ath_drawdown_1d      massimo storico, drawdown e giorni dal massimo (Coinbase dal 2015; prima il massimo 2013)

Da eseguire OGNI GIORNO dopo i download (passo `features` di daily_update.py).

Uso:  python3 build_private_features.py [--only premio_coinbase,premio_kimchi,perp_basis,iv_rv,volatilita,miner,etf,ath]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from data_store import PRIVATE, PUBLIC, write_private  # noqa: E402

RIGHTS = "derivato da dati di exchange/fornitori senza diritti di ripubblicazione verificati: uso privato"
HOUR = pd.Timedelta(hours=1)
ATH_2013 = (pd.Timestamp("2013-11-30", tz="UTC"), 1163.0)   # massimo 2013 (Bitstamp), prima dei dati Coinbase


def load(rel: str, public: bool = False) -> pd.DataFrame:
    d = pd.read_csv((PUBLIC if public else PRIVATE) / rel)
    for c in ("date", "available_at"):
        d[c] = pd.to_datetime(d[c], utc=True)
    return d.sort_values("date").reset_index(drop=True)


def asof(left: pd.DataFrame, right: pd.DataFrame, cols: list[str], suffix: str = "") -> pd.DataFrame:
    """Per ogni riga di left (già nota a left.available_at) l'ultimo valore di right pubblicato entro quell'istante."""
    r = right.sort_values(["available_at", "date"])[["available_at", "date"] + cols]
    r = r.rename(columns={"available_at": f"available_at{suffix}_src", "date": f"date{suffix}_src"})
    out = pd.merge_asof(left.sort_values("available_at"), r, left_on="available_at",
                        right_on=f"available_at{suffix}_src", direction="backward")
    return out.sort_values("date").reset_index(drop=True)


def premio_coinbase() -> None:
    cb = load("coinbase/btc_usd_1h.csv")[["date", "available_at", "close"]].rename(columns={"close": "coinbase_usd"})
    bn = load("binance/spot_btcusdt_1h.csv")[["date", "available_at", "close"]].rename(columns={"close": "binance_usdt"})
    ut = load("coinbase/usdt_usd_1h.csv")[["date", "close"]].rename(columns={"close": "usdt_usd"})
    m = cb.merge(bn, on="date", suffixes=("", "_bn")).merge(ut, on="date", how="left")
    m["available_at"] = m[["available_at", "available_at_bn"]].max(axis=1)
    m["premio_pct"] = (m["coinbase_usd"] / m["binance_usdt"] - 1) * 100
    m["premio_usdt_corretto_pct"] = (m["coinbase_usd"] / (m["binance_usdt"] * m["usdt_usd"]) - 1) * 100
    m["premio_media_24h_pct"] = m["premio_pct"].rolling(24, min_periods=20).mean()
    out = m[["date", "available_at", "coinbase_usd", "binance_usdt", "usdt_usd", "premio_pct",
             "premio_usdt_corretto_pct", "premio_media_24h_pct"]]
    write_private("derivati/premio_coinbase_1h.csv", out, source="calcolato", category="derivati_crypto",
                  description="Premio Coinbase: BTC-USD Coinbase / BTCUSDT Binance - 1 (%), anche corretto per USDT/USD "
                              "(da 2021-05) e media mobile 24 ore", rights=RIGHTS,
                  availability_rule="fine dell'ora (massimo delle due borse)")


def premio_kimchi() -> None:
    up = load("upbit/krw_btc_1h.csv")[["date", "available_at", "close"]].rename(columns={"close": "upbit_krw"})
    cb = load("coinbase/btc_usd_1h.csv")[["date", "available_at", "close"]].rename(columns={"close": "coinbase_usd"})
    m = up.merge(cb, on="date", suffixes=("", "_cb"))
    m["available_at"] = m[["available_at", "available_at_cb"]].max(axis=1)
    fx = load("fed_board/h10_RXI_N_B_KO.csv", public=True).rename(columns={"value": "krw_per_usd"})
    m = asof(m[["date", "available_at", "upbit_krw", "coinbase_usd"]], fx, ["krw_per_usd"], "_fx")
    m = m.rename(columns={"date_fx_src": "data_cambio_krw"}).drop(columns=["available_at_fx_src"])
    m["premio_kimchi_pct"] = (m["upbit_krw"] / (m["coinbase_usd"] * m["krw_per_usd"]) - 1) * 100
    m["premio_kimchi_media_24h_pct"] = m["premio_kimchi_pct"].rolling(24, min_periods=20).mean()
    write_private("derivati/premio_kimchi_1h.csv", m.dropna(subset=["krw_per_usd"]), source="calcolato",
                  category="derivati_crypto",
                  description="Premio kimchi: Upbit KRW-BTC / (Coinbase BTC-USD x KRW/USD) - 1 (%). Il cambio è l'ultimo "
                              "H.10 già pubblicato (settimanale): include il movimento del won dei giorni di ritardo",
                  rights=RIGHTS, availability_rule="fine dell'ora; cambio H.10 solo dopo la pubblicazione")


def perp_basis() -> None:
    pp = load("binance/perp_btcusdt_1h.csv")[["date", "available_at", "close", "mark_close", "index_close", "premium_close"]]
    sp = load("binance/spot_btcusdt_1h.csv")[["date", "close"]].rename(columns={"close": "spot_close"})
    m = pp.merge(sp, on="date", how="left")
    m["basis_mark_index_pct"] = (m["mark_close"] / m["index_close"] - 1) * 100
    m["perp_vs_spot_pct"] = (m["close"] / m["spot_close"] - 1) * 100
    f = load("binance/funding_btcusdt.csv")
    f = f.set_index("date").sort_index()
    f["funding_7d_pct"] = f["funding_rate"].rolling("7D").sum() * 100
    f["funding_30d_pct"] = f["funding_rate"].rolling("30D").sum() * 100
    f["funding_pct"] = f["funding_rate"] * 100
    f = f.reset_index()
    m = asof(m, f, ["funding_pct", "funding_7d_pct", "funding_30d_pct", "is_estimate"], "_f")
    m = m.drop(columns=["available_at_f_src"]).rename(columns={"date_f_src": "data_ultimo_funding",
                                                                "is_estimate": "funding_stimato"})
    m["funding_annualizzato_30d_pct"] = m["funding_30d_pct"] * 365 / 30
    write_private("derivati/perp_basis_1h.csv", m, source="calcolato", category="derivati_crypto",
                  description="Binance BTCUSDT perpetuo: mark/index - 1, perpetuo/spot - 1 (%), ultimo funding e somma "
                              "dei funding su 7 e 30 giorni (%), annualizzato", rights=RIGHTS,
                  availability_rule="fine dell'ora; funding già regolato")


def _hourly_returns() -> pd.DataFrame:
    cb = load("coinbase/btc_usd_1h.csv")[["date", "available_at", "close"]]
    full = pd.DataFrame({"date": pd.date_range(cb["date"].min(), cb["date"].max(), freq="h")})
    cb = full.merge(cb, on="date", how="left")
    cb["r"] = np.log(cb["close"]).diff()
    return cb


def iv_rv() -> None:
    cb = _hourly_returns()
    ann = np.sqrt(24 * 365) * 100
    cb["rv_7d"] = cb["r"].rolling(168, min_periods=150).std() * ann
    cb["rv_30d"] = cb["r"].rolling(720, min_periods=640).std() * ann
    dv = load("deribit/dvol_btc_1h.csv")[["date", "available_at", "close"]].rename(columns={"close": "dvol"})
    m = dv.merge(cb[["date", "available_at", "rv_7d", "rv_30d"]], on="date", suffixes=("", "_cb"))
    m["available_at"] = m[["available_at", "available_at_cb"]].max(axis=1)
    m["iv_meno_rv30_pt"] = m["dvol"] - m["rv_30d"]
    m["iv_su_rv30"] = m["dvol"] / m["rv_30d"]
    write_private("derivati/iv_rv_1h.csv", m.drop(columns=["available_at_cb"]).dropna(subset=["available_at"]),
                  source="calcolato", category="derivati_crypto",
                  description="DVOL Deribit (IV a 30 giorni, %) contro volatilità realizzata passata a 7 e 30 giorni "
                              "(rendimenti orari Coinbase, annualizzata %): differenza e rapporto", rights=RIGHTS,
                  availability_rule="fine dell'ora (la RV usa solo ore già chiuse)")


PERIODS = {"1h": ("h", 24 * 365), "4h": ("4h", 6 * 365), "1d": ("1D", 365), "1w": ("W-MON", 52), "1M": ("MS", 12)}


def volatilita() -> None:
    cb = load("coinbase/btc_usd_1h.csv")[["date", "open", "high", "low", "close"]].set_index("date")
    last_end = cb.index.max() + HOUR
    for tf, (rule, per_year) in PERIODS.items():
        if tf == "1h":
            b = cb.copy()
            end = b.index + HOUR
        else:
            kw = {"label": "left", "closed": "left"}
            b = cb.resample(rule, **kw).agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
            if tf == "1w":
                b.index = b.index - pd.Timedelta(days=7)   # W-MON con label left: etichetta = lunedì di inizio
            end = pd.DatetimeIndex([i + (pd.DateOffset(months=1) if tf == "1M" else pd.Timedelta(rule if tf != "1w" else "7D"))
                                    for i in b.index])
        b = b[end <= last_end]
        end = end[end <= last_end]
        prev = b["close"].shift()
        tr = pd.concat([b["high"] - b["low"], (b["high"] - prev).abs(), (b["low"] - prev).abs()], axis=1).max(axis=1)
        out = pd.DataFrame({"date": b.index, "available_at": end, "close": b["close"].values})
        out["atr_14"] = tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean().values
        out["atr_14_pct"] = out["atr_14"] / out["close"] * 100
        r = np.log(b["close"]).diff()
        out["rv_20_ann_pct"] = (r.rolling(20, min_periods=18).std() * np.sqrt(per_year) * 100).values
        out["range_pct"] = ((b["high"] - b["low"]) / b["close"] * 100).values
        write_private(f"derivati/volatilita_btc_{tf}.csv", out, source="calcolato", category="prezzi",
                      description=f"BTC {tf} (Coinbase): ATR(14) di Wilder in USD e %, volatilità realizzata su 20 periodi "
                                  "annualizzata (%), escursione della candela (%)", rights=RIGHTS,
                      availability_rule="chiusura della candela")


def _check_weekly_label() -> None:
    """Verifica: la settimana W-MON con label left va rietichettata al lunedì di inizio."""
    idx = pd.date_range("2024-01-01", periods=24 * 14, freq="h", tz="UTC")
    s = pd.Series(1.0, index=idx).resample("W-MON", label="left", closed="left").sum()
    assert (s.index - pd.Timedelta(days=7)).min() <= idx.min()


def subsidy(height: pd.Series) -> pd.Series:
    return 50.0 / (2.0 ** np.floor(height / 210_000))


def miner() -> None:
    br = load("mempool/block_rewards.csv")   # timestamp di mempool dentro la giornata: si riporta al giorno
    br = br.assign(date=br["date"].dt.floor("D")).groupby("date").agg(
        available_at=("available_at", "max"), avg_height=("avg_height", "mean"),
        avg_reward_btc=("avg_reward_btc", "mean"), avg_fees_btc=("avg_fees_btc", "mean")).reset_index()
    hr = load("mempool/hashrate_difficulty_1d.csv")
    m = br.merge(hr, on="date", suffixes=("", "_hr"))
    m["available_at"] = m[["available_at", "available_at_hr"]].max(axis=1)
    # blocchi al giorno attesi dato hashrate e difficoltà (coerente con la stima di hashrate di mempool)
    m["blocchi_giorno"] = m["hashrate_ehs"] * 1e18 * 86400 / (m["difficulty"] * 2 ** 32)
    m["sussidio_btc"] = subsidy(m["avg_height"])
    cb = load("coinbase/btc_usd_1h.csv")
    px = cb.assign(day=cb["date"].dt.floor("D")).groupby("day").agg(prezzo=("close", "last"), ultimo=("date", "max"))
    px = px[px["ultimo"].dt.hour == 23]   # solo giorni completi
    m = m.merge(px[["prezzo"]], left_on="date", right_index=True, how="inner")
    m["available_at"] = m["available_at"].where(m["available_at"] >= m["date"] + pd.Timedelta(days=1),
                                                 m["date"] + pd.Timedelta(days=1))
    m["emissione_btc"] = m["blocchi_giorno"] * m["sussidio_btc"]
    m["emissione_usd"] = m["emissione_btc"] * m["prezzo"]
    m["puell_multiple"] = m["emissione_usd"] / m["emissione_usd"].rolling(365, min_periods=300).mean()
    m["ricavi_usd"] = m["blocchi_giorno"] * m["avg_reward_btc"] * m["prezzo"]
    m["hashprice_usd_ph_giorno"] = m["ricavi_usd"] / (m["hashrate_ehs"] * 1000)
    m["quota_fee_pct"] = m["avg_fees_btc"] / m["avg_reward_btc"] * 100
    out = m[["date", "available_at", "prezzo", "hashrate_ehs", "difficulty", "blocchi_giorno", "sussidio_btc",
             "emissione_btc", "emissione_usd", "puell_multiple", "ricavi_usd", "hashprice_usd_ph_giorno", "quota_fee_pct"]]
    write_private("derivati/miner_1d.csv", out, source="calcolato", category="onchain_miner",
                  description="Puell multiple (emissione in USD / media 365 giorni), hashprice (ricavi dei miner in USD "
                              "per PH/s al giorno), quota delle fee, emissione; blocchi stimati da hashrate e difficoltà",
                  rights=RIGHTS, availability_rule="massimo tra mempool (+2 giorni) e fine giornata del prezzo")


def etf() -> None:
    """Quante volte i flussi netti degli ETF coprono l'emissione nuova. In BTC al prezzo di fine giornata UTC."""
    e = load("etf/flussi_btc_spot_usa.csv")[["date", "available_at", "net_flow_usd"]]
    cb = load("coinbase/btc_usd_1h.csv")
    px = cb.assign(day=cb["date"].dt.floor("D")).groupby("day").agg(prezzo=("close", "last"), ultimo=("date", "max"))
    px = px[px["ultimo"].dt.hour == 23]   # solo giorni completi
    ep = load("eventi/giorni_dal_halving.csv", public=True)[["date", "epoch"]]
    m = e.merge(px[["prezzo"]], left_on="date", right_index=True).merge(ep, on="date")
    m["net_flow_btc"] = m["net_flow_usd"] / m["prezzo"]
    m["emissione_btc"] = 144 * 50 / 2.0 ** m.pop("epoch")
    m["flusso_su_emissione"] = m["net_flow_btc"] / m["emissione_btc"]
    m["net_flow_btc_5_sedute"] = m["net_flow_btc"].rolling(5).sum()
    m["cumulato_btc"] = m["net_flow_btc"].cumsum()
    write_private("derivati/etf_emissione_1d.csv", m, source="calcolato", category="etf_btc",
                  description="Flussi netti degli ETF spot USA in BTC, rapporto con l'emissione giornaliera teorica "
                              "(144 blocchi × sussidio), somma di 5 sedute e cumulato",
                  rights=RIGHTS, availability_rule="quella dei flussi ETF: giorno lavorativo successivo, 12:00 ET (ora non verificata)",
                  pit_status="ora_non_verificata")


def ath() -> None:
    cb = load("coinbase/btc_usd_1h.csv")
    d = cb.assign(day=cb["date"].dt.floor("D")).groupby("day").agg(high=("high", "max"), close=("close", "last"),
                                                                   ultimo=("date", "max"))
    d = d[d["ultimo"].dt.hour == 23].drop(columns="ultimo")
    seed_t, seed_v = ATH_2013
    ath_v = np.maximum.accumulate(np.maximum(d["high"].values, seed_v))
    new_high = d["high"].values >= ath_v
    ath_day = pd.Series(d.index.where(new_high), index=d.index).ffill().fillna(seed_t)
    out = pd.DataFrame({"date": d.index, "available_at": d.index + pd.Timedelta(days=1), "close": d["close"].values,
                        "massimo_storico": ath_v})
    out["drawdown_pct"] = (out["close"] / out["massimo_storico"] - 1) * 100
    out["giorni_dal_massimo"] = (pd.Series(d.index, index=d.index) - ath_day).dt.days.values
    write_private("derivati/ath_drawdown_1d.csv", out, source="calcolato", category="prezzi",
                  description="Massimo storico (massimi orari Coinbase; prima del 2017 vale il massimo 2013 di 1.163 USD), "
                              "drawdown dal massimo (%) e giorni dal massimo", rights=RIGHTS,
                  availability_rule="fine giornata UTC")


TASKS = {"premio_coinbase": premio_coinbase, "premio_kimchi": premio_kimchi, "perp_basis": perp_basis,
         "iv_rv": iv_rv, "volatilita": volatilita, "miner": miner, "etf": etf, "ath": ath}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=",".join(TASKS))
    failed = []
    for name in ap.parse_args().only.split(","):
        print(name)
        try:
            TASKS[name]()
        except FileNotFoundError as e:
            failed.append(name)
            print(f"  ! {name}: manca un ingresso ({e.filename}); eseguire prima i download")
        except Exception as e:
            failed.append(name)
            print(f"  ! errore {name}: {e!r}")
    if failed:
        raise SystemExit(f"falliti: {failed}")


if __name__ == "__main__":
    main()
