"""Backtest V5: solo dati inventati."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts" / "v5"))
import combina as C  # noqa: E402, I001
import aggiunte as G  # noqa: E402
import controlli as K5  # noqa: E402
import esegui_v5 as X5  # noqa: E402
import finti as F  # noqa: E402
import indicatori as I  # noqa: E402
import oggi as O  # noqa: E402

N = 1500
T0 = pd.date_range("2018-01-01", periods=N, freq="D", tz="UTC")


def rumore(k=5, seme=1):
    return np.random.default_rng(seme).normal(size=(N, k))


def cot(lungo, corto):
    g = pd.date_range("2020-01-07", periods=8, freq="7D")
    return pd.DataFrame({"date": g.strftime("%Y-%m-%d"), "open_interest_all": 100, lungo: np.arange(8) + 50, corto: 40, "asset_mgr_positions_long": 30, "asset_mgr_positions_short": 10,
                         "available_at": (g + pd.Timedelta(days=3, hours=20)).strftime("%Y-%m-%dT%H:%M:%SZ")}).to_csv(index=False).encode()


def test_altri_indicatori_solo_valori_usciti():
    g = pd.date_range("2018-06-01", periods=700, freq="D")
    v = np.exp(np.random.default_rng(0).normal(size=700).cumsum() / 20)
    s = g.strftime("%Y-%m-%d")
    grezzi = {**{k: cot("lev_money_positions_long", "lev_money_positions_short") for k in ("cot_ndx", "cot_spx", "cot_vix")}, "cot_oro": cot("m_money_positions_long_all", "m_money_positions_short_all"),
              "wiki": pd.DataFrame({"date": s, "available_at": (g + pd.Timedelta(days=2, hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"), "total": 1000 * v}).to_csv(index=False).encode(),
              "gpr": pd.DataFrame({"date": s, "GPRD": 100 * v}).to_csv(index=False).encode(),
              "realized_cap": pd.DataFrame({"date": s, "realized_cap_usd": 1.0, "market_cap_usd": v}).to_csv(index=False).encode(),
              "puell": pd.DataFrame({"date": s, "puell_multiple": v}).to_csv(index=False).encode()}
    t = pd.date_range("2020-01-08", "2020-02-20", freq="D", tz="UTC")
    X = I.altri(t, grezzi)
    # il rapporto del 14/1 esce il 17/1 alle 20: si vede dalla chiusura del 18
    assert X.loc["2020-01-17", "ndx_leva"] == pytest.approx(0.10) and X.loc["2020-01-18", "ndx_leva"] == pytest.approx(0.11) and X.loc["2020-01-18", "oro_fondi"] == pytest.approx(0.11)
    assert X.loc["2020-01-18", "spx_gestori"] == pytest.approx(0.20) and np.isnan(X.loc["2020-01-10", "ndx_leva"])
    p = pd.Series(v, g)
    assert X.loc["2020-02-01", "mvrv"] == pytest.approx(np.log(p["2020-01-30"]))      # chiusura del 31/1: valore del 30
    w = 1000 * p
    assert X.loc["2020-02-01", "wiki7_90"] == pytest.approx(np.log(w.rolling(7).mean() / w.rolling(90).mean())["2020-01-29"])


def test_registro_rifiuta_file_cambiati(tmp_path, monkeypatch):
    f = tmp_path / "fonti.json"
    f.write_text('{"file": {"a": {"sha256": "x"}}}')
    monkeypatch.setattr(I, "FONTI", f)
    monkeypatch.setattr(I, "impronte", lambda c: {"a": "x"})
    I.verifica(tmp_path)
    monkeypatch.setattr(I, "impronte", lambda c: {"a": "y"})
    with pytest.raises(I.dati.E.InputNotCleared):
        I.verifica(tmp_path)


def test_quante_combinazioni():
    q, a = list(I.QUATTRO), list(I.ALTRE)
    f = C.per_famiglia(q, a)
    assert len(f) == 15 + 4 * 11 + 6 * 11 + 4 * 55 == len(set(f)) and max(len(x) for x in f) == 4
    s = C.per_indicatore(43)
    assert [(g, x.shape) for g, x in s] == [("singoli", (43, 1)), ("coppie", (903, 2)), ("terne", (12341, 3))]
    nomi = sum((I.QUATTRO | I.ALTRE).values(), [])
    assert len(nomi) == len(set(nomi)) == 43


def test_cammina_uguale_al_conto_diretto():
    A, h = rumore(), 7
    A[:200, 4] = np.nan                                                        # un indicatore che nasce dopo
    y = (A[:, 0] + rumore(1, 9)[:, 0] > 0).astype(float)
    G = np.arange(800, N, C.PASSO)
    gruppi = [("singoli", np.array([[0], [3]])), ("coppie", np.array([[0, 1], [2, 4]])), ("terne", np.array([[0, 2, 4]]))]
    P = C.cammina(A, y[:, None], gruppi, G, G[0], h, da=50, quante=0)["previsioni"]
    i = G[3]
    for col, s, g in ((0, [0], 50), (2, [0, 1], 50), (3, [2, 4], 200), (4, [0, 2, 4], 200)):
        X, v = A[g:i - h + 1][:, s], y[g:i - h + 1]
        m, d = X.mean(0), X.std(0)
        Z = (X - m) / d
        w = np.linalg.solve(Z.T @ Z + C.RIDGE * np.eye(len(s)), Z.T @ (v - v.mean()))
        q = i + 10
        assert P[q, col] == pytest.approx(v.mean() + np.clip((A[q, s] - m) / d, -5, 5) @ w, abs=1e-5)
    assert np.isnan(P[:800]).all() and np.isfinite(P[800:]).all()
    with pytest.raises(ValueError, match="Orizzonte"):
        C.cammina(A, y[:, None], gruppi, G, G[0], 120)
    A[900, 1] = np.nan
    with pytest.raises(ValueError, match="buchi"):
        C.cammina(A, y[:, None], gruppi, G, G[0], h)


def ricerca_lenta(P, y, G, inizio, h, gruppi, quante):
    """Punti e voto delle migliori, contati un giorno alla volta."""
    giu, e, fine = P <= 0.5, 1 - 2 * y, len(y) - h
    punti = np.array([sum(e[j] for j in range(inizio, fine) if giu[j, k]) for k in range(P.shape[1])])
    voto, col = {}, 0
    for g, S in gruppi:
        voto[g] = np.zeros(len(y), bool)
        for i, f in zip(G, np.append(G[1:], len(y))):
            if i < inizio:
                continue
            passato = [sum(e[j] for j in range(G[0], i - h + 1) if giu[j, col + k]) for k in range(len(S))]
            scelte = [k for k in sorted(range(len(S)), key=lambda k: (-passato[k], k))[:quante] if passato[k] > 0]
            for j in range(i, f):
                voto[g][j] = bool(scelte) and np.mean([giu[j, col + k] for k in scelte]) > 0.5
        col += len(S)
    return punti, voto


def test_mondi_insieme_uguali_a_uno_alla_volta_e_al_conto_lento():
    A, h = rumore(6), 14
    A[:150, 5] = np.nan
    Y = np.column_stack([(A[:, 1] * a + rumore(1, 20 + j)[:, 0] > 0.1).astype(np.float32) for j, a in enumerate((0.3, 0, -0.5))])
    G, gruppi = np.arange(600, N, C.PASSO), C.per_indicatore(6)
    tutti = C.cammina(A, Y, gruppi, G, G[3], h, quante=3, blocco=4)
    for m in range(3):
        o = C.cammina(A, Y[:, [m]], gruppi, G, G[3], h, quante=3)
        punti, voto = ricerca_lenta(o["previsioni"], Y[:, m], G, G[3], h, gruppi, 3)
        np.testing.assert_array_equal(o["punti"][:, 0], punti)
        np.testing.assert_array_equal(tutti["punti"][:, m], punti)
        for g, _ in gruppi:
            np.testing.assert_array_equal(o["scelte"][g]["giu"], voto[g])
            atteso = ((1 - 2 * Y[:N - h, m]) * voto[g][:N - h]).sum()
            assert o["scelte"][g]["punti"][0] == tutti["scelte"][g]["punti"][m] == pytest.approx(atteso)


def test_cammina_non_guarda_avanti():
    A, h, k = rumore(), 14, 1200
    y = (A[:, 1] + rumore(1, 5)[:, 0] > 0).astype(float)
    B, z = A.copy(), y.copy()
    B[k + 1:], z[k - h + 1:] = rumore(5, 77)[k + 1:], 1 - z[k - h + 1:]         # gli esiti noti a k sono quelli partiti entro k - h
    a, b = (C.cammina(x, v[:, None], C.per_indicatore(5), np.arange(600, N, C.PASSO), 600 + 3 * C.PASSO, h) for x, v in ((A, y), (B, z)))
    np.testing.assert_allclose(a["previsioni"][:k + 1], b["previsioni"][:k + 1])
    for g in C.GRUPPI:
        np.testing.assert_array_equal(a["scelte"][g]["giu"][:k + 1], b["scelte"][g]["giu"][:k + 1])
    assert not np.allclose(a["previsioni"][k + 1:], b["previsioni"][k + 1:])


def test_mercati_finti():
    d = I.dati.sintetiche(5226)
    c, tagli = d["close"].to_numpy(), C.tagli(d.index)
    L, r = F.mercati(c, tagli, 50), np.diff(np.log(c))
    assert L.shape == (5226, 50) and np.allclose(L[:tagli[0] + 1], np.log(c)[:tagli[0] + 1, None])      # prima dell'inizio, il mercato vero
    for a, b in zip(tagli[:-1], tagli[1:]):
        np.testing.assert_allclose(L[b], np.log(c[b]))                         # stessa salita in ogni tratto
        f, K = np.diff(L[a:b + 1, 3]), F.indici(len(c), tagli, 50)[a:b, 3]
        assert K.min() >= a and K.max() < b and np.ptp(f - r[K]) < 1e-12 and abs(f[0] - r[K[0]]) < 0.02
        assert (np.diff(K) == 1).mean() == pytest.approx(1 - 1 / F.BLOCCO, abs=0.02)      # rendimenti veri dello stesso tratto, a blocchi
    assert abs(np.corrcoef(np.diff(L[tagli[0]:], axis=0).T, r[tagli[0]:])[-1, :-1]).mean() < 0.05
    np.testing.assert_array_equal(L, F.mercati(c, tagli, 50))
    k = F.candele(d, tagli, 50, 7)
    np.testing.assert_allclose(np.log(k["close"]), L[:, 7])                    # stesso mercato, con le candele
    assert (k["high"] >= k[["open", "close"]].max(axis=1) - 1e-9).all() and (k["low"] <= k[["open", "close"]].min(axis=1) + 1e-9).all() and k.index.equals(d.index)
    np.testing.assert_allclose(k.iloc[:tagli[0] + 1], d.iloc[:tagli[0] + 1])
    y = C.esiti(np.log(c)[:, None], 7)[:, 0]
    np.testing.assert_array_equal(y[:-7], I.K.esito(c, 7)[:-7])


def test_contro_il_caso_e_corretto():
    g = np.random.default_rng(1)
    P = np.round(g.normal(0, 60, (500, 401)))
    P[:, 0], P[9, 1:] = 0, 0                                                   # una combinazione che nei mondi finti non dice mai «giù»
    P[7, 0], P[9, 0] = 420, 14
    x = F.contro_il_caso(P, 7)
    p = F.corretto(x["z"], x["z_max"])
    assert p[7] == pytest.approx(1 / 401) and x["p"][7] == pytest.approx(1 / 401) and x["z"][9] == pytest.approx(2)       # due finestre indipendenti, non infinito
    assert p[9] > 0.9 and x["migliore_per_caso"].max() == P[:, 1:].max()
    assert F.corretto([-1.0, 0.5, 9.0], np.array([0.0, 1.0, 2.0])).tolist() == [1.0, 0.75, 0.25]


def test_giudica_corregge_su_tutte_le_celle():
    r = lambda h, z, p2: {"scelte": pd.DataFrame({"h": h, "gruppo": ["a", "b"], "punti": 0.1, "arena": "dal 2021", "punti_2021-22": [0.1, p2], "punti_2023-25": 0.1, "z": z, "indipendenti": 40}), "z_max": {"scelte": np.arange(200.0) * h / 100}}  # noqa: E731
    o = X5.giudica([r(1, [1.95, 9.0], 0.1), r(2, [9.0, 9.0], -0.1)])["scelte"]
    assert o["p_corretto"].iloc[0] == pytest.approx((1 + 102) / 201) and o["p_corretto"].iloc[1] == pytest.approx(1 / 201)      # contano anche i mondi dell'altra cella
    assert o["promosso"].tolist() == [False, True, True, False]


def test_misura_a_mano():
    t = pd.date_range("2021-01-01", periods=4, tz="UTC")
    r = C.misura(np.array([1.0, 1, 0, 0]), np.array([0.0, 1, 1, 0]), np.array([-0.2, 0.1, 0.3, -0.1]), t, "dal 2021")
    assert (r["azzeccate"], r["sempre_su"], r["punti"], r["quota_giu"]) == (0.5, 0.5, 0.0, 0.5) and r["punti_2021-22"] == 0 and np.isnan(r["punti_2023-25"])
    assert r["rend_dopo_su"] == pytest.approx(0.1) and r["rend_dopo_giu"] == pytest.approx(-0.05)


@pytest.fixture(scope="module")
def finto():
    """Mercato inventato e tabella inventata, con un indicatore che conosce davvero i prossimi 7 giorni in un caso su due."""
    d = I.dati.sintetiche(5226)
    g, X = np.random.default_rng(2), {}
    for k in sum((I.QUATTRO | I.ALTRE).values(), []):
        X[k] = np.repeat(g.normal(size=len(d) // 20 + 1), 20)[:len(d)]
    X = pd.DataFrame(X, index=d.index)
    X.loc[:"2018-06-01", ["fng", "fng30", "cot_leva", "cot_gestori", "cot_leva28", "cot_gestori28", "wiki7_90", "wiki30_365"]] = np.nan
    su = np.log(d["close"].shift(-7) / d["close"]).fillna(0)
    X["curva"] = np.where(g.random(len(d)) < 0.7, np.sign(su), g.normal(size=len(d)))
    return d, X


def test_direzione_su_un_mercato_finto(finto):
    d, X = finto
    o = C.direzione(d, X, 7, "dal 2017", mondi=60)
    r = o["indicatori"]
    s = r[r["gruppo"] == "singoli"].set_index("combinazione")
    assert len(s) == 35 and s["z"].idxmax() == "curva" and s.loc["curva", "p"] < 0.02
    assert r[(r["gruppo"] == "terne")].sort_values("punti")["combinazione"].tail(20).str.contains("curva").all()
    assert F.corretto(s["z"], o["z_max"]["indicatori"]).min() < 0.02 and (s.drop(index="curva")["p"] < 0.05).mean() < 0.2
    assert o["riassunto"]["combinazioni"].tolist() == [35, 595, 6545] and (o["riassunto"]["p_migliore"] < 0.02).all()
    assert (o["scelte"].set_index("gruppo").loc[["coppie", "terne", "famiglie"], ["punti", "p"]].to_numpy() @ [1, -5] > 0.1).all()
    f = o["famiglie"]
    assert len(f) == len(C.per_famiglia(*map(list, C.colonne("dal 2017")))) and f["brier"].between(0.1, 0.3).all() and (f[f["famiglie"].str.contains("tassi")]["punti"] > 0.1).all()
    assert C.colonne("dal 2017")[0].keys() == {"zone di prezzo", "ciclo"} and "attenzione" not in C.colonne("dal 2017")[1]


def test_direzione_senza_segnale(finto):
    d, X = finto
    o = C.direzione(d, X.assign(curva=X["reale"][::-1].to_numpy()), 30, "dal 2021", mondi=60)
    assert F.corretto(o["indicatori"]["z"], o["z_max"]["indicatori"]).min() > 0.05 and o["riassunto"]["combinazioni"].tolist() == [43, 903, 12341]
    assert (o["scelte"]["p"] > 0.02).all() and len(o["famiglie"]) == 345 and len(o["coppie_tutte"]) == 903


def test_regole_su_un_mercato_finto(finto):
    d, X = finto
    o = C.regole(d, X, 7, 1, mondi=60)
    r, m = o["regole"], o["regole_migliori"]
    assert r["regole"].tolist() == [70, 86] and (r["p"] < 0.02).all() and (r["azzeccate"] > 0.7).all() and (F.corretto(r["z"], o["z_max"]["regole"]) < 0.02).all()
    assert m.groupby("arena").head(2)["regola"].str.startswith("curva").all() and (F.corretto(m.groupby("arena").head(1)["z"], o["z_max"]["regole_migliori"]) < 0.02).all()
    pred, y = np.array([1, 0, -1, 1.0]), np.array([1, 0, 0, 0.0])
    assert C.guadagno(pred, y) == pytest.approx(1 + 1 - 1 - 1 * -0.5)


def test_tocco_corregge_solo_se_sa(finto):
    d, X = finto
    g = np.random.default_rng(4)
    E = np.full((len(d), 61), np.nan)
    y = np.repeat(g.random((len(d) // 7 + 1, 61)) < 0.15, 7, axis=0)[1500:len(d) - 7]
    E[1500:len(d) - 7] = y - 0.15
    o = C.tocco(d, X, E, 7, "dal 2021")
    t = o["tocco"]
    assert set(t["gruppo"]) == set(C.GRUPPI) and F.corretto(t["z"], o["z_max"]["tocco"]).min() > 0.05 and np.isfinite(t[["tolto", "tolto_2021-22", "tolto_2023-25"]].to_numpy()).all()
    X = X.assign(curva=np.r_[np.zeros(1500), y[:, 0], np.zeros(7)])            # un indicatore che sa quando il tocco arriva
    o = C.tocco(d, X, E, 7, "dal 2021")
    t = o["tocco"].set_index("combinazione")
    assert t.loc["curva", "tolto"] > 0.08 and F.corretto([t.loc["curva", "z"]], o["z_max"]["tocco"])[0] < 0.02 and t.loc["curva", "tolto"] < t.loc["curva", "brier_ufficiale"]
    with pytest.raises(ValueError):
        E[3000] = np.nan
        C.tocco(d, X, E, 7, "dal 2021")


def mock_external(monkeypatch, idx):
    # No actual vendor CSV belongs in a synthetic null test.
    g = np.random.default_rng(42)
    a = pd.DataFrame(g.normal(size=(len(idx), 6)), idx,
                     ["fng", "fng30", "cot_leva", "cot_gestori", "cot_leva28", "cot_gestori28"])
    monkeypatch.setattr(I.Q, "sentiment", lambda i: a[["fng", "fng30"]].reindex(i))
    monkeypatch.setattr(I.K, "ufficiali", lambda i: a.reindex(i))
    monkeypatch.setattr(I.Q, "posizioni", lambda u: u[["cot_leva", "cot_gestori", "cot_leva28", "cot_gestori28"]])

def test_mondo_e_letture_di_v4(monkeypatch):
    d = I.dati.sintetiche(5226, seme=1)
    mock_external(monkeypatch, d.index)
    metodo = {h: "FREQ" for h in K5.TOCCO}
    vero, finto = K5.mondo((d, 3, None, metodo)), K5.mondo((d, 3, 1, metodo))
    n, P = len(d), I.T.probabilita(d, 7, {m: {7: np.ones(len(d))} for m in ("FREQ", "EWMA", "GARCH")})
    np.testing.assert_allclose(vero[0][7], (P[0] - P[1]["FREQ"])[:, I.T.DISTANZE.index(-0.10)], atol=1e-6)
    assert np.isnan(vero[0][30][n - 30:]).all() and np.isfinite(vero[0][30][n - 31]) and not np.allclose(vero[0][7][3000:3400], finto[0][7][3000:3400])
    X, y = I.Q.variabili(d), I.K.esito(d["close"].to_numpy(), 30)
    s = I.Q.terzi(X[30]["dd"].to_numpy())
    v = np.isfinite(s) & np.isfinite(y)
    assert len(vero[1]) == 78 and vero[1][("dd", "rialzo", 30)] == pytest.approx(y[v & (s > 0)].mean() - y[v & (s < 0)].mean())
    pub = vero[1].rename("alto_meno_basso").reset_index().assign(p=0.5, p_holm=1.0)
    r = K5.letture_v4([vero[1], finto[1], K5.mondo((d, 3, 2, metodo))[1]], pub)
    assert len(r) == 78 and r["p"].isin([1 / 3, 2 / 3, 1]).all() and (r["p_corretto"] >= r["p"] - 1e-9).all() and np.allclose(r["alto_meno_basso"], r["alto_meno_basso_v4"])


def test_taratura_gira(monkeypatch):
    d = I.dati.sintetiche(5226)
    mock_external(monkeypatch, d.index)
    g = pd.DataFrame({k: np.random.default_rng(i).normal(size=len(d)) for i, k in enumerate(["cot_leva", *sum(I.ALTRE.values(), [])])}, index=d.index)
    monkeypatch.setattr(I, "tabella", lambda f, _: I.Q.zone(f).join(I.Q.sentiment(f.index)).join(I.Q.posizioni(I.K.ufficiali(f.index)).drop(columns="cot_leva")).join(g).ffill())
    r = K5.taratura((d, {}, 3, 1, 7, "dal 2021", 20))
    assert set(r) == {"mercato", "arena", "h", "indicatori", "famiglie", "scelte", "singole_sotto_005"} and all(1 / 21 <= r[k] <= 1 for k in ("indicatori", "famiglie", "scelte"))


def tabella_finta(d, seme=3):
    """Tutte le colonne di V5, a caso ma lente come quelle vere."""
    nomi = [c for c in sum((I.QUATTRO | I.ALTRE).values(), []) if c != "fase"]
    return pd.DataFrame(np.random.default_rng(seme).normal(size=(len(d), len(nomi))), d.index, nomi).rolling(20, min_periods=1).mean()


def test_valore_aggiunto_trova_solo_chi_aiuta():
    d = I.dati.sintetiche(5226)
    tab, h = tabella_finta(d), 14
    y = C.esiti(np.log(d["close"].to_numpy())[:, None], h)[:, 0]
    tab["usd90"] = y + np.random.default_rng(8).normal(size=len(d))              # l'unica famiglia che sa qualcosa
    r = G.aggiunge(("dal 2021", h), d, tab, {k: I.ALTRE[k] for k in ("dollaro", "tassi", "posizioni oro")}, quanti=60)
    q = r["aggiunge"].assign(p_corretto=lambda x: F.corretto(x["z"], r["z_max"]["aggiunge"]))
    assert len(q) == 12 and (q.loc[q["con"] == "dollaro", "p_corretto"] < 0.05).all() and (q.loc[q["con"] == "dollaro", "aggiunti"] > 0.05).all()
    assert (q.loc[q["con"] != "dollaro", "p_corretto"] > 0.05).all()
    np.testing.assert_allclose(q["punti_insieme"] - q["punti_da_solo"], q["aggiunti"], atol=1e-6)
    tab.loc[tab.index[3000], "usd90"] = np.nan
    with pytest.raises(ValueError, match="esterna"):
        G.aggiunge(("dal 2021", h), d, tab, {"dollaro": I.ALTRE["dollaro"]}, quanti=2)


def test_economia_rifatta_uguale_a_v4_e_una_coda():
    d = I.dati.sintetiche(5226)
    s, v4 = G.resa(d), G.A4.economia(d).set_index(["regola", "costo_pct"])["sharpe"]
    for (k, z), v in s.items():
        assert v == pytest.approx(v4[k, 100 * z] - v4["comprare e tenere", 100 * z])
    finte = [pd.Series(np.random.default_rng(j).normal(size=2), index=s.index[:2]) for j in range(99)]
    r = G.economia([pd.Series([9.0, -9.0], index=s.index[:2]), *finte])
    assert r["p"].tolist() == [0.01, 1.0] and r["p_corretto"].tolist() == [0.01, 1.0]


def test_anno_per_anno_e_lettura_di_oggi():
    d = I.dati.sintetiche(5226)
    tab, h = tabella_finta(d), 30
    a = G.anno_per_anno(d, tab)
    anni = a[(a["h"] == h) & (a["anno"] != "tutti")]
    n = pd.Series(d.index[C.riga(d.index, "2017-01-01"):len(d) - h].year).value_counts()
    assert anni["anno"].iloc[0] == 2017
    for k in ("sempre su", "ciclo + dollaro", "quota_giu ciclo"):
        assert (anni[k].to_numpy() * n[anni["anno"].astype(int)].to_numpy()).sum() / n.sum() == pytest.approx(a[(a["h"] == h) & (a["anno"] == "tutti")][k].iloc[0])
    # la lettura di oggi con i dati di oggi uguali all'ultima riga = la previsione del motore, ristimato all'ultimo giorno
    x, t = tab.iloc[-1], d.index
    r = O.leggi(d, tab, x, t[-1], h, "dal 2021").set_index("insieme")["p_rialzo"]
    X = I.con_fase(tab, d, h)
    X.iloc[-1, X.columns.get_loc("fase")] = I.Q.fase_oggi(d, t[-1], h)
    v = I.QUATTRO["ciclo"] + I.ALTRE["dollaro"]
    p = C.cammina(X[v].to_numpy(float), C.esiti(np.log(d["close"].to_numpy())[:, None], h), [("x", np.arange(len(v))[None, :])], np.array([len(d) - 1]), len(d) - 1, h, C.tagli(t)[0], quante=0)["previsioni"][-1, 0]
    assert r["ciclo + dollaro"] == pytest.approx(float(p), abs=1e-5)
    with pytest.raises(ValueError, match="usd90"):
        O.leggi(d, tab, x.where(x.index != "usd90"), t[-1], h, "dal 2021")


def test_regola_del_ciclo_per_anno():
    d = I.dati.sintetiche(5226)
    r = G.regola_del_ciclo(d)
    q = r[r["h"] == 90].set_index("anni")
    anni = q.loc["2017":"2025"]
    for k in ("sempre_su", "regola", "quota_giu"):
        assert np.average(anni[k], weights=anni["giorni"]) == pytest.approx(q.loc["tutti", k])
    assert q.loc["senza 2018 e 2022", "giorni"] == anni.drop(["2018", "2022"])["giorni"].sum() and anni.index[0] == "2017"
