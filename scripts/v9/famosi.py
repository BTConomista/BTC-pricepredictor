"""Backtest V9: i metodi più conosciuti, uno per uno, con le 164 regole di budget.

Sempre «dentro o fuori»: comprati quando il metodo lo dice, altrimenti senza Bitcoin. I primi 46 sono l'elenco di V8, nel verso in cui di solito si usano. Poi notizie e sentiment letti nel modo più semplice, e combinazioni classiche: si compra solo quando tutti i segnali sono d'accordo.
L'elenco è scritto e pubblicato prima di guardare questi risultati, e non si tocca più.

    python scripts/v9/famosi.py --v8 CARTELLA --lavoro CARTELLA                # tutto
    python scripts/v9/famosi.py --solo-uso --v8 CARTELLA --lavoro CARTELLA     # solo l'uso reale: ogni quattro settimane il migliore finora tra questi metodi
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from pathlib import Path

import conto as M
import giorni as G
import numpy as np
import pandas as pd
import rapporto
import tutti_i_budget as E
import uso_reale as U

from noti import FAMOSI

B, F = G.B, np.float32
P = list(E.PERIODI)
S, C = "segui", "contrario"
M7 = ", media di 7 giorni"
NOTIZIE = [  # etichetta, regola tra quelle sulle notizie, verso
    ("Notizie: titoli più buoni del solito", f"tono{M7}: sopra la media di 90 giorni", S),
    ("Notizie: titoli più cattivi del solito", f"tono{M7}: sopra la media di 90 giorni", C),
    ("Notizie: il tono migliora da 30 giorni", f"tono{M7}: sale in 30 giorni", S),
    ("Notizie: si parla di crolli molto più del solito", f"si parla di crollo{M7}: alta (oltre il 80%) rispetto a 365 giorni", S),
    ("Twitter più rialzista del solito", f"twitter, rialzisti meno ribassisti{M7}: sopra la media di 90 giorni", S),
    ("Reddit più rialzista del solito", f"reddit, rialzisti meno ribassisti{M7}: sopra la media di 90 giorni", S),
    ("Giornali di economia: il tono migliora da 30 giorni", "tono dei giornali di economia: sale in 30 giorni", S),
    ("Paura in borsa (Fear & Greed delle azioni basso)", "Fear & Greed delle azioni: alta (oltre il 80%) rispetto a 365 giorni", C),
    ("Piccoli investitori pessimisti (AAII)", "piccoli investitori, rialzisti meno ribassisti: alta (oltre il 80%) rispetto a 365 giorni", C),
    ("Paura nelle opzioni USA (put/call alto)", "put/call di Chicago, totale: alta (oltre il 80%) rispetto a 365 giorni", S),
    ("Incertezza sui dazi in calo da 30 giorni", f"incertezza sui dazi{M7}: sale in 30 giorni", C),
    ("Trump scrive di dazi meno del solito", f"post di Trump, dazi{M7}: sopra la media di 90 giorni", C),
    ("Trump scrive di cripto più del solito", f"post di Trump, cripto{M7}: sopra la media di 90 giorni", S),
]
D200, MACD, RSI, NDX, DXY, VIX, M2 = "Prezzo sopra la media a 200 giorni", "MACD 12-26-9 giornaliero", "RSI 14 giornaliero: compra sotto 30, vendi sopra 70", "Nasdaq sopra la media a 200 giorni", "Dollaro sotto la media a 200 giorni", "VIX in calo da 30 giorni", "M2 globale in crescita 12 settimane prima"
INSIEME = [  # etichette dei metodi che devono dire tutti «compra»
    (D200, MACD), (D200, RSI), (D200, "Supertrend 10/3 giornaliero"), (D200, NDX), (D200, DXY), (D200, M2), (D200, "Stessa fase dei cicli dell'halving, 90 giorni"), (D200, "Notizie: titoli più buoni del solito"), (D200, "Compra la paura (Fear & Greed basso)"),
    ("Incrocio d'oro: media 50 giorni sopra la 200", MACD), ("Momento: Bitcoin su negli ultimi 30 giorni", "Twitter più rialzista del solito"), ("Compra la paura (Fear & Greed basso)", "MVRV basso rispetto agli ultimi 2 anni"),
    (NDX, DXY, VIX), (D200, MACD, NDX, DXY, M2),
]
TIPI = ("metodi famosi", "notizie e sentiment", "combinazioni classiche", "riferimenti")


def metodi(b: B.Banco, v8: Path, lavoro: Path) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """Etichette e risultati giorno per giorno: (giorni, metodi)."""
    f = E.apri("semplici", b, v8, lavoro)
    Q, vers, numeri = f.L.S, B.VERSIONI, []
    for nome, parte, fam, regola, passo, verso in FAMOSI:
        i = Q.index[(Q["parte"] == parte) & (Q["famiglia"] == fam) & (Q["nome"] == regola) & (Q["passo"] == passo) & (Q["versione"] == vers[1 if verso == S else 2])]
        if len(i) != 1:
            raise ValueError(f"Metodo non trovato: {nome}")
        numeri.append(2 * int(i[0]) + (verso == C))                             # il contrario di «solo vende» è «compra quando la regola direbbe di vendere»
    d, lato = f.blocco(np.array(numeri))
    assert (lato > 0).all()
    nomi, r = [x[0] for x in FAMOSI], b.r["1d"].astype(F)
    z, q = np.load(lavoro / "notizie_stati.npy", mmap_mode="r"), pd.read_pickle(lavoro / "notizie_scheda.pkl")["nome"].tolist()
    s = [np.maximum(0, np.asarray(z[:, q.index(regola)], F) / 100 * (1 if verso == S else -1)) for _, regola, verso in NOTIZIE]
    nomi += [x[0] for x in NOTIZIE]
    a = {n: v for n, v in zip(nomi, [*d["s"].T, *s])}                           # la posizione decisa alle 00:00
    s += [np.min([a[x] for x in c], axis=0) for c in INSIEME]
    nomi += [" + ".join(x.split(":")[0] if x.startswith(("RSI", "Incrocio", "Momento")) else x for x in c) for c in INSIEME]
    o = pd.read_pickle(lavoro / "ore_scheda.pkl")
    j = int(np.flatnonzero(o["nome"] == "modello a ore di V8")[0])
    y = {k: np.load(lavoro / f"ore_{k}.npy", mmap_mode="r") for k in "gxuse"}
    s = np.column_stack(s)
    uno = np.ones((G.T, 1), F)
    parti = [d, {"g": s * r[:, None], "x": s, "u": 0 * s, "s": s, "e": s}, {k: np.asarray(y[k][:, :, j].sum(0), F)[:, None] for k in "gxu"} | {k: np.asarray(y[k][:, j], F)[:, None] / 100 for k in "se"}, {"g": r[:, None], "x": uno, "u": 0 * uno, "s": uno, "e": uno}]
    tipo = np.repeat(TIPI, [len(FAMOSI), len(NOTIZIE), len(INSIEME), 2])
    return pd.DataFrame({"tipo": tipo, "metodo": [*nomi, "Modello a ore di V8", "Comprare e tenere"]}), {k: np.concatenate([np.asarray(x[k], F) for x in parti], axis=1) for k in "gxuse"}


def pagella(o: np.ndarray, r: np.ndarray, p: str) -> dict[str, np.ndarray]:
    z = E.settimane(p)
    s = E.PERIODI.get(p, E.SOLO_PRIMA.get(p))
    return M.periodo(o, s, np.asarray(r[z.start * 7:z.stop * 7].mean(0), float), E.COSTO)


def mercati_finti(d: dict, g: dict, r: np.ndarray, mondi: int, blocco: int = 6) -> dict[str, np.ndarray]:
    """Il segno del guadagno in più di ogni settimana tirato a sorte, uguale per tutti i metodi, e i budget rifatti giorno per giorno. Per ogni mercato, metodo e periodo: l'abilità della regola migliore; e quella a budget fisso."""
    mu, N, vere = float(r.mean()), d["g"].shape[1], np.flatnonzero(g["R"]["gruppo"] != "a caso")
    segni = np.random.default_rng([B.SEME, 93]).choice([-1.0, 1.0], (mondi, B.SETTIMANE))
    o = {k: np.empty((mondi, N, len(P)), F) for k in ("migliore", "fisso")}
    for a in range(0, mondi, blocco):
        s = np.repeat(segni[a:a + blocco], 7, axis=1)                           # mercati x giorni
        n = len(s)
        x = {k: np.tile(d[k], (1, n)) for k in "xuse"}
        x["g"] = np.concatenate([mu * d["x"] + v[:, None] * (d["g"] - mu * d["x"]) for v in s], axis=1).astype(F)
        rf = (mu + s * (r - mu)).T
        q = M.tratti(*M.corri(x, g["R"], g["contesto"], g["calendario"], g["climi"], E.COSTO, np.ones(N * n), g["tratto"])[:3], E.PEZZI, E.COSTO)
        for j, p in enumerate(P):
            t = np.nan_to_num(pagella(q, np.repeat(rf, N, axis=1), p)["t"])      # regole x (mercati x metodi)
            o["migliore"][a:a + n, :, j] = t[vere].max(0).reshape(n, N)
            o["fisso"][a:a + n, :, j] = t[0].reshape(n, N)
    return o


