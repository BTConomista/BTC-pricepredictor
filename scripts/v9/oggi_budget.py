"""Backtest V9: quanto Bitcoin direbbero di tenere oggi le regole di budget più semplici, per chi Bitcoin lo tiene e basta. È solo una lettura: nessuna regola è stata scelta guardando questi prezzi.

    python scripts/v9/oggi_budget.py                                           # stampa
    python scripts/v9/oggi_budget.py --salva                                   # scrive analysis/backtest-v9/OGGI.md

Dati di adesso: candele Bitstamp degli ultimi 231 giorni (quelli messi da parte non si scaricano), Fear & Greed di alternative.me, VIX del Cboe, tono dei giornali di economia della Fed di San Francisco.
"""

from __future__ import annotations

import argparse
import io
import json
import urllib.request

import giorni as G
import numpy as np
import pandas as pd

import modello_ore as M
import previsione as V7

G1, ORA = pd.Timedelta(days=1), pd.Timedelta(hours=1)
HALVING = pd.Timestamp("2024-04-20", tz="UTC")
TENERE = G.BASE / "risultati" / "tenere_bitcoin.csv"
PAGINA = G.BASE / "OGGI.md"
FONTI = {"paura": "https://api.alternative.me/fng/?limit=3", "vix": "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv", "giornali": "https://www.frbsf.org/wp-content/uploads/news_sentiment_data.xlsx"}


def leggi(url: str) -> bytes:
    q = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; research-client/1.0)"})
    with urllib.request.urlopen(q, timeout=60) as r:
        return r.read()


def ore(adesso: pd.Timestamp) -> pd.DataFrame:
    """Le candele orarie chiuse, dalla stessa finestra della previsione V7: comincia dopo i prezzi messi da parte."""
    da, righe = adesso.floor("D") - V7.GIORNI_LETTI * G1, []
    if da < V7.MAI_PRIMA:
        raise ValueError("La finestra comprende prezzi messi da parte")
    while da <= adesso:
        righe += json.loads(leggi(f"{V7.URL}?step=3600&limit=1000&start={int(da.timestamp())}"))["data"]["ohlc"]
        da += 1000 * ORA
    x = V7.candele(pd.DataFrame(righe), adesso)
    return x[x.index <= adesso]


def segnali(adesso: pd.Timestamp) -> dict:
    h = ore(adesso)
    c = h["close"][h.index.hour == 0]
    x = {"prezzo": float(h["close"].iloc[-1]), "ora": h.index[-1], "chiusure": c, "modello": float(M.posizioni(h, M.carica()).iloc[-1])}
    d = json.loads(leggi(FONTI["paura"]))["data"][0]
    x |= {"paura": int(d["value"]), "paura del": pd.Timestamp(int(d["timestamp"]), unit="s", tz="UTC")}
    v = pd.read_csv(io.BytesIO(leggi(FONTI["vix"])))
    v = pd.Series(v["CLOSE"].to_numpy(float), pd.to_datetime(v["DATE"], format="%m/%d/%Y", utc=True) + pd.Timedelta(hours=22, minutes=15))
    x |= {"vix": float(v[v.index <= adesso].iloc[-1]), "vix del": v[v.index <= adesso].index[-1]}
    g = pd.read_excel(io.BytesIO(leggi(FONTI["giornali"])), sheet_name="Data").dropna()
    g = pd.Series(g["News Sentiment"].to_numpy(float), pd.to_datetime(g["date"], utc=True) + 8 * G1)      # si usa con 8 giorni di ritardo, come nel backtest
    g = g[g.index <= adesso].iloc[-365:]
    return x | {"giornali": float(g.rank(pct=True).iloc[-1]), "giornali del": g.index[-1] - 8 * G1}


def del_(v: float) -> str:
    """«del 90%», ma «dell'84%»."""
    n = f"{100 * v:.0f}"
    return f"dell'{n}%" if n[0] == "8" or n == "11" else f"del {n}%"


