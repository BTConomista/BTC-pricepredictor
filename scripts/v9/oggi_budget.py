"""Backtest V9: quanto Bitcoin direbbero di tenere oggi le regole di budget più semplici, per chi Bitcoin lo tiene e basta, e sei metodi conosciuti (lettura.py). È solo una lettura: nessuna regola è stata scelta guardando questi prezzi.

    python scripts/v9/oggi_budget.py                                           # stampa
    python scripts/v9/oggi_budget.py --salva                                   # scrive analysis/backtest-v9/OGGI.md e aggiunge i budget di oggi a dal_vivo.csv

Dati di adesso: candele Bitstamp degli ultimi 231 giorni (quelli messi da parte non si scaricano), Fear & Greed di alternative.me, VIX del Cboe, tono dei giornali di economia della Fed di San Francisco.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import io
import json
import sys
import urllib.request

import giorni as G
import lettura
import numpy as np
import pandas as pd

import modello_ore as M
import previsione as V7

G1, ORA = pd.Timedelta(days=1), pd.Timedelta(hours=1)
HALVING = pd.Timestamp("2024-04-20", tz="UTC")
PEGGIO = 0.161                                                                 # quanto è sceso al massimo nell'anno dopo i rientri del 2015, 2019 e 2022: halving_rientri.csv
TENERE, MEDIE, SITUAZIONI, FAMOSI = (G.BASE / "risultati" / f"{n}.csv" for n in ("tenere_bitcoin", "media_delle_regole", "halving_e_tendenza", "famosi"))
MEDIA = "media delle regole lette ogni giorno"
PAGINA, REGISTRO = G.BASE / "OGGI.md", G.BASE / "dal_vivo.csv"
COSTO = 0.001                                                                  # come nel backtest, per ogni cambio
FONTI = {"paura": "https://api.alternative.me/fng/?limit=3", "vix": "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv", "giornali": "https://www.frbsf.org/wp-content/uploads/news_sentiment_data.xlsx"}


NOMI = {"paura": "Fear & Greed", "vix": "VIX", "giornali": "tono dei giornali di economia"}
VECCHIO = 30 * G1                                                              # un dato più vecchio di così non si usa


def leggi(url: str) -> bytes:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    q = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; research-client/1.0)"})
    with urllib.request.urlopen(q, timeout=60) as r:
        return r.read()


def ore(adesso: pd.Timestamp) -> pd.DataFrame:
    """Le candele orarie chiuse, dalla stessa finestra della previsione V7: comincia dopo i prezzi messi da parte."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    da, righe = adesso.floor("D") - V7.GIORNI_LETTI * G1, []
    if da < V7.MAI_PRIMA:
        raise ValueError("La finestra comprende prezzi messi da parte")
    while da <= adesso:
        righe += json.loads(leggi(f"{V7.URL}?step=3600&limit=1000&start={int(da.timestamp())}"))["data"]["ohlc"]
        da += 1000 * ORA
    x = V7.candele(pd.DataFrame(righe), adesso)
    return x[x.index <= adesso]


def paura(adesso: pd.Timestamp) -> tuple[float, pd.Timestamp]:
    d = json.loads(leggi(FONTI["paura"]))["data"][0]
    return int(d["value"]), pd.Timestamp(int(d["timestamp"]), unit="s", tz="UTC")


def vix(adesso: pd.Timestamp) -> tuple[float, pd.Timestamp]:
    v = pd.read_csv(io.BytesIO(leggi(FONTI["vix"])))
    v = pd.Series(v["CLOSE"].to_numpy(float), pd.to_datetime(v["DATE"], format="%m/%d/%Y", utc=True) + pd.Timedelta(hours=22, minutes=15))
    v = v[v.index <= adesso]
    return float(v.iloc[-1]), v.index[-1]


