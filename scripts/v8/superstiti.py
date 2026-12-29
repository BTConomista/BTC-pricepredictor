"""Backtest V8, aggiunto dopo aver visto i risultati: i pochi metodi che su 8 anni sembrano più della fortuna, messi alla prova uno per uno.

    python scripts/v8/superstiti.py prove vicini vivo media spostati probabilita --lavoro CARTELLA --out analysis/backtest-v8/risultati

- prove: guadagno anno per anno con quattro costi, eseguito una candela dopo, sui prezzi di altre borse.
- vicini: il modello a 12 ore con altri orizzonti, altre soglie e altri numeri casuali. Se funziona solo con i numeri scelti è fortuna; se funziona anche intorno, no.
- vivo: lo stesso con i soli ingredienti che si leggono in tempo reale (candele Bitstamp, come il modello orario di V7).
- media: la media di tutte le varianti di `vicini` e di `vivo`, orizzonti da 6 a 24 ore e soglie dal 2 all'8%: così non conta quale sia andata meglio.
- probabilita: la tabella finale. Che il segnale sia fortuna, contando tutti i metodi provati su 8 anni; e che valga più dei costi, guardando solo il 2024-25.
- spostati, per i segnali lenti: gli stessi segnali contro un mercato spostato di un numero di settimane qualsiasi. I segni a caso trattano ogni settimana come nuova; lo spostamento conserva i periodi lunghi di salita e discesa, quindi è più severo con chi cambia idea poche volte in 8 anni.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import multiprocessing
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import banco as B
import giudizio as J
import numpy as np
import pandas as pd
from scipy.stats import norm

F, TUTTO, MINIMO = np.float32, slice(0, B.SETTIMANE), 312
BORSE = {"Binance": "binance_btcusdt", "Coinbase": "coinbase_btcusd"}
COSTI = {"0,10%": 0.001, "0,05%": 0.0005, "0,02%": 0.0002, "nessuno": 0.0}
ANNI = {str(2018 + k): slice(round(k * 365.25 / 7), min(round((k + 1) * 365.25 / 7), B.SETTIMANE)) for k in range(8)}
PERIODI = {"2018-23": B.PASSATO, "2024-25": B.PROVA, "2018-25": TUTTO}
SPOSTA = np.arange(20, B.SETTIMANE - 19)                                       # settimane di spostamento: mai meno di 20
OGNI, LIVELLI = 4, np.array([3.0, 3.5, 4.0, 4.5])                               # i gruppi di sosia si contano in uno spostamento su 4
VICINI, SOGLIE = [(h, B.SEME) for h in (6, 8, 10, 12, 14, 16, 20, 24)] + [(12, B.SEME + k) for k in (1, 2, 3)], (0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08)
SCELTI = [  # parte, famiglia, regola, candela, versione, verso: i primi su 8 anni a ogni livello di costo (uno per tipo di idea), il migliore dal 2024, e le ore 21-23
    ("apprendimento_ore", "apprendimento automatico", "gradient boosting sulle ore, a 1 ore, solo se convinto 5%", "1h", 0, 1),
    ("apprendimento_ore", "apprendimento automatico", "analisi discriminante sulle ore, a 1 ore, solo se convinto 5%", "1h", 0, 1),
    ("apprendimento_ore", "apprendimento automatico", "gradient boosting sulle ore, a 12 ore, solo se convinto 5%", "1h", 1, 1),
    ("apprendimento_ore", "apprendimento automatico", "gradient boosting sulle ore, a 12 ore, finché non è convinto del contrario 5%", "1h", 0, 1),
    ("prezzi", "candele semplici", "inside bar, 3 candele", "1h", 0, -1),
    ("prezzi", "Smart Money Concepts", "fair value gap grande, 3 candele", "4h", 0, 1),
    ("prezzi", "CCI, MFI e altri oscillatori", "CCI 14, solo oltre -150/150", "6h", 0, 1),
    ("orologio", "ore del giorno", "dalle 21 alle 23, tutti i giorni", "1h", 1, 1),
    ("orologio", "sessioni", "dopo la sessione america, 2 ore", "1h", 2, -1),     # compra alle 21 UTC per 2 ore, solo se nelle 8 ore prima si è scesi
    ("esterni", "posizioni COT", "gestori su fed_funds: alta (oltre il 50%) rispetto a 365 giorni", "1d", 0, 1),
    ("esterni", "tassi", "yc_aaa_5Y: sale in 365 giorni", "1d", 0, -1),
    ("esterni", "economia (versioni dell'epoca)", "CPIAUCSL crescita annua: alta (oltre il 50%) rispetto a 730 giorni", "1d", 0, -1),
    ("esterni", "economia (versioni dell'epoca)", "CPIAUCSL crescita annua: sale in 90 giorni", "1d", 0, -1),
    ("esterni", "altri mercati", "NG_F: sale in 30 giorni", "1d", 0, -1),
]
_g: dict = {}


def altra_borsa(f: str) -> B.Banco:
    """Gli stessi istanti sui prezzi di un'altra borsa; se manca un'ora vale l'ultimo prezzo."""
    d = B.C.orario(f)
    return B.Banco(d.reindex(pd.date_range(d.index[0], max(d.index[-1], B.FINE), freq="h").as_unit("ns")).ffill())


