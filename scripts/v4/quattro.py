"""Backtest V4, E: che cosa dicono, da soli, zone di prezzo, sentiment, cicli e posizioni. Esplorativo."""

from __future__ import annotations

import hashlib
import io

import tocchi as T  # noqa: I001  (imposta i percorsi)
import numpy as np
import pandas as pd

import cicli as CI
import condizioni as K
import point_in_time as pit
import statistica as st

FNG = "data/external/alternative_me/fear_greed.csv"
FAMIGLIE = {"zone": ["pos90", "dgiu90", "dsu90", "affollamento"], "sentiment": ["fng", "fng30"], "ciclo": ["fase", "dd", "g_ath"],
            "posizioni": ["cot_leva", "cot_gestori", "cot_leva28", "cot_gestori28"]}
ORIZZONTI, MINIMO, SCARTO, LIVELLO = (7, 30, 90), 365, 90, -0.10
INIZIO, RISTIMA = pd.Timestamp("2021-01-01", tz="UTC"), 91
PERIODI = {"2021-22": ("2021-01-01", "2023-01-01"), "2023-25": ("2023-01-01", "2026-01-01")}


def testo_fng(fine: str) -> str:
    r = (T.QUI.parent.parent / FNG).read_text().splitlines()
    return "\n".join([r[0], *[x for x in r[1:] if x[:10] <= fine]]) + "\n"


def impronta() -> str:
    return hashlib.sha256(testo_fng(K.dati.ULTIMO_GIORNO).encode()).hexdigest()


def sentiment(indice: pd.DatetimeIndex, fine: str = K.dati.ULTIMO_GIORNO) -> pd.DataFrame:
    """L'ultimo valore già noto a ogni chiusura, al massimo di 7 giorni prima."""
    f = pd.read_csv(io.StringIO(testo_fng(fine)))
    a = pit.available_at("alternative_me/fear_greed.csv", f["date"])[0]
    s = pd.DataFrame({"fng": f["value"].astype(float).to_numpy()}, index=pd.DatetimeIndex(a).astype(indice.dtype)).sort_index()
    x = pd.merge_asof(pd.DataFrame(index=indice), s, left_index=True, right_index=True, tolerance=pd.Timedelta(days=7))
    return x.assign(fng30=x["fng"].diff(30))


def posizioni(u: pd.DataFrame) -> pd.DataFrame:
    oi = u["cot_open_interest_all"]
    x = pd.DataFrame({"cot_leva": (u["cot_lev_money_positions_long"] - u["cot_lev_money_positions_short"]) / oi,
                      "cot_gestori": (u["cot_asset_mgr_positions_long"] - u["cot_asset_mgr_positions_short"]) / oi})
    return x.assign(cot_leva28=x["cot_leva"].diff(28), cot_gestori28=x["cot_gestori"].diff(28))


def zone(d: pd.DataFrame, massimo: tuple[float, pd.Timestamp] | None = None) -> pd.DataFrame:
    """Zone di prezzo e distanza dal massimo storico. `massimo`: valore e chiusura del massimo già noto prima dell'inizio di d."""
    c, a, b = d["close"], d["high"].rolling(90).max(), d["low"].rolling(90).min()
    v = np.full(len(c), np.nan)
    if len(c) >= 200:
        w = np.lib.stride_tricks.sliding_window_view(c.to_numpy(), 200)
        v[199:] = (np.abs(w / w[:, -1:] - 1) <= 0.05).mean(1)
    h, m0, t0 = d["high"].to_numpy(), *(massimo or (-np.inf, d.index[0]))
    su = np.maximum(np.maximum.accumulate(h), m0)
    quando = pd.Series(d.index.where((h >= su) & (h > m0)), d.index).ffill().fillna(t0)
    return pd.DataFrame({"pos90": (c - b) / (a - b), "dgiu90": np.log(c / b), "dsu90": np.log(a / c), "affollamento": v,
                         "dd": c / su - 1, "g_ath": (d.index - pd.DatetimeIndex(quando)).days.astype(float)}, index=d.index)


