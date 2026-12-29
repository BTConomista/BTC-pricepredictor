"""Backtest V9: il contesto. Ogni giorno alle 00:00 UTC, quanta parte del budget dare a chi vuole comprare e quanta a chi vuole vendere, guardando mercato, ciclo, notizie, sentiment, probabilità dei modelli. Più un controllo: budget tirati a caso.

Ogni voce è una coppia di colonne da 0 a 1 decisa prima dei risultati. Dove una serie non esiste ancora, metà budget a tutti e due.
"""

from __future__ import annotations

from pathlib import Path

import giorni as G
import notizie as N
import numpy as np
import pandas as pd

import esterni as X

B, G1 = G.B, pd.Timedelta(days=1)
INIZIO = pd.Timestamp("2016-06-01", tz="UTC")
CASO = 5                                                                       # quanti budget a caso


def posto(x, n: int = 365, minimo: int = 90) -> np.ndarray:
    """Da 0 (il più basso dell'ultimo anno) a 1 (il più alto). 0,5 finché non c'è abbastanza storia."""
    return pd.Series(np.asarray(x, float)).rolling(n, min_periods=minimo).rank(pct=True).fillna(0.5).to_numpy()


def griglia() -> pd.DatetimeIndex:
    return pd.date_range(INIZIO, B.FINE - G1, freq="D").as_unit("ns")


def leggi(t: pd.DatetimeIndex, f: str, c: str, radice: Path = X.EXTERNAL, ferma: pd.Timedelta = 30 * G1) -> pd.Series:
    """Ultimo valore già uscito a ogni 00:00 UTC."""
    d = X.tabella(f, radice)
    return pd.Series(X.nota(d, pd.to_numeric(d[c], errors="coerce"), t, ferma))


def consenso(L: G.Libreria, parti=("prezzi",)) -> np.ndarray:
    """Media tra le famiglie della quota di regole che comprano meno quella che vendono, alle 00:00."""
    q = L.base["parte"].isin(parti).to_numpy()
    s = np.sign(L.S0[:, q].astype(np.int16))
    return np.mean([s[:, i].mean(1) for i in pd.Series(np.arange(s.shape[1])).groupby(L.base["famiglia"].to_numpy()[q]).indices.values()], axis=0)


def vicini(t: pd.DatetimeIndex, quando: pd.DatetimeIndex) -> np.ndarray:
    """1 se nella giornata che comincia adesso c'è uno di questi appuntamenti (sono in calendario da settimane)."""
    return np.isin(t.floor("D").as_unit("ns").asi8, quando.floor("D").as_unit("ns").asi8)


