"""Backtest V9: altri modi di ragionare sul budget, aggiunti dopo il protocollo.

Accumulo: 100 euro il primo di ogni mese. Quanti metterne subito in Bitcoin e quanti tenerne da parte lo dicono le stesse regole su mercato, ciclo, modelli, notizie e sentiment di contesto.py; quello che si è comprato non si vende più. Così ogni regola spende gli stessi soldi e si confronta con il versamento fisso.
Leva: usare più del 100% del capitale quando il metodo è convinto, con gli interessi sulla parte presa in prestito.
Due salvadanai: una parte del capitale compra Bitcoin e lo tiene, il resto segue il modello a ore di V8. Ogni quattro settimane si rimettono nelle proporzioni di partenza.
Anno per anno: i metodi conosciuti con tutto il budget, e con tutte le regole chi tiene e il modello a ore. Una settimana conta nell'anno in cui comincia.
Halving e tendenza: che cosa ha fatto il prezzo dopo i giorni in cui le due regole erano d'accordo o in disaccordo.
Media delle regole: invece di sceglierne una, il budget medio di tutte quelle che guardano mercato, notizie e modelli.
Partenze: quante volte si è in guadagno dopo 6 mesi, 1, 2 e 3 anni cominciando in una settimana qualunque, non solo nel 2023 o nel 2024.
Tutti i periodi: quanti metodi conosciuti sono in guadagno in ognuno dei cinque periodi, con ogni regola di budget, e quanti lo sarebbero con i segnali spostati nel tempo.
In testa: che cosa sceglie davvero «ogni mese la regola che finora ha reso di più».

    python scripts/v9/altre_idee.py --v8 CARTELLA --lavoro CARTELLA
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from pathlib import Path

import conto as M
import contesto as X
import famosi
import giorni as G
import numpy as np
import pandas as pd
import rapporto
import tutti_i_budget as E

B, G1 = G.B, pd.Timedelta(days=1)
INIZI = {"2018": "2018-01-01", "2023": "2023-01-01", "2024": "2024-01-01", "dopo l'elezione di Trump": "2024-12-01", "con Trump in carica": "2025-02-01"}
FINESTRA = 36                                                                  # mesi: quanto dura ogni accumulo nella prova su partenze diverse
PARTI = (0, 0.10, 0.25, 0.50, 0.75, 1)                                         # due salvadanai: quanto capitale tiene Bitcoin e basta
LETTE = ("con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)", "con la tendenza dei 50 giorni", "con la tendenza dei 200 giorni", "contro la tendenza dei 200 giorni", "oscillazioni di Bitcoin al 40% l'anno", "oscillazioni di Bitcoin al 20% l'anno", "meno budget quando la borsa ha paura (15 diviso VIX)", "solo con VIX sopra 20",
         "Fear & Greed: contro la folla", "Fear & Greed: con la folla", "Fear & Greed: compra solo sotto 25, vendi solo sopra 75", "giornali di economia: con il tono")                                       # quelle che oggi_budget.py legge ogni giorno, scelte a risultati già visti
OGNUNO = ("2018-22", "dal 2023", "dal 2024", "dall'elezione di Trump", "da Trump in carica")
DURATE = {"6 mesi": 26, "1 anno": 52, "2 anni": 104, "3 anni": 156}           # settimane
DOPO, PAUSA = (7, 30, 90, 180), 30                                             # giorni guardati dopo; con un buco più lungo di così è un altro episodio
LEVE, PRESTITO = (1, 1.5, 2, 3, 5), 0.10                                       # quante volte la posizione del metodo; interesse annuo sulla parte presa in prestito


def prezzi(b: B.Banco, prima: int = 400) -> pd.Series:
    """Prezzo alle 00:00 UTC, dal 2017 per le medie."""
    return b.ore["close"].reindex(pd.date_range(B.DA - prima * G1, B.FINE, freq="D")).ffill()


def regole(b: B.Banco, lavoro: Path) -> dict[str, np.ndarray]:
    """Nome -> quota del denaro disponibile da mettere in Bitcoin, ogni giorno alle 00:00."""
    nomi, su, _, _ = X.carica(lavoro)
    o = {"accumulo: sempre tutto subito (versamento fisso)": np.ones(G.T)}
    S = prezzi(b)
    v = lambda x: np.asarray(x, float)[400:400 + G.T]  # noqa: E731
    giu, media = v(1 - S / S.rolling(365).max()), v(S < S.rolling(200).mean())
    for q in (0.10, 0.20, 0.30, 0.50):
        o[f"accumulo: aspetta un calo del {q:.0%} dal massimo di un anno"] = giu >= q
    o["accumulo: metà subito, tutto dopo un calo del 20%"] = np.where(giu >= 0.20, 1, 0.5)
    o["accumulo: metà subito, tutto sotto la media a 200 giorni"] = np.where(media > 0, 1, 0.5)
    o["accumulo: metà subito, il resto resta da parte"] = np.full(G.T, 0.5)
    return o | {n: su[:, i].astype(float) for i, n in enumerate(nomi)}


def accumula(quote: np.ndarray, prezzo: np.ndarray, fine: float, cassa: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """quote: mesi x regole (quota del denaro disponibile da investire); prezzo: mesi. Rende quanto vale tutto alla fine per ogni euro versato, e la quota media rimasta ferma."""
    n, k = quote.shape
    soldi, btc, ferma = np.zeros(k), np.zeros(k), np.zeros(k)
    for m in range(n):
        soldi = soldi * (1 if cassa is None or m == 0 else cassa[m - 1]) + 1
        x = quote[m] * soldi
        btc, soldi = btc + x * (1 - E.COSTO) / prezzo[m], soldi - x
        ferma += soldi / (soldi + btc * prezzo[m]) / n
    return (soldi * (1 if cassa is None else cassa[n - 1]) + btc * fine) / n, ferma


def accumulo(b: B.Banco, lavoro: Path) -> pd.DataFrame:
    """Guadagno sui soldi versati, per ogni regola e partenza; quante volte batte il versamento fisso partendo in ogni mese dal 2018 al 2022; quante volte ci riesce la stessa regola con le date spostate."""
    R, giorni = regole(b, lavoro), pd.date_range(B.DA, B.FINE, freq="D")
    Q, p = np.column_stack(list(R.values())), prezzi(b).to_numpy(float)[400:]
    mesi = np.flatnonzero(giorni[:-1].day == 1)
    rende = np.cumprod(np.r_[1, np.repeat((1 + E.cassa()) ** (1 / 7), 7)])
    o = pd.DataFrame({"gruppo": [n.split(": ", 1)[0] for n in R], "regola": [n.split(": ", 1)[1] for n in R]})
    giri = np.arange(7, G.T, 7)
    for nome, da in INIZI.items():
        m = mesi[giorni[mesi] >= pd.Timestamp(da, tz="UTC")]
        titoli = np.r_[rende[m[1:]], rende[-1]] / rende[m]
        o[f"guadagno dal {nome}" if nome[0] == "2" else f"guadagno {nome}"], ferma = accumula(Q[m], p[m], p[-1])
        o.iloc[:, -1] -= 1
        o[f"con titoli di Stato {nome}"] = accumula(Q[m], p[m], p[-1], titoli)[0] - 1
        if nome in ("2018", "2023"):
            o[f"fermo in media {nome}"] = ferma
            finti = np.stack([accumula(Q[(m - g) % G.T], p[m], p[-1])[0] for g in giri])
            vero = o[f"guadagno dal {nome}"].to_numpy() + 1
            z = lambda a: (a - finti.mean(0)) / np.maximum(finti.std(0), 1e-9)  # noqa: E731, B023
            mossa = finti.std(0) > 1e-6
            o[f"p date spostate {nome}"] = np.where(mossa, (1 + (finti >= vero).sum(0)) / (len(giri) + 1), 1)
            o[f"p date spostate, tutte le regole {nome}"] = np.where(mossa, (1 + (np.where(mossa, z(finti), -9).max(1)[:, None] >= z(vero)).sum(0)) / (len(giri) + 1), 1)
    partenze = [i for i in range(len(mesi)) if i + FINESTRA < len(mesi) and giorni[mesi[i]].year <= 2022]
    v = np.stack([accumula(Q[mesi[i:i + FINESTRA]], p[mesi[i:i + FINESTRA]], p[mesi[i + FINESTRA]])[0] for i in partenze])
    o[f"batte il fisso, {len(partenze)} partenze da {FINESTRA} mesi"] = (v > v[:, :1] * (1 + 1e-9)).mean(0)
    o["in positivo in quelle partenze"] = (v > 1).mean(0)
    o["rispetto al fisso, in media"] = (v / v[:, :1]).mean(0) - 1
    return o


def leva(b: B.Banco, v8: Path) -> pd.DataFrame:
    """Il modello a ore di V8, e chi tiene, con la posizione moltiplicata. Ora per ora: guadagno, costi dello 0,10% su ogni cambio (compreso quello per riportare la quota al suo posto), interessi sulla parte sopra il 100%."""
    raise RuntimeError("Legacy V9 leverage suspended: OHLC margin/fees and causal execution not validated; see leveraged_reference.py and analysis/forecast-maintenance/v9-leverage-accounting.md")
    r, h = b.r["1h"].astype(float), len(b.r["1h"])
    i = b.ore.index.get_loc(b.t["1h"][0]) + 1
    basso = (b.ore["low"].to_numpy(float)[i:i + h] / b.ore["close"].to_numpy(float)[i - 1:i - 1 + h]) - 1
    righe = []
    for chi, q in (("modello a ore", np.load(v8 / "media_vivo.npy").astype(float)), ("tenere Bitcoin", np.ones(h))):
        for k in LEVE:
            x = k * q
            if chi == "tenere Bitcoin":                                         # la quota si rimette a posto una volta al giorno
                x = np.empty(h)
                for a in range(24):
                    cresce = np.cumprod(1 + r.reshape(-1, 24), axis=1)[:, a - 1] if a else np.ones(h // 24)
                    x[a::24] = k * cresce / (1 + k * (cresce - 1))
            n = 1 + x * r - PRESTITO / 8766 * np.maximum(0, x - 1)
            dopo = np.r_[0, (x * (1 + r) / n)[:-1]]                             # la quota a cui si è arrivati, prima di ribilanciare
            n = n - E.COSTO * np.abs(x - dopo)
            y = {"metodo": chi, "leva": k, "in media": x.mean(), "ore oltre il 100%": (x > 1).mean(), "ora peggiore": (x * basso).min()}
            for p in E.PERIODI:
                z = E.settimane(p)
                w = np.cumprod(np.maximum(n[z.start * 168:z.stop * 168], 1e-9))
                y |= {f"guadagno {p}": w[-1] - 1, f"caduta {p}": (w / np.maximum(1, np.maximum.accumulate(w)) - 1).min()}
            righe.append(y)
    return pd.DataFrame(righe)


def due_salvadanai(r: np.ndarray, q: np.ndarray, parte: float, cassa: np.ndarray, ogni: int = 4 * 168) -> tuple[np.ndarray, np.ndarray]:
    """r: guadagno di Bitcoin ora per ora; q: quota del modello, 0-1; cassa: rendimento orario del denaro fermo. Valore del capitale ora per ora, e quanta parte è in Bitcoin."""
    n = 1 + q * r + (1 - q) * cassa
    dopo = np.r_[0, (q * (1 + r) / n)[:-1]]
    n = n * (1 - E.COSTO * np.abs(q - dopo))
    vale, dentro, capitale = np.empty(len(r)), np.empty(len(r)), 1.0
    for a in range(0, len(r), ogni):
        z = slice(a, a + ogni)
        tiene, segue = parte * np.cumprod(1 + r[z]), (1 - parte) * np.cumprod(n[z])
        tot = tiene + segue
        vale[z] = capitale * tot
        dentro[z] = (np.r_[parte, tiene[:-1]] + np.r_[1 - parte, segue[:-1]] * q[z]) / np.r_[1, tot[:-1]]
        capitale *= tot[-1] - E.COSTO * abs(tiene[-1] - parte * tot[-1])          # rimettere le proporzioni costa sulla parte spostata
    return vale, dentro


def salvadanai(b: B.Banco, v8: Path) -> pd.DataFrame:
    """Ogni divisione tra tenere e modello a ore, con il denaro fermo a zero o in titoli di Stato, accanto a chi tiene sempre la stessa quantità media di Bitcoin e niente altro."""
    r, q = b.r["1h"].astype(float), np.load(v8 / "media_vivo.npy").astype(float)
    titoli, righe = np.repeat((1 + E.cassa()) ** (1 / 168) - 1, 168), []
    for parte in PARTI:
        for fermo, c in (("a zero", 0 * r), ("in titoli di Stato", titoli)):
            vale, dentro = due_salvadanai(r, q, parte, c)
            y = {"tiene Bitcoin": parte, "segue il modello": 1 - parte, "denaro fermo": fermo, "in Bitcoin in media": dentro.mean()}
            for p in E.PERIODI:
                z = E.settimane(p)
                s = slice(z.start * 168, z.stop * 168)
                w = vale[s] / (vale[s.start - 1] if s.start else 1)
                e = dentro[s].mean()
                f = np.cumprod(1 + e * (np.prod(1 + r[s].reshape(-1, 24), axis=1) - 1) + (1 - e) * (np.prod(1 + c[s].reshape(-1, 24), axis=1) - 1))
                cade = lambda x: (x / np.maximum(1, np.maximum.accumulate(x)) - 1).min()  # noqa: E731
                y |= {f"guadagno {p}": w[-1] - 1, f"caduta {p}": cade(w), f"investito {p}": e, f"quota fissa uguale, guadagno {p}": f[-1] - 1, f"quota fissa uguale, caduta {p}": cade(f)}
            righe.append(y)
    return pd.DataFrame(righe)


def per_anno(settimane: np.ndarray) -> dict[str, np.ndarray]:
    """Guadagni settimanali (settimane in fondo) -> guadagno di ogni anno."""
    anni = (B.DA + pd.to_timedelta(7 * np.arange(B.SETTIMANE), "D")).year
    return {str(a): np.prod(1 + settimane[..., anni == a], axis=-1) - 1 for a in sorted(set(anni))}


def anno_per_anno(b: B.Banco, v8: Path, lavoro: Path) -> pd.DataFrame:
    g = E.impianto(b, lavoro)
    T, d = famosi.metodi(b, v8, lavoro)
    A = M.corri(d, g["R"], g["contesto"], g["calendario"], g["climi"], E.COSTO, np.ones(len(T), np.float32), g["tratto"])[0]      # regole x settimane x metodi
    A, nomi, righe = np.moveaxis(A.astype(float), 1, 2), g["R"]["nome"].to_numpy(), []
    for j, x in T.iterrows():
        quali = np.arange(len(nomi)) if x["tipo"] == "riferimenti" else np.flatnonzero(nomi == "fissa 100%")
        righe.append(pd.DataFrame({"tipo": x["tipo"], "metodo": x["metodo"], "regola": nomi[quali], **per_anno(A[quali, j])}))
    vale, _ = due_salvadanai(b.r["1h"].astype(float), np.load(v8 / "media_vivo.npy").astype(float), 0.5, np.repeat((1 + E.cassa()) ** (1 / 168) - 1, 168))
    w = vale[167::168]
    righe.append(pd.DataFrame({"tipo": "due salvadanai", "metodo": "metà tiene, metà segue il modello a ore", "regola": "il denaro fermo in titoli di Stato", **per_anno((w / np.r_[1, w[:-1]] - 1)[None])}))
    return pd.concat(righe, ignore_index=True)


def dopo(c: np.ndarray, q: np.ndarray, g: int) -> dict:
    """Che cosa ha fatto il prezzo `g` giorni dopo i giorni segnati in q. `c`: prezzo alle 00:00, con un giorno in più di q in fondo. La fortuna: lo stesso calendario spostato in avanti da 4 a 410 settimane, girando in tondo."""
    r = np.full(len(q), np.nan)
    r[:len(c) - g] = c[g:] / c[:-g] - 1
    su, i = np.where(np.isfinite(r), r > 0, np.nan), np.flatnonzero(q & np.isfinite(r))
    primi = i[np.r_[True, np.diff(i) > PAUSA]]
    finti = np.array([np.nanmean(su[np.roll(q, 7 * k)]) for k in range(4, B.SETTIMANE - 3)])
    return {"dopo_giorni": g, "giorni": len(i), "piu_su": su[i].mean(), "guadagno_tipico": np.median(r[i]), "episodi": len(primi), "episodi_piu_su_dal_primo_giorno": int(su[primi].sum()), "p_spostando": (1 + (finti >= su[i].mean() - 1e-12).sum()) / (1 + len(finti))}


def halving_e_tendenza(b: B.Banco, lavoro: Path) -> pd.DataFrame:
    nomi, su, _, _ = X.carica(lavoro)
    v = lambda n: su[:, nomi.index(f"mercato: {n}")] == 1  # noqa: E731
    dentro, sotto = v("con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)"), ~v("con la tendenza dei 50 giorni") & ~v("con la tendenza dei 200 giorni")
    casi = {"sempre": np.ones(G.T, bool), "halving dentro": dentro, "halving fuori": ~dentro, "prezzo sotto le medie di 50 e 200 giorni": sotto, "halving dentro, prezzo sotto le due medie": dentro & sotto, "halving dentro, prezzo sopra almeno una": dentro & ~sotto,
            "halving fuori, prezzo sotto le due medie": ~dentro & sotto, "halving fuori, prezzo sopra almeno una": ~dentro & ~sotto}
    c = prezzi(b, 0).to_numpy(float)
    return pd.DataFrame([{"situazione": n, **dopo(c, q, g)} for n, q in casi.items() for g in DOPO])


def medie(nomi: list[str], su: np.ndarray) -> dict[str, np.ndarray]:
    """Nome -> quota media di ogni giorno. Le prime non dipendono da nessuna scelta fatta dopo, l'ultima sì."""
    gruppo, nome = (np.array(v) for v in zip(*(n.split(": ", 1) for n in nomi)))
    su, vere = su.astype(float), gruppo != "a caso"
    o = {f"media di tutte le {vere.sum()} regole su mercato, notizie e modelli": su[:, vere].mean(1)}
    o["la stessa, più decisa (tre volte più lontana da metà)"] = np.clip(0.5 + 3 * (su[:, vere].mean(1) - 0.5), 0, 1)
    senza = vere & (nome != LETTE[0]) & (gruppo != "probabilità dei modelli")
    o["la stessa, senza il ciclo dell'halving"] = su[:, vere & (nome != LETTE[0])].mean(1)
    o["la stessa, senza halving e senza modelli"] = su[:, senza].mean(1)                                     # le due cose che sapevano già come sono andati questi anni
    o["senza halving e senza modelli, più decisa"] = np.clip(0.5 + 3 * (su[:, senza].mean(1) - 0.5), 0, 1)
    for g, n in (("mercato", "sul mercato"), ("notizie e sentiment", "su notizie e sentiment"), ("probabilità dei modelli", "sui modelli")):
        o[f"media delle {(gruppo == g).sum()} regole {n}"] = su[:, gruppo == g].mean(1)
    return o | {f"media delle {len(LETTE)} regole lette ogni giorno (scelte a risultati già visti)": su[:, np.isin(nome, LETTE)].mean(1)}


