"""Backtest V9: dalle somme alle tabelle da pubblicare. Solo quote, medie e guadagni in percento: nessun prezzo e nessuna serie grezza.

    python scripts/v9/rapporto.py --v8 CARTELLA --lavoro CARTELLA [--risultati CARTELLA]
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import pickle
from pathlib import Path

import budget
import conto as M
import contesto as X
import giorni as G
import numpy as np
import pandas as pd
import tutti_i_budget as E
import uso_reale as U
from caso_esatto import MESI

B = G.B
CASO = ("caso_giorni", "caso_ore")
FONTI = (*U.FONTI, *CASO)
P = list(E.PERIODI)
DERIVATE = ("giudice",)                                                        # sono già regole di budget su metodi contati altrove
SETTORI = {"semplici": "regole semplici di V8", "combinazioni": "coppie e terne di V8", "modelli": "modelli di probabilità", "indicatori": "combinazioni di indicatori di V5", "notizie": "notizie e sentiment", "incroci": "notizie insieme ai metodi di V8", "ore": "modelli a ore",
           "scommesse": "scommesse a due livelli", "giudice": "un modello giudica i metodi", "portafogli": "budget diviso tra metodi", "caso_giorni": "a caso", "caso_ore": "a caso"}


SCELTE = (("", "guadagno"), ("", "abilita"), ("_solo_metodo", "guadagno"), ("_solo_metodo", "abilita"))      # le colonne di Conto.scelte dopo la prima: tra tutte le regole, e tra quelle che guardano solo il metodo


def leggi(lavoro: Path) -> dict[str, dict]:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    o = {}
    for n in FONTI:
        with open(lavoro / "conti" / f"{n}.pkl", "rb") as f:
            o[n] = pickle.load(f)
    return o


def quota(a, b):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(np.asarray(b) > 0, np.asarray(a, float) / b, np.nan)


def famiglie(D: dict, R: pd.DataFrame) -> pd.DataFrame:
    """Una riga per famiglia e periodo."""
    righe, vere = [], (R["gruppo"] != "a caso").to_numpy()
    for fonte, d in D.items():
        for nome, c in d["famiglie"].items():
            for p, periodo in enumerate(P):
                n = c.n[p]
                if not n:
                    continue
                su = quota(c.su[0, :, p], n)
                meglio = int(np.where(vere, su, -1).argmax())
                r = {"fonte": SETTORI[fonte], "famiglia": nome, "periodo": periodo, "metodi": int(n), "tentativi": int(n) * len(R), "in_positivo_budget_100": su[0], "in_positivo_budget_25": su[2], "in_positivo_media_regole": su[vere].mean(), "fermi_media_regole": quota(c.fermi[vere, p], n).mean(),
                     "regola_con_piu_positivi": R["nome"].iloc[meglio], "in_positivo_quella_regola": su[meglio], "guadagno_tipico_budget_100": np.expm1(c.somme["log"][0, p] / n), "battono_tenere_budget_100": quota(c.batte[0, p], n),
                     "abilita_budget_100": c.somme["t"][0, p] / n}
                for j, (_, dopo) in enumerate(E.SCELTE):
                    if periodo == dopo:
                        q = c.scelte["n"][j, 0]
                        r |= {f"scelta_prima{chi}_per_{criterio}_{che}": quota(c.scelte[dove][j, k], q) for k, (chi, criterio) in enumerate(SCELTE, 1) for dove, che in (("su", "in_positivo"), ("meglio", "meglio_del_100"))}
                        r |= {f"col_senno_di_poi_almeno_una{chi}": quota(c.con_senno[j, k], q) for k, chi in enumerate(("", "_solo_metodo"))}
                righe.append(r)
    return pd.DataFrame(righe)


def famiglie_e_regole(D: dict, R: pd.DataFrame) -> pd.DataFrame:
    """Ogni famiglia di metodi con ogni regola di budget: la tabella intera."""
    o, j = [], {p: P.index(p) for p in ("2018-22", "dal 2023", "dal 2024", "otto anni")}
    for fonte, d in D.items():
        for nome, c in d["famiglie"].items():
            q = pd.DataFrame({"fonte": SETTORI[fonte], "famiglia": nome, "regola": R["nome"].to_numpy()})
            for p, k in j.items():
                q[f"in_positivo {p}"] = quota(c.su[0, :, k], c.n[k])
            for p, k in j.items():
                q[f"abilita_in_piu {p}"] = quota(c.somme["dt"][:, k], c.n[k])
            q["guadagno_tipico dal 2023"] = np.expm1(quota(c.somme["log"][:, j["dal 2023"]], c.n[j["dal 2023"]]))
            o.append(q)
    return pd.concat(o, ignore_index=True)


def _per_famiglia(D: dict, escluse=(*CASO, *DERIVATE)) -> dict[str, list]:
    """Le famiglie vere e quelle a caso (senza la luna)."""
    return {"vere": [c for f, d in D.items() if f not in escluse for c in d["famiglie"].values()], "caso": [c for f in CASO for k, c in D[f]["famiglie"].items() if k != "luna"]}


def media(C: list, f) -> np.ndarray:
    """Media tra le famiglie, ognuna con lo stesso peso; f(conto) dà regole x periodi."""
    with np.errstate(invalid="ignore"):
        return np.nanmean(np.stack([f(c) for c in C]), axis=0)


def riepilogo(D: dict, R: pd.DataFrame) -> pd.DataFrame:
    """La domanda principale, una riga per periodo: quanti metodi vanno in positivo con il budget fisso, con le altre regole, con quella scelta guardando solo il passato, e col senno di poi.
    Ogni quota due volte: media tra le famiglie, ognuna con lo stesso peso, e tutti i metodi messi insieme."""
    vere, righe = (R["gruppo"] != "a caso").to_numpy(), []
    for p, periodo in enumerate(P):
        for chi, C in _per_famiglia(D).items():
            r = {"periodo": periodo, "chi": {"vere": "metodi veri", "caso": "segnali tirati a caso"}[chi], "metodi": int(sum(c.n[p] for c in C))}
            voci = {"budget_100": lambda c: (c.su[0, 0, p], c.n[p]), "budget_25": lambda c: (c.su[0, 2, p], c.n[p]), "media_regole": lambda c: (c.su[0][vere, p].mean(), c.n[p]), "media_regole_fermi": lambda c: (c.fermi[vere, p].mean(), c.n[p]), "budget_a_caso": lambda c: (c.su[0][~vere, p].mean(), c.n[p]),
                    "budget_100_battono_titoli_di_stato": lambda c: (c.oltre[0, p], c.n[p]), "budget_100_caduta": lambda c: (c.somme["caduta"][0, p], c.n[p]), "budget_100_costi_005": lambda c: (c.su[1, 0, p], c.n[p]), "budget_100_senza_costi": lambda c: (c.su[2, 0, p], c.n[p]), "budget_100_cambi_all_anno": lambda c: (c.somme["cambi"][0, p], c.n[p]), "budget_100_capitale_in_gioco": lambda c: (c.somme["capitale"][0, p], c.n[p]),
                    "budget_100_battono_tenere": lambda c: (c.batte[0, p], c.n[p]), "media_regole_battono_tenere": lambda c: (c.batte[vere, p].mean(), c.n[p])}
            for j, (_, dopo) in enumerate(E.SCELTE):
                if dopo == periodo:
                    voci |= {f"scelta{x}_per_{y}{z}": lambda c, j=j, k=k, dove=dove: (c.scelte[dove][j, k], c.scelte["n"][j, k]) for k, (x, y) in enumerate(SCELTE, 1) for dove, z in (("su", ""), ("meglio", "_meglio_del_100"), ("batte", "_battono_tenere"), ("oltre", "_battono_titoli_di_stato"), ("fermi", "_fermi"), ("caduta", "_caduta"))}
                    voci |= {f"scelta{x}_per_{y}_{che}": lambda c, j=j, k=k, che=che: (c.scelte[che][j, k], c.scelte["su"][j, 0] if che == "persi" else c.scelte["n"][j, 0] - c.scelte["su"][j, 0]) for k, (x, y) in enumerate(SCELTE, 1) for che in ("salvati", "persi")}
                    voci |= {f"senno_di_poi{x}": lambda c, j=j, k=k: (c.con_senno[j, k], c.scelte["n"][j, 0]) for k, x in enumerate(("", "_solo_metodo"))}
            for k, f in voci.items():
                x, n = np.array([f(c) for c in C], float).T
                r[k], r[f"{k}_tutti_insieme"] = np.nanmean(quota(x, n)), x.sum() / n.sum()
            righe.append(r)
    return pd.DataFrame(righe)


def scelte_sul_passato(D: dict, R: pd.DataFrame) -> pd.DataFrame:
    """Quale regola di budget avrebbe scelto chi guardava solo il passato: quota dei metodi, media tra le famiglie vere e tra i segnali tirati a caso."""
    o = []
    for j, (prima, dopo) in enumerate(E.SCELTE):
        for k, (chi_, criterio) in enumerate(SCELTE):
            q = {chi: np.nanmean([quota(c.quali[j, k], c.quali[j, k].sum()) for c in C], axis=0) for chi, C in _per_famiglia(D).items()}
            o.append(pd.DataFrame({"guardando": prima, "per_usarla": dopo, "tra": "tutte le regole" if not chi_ else "solo quelle che guardano il metodo", "criterio": criterio.replace("abilita", "abilità"), "gruppo": R["gruppo"].to_numpy(), "regola": R["nome"].to_numpy(), "quota": q["vere"], "quota_a_caso": q["caso"]}).sort_values("quota", ascending=False).head(20))
    return pd.concat(o, ignore_index=True)


def regola_per_famiglia(D: dict, R: pd.DataFrame) -> pd.DataFrame:
    """Una regola sola per tutta la famiglia, la migliore fino al 2022, invece di una per ogni metodo: quanti metodi in guadagno dopo, media tra le famiglie."""
    prima, poi, o = P.index("2018-22"), ("dal 2023", "dal 2024"), []
    a_caso, halving = (R["gruppo"] == "a caso").to_numpy(), R["nome"].str.startswith("con il ciclo dell'halving").to_numpy()
    for tra, ok in (("tutte le regole", ~a_caso), ("tutte meno l'halving", ~a_caso & ~halving), ("solo quelle che guardano il metodo", budget.solo_metodo(R))):
        for criterio, f in (("più metodi in guadagno", lambda c: c.su[0, :, prima]), ("più abilità", lambda c: c.somme["dt"][:, prima])):
            for chi, C in _per_famiglia(D).items():
                C = [c for c in C if all(c.n[P.index(p)] for p in ("2018-22", *poi))]
                k = np.array([np.where(ok, np.nan_to_num(f(c), nan=-np.inf), -np.inf).argmax() for c in C])
                r = {"tra": tra, "scelta per": criterio, "chi": {"vere": "metodi veri", "caso": "segnali tirati a caso"}[chi], "famiglie": len(C)}
                for p in poi:
                    j = P.index(p)
                    piena, scelta = (np.array([c.su[0, i, j] / c.n[j] for c, i in zip(C, x)]) for x in (0 * k, k))
                    r |= {f"budget pieno {p}": piena.mean(), f"regola scelta {p}": scelta.mean(), f"famiglie che migliorano {p}": (scelta > piena).mean()}
                piu = np.bincount(k, minlength=len(R))
                o.append(r | {"regola più scelta": R["nome"].iloc[piu.argmax()], "scelta da": piu.max()})
    return pd.DataFrame(o)


def fortuna(lavoro: Path) -> dict[str, np.ndarray]:
    """Dai mercati finti, conto rifatto: per ogni regola e periodo la p da sola e quella che conta tutte le 164 regole. Contano le stesse famiglie delle medie in `regole`: non i segnali tirati a caso, non il giudice."""
    z = np.load(lavoro / "caso_esatto.npz")
    vere = ~pd.read_csv(lavoro / "caso_esatto_famiglie.csv")["fonte"].isin((*CASO, *DERIVATE)).to_numpy()
    v = z["valori"][vere]                                                      # famiglie x mercati x statistiche x regole x periodi
    s = list(z["stati"])
    dt = v[:, :, s.index("dt")].mean(0)                                        # media tra le famiglie: mercati x regole x periodi
    vero, finti = dt[0], dt[1:]
    sd = finti.std(0) + 1e-9
    zeta, zf = (vero - finti.mean(0)) / sd, (finti - finti.mean(0)) / sd
    massimo = zf.max(1)                                                        # mercati x periodi
    n = len(finti) + 1
    su = v[:, :, s.index("su")].mean(0)
    return {"dt": vero, "p": (1 + (finti >= vero).sum(0)) / n, "p_tutte": (1 + (massimo[:, None] >= zeta).sum(0)) / n, "basso": np.quantile(finti, 0.025, axis=0), "alto": np.quantile(finti, 0.975, axis=0), "su": su[0], "su_finti": su[1:].mean(0)}


def controllo_in_piu(lavoro: Path, R: pd.DataFrame) -> pd.DataFrame:
    """Le due regole che passano la soglia, guardate meglio. «Ogni mese la regola che finora ha reso di più» può scegliere anche l'halving: rifatta senza. I mesi dell'halving li ha scelti chi conosceva già i cicli: qui si contano tutte le coppie di mesi."""
    vere = ~pd.read_csv(lavoro / "caso_esatto_famiglie.csv")["fonte"].isin((*CASO, *DERIVATE)).to_numpy()
    with np.load(lavoro / "caso_esatto.npz") as z:
        s, v = list(z["stati"]), z["valori"][vere]
    medie = lambda v, k: v[:, :, s.index(k)].mean(0)  # noqa: E731
    dt, su, n = medie(v, "dt"), medie(v, "su"), v.shape[1]
    centro, largo = dt[1:].mean(0), dt[1:].std(0) + 1e-9
    massimo = ((dt[1:] - centro) / largo).max(1)                                # mercati finti x periodi: la regola più fortunata delle 164
    nomi, o = R["nome"].tolist(), []

    def riga(controllo, d, q, tetto):
        vero, finti = d[0], d[1:]
        zeta = (vero - finti.mean(0)) / (finti.std(0) + 1e-9)
        for j, p in enumerate(P):
            o.append({"controllo": controllo, "periodo": p, "abilita_in_piu": vero[j], "in_positivo": q[0, j], "p_da_sola": (1 + (finti[:, j] >= vero[j]).sum()) / n, "p_contando_tutto": (1 + (tetto[:, j] >= zeta[j]).sum()) / n})

    mese, halving_ = nomi.index("ogni mese la regola che finora ha reso di più su questo metodo"), next(i for i, x in enumerate(nomi) if "halving" in x)
    riga("ogni mese la regola migliore finora: tutte le regole", dt[:, mese], su[:, mese], massimo)
    with np.load(lavoro / "caso_esatto_senza_halving.npz") as z:
        i, v = z["regole"].tolist(), z["valori"][vere]
    fermo = nomi.index("media delle regole: ultimi risultati")                  # non usa il contesto: deve venire uguale
    if not np.allclose(medie(v, "dt")[:, i.index(fermo)], dt[:, fermo], atol=1e-4):
        raise ValueError("Campioni o mercati diversi")
    riga("ogni mese la regola migliore finora: senza l'halving", medie(v, "dt")[:, i.index(mese)], medie(v, "su")[:, i.index(mese)], massimo)
    with np.load(lavoro / "caso_esatto_mesi.npz") as z:
        v = z["valori"][vere]
    d, q, j = medie(v, "dt")[:, 1:], medie(v, "su")[:, 1:], MESI.index((18, 30))
    if not np.allclose(d[:, j], dt[:, halving_], atol=1e-4):
        raise ValueError("La regola dell'halving non è la stessa")
    altre = ((d[1:] - d[1:].mean(0)) / (d[1:].std(0) + 1e-9)).max(1)
    riga("halving, mesi 18 e 30: tutte le regole", d[:, j], q[:, j], massimo)
    riga(f"halving, mesi 18 e 30: tutte le regole e le {len(MESI)} coppie di mesi", d[:, j], q[:, j], np.maximum(massimo, altre))
    riga("halving, media delle altre coppie di mesi", np.delete(d, j, 1).mean(1), np.delete(q, j, 1).mean(1), np.maximum(massimo, altre))
    return pd.DataFrame(o)


def regole_spostate(lavoro: Path, R: pd.DataFrame) -> pd.DataFrame:
    """Il controllo con i segni girati a sorte cancella i crolli lunghi un anno: è tenero con una regola di calendario. Qui il mercato e i metodi restano quelli veri, e il budget di ogni regola su mercato, notizie e modelli si sposta nel tempo di 1, 2, ... 413 settimane. Medie tra le famiglie."""
    vere = ~pd.read_csv(lavoro / "caso_esatto_famiglie.csv")["fonte"].isin((*CASO, *DERIVATE)).to_numpy()
    with np.load(lavoro / "caso_esatto.npz") as z:
        s, v = list(z["stati"]), z["valori"][vere][:, 0].mean(0)
    with np.load(lavoro / "caso_esatto_spostati.npz") as z:
        chi, x = z["regole"].tolist(), z["valori"][vere].mean(0)
    i = R.set_index("nome").index.get_indexer(chi)
    usa = np.flatnonzero((R["gruppo"].to_numpy()[i] != "a caso") & (np.arange(len(chi)) > 0))
    d, su = x[:, s.index("dt")][:, usa], x[:, s.index("su")][:, usa]
    if not np.allclose(d[0], v[s.index("dt")][i[usa]], atol=1e-4):
        raise ValueError("Campioni o regole diversi")
    da_sola, con_tutte = _rarita(d[0], d[1:])
    return pd.DataFrame([{"regola": chi[k], "periodo": p, "abilita_in_piu": d[0, n, j], "abilita_in_piu_spostata_tipica": np.median(d[1:, n, j]), "in_positivo": su[0, n, j], "in_positivo_spostata_tipica": np.median(su[1:, n, j]),
                          "p_da_sola": da_sola[n, j], "p_contando_tutte": con_tutte[n, j]} for n, k in enumerate(usa) for j, p in enumerate(P)])


def regole(D: dict, R: pd.DataFrame, caso: dict | None) -> pd.DataFrame:
    """Una riga per regola e periodo: medie tra le famiglie vere, e le stesse per i segnali tirati a caso."""
    F = _per_famiglia(D)
    f = {"in_positivo": lambda c: quota(c.su[0], c.n), "in_positivo_costi_005": lambda c: quota(c.su[1], c.n), "in_positivo_senza_costi": lambda c: quota(c.su[2], c.n), "battono_tenere": lambda c: quota(c.batte, c.n), "battono_titoli_di_stato": lambda c: quota(c.oltre, c.n), "fermi": lambda c: quota(c.fermi, c.n),
         "salvati": lambda c: quota(c.salvati, c.n - c.su[0, :1]), "rovinati": lambda c: quota(c.su[0, :1] + c.salvati - c.su[0], c.su[0, :1]), "guadagno_tipico": lambda c: np.expm1(quota(c.somme["log"], c.n)),
         "abilita": lambda c: quota(c.somme["t"], c.n), "abilita_in_piu": lambda c: quota(c.somme["dt"], c.n), "capitale_in_gioco": lambda c: quota(c.somme["capitale"], c.n), "cambi_all_anno": lambda c: quota(c.somme["cambi"], c.n),
         "caduta_peggiore": lambda c: quota(c.somme["caduta"], c.n)}
    V = {k: (media(F["vere"], g), media(F["caso"], g)) for k, g in f.items()}
    o = []
    for p, periodo in enumerate(P):
        d = pd.DataFrame({"n": np.arange(len(R)), "gruppo": R["gruppo"].to_numpy(), "regola": R["nome"].to_numpy(), "periodo": periodo})
        for k, (v, c) in V.items():
            d[k] = v[:, p]
            if k in ("in_positivo", "abilita_in_piu", "guadagno_tipico", "salvati", "rovinati"):
                d[f"{k}_a_caso"] = c[:, p]
        if caso:
            d["abilita_in_piu_campione"] = caso["dt"][:, p]                     # i 64 metodi per famiglia su cui si misura la fortuna: deve somigliare alla media di tutti
            for k in ("p", "p_tutte"):
                d[f"{k}_fortuna"] = caso[k][:, p]
        o.append(d)
    o = pd.concat(o, ignore_index=True)
    if caso:
        t = o.pivot(index="n", columns="periodo", values="abilita_in_piu")
        ok = (t["2018-22"] > 0) & (t["dal 2023"] > 0) & (o[o["periodo"] == "otto anni"].set_index("n")["p_tutte_fortuna"] < 0.05)
        o["serve"] = o["n"].map(ok & (R["gruppo"] != "a caso"))
    return o


def modi(D: dict, R: pd.DataFrame) -> pd.DataFrame:
    """Per i modelli: come si legge la probabilità. Per gli altri: verso e versione. Al budget fisso del 100% e in media su tutte le regole."""
    vere, righe = (R["gruppo"] != "a caso").to_numpy(), []
    for fonte, d in D.items():
        C = list(d["famiglie"].values())
        tn, su, tt, dt = (sum(getattr(c, k) for c in C) for k in ("tn", "tsu", "tt", "tdt"))
        for i, t in enumerate(d["tipi"]):
            for p, periodo in enumerate(P):
                if tn[i, p]:
                    righe.append({"fonte": SETTORI[fonte], "come": t, "periodo": periodo, "metodi": int(tn[i, p]), "in_positivo_budget_100": su[i, 0, p] / tn[i, p], "in_positivo_media_regole": su[i, vere, p].mean() / tn[i, p], "abilita_budget_100": tt[i, 0, p] / tn[i, p],
                                  "abilita_media_regole": tt[i, vere, p].mean() / tn[i, p]})
    return pd.DataFrame(righe)


LATI = {"solo compra": ("solo compra, segui", "solo vende, contrario"), "compra e vende allo scoperto": ("compra e vende, segui", "compra e vende, contrario"), "solo vende allo scoperto": ("solo vende, segui", "solo compra, contrario")}


def lati(D: dict, R: pd.DataFrame) -> pd.DataFrame:
    """Da che parte sta il metodo conta più del budget? Quanti vanno in positivo tra chi compra e basta, chi fa tutte e due le cose, chi vende e basta: metodi veri e segnali tirati a caso, tutti insieme."""
    vere, righe = (R["gruppo"] != "a caso").to_numpy(), []
    for chi, fonti in (("metodi veri", [f for f in D if f not in (*CASO, *DERIVATE)]), ("segnali tirati a caso", CASO)):
        for lato, tipi in LATI.items():
            tn, su = np.zeros(len(P)), np.zeros((len(R), len(P)))
            for f in fonti:
                for i, t in enumerate(D[f]["tipi"]):
                    if t in tipi:
                        for c in D[f]["famiglie"].values():
                            tn, su = tn + c.tn[i], su + c.tsu[i]
            righe += [{"chi": chi, "lato": lato, "periodo": p, "metodi": int(tn[j]), "in_positivo_budget_100": su[0, j] / tn[j], "in_positivo_budget_25": su[2, j] / tn[j], "in_positivo_media_regole": su[vere, j].mean() / tn[j]} for j, p in enumerate(P) if tn[j]]
    return pd.DataFrame(righe)


CAMBI = {"fino a 25": (0, 25), "da 25 a 100": (25, 100), "da 100 a 250": (100, 250), "oltre 250": (250, np.inf)}


def cambi_e_regole(D: dict, R: pd.DataFrame) -> pd.DataFrame:
    """Le regole aiutano perché scelgono bene o perché fanno operare di meno? Famiglie divise per quante volte l'anno si compra o si vende l'intero capitale, a budget pieno; per ogni tipo di regola, abilità aggiunta e quota in positivo. Media tra le famiglie."""
    righe = []
    for p, periodo in enumerate(P):
        for chi, C in _per_famiglia(D).items():
            C = [c for c in C if c.n[p] >= 20]
            anno = np.array([c.somme["cambi"][0, p] / c.n[p] for c in C])
            for classe, (da, a) in CAMBI.items():
                q = [c for c, x in zip(C, anno) if da <= x < a]
                if q:
                    r = {"periodo": periodo, "chi": {"vere": "metodi veri", "caso": "segnali tirati a caso"}[chi], "cambi_all_anno": classe, "famiglie": len(q), "metodi": int(sum(c.n[p] for c in q)), "in_positivo_budget_100": np.mean([c.su[0, 0, p] / c.n[p] for c in q]), "abilita_budget_100": np.mean([c.somme["t"][0, p] / c.n[p] for c in q])}
                    for g in R["gruppo"].unique():
                        k = (R["gruppo"] == g).to_numpy()
                        r |= {f"abilita_in_piu: {g}": np.mean([c.somme["dt"][k, p].mean() / c.n[p] for c in q]), f"in_positivo: {g}": np.mean([c.su[0, k, p].mean() / c.n[p] for c in q])}
                    righe.append(r)
    return pd.DataFrame(righe)


def distribuzione(D: dict) -> pd.DataFrame:
    """Quanti metodi per fascia di guadagno, budget fisso al 100%: veri e a caso."""
    F, righe = _per_famiglia(D), []
    for p, periodo in enumerate(P):
        for chi, C in F.items():
            q = np.mean([c.casse[0, p] / max(1, c.n[p]) for c in C], axis=0)
            righe += [{"periodo": periodo, "metodi": chi, "guadagno_da": np.expm1(E.FONDO + i * E.LARGO), "quota": x} for i, x in enumerate(q) if x > 0]
    return pd.DataFrame(righe)


# ---------------------------------------------------------------- i migliori, e quanto è probabile che sia fortuna
def misura(A: np.ndarray, Be: np.ndarray, K: np.ndarray, r: np.ndarray) -> dict[str, np.ndarray]:
    """Guadagno, abilità e caduta di ogni periodo, da settimane già calcolate: (coppie, settimane)."""
    o = M.tratti(A.T[None].copy(), Be.T[None].copy(), K.T[None].copy(), E.PEZZI, E.COSTO)
    q = {}
    for nome, s in E.PERIODI.items():
        z = E.settimane(nome)
        x = M.periodo(o, s, float(r[z.start * 7:z.stop * 7].mean()), E.COSTO)
        q |= {f"guadagno {nome}": x["cresce"][0][0] - 1, f"abilità {nome}": x["t"][0], f"caduta {nome}": x["caduta"][0], f"investito {nome}": x["espo"][0] / (7 * (z.stop - z.start))}
    return q


def per_caso(finti: np.ndarray, vero: float) -> float:
    """Quanto spesso il caso fa almeno altrettanto. Chi resta sempre fermo non ha un'abilità da misurare: per lui vale 100%."""
    return (1 + (finti >= vero).sum()) / (len(finti) + 1) if np.isfinite(vero) else 1.0


