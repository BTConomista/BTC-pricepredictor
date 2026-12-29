"""Backtest V8, B: orologio e calendario. Tutte le finestre possibili della settimana, i giorni del mese, i mesi, le riunioni della Fed, le scadenze, la luna (controllo finto)."""

from __future__ import annotations

import banco as B
import numpy as np
import pandas as pd

GIORNI = ("lun", "mar", "mer", "gio", "ven", "sab", "dom")
INSIEMI = {"tutti i giorni": range(7), "da lunedì a venerdì": range(5), "sabato e domenica": (5, 6), "da martedì a giovedì": (1, 2, 3), "lunedì e venerdì": (0, 4)}
EXTERNAL = B.C.REPO / "data" / "external"
MESI = ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre")


def disegni() -> tuple[np.ndarray, list[str], list[str]]:
    """Schemi settimanali (168 ore x schemi): 1 = comprato in quell'ora."""
    ore, col, nomi, fam = np.arange(168), [], [], []
    quando = lambda k: f"{GIORNI[k // 24 % 7]} {k % 24:02d}"  # noqa: E731
    for a in range(168):
        for n in range(1, 168):
            col.append((ore - a) % 168 < n)
            nomi.append(f"da {quando(a)} a {quando(a + n)}")
            fam.append("finestre della settimana")
    for quali, g in INSIEMI.items():
        for a in range(24):
            for n in range(1, 24):
                x = np.zeros(168, bool)
                for k in g:
                    x[(k * 24 + a + np.arange(n)) % 168] = True
                col.append(x)
                nomi.append(f"dalle {a:02d} alle {(a + n) % 24:02d}, {quali}")
                fam.append("ore del giorno")
    for m in range(1, 127):
        g = [k for k in range(7) if m >> k & 1]
        if len(g) > 1:                                                          # i giorni singoli sono già tra le finestre
            col.append(np.isin(ore // 24, g))
            nomi.append("solo " + ", ".join(GIORNI[k] for k in g))
            fam.append("giorni della settimana")
    return np.column_stack(col), nomi, fam


def settimanali(b: B.Banco) -> B.Magazzino:
    D, nomi, fam = disegni()
    D = D.astype(np.float32)
    G = b.r["1h"].reshape(B.SETTIMANE, 168).astype(np.float32) @ D
    cambi = np.abs(np.diff(D, axis=0, prepend=D[-1:])).sum(0) * B.COSTO
    S = pd.DataFrame({"famiglia": fam, "nome": nomi, "passo": "1h", "versione": "solo compra"})
    return B.Magazzino(b, G, np.broadcast_to(D.sum(0), G.shape).copy(), np.broadcast_to(cambi, G.shape).copy(), S)


def calendario(b: B.Banco):
    """Stati giornalieri: giorni del mese, cambio di mese, mesi. Il giorno è quello che comincia alla decisione."""
    t = b.t["1d"]
    g, fine = t.day.to_numpy(), t.days_in_month.to_numpy()
    X = {f"dal giorno {a} per {n} giorni": (g - a) % 31 < n for a in range(1, 32) for n in (1, 2, 3, 5, 7, 10, 15)}
    rel = np.where(g > 15, g - fine - 1, g)                                      # -1 ultimo giorno, 1 primo
    X |= {f"cambio di mese, da {a} a +{z}": (rel >= a) & (rel <= z) for a in (-5, -4, -3, -2, -1) for z in (1, 2, 3, 4, 5)}
    yield "giorni del mese", list(X), np.column_stack(list(X.values())).astype(np.int8), "1d"
    m = t.month.to_numpy()
    X = {MESI[k]: m == k + 1 for k in range(12)}
    X |= {f"{MESI[a]}-{MESI[(a + n - 1) % 12]}": (m - 1 - a) % 12 < n for a in range(12) for n in (2, 3, 4, 6)}
    yield "mesi", list(X), np.column_stack(list(X.values())).astype(np.int8), "1d"


def attorno(t: pd.DatetimeIndex, quando: pd.DatetimeIndex, da: float, a: float) -> np.ndarray:
    """Vero nelle ore da `da` ad `a` rispetto a ogni evento. Gli eventi sono in calendario da settimane."""
    q = np.sort(quando.as_unit("ns").asi8)
    x = t.as_unit("ns").asi8
    h = 3_600_000_000_000
    return np.searchsorted(q, x - int(da * h), side="right") > np.searchsorted(q, x - int(a * h), side="right")


def eventi(b: B.Banco):
    t, ore = b.t["1h"], b.ore["close"].reindex(b.t["1h"]).to_numpy(float)
    leggi = lambda f: B.C.leggi(EXTERNAL / f, "date")  # noqa: E731
    fomc = pd.DatetimeIndex(pd.to_datetime(leggi("eventi/fomc_meetings.csv")["available_at"], utc=True))
    c = leggi("eventi/calendario_btc.csv")
    giorno = lambda e: pd.DatetimeIndex(pd.to_datetime(c.loc[c["event"] == e, "date"], utc=True))  # noqa: E731
    E = {"riunione della Fed": fomc, "scadenza opzioni Deribit": giorno("scadenza_opzioni_deribit") + pd.Timedelta(hours=8), "scadenza future CME": giorno("scadenza_futures_cme") + pd.Timedelta(hours=16),
         "borsa USA chiusa": giorno("borsa_usa_chiusa") + pd.Timedelta(hours=14), "fine mese": giorno("fine_mese") + pd.Timedelta(hours=21)}
    for k, s in (("CPI USA", "CPIAUCSL"), ("lavoro USA", "PAYEMS"), ("sussidi USA", "ICSA"), ("vendite USA", "RSAFS")):
        E[k] = pd.DatetimeIndex(pd.to_datetime(leggi(f"alfred/{s}_first_release.csv")["available_at"], utc=True)).unique()
    X, coppie = {}, ((-72, 0), (-48, 0), (-24, 0), (-12, 0), (-4, 0), (0, 1), (0, 4), (0, 12), (0, 24), (0, 48), (0, 72), (0, 168), (-24, 24), (-48, 48))
    for k, q in E.items():
        X |= {f"{k}, da {a:+d} a {z:+d} ore": attorno(t, q, a, z).astype(np.int8) for a, z in coppie}
        i = np.searchsorted(q.as_unit("ns").asi8, t.as_unit("ns").asi8, side="right") - 1
        for dopo in (1, 4, 24):                                                 # la direzione presa nelle prime ore si segue o si contrasta
            inizio = q[np.maximum(i, 0)]
            passate = (t - inizio) / pd.Timedelta(hours=1)
            p0, p1 = (b.ore["close"].reindex(inizio.floor("h") + pd.Timedelta(hours=x)).to_numpy(float) for x in (0, dopo))
            for n in (24, 72, 168):
                X[f"{k}, direzione delle prime {dopo} ore per {n} ore"] = np.where((i >= 0) & (passate >= dopo) & (passate < dopo + n), np.nan_to_num(np.sign(p1 - p0)), 0).astype(np.int8)
    yield "eventi in calendario", list(X), np.column_stack(list(X.values())), "1h"
    # gap del CME: chiuso da venerdì 21 UTC a domenica 23 UTC (un'ora prima d'estate)
    X, ny = {}, t.tz_convert("America/Chicago")
    slot = ny.dayofweek.to_numpy() * 24 + ny.hour.to_numpy()
    chiude = pd.Series(np.where(slot == 4 * 24 + 16, ore, np.nan)).ffill().to_numpy()
    aperto = (slot >= 6 * 24 + 17) | (slot < 4 * 24 + 16)
    gap = pd.Series(np.where(slot == 6 * 24 + 17, ore / chiude - 1, np.nan)).ffill(limit=119).to_numpy()
    for q in (0, 0.01, 0.02, 0.03):
        with np.errstate(invalid="ignore"):
            fuori = np.where(aperto & (np.abs(gap) > q), np.sign(ore - chiude), 0)
        chiuso = pd.Series(np.where(slot == 6 * 24 + 17, 0, (np.sign(ore - chiude) != np.sign(gap)) * 1.0)).groupby(np.cumsum(slot == 6 * 24 + 17)).cummax().to_numpy() > 0
        X[f"gap del CME oltre {q:.0%}, finché non si chiude"] = np.where(chiuso, 0, np.nan_to_num(fuori)).astype(np.int8)
    yield "gap del CME", list(X), np.column_stack(list(X.values())), "1h"
    X = {}                                                                      # la sessione appena finita si segue o si contrasta
    o, S = pd.Series(np.log(ore)), {"asia": (0, 8), "europa": (7, 13), "america": (13, 21), "notte": (21, 24)}
    h = t.hour.to_numpy()
    for k, (a, z) in S.items():
        r = pd.Series(np.where(h == z % 24, np.sign(o.diff(z - a)), np.nan))
        for n in (2, 4, 8, 12, 16):
            X[f"dopo la sessione {k}, {n} ore"] = np.nan_to_num(r.ffill(limit=n - 1).to_numpy()).astype(np.int8)
    yield "sessioni", list(X), np.column_stack(list(X.values())), "1h"


def finti(b: B.Banco, quanti: int = 2000):
    """Controlli: la luna, e segnali tirati a caso con durate simili a quelle dei metodi veri."""
    t = b.t["1d"]
    fase = ((t - pd.Timestamp("2000-01-06 18:14", tz="UTC")) / pd.Timedelta(days=1)).to_numpy() % 29.530588853
    X = {f"luna, metà che comincia al giorno {a}": np.where((fase - a) % 29.530588853 < 14.765, 1, -1) for a in range(15)}
    X |= {f"luna, {n} giorni dal giorno {a}": (fase - a) % 29.530588853 < n for a in range(0, 30, 2) for n in (2, 4, 7)}
    yield "luna", list(X), np.column_stack(list(X.values())).astype(np.int8), "1d"
    g = np.random.default_rng(B.SEME)
    for passo, durata in (("4h", 30), ("1d", 10)):
        n = len(b.t[passo])
        cambia = g.random((n, quanti)) < 1 / durata
        v = g.choice(np.array([-1, 1], np.int8), (n, quanti))
        i = np.maximum.accumulate(np.where(cambia, np.arange(n)[:, None], 0), axis=0)
        yield "a caso", [f"a caso {k + 1}, {passo}" for k in range(quanti)], np.take_along_axis(v, i, axis=0), passo