def spostati(P: np.ndarray, r: np.ndarray, costi: np.ndarray, sposta: np.ndarray, tutto: bool = False):
    """Punteggio netto (nel verso migliore) di regole giornaliere contro il mercato spostato di k settimane: (spostamenti, regole). r: rendimenti giornalieri; costi: totale per regola."""
    w = len(r) // 7
    R = np.stack([np.roll(r - r.mean(), 7 * int(k)).reshape(w, 7) for k in sposta], axis=1).astype(F)      # settimane, spostamenti, giorni
    e = np.matmul(R, P.reshape(w, 7, -1).astype(F))                                                         # settimane, spostamenti, regole
    s = np.sqrt((e ** 2).sum(0))
    vive = (e != 0).sum(0) >= MINIMO
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(vive & (s > 0), (np.abs(e.sum(0)) - costi) / s, -np.inf)
    return (z, e, s) if tutto else z


def _sposta(a: int):
    P, q = _g["P"][:, a:a + 400].astype(F) / 100, np.r_[0, SPOSTA]
    out, presi = np.full(len(q), -np.inf), []
    for v in B.VERSIONI:
        p = J.versione(P, v)
        k = B.COSTO * np.abs(np.diff(p, axis=0, prepend=0)).sum(0)
        z, e, s = spostati(p, _g["r"], k, q, tutto=True)
        out = np.maximum(out, z.max(1))
        for j in range(0, len(q), OGNI):
            i = np.flatnonzero(z[j] >= LIVELLI[0])
            if len(i):
                presi.append((j, z[j, i], e[:, j, i] / s[j, i]))
    return out, presi


def spostamenti(b: B.Banco, stati: np.ndarray, basi: pd.DataFrame, processi: int = 4) -> tuple[np.ndarray, np.ndarray]:
    """Tutte le regole che decidono una volta al giorno, contro il mercato vero (prima riga) e contro quello spostato: il punteggio migliore, e quanti metodi diversi oltre ogni livello."""
    _g.update(P=stati[:, (basi["passo"] == "1d").to_numpy()], r=b.r["1d"])
    with ProcessPoolExecutor(processi, mp_context=multiprocessing.get_context("fork")) as ex:
        R = list(ex.map(_sposta, range(0, _g["P"].shape[1], 400)))
    quanti = []
    for j in range(0, len(SPOSTA) + 1, OGNI):
        x = [(z, e) for _, l in R for i, z, e in l if i == j]
        if not x:
            quanti.append(np.zeros(len(LIVELLI), int))
            continue
        z, Z = np.concatenate([y[0] for y in x]), np.concatenate([y[1] for y in x], axis=1)
        i = np.argsort(-z)
        quanti.append((B.Gruppi(B.sosia(Z[:, i])).massimo(z[i])[:, None] >= LIVELLI).sum(0))
    return np.max([m for m, _ in R], axis=0), np.array(quanti)


