"""Backtest V7, B e C: l'analisi tecnica e i rapporti di Fibonacci su Bitcoin e su altri 125 mercati."""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import comune as C
import numpy as np
import pandas as pd
from scipy.stats import norm
from scipy.stats import t as student

import tecnica as T

TEMPI = {"giornaliere": (None, (1, 5, 21), "Q", 0.94), "settimanali": ("W-SUN", (1, 4, 13), "Q", 0.94), "mensili": ("M", (1, 3, 6), "Y", 0.90)}
GRUPPI = ("Bitcoin", "altre cripto", "altri mercati")
INIZIO = 2005
MINIME = 60                                                     # candele prima di cominciare a contare
FIB = (0.236, 0.382, 0.5, 0.618, 0.786)
ESTENSIONI = (1.0, 1.272, 1.618, 2.618)
GRIGLIA = np.round(np.arange(0.20, 3.001, 0.01), 3)
AMPIEZZE = (T.PICCOLO, T.MEDIO, T.GRANDE)


def gruppo(nome: str) -> str:
    return "Bitcoin" if nome == "BTC" else "altre cripto" if nome in C.CRIPTO else "altri mercati"


def candele(nome: str) -> pd.DataFrame:
    if nome != "BTC":
        return C.mercato(nome)
    d = C.raggruppa(C.orario(), "D")
    d.index = d.index - pd.Timedelta(days=1)                    # il giorno, come per gli altri mercati
    return d


def misura(d: pd.DataFrame, orizzonti: tuple[int, ...], passo: str, lam: float) -> dict:
    """Per ogni segnale tecnico: somme per blocco di calendario della posizione x rendimento successivo, tolta la media del mercato, in unità di volatilità."""
    P = pd.concat(T.segnali(d).values(), axis=1)
    c = d["close"].to_numpy(float)
    s, X = C.ewma_vol(c, lam), P.to_numpy(float)
    X[:MINIME] = 0
    s = np.where(s > 0, s, np.nan)
    blocco = (d.index.year - INIZIO) * 4 + d.index.quarter - 1 if passo == "Q" else d.index.year - INIZIO
    quanti = (2026 - INIZIO) * (4 if passo == "Q" else 1)
    S, casi, vinti, base = [], [], [], []
    for h in orizzonti:
        r = C.dopo(c, h)
        r = r - np.nanmean(r)
        u = np.clip(r / (s * np.sqrt(h)), -10, 10)
        S.append(C.a_blocchi(X, u, np.asarray(blocco), quanti))
        ok = np.isfinite(u)[:, None] & (X != 0)
        casi.append(ok.sum(0))
        vinti.append((ok & (np.sign(X) == np.sign(np.nan_to_num(r))[:, None])).sum(0))
        base.append(np.nansum(np.where(ok, X * np.nan_to_num(u)[:, None], 0), 0))
    return {"S": np.stack(S, 2), "casi": np.stack(casi, 1), "vinti": np.stack(vinti, 1), "somma": np.stack(base, 1), "nomi": list(P)}


def _uno(nome: str) -> tuple[str, dict]:
    d, out = candele(nome), {}
    for t, (g, h, passo, lam) in TEMPI.items():
        x = d if g is None else C.raggruppa(d, g)
        if len(x) >= 2 * MINIME:
            out[t] = misura(x, h, passo, lam)
    return nome, out


