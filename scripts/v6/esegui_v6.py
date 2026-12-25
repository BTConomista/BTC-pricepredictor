"""Backtest V6: comandi.

  python scripts/v6/esegui_v6.py registra --dati D            # impronte dei file (una volta, prima dei risultati)
  python scripts/v6/esegui_v6.py prepara  --dati D --out C    # indicatori e mercati finti; C: cartella nuova fuori dal repository
  python scripts/v6/esegui_v6.py celle    --out C             # tutte le celle non ancora fatte, una alla volta su tutti i processori
  OMP_NUM_THREADS=1 python scripts/v6/esegui_v6.py alberi   --out C            # gradient boosting, solo celle principali
  OMP_NUM_THREADS=1 python scripts/v6/esegui_v6.py taratura --dati D --out C   # quante volte il metodo grida al lupo su mercati senza direzione
  python scripts/v6/esegui_v6.py giudica  --out C             # unisce, corregge per tutte le prove, applica la regola di promozione

I prezzi si scaricano con scripts/v2/esperimenti.py e gli export on-chain con scripts/v5/esegui_v5.py scarica, nella stessa cartella D.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pickle
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import bersagli as B  # noqa: I001  (imposta i percorsi)
import insieme as Z
import motore as M
import numpy as np
import pandas as pd
import regole as R
import tutti as A

BASE = A.REPO / "analysis" / "backtest-v6"
FONTI = BASE / "fonti.json"
PERIODI = {"2014-16": ("2014-01-01", "2017-01-01"), "2017-20": ("2017-01-01", "2021-01-01"), "2021-22": ("2021-01-01", "2023-01-01"), "2023-25": ("2023-01-01", "2025-12-09")}
CELLE = [("gara", k, a) for k in B.GARE for a in B.ARENE] + [("direzione", h, a) for h in B.ORIZZONTI for a in B.ARENE] + [("tocco", (h, v), a) for h in B.TOCCO for v in B.LIVELLI for a in ("dal 2017", "dal 2021")]
PRINCIPALI = [("gara", "45k o 55k", a) for a in B.ARENE] + [("direzione", h, "dal 2017") for h in (30, 90)]
REGOLA, PESO_GARA = 50.0, 30                                                   # regolarizzazione per giorno di sovrapposizione degli esiti; giorni che una gara occupa
SOGLIE = {1: 0.95, 2: 0.95, 3: 0.70, 4: 0.40}                                  # doppioni tolti prima di combinare a 1, 2, 3, 4
MINIME, SOGLIA, INDIPENDENTI = 60, 0.01, 30                                    # giorni minimi di una regola in ognuna delle due metà; cinque ricerche distinte: 5% in tutto
VERIFICA = "2021-01-01"                                                        # le regole si scelgono prima di questa data e si seguono dopo


def nome(cella: tuple) -> str:
    tipo, quale, arena = cella
    q = f"{quale[1]:+.0%} entro {quale[0]} giorni" if tipo == "tocco" else f"{quale} giorni" if tipo == "direzione" else quale
    return f"{tipo}, {q}, {arena}"


def bersaglio(m: dict, errori: np.ndarray | None, tipo: str, quale) -> tuple[np.ndarray, int, int, int]:
    """Y, giorni perché l'esito sia noto, giorni che occupa, prima riga utile."""
    if tipo == "gara":
        return B.gara_proxy_legacy(m, *B.GARE[quale])[0], B.TEMPO, B.TEMPO, 0
    if tipo == "direzione":
        return B.direzione(m, quale), quale, quale, 0
    h, v = quale
    e = errori[:, B.TOCCO.index(h), B.LIVELLI.index(v)]
    ok = np.isfinite(e).all(1)
    prima, n = int(ok.argmax()), len(e) - h
    if not ok[prima:n].all():
        raise ValueError("Probabilità ufficiale mancante")
    return np.where(ok[:, None], np.nan_to_num(e), 0).astype(np.float32), h, h, prima


