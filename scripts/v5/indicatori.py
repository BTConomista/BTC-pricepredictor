"""Backtest V5: gli indicatori da combinare, divisi per famiglia. A ogni chiusura solo valori già noti."""

from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI.parent / "v4")]
import tocchi as T  # noqa: E402, F401  (imposta i percorsi)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import cicli as CI  # noqa: E402
import condizioni as K  # noqa: E402
import dati  # noqa: E402
import point_in_time as pit  # noqa: E402
import quattro as Q  # noqa: E402

BASE = dati.REPO / "analysis" / "backtest-v5"
FONTI = BASE / "fonti.json"
ORIZZONTI = (7, 14, 30, 60, 90)
QUATTRO = {"zone di prezzo": Q.FAMIGLIE["zone"], "sentiment": Q.FAMIGLIE["sentiment"], "ciclo": Q.FAMIGLIE["ciclo"], "posizioni BTC": Q.FAMIGLIE["posizioni"]}
ALTRE = {"tendenza": ["mom30", "mom90", "z50", "sma200", "vol30"], "on-chain": ["mvrv", "puell"], "attenzione": ["wiki7_90", "wiki30_365"], "geopolitica": ["gpr30", "gpr30_365"],
         "dollaro": ["usd30", "usd90", "yen30"], "tassi": ["t10_90", "reale", "reale90", "curva"], "liquidità Fed": ["liq28", "liq91"],
         "posizioni Nasdaq": ["ndx_leva", "ndx_leva28", "ndx_gestori"], "posizioni S&P 500": ["spx_leva", "spx_leva28", "spx_gestori"],
         "posizioni oro": ["oro_fondi", "oro_fondi28"], "posizioni VIX": ["vix_leva", "vix_leva28"]}
BREVI = ("sentiment", "posizioni BTC", "attenzione")                            # storia troppo corta per valutarle dal 2017
FILE = {"cot_ndx": "cftc/cot_nasdaq_mini.csv", "cot_spx": "cftc/cot_sp500_emini.csv", "cot_oro": "cftc/cot_gold.csv", "cot_vix": "cftc/cot_vix.csv",
        "wiki": "wikimedia/bitcoin_10_lingue.csv", "gpr": "altri/geopolitical_risk_daily.csv"}
ONCHAIN = {"realized_cap": "bitcoin-realized-cap", "puell": "bitcoin-puell-multiple"}
DA = pd.Timestamp("2012-01-01", tz="UTC")


def _repo(k: str) -> bytes:
    """Testo originale, solo righe già note al cutoff."""
    f = dati.REPO / "data" / "external" / FILE[k]
    if k != "gpr":
        return K._taglia(f)
    r = f.read_text().splitlines()
    return ("\n".join([r[0], *[x for x in r[1:] if x[:10] <= dati.ULTIMO_GIORNO]]) + "\n").encode()


def _onchain(k: str, cartella: Path) -> bytes:
    r = (dati.fuori_repo(cartella) / f"{ONCHAIN[k]}.csv").read_text().splitlines()
    return ("\n".join([r[0], *[x for x in r[1:] if x[:10] <= dati.ULTIMO_GIORNO]]) + "\n").encode()


def indirizzo(nome: str) -> str:
    return f"https://data.explore21.com/v1/metrics/{nome}?format=csv&to={dati.ULTIMO_GIORNO}"


def impronte(cartella: Path) -> dict[str, str]:
    return {k: hashlib.sha256(_repo(k)).hexdigest() for k in FILE} | {k: hashlib.sha256(_onchain(k, cartella)).hexdigest() for k in ONCHAIN}


def verifica(cartella: Path) -> None:
    reg = json.loads(FONTI.read_text())["file"]
    for k, x in impronte(cartella).items():
        if reg[k]["sha256"] != x:
            raise dati.E.InputNotCleared(f"{k}: contenuto diverso dal registro")


def netto(u: pd.DataFrame, lungo: str, corto: str) -> pd.Series:
    return (u[lungo] - u[corto]) / u["open_interest_all"]


def da_uscita(s: pd.Series, uscita, indice: pd.DatetimeIndex, giorni: int = 21) -> np.ndarray:
    """L'ultimo valore già uscito a ogni chiusura."""
    s = pd.Series(s.to_numpy(float), pd.DatetimeIndex(uscita).astype(indice.dtype)).sort_index()
    return pd.merge_asof(pd.DataFrame(index=indice), s[~s.index.duplicated(keep="last")].rename("x").to_frame(), left_index=True, right_index=True, tolerance=pd.Timedelta(days=giorni))["x"].to_numpy()