def variabili(d: pd.DataFrame, altre: pd.DataFrame | None = None) -> dict[int, pd.DataFrame]:
    """Una tabella per orizzonte: cambia solo «fase», l'andamento dei cicli passati sui prossimi h giorni."""
    X = zone(d).join(sentiment(d.index)).join(posizioni(K.ufficiali(d.index)))
    if altre is not None:
        X = X.join(altre.reindex(d.index))
    lc = np.log(d["close"].to_numpy())
    return {h: X.assign(fase=CI.analogo(lc, d.index, h)) for h in ORIZZONTI}


# ---------------------------------------------------------------- E1: una variabile alla volta
def terzi(x: np.ndarray, minimo: int = MINIMO) -> np.ndarray:
    """-1 terzo basso, 0 medio, +1 alto, con le soglie del solo passato. NaN finché i dati sono meno di `minimo`."""
    s = pd.Series(x)
    lo, hi = (s.expanding(minimo).quantile(q).to_numpy() for q in (1 / 3, 2 / 3))
    return np.where(np.isfinite(lo) & np.isfinite(x), np.where(x >= hi, 1.0, np.where(x <= lo, -1.0, 0.0)), np.nan)


def spostamenti(s: np.ndarray, y: np.ndarray, scarto: int) -> tuple[float, float]:
    """y medio nel terzo alto meno terzo basso, e p a due code contro lo stesso segnale spostato nel tempo."""
    def d(q):
        a, b = q > 0, q < 0
        return y[a].mean() - y[b].mean() if a.any() and b.any() else np.nan
    o, n = d(s), len(s)
    f = np.array([d(np.roll(s, k)) for k in range(scarto, n - scarto)])
    f = f[np.isfinite(f)]
    return o, (1 + (np.abs(f - f.mean()) >= abs(o - f.mean())).sum()) / (len(f) + 1)


def letture(d: pd.DataFrame, X: dict[int, pd.DataFrame], P: dict[int, np.ndarray], colonne: list[str], prova=spostamenti) -> pd.DataFrame:
    """P[h]: probabilità ufficiale di toccare LIVELLO entro h giorni."""
    c, righe = d["close"].to_numpy(), []
    for h in ORIZZONTI:
        su = K.esito(c, h)
        tocco = np.where(np.isfinite(su), T.estremi(d, h)[0] >= -np.log1p(LIVELLO), np.nan) - P[h]
        for nome in colonne:
            x = X[h][nome].to_numpy(float)
            s = np.where(d.index >= pd.Timestamp("2018-02-01", tz="UTC"), x, np.nan) if nome == "fase" else terzi(x)
            for cosa, y in (("rialzo", su), ("tocco -10% meno previsto", tocco)):
                v = np.isfinite(s) & np.isfinite(y)
                if v.sum() < 2 * SCARTO + 365:
                    continue
                o, p = prova(s[v], y[v], max(SCARTO, h))
                q = lambda k, a=s[v], b=y[v]: b[a == k].mean() if (a == k).any() else np.nan  # noqa: E731
                righe.append({"variabile": nome, "misura": cosa, "h": h, "giorni": int(v.sum()), "dal": d.index[v][0].date().isoformat(), "terzo_basso": q(-1), "terzo_medio": q(0), "terzo_alto": q(1),
                              "tutti": y[v].mean(), "alto_meno_basso": o, "p": p})
    r = pd.DataFrame(righe)
    return r.assign(p_holm=st.holm(r["p"]))


# ---------------------------------------------------------------- E2: tutto insieme
def logistica(X: np.ndarray, y: np.ndarray, Z: np.ndarray) -> np.ndarray:
    from forecast_integrity import logistic_regression
    m, s = X.mean(0), X.std(0)
    s = np.where(s > 0, s, 1)
    return logistic_regression(alpha=100.0, max_iter=500, solver="lbfgs").fit((X - m) / s, y).predict_proba(np.clip((Z - m) / s, -5, 5))[:, 1]


