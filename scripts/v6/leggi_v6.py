"""Backtest V6: tabelle descrittive dopo la ricerca. Non sceglie niente: quanto aiuta ogni blocco di informazioni, quanto fidarsi di un piccolo vantaggio, quanto valeva in soldi.

  python scripts/v6/leggi_v6.py --out C      # C: cartella delle celle; scrive blocchi.csv, classi.csv, soldi.csv, basi.csv
"""

from __future__ import annotations

import argparse
import pickle
from pathlib import Path

import bersagli as B  # noqa: I001  (imposta i percorsi)
import esegui_v6 as V
import insieme as Z
import numpy as np
import pandas as pd
import tutti as A

MINIMI = 60                                                                    # giorni minimi per confrontare due gruppi
CELLE = [c for c in V.CELLE if c[0] == "gara"] + [("direzione", h, "dal 2017") for h in (30, 90)]


def guadagni(m: dict[str, np.ndarray], giu: float, su: float, giorni: int = B.TEMPO) -> np.ndarray:
    """Rendimento lordo di chi compra alla chiusura e vende al primo dei due livelli, o alla chiusura dell'ultimo giorno."""
    y, quando = B.gara_proxy_legacy(m, giu, su, giorni)
    c, n = m["close"], len(m["close"])
    g = np.where(y > 0.5, su, giu)
    resta = quando[:n - giorni] == 0
    g[:n - giorni][resta] = np.expm1(c[giorni:] - c[:n - giorni])[resta]
    return g


def soldi(x: np.ndarray, y: np.ndarray, g: np.ndarray, t: pd.DatetimeIndex, comune: dict) -> dict:
    """Giorni in cui il modello è più ottimista della frequenza passata (x > 0) contro gli altri: quante volte arriva prima il livello sopra, e quanto rende in media comprare. x, y, g: giorni x mercati (il vero in colonna 0)."""
    k = x > 0
    with np.errstate(invalid="ignore", divide="ignore"):
        su, giu = k.sum(0), (~k).sum(0)
        vince = np.stack([np.where(k, y, 0).sum(0) / su, np.where(k, 0, y).sum(0) / giu])
        medio = np.stack([np.where(k, g, 0).sum(0) / su, np.where(k, 0, g).sum(0) / giu])
    d = np.where(np.minimum(su, giu) >= MINIMI, vince[0] - vince[1], 0)
    r = {**comune, "giorni": len(x), "ottimista": int(su[0]), "sopra_prima_se_ottimista": vince[0, 0], "sopra_prima_se_no": vince[1, 0], "sopra_prima_sempre": y[:, 0].mean(), "differenza": vince[0, 0] - vince[1, 0],
         "medio_se_ottimista": medio[0, 0], "medio_se_no": medio[1, 0], "medio_sempre": g[:, 0].mean()}
    if x.shape[1] > 1:
        r |= {"p": (d >= d[0] - 1e-12).mean(), "differenza_per_caso_95": np.quantile(d[1:], 0.95)}
    for nome, (a, b) in V.PERIODI.items():
        q = np.asarray((t >= pd.Timestamp(a, tz="UTC")) & (t < pd.Timestamp(b, tz="UTC")))
        if q.any():
            r[f"differenza_{nome}"] = y[q & k[:, 0], 0].mean() - y[q & ~k[:, 0], 0].mean() if min((q & k[:, 0]).sum(), (q & ~k[:, 0]).sum()) >= MINIMI else np.nan
    return r


def con_tendenza(mu, var, giu: float, su: float):
    """Probabilità che arrivi prima il livello sopra se il logaritmo del prezzo oscilla con tendenza mu e varianza var al giorno, senza limite di tempo. mu = 0: contano solo le due distanze."""
    a, b, q = -np.log1p(giu), np.log1p(su), 2 * np.asarray(mu, float) / var
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(np.abs(q) < 1e-9, a / (a + b), np.expm1(q * a) / (np.exp(q * a) - np.exp(-q * b)))


def basi(d: pd.DataFrame, m: dict[str, np.ndarray]) -> pd.DataFrame:
    """Aggiunta dopo i risultati. I metodi più semplici per la stessa domanda, senza indicatori: errore (Brier) sul mercato vero."""
    m, t, n, tab = {k: v[:, :1] for k, v in m.items()}, d.index, len(d) - B.TEMPO, []
    r = np.log(d["close"]).diff()
    mu, var = r.rolling(4 * 365, min_periods=365).mean(), r.rolling(90).var()
    for g, (a, b) in B.GARE.items():
        y = pd.Series(B.gara_proxy_legacy(m, a, b)[0][:, 0], t).iloc[B.riga(t, B.DA):n]
        noto = y.shift(B.TEMPO)
        P = {"solo distanze, nessuna tendenza": pd.Series(float(con_tendenza(0.0, 1.0, a, b)), y.index), "tendenza di 4 anni e volatilità di 90 giorni": pd.Series(con_tendenza(mu, var, a, b), t).reindex(y.index),
             "frequenza di tutta la storia": noto.expanding(365).mean(), "frequenza degli ultimi 4 anni": noto.rolling(4 * 365, min_periods=365).mean(), "frequenza degli ultimi 2 anni": noto.rolling(2 * 365, min_periods=365).mean()}
        for arena, (da, _) in B.ARENE.items():
            q = y.index >= pd.Timestamp(da, tz="UTC")
            tab += [{"bersaglio": g, "arena": arena, "metodo": k, "errore": ((p[q] - y[q]) ** 2).mean(), "detto": p[q].mean(), "successo": y[q].mean()} for k, p in P.items()]
    return pd.DataFrame(tab)