def migliori(D: dict, b, v8: Path, lavoro: Path, g: dict, processi: int, quanti: int = 5) -> pd.DataFrame:
    """I primi per famiglia, periodo e criterio, con la probabilità che siano fortuna contando i tentativi della famiglia, tutte le famiglie (Holm) e tutti i tentativi insieme."""
    veri = {(f, k): c for f, d in D.items() if f not in CASO for k, c in d["famiglie"].items()}
    tutti = np.max([c.caso for c in veri.values()], axis=0)                     # periodi x mercati: il migliore di tutti i tentativi in ogni mercato finto
    righe = []
    for (f, k), c in veri.items():
        for (p, criterio), v in c.cima.items():
            for posto, (x, i, r, _) in enumerate(v[:quanti]):
                righe.append((U.FONTI.index(f), int(i), int(r), f, k, p, criterio, posto + 1, x))
    d = pd.DataFrame(righe, columns=["fonte_n", "metodo_n", "regola_n", "fonte", "famiglia", "periodo", "criterio", "posto", "valore"])
    coppie, dove = np.unique(d[["fonte_n", "metodo_n", "regola_n"]].to_numpy(), axis=0, return_inverse=True)
    q = pd.DataFrame(misura(*U.settimane(coppie, b, v8, lavoro, g, processi), b.r["1d"])).iloc[dove.ravel()].reset_index(drop=True)
    d = pd.concat([d, q], axis=1)
    j = {p: i for i, p in enumerate(E.PROVE)}
    t = d.apply(lambda x: x[f"abilità {x['periodo']}"], axis=1).to_numpy(float)
    d["p_da_sola_famiglia"] = [per_caso(veri[f, k].caso[j[p]], y) for f, k, p, y in zip(d["fonte"], d["famiglia"], d["periodo"], t)]
    d["p_tutti_i_tentativi"] = [per_caso(tutti[j[p]], y) for p, y in zip(d["periodo"], t)]
    # Holm: la p migliore di ogni famiglia, corretta per quante famiglie si sono guardate
    d["p_holm"] = 1.0
    for p in E.PROVE:
        s = d[(d["periodo"] == p) & (d["criterio"] == "abilità") & (d["posto"] == 1)].sort_values("p_da_sola_famiglia")
        h = np.minimum(1, np.maximum.accumulate(s["p_da_sola_famiglia"].to_numpy() * np.arange(len(s), 0, -1)))
        m = dict(zip(zip(s["fonte"], s["famiglia"]), h))
        q = d["periodo"] == p
        d.loc[q, "p_holm"] = np.maximum([m[x] for x in zip(d.loc[q, "fonte"], d.loc[q, "famiglia"])], np.minimum(1, d.loc[q, "p_da_sola_famiglia"] * len(s)))
    prima = {"dal 2023": ["guadagno 2018-22"], "dal 2024": ["guadagno 2018-23"], "otto anni": ["guadagno 2018-22", "guadagno dal 2023"]}
    d["in_positivo_anche_prima"] = [all(x[c] > 0 for c in prima[x["periodo"]]) for _, x in d.iterrows()]
    d["giudizio"] = np.where((d["p_tutti_i_tentativi"] < 0.05) & d["in_positivo_anche_prima"], "non è fortuna", np.where((d["p_holm"] < 0.05) & d["in_positivo_anche_prima"], "interessante", "coincidenza fino a prova contraria"))
    nomi = {}
    for f in d["fonte"].unique():
        s = E.apri(f, b, v8, lavoro)
        q = d[d["fonte"] == f]
        nomi |= {(f, i): (s.nome(int(i)), s.tipi[int(s.tipo[int(i)])]) for i in q["metodo_n"].unique()}
    d["metodo"] = [nomi[x][0] for x in zip(d["fonte"], d["metodo_n"])]
    d["come"] = [nomi[x][1] for x in zip(d["fonte"], d["metodo_n"])]
    d["regola"] = g["R"]["nome"].to_numpy()[d["regola_n"]]
    d["fonte"] = d["fonte"].map(SETTORI)
    return d.drop(columns=["fonte_n", "regola_n", "valore"])