def da_ogni_partenza(w: np.ndarray, n: int) -> np.ndarray:
    """Guadagni settimanali (settimane in fondo) -> guadagno dopo n settimane, cominciando da ognuna."""
    c = np.concatenate([np.zeros((*w.shape[:-1], 1)), np.cumsum(np.log1p(w), axis=-1)], axis=-1)
    return np.expm1(c[..., n:] - c[..., :-n])


def partenze(b: B.Banco, v8: Path, lavoro: Path) -> pd.DataFrame:
    g, cassa = E.impianto(b, lavoro), E.cassa()
    T, d = famosi.metodi(b, v8, lavoro)
    A, Be = (np.moveaxis(np.asarray(v, float), 1, 2) for v in M.corri(d, g["R"], g["contesto"], g["calendario"], g["climi"], E.COSTO, np.ones(len(T), np.float32), g["tratto"])[:2])      # regole x metodi x settimane
    regola = {n: i for i, n in enumerate(g["R"]["nome"])}
    tiene, ore = (int(np.flatnonzero(T["metodo"] == n)[0]) for n in ("Comprare e tenere", "Modello a ore di V8"))
    in_titoli = lambda r, m: A[regola[r], m] + (1 - Be[regola[r], m] / 7) * cassa  # noqa: E731
    vale, _ = due_salvadanai(b.r["1h"].astype(float), np.load(v8 / "media_vivo.npy").astype(float), 0.5, np.repeat((1 + cassa) ** (1 / 168) - 1, 168))
    w = vale[167::168]
    noti = (T["tipo"] != "riferimenti").to_numpy()
    casi = {"tenere Bitcoin": A[regola["fissa 100%"], tiene], "metà Bitcoin, metà titoli di Stato": in_titoli("fissa 50%", tiene), "un quarto Bitcoin, il resto titoli di Stato": in_titoli("fissa 25%", tiene),
            "modello a ore di V8, il fermo in titoli di Stato": in_titoli("fissa 100%", ore), "metà Bitcoin, metà modello a ore, il fermo in titoli di Stato": w / np.r_[1, w[:-1]] - 1,
            "Bitcoin solo sopra la media di 50 giorni": A[regola["con la tendenza dei 50 giorni"], tiene], "Bitcoin con il ciclo dell'halving": A[regola[LETTE[0]], tiene], f"i {noti.sum()} metodi conosciuti, tutto il budget": A[regola["fissa 100%"], noti], "solo titoli di Stato": cassa}
    righe = []
    for nome, x in casi.items():
        for durata, n in DURATE.items():
            y = da_ogni_partenza(np.atleast_2d(x), n)
            righe.append({"che cosa": nome, "dopo": durata, "partenze": y.shape[1], "in guadagno": (y > 0).mean(), "guadagno tipico": np.median(y), "una volta su dieci peggio di": np.quantile(y, 0.1), "la peggiore": y.min(), "perde più del 20%": (y < -0.2).mean()})
    return pd.DataFrame(righe)