def rifai(dati: dict, c: tuple) -> tuple[dict[str, np.ndarray], np.ndarray, np.ndarray, pd.DatetimeIndex, dict]:
    """Le previsioni di ogni blocco e dei modelli che guardano tutto, su tutti i mercati: le stesse della ricerca 3."""
    tipo, q, arena = c
    d, X, S = dati["d"], dati["X"], dati["S"]
    t, n = d.index, len(d)
    pista, inizio = (B.riga(t, x) for x in B.ARENE[arena][::-1])
    Y, h, peso, prima = V.bersaglio(dati["m"], dati["errori"], tipo, q)
    da = max(B.riga(t, B.DA), prima)
    X = A.con_fase(X, d, peso)[["fase", *X]]
    S = pd.concat([pd.DataFrame([{"indicatore": "fase", "famiglia": "ciclo", "file": "prezzo e halving", "di_allora": True, "blocco": A.BLOCCO["ciclo"]}]), S], ignore_index=True).set_index("indicatore")
    nomi = A.scelti(X, S.reset_index(), arena, V.SOGLIE[1])
    b = S.loc[nomi, "blocco"].to_numpy()
    gruppi = {k: v for k in A.BLOCCHI if len(v := np.flatnonzero(b == k))}
    P, media, a0 = Z.prevedi(X[nomi].to_numpy(float), Y, gruppi, pista, inizio, h, peso, da, S.loc[nomi, "di_allora"].to_numpy(bool))
    s = slice(inizio - a0, n - h - a0)
    P = {k: v[s] for k, v in P.items()}
    return P, media[s], Y[inizio:n - h], t[inizio:n - h], {"tipo": tipo, "bersaglio": V.nome(c).split(", ")[1], "arena": arena}


def blocchi(P: dict[str, np.ndarray], base: np.ndarray, y: np.ndarray, comune: dict) -> list[dict]:
    """Errore (Brier) tolto alla sola frequenza passata, in % di quell'errore: media di regressione e somiglianza per ogni blocco; vero, e fascia del 90% nei mercati finti."""
    intero, r = ((y - base) ** 2).sum(0, dtype=float), []
    for g in dict.fromkeys(k.split(": ", 1)[1] for k in P if not k.startswith("frequenza")):
        v = 100 * Z.punti(np.mean([x for k, x in P.items() if k.endswith(f": {g}")], 0), base, y) / intero
        r.append({**comune, "blocco": g, "vero": v[0], "caso_05": np.quantile(v[1:], 0.05), "caso_50": np.median(v[1:]), "caso_95": np.quantile(v[1:], 0.95), "p": (v >= v[0] - 1e-9).mean()})
    return r


def main(out: Path) -> None:
    dati, tab, cl, eu = V.leggi(out), [], [], []
    for c in V.CELLE:
        if c[0] == "tocco":
            continue
        with (out / f"cella_{V.CELLE.index(c):02d}.pkl").open("rb") as f:
            r = pickle.load(f)
        comune = {k: r["comune"][k] for k in ("tipo", "bersaglio", "arena")}
        for k, p in (r["previsioni scelte"] | r["previsioni insieme"]).items():
            cl += [{**comune, "modello": k, **x} for x in Z.classi(p, r["y"])]
        if c not in CELLE:
            continue
        P, base, y, t, comune = rifai(dati, c)
        x = np.abs(r["previsioni insieme"]["media: tutto"] - (base + np.mean([v for k, v in P.items() if k.endswith(": tutto")], 0))[:, 0]).max()
        if x > 1e-4:
            raise ValueError(f"{c}: previsioni diverse dalla ricerca, {x}")
        tab += blocchi(P, base, y, comune)
        if c[0] == "gara":
            i = B.riga(dati["d"].index, B.ARENE[c[2]][0])
            g = guadagni(dati["m"], *B.GARE[c[1]])[i:i + len(y)]
            for nome in dict.fromkeys(k.split(": ", 1)[1] for k in P if not k.startswith("frequenza")):
                eu.append(soldi(np.mean([v for k, v in P.items() if k.endswith(f": {nome}")], 0), y, g, t, {**comune, "modello": nome}))
            for k, p in r["previsioni scelte"].items():
                eu.append(soldi((p - r["base"])[:, None], y[:, :1], g[:, :1], t, {**comune, "modello": k}))
        print(V.nome(c), flush=True)
    for nome, v in (("blocchi", tab), ("classi", cl), ("soldi", eu)):
        pd.DataFrame(v).round(5).to_csv(out / f"{nome}.csv", index=False)
    basi(dati["d"], dati["m"]).round(5).to_csv(out / "basi.csv", index=False)


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[1]))
    from forecast_integrity import block_legacy
    block_legacy("leggi_v6.py")
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    main(A.I.dati.fuori_repo(a.parse_args().out))
