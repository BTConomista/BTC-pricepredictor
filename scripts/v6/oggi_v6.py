"""Backtest V6: che cosa dicono all'ultima chiusura tutti i dati insieme, e i giorni passati più simili a oggi. Pesi stimati solo fino al 07/12/2025; descrittivo.

  OMP_NUM_THREADS=1 python scripts/v6/oggi_v6.py --dati D --onchain O --out R      # D: prezzi del campione; O: export on-chain aggiornati; R: cartella fuori dal repository

Dei prezzi di Bitcoin dopo il campione si usano solo le ultime 230 chiusure. Un indicatore entra solo se con 230 giorni di candele dà lo stesso valore che con tutta la storia
(controllato su date passate): restano fuori medie a 350 e 1400 giorni, quasi tutto il settimanale e i livelli più vecchi. I modelli di prezzo usano le rette ferme al 07/12/2025.
"""

from __future__ import annotations

import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from functools import partial
from pathlib import Path

import bersagli as B  # noqa: I001  (imposta i percorsi)
import esegui_v6 as V
import insieme as Z
import leggi_v6 as L
import motore as M
import numpy as np
import pandas as pd
import tutti as A

import oggi as O5
import prospettico as P
import regole as R

BARRE = 230
RETTE = ("power_law", "stock_to_flow", "difficolta", "metcalfe")               # modelli di prezzo: rette stimate su tutta la storia