def giornali(adesso: pd.Timestamp) -> tuple[float, pd.Timestamp]:
    """Il tono di oggi rispetto all'ultimo anno, con gli 8 giorni di ritardo del backtest."""
    g = pd.read_excel(io.BytesIO(leggi(FONTI["giornali"])), sheet_name="Data").dropna()
    g = pd.Series(g["News Sentiment"].to_numpy(float), pd.to_datetime(g["date"], utc=True) + 8 * G1)
    g = g[g.index <= adesso].iloc[-365:]
    return float(g.rank(pct=True).iloc[-1]), g.index[-1] - 8 * G1


def segnali(adesso: pd.Timestamp) -> dict:
    """I prezzi servono per forza; se manca una delle altre fonti, si va avanti senza le sue regole e la pagina lo dice."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    h = ore(adesso)
    x = {"prezzo": float(h["close"].iloc[-1]), "ora": h.index[-1], "chiusure": h["close"][h.index.hour == 0], "modello": float(M.posizioni(h, M.carica()).iloc[-1]), "mancano": []}
    try:
        x["conosciuti"] = lettura.leggi(h.loc[:h.index[h.index.hour == 0][-1]], lettura.storia())
    except ImportError as e:                                                    # senza TA-Lib
        print(f"Metodi conosciuti: non letti ({e})", file=sys.stderr)
    for nome, f in (("paura", paura), ("vix", vix), ("giornali", giornali)):
        try:
            v, quando = f(adesso)
            if not np.isfinite(v) or quando > adesso or adesso - quando > VECCHIO:
                raise ValueError("dato futuro, vecchio o vuoto")
            x |= {nome: v, f"{nome} del": quando}
        except (OSError, ValueError, KeyError, IndexError, ImportError) as e:
            print(f"{NOMI[nome]}: non letto ({type(e).__name__})", file=sys.stderr)
            x["mancano"].append(nome)
    return x


def del_(v: float) -> str:
    """«del 90%», ma «dell'84%»."""
    n = f"{100 * v:.0f}"
    return f"dell'{n}%" if n[0] == "8" or n == "11" else f"del {n}%"


def rientro(x: dict, adesso: pd.Timestamp) -> tuple[pd.Timestamp, float] | None:
    """Quando la regola dell'halving ha ricomprato l'ultima volta (mese 30) e a che prezzo, finché quel giorno è tra le candele lette."""
    t = HALVING + np.ceil(30 * 30.44) * G1
    c = x["chiusure"]
    return (t, float(c[t])) if adesso >= t and t in c.index else None


def quote(x: dict, adesso: pd.Timestamp) -> list[tuple[str, float, str]]:
    """Regola di budget (il nome che ha in tenere_bitcoin.csv), quota di oggi, perché."""
    c = x["chiusure"]
    m50, m200, oscilla = c.iloc[-50:].mean(), c.iloc[-200:].mean(), float(np.log(c).diff().iloc[-30:].std() * np.sqrt(365))
    mesi = (adesso - HALVING) / G1 / 30.44
    d = lambda v: f"{v:,.0f} $".replace(",", ".")  # noqa: E731
    su, r = float(c.iloc[-1] > m200), rientro(x, adesso)
    da = f", rientrata il {r[0]:%d/%m/%Y} a {d(r[1])}: da allora {100 * (x['prezzo'] / r[1] - 1):+.0f}%".replace("-", "−") if r else ""
    o = [("con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)", float(mesi < 18 or mesi >= 30), f"mese {int(mesi)}{da}"),
            ("con la tendenza dei 50 giorni", float(c.iloc[-1] > m50), f"media a {d(m50)}"),
         ("con la tendenza dei 200 giorni", su, f"media a {d(m200)}"),
         ("contro la tendenza dei 200 giorni", 1 - su, f"media a {d(m200)}"),
         ("oscillazioni di Bitcoin al 40% l'anno", min(1.0, 0.40 / oscilla), f"negli ultimi 30 giorni oscilla {del_(oscilla)} l'anno"),
         ("oscillazioni di Bitcoin al 20% l'anno", min(1.0, 0.20 / oscilla), f"negli ultimi 30 giorni oscilla {del_(oscilla)} l'anno")]
    if "vix" in x:
        perche = f"VIX a {x['vix']:.1f}".replace(".", ",")
        o += [("meno budget quando la borsa ha paura (15 diviso VIX)", min(1.0, 15 / x["vix"]), perche), ("solo con VIX sopra 20", float(x["vix"] >= 20), perche)]
    if "paura" in x:
        perche = f"indice a {x['paura']}"
        o += [("Fear & Greed: contro la folla", 1 - x["paura"] / 100, perche), ("Fear & Greed: con la folla", x["paura"] / 100, perche), ("Fear & Greed: compra solo sotto 25, vendi solo sopra 75", float(x["paura"] < 25), perche)]
    if "giornali" in x:
        o.append(("giornali di economia: con il tono", x["giornali"], f"tono migliore {del_(x['giornali'])} dei giorni dell'ultimo anno"))
    return o