def analisi_tecnica(nomi: list[str], processi: int = 4) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Una riga per gruppo, candele, segnale e orizzonte; e la somiglianza dei risultati tra Bitcoin e gli altri."""
    with ProcessPoolExecutor(processi) as e:
        R = dict(e.map(_uno, nomi))
    tab, t_di = [], {}
    for g in GRUPPI:
        parti, S = [], []
        for t, (_, orizz, _, _) in TEMPI.items():
            m = [R[n][t] for n in nomi if gruppo(n) == g and t in R[n]]
            if not m:
                continue
            tot = {k: np.sum([x[k] for x in m], 0) for k in ("S", "casi", "vinti", "somma")}
            blocchi = np.zeros(((2026 - INIZIO) * 4, tot["S"].shape[1] * len(orizz)))
            blocchi[:len(tot["S"])] = tot["S"].reshape(len(tot["S"]), -1)
            S.append(blocchi)
            n = tot["casi"].ravel()
            parti.append(pd.DataFrame({"gruppo": g, "candele": t, "segnale": np.repeat(m[0]["nomi"], len(orizz)), "orizzonte": np.tile(orizz, len(m[0]["nomi"])), "casi": n,
                                       "azzeccate": tot["vinti"].ravel() / np.maximum(n, 1), "spinta": tot["somma"].ravel() / np.maximum(n, 1)}))
        x, S = pd.concat(parti, ignore_index=True), np.hstack(S)
        S[:, x["casi"] < 30] = 0                                # troppo pochi casi: non si giudica
        x["t"], x["p"], x["p_corretto"] = C.cambi_di_segno(S)
        t_di[g] = S
        tab.append(x)
    x = pd.concat(tab, ignore_index=True)
    chiave = ["candele", "segnale", "orizzonte"]
    W = x.pivot_table(index=chiave, columns="gruppo", values="t", sort=False)
    x = x.merge(W.add_prefix("t ").reset_index(), on=chiave)
    x["regge"] = (x["gruppo"] == "altri mercati") & (x["p_corretto"] < 0.05) & (np.sign(x["t altre cripto"]) == np.sign(x["t"])) & (np.sign(x["t Bitcoin"]) == np.sign(x["t"]))
    return x.sort_values(["gruppo", "p_corretto", "p"]).reset_index(drop=True), somiglianza(tab, t_di)


def somiglianza(tab: list[pd.DataFrame], S: dict[str, np.ndarray], giri: int = 1999) -> pd.DataFrame:
    """Correlazione tra i risultati dei segnali su Bitcoin e altrove. Il caso: si cambia segno a caso ai trimestri di Bitcoin."""
    g, out = np.random.default_rng(C.SEME), []
    norma = lambda s: np.divide(s, np.sqrt((s ** 2).sum(0)), out=np.zeros_like(s), where=(s ** 2).sum(0) > 0)  # noqa: E731
    A = norma(S["Bitcoin"])
    for altro in GRUPPI[1:]:
        t2 = norma(S[altro]).sum(0)
        for nome in ("tutte", *TEMPI):
            q = (A != 0).any(0) & (t2 != 0) & ((tab[0]["candele"] == nome).to_numpy() | (nome == "tutte"))
            vero = np.corrcoef(A.sum(0)[q], t2[q])[0, 1]
            F = g.choice([-1.0, 1.0], (giri, len(A))) @ A[:, q]
            finti = np.array([np.corrcoef(f, t2[q])[0, 1] for f in F])
            out.append({"confronto": f"Bitcoin e {altro}", "candele": nome, "prove": int(q.sum()), "correlazione": vero, "p": (1 + (finti >= vero).sum()) / (giri + 1),
                        "stesso_segno": (np.sign(A.sum(0)[q]) == np.sign(t2[q])).mean()})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- Fibonacci e numeri tondi
def rapporti(p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Dai prezzi delle inversioni in ordine: ritracciamenti BC/AB, ed estensioni CD/AB quando C non supera A."""
    g = np.abs(np.diff(p))
    r = g[1:] / g[:-1]
    return r, g[2:][r[:-1] < 1] / g[:-2][r[:-1] < 1]


def _inversioni(nome: str) -> dict:
    d = candele(nome) if nome != "BTC 1h" else C.orario().loc["2013-06-01":]
    return {k: np.array([[s[1], s[2]] for s in T.inversioni(d, k)]) for k in AMPIEZZE}


def eccesso(x: np.ndarray, centri: np.ndarray, mezzo: float = 0.01, da: float = 0.02, a: float = 0.06) -> tuple[np.ndarray, np.ndarray]:
    """Quante inversioni cadono entro ±mezzo da ogni centro rispetto alle due fasce accanto (tra `da` e `a`, a larghezza uguale), e lo stesso scarto in deviazioni standard."""
    x = np.sort(x)
    conta = lambda lo, hi: np.searchsorted(x, hi) - np.searchsorted(x, lo)  # noqa: E731
    vicino, fianchi, w = conta(centri - mezzo, centri + mezzo), conta(centri - a, centri - da) + conta(centri + da, centri + a), mezzo / (mezzo + a - da)
    n = vicino + fianchi
    ok = fianchi > 0
    return np.where(ok, vicino / np.maximum(fianchi, 1) * (1 - w) / w, np.nan), np.where(ok, (vicino - w * n) / np.sqrt(np.maximum(n, 1) * w * (1 - w)), np.nan)