# ---------------------------------------------------------------- uso reale
def uso_reale(d: dict, b) -> tuple[pd.DataFrame, pd.DataFrame]:
    """d: quello che esce da uso_reale.py (o da famosi.py). Guadagni di ogni modo di scegliere e quanto è facile che siano fortuna, più l'elenco di chi è stato seguito da solo."""
    r, n0 = b.r["1d"], E.GIRI[0]
    mercato = np.array([np.prod(1 + r[t * 7:t * 7 + 7]) - 1 for t in range(n0, B.SETTIMANE)])
    segni = np.random.default_rng([B.SEME, 5]).choice([-1.0, 1.0], (4000, B.SETTIMANE - n0))
    righe, modi = [], [(k, m, c, q, y) for k, x in d.items() for (m, c, q), y in x["settimane"].items()]
    E_ = np.stack([y - np.cov(y, mercato)[0, 1] / mercato.var(ddof=1) * mercato for *_, y in modi])      # tolto quello che viene dal solo salire o scendere del mercato
    t = lambda Z: Z.sum(-1) / np.sqrt((Z ** 2).sum(-1))  # noqa: E731
    vero, finto = t(E_), np.stack([t(E_ * s) for s in segni])
    for i, (k, m, c, q, y) in enumerate(modi):
        x = {"scelta": "metodo e regola di budget" if k == "testa" else "solo il metodo, budget fisso", "guarda": m, "criterio": c, "quanti": q}
        for p in ("dal 2023", "dal 2024", "dall'elezione di Trump", "da Trump in carica"):
            z = slice(E.settimane(p).start - n0, None)
            w = np.cumprod(1 + y[z])
            x |= {f"guadagno {p}": w[-1] - 1, f"tenere {p}": np.prod(1 + mercato[z]) * (1 - E.COSTO) - 1, f"caduta {p}": (w / np.maximum(1, np.maximum.accumulate(w)) - 1).min()}
        righe.append(x | {"p_da_solo": per_caso(finto[:, i], vero[i]), "p_contando_tutti_i_modi": per_caso(finto.max(1), vero[i])})
    return pd.DataFrame(righe), pd.concat([x["scelti"].assign(scelta=k) for k, x in d.items()], ignore_index=True)