def uso(T: pd.DataFrame, g: dict, A: np.ndarray, Be: np.ndarray, K: np.ndarray) -> dict:
    """Come uso_reale.py, ma scegliendo solo tra questi metodi: ogni quattro settimane dal 2023 il migliore degli ultimi 3, 6, 12, 24 mesi o di tutto il passato, con la sua regola di budget o a budget fisso."""
    veri, o = np.flatnonzero(T["tipo"] != "riferimenti"), {}
    for chiave, n in (("testa", len(A)), ("testa fissa", 1)):
        t = E.Testa()
        t.guarda(*(np.ascontiguousarray(x[:n][:, :, veri]) for x in (A, Be, K)), veri, g)
        chi, v = t.svuota()
        coppie, dove = np.unique(chi[:, [3, 2]], axis=0, return_inverse=True)   # metodo, regola
        m, k = coppie.T
        righe, conti = U.segui(coppie, dove.ravel(), v, chi[:, 0] * 2 + chi[:, 1], A[k, :, m], Be[k, :, m], g["fin"])
        righe["metodo"], righe["regola"] = T["metodo"].to_numpy()[m[righe["coppia"]]], g["R"]["nome"].to_numpy()[k[righe["coppia"]]]
        o[chiave] = {"scelti": righe.drop(columns="coppia"), "settimane": conti}
    return o


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--risultati", type=Path, default=G.BASE / "risultati")
    a.add_argument("--mondi", type=int, default=1000)
    a.add_argument("--solo-uso", action="store_true")
    x = a.parse_args()
    x.risultati.mkdir(parents=True, exist_ok=True)
    b = B.Banco(B.C.orario())
    g, r = E.impianto(b, x.lavoro), b.r["1d"].astype(float)
    T, d = metodi(b, x.v8, x.lavoro)
    R, N = g["R"], len(T)
    vere, pure = (R["gruppo"] != "a caso").to_numpy(), g["pure"] & (R["gruppo"] != "a caso").to_numpy()
    A, Be, K, _ = M.corri(d, R, g["contesto"], g["calendario"], g["climi"], E.COSTO, np.ones(N), g["tratto"])
    for nome, y in zip(("famosi_uso_reale", "famosi_uso_reale_scelti"), rapporto.uso_reale(uso(T, g, A, Be, K), b)):
        y.to_csv(x.risultati / f"{nome}.csv", index=False, float_format="%.5g")
        print(nome, y.shape, flush=True)
    if x.solo_uso:
        return
    o = M.tratti(A.copy(), Be.copy(), K.copy(), E.PEZZI, E.COSTO)
    V = {p: pagella(o, r[:, None], p) for p in (*P, *E.SOLO_PRIMA)}
    su = {p: v["cresce"][0] - 1 for p, v in V.items()}                          # regole x metodi, al costo dello 0,10%
    q, n = T.copy(), np.arange(N)
    for p in P:
        q[f"fisso {p}"], q[f"caduta fisso {p}"] = su[p][0], V[p]["caduta"][0]
        q[f"regole in positivo {p}"] = (su[p][vere] > 1e-6).mean(0)
        q[f"investito {p}"] = V[p]["espo"][0] / (7 * (E.settimane(p).stop - E.settimane(p).start))
    for prima, dopo in E.SCELTE:
        for chi, m in (("tutte", vere), ("solo metodo", pure)):
            i = np.where(m[:, None], su[prima], -9).argmax(0)
            q[f"regola {chi} per {dopo}"], q[f"scelta {chi} {dopo}"], q[f"caduta {chi} {dopo}"] = R["nome"].to_numpy()[i], su[dopo][i, n], V[dopo]["caduta"][i, n]
        i = np.where(vere[:, None], su[dopo], -9).argmax(0)
        q[f"col senno di poi {dopo}"], q[f"regola col senno di poi {dopo}"] = su[dopo][i, n], R["nome"].to_numpy()[i]
    fin = mercati_finti(d, g, r, x.mondi)
    veri = np.flatnonzero(q["tipo"] != "riferimenti")
    for j, p in enumerate(P):
        t = np.nan_to_num(V[p]["t"])
        meglio = np.where(vere[:, None], t, -9)
        q[f"abilità fisso {p}"], q[f"abilità migliore {p}"], q[f"regola migliore {p}"] = t[0], meglio.max(0), R["nome"].to_numpy()[meglio.argmax(0)]
        q[f"p con 159 regole {p}"] = (1 + (fin["migliore"][:, :, j] >= meglio.max(0)).sum(0)) / (x.mondi + 1)
        q[f"p contando tutti {p}"] = (1 + (fin["migliore"][:, veri, j].max(1)[:, None] >= meglio.max(0)).sum(0)) / (x.mondi + 1)
    q.to_csv(x.risultati / "famosi.csv", index=False, float_format="%.5g")
    print("famosi", q.shape, flush=True)


if __name__ == "__main__":
    main()