def cammina(X: pd.DataFrame, y: np.ndarray, h: int, inizio: pd.Timestamp = INIZIO) -> np.ndarray:
    """Probabilità fuori campione: a ogni ristima solo esiti maturi (partenza + h <= oggi)."""
    A, ok, p = X.to_numpy(float), np.isfinite(X.to_numpy(float)).all(1), np.full(len(X), np.nan)
    for i in range(X.index.searchsorted(inizio), len(X), RISTIMA):
        q = np.flatnonzero(ok[:i - h + 1] & np.isfinite(y[:i - h + 1]))
        b = np.arange(i, min(i + RISTIMA, len(X)))
        b = b[ok[b]]
        if len(q) >= 365 and 0 < y[q].mean() < 1 and len(b):
            p[b] = logistica(A[q], y[q], A[b])
    return p


def frequenza(y: np.ndarray, h: int) -> np.ndarray:
    """Quota di esiti positivi già maturi a t."""
    f = pd.Series(y).expanding().mean().shift(h).to_numpy()
    return f


def logit(p):
    p = np.clip(p, 0.001, 0.999)
    return np.log(p / (1 - p))


def modelli(d: pd.DataFrame, X: dict[int, pd.DataFrame], P: dict[int, np.ndarray], famiglie: dict[str, list[str]] = FAMIGLIE, inizio: pd.Timestamp = INIZIO, B: int = st.REPLICHE) -> pd.DataFrame:
    c, t, righe = d["close"].to_numpy(), d.index, []
    insiemi = {"tutte": sum(famiglie.values(), [])} | famiglie
    for h in ORIZZONTI:
        su = K.esito(c, h)
        tocco = np.where(np.isfinite(su), T.estremi(d, h)[0] >= -np.log1p(LIVELLO), np.nan)
        prove = [("rialzo", n, X[h][v], su, frequenza(su, h)) for n, v in insiemi.items()]
        prove.append(("tocco -10%", "tutte", X[h][insiemi["tutte"]].assign(ufficiale=logit(P[h])), tocco, P[h]))
        pr = {(a, b): (cammina(Z, y, h, inizio), y, base) for a, b, Z, y, base in prove}
        v = (t >= inizio) & np.all([np.isfinite(p) & np.isfinite(y) & np.isfinite(b) for p, y, b in pr.values()], axis=0)
        for (cosa, nome), (p, y, base) in pr.items():
            D = pd.DataFrame({"m": (base[v] - y[v]) ** 2 - (p[v] - y[v]) ** 2}, index=t[v])
            k, q = st.confronto(D, st.blocco(h), B).iloc[0], st.non_sovrapposte(D, h).iloc[0]
            r = {"misura": cosa, "famiglie": nome, "h": h, "giorni": int(v.sum()), "dal": t[v][0].date().isoformat(), "brier": ((p[v] - y[v]) ** 2).mean(), "brier_benchmark": ((base[v] - y[v]) ** 2).mean(), "p_media": p[v].mean(), "vero": y[v].mean(),
                 "azzeccate": ((p[v] > 0.5) == (y[v] > 0.5)).mean(), "azzeccate_benchmark": ((base[v] > 0.5) == (y[v] > 0.5)).mean(), "diff": k["diff"], "ic_basso": k["ic_basso"], "ic_alto": k["ic_alto"], "p": k["p"], "nonsovr_quota_pos": q["nonsovr_quota_pos"]}
            for n, (a, b) in PERIODI.items():
                w = D[(D.index >= pd.Timestamp(a, tz="UTC")) & (D.index < pd.Timestamp(b, tz="UTC"))]
                r[f"diff_{n}"] = w["m"].mean() if len(w) else np.nan
            righe.append(r)
    r = pd.DataFrame(righe)
    r["p_holm"] = st.holm(r["p"])
    per = r[[f"diff_{n}" for n in PERIODI]]
    r["promosso"] = (r["p_holm"] < 0.05) & (r["diff"] > 0) & (per > 0).all(axis=1) & (r["nonsovr_quota_pos"] >= 0.9)
    return r