# ---------------------------------------------------------------- un metodo alla volta, con tutte le regole
def tutte_le_regole(b, g: dict, S: np.ndarray | dict, lato: float = 1.0) -> pd.DataFrame:
    """Un metodo solo che compra e basta (posizioni alle 00:00, o i cinque numeri del giorno) con le 164 regole."""
    d = S if isinstance(S, dict) else {k: v for k, v in zip("gxuse", (S * b.r["1d"], S, 0 * S, S, S))}
    d = {k: np.asarray(v, np.float32).reshape(-1, 1) for k, v in d.items()}
    A, Be, K, C = M.corri(d, g["R"], g["contesto"], g["calendario"], g["climi"], E.COSTO, np.array([lato]), g["tratto"])
    o = pd.DataFrame(misura(A[:, :, 0], Be[:, :, 0], K[:, :, 0], b.r["1d"]))
    o.insert(0, "regola", g["R"]["nome"].to_numpy())
    o.insert(0, "gruppo", g["R"]["gruppo"].to_numpy())
    o["capitale in gioco"] = C[:, :, 0].sum(1) / len(d["g"])
    o["cambi all'anno"] = K[:, :, 0].sum(1) / 8
    x = A[:, :, 0] + (1 - Be[:, :, 0] / 7) * E.cassa()                            # la parte non investita in titoli di Stato
    for p in P:
        w = np.cumprod(1 + x[:, E.settimane(p)], axis=1)
        o[f"con titoli di Stato {p}"], o[f"caduta con titoli di Stato {p}"] = w[:, -1] - 1, (w / np.maximum(1, np.maximum.accumulate(w, axis=1)) - 1).min(1)
    return o