def con_volumi(rec: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Volumi e candele a 4 ore di Bitstamp, lette solo da quando cominciano le ultime 230 chiusure."""
    def leggi(f, ore):
        da = (rec.index[0] - pd.Timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        with (A.REPO / "data" / "btc" / f).open() as g:
            nomi = next(g).strip().split(",")
            x = pd.DataFrame([r.strip().split(",") for r in g if r[:20] >= da], columns=nomi)
        x.index = pd.DatetimeIndex(pd.to_datetime(x.pop("open_time"), utc=True) + pd.Timedelta(hours=ore)).astype(rec.index.dtype)
        return x.astype(float)[lambda y: y.index <= rec.index[-1]]
    return rec.assign(volume=leggi("bitstamp_btcusd_1d.csv", 24)["volume"].reindex(rec.index)), leggi("bitstamp_btcusd_4h.csv", 4)[["open", "high", "low", "close", "volume"]]


def affidabili(d: pd.DataFrame, q: pd.DataFrame, X: pd.DataFrame, date: int = 24, tolleranza: float = 0.05) -> list[str]:
    """Indicatori tecnici che con le sole ultime 230 candele danno quasi sempre (95% delle date) lo stesso valore: scarto entro il 5% della loro dispersione."""
    righe = np.linspace(1500, len(d) - 1, date).astype(int)
    buone = []
    for i in righe:
        s = slice(i - BARRE + 1, i + 1)
        a, _ = A.T.tabella(d.iloc[s], q[(q.index > d.index[i - BARRE]) & (q.index <= d.index[i])])
        comuni = [c for c in a if c in X]
        z = (a[comuni].iloc[-1] - X[comuni].iloc[i]).abs() / X[comuni].iloc[1000:].std().replace(0, 1)
        buone.append((z <= tolleranza) | X[comuni].iloc[i].isna())
    k = pd.DataFrame(buone).mean()
    return list(k.index[k >= 0.95])


def modelli_fermi(d: pd.DataFrame, X: pd.DataFrame, t: pd.DatetimeIndex, chiusura: float) -> pd.Series:
    """Power Law, Rainbow, Stock-to-Flow, difficoltà e Metcalfe all'ultima chiusura, con le rette ferme alla fine del campione: ristimarle chiederebbe i prezzi del periodo chiuso."""
    def spiega(i):
        n = lambda f: A.U.nota(f"coinmetrics/{f}.csv", "value", i)  # noqa: E731
        return pd.DataFrame({"power_law": np.log((i - pd.Timestamp("2009-01-03", tz="UTC")).days.to_numpy(float)), "stock_to_flow": np.log(n("SplyCur") / (n("IssTotNtv").rolling(28).mean() * 365)),
                             "difficolta": np.log(n("HashRate").rolling(28).mean()), "metcalfe": np.log(n("AdrActCnt").rolling(28).mean())}, index=i)
    prima, ora, lc, r = spiega(d.index), spiega(t).iloc[-1], np.log(d["close"]), {}
    for k in RETTE:
        ok = prima[k].notna()
        q, a = np.polyfit(prima[k][ok], lc[ok], 1)
        if abs(lc.iloc[-1] - a - q * prima[k].iloc[-1] - X[k].iloc[-1]) > 1e-6:
            raise ValueError(f"{k}: la retta non è quella della ricerca")
        r[k] = np.log(chiusura) - a - q * ora[k]
    r["rainbow"] = r["power_law"] / X["power_law"].std()
    return pd.Series(r)


def adesso(d: pd.DataFrame, rec: pd.DataFrame, X: pd.DataFrame, S: pd.DataFrame, q_storia: pd.DataFrame, onchain: Path) -> pd.Series:
    """Valori all'ultima chiusura, solo per gli indicatori che si possono calcolare senza aprire i prezzi del periodo chiuso."""
    r, q = con_volumi(rec)
    fam = S.set_index("indicatore")["famiglia"]
    x = O5.adesso(d, rec, onchain)                                             # i 43 di V5
    tecnici = [c for c in affidabili(d, q_storia, X) if c not in x]
    x = pd.concat([x, A.T.tabella(r, q)[0].iloc[-1][tecnici]])
    t = pd.date_range(rec.index[-1] - pd.Timedelta(days=800), rec.index[-1], freq="D").astype(rec.index.dtype)      # solo per le serie esterne; Bitcoin resta vuoto prima delle 230 chiusure
    c = rec["close"].reindex(t)
    u, s = A.U.tabella(c.fillna(np.nan))
    s = s.set_index("indicatore")
    anno = s.index[(s["famiglia"] == "altre cripto") & s.index.str.endswith("_anno")]                                # la media di un anno passa per il periodo chiuso
    fuori = u.iloc[-1].drop(labels=[k for k in u if k in (*RETTE, "rainbow", "puell_cm") or k in anno or k in x])
    x = pd.concat([x, fuori, modelli_fermi(d, X, t, float(rec["close"].iloc[-1]))])
    x = x[[k for k in x.index if k in X and k in fam]]
    return x.replace([np.inf, -np.inf], np.nan).dropna().astype(float)


def leggi(cella: tuple, d: pd.DataFrame, X: pd.DataFrame, S: pd.DataFrame, x: pd.Series, quando: pd.Timestamp, m: dict, fino_a: int = 3) -> pd.DataFrame:
    """Le stesse ricerche di V6 con i soli indicatori disponibili oggi. L'ultima riga lascia il posto a oggi: i pesi si fermano agli esiti noti al 07/12/2025."""
    tipo, quale, arena = cella
    n, t = len(d), d.index
    Y, h, peso, _ = V.bersaglio({k: v[:, :1] for k, v in m.items()}, None, tipo, quale)
    da, (inizio, pista) = B.riga(t, B.DA), (B.riga(t, y) for y in B.ARENE[arena])
    X = A.con_fase(X[list(x.index)], d, peso)[["fase", *x.index]].copy()
    X.iloc[-1] = pd.concat([pd.Series({"fase": float(A.I.Q.fase_oggi(d, quando, peso))}), x])[list(X)]
    S = pd.concat([pd.DataFrame([{"indicatore": "fase", "famiglia": "ciclo", "blocco": A.BLOCCO["ciclo"], "di_allora": True}]), S], ignore_index=True)
    s = S.set_index("indicatore").loc[list(X)]
    nomi = A.scelti(X, s.reset_index(), arena, V.SOGLIE[1])
    gruppi = {k: np.flatnonzero(s.loc[nomi, "blocco"].to_numpy() == k) for k in A.BLOCCHI}
    p, media, _ = Z.prevedi(X[nomi].to_numpy(float), Y, {k: v for k, v in gruppi.items() if len(v)}, n - 1, n - 1, h, peso, da, s.loc[nomi, "di_allora"].to_numpy(bool))
    r = {k: float(media[-1, 0] + v[-1, 0]) for k, v in p.items()}
    r["media: tutto"] = np.mean([v for k, v in r.items() if k.endswith(": tutto")])
    c = M.prepara(X[nomi].to_numpy(float), Y, pista, inizio, h, V.REGOLA * peso, da)
    scelte = []
    for k in range(1, fino_a + 1):
        idx = np.array([nomi.index(v) for v in A.scelti(X, s.reset_index(), arena, V.SOGLIE[k]) if v in nomi])
        cs = M.parte(c, idx)
        scelte.append(float(c.media[-1, 0] + M.media_scelte(cs, M.cerca(cs, k, elenco=1, s0=1.0)["scelte"])[-1, 0]))
    r["le 25 migliori, media di tutti i gruppi"] = float(np.mean(scelte))
    r["frequenza passata"] = float(media[-1, 0])
    return pd.DataFrame([{"tipo": tipo, "bersaglio": V.nome(cella).split(", ")[1], "arena": arena, "indicatori": len(nomi), "modello": k, "p": v} for k, v in r.items()])


def voti(cella: tuple, d: pd.DataFrame, X: pd.DataFrame, S: pd.DataFrame, x: pd.Series, m: dict) -> pd.DataFrame:
    """Un indicatore alla volta: in che terzo della propria storia è oggi (o che segnale dà), e quante volte da lì è arrivato prima il livello sopra, contro il solito. z e p contro i mercati finti di m."""
    tipo, quale, arena = cella
    Y, h, peso, _ = V.bersaglio(m, None, tipo, quale)
    i0, n = B.riga(d.index, B.ARENE[arena][0]), len(d) - h
    V0 = X[list(x.index)].copy()
    V0.iloc[-1] = x[list(V0)]
    T, valori = R.terzi(V0), V0.nunique()
    oggi = T.iloc[-1]
    ok = V0.iloc[:i0 + 365].notna().any() & ~((valori <= 3) & (oggi == 0))     # un segnale spento non dice niente
    C, y = (T.iloc[i0:n].to_numpy() == oggi.to_numpy()).astype(float), Y[i0:n]
    C *= V0.iloc[i0:n].notna().to_numpy()
    giorni, base = C.sum(0), y.mean(0, dtype=float)
    D = C.T @ y - giorni[:, None] * base
    z = (D - D.mean(1, keepdims=True)) / np.maximum(D.std(1, keepdims=True), peso**0.5)
    s = S.set_index("indicatore").loc[list(V0)]
    r = pd.DataFrame({"tipo": tipo, "bersaglio": V.nome(cella).split(", ")[1], "arena": arena, "blocco": s["blocco"].to_numpy(), "famiglia": s["famiglia"].to_numpy(), "indicatore": list(V0), "oggi": x[list(V0)].to_numpy(),
                      "terzo": oggi.map({-1: "basso", 0: "medio", 1: "alto"}).to_numpy(), "giorni": giorni.astype(int), "successo": C.T @ y[:, 0] / np.maximum(giorni, 1), "solito": base[0], "z": z[:, 0], "p": (np.abs(z) >= np.abs(z[:, :1]) - 1e-9).mean(1)})
    return r[(giorni >= 60) & ok.to_numpy()].reset_index(drop=True)


def basi(d: pd.DataFrame, rec: pd.DataFrame) -> pd.DataFrame:
    """I metodi più semplici all'ultima chiusura. La tendenza di 4 anni usa solo la chiusura di 4 anni fa e l'ultima, la volatilità gli ultimi 90 giorni; le frequenze si fermano agli esiti noti al 07/12/2025."""
    t, c = rec.index[-1], rec["close"]
    prima = float(d["close"].asof(t - pd.Timedelta(days=4 * 365)))
    mu, var = np.log(float(c.iloc[-1]) / prima) / (4 * 365), float(np.log(c).diff().iloc[-90:].var())
    m, tab = {k: np.log(d[[k]].to_numpy()) for k in ("open", "high", "low", "close")}, []
    for g, (a, b) in B.GARE.items():
        y = B.gara_proxy_legacy(m, a, b)[0][B.riga(d.index, B.DA):len(d) - B.TEMPO, 0]
        tab += [{"bersaglio": g, "metodo": k, "p": float(p)} for k, p in (("solo distanze, nessuna tendenza", L.con_tendenza(0.0, 1.0, a, b)), ("tendenza di 4 anni e volatilità di 90 giorni", L.con_tendenza(mu, var, a, b)),
                                                                       ("frequenza di tutta la storia", y.mean()), ("frequenza degli ultimi 4 anni", y[-4 * 365:].mean()), ("frequenza degli ultimi 2 anni", y[-2 * 365:].mean()))]
    return pd.DataFrame(tab).assign(tendenza_annua=365 * mu, volatilita_annua=(365 * var) ** 0.5)


def simili(d: pd.DataFrame, X: pd.DataFrame, S: pd.DataFrame, x: pd.Series, quanti: int = Z.SIMILI, avanti: int = 90) -> tuple[pd.DataFrame, pd.DataFrame]:
    """I giorni passati più simili a oggi (ogni blocco di indicatori pesa uguale, senza quello di controllo), distanti almeno 30 giorni, e il cammino del prezzo nei 90 giorni dopo."""
    n = len(d)
    V0 = X[list(x.index)].copy()
    V0.iloc[-1] = x[list(V0)]
    A0, giorni = V0.to_numpy(float), np.array([n - 1])
    _, _, _, fine, vivi, storia, oggi = next(M.blocchi(A0, giorni, avanti, B.riga(d.index, B.DA)))
    da = B.riga(d.index, B.DA)
    blocco = S.set_index("indicatore")["blocco"].reindex(V0.columns).to_numpy()[vivi]
    D = {}
    for b in A.BLOCCHI:
        c = np.flatnonzero(blocco == b)
        if len(c) and b != "controllo":
            D[b] = Z.distanza(oggi[:, c], storia[:, c])[0]
    D = pd.DataFrame(D, d.index[da:fine])
    tot = D.mean(axis=1)
    righe, libero = [], tot.copy()
    while len(righe) < quanti:
        i = libero.idxmin()
        righe.append(i)
        libero[(libero.index > i - pd.Timedelta(days=Z.LONTANI)) & (libero.index < i + pd.Timedelta(days=Z.LONTANI))] = np.inf
    lc = np.log(d["close"].to_numpy())
    pos = d.index.get_indexer(righe)
    cammini = np.exp(np.stack([lc[p:p + avanti + 1] - lc[p] for p in pos])) - 1
    m = {k: np.log(d[[k]].to_numpy()) for k in ("open", "high", "low", "close")}
    r = pd.DataFrame({"giorno": [(i - pd.Timedelta(days=1)).date() for i in righe], "distanza": tot[righe].to_numpy(), "prezzo": d["close"].to_numpy()[pos]})
    for h in (7, 30, 90):
        r[f"dopo_{h}"] = cammini[:, h]
    for k, (a, b) in B.GARE.items():
        r[k] = B.gara_proxy_legacy(m, a, b)[0][pos, 0]
    return r, pd.DataFrame(cammini.T, pd.Index(range(avanti + 1), name="giorni_dopo"), [str(v) for v in r["giorno"]])


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[1]))
    from forecast_integrity import block_legacy
    block_legacy("oggi_v6.py")
    a = argparse.ArgumentParser()
    a.add_argument("--dati", type=Path, required=True)
    a.add_argument("--onchain", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--recenti", type=Path, help="ultime 230 chiusure già scaricate (pickle)")
    z = a.parse_args()
    out = A.I.dati.fuori_repo(z.out)
    out.mkdir(parents=True, exist_ok=True)
    d, q = A.candele(z.dati)
    X, S = A.tabella(d, q, z.dati)
    rec = pd.read_pickle(z.recenti) if z.recenti else P.recenti(datetime.now(timezone.utc), os.environ.get("EXPLORE21_KEY"))[0]
    rec = rec[0] if isinstance(rec, tuple) else rec
    giorno = (rec.index[-1] - pd.Timedelta(days=1)).date()
    x = adesso(d, rec, X, S, q, z.onchain)
    s = S.set_index("indicatore").loc[x.index]
    pd.DataFrame({"indicatore": x.index, "blocco": s["blocco"].to_numpy(), "famiglia": s["famiglia"].to_numpy(), "valore": x.to_numpy()}).round(6).to_csv(out / f"indicatori_{giorno}.csv", index=False)
    print("Chiusura del", giorno, "- indicatori disponibili:", len(x), "su", len(X.columns), s["blocco"].value_counts().to_dict(), flush=True)
    r, cammini = simili(d, X, S, x)
    r.round(4).to_csv(out / f"simili_{giorno}.csv", index=False)
    cammini.round(5).to_csv(out / f"cammini_{giorno}.csv")
    print(r.round(3).to_string(), flush=True)
    b = basi(d, rec)
    b.round(5).to_csv(out / f"basi_{giorno}.csv", index=False)
    print(b.round(3).to_string(), flush=True)
    m = B.mondi(d)
    v = pd.concat([voti(c, d, X, S, x, m) for c in [("gara", k, a) for k in B.GARE for a in B.ARENE] + [("direzione", h, "dal 2017") for h in B.ORIZZONTI]], ignore_index=True)
    v.round(4).to_csv(out / f"voti_{giorno}.csv", index=False)
    print(v.assign(piu=v["successo"] - v["solito"], su=v["successo"] > v["solito"], forti_su=(v["p"] < 0.05) & (v["z"] > 0), forti_giu=(v["p"] < 0.05) & (v["z"] < 0))[v["bersaglio"] == "45k o 55k"].groupby(["arena", "blocco"]).agg(
        indicatori=("su", "size"), su=("su", "mean"), piu=("piu", "mean"), forti_su=("forti_su", "sum"), forti_giu=("forti_giu", "sum")).round(3).to_string(), flush=True)
    with ProcessPoolExecutor(4) as e:
        tab = pd.concat(e.map(partial(leggi, d=d, X=X, S=S, x=x, quando=rec.index[-1], m={k: k_[:, :1] for k, k_ in m.items()}), [c for c in V.CELLE if c[0] != "tocco"]), ignore_index=True)
    tab.round(4).to_csv(out / f"oggi_{giorno}.csv", index=False)
    print(tab[tab["modello"].str.contains("tutto|gruppi|passata|allora")].pivot_table(index=["bersaglio", "modello"], columns="arena", values="p", sort=False).round(3).to_string())