def misura(p: np.ndarray, base: np.ndarray, y: np.ndarray, t: pd.DatetimeIndex, tipo: str) -> dict:
    """Mercato vero: Brier tolto (per giorno), azzeccate, scelta fissa migliore col senno di poi; tolto e azzeccate in più per periodo.
    Tocco: y e p sono l'errore della probabilità ufficiale, vero e previsto; tolto_ufficiale: Brier tolto alla probabilità ufficiale così com'è."""
    x, e = p - base, y - base
    tolto = 2 * x * e - x * x
    o = {"tolto": tolto.mean()} | ({"tolto_ufficiale": (2 * p * y - p * p).mean()} if tipo == "tocco" else {})
    if tipo != "tocco":
        fissa = max(y.mean(), 1 - y.mean())
        o |= {"azzeccate": ((p > 0.5) == (y > 0.5)).mean(), "scelta_fissa": fissa, "quota_su": (p > 0.5).mean(), "p_media": p.mean()}
    for k, (a, b) in PERIODI.items():
        q = (t >= pd.Timestamp(a, tz="UTC")) & (t < pd.Timestamp(b, tz="UTC"))
        if q.any():
            o[f"tolto_{k}"] = tolto[q].mean()
            if tipo != "tocco":
                o[f"azzeccate_{k}"] = ((p[q] > 0.5) == (y[q] > 0.5)).mean() - max(y[q].mean(), 1 - y[q].mean())
    return o