def altri(indice: pd.DatetimeIndex, grezzi: dict[str, bytes]) -> pd.DataFrame:
    """Posizioni su altri mercati, attenzione, rischio geopolitico, on-chain. `grezzi`: testo dei file."""
    leggi = lambda k: pd.read_csv(io.BytesIO(grezzi[k]))  # noqa: E731
    X = {}
    for nome, k in (("ndx", "cot_ndx"), ("spx", "cot_spx"), ("vix", "cot_vix")):
        u = K.allinea(leggi(k), indice)
        X[f"{nome}_leva"] = netto(u, "lev_money_positions_long", "lev_money_positions_short")
        X[f"{nome}_leva28"] = X[f"{nome}_leva"].diff(28)
        if nome != "vix":
            X[f"{nome}_gestori"] = netto(u, "asset_mgr_positions_long", "asset_mgr_positions_short")
    X["oro_fondi"] = netto(K.allinea(leggi("cot_oro"), indice), "m_money_positions_long_all", "m_money_positions_short_all")
    X["oro_fondi28"] = X["oro_fondi"].diff(28)
    w = leggi("wiki")
    v, a = w["total"].astype(float), pd.to_datetime(w["available_at"], utc=True)
    m = {n: v.rolling(n).mean() for n in (7, 30, 90, 365)}
    X["wiki7_90"], X["wiki30_365"] = da_uscita(np.log(m[7] / m[90]), a, indice), da_uscita(np.log(m[30] / m[365]), a, indice)
    g = leggi("gpr")
    a, v = pit.available_at("altri/geopolitical_risk_daily.csv", g["date"])[0], g["GPRD"].astype(float)
    X["gpr30"], X["gpr30_365"] = da_uscita(np.log(v.rolling(30).mean()), a, indice), da_uscita(np.log(v.rolling(30).mean() / v.rolling(365).mean()), a, indice)
    r, p = leggi("realized_cap"), leggi("puell")
    due = lambda d: pd.to_datetime(d["date"], utc=True) + pd.Timedelta(days=2)  # noqa: E731  (chiusura del giorno, più uno di margine)
    X["mvrv"], X["puell"] = da_uscita(np.log(r["market_cap_usd"] / r["realized_cap_usd"]), due(r), indice), da_uscita(np.log(p["puell_multiple"].astype(float)), due(p), indice)
    return pd.DataFrame({k: np.asarray(x, float) for k, x in X.items()}, index=indice)


def tabella(d: pd.DataFrame, grezzi: dict[str, bytes], in_piu: pd.DataFrame | None = None) -> pd.DataFrame:
    """Tutti gli indicatori tranne la fase del ciclo, che dipende dall'orizzonte. Dopo il primo valore, un buco tiene l'ultimo dato noto."""
    u = K.ufficiali(d.index)
    c = K.caratteristiche(d, u)
    X = Q.zone(d).join(Q.sentiment(d.index)).join(Q.posizioni(u)).join(c[sum((ALTRE[k] for k in ("tendenza", "dollaro", "tassi", "liquidità Fed")), [])]).join(altri(d.index, grezzi))
    if in_piu is not None:
        X = X.join(in_piu.reindex(d.index))
    return X.replace([np.inf, -np.inf], np.nan).ffill()


def con_fase(X: pd.DataFrame, d: pd.DataFrame, h: int) -> pd.DataFrame:
    return X.assign(fase=CI.analogo(np.log(d["close"].to_numpy()), d.index, h).astype(float))


def grezzi(cartella: Path) -> dict[str, bytes]:
    verifica(cartella)
    return {k: _repo(k) for k in FILE} | {k: _onchain(k, cartella) for k in ONCHAIN}


def scheda(cartella: Path) -> dict:
    i = impronte(cartella)
    cftc = {"fonte": "CFTC, Commitments of Traders", "diritti": "pubblico dominio USA"}
    note = {"cot_ndx": cftc, "cot_spx": cftc, "cot_oro": cftc, "cot_vix": cftc,
            "wiki": {"fonte": "Wikimedia Pageviews API, voce Bitcoin in 10 lingue", "diritti": "CC0"},
            "gpr": {"fonte": "Geopolitical Risk Index, Dario Caldara e Matteo Iacoviello (https://www.matteoiacoviello.com/gpr.htm)", "diritti": "CC BY", "stato": "rivisto senza vintage: solo esplorativo"},
            "realized_cap": {"fonte": "Data: Explore21 (https://charts.explore21.com/bitcoin-realized-cap)", "diritti": "CC BY 4.0", "stato": "vintage di oggi: solo esplorativo"},
            "puell": {"fonte": "Data: Explore21 (https://charts.explore21.com/bitcoin-puell-multiple)", "diritti": "CC BY 4.0", "stato": "vintage di oggi: solo esplorativo"}}
    return {k: {"file": f"data/external/{FILE[k]}" if k in FILE else indirizzo(ONCHAIN[k]), "sha256": i[k], **note[k]} for k in i}