def sempre_in_guadagno(A: np.ndarray) -> np.ndarray:
    """A: guadagni regole x settimane x metodi. Vero se il metodo, con quella regola, è in guadagno in ognuno dei cinque periodi. Chi non ha mai investito non conta."""
    L = np.log1p(np.asarray(A, float))
    return np.stack([L[:, E.settimane(p)].sum(1) > 1e-6 for p in OGNUNO]).all(0)


def segnali_spostati(d: dict, r: np.ndarray, settimane: int) -> dict[str, np.ndarray]:
    """Le posizioni di `settimane` settimane prima, girando in tondo, ma con i rendimenti veri del giorno."""
    q = {k: np.roll(d[k], 7 * settimane, axis=0) for k in "xuse"}
    return q | {"g": q["x"] * r[:, None]}


def tutti_i_periodi(b: B.Banco, v8: Path, lavoro: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """La fortuna: gli stessi segnali spostati nel tempo da 1 a 413 settimane, girando in tondo, con i budget ricalcolati. I metodi che operano dentro la giornata, quando si spostano, usano la loro posizione media di ogni giorno."""
    g, r = E.impianto(b, lavoro), b.r["1d"].astype(np.float32)
    T, d = famosi.metodi(b, v8, lavoro)
    noti = (T["tipo"] != "riferimenti").to_numpy()
    T, d = T[noti].reset_index(drop=True), {k: np.asarray(v, np.float32)[:, noti] for k, v in d.items()}
    corri = lambda x: sempre_in_guadagno(M.corri({k: np.ascontiguousarray(v) for k, v in x.items()}, g["R"], g["contesto"], g["calendario"], g["climi"], E.COSTO, np.ones(len(T), np.float32), g["tratto"])[0])  # noqa: E731
    vero, finti = corri(d), np.stack([corri(segnali_spostati(d, r, w)) for w in range(1, B.SETTIMANE)])      # spostamenti x regole x metodi
    n, caso = vero.sum(1), finti.sum(2)
    quante, per_caso = vero.sum(0), finti.sum(1)
    (da_sola, con_tutte), (da_solo, con_tutti) = (rapporto._rarita(v[:, None].astype(float), c[:, :, None].astype(float)) for v, c in ((n, caso), (quante, per_caso)))
    regole = pd.DataFrame({"gruppo": g["R"]["gruppo"], "regola": g["R"]["nome"], "metodi": len(T), "in guadagno in tutti i periodi": n, "spostando i segnali, in media": caso.mean(0), "spostando i segnali, 95%": np.quantile(caso, 0.95, axis=0), "p": da_sola[:, 0], "p contando tutte le regole": con_tutte[:, 0]})
    metodi = T.assign(**{"in guadagno in tutti i periodi a budget pieno": vero[0], "spostando i segnali": finti[:, 0].mean(0), "con quante regole": quante, "con quante regole, spostando i segnali": per_caso.mean(0), "p": da_solo[:, 0], "p contando tutti i metodi": con_tutti[:, 0]})
    return regole, metodi


def caduta(f: np.ndarray, d: dict, z: slice) -> float:
    """La caduta peggiore dal massimo, a fine settimana, usando ogni giorno la quota f del metodo d."""
    cambi = np.abs(f * d["s"] - np.r_[0, f[:-1] * d["e"][:-1]]) + f * d["u"]
    w = np.cumprod((1 + f * d["g"] - E.COSTO * cambi).reshape(-1, 7).prod(1)[z])
    return (w / np.maximum(1, np.maximum.accumulate(w)) - 1).min()


def contro_quota_fissa(Q: dict[str, np.ndarray], quote: np.ndarray, d: dict, r: np.ndarray) -> list[dict]:
    """Ogni budget di Q sul metodo d, contro la stessa quota media sempre uguale. La fortuna: gli stessi budget spostati nel tempo, da soli e contando anche le regole di `quote` (la prima è il budget pieno) prese una per una."""
    Z, righe = [E.settimane(p) for p in rapporto.P], []
    t, cresce = rapporto.spostando(np.concatenate([quote, np.array(list(Q.values()))]), d, r)
    dt = t - t[:, :1]
    da_sola, con_tutte = rapporto._rarita(dt[0], dt[1:])
    for k, (nome, f) in enumerate(Q.items(), len(quote)):
        x = {"budget": nome}
        fisse = [np.full(G.T, f[z.start * 7:z.stop * 7].mean()) for z in Z]
        pari = rapporto.spostando(np.array(fisse), d, r)[1][0]
        for j, (p, z) in enumerate(zip(rapporto.P, Z)):
            x |= {f"guadagno {p}": cresce[0, k, j], f"quota fissa uguale, guadagno {p}": pari[j, j], f"quota media {p}": fisse[j][0], f"caduta {p}": caduta(f, d, z), f"quota fissa uguale, caduta {p}": caduta(fisse[j], d, z),
                  f"abilità in più {p}": dt[0, k, j], f"p budget spostati {p}": da_sola[k, j], f"p contando anche le 164 regole {p}": con_tutte[k, j]}
        righe.append(x)
    return righe


def a_sorte(su: np.ndarray, r: np.ndarray, quante: int, prove: int = 2000) -> np.ndarray:
    """Abilità in più di chi tiene Bitcoin con la media di `quante` regole pescate a sorte: (prove, periodi). Serve a vedere quanto conta averle scelte a risultati già visti."""
    g, uno = np.random.default_rng([B.SEME, 93]), np.ones(G.T)
    F = np.array([su[:, g.choice(su.shape[1], quante, replace=False)].mean(1) for _ in range(prove)])
    return abilita(F, r) - abilita(uno[None], r)


def abilita(F: np.ndarray, r: np.ndarray) -> np.ndarray:
    """Chi tiene Bitcoin con ogni riga di F come budget: abilità in ogni periodo, la stessa di rapporto.spostando."""
    cambi = np.abs(np.diff(F, axis=1, prepend=0))
    settimane = lambda x: x.reshape(len(F), -1, 7)  # noqa: E731
    A, Be, K, o = settimane(1 + F * r - E.COSTO * cambi).prod(2) - 1, settimane(F).sum(2), settimane(cambi).sum(2), []
    for p in rapporto.P:
        z = E.settimane(p)
        e = A[:, z] - r[z.start * 7:z.stop * 7].mean() * Be[:, z]
        o.append(e.sum(1) / np.sqrt(((e + E.COSTO * K[:, z]) ** 2).sum(1)))
    return np.array(o).T


def media_delle_regole(b: B.Banco, lavoro: Path) -> pd.DataFrame:
    """Per chi tiene Bitcoin e per il modello a ore di V8."""
    g, r, uno = E.impianto(b, lavoro), b.r["1d"].astype(float), np.ones(G.T)
    nomi, su, _, _ = X.carica(lavoro)
    i = int(np.flatnonzero(pd.read_pickle(lavoro / "ore_scheda.pkl")["nome"] == "modello a ore di V8")[0])
    ore, righe = {k: np.load(lavoro / f"ore_{k}.npy", mmap_mode="r") for k in "gxuse"}, []
    for chi, d in (("tenere Bitcoin", dict(zip("gxuse", (r, uno, 0 * uno, uno, uno)))), ("modello a ore di V8", {k: ore[k][:, :, i].sum(0) for k in "gxu"} | {k: ore[k][:, i] / 100 for k in "se"})):
        d, quote = {k: np.asarray(v, float) for k, v in d.items()}, np.empty((len(g["R"]), G.T, 1), np.float32)
        M.corri({k: v[:, None].astype(np.float32) for k, v in d.items()}, g["R"], g["contesto"], g["calendario"], g["climi"], E.COSTO, np.ones(1), g["tratto"], None, quote)
        righe += [{"metodo": chi} | x for x in contro_quota_fissa(medie(nomi, su), quote[:, :, 0], d, r)]
    o = pd.DataFrame(righe)
    lette = np.flatnonzero((o["metodo"] == "tenere Bitcoin") & o["budget"].str.contains("lette ogni giorno"))[0]
    altre = a_sorte(su[:, [not n.startswith("a caso") for n in nomi]].astype(float), r, len(LETTE))
    for j, p in enumerate(rapporto.P):
        o.loc[lette, f"dozzine a sorte che fanno altrettanto {p}"] = (altre[:, j] >= o.loc[lette, f"abilità in più {p}"]).mean()
    return o


def quale_in_testa(a: np.ndarray, quando: np.ndarray) -> np.ndarray:
    """a: guadagni netti (regole x settimane x metodi). Per ogni settimana di `quando`, la regola che fino alla sera prima ha reso di più a ogni metodo."""
    return np.cumsum(np.log1p(np.maximum(a, -0.95)), 1)[:, quando - 1].argmax(0)


def in_testa(b: B.Banco, v8: Path, lavoro: Path) -> pd.DataFrame:
    """Ogni quattro settimane, sugli stessi campioni del controllo della fortuna. Su 100 metodi, media tra le famiglie: quanti hanno in testa ogni regola, anno per anno."""
    import caso_esatto as K
    g, caso = E.impianto(b, lavoro), np.random.default_rng([B.SEME, 9])
    R, quando, o = g["R"], np.arange(52, B.SETTIMANE, 4), []
    anni = (B.DA + pd.to_timedelta(quando * 7, "D")).year.to_numpy()
    tra = int(R.loc[R["nome"] == "ogni mese la regola che finora ha reso di più su questo metodo", "j2"].iloc[0]) + 1
    for fonte in K.FONTI[:-2]:                                                 # le ultime due sono i segnali tirati a caso
        f = E.apri(fonte, b, v8, lavoro)
        for i in f.gruppi().values():
            i = np.sort(caso.permutation(i)[:K.QUANTI])
            f.prepara(i)
            d, lato = f.blocco(i)
            prima = quale_in_testa(M.corri(d, R, g["contesto"], g["calendario"], g["climi"], E.COSTO, lato, g["tratto"])[0][:tra], quando)
            o.append([np.bincount(prima[anni == y].ravel(), minlength=tra) / prima[anni == y].size for y in np.unique(anni)])
        del f
    q = pd.DataFrame(100 * np.mean(o, 0).T, columns=np.unique(anni))
    return pd.concat([R.loc[:tra - 1, ["gruppo", "nome"]].rename(columns={"nome": "regola"}), q], axis=1).sort_values(q.columns[-1], ascending=False)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--risultati", type=Path, default=G.BASE / "risultati")
    a.add_argument("--solo", help="una tabella sola")
    x = a.parse_args()
    x.risultati.mkdir(parents=True, exist_ok=True)
    banco = B.Banco(B.C.orario())
    for nome, f in (("accumulo", lambda: accumulo(banco, x.lavoro)), ("leva", lambda: leva(banco, x.v8)), ("due_salvadanai", lambda: salvadanai(banco, x.v8)), ("anno_per_anno", lambda: anno_per_anno(banco, x.v8, x.lavoro)), ("halving_e_tendenza", lambda: halving_e_tendenza(banco, x.lavoro)),
                    ("media_delle_regole", lambda: media_delle_regole(banco, x.lavoro)), ("partenze", lambda: partenze(banco, x.v8, x.lavoro)), ("tutti_i_periodi", lambda: tutti_i_periodi(banco, x.v8, x.lavoro)), ("in_testa", lambda: in_testa(banco, x.v8, x.lavoro))):
        if x.solo not in (None, nome):
            continue
        d = f()
        for fine, t in (("", d),) if isinstance(d, pd.DataFrame) else zip(("", "_metodi"), d):
            t.to_csv(x.risultati / f"{nome}{fine}.csv", index=False, float_format="%.5g")
            print(nome + fine, t.shape, flush=True)