def _vicino(arg):
    import apprendimento as A
    import modello_ore as M
    warnings.simplefilter("ignore")
    h, seme = arg
    b, Z, c, i0 = (_g[k] for k in ("b", "Z", "c", "i0"))
    i1, r = i0 + len(b.t["1h"]), np.r_[np.log(c[h:] / c[:-h]), np.zeros(h)]
    s = A.cammina(Z, (r > 0).astype(int), h, i0, i1, None, lambda: M.modello(seme), 13 * 168)[i0:i1]
    righe, tutte = [], np.maximum(np.column_stack(list(A.letture(s, h, SOGLIE).values())), 0).astype(F)
    for q, P in zip(SOGLIE, tutte.T):
        m = B.Magazzino.da(b, P[:, None], "1h", pd.DataFrame({"i": [0]})).scegli([0])
        for k, d in PERIODI.items():
            t, x = m.punteggi(d)
            righe.append({"ore": h, "seme": seme - B.SEME, "soglia": q, "periodo": k, "nel_mercato": P[d.start * 168:d.stop * 168].mean(), "punteggio_senza_costi": t[0], "costo_010_in_punti": x[0]} | {f"guadagno {n}": B.racconto(b, P, "1h", d, f)["guadagno"] for n, f in COSTI.items()})
    return righe, tutte.mean(1)


def media(b: B.Banco, P: np.ndarray, ingredienti: str) -> pd.DataFrame:
    """La media delle varianti e, accanto, tenere sempre: periodo per periodo, un'ora dopo e su altre borse. `stessa_quota_sempre`: tenere sempre la quota media del modello."""
    righe, tutti = [], PERIODI | ANNI
    E = B.segni(9999, B.SETTIMANE, B.SEME + 8)
    for come, banco, p in [("normale", b, P), ("un'ora dopo", b, np.r_[0, P[:-1]])] + [(k, altra_borsa(f), P) for k, f in BORSE.items()] + [("comprare e tenere", b, np.ones(len(P), F))]:
        m = B.Magazzino.da(banco, p[:, None], "1h", pd.DataFrame({"i": [0]})).scegli([0])
        for k, d in tutti.items():
            e = m.eccesso(d)
            t, c = m.punteggi(d)
            q = {n: B.racconto(banco, p, "1h", d, f) for n, f in COSTI.items()}
            ore = slice(d.start * 168, d.stop * 168)
            righe.append({"ingredienti": ingredienti, "prova": come, "periodo": k, "nel_mercato": p[ore].mean(), "stessa_quota_sempre": np.prod(1 + p[ore].mean() * banco.r["1h"][ore]) - 1, "cambi": q["nessuno"]["operazioni"] * 2, "punteggio_senza_costi": t[0], "costo_010_in_punti": c[0], "p_solo_senza_costi": B.p_solo(e, 0 * m.k[d], E[:, :len(e)], t)[0]}
                         | {f"{x} {n}": v[x] for x in ("guadagno", "sharpe", "caduta") for n, v in q.items()})
    return pd.DataFrame(righe)


def vicini(lavoro: Path, out: Path, processi: int = 4, vivo: bool = False) -> None:
    import modello_ore as M
    b = B.Banco(B.C.orario())
    if vivo:
        import ore_vive as OV
        X = OV.ingredienti(b.ore).loc["2013-06-01":]
    else:
        X = pd.read_pickle(lavoro / "indizi_ore.pkl").loc["2013-06-01":]
    _g.update(b=b, Z=M.matrice(X), c=b.ore["close"].reindex(X.index).to_numpy(float), i0=X.index.get_loc(B.DA))
    with ProcessPoolExecutor(processi, mp_context=multiprocessing.get_context("fork")) as ex:
        R = list(ex.map(_vicino, VICINI))
    q = pd.DataFrame([x for l, _ in R for x in l])
    q.to_csv(out / ("superstiti_vivo.csv" if vivo else "superstiti_vicini.csv"), index=False)
    np.save(lavoro / ("media_vivo.npy" if vivo else "media_vicini.npy"), np.mean([p for (_, p), (_, seme) in zip(R, VICINI) if seme == B.SEME], axis=0))
    q["netto"] = q["punteggio_senza_costi"] - q["costo_010_in_punti"]
    for k in PERIODI:
        for v in ("punteggio_senza_costi", "netto", "guadagno 0,10%", "guadagno 0,05%"):
            print(k, v, "\n", q[q["periodo"] == k].pivot_table(index=["ore", "seme"], columns="soglia", values=v).round(2).to_string())


