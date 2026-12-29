"""Backtest V9: ogni modello che dà una probabilità, e ogni modo di dividere il budget tra tanti metodi, uno per uno: con il budget pieno e con la regola di budget che fino ad allora aveva reso di più.

Per ognuno c'è anche la probabilità che il risultato a budget pieno sia fortuna, da solo e contando tutti quelli dell'elenco: mille mercati in cui il guadagno in più di ogni settimana cambia segno a sorte, lo stesso per tutti.

Sono i modelli da V3 a V8 e quelli con le notizie, più gli indicatori di V5 presi da soli; le loro 101.920 coppie e terne stanno solo nelle tabelle per famiglia. La lettura è la più semplice: tutto sul lato più probabile.

    python scripts/v9/uno_per_uno.py --v8 CARTELLA --lavoro CARTELLA
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from pathlib import Path

import conto as M
import famosi
import giorni as G
import numpy as np
import pandas as pd
import pronostici as Q
import tutti_i_budget as E

B = G.B
P = list(E.PERIODI)
VERSIONI = ("compra e vende", "solo compra")
INDICATORI = {                                                                  # i nomi brevi di V5, in parole
    "pos90": "posizione tra minimo e massimo di 90 giorni", "dgiu90": "distanza dal minimo di 90 giorni", "dsu90": "distanza dal massimo di 90 giorni", "affollamento": "giorni recenti passati vicino a questo prezzo",
    "fase": "stesso punto dei cicli passati", "dd": "distanza dal massimo storico", "g_ath": "giorni dal massimo storico",
    "mom30": "movimento in 30 giorni", "mom90": "movimento in 90 giorni", "z50": "distanza dalla media di 50 giorni", "sma200": "distanza dalla media di 200 giorni", "vol30": "oscillazioni degli ultimi 30 giorni",
    "mvrv": "MVRV", "puell": "Puell (guadagni dei miner)", "gpr30": "rischio geopolitico", "gpr30_365": "rischio geopolitico rispetto all'ultimo anno",
    "usd30": "dollaro in 30 giorni", "usd90": "dollaro in 90 giorni", "yen30": "dollaro/yen in 30 giorni", "t10_90": "tasso USA a 10 anni in 90 giorni", "reale": "tasso reale USA a 10 anni", "reale90": "tasso reale USA a 10 anni in 90 giorni",
    "curva": "tasso USA a 10 anni meno quello a 2", "liq28": "liquidità netta della Fed in 28 giorni", "liq91": "liquidità netta della Fed in 91 giorni",
    "ndx_leva": "fondi a leva sul Nasdaq", "ndx_leva28": "fondi a leva sul Nasdaq, in 28 giorni", "ndx_gestori": "gestori sul Nasdaq", "spx_leva": "fondi a leva sull'S&P 500", "spx_leva28": "fondi a leva sull'S&P 500, in 28 giorni", "spx_gestori": "gestori sull'S&P 500",
    "oro_fondi": "fondi sull'oro", "oro_fondi28": "fondi sull'oro, in 28 giorni", "vix_leva": "fondi a leva sul VIX", "vix_leva28": "fondi a leva sul VIX, in 28 giorni",
    "fng": "Fear & Greed", "fng30": "Fear & Greed in 30 giorni", "cot_leva": "fondi a leva sui future Bitcoin", "cot_leva28": "fondi a leva sui future Bitcoin, in 28 giorni", "cot_gestori": "gestori sui future Bitcoin", "cot_gestori28": "gestori sui future Bitcoin, in 28 giorni",
    "wiki7_90": "visite a Wikipedia, ultima settimana", "wiki30_365": "visite a Wikipedia, ultimo mese",
}
GRUPPI = {"ml": "apprendimento automatico", "ml_notizie": "apprendimento automatico con le notizie", "insiemi": "tutti gli indicatori insieme (V6)", "scelte": "le migliori combinazioni di V6", "regole3": "regole di V3", "modelli3": "modelli di V3", "logistiche4": "logistiche di V4", "oracoli": "modelli già addestrati"}


def fortuna(d: pd.DataFrame, r: np.ndarray, mondi: int = 1000, blocco: int = 100) -> pd.DataFrame:
    """Toglie le colonne settimana per settimana (guadagno prima dei costi e quanto Bitcoin c'era) e mette al loro posto le probabilità."""
    d = d.reset_index(drop=True)
    g, q = (np.stack(d.pop(c), axis=1) for c in ("_guadagni", "_bitcoin"))       # settimane x metodi
    segni = np.random.default_rng([B.SEME, 21]).choice([-1.0, 1.0], (mondi, len(g))).astype(np.float32)
    for p in ("dal 2023", "dal 2024", "otto anni"):
        z = E.settimane(p)
        e = g[z] - np.float32(r[z.start * 7:z.stop * 7].mean()) * q[z]          # il guadagno in più rispetto ad avere sempre la stessa quantità
        x = e / np.sqrt(np.maximum((e.astype(float) ** 2).sum(0), 1e-12)).astype(np.float32)
        t = np.nan_to_num(d[f"abilità {p}"].to_numpy(), nan=-9)
        solo, tutti = np.zeros(len(t)), np.zeros(len(t))
        for a in range(0, mondi, blocco):
            c = segni[a:a + blocco, z] @ x
            solo += (c >= t).sum(0)
            tutti += (c.max(1)[:, None] >= t).sum(0)
        d[f"p da solo {p}"], d[f"p contando tutti {p}"] = (1 + solo) / (mondi + 1), (1 + tutti) / (mondi + 1)
    return d


def righe(f, chi: pd.DataFrame, g: dict, r: np.ndarray, pacco: int = 256) -> pd.DataFrame:
    """chi: numero del metodo nella fonte e le sue etichette. Una riga per metodo."""
    R, vere = g["R"], (g["R"]["gruppo"] != "a caso").to_numpy()
    pure, nomi, o = g["pure"] & vere, R["nome"].to_numpy(), []
    for a in range(0, len(chi), pacco):
        q = chi.iloc[a:a + pacco]
        i = q["numero"].to_numpy()
        f.prepara(i)
        d, lato = f.blocco(i)
        A, Be, K, _ = M.corri(d, R, g["contesto"], g["calendario"], g["climi"], E.COSTO, lato, g["tratto"])
        s = M.tratti(A, Be, K, E.PEZZI, E.COSTO)
        v = {p: famosi.pagella(s, r[:, None], p) for p in (*P, *E.SOLO_PRIMA)}
        su = {p: y["cresce"][0] - 1 for p, y in v.items()}
        x, n = q.drop(columns="numero").reset_index(drop=True), np.arange(len(q))
        x["_guadagni"], x["_bitcoin"] = list((A[0] + E.COSTO * K[0]).T.copy()), list(Be[0].T.copy())
        for p in ("dal 2023", "dal 2024", "otto anni"):
            x[f"abilità {p}"] = v[p]["t"][0]
        for p in P:
            x[f"budget pieno {p}"], x[f"regole in guadagno {p}"] = su[p][0], (su[p][vere] > 1e-6).mean(0)
        for prima, dopo in E.SCELTE:
            for chiave, m in (("tra tutte", vere), ("solo metodo", pure)):
                k = np.where(m[:, None], su[prima], -9).argmax(0)
                x[f"regola scelta prima, {chiave}, {dopo}"] = su[dopo][k, n]
                if dopo in ("dal 2023", "dal 2024"):
                    x[f"quale, {chiave}, {dopo}"] = nomi[k]
        o.append(x)
    return pd.concat(o, ignore_index=True)


def elenco(f, gruppo: np.ndarray, quali: np.ndarray) -> pd.DataFrame:
    """I numeri, nella fonte, di ogni modello letto nel modo più semplice, in due versioni, sempre seguito."""
    m = len(f.varianti)
    s = f.scheda.iloc[quali]
    return pd.concat([pd.DataFrame({"numero": quali * len(Q.MODI) * m + f.varianti.index((v, 0)), "gruppo": gruppo[quali], "modello": s["nome"].to_numpy(), "giorni avanti": s["h"].to_numpy(), "versione": n}) for v, n in enumerate(VERSIONI)], ignore_index=True)


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--risultati", type=Path, default=G.BASE / "risultati")
    x = a.parse_args()
    b = B.Banco(B.C.orario())
    g, r, o = E.impianto(b, x.lavoro), b.r["1d"].astype(float), []
    f = E.apri("modelli", b, x.v8, x.lavoro)
    o.append(righe(f, elenco(f, np.array(list(GRUPPI.values()))[f.scheda["file"]], np.arange(len(f.scheda))), g, r))
    f = E.apri("indicatori", b, x.v8, x.lavoro)
    q = elenco(f, np.full(len(f.scheda), "indicatori di V5, da soli", object), np.flatnonzero(f.scheda["famiglia"].str.endswith("singoli")))
    breve = q["modello"].str.split(",", n=1).str
    o.append(righe(f, q.assign(modello=breve[0].map(INDICATORI) + "," + breve[1]), g, r))
    d = fortuna(pd.concat(o, ignore_index=True), r)
    d.to_csv(x.risultati / "modelli_uno_per_uno.csv", index=False, float_format="%.4g")
    print("modelli_uno_per_uno", d.shape, flush=True)
    f = E.apri("portafogli", b, x.v8, x.lavoro)
    d = fortuna(righe(f, pd.DataFrame({"numero": np.arange(len(f)), "portafoglio": [f.nome(i) for i in range(len(f))], "versione": [B.VERSIONI[v] for v in f.v]}), g, r), r)
    d.to_csv(x.risultati / "portafogli.csv", index=False, float_format="%.4g")
    print("portafogli", d.shape, flush=True)


if __name__ == "__main__":
    main()