def registra(adesso: pd.Timestamp, x: dict, file=REGISTRO) -> None:
    """Aggiunge i budget di oggi, al prezzo di adesso. Una volta al giorno; le righe già scritte non cambiano mai."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    nuovo = not file.exists()
    if not nuovo and pd.read_csv(file)["letto_il"].str[:10].eq(f"{adesso:%Y-%m-%d}").any():
        return
    q = quote(x, adesso)
    q = [(n, v) for n, v, _ in q] + [(MEDIA, np.mean([v for _, v, _ in q])), ("modello a ore di V8", x["modello"]), ("metà Bitcoin, metà modello a ore di V8", 0.5 + x["modello"] / 2), ("fissa 100%", 1.0), ("fissa 50%", 0.5), *x.get("conosciuti", {}).items()]
    with open(file, "a", encoding="utf-8") as f:
        f.writelines((["letto_il,prezzo,regola,budget\n"] if nuovo else []) + [f'{adesso:%Y-%m-%dT%H:%M:%SZ},{x["prezzo"]:.2f},"{n}",{v:.4f}\n' for n, v in q])


def dal_vivo(file=REGISTRO, prezzo: float | None = None) -> tuple[str, pd.Series] | None:
    """Quanto ha reso ogni regola da quando si registra: tra una lettura e l'altra il budget resta quello scritto, ogni cambio costa. Se un giorno manca una fonte, resta il budget di prima. `prezzo`: quello di adesso."""
    if not file.exists():
        return None
    d = pd.read_csv(file)
    b = d.pivot(index="letto_il", columns="regola", values="budget").sort_index().ffill()
    c = d.groupby("letto_il")["prezzo"].first().sort_index()
    r = c.shift(-1).fillna(prezzo or c.iloc[-1]) / c - 1
    return b.index[0], (1 + b.fillna(0).mul(r, axis=0) - COSTO * b.fillna(0).diff().fillna(b.fillna(0)).abs()).prod() - 1


def media(q: list, medie: pd.DataFrame) -> list[str]:
    """Il budget medio, e quanto valeva in passato rispetto a tenere sempre la stessa quota."""
    m = medie[medie["metodo"] == "tenere Bitcoin"].set_index("budget")
    lette, tutte = m[m.index.str.contains("lette ogni giorno")].iloc[0], m[m.index.str.contains("media di tutte")].iloc[0]
    coppia = lambda r, p: f"{100 * r[f'guadagno {p}']:+.0f}% contro {100 * r[f'quota fissa uguale, guadagno {p}']:+.0f}%".replace("-", "−")  # noqa: E731
    return [f"- **La media di queste regole dice {100 * np.mean([v for _, v, _ in q]):.0f}%.** In passato una media così ha reso un po' più di una quota fissa uguale: {coppia(lette, 'dal 2023')} dal 2023, {coppia(lette, 'dal 2024')} dal 2024. Ma queste regole sono state scelte a risultati già visti. Senza scegliere, con tutte e 44 quelle su mercato, notizie e modelli: {coppia(tutte, 'dal 2023')} e {coppia(tutte, 'dal 2024')}."]