def oggi(d: pd.DataFrame, X: dict[int, pd.DataFrame], P: dict[int, np.ndarray], x: dict[int, pd.Series], p: dict[int, float], famiglie: dict[str, list[str]] = FAMIGLIE) -> tuple[pd.DataFrame, pd.DataFrame]:
    """x[h]: valori di oggi; p[h]: probabilità ufficiale di oggi. Soglie e coefficienti stimati solo su d."""
    c, st_, mo, tutte = d["close"].to_numpy(), [], [], sum(famiglie.values(), [])
    for n in tutte:
        s, v = X[7][n].dropna(), float(x[7][n])
        lo, hi = s.quantile(1 / 3), s.quantile(2 / 3)
        st_.append({"variabile": n, "oggi": v, "soglia_bassa": lo, "soglia_alta": hi, "terzo": "" if n == "fase" else "alto" if v >= hi else "basso" if v <= lo else "medio"})
    for h in ORIZZONTI:
        su = K.esito(c, h)
        tocco = np.where(np.isfinite(su), T.estremi(d, h)[0] >= -np.log1p(LIVELLO), np.nan)
        for cosa, nome, Z, y, z in [("rialzo", n, X[h][v], su, x[h][v]) for n, v in ({"tutte": tutte} | famiglie).items()] + [
                ("tocco -10%", "tutte", X[h][tutte].assign(u=logit(P[h])), tocco, pd.concat([x[h][tutte], pd.Series({"u": float(logit(p[h]))})]))]:
            ok = np.isfinite(Z.to_numpy(float)).all(1) & np.isfinite(y)
            mo.append({"misura": cosa, "famiglie": nome, "h": h, "probabilita": float(logistica(Z.to_numpy(float)[ok], y[ok], z.to_numpy(float)[None, :])[0]), "frequenza_storica": float(y[ok].mean())})
    return pd.DataFrame(st_), pd.DataFrame(mo)


def fase_oggi(d: pd.DataFrame, giorno: pd.Timestamp, h: int) -> float:
    """Segno della media dei cicli chiusi nei prossimi h giorni, dalla stessa distanza dall'halving. d: solo storia nota."""
    lc, H = np.log(d["close"].to_numpy()), d.index.searchsorted(K.HALVING)
    i = H[:-1] + int(K.fase(pd.DatetimeIndex([giorno]))[0])
    return float(np.sign(sum(lc[k + h] - lc[k] for k in i if k + h < len(lc))))


def situazione(d: pd.DataFrame, rec: pd.DataFrame) -> dict[int, pd.Series]:
    """Le stesse variabili all'ultima chiusura di `rec` (ultime 230 barre). Il massimo storico viene da d."""
    k, t = int(np.argmax(d["high"].to_numpy())), rec.index
    cot = pd.read_csv(T.QUI.parent.parent / "data" / "external" / K.UFFICIALI["cot"])
    x = zone(rec, (float(d["high"].iloc[k]), d.index[k])).join(sentiment(t, t[-1].date().isoformat())).join(posizioni(K.allinea(cot, t).add_prefix("cot_"))).iloc[-1]
    return {h: pd.concat([x, pd.Series({"fase": fase_oggi(d, t[-1], h)})]) for h in ORIZZONTI}


def scheda() -> dict:
    return {"file": FNG, "sha256": impronta(), "hash_di": f"intestazione e righe con date <= {K.dati.ULTIMO_GIORNO}", "fonte": "Alternative.me, Crypto Fear & Greed Index (https://alternative.me/crypto/fear-and-greed-index/)",
                                  "diritti": "Uso consentito, anche commerciale, con attribuzione accanto ai dati (regole lette il 25/12/2026)", "stato": "solo esplorativo: vintage non verificabile da qui"}