def medie(lavoro: Path, out: Path) -> None:
    b = B.Banco(B.C.orario())
    for f, nome, ingredienti in (("media_vivo.npy", "superstiti_media_vivo.csv", "solo candele Bitstamp"), ("media_vicini.npy", "superstiti_media.csv", "tutti")):
        m = media(b, np.load(lavoro / f), ingredienti)
        m.to_csv(out / nome, index=False)
        print(ingredienti, "\n", m[["prova", "periodo", "nel_mercato", "stessa_quota_sempre", "cambi", "punteggio_senza_costi", "costo_010_in_punti", "p_solo_senza_costi", *(f"guadagno {k}" for k in COSTI), "sharpe 0,10%", "sharpe 0,05%", "caduta 0,10%", "caduta 0,05%"]].round(3).to_string())


def lenti(lavoro: Path, out: Path) -> None:
    b = B.Banco(B.C.orario())
    base, stati, basi = J.carica(lavoro, b)
    S = pd.DataFrame(SCELTI, columns=["parte", "famiglia", "nome", "passo", "versione", "verso"])
    S = S[S["passo"] == "1d"]
    trovate = J.ritrova(b, S, stati, basi, lavoro)
    m, n = spostamenti(b, stati, basi)
    righe = [{"metodo": "il migliore di tutte le regole giornaliere", "regole": int((basi["passo"] == "1d").sum()), "punteggio": m[0], "spostato_mediana": np.median(m[1:]), "spostato_95": np.quantile(m[1:], 0.95), "p": (1 + (m[1:] >= m[0]).sum()) / len(m)}]
    for x in S.itertuples():
        P = J.versione(np.nan_to_num(trovate[x.parte, x.famiglia, x.nome, x.passo]), B.VERSIONI[x.versione])[:, None]
        z = spostati(P, b.r["1d"], B.COSTO * np.abs(np.diff(P, axis=0, prepend=0)).sum(0), np.r_[0, SPOSTA])[:, 0]
        righe.append({"metodo": x.nome, "regole": 1, "punteggio": z[0], "spostato_mediana": np.median(z[1:]), "spostato_95": np.quantile(z[1:], 0.95), "p": (1 + (z[1:] >= z[0]).sum()) / len(z), "p_tutti": (1 + (m[1:] >= z[0]).sum()) / len(m)})
    pd.DataFrame(righe).to_csv(out / "superstiti_spostati.csv", index=False)
    q = pd.DataFrame({"livello": LIVELLI, "trovati": n[0], "attesi_per_caso": n[1:].mean(0), "caso_95": np.quantile(n[1:], 0.95, 0), "p": (1 + (n[1:] >= n[0]).sum(0)) / len(n), "probabilita_vero": np.where(n[0] > 0, np.clip(1 - n[1:].mean(0) / np.maximum(n[0], 1), 0, 1), np.nan)})
    q.to_csv(out / "superstiti_spostati_quanti.csv", index=False)
    print(pd.DataFrame(righe).round(3).to_string(), "\n", q.round(3).to_string())