def situazione(q: list, storia: pd.DataFrame) -> list[str]:
    """Halving e tendenza oggi, e che cosa ha fatto il prezzo le altre volte che erano così."""
    v = {n: y for n, y, _ in q}
    dentro, sotto = v["con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)"] == 1, v["con la tendenza dei 50 giorni"] == 0 and v["con la tendenza dei 200 giorni"] == 0
    nome = f"halving {'dentro' if dentro else 'fuori'}, prezzo {'sotto le due medie' if sotto else 'sopra almeno una'}"
    s = storia.set_index(["situazione", "dopo_giorni"])
    a, b = s.loc[(nome, 30)], s.loc[(nome, 90)]
    return [f"- **Halving e tendenza:** la regola dell'halving dice {'dentro' if dentro else 'fuori'}, e il prezzo è {'sotto le medie di 50 e di 200 giorni' if sotto else 'sopra almeno una delle medie di 50 e 200 giorni'}. Tra il 2018 e il 2025 è stato così per {a['giorni']:.0f} giorni, in {a['episodi']:.0f} episodi separati. "
            f"Dopo 30 giorni Bitcoin era più su {100 * a['piu_su']:.0f} volte su 100 (un giorno qualunque: {100 * s.loc[('sempre', 30), 'piu_su']:.0f}), dopo 90 giorni {100 * b['piu_su']:.0f} ({100 * s.loc[('sempre', 90), 'piu_su']:.0f}). È un indizio, non una prova: sono solo due cicli, e i mesi dell'halving sono stati scelti conoscendoli già."]


def conosciuti(x: dict, famosi: pd.DataFrame, ora) -> list[str]:
    """La seconda tabella: i metodi conosciuti che si leggono dalle candele. `ora`: la colonna «dal vivo»."""
    f, periodi = famosi.set_index("metodo"), ("2018-22", "dal 2023", "dal 2024", "da Trump in carica")
    pct = lambda v: f"{100 * v:+.0f}%".replace("-", "−")  # noqa: E731
    vivo = bool(ora("fissa 100%"))
    dentro = sum(v > 0.5 for v in x["conosciuti"].values())
    return ["", "## Sei metodi conosciuti", "", f"Sono tra i pochi rimasti in guadagno in ogni periodo dal 2018 al 2025, e si leggono dalle sole candele. Comprano e basta. Adesso **{dentro} su {len(x['conosciuti'])} dicono di stare dentro**.", "",
            "| Metodo | Oggi in Bitcoin | 2018-22 | Dal 2023 | Dal 2024 | Da Trump in carica |" + " Dal vivo |" * vivo, "|---|---|---|---|---|---|" + "---|" * vivo,
            *[f"| {n} | **{100 * q:.0f}%** | " + " | ".join(pct(f.loc[n, f"fisso {p}"]) for p in periodi) + f" |{ora(n)}" for n, q in sorted(x["conosciuti"].items(), key=lambda r: -r[1])], "",
            "- **Quanto fidarsi:** nel passato 17 metodi conosciuti su 73 erano in guadagno in ogni periodo; per caso ce ne sarebbero stati circa 9. È un indizio, non una prova, e dopo averli scelti così il loro passato sembra per forza più bello.", ""]