def _rarita(vero: np.ndarray, finti: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """vero: regole x periodi; finti: prove x regole x periodi. Quanto spesso il caso fa almeno altrettanto: per la regola da sola, e per la migliore di tutte, ognuna misurata con le sue oscillazioni."""
    n, sd = len(finti) + 1, finti.std(0)
    ok = sd > 1e-6                                                              # una regola uguale al budget fisso non può aiutare
    zeta, zf = (np.where(ok, (v - finti.mean(0)) / np.where(ok, sd, 1), 0) for v in (vero, finti))
    return np.where(ok, (1 + (finti >= vero).sum(0)) / n, 1), np.where(ok, (1 + (zf.max(1)[:, None] >= zeta).sum(0)) / n, 1)


def spostando(quote: np.ndarray, d: dict, r: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Un metodo con tanti budget (regole x giorni), ognuno spostato nel tempo. Abilità e guadagno: (spostamenti, regole, periodi). Riga k: il budget di k settimane prima, in tondo; la riga 0 è quella vera."""
    W = B.SETTIMANE
    dove = (np.arange(G.T) - 7 * np.arange(W)[:, None]) % G.T
    t, cresce = np.empty((W, len(quote), len(P))), np.empty((W, len(quote), len(P)))
    for i, q in enumerate(quote):
        f = q.astype(float)[dove]
        ieri = np.concatenate([np.zeros((W, 1)), f[:, :-1] * d["e"][:-1]], axis=1)
        cambi = np.abs(f * d["s"] - ieri) + f * d["u"]
        A = np.maximum(0.05, 1 + f * d["g"] - E.COSTO * cambi).reshape(W, W, 7).prod(2) - 1
        Be, K = ((v.reshape(W, W, 7)).sum(2) for v in (f * d["x"], cambi))
        for j, p in enumerate(P):
            z = E.settimane(p)
            m = float(r[z.start * 7:z.stop * 7].mean())
            e = (A[:, z] - m * Be[:, z])
            v = ((e + E.COSTO * K[:, z]) ** 2).sum(1)
            t[:, i, j] = np.where(v > 1e-8, e.sum(1) / np.sqrt(np.maximum(v, 1e-12)), 0)
            cresce[:, i, j] = (1 + A[:, z]).prod(1) - 1
    return t, cresce


def aiuto(b, g: dict, S: np.ndarray | dict, lato: float = 1.0, mondi: int = 2000, blocco: int = 250) -> pd.DataFrame:
    """Quanto è facile che una regola di budget sembri aiutare questo metodo per caso. Due controlli:
    segni girati: in ogni mercato finto il guadagno in più di ogni settimana cambia segno a sorte e le regole si rifanno giorno per giorno. Lì il metodo non ha ragione ma paga i costi, quindi chi investe meno sembra già bravo: è severo;
    budget spostati: il metodo resta quello vero, e il budget di ogni regola, sempre lo stesso, si sposta nel tempo di 1, 2, ... 413 settimane. Se aiuta lo stesso, il momento scelto dalla regola non conta."""
    r = b.r["1d"].astype(float)
    d = S if isinstance(S, dict) else {k: v for k, v in zip("gxuse", (S * r, S, 0 * S, S, S))}
    d = {k: np.asarray(v, float).ravel() for k, v in d.items()}
    mu, W, n_r = float(r.mean()), B.SETTIMANE, len(g["R"])
    colonne = lambda n: {k: np.repeat(v[:, None], n, axis=1).astype(np.float32) for k, v in d.items()}  # noqa: E731
    giro = lambda x, n, q, quote=None: M.corri(x, g["R"], g["contesto"], g["calendario"], g["climi"], E.COSTO, np.full(n, lato), g["tratto"], q, quote)  # noqa: E731

    segni = np.random.default_rng([B.SEME, 92]).choice([-1.0, 1.0], (mondi, W))
    finti, q = np.empty((mondi, n_r, len(P))), None
    for a in range(0, mondi, blocco):
        s = np.repeat(segni[a:a + blocco], 7, axis=1).T
        n = s.shape[1]
        x = colonne(n) | {"g": (mu * d["x"][:, None] + s * (d["g"] - mu * d["x"])[:, None]).astype(np.float32)}
        rf = mu + s * (r - mu)[:, None]
        q = giro(x, n, q if q is not None and q[0].shape[2] == n else None)
        o = M.tratti(*q[:3], E.PEZZI, E.COSTO)
        for j, (nome, z) in enumerate(E.PERIODI.items()):
            w = E.settimane(nome)
            t = np.nan_to_num(M.periodo(o, z, rf[w.start * 7:w.stop * 7].mean(0), E.COSTO)["t"])
            finti[a:a + n, :, j] = (t - t[0]).T

    quote = np.empty((n_r, G.T, 1), np.float32)
    giro(colonne(1), 1, None, quote)
    t, cresce = spostando(quote[:, :, 0], d, r)
    dt = t - t[:, :1]
    vero = dt[0]
    c, (p1, p2), (p3, p4) = {}, _rarita(vero, finti), _rarita(vero, dt[1:])
    for j, p in enumerate(P):
        c |= {f"abilità aggiunta {p}": vero[:, j], f"p segni girati {p}": p1[:, j], f"p segni girati, 164 regole {p}": p2[:, j], f"p budget spostati {p}": p3[:, j], f"p budget spostati, 164 regole {p}": p4[:, j],
              f"guadagno tipico con budget spostati {p}": np.median(cresce[1:, :, j], axis=0)}
    return pd.DataFrame(c)


def halving(b) -> tuple[pd.DataFrame, pd.DataFrame]:
    """La regola che sposta di più i conti guarda solo quanti mesi sono passati dall'halving. Applicata a chi tiene Bitcoin: i giorni in cui ha comprato e venduto, e quanto cambia il guadagno vendendo o ricomprando in altri mesi."""
    r, t = b.r["1d"].astype(float), pd.date_range(B.DA, periods=G.T, freq="D").as_unit("ns")
    mesi = X.leggi(t, "eventi/giorni_dal_halving.csv", "days_since_halving").to_numpy(float) / 30.44

    def dentro(vende: float, ricompra: float) -> np.ndarray:
        return ((mesi < vende) | (mesi >= ricompra)).astype(float)

    def guadagno(q: np.ndarray, p: str) -> float:
        z = E.settimane(p)
        return float(np.prod((1 + q * r - E.COSTO * np.abs(np.diff(q, prepend=0)))[z.start * 7:z.stop * 7]) - 1)

    q = dentro(18, 30)
    cambi = np.flatnonzero(np.diff(q, prepend=1 - q[0]))
    fine = [*cambi[1:], G.T]
    giorni = pd.DataFrame([{"dal": t[i].date(), "al": t[j - 1].date(), "posizione": "in Bitcoin" if q[i] else "fuori", "Bitcoin nel frattempo": np.prod(1 + r[i:j]) - 1} for i, j in zip(cambi, fine)])
    altri = pd.DataFrame([{"vende al mese": v, "ricompra al mese": c, **{f"guadagno {p}": guadagno(dentro(v, c), p) for p in P}} for v, c in MESI])
    return giorni, altri


def rientri(chiusure: pd.Series, volte=("2012-11-28", "2016-07-09", "2020-05-11")) -> pd.DataFrame:
    """Che cosa ha fatto Bitcoin dopo che la regola dell'halving ha ricomprato (mese 30). Chiusure orarie. Nel 2015 si è prima degli otto anni del backtest."""
    o = []
    for v in volte:
        t = pd.Timestamp(v, tz="UTC") + np.ceil(30 * 30.44) * pd.Timedelta(days=1)
        dopo = chiusure.loc[t:t + pd.Timedelta(days=365)] / chiusure.loc[t] - 1
        o.append({"halving": v, "rientro": t.date(), "prezzo": chiusure.loc[t], **{f"dopo {g} giorni": dopo.loc[t + pd.Timedelta(days=g)] for g in (30, 90, 180, 365)}, "momento peggiore nei primi 90 giorni": dopo.loc[:t + pd.Timedelta(days=90)].min(), "momento peggiore in un anno": dopo.min()})
    return pd.DataFrame(o)


def main() -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    a = argparse.ArgumentParser()
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--risultati", type=Path, default=G.BASE / "risultati")
    a.add_argument("--processi", type=int, default=4)
    x = a.parse_args()
    x.risultati.mkdir(parents=True, exist_ok=True)
    b = B.Banco(B.C.orario())
    g = E.impianto(b, x.lavoro)
    D = leggi(x.lavoro)
    out = lambda d, n: (d.to_csv(x.risultati / f"{n}.csv", index=False, float_format="%.5g"), print(n, d.shape, flush=True))  # noqa: E731
    out(riepilogo(D, g["R"]), "riepilogo")
    out(scelte_sul_passato(D, g["R"]), "scelte_sul_passato")
    out(regola_per_famiglia(D, g["R"]), "regola_per_famiglia")
    out(famiglie(D, g["R"]), "famiglie")
    out(famiglie_e_regole(D, g["R"]).round(4), "famiglie_e_regole")
    out(regole(D, g["R"], fortuna(x.lavoro)), "regole")
    out(modi(D, g["R"]), "modi")
    out(lati(D, g["R"]), "lati")
    out(cambi_e_regole(D, g["R"]), "cambi_e_regole")
    out(distribuzione(D), "distribuzione")
    out(migliori(D, b, x.v8, x.lavoro, g, x.processi), "migliori")
    with open(x.lavoro / "uso_reale.pkl", "rb") as f:
        u, scelti = uso_reale(pickle.load(f), b)
    out(u, "uso_reale")
    out(scelti, "uso_reale_scelti")
    # il modello a ore di V8, l'unico che non era fortuna, e tenere Bitcoin: con tutte le regole
    s = pd.read_pickle(x.lavoro / "ore_scheda.pkl")
    i = int(np.flatnonzero(s["nome"] == "modello a ore di V8")[0])
    d = {k: np.load(x.lavoro / f"ore_{k}.npy", mmap_mode="r") for k in "gxuse"}
    vivo = {k: d[k][:, :, i].sum(0) for k in "gxu"} | {k: d[k][:, i] / 100 for k in "se"}
    for chi, nome in ((vivo, "modello_a_ore"), (np.ones(G.T), "tenere_bitcoin")):
        out(pd.concat([tutte_le_regole(b, g, chi), aiuto(b, g, chi)], axis=1), nome)
    for d, nome in zip(halving(b), ("halving", "halving_altri_mesi")):
        out(d, nome)
    out(rientri(B.C.orario()["close"]), "halving_rientri")
    if (x.lavoro / "caso_esatto_spostati.npz").exists():
        out(regole_spostate(x.lavoro, g["R"]), "regole_spostate")
    if (x.lavoro / "caso_esatto_mesi.npz").exists():
        out(controllo_in_piu(x.lavoro, g["R"]), "controllo_in_piu")
    out(pd.read_csv(x.lavoro / "giudice_pagella.csv"), "giudice")
    tot = sum(c.metodi for f, q in D.items() for c in q["famiglie"].values())
    veri = sum(c.metodi for f, q in D.items() if f not in CASO for c in q["famiglie"].values())
    out(pd.DataFrame([{"metodi": veri, "regole": len(g["R"]), "tentativi": veri * len(g["R"]), "metodi_a_caso": tot - veri, **{f"tenere {p}": v - 1 for p, v in g["tenere"].items()}}]), "totale")


if __name__ == "__main__":
    main()