def prove(lavoro: Path, out: Path) -> None:
    ora, b = time.time(), B.Banco(B.C.orario())
    base, stati, basi = J.carica(lavoro, b)
    S = pd.DataFrame(SCELTI, columns=["parte", "famiglia", "nome", "passo", "versione", "verso"])
    trovate = J.ritrova(b, S[S["famiglia"] != "ore del giorno"], stati, basi, lavoro)
    altre = {k: altra_borsa(f) for k, f in BORSE.items()}
    print(f"[{time.time() - ora:.0f}s] metodi rifatti", flush=True)
    righe, anni = [], []
    for x in S.itertuples():
        if x.famiglia == "ore del giorno":
            import orologio as R
            D, nomi, _ = R.disegni()
            P = np.tile(D[:, nomi.index(x.nome)], B.SETTIMANE).astype(F)
        else:
            P = trovate[x.parte, x.famiglia, x.nome, x.passo]
        P = x.verso * J.versione(np.nan_to_num(P), B.VERSIONI[x.versione])
        chi = {"metodo": x.nome, "candela": x.passo, "versione": B.VERSIONI[x.versione], "verso": B.VERSI[0] if x.verso > 0 else B.VERSI[1]}
        for come, banco, p in [("normale", b, P), ("una candela dopo", b, np.r_[0, P[:-1]])] + [(k, y, P) for k, y in altre.items()]:
            m = B.Magazzino.da(banco, p[:, None], x.passo, pd.DataFrame({"i": [0]}))
            m = m.scegli([0])
            for periodo, d in PERIODI.items():
                t, c = m.punteggi(d)
                q = {k: B.racconto(banco, p, x.passo, d, f) for k, f in COSTI.items()}
                righe.append(chi | {"prova": come, "periodo": periodo, "tenere": q["nessuno"]["tenere"], "nel_mercato": q["nessuno"]["nel_mercato"], "operazioni": q["nessuno"]["operazioni"], "punteggio_senza_costi": t[0], "costo_010_in_punti": c[0]} | {f"guadagno {k}": v["guadagno"] for k, v in q.items()} | {f"caduta {k}": v["caduta"] for k, v in q.items()} | {f"sharpe {k}": v["sharpe"] for k, v in q.items()})
        for a, d in ANNI.items():
            anni.append(chi | {"anno": a, "tenere": B.racconto(b, P, x.passo, d, 0.0)["tenere"]} | {f"guadagno {k}": B.racconto(b, P, x.passo, d, f)["guadagno"] for k, f in COSTI.items()})
    q, an = pd.DataFrame(righe), pd.DataFrame(anni)
    q.to_csv(out / "superstiti.csv", index=False)
    an.to_csv(out / "superstiti_anni.csv", index=False)
    pd.set_option("display.width", 250)
    print(q[["metodo", "prova", "periodo", "tenere", "nel_mercato", "operazioni", "punteggio_senza_costi", "costo_010_in_punti", *(f"guadagno {k}" for k in COSTI)]].round(3).to_string())
    print(an.pivot_table(index="metodo", columns="anno", values="guadagno 0,10%", sort=False).round(2).to_string())


def probabilita(lavoro: Path, out: Path) -> None:
    M = np.load(lavoro / "otto_anni_massimi.npz")["nessuno"]
    q = pd.concat([pd.read_csv(out / f).query("prova == 'normale'").assign(metodo=n) for f, n in (("superstiti_media_vivo.csv", "modello a ore, media di 56 varianti, solo candele Bitstamp"), ("superstiti_media.csv", "modello a ore, media di 56 varianti, tutti gli ingredienti"))]
                  + [pd.read_csv(out / "superstiti.csv").query("prova == 'normale'")], ignore_index=True)
    righe = []
    for m, d in q.groupby("metodo", sort=False):
        d = d.set_index("periodo")
        t, c = d.loc["2024-25", ["punteggio_senza_costi", "costo_010_in_punti"]]
        righe.append({"metodo": m, "punteggio_2018_25_senza_costi": d.loc["2018-25", "punteggio_senza_costi"], "p_fortuna_contando_tutti": float(B.p_tutti(M, d.loc["2018-25", "punteggio_senza_costi"])), "punteggio_2024_25_senza_costi": t}
                     | {f"supera_costi_{k}": float(norm.cdf(t - f * c)) for k, f in (("0,02%", 0.2), ("0,05%", 0.5), ("0,10%", 1.0))} | {f"guadagno_2024_25 {k}": d.loc["2024-25", f"guadagno {k}"] for k in COSTI})
    x = pd.DataFrame(righe)
    x.to_csv(out / "superstiti_probabilita.csv", index=False)
    print(x.round(3).to_string())


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("parti", nargs="+", choices=["prove", "vicini", "vivo", "media", "spostati", "probabilita"])
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    x = a.parse_args()
    x.out.mkdir(parents=True, exist_ok=True)
    for p in x.parti:
        {"prove": prove, "vicini": vicini, "vivo": lambda *y: vicini(*y, vivo=True), "media": medie, "spostati": lenti, "probabilita": probabilita}[p](x.lavoro, x.out)
