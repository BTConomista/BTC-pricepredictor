"""Backtest V7, D: il ciclo di 4 anni nella borsa USA dal 1926 (25 elezioni di metà mandato), in Bitcoin e in Litecoin."""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import io
import urllib.request
import zipfile
from pathlib import Path

import comune as C
import numpy as np
import pandas as pd

URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip"
ANNI4 = 1461
HALVING = {"Bitcoin": ("2012-11-28", "2016-07-09", "2020-05-11", "2024-04-20"), "Litecoin": ("2015-08-25", "2019-08-05", "2023-08-02")}


def borsa(zip_grezzo: bytes | None = None) -> pd.Series:
    """Logaritmo del rendimento totale della borsa USA (Mkt-RF + RF), un valore per seduta. Dati: Kenneth R. French Data Library."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    if zip_grezzo is None:
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
            zip_grezzo = r.read()
    z = zipfile.ZipFile(io.BytesIO(zip_grezzo))
    righe = [r.split(",") for r in z.read(z.namelist()[0]).decode("latin1").splitlines() if r[:8].isdigit() and r[:8] < C.FINE.replace("-", "")]
    return pd.Series([np.log1p((float(r[1]) + float(r[4])) / 100) for r in righe], pd.to_datetime([r[0] for r in righe]))


def elezione(anno: int) -> pd.Timestamp:
    """Primo martedì dopo il primo lunedì di novembre."""
    p = pd.Timestamp(year=anno, month=11, day=1)
    return p + pd.Timedelta(days=(0 - p.dayofweek) % 7 + 1)


def somma(r: pd.Series, da: pd.Timestamp, giorni: int) -> float:
    """Rendimento logaritmico tra la fine di `da` e `giorni` dopo (negativi: prima). NaN se la finestra non è tutta nei dati."""
    a, b = sorted((da, da + pd.Timedelta(days=giorni)))
    if a < r.index[0] - pd.Timedelta(days=5) or b > r.index[-1] + pd.Timedelta(days=5):
        return np.nan
    return float(r[(r.index > a) & (r.index <= b)].sum())


def segno(x: np.ndarray, giri: int = 99_999) -> float:
    """p a una coda: quante volte, cambiando segno a caso ciclo per ciclo, la media è almeno quella vera."""
    g = np.random.default_rng(C.SEME)
    return float((1 + ((g.choice([-1.0, 1.0], (giri, len(x))) @ x) >= x.sum() - 1e-12).sum()) / (giri + 1))


def dopo_le_elezioni(r: pd.Series, sposta: int = 0) -> pd.DataFrame:
    """Per ogni metà mandato: i 365 giorni dopo, e la media degli altri tre anni dello stesso ciclo (il primo prima, gli altri due dopo)."""
    tab = []
    for a in range(1926, 2027, 4):
        e = elezione(a) + pd.Timedelta(days=sposta)
        dopo, prima = somma(r, e, 365), somma(r, e, -365)
        altri = [prima, somma(r, e + pd.Timedelta(days=365), 365), somma(r, e + pd.Timedelta(days=730), 365)]
        tab.append({"anno": a, "dopo": dopo, "prima": prima, "altri": np.mean(altri) if np.isfinite(altri).sum() == 3 else np.nanmean(altri) if np.isfinite(altri).any() else np.nan})
    return pd.DataFrame(tab).dropna(subset=["dopo", "altri"])


def prova(r: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    x = dopo_le_elezioni(r)
    tab = []
    for nome, q in (("1926-2025", x), ("prima del 1976", x[x["anno"] < 1976]), ("dal 1976", x[x["anno"] >= 1976])):
        d = (q["dopo"] - q["altri"]).to_numpy()
        tab.append({"periodo": nome, "cicli": len(q), "dopo_medio": np.expm1(q["dopo"].mean()), "altri_anni_medio": np.expm1(q["altri"].mean()), "dopo_positivi": (q["dopo"] > 0).mean(), "p": segno(d)})
        v = q.dropna(subset=["prima"])
        resto = (v["dopo"] + 3 * v["altri"] - v["prima"]) / 3
        tab.append({"periodo": f"{nome}, anno prima delle elezioni", "cicli": len(v), "dopo_medio": np.expm1(v["prima"].mean()), "altri_anni_medio": np.expm1(resto.mean()), "dopo_positivi": (v["prima"] > 0).mean(), "p": segno((resto - v["prima"]).to_numpy())})
    fasi = pd.DataFrame([{"giorni_di_spostamento": s, "vantaggio": float((y := dopo_le_elezioni(r, s))["dopo"].mean() - y["altri"].mean())} for s in range(-720, 721, 30)])
    fasi["posto_dello_zero"] = int((fasi["vantaggio"] >= fasi.loc[fasi["giorni_di_spostamento"] == 0, "vantaggio"].iloc[0]).sum())
    natale = []
    for h in (90, 180, 365):
        m = [somma(r, pd.Timestamp(a, 12, 28), h) for a in range(1926, 2026, 4)]
        t = [somma(r, pd.Timestamp(a, 12, 28), h) for a in range(1926, 2026) if a % 4 != 2]
        m, t = np.array(m), np.array(t)
        natale.append({"mercato": "borsa USA", "giorni": h, "casi": int(np.isfinite(m).sum()), "saliti": float((m[np.isfinite(m)] > 0).mean()), "medio": float(np.expm1(np.nanmean(m))),
                       "saliti_altri_anni": float((t[np.isfinite(t)] > 0).mean()), "medio_altri_anni": float(np.expm1(np.nanmean(t)))})
    return pd.DataFrame(tab), fasi, pd.DataFrame(natale)


def cripto(btc: pd.Series, ltc: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Bitcoin dal 28 dicembre degli anni di metà mandato; e Litecoin contro Bitcoin nell'anno prima e dopo ogni halving."""
    lb, ll = np.log(btc), np.log(ltc)
    passo = lambda s, a, b: float(s.asof(b) - s.asof(a)) if a >= s.index[0] and b <= s.index[-1] else np.nan  # noqa: E731
    n = []
    for h in (90, 180, 365):
        for a in range(2011, 2025):
            q = pd.Timestamp(a, 12, 28, tz="UTC")
            n.append({"anno": a, "giorni": h, "meta_mandato": a % 4 == 2, "rendimento": np.expm1(passo(lb, q, q + pd.Timedelta(days=h)))})
    H = []
    for chi, date in HALVING.items():
        for x in date:
            q, g = pd.Timestamp(x, tz="UTC"), pd.Timedelta(days=365)
            H.append({"halving_di": chi, "data": x, "bitcoin_anno_prima": np.expm1(passo(lb, q - g, q)), "bitcoin_anno_dopo": np.expm1(passo(lb, q, q + g)),
                      "litecoin_anno_prima": np.expm1(passo(ll, q - g, q)), "litecoin_anno_dopo": np.expm1(passo(ll, q, q + g))})
    return pd.DataFrame(n), pd.DataFrame(H)


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    r = borsa()
    x, fasi, natale = prova(r)
    b = C.raggruppa(C.orario(), "D")["close"]
    n, H = cripto(b, C.mercato("LTC-USD")["close"])
    m = n[n["meta_mandato"]].dropna()
    t = n[~n["meta_mandato"]].dropna()
    natale = pd.concat([natale, pd.DataFrame([{"mercato": "Bitcoin", "giorni": h, "casi": int((m["giorni"] == h).sum()), "saliti": (m.loc[m["giorni"] == h, "rendimento"] > 0).mean(), "medio": np.expm1(np.log1p(m.loc[m["giorni"] == h, "rendimento"]).mean()),
                        "saliti_altri_anni": (t.loc[t["giorni"] == h, "rendimento"] > 0).mean(), "medio_altri_anni": np.expm1(np.log1p(t.loc[t["giorni"] == h, "rendimento"]).mean())} for h in (90, 180, 365)])], ignore_index=True)
    cicli = np.expm1(dopo_le_elezioni(r).set_index("anno")).reset_index()
    for nome, y in (("secolo_elezioni", x), ("secolo_cicli", cicli), ("secolo_fasi", fasi), ("secolo_28_dicembre", natale), ("secolo_bitcoin", n), ("halving_litecoin", H)):
        y.to_csv(out / f"{nome}.csv", index=False)
    print(len(r), "sedute dal", r.index[0].date(), "al", r.index[-1].date())


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    main(a.parse_args().out)