def tutto(b: B.Banco, L: G.Libreria, v8: Path, modelli: np.ndarray | None, volatilita: pd.Series) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray]:
    """Nomi «gruppo: nome», quota di chi compra, quota di chi vende: (giorni, voci). E la classe di ogni giorno per i climi di budget.CLIMI: (giorni, climi). `modelli`: probabilità media dei modelli meno quella solita, un valore al giorno. `volatilita`: prevista a 7 giorni, annua."""
    t = griglia()
    k = int(t.get_loc(B.DA))
    c = b.ore["close"].reindex(t).ffill().to_numpy(float)
    lc, S = pd.Series(np.log(c)), pd.Series(c)
    P: dict[str, tuple] = {}

    def due(nome, su, giu):
        P[nome] = tuple(np.clip(np.nan_to_num(np.asarray(v, float), nan=0.5), 0, 1)[-B.SETTIMANE * 7:] for v in (su, giu))

    def verso(nome, x, contro: str | None = None, segui: str | None = None):
        """x da 0 a 1: chi compra riceve x, chi vende 1 − x; e il contrario."""
        x = np.asarray(x, float)
        if segui:
            due(f"{nome}{segui}", x, 1 - x)
        if contro:
            due(f"{nome}{contro}", 1 - x, x)

    def uguale(nome, x):
        due(nome, x, x)

    # mercato
    for n in (50, 200):
        su = (S > S.rolling(n).mean()).to_numpy(float)
        verso("mercato: ", su, segui=f"con la tendenza dei {n} giorni")
        if n == 200:
            verso("mercato: ", su, contro="contro la tendenza dei 200 giorni")
            sale = su
    s30 = lc.diff().rolling(30).std().to_numpy() * np.sqrt(365)
    for o in (0.20, 0.40, 0.60):
        uguale(f"mercato: oscillazioni di Bitcoin al {o:.0%} l'anno", np.minimum(1, o / s30))
    uguale("mercato: oscillazioni al 40% l'anno, con la volatilità prevista", np.minimum(1, 0.40 / volatilita.reindex(t).ffill().to_numpy(float)))
    calmo = posto(s30) < 0.5
    uguale("mercato: solo quando Bitcoin è calmo", calmo)
    uguale("mercato: solo quando Bitcoin è agitato", ~calmo)
    vix = leggi(t, "yahoo/_VIX.csv", "close")
    uguale("mercato: meno budget quando la borsa ha paura (15 diviso VIX)", np.minimum(1, 15 / vix))
    uguale("mercato: solo con VIX sotto 20", vix < 20)
    uguale("mercato: solo con VIX sopra 20", vix >= 20)
    dvol = leggi(t, "deribit/dvol_btc_1h.csv", "close", X.PRIVATI) / 100
    uguale("mercato: meno budget quando le opzioni si aspettano scosse", np.minimum(1, 0.40 / dvol.where(dvol.notna(), pd.Series(s30))))
    dd = 1 - S / np.maximum.accumulate(b.ore["close"].groupby(b.ore.index.floor("D")).max().reindex(t - G1).ffill().to_numpy(float))
    verso("mercato: ", np.minimum(1, dd / 0.5), segui="più acquisti lontano dal massimo storico (tutto a −50%)")
    fine = t.dayofweek >= 5
    uguale("mercato: mai nel fine settimana", ~fine)
    uguale("mercato: solo nel fine settimana", fine)
    date = lambda f, col: pd.DatetimeIndex(pd.to_datetime(B.C.leggi(X.EXTERNAL / f, "date")[col], utc=True)).unique()  # noqa: E731
    dati = vicini(t, date("eventi/fomc_meetings.csv", "available_at")) | vicini(t, date("alfred/CPIAUCSL_first_release.csv", "available_at")) | vicini(t, date("alfred/PAYEMS_first_release.csv", "available_at"))
    uguale("mercato: fermo nei giorni di Fed, inflazione e lavoro", ~dati)
    uguale("mercato: solo nei giorni di Fed, inflazione e lavoro", dati)
    fund = posto(leggi(t, "derivati/perp_basis_1h.csv", "funding_7d_pct", X.PRIVATI))
    verso("mercato: ", fund, contro="contro la folla dei futures (funding)")
    liq = leggi(t, "fed_board/h41_liquidita.csv", "net_liquidity")
    d = liq.diff(91)
    verso("mercato: ", np.where(d.isna(), 0.5, d > 0), segui="con la liquidità della Fed")
    mesi = leggi(t, "eventi/giorni_dal_halving.csv", "days_since_halving") / 30.44
    verso("mercato: ", (mesi < 18) | (mesi >= 30), segui="con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)")
    etf = X.tabella("etf/flussi_btc_spot_usa.csv", X.PRIVATI)
    f5 = pd.Series(X.nota(etf, pd.to_numeric(etf["net_flow_usd"], errors="coerce").rolling(5, min_periods=5).sum(), t, 10 * G1))
    verso("mercato: ", np.where(f5.isna(), 0.5, f5 > 0), segui="con i soldi degli ETF")

    # probabilità dei modelli
    ore = np.load(v8 / "media_vivo.npy")[::24]                                 # quota decisa alle 00:00 dal modello a ore, sempre su dati fino a quell'istante
    a_ore = np.r_[np.full(k, np.nan), ore]
    verso("probabilità dei modelli: ", posto(a_ore), segui="in proporzione al modello a ore")
    if modelli is not None:
        m = np.r_[np.full(k, np.nan), modelli]
        verso("probabilità dei modelli: ", posto(m), segui="in proporzione alla media dei modelli di apprendimento automatico")
        verso("probabilità dei modelli: ", np.where(np.isnan(m), 0.5, np.clip(0.5 + m / 0.10, 0, 1)), segui="modelli di apprendimento automatico, tutto a 5 punti dal solito")
    con = np.r_[np.full(k, np.nan), consenso(L)]
    verso("probabilità dei modelli: ", posto(con), segui="con il consenso dei segnali tecnici", contro="contro il consenso dei segnali tecnici")

    # notizie e sentiment
    fg = leggi(t, "alternative_me/fear_greed.csv", "value") / 100
    verso("notizie e sentiment: ", fg, segui="Fear & Greed: con la folla", contro="Fear & Greed: contro la folla")
    due("notizie e sentiment: Fear & Greed: compra solo sotto 25, vendi solo sopra 75", fg < 0.25, fg > 0.75)
    D = N.tabella(t)[0]
    tono = posto(D["tono, media di 7 giorni"])
    verso("notizie e sentiment: ", tono, segui="titoli delle notizie: con il tono", contro="titoli delle notizie: contro il tono")
    umore = np.mean([posto(D[f"{f}, {s}, media di 7 giorni"]) for f in ("twitter", "reddit", "bitcointalk") for s in N.SOCIAL], axis=0)
    verso("notizie e sentiment: ", posto(umore), segui="social: con l'umore", contro="social: contro l'umore")
    verso("notizie e sentiment: ", posto(D["tono dei giornali di economia"]), segui="giornali di economia: con il tono")
    parla = posto(leggi(t, "wikimedia/bitcoin_10_lingue.csv", "total").rolling(7).mean())
    uguale("notizie e sentiment: solo quando si parla poco di Bitcoin", parla < 0.5)
    uguale("notizie e sentiment: solo quando si parla molto di Bitcoin", parla >= 0.5)
    inc = np.mean([posto(pd.Series(x).rolling(7, min_periods=3).mean()) for x in (leggi(t, "fred/USEPUINDXD.csv", "value"), leggi(t, "altri/geopolitical_risk_daily.csv", "GPRD"), D["incertezza sui dazi"].to_numpy())], axis=0)
    uguale("notizie e sentiment: meno budget con politica, guerre e dazi incerti", 1 - posto(inc))
    uguale("notizie e sentiment: più budget con politica, guerre e dazi incerti", posto(inc))
    uguale("notizie e sentiment: fermo quando i dazi sono in prima pagina", posto(D["incertezza sui dazi, media di 7 giorni"]) < 0.9)
    dazi = D["post di Trump, dazi"].fillna(0).rolling(3, min_periods=1).sum().to_numpy()
    uguale("notizie e sentiment: fermo per 3 giorni quando Trump scrive di dazi", dazi == 0)
    verso("notizie e sentiment: ", posto(D["piccoli investitori, rialzisti meno ribassisti"]), contro="contro i piccoli investitori (AAII)")
    verso("notizie e sentiment: ", posto(D["put/call di Chicago, totale"].rolling(5, min_periods=3).mean()), segui="con la paura delle opzioni (put/call di Chicago)")
    verso("notizie e sentiment: ", posto(D["Fear & Greed delle azioni"]), contro="Fear & Greed delle azioni: contro la folla")

    # climi, nell'ordine di budget.CLIMI: tendenza e volatilità (4 classi), Fear & Greed (3), tono delle notizie rispetto all'ultimo anno (3), giorno della settimana (7)
    terzi = lambda x: np.digitize(np.nan_to_num(np.asarray(x, float), nan=0.5), (1 / 3, 2 / 3))  # noqa: E731
    climi = np.column_stack([2 * sale + calmo, terzi(fg), terzi(tono), t.dayofweek]).astype(np.int32)[-B.SETTIMANE * 7:]

    # controllo: budget a caso, uno nuovo ogni settimana
    g = np.random.default_rng(B.SEME)
    for i in range(CASO):
        uguale(f"a caso: budget a caso ogni settimana, {i + 1}", np.repeat(g.random(len(t) // 7 + 1), 7)[:len(t)])
    nomi = list(P)
    su, giu = (np.column_stack([P[n][j] for n in nomi]).astype(np.float32) for j in (0, 1))
    if not (np.isfinite(su).all() and np.isfinite(giu).all()):
        raise ValueError("Contesto incompleto")
    return nomi, su, giu, climi


def calendario(t: pd.DatetimeIndex) -> tuple[np.ndarray, np.ndarray]:
    """1 il primo giorno di ogni anno e di ogni mese."""
    return (t.dayofyear == 1).astype(np.uint8), (t.day == 1).astype(np.uint8)


def prevista(b: B.Banco) -> pd.Series:
    """Volatilità annua prevista per i prossimi 7 giorni (HAR di V2), nota alle 00:00 UTC."""
    import volatilita as V
    c = b.ore["close"][b.ore.index.hour == 0]
    return np.sqrt(V.previsioni(c)[7]["HAR"])


def salva(lavoro: Path, v8: Path, b: B.Banco, L: G.Libreria, modelli: np.ndarray | None) -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    nomi, su, giu, climi = tutto(b, L, v8, modelli, prevista(b))
    np.savez_compressed(lavoro / "contesto.npz", nomi=np.array(nomi), su=su, giu=giu, climi=climi)


def carica(lavoro: Path) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray]:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    z = np.load(lavoro / "contesto.npz")
    return [str(x) for x in z["nomi"]], z["su"], z["giu"], z["climi"]