def pagina(adesso: pd.Timestamp, x: dict, storia: pd.DataFrame, vivo: tuple[str, pd.Series] | None = None, medie: pd.DataFrame | None = None, situazioni: pd.DataFrame | None = None, famosi: pd.DataFrame | None = None) -> str:
    s = storia.set_index("regola")
    pct = lambda v: f"{100 * v:+.0f}%".replace("-", "−")  # noqa: E731
    intero = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731
    righe = ["# Che cosa dicono oggi le regole di budget", "", f"Letto il {adesso:%d/%m/%Y alle %H:%M} UTC, con Bitcoin a {intero(x['prezzo'])} $. Quanta parte del capitale terrebbe in Bitcoin chi segue ogni regola, e quanto avrebbe reso in passato (fino al 07/12/2025, costi dello 0,10% per ogni cambio).", "",
             "| Regola | Oggi in Bitcoin | Perché | Dal 2023 | Dal 2024 |" + (f" Dal vivo, dal {pd.Timestamp(vivo[0]):%d/%m/%Y} |" if vivo else ""), "|---|---|---|---|---|" + "---|" * bool(vivo)]
    ora = lambda n: f" {100 * vivo[1].get(n, np.nan):+.1f}% |".replace("-0.0%", "0.0%").replace("+0.0%", "0.0%").replace("-", "−").replace(".", ",").replace("+nan%", "—") if vivo else ""  # noqa: E731
    for n, q, perche in sorted(quote(x, adesso), key=lambda r: -r[1]):
        righe.append(f"| {n[0].upper() + n[1:]} | **{100 * q:.0f}%** | {perche} | {pct(s.loc[n, 'guadagno dal 2023'])} | {pct(s.loc[n, 'guadagno dal 2024'])} |{ora(n)}")
    t = s.loc["fissa 100%"]
    righe += [f"| Tenere sempre tutto | 100% | | {pct(t['guadagno dal 2023'])} | {pct(t['guadagno dal 2024'])} |{ora('fissa 100%')}", "", f"- **Il modello a ore di V8** adesso tiene in Bitcoin il {100 * x['modello']:.0f}% del capitale.",
              "- **Nessuna di queste regole ha battuto chi tiene in modo convincente.** Dal 2023 nessuna si distingue dalla fortuna. In otto anni l'halving supera uno solo dei due controlli: 5 volte su 100 per caso con il primo, 41 con il più severo. Quando non sono d'accordo tra loro, il passato non basta per scegliere a chi credere.",
              *(media(quote(x, adesso), medie) if medie is not None else []), *(situazione(quote(x, adesso), situazioni) if situazioni is not None else []),
              *([f"- **Questo giro non somiglia ai precedenti.** Da quando la regola dell'halving è rientrata, il {r[0]:%d/%m/%Y}, Bitcoin ha perso il {100 - 100 * x['prezzo'] / r[1]:.0f}%. Le altre tre volte (2015, 2019, 2022), nell'anno dopo il rientro, non era mai sceso più del {100 * PEGGIO:.0f}%."] if (r := rientro(x, adesso)) and x["prezzo"] / r[1] - 1 < -PEGGIO else []),
              *(["- **Dal vivo:** i budget di ogni giorno si scrivono in [`dal_vivo.csv`](dal_vivo.csv) e non si cambiano più. Per una prova servono anni, non mesi: come si giudica è in [`protocollo_dal_vivo.md`](protocollo_dal_vivo.md)."] if vivo else []),
              *[f"- Dati: {letti}." for letti in [", ".join(f"{NOMI[n]} {'fino al' if n == 'giornali' else 'del'} {x[f'{n} del']:%d/%m}" for n in NOMI if n in x)] if letti], *[f"- **Non letto oggi:** {NOMI[n]}. Le sue regole mancano." for n in x.get("mancano", [])], *(conosciuti(x, famosi, ora) if famosi is not None and "conosciuti" in x else [""]), "Come sono state provate: [`README.md`](README.md). È ricerca, non un consiglio di investimento.", ""]
    return "\n".join(righe)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--salva", action="store_true", help="scrive anche analysis/backtest-v9/OGGI.md")
    salva, ora = a.parse_args().salva, pd.Timestamp.now(tz="UTC")
    x = segnali(ora)
    if salva:
        registra(ora, x)
    testo = pagina(ora, x, pd.read_csv(TENERE), dal_vivo(prezzo=x["prezzo"]), pd.read_csv(MEDIE), pd.read_csv(SITUAZIONI), pd.read_csv(FAMOSI))
    if salva:
        PAGINA.write_text(testo, encoding="utf-8")
    print(testo)