def fibonacci(nomi: list[str], processi: int = 4, giri: int = 9999) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Ogni rapporto di Fibonacci contro tutti i rapporti qualunque della stessa zona, e le inversioni di Bitcoin vicino ai numeri tondi."""
    with ProcessPoolExecutor(processi) as e:
        I = dict(zip(nomi, e.map(_inversioni, nomi)))
    g, tab = np.random.default_rng(C.SEME), []
    for dove, chi in (("Bitcoin, candele orarie", ["BTC 1h"]), ("tutti i mercati, giornaliere", [n for n in nomi if n != "BTC 1h"])):
        R = {"ritracciamento": [], "estensione": []}
        for n in chi:
            for k in AMPIEZZE:
                if len(I[n][k]) > 5:
                    r, e_ = rapporti(I[n][k][:, 0])
                    R["ritracciamento"].append(r)
                    R["estensione"].append(e_)
        for tipo, livelli in (("ritracciamento", FIB), ("estensione", ESTENSIONI)):
            x = np.concatenate(R[tipo])
            zona = GRIGLIA[GRIGLIA <= (1.0 if tipo == "ritracciamento" else 3.0)]
            liberi = zona[np.min(np.abs(zona[:, None] - np.array(livelli)), axis=1) > 0.03]      # rapporti qualunque, lontani da quelli di Fibonacci
            Z = eccesso(x, liberi)[1]
            Z = Z[np.isfinite(Z)]
            F, z = eccesso(x, np.array(livelli))
            m, s = Z.mean(), max(Z.std(ddof=1), 1.0)            # la dispersione vera, non quella teorica: mercati simili si ripetono
            tab += [{"dove": dove, "tipo": tipo, "rapporto": lv, "inversioni": len(x), "eccesso": f, "p": norm.sf((q - m) / s)} for lv, f, q in zip(livelli, F, z)]
            caso = g.choice(Z, (giri, len(livelli))).mean(1)
            tab.append({"dove": dove, "tipo": tipo, "rapporto": "tutti insieme", "inversioni": len(x), "eccesso": F.mean(), "p": (1 + (caso >= z.mean()).sum()) / (giri + 1)})
    x = pd.DataFrame(tab)
    insieme = x["rapporto"].astype(str) == "tutti insieme"
    x["p_corretto"] = np.minimum(x["p"] * np.where(insieme, insieme.sum(), (~insieme).sum()), 1)
    return x, tondi(I["BTC 1h"])


def tondi(I: dict, fasce: int = 25) -> pd.DataFrame:
    """Massimi e minimi di Bitcoin: quanti cadono entro ±2% del passo da un numero tondo (5.000 $ sopra i 10.000, 500 $ sopra i 1.000), rispetto alle altre 24 fasce uguali."""
    tab = []
    for k, x in I.items():
        p, verso = x[:, 0], x[:, 1]
        passo = 10 ** np.floor(np.log10(p)) / 2
        f = np.floor(((p / passo) % 1 * fasce + 0.5) % fasce).astype(int)       # fascia 0 = centrata sul numero tondo
        for nome, q in (("massimi", verso > 0), ("minimi", verso < 0)):
            n = np.bincount(f[q], minlength=fasce)
            z = (n[0] - n[1:].mean()) / max(n[1:].std(ddof=1) * np.sqrt(1 + 1 / (fasce - 1)), 1e-9)
            tab.append({"ampiezza": k, "inversioni": nome, "quante": int(q.sum()), "vicino_al_tondo": n[0] / max(n.sum(), 1), "altre_fasce": n[1:].mean() / max(n.sum(), 1), "p": student.sf(z, fasce - 2)})
    x = pd.DataFrame(tab)
    return x.assign(p_corretto=np.minimum(x["p"] * len(x), 1))


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    nomi = ["BTC", *C.altri_mercati()]
    x, s = analisi_tecnica(nomi)
    x.to_csv(out / "mercati_segnali.csv", index=False)
    s.to_csv(out / "mercati_somiglianza.csv", index=False)
    f, t = fibonacci(["BTC 1h", *nomi])
    f.to_csv(out / "fibonacci.csv", index=False)
    t.to_csv(out / "numeri_tondi.csv", index=False)
    print(len(nomi), "mercati;", len(x), "prove;", x[x["p_corretto"] < 0.05].groupby("gruppo").size().to_dict(), "sotto 0,05;", int(x["regge"].sum()), "reggono")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    main(a.parse_args().out)