def quote(x: dict, adesso: pd.Timestamp) -> list[tuple[str, float, str]]:
    """Regola di budget (il nome che ha in tenere_bitcoin.csv), quota di oggi, perché."""
    c = x["chiusure"]
    m50, m200, oscilla = c.iloc[-50:].mean(), c.iloc[-200:].mean(), float(np.log(c).diff().iloc[-30:].std() * np.sqrt(365))
    mesi = (adesso - HALVING) / G1 / 30.44
    d = lambda v: f"{v:,.0f} $".replace(",", ".")  # noqa: E731
    su = float(c.iloc[-1] > m200)
    return [("con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)", float(mesi < 18 or mesi >= 30), f"mese {int(mesi)}"),
            ("con la tendenza dei 50 giorni", float(c.iloc[-1] > m50), f"media a {d(m50)}"),
            ("con la tendenza dei 200 giorni", su, f"media a {d(m200)}"),
            ("contro la tendenza dei 200 giorni", 1 - su, f"media a {d(m200)}"),
            ("oscillazioni di Bitcoin al 40% l'anno", min(1.0, 0.40 / oscilla), f"negli ultimi 30 giorni oscilla {del_(oscilla)} l'anno"),
            ("oscillazioni di Bitcoin al 20% l'anno", min(1.0, 0.20 / oscilla), f"negli ultimi 30 giorni oscilla {del_(oscilla)} l'anno"),
            ("meno budget quando la borsa ha paura (15 diviso VIX)", min(1.0, 15 / x["vix"]), f"VIX a {x['vix']:.1f}".replace(".", ",")),
            ("solo con VIX sopra 20", float(x["vix"] >= 20), f"VIX a {x['vix']:.1f}".replace(".", ",")),
            ("Fear & Greed: contro la folla", 1 - x["paura"] / 100, f"indice a {x['paura']}"),
            ("Fear & Greed: con la folla", x["paura"] / 100, f"indice a {x['paura']}"),
            ("Fear & Greed: compra solo sotto 25, vendi solo sopra 75", float(x["paura"] < 25), f"indice a {x['paura']}"),
            ("giornali di economia: con il tono", x["giornali"], f"tono migliore {del_(x['giornali'])} dei giorni dell'ultimo anno")]


def pagina(adesso: pd.Timestamp, x: dict, storia: pd.DataFrame) -> str:
    s = storia.set_index("regola")
    pct = lambda v: f"{100 * v:+.0f}%".replace("-", "−")  # noqa: E731
    intero = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731
    righe = ["# Che cosa dicono oggi le regole di budget", "", f"Letto il {adesso:%d/%m/%Y alle %H:%M} UTC, con Bitcoin a {intero(x['prezzo'])} $. Quanta parte del capitale terrebbe in Bitcoin chi segue ogni regola, e quanto avrebbe reso in passato (fino al 07/12/2025, costi dello 0,10% per ogni cambio).", "",
             "| Regola | Oggi in Bitcoin | Perché | Dal 2023 | Dal 2024 |", "|---|---|---|---|---|"]
    for n, q, perche in sorted(quote(x, adesso), key=lambda r: -r[1]):
        righe.append(f"| {n[0].upper() + n[1:]} | **{100 * q:.0f}%** | {perche} | {pct(s.loc[n, 'guadagno dal 2023'])} | {pct(s.loc[n, 'guadagno dal 2024'])} |")
    t = s.loc["fissa 100%"]
    righe += [f"| Tenere sempre tutto | 100% | | {pct(t['guadagno dal 2023'])} | {pct(t['guadagno dal 2024'])} |", "", f"- **Il modello a ore di V8** adesso tiene in Bitcoin il {100 * x['modello']:.0f}% del capitale.",
              "- **Nessuna di queste regole ha battuto chi tiene in modo distinguibile dalla fortuna.** Quando non sono d'accordo tra loro, il passato non dice a chi credere.",
              f"- Dati: Fear & Greed del {x['paura del']:%d/%m}, VIX del {x['vix del']:%d/%m}, tono dei giornali fino al {x['giornali del']:%d/%m}.", "", "Come sono state provate: [`README.md`](README.md). È ricerca, non un consiglio di investimento.", ""]
    return "\n".join(righe)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--salva", action="store_true", help="scrive anche analysis/backtest-v9/OGGI.md")
    salva, ora = a.parse_args().salva, pd.Timestamp.now(tz="UTC")
    testo = pagina(ora, segnali(ora), pd.read_csv(TENERE))
    if salva:
        PAGINA.write_text(testo, encoding="utf-8")
    print(testo)