def cella(quale: tuple, d: pd.DataFrame, X: pd.DataFrame, S: pd.DataFrame, E: dict, m: dict, errori: np.ndarray, terzi: pd.DataFrame, elenco: int = 60, fino_a: int = 3) -> dict:
    """Una cella intera: singoli, coppie, terne (quaterne nelle principali), le migliori scelte solo sul passato, i modelli che guardano tutto, le regole, i segnali."""
    tipo, q, arena = quale
    t, n = d.index, len(d)
    pista, inizio = (B.riga(t, x) for x in B.ARENE[arena][::-1])
    Y, h, peso, prima = bersaglio(m, errori, tipo, q)
    da = max(B.riga(t, B.DA), prima)
    X = A.con_fase(X, d, peso)[["fase", *X]]
    terzi = terzi.assign(fase=np.sign(np.nan_to_num(X["fase"])).astype(np.int8))
    S = pd.concat([pd.DataFrame([{"indicatore": "fase", "famiglia": "ciclo", "file": "prezzo e halving", "di_allora": True, "blocco": A.BLOCCO["ciclo"]}]), S], ignore_index=True).set_index("indicatore")
    liste = {s: A.scelti(X, S.reset_index(), arena, s) for s in set(SOGLIE.values())}
    nomi = liste[0.95]
    c = M.prepara(X[nomi].to_numpy(float), Y, pista, inizio, h, REGOLA * peso, da)
    s0, fine, tv = M.dispersione(c), n - h - c.primo, t[inizio:n - h]
    i0 = inizio - c.primo
    y, gg = Y[inizio:n - h], n - h - inizio
    comune = {"tipo": tipo, "bersaglio": nome(quale).split(", ")[1], "arena": arena, "giorni": gg, "indipendenti": gg // peso}
    giorno = np.repeat(np.arange(len(c.media)), np.diff(c.inizio))
    base = c.media[giorno][i0:fine]
    o = {"cella": quale, "comune": comune, "s0": s0, "base": base[:, 0], "y": y[:, 0], "massimi": {}}

    # 1. tutte le combinazioni, e 2. le migliori scelte solo sul passato
    tab, somma, scelte = [], [], []
    for s in range(1, fino_a + 1 + (quale in PRINCIPALI)):
        idx = np.array([nomi.index(k) for k in liste[SOGLIE[s]] if k in nomi])
        cs = c if len(idx) == len(nomi) else M.parte(c, idx)
        r = M.cerca(cs, s, elenco=1500 if s == 1 else 500, s0=s0)
        o["massimi"][f"combinazioni {s}"] = r["zmax"]
        q0 = r["sopra"] / r["quante"]
        somma.append({**comune, "quante_insieme": s, "indicatori": len(idx), "combinazioni": r["quante"], "z_migliore": r["zmax"][0], "p_migliore": (r["zmax"] >= r["zmax"][0] - 1e-6).mean(), "tolto_migliore": r["pmax"][0] / gg,
                      "tolto_migliore_per_caso": np.median(r["pmax"][1:]) / gg, "quota_migliora": q0[-1, 0], "quota_migliora_per_caso": np.median(q0[-1, 1:]), "p_quota": (q0[-1] >= q0[-1, 0] - 1e-12).mean(),
                      **{f"quota_z_oltre_{v:g}": q0[k, 0] for k, v in enumerate(M.SOGLIE)}, **{f"p_z_oltre_{v:g}": (q0[k] >= q0[k, 0] - 1e-12).mean() for k, v in enumerate(M.SOGLIE)}})
        tieni = np.arange(len(r["z"])) if s == 1 else np.arange(min(elenco, len(r["z"])))
        L = r["migliori"][tieni]
        P = M.previsione(cs, L)[i0:fine] if len(L) else np.zeros((gg, 0))
        for k, i in enumerate(tieni):
            v = [nomi[idx[j]] for j in L[k]]
            tab.append({**comune, "quante_insieme": s, "combinazione": " + ".join(v), "blocchi": " + ".join(dict.fromkeys(S.loc[v, "blocco"])), "di_allora": bool(S.loc[v, "di_allora"].all()), "z": r["z"][i], **misura(P[:, k], base[:, 0], y[:, 0], tv, tipo)})
        x = M.media_scelte(cs, r["scelte"])[i0:fine]
        scelte.append((f"le 25 migliori fino a quel giorno, {('una', 'due', 'tre', 'quattro')[s - 1]} alla volta", x))
        del cs
    o["combinazioni"], o["riassunto"] = pd.DataFrame(tab), pd.DataFrame(somma)
    if fino_a > 1:
        scelte.append(("le 25 migliori, media di tutti i gruppi", np.mean([x for _, x in scelte], 0)))
    o["scelte"] = _giudica(scelte, base, y, s0, comune, tv, tipo, o, "scelte").assign(di_allora=bool(S.loc[nomi, "di_allora"].all()))

    # 3. tutti gli indicatori insieme, e un blocco alla volta
    gruppi = {k: np.flatnonzero(S.loc[nomi, "blocco"].to_numpy() == k) for k in A.BLOCCHI}
    puliti = S.loc[nomi, "di_allora"].to_numpy(bool)
    x, _, _ = Z.prevedi(X[nomi].to_numpy(float), Y, {k: v for k, v in gruppi.items() if len(v)}, pista, inizio, h, peso, da, puliti)
    x = [(k, v[i0:fine]) for k, v in x.items()]
    x += [(f"media: {g}", np.mean(v, 0)) for g in ("tutto", "solo dati di allora") if (v := [v for k, v in x if k.endswith(f": {g}")])]
    o["insieme"] = _giudica(x, base, y, s0, comune, tv, tipo, o, "insieme")
    puliti = {k: bool(puliti[v].all()) for k, v in gruppi.items()} | {"tutto": bool(puliti.all())}
    o["insieme"]["di_allora"] = [puliti.get(k.split(": ")[1], True) for k in o["insieme"]["modello"]]

    # 4. regole, 5. dopo i segnali della tecnica
    if tipo != "tocco":
        tab = []
        for s in (1, 2, 3) if quale in PRINCIPALI else (1, 2):
            C, etichette, di = R.condizioni(terzi[liste[SOGLIE[s]]].iloc[inizio:n - h])
            taglio = B.riga(t, VERIFICA if arena != "dal 2021" else "2023-01-01") - inizio
            r = R.cerca(C, di, y, taglio, s, float(peso), MINIME)
            o["massimi"][f"regole {s}"] = r["zmax"]
            u = r["verifica"]
            comune_r = {**comune, "condizioni": s, "regole": r["quante"], "punti_dopo": u[0], "p_punti_dopo": (u >= u[0] - 1e-9).mean(), "punti_dopo_per_caso_95": np.quantile(u[1:], 0.95)}
            for k in range(min(20, len(r["z"]))):
                g = C[:, r["migliori"][k]].all(1)
                v = [etichette[i] for i in r["migliori"][k]]
                tab.append({**comune_r, "regola": " e ".join(v), "di_allora": bool(S.loc[[i.rsplit(" ", 1)[0] for i in v], "di_allora"].all()), "volte": int(g.sum()), "successo": y[g, 0].mean(), "solito": y[:, 0].mean(), "prima": y[:taglio, 0][g[:taglio]].mean() - y[:taglio, 0].mean(), "dopo": y[taglio:, 0][g[taglio:]].mean() - y[taglio:, 0].mean(), "z": r["z"][k]})
        o["regole"] = pd.DataFrame(tab)
        r = R.dopo_i_segnali(pd.concat(list(E.values()), axis=1).iloc[inizio:n - h], y, peso)
        o["massimi"]["segnali"], o["segnali"] = r.attrs["massimi"], pd.DataFrame(comune, index=r.index).join(r)
    return o


def _giudica(prove: list[tuple[str, np.ndarray]], base: np.ndarray, y: np.ndarray, s0: float, comune: dict, tv: pd.DatetimeIndex, tipo: str, o: dict, chiave: str) -> pd.DataFrame:
    """Punti di ogni modello su tutti i mercati; tiene le previsioni sul mercato vero e le azzeccate su tutti."""
    P = np.array([Z.punti(x, base, y) for _, x in prove])
    g = Z.giudizio(P, s0)
    o["massimi"][chiave] = g["z"].max(0)
    o[f"previsioni {chiave}"] = {k: (base[:, 0] + x[:, 0]).astype(np.float32) for k, x in prove}
    r = [{**comune, "modello": k, "z": g["z"][i, 0], "p": g["p"][i], **misura(base[:, 0] + x[:, 0], base[:, 0], y[:, 0], tv, tipo)} for i, (k, x) in enumerate(prove)]
    if tipo != "tocco":
        for i, (_, x) in enumerate(prove):
            a = ((base + x > 0.5) == (y > 0.5)).mean(0) - np.maximum(y.mean(0), 1 - y.mean(0))
            r[i] |= {"p_azzeccate": (a >= a[0] - 1e-9).mean(), "azzeccate_in_piu_per_caso_95": np.quantile(a[1:], 0.95)}
    return pd.DataFrame(r)


# ---------------------------------------------------------------- unione e promozione
def giudica(parti: list[dict]) -> dict[str, pd.DataFrame]:
    """Corregge ogni ricerca per tutte le sue prove, in tutte le celle insieme. Promosso: p corretto < 1%, meglio in ogni periodo, almeno 30 finestre indipendenti, solo dati di allora."""
    ricerche = [k for k in ("combinazioni", "scelte", "insieme", "regole", "segnali") if any(k in x for x in parti)]
    out = {k: pd.concat([x[k] for x in parti if k in x], ignore_index=True) for k in ("riassunto", *ricerche)}
    mass = {k: np.max([v for x in parti for q, v in x["massimi"].items() if q.startswith(k)], 0) for k in ricerche}
    for k, m in mass.items():
        r = out[k]
        r["p_corretto"] = Z.corretto(r["z"].abs() if k == "segnali" else r["z"], m)
        if k in ("combinazioni", "scelte", "insieme"):
            def stable(row):
                arena = B.ARENE.get(row.get("arena"))
                if not arena:
                    return False
                periods = [k for k, (_, end) in PERIODI.items() if end > arena[0]]
                return all(pd.notna(row.get(f"tolto_{k}")) and row[f"tolto_{k}"] > 0 for k in periods)
            r["promosso"] = (r["p_corretto"] < SOGLIA) & (r["tolto"] > 0) & r.apply(stable, axis=1) & (r["indipendenti"] >= INDIPENDENTI) & r["di_allora"]
        elif k == "regole":
            r["promosso"] = (r["p_corretto"] < SOGLIA) & (np.sign(r["prima"]) == np.sign(r["dopo"])) & (r["indipendenti"] >= INDIPENDENTI) & r["di_allora"]
        else:
            r["promosso"] = (r["p_corretto"] < SOGLIA) & (r["volte"] >= INDIPENDENTI)
    return out


# ---------------------------------------------------------------- comandi
def leggi(out: Path) -> dict:
    with (out / "preparato.pkl").open("rb") as f:
        return pickle.load(f)


def prepara(dati: Path, out: Path) -> None:
    verifica(dati)
    d, q = A.candele(dati)
    E = A.T.segnali(d, q)
    X, S = A.tabella(d, q, dati, E)
    m = B.mondi(d)
    with (out / "preparato.pkl").open("wb") as f:
        pickle.dump({"d": d, "X": X, "S": S, "E": E, "m": m, "errori": B.tocchi(m, d.index), "terzi": R.terzi(X)}, f, protocol=5)


def celle(out: Path, quali: list[tuple] | None = None) -> None:
    dati = leggi(out)
    for k, c in enumerate(quali or CELLE):
        f = out / f"cella_{CELLE.index(c):02d}.pkl"
        if f.exists():
            continue
        t = time.time()
        r = cella(c, *(dati[x] for x in ("d", "X", "S", "E", "m", "errori", "terzi")))
        with f.open("wb") as g:
            pickle.dump(r, g, protocol=5)
        print(f"{k + 1}/{len(quali or CELLE)} {nome(c)}: {time.time() - t:.0f} s", flush=True)


def alberi(out: Path, mondi: int = 40, processi: int = 4) -> None:
    dati, tab = leggi(out), []
    d, X, S, m = dati["d"], dati["X"], dati["S"], dati["m"]
    t, n = d.index, len(d)
    with ProcessPoolExecutor(processi) as e:
        for c in PRINCIPALI:
            tipo, q, arena = c
            Y, h, peso, da = bersaglio(m, None, tipo, q)
            pista, inizio = (B.riga(t, x) for x in B.ARENE[arena][::-1])
            da = max(da, B.riga(t, B.DA))
            V = X[A.scelti(X, S, arena, SOGLIE[1])].to_numpy(float)
            x = np.stack(list(e.map(Z.alberi, [(V, Y[:, w], pista, inizio, h, da, w) for w in range(mondi)])), 1)
            G = M.ristime(n, pista, inizio)
            base = np.concatenate([np.repeat(Y[da:i - h + 1].mean(0)[None, :], b - i, 0) for i, b in zip(G, np.append(G[1:], n))])
            s = slice(inizio - G[0], n - h - G[0])
            y, x, base = Y[inizio:n - h, :mondi], x[s], base[s, :mondi]
            P = Z.punti(x, base, y)
            tab.append({"tipo": tipo, "bersaglio": nome(c).split(", ")[1], "arena": arena, "giorni": len(y), "indipendenti": len(y) // peso, "modello": "alberi: tutto", "p": (P >= P[0] - 1e-9).mean(), "mercati": mondi, **misura(base[:, 0] + x[:, 0], base[:, 0], y[:, 0], t[inizio:n - h], tipo)})
            print(tab[-1], flush=True)
    pd.DataFrame(tab).round(6).to_csv(out / "alberi.csv", index=False)


def finto(d: pd.DataFrame, quale: int, seme: int) -> pd.DataFrame:
    """Un mercato senza direzione con candele e volumi: ogni giorno porta con sé il suo volume."""
    g = B.tagli(d.index)
    K = B.F.indici(len(d), g, quale + 1, seme)[:, quale]
    m = B.mondi(d, quale + 1, seme)
    return pd.DataFrame({k: np.exp(m[k][:, quale + 1]) for k in ("open", "high", "low", "close")} | {"volume": np.r_[d["volume"].iloc[0], d["volume"].to_numpy()[1:][K]]}, d.index)


def _taratura(arg) -> list[dict]:
    d, dati, k, mondi = arg
    f, tab = finto(d, k, B.F.SEME + 1), []
    X, S = A.tabella(f, None, dati)
    m, E, terzi = B.mondi(f, mondi, B.F.SEME + 2), A.T.segnali(f), R.terzi(X, processi=1)
    for c in (("gara", "45k o 55k", "dal 2017"), ("direzione", 30, "dal 2017")):
        r = cella(c, f, X, S, E, m, None, terzi, elenco=1, fino_a=2)
        u = giudica([r])
        tab.append({"mercato": k, "bersaglio": nome(c).split(", ")[1], "singoli_z_oltre_2": r["riassunto"]["quota_z_oltre_2"][0], **{n: u[n]["p_corretto"].min() for n in ("combinazioni", "scelte", "insieme", "regole", "segnali")},
                    "media di tutto": u["insieme"].set_index("modello")["p"]["media: tutto"]})
    return tab


def taratura(out: Path, dati: Path, quanti: int = 40, mondi: int = 99, processi: int = 4) -> None:
    """Mercati senza direzione trattati come veri: indicatori di prezzo rifatti da capo, gli altri come sono. Quante volte escono p piccoli? Lanciare con OMP_NUM_THREADS=1."""
    d = leggi(out)["d"]
    with ProcessPoolExecutor(processi) as e:
        r = pd.DataFrame([y for x in e.map(_taratura, [(d, dati, k, mondi) for k in range(quanti)]) for y in x])
    r.round(5).to_csv(out / "taratura.csv", index=False)
    print(r.drop(columns=["mercato"]).groupby("bersaglio").agg(["mean", lambda x: (x < 0.05).mean()]).round(3).T.to_string())


def file_usati() -> list[str]:
    f = {v[1] for voci in A.U.FAMIGLIE.values() for v in voci} | {f"alfred/{s}_vintages.csv" for s in A.U.ALFRED} | {f"cftc/cot_{m}.csv" for g in A.U.COT.values() for m in g}
    return sorted(f | {"altri/fdic_bank_failures.csv", "coinmetrics/SplyCur.csv", "coinmetrics/IssTotNtv.csv", "binance/funding_btcusdt.csv", "binance/metrics_btcusdt_4h.csv", "nyfed_mercati/sofr.csv", "yahoo/BTC_F.csv"})


def impronte(dati: Path) -> dict[str, dict]:
    """Impronta delle sole righe già note alla fine del campione, per ogni file usato; volumi giornalieri e candele a 4 ore di Bitstamp; calendario della Fed."""
    fine = pd.Timestamp(A.I.dati.ULTIMO_GIORNO, tz="UTC") + pd.Timedelta(days=1)
    testo = lambda x: hashlib.sha256(x.to_csv(float_format="%.10g", lineterminator="\n").encode()).hexdigest()  # noqa: E731
    d, q = A.candele(dati)
    f = pd.read_csv(A.U.pit.ROOT / "eventi" / "fomc_meetings.csv")
    f = f[pd.to_datetime(f["available_at"], utc=True) <= fine + pd.Timedelta(days=60)]
    return {k: A.U.impronta(k, fine) for k in file_usati()} | {"btc/bitstamp_btcusd_1d.csv, volumi": {"righe": len(d), "sha256": testo(d["volume"])}, "btc/bitstamp_btcusd_4h.csv": {"righe": len(q), "sha256": testo(q)},
                                                               "eventi/fomc_meetings.csv": {"righe": len(f), "sha256": testo(f)}}


def verifica(dati: Path) -> None:
    """I file usati devono essere quelli registrati, nelle righe già uscite alla fine del campione."""
    reg = json.loads(FONTI.read_text())["file"]
    diversi = [k for k, v in impronte(dati).items() if v != reg[k]]
    if diversi:
        raise SystemExit(f"File diversi dal registro: {diversi}")
    A.I.verifica(dati)


def registra(dati: Path) -> None:
    BASE.mkdir(parents=True, exist_ok=True)
    nota = ("Impronta delle sole righe già uscite alla chiusura del 07/12/2025. Prezzo: registro V2. Indicatori di V5: registri V2-V5. Stato «ok»: il valore è quello che si leggeva allora; «vintage»: tutte le versioni con la loro data; "
            "gli altri stati sono versioni di oggi di serie riviste e valgono solo come esplorazione. Yahoo, FRED ed exchange: usati su richiesta del proprietario (25/12/2026); le loro condizioni non concedono la ripubblicazione dei dati.")
    with FONTI.open("x") as f:
        f.write(json.dumps({"nota": nota, "file": impronte(dati)}, indent=1, ensure_ascii=False) + "\n")


def scrivi(out: Path) -> dict[str, pd.DataFrame]:
    parti = []
    for i in range(len(CELLE)):
        with (out / f"cella_{i:02d}.pkl").open("rb") as f:
            parti.append(pickle.load(f))
    o = giudica(parti)
    for k, v in o.items():
        v.round(6).to_csv(out / f"{k}.csv", index=False)
    (out / "meta.json").write_text(json.dumps({"natura": "storico esplorativo", "eseguito_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "commit": A.commit(), "ultimo_giorno_letto": A.I.dati.ULTIMO_GIORNO,
                                               "mercati_finti": B.FINTI, "prove": int(o["riassunto"]["combinazioni"].sum()), "regole": int(o["regole"].drop_duplicates(["tipo", "bersaglio", "arena", "condizioni"])["regole"].sum())}, indent=1) + "\n")
    return o


def main():
    a = argparse.ArgumentParser()
    a.add_argument("comando", choices=["registra", "prepara", "celle", "alberi", "taratura", "giudica"])
    a.add_argument("--dati", type=Path)
    a.add_argument("--out", type=Path)
    a.add_argument("--quali", help="numeri delle celle, separati da virgole")
    x = a.parse_args()
    if x.comando == "registra":
        return registra(x.dati)
    out = A.I.dati.fuori_repo(x.out)
    out.mkdir(parents=True, exist_ok=True)
    if x.comando == "prepara":
        prepara(x.dati, out)
    elif x.comando == "celle":
        celle(out, [CELLE[int(i)] for i in x.quali.split(",")] if x.quali else None)
    elif x.comando == "alberi":
        alberi(out)
    elif x.comando == "taratura":
        taratura(out, x.dati)
    else:
        o = scrivi(out)
        print({k: len(v) for k, v in o.items()})


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[1]))
    from forecast_integrity import block_legacy
    block_legacy("esegui_v6.py")
    main()
