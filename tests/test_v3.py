"""Backtest V3: solo dati inventati."""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "scripts" / "v3")]
import condizioni as K  # noqa: E402
import cicli as CI  # noqa: E402
import dati  # noqa: E402
import fasce as F  # noqa: E402
import ricerca as R  # noqa: E402

D = K.segno_casuale(dati.sintetiche(5226), 3)
G = np.random.default_rng(5)
UFF = pd.DataFrame({k: 2 + np.cumsum(G.normal(0, 0.01, len(D))) for k in ("nominale_y10", "nominale_y2", "nominale_m3", "reale_y10")}, index=D.index).assign(
    dollaro_value=100 * np.exp(np.cumsum(G.normal(0, 0.003, len(D)))), yen_value=100 * np.exp(np.cumsum(G.normal(0, 0.003, len(D)))), liquidita_net_liquidity=5e6 * np.exp(np.cumsum(G.normal(0, 0.001, len(D)))),
    cot_open_interest_all=1e4, cot_lev_money_positions_long=G.uniform(1e3, 4e3, len(D)), cot_lev_money_positions_short=2e3, cot_asset_mgr_positions_long=3e3, cot_asset_mgr_positions_short=G.uniform(1e3, 4e3, len(D)))


@pytest.mark.parametrize("taglio", [2600, 4700])
def test_caratteristiche_e_condizioni_non_vedono_il_futuro(taglio):
    a, b = K.caratteristiche(D, UFF), K.caratteristiche(D.iloc[:taglio], UFF.iloc[:taglio])
    pd.testing.assert_frame_equal(a.iloc[:taglio], b, check_exact=False, atol=1e-9, rtol=1e-9)
    assert (K.condizioni(a).iloc[:taglio].to_numpy() == K.condizioni(b).to_numpy()).all()
    assert set(K.PER_MODELLI + K.PER_MODELLI_UFF) <= set(a) and not a[K.PER_MODELLI].iloc[1500:].isna().any().any()


def test_dato_ufficiale_usato_solo_dopo_l_uscita():
    t = pd.date_range("2020-01-01", periods=40, tz="UTC")
    d = pd.DataFrame({"date": ["2020-01-01", "2020-01-05"], "available_at": ["2020-01-03T21:00:00Z", "2020-01-10T00:00:00Z"], "value": [1, 2], "release_time_verified": [False, False]})
    v = K.allinea(d, t)["value"]
    assert v[:"2020-01-03"].isna().all() and (v["2020-01-04":"2020-01-09"] == 1).all() and (v["2020-01-10":"2020-01-31"] == 2).all() and v["2020-02-01":].isna().all()


@pytest.mark.parametrize("o", [1, 2, 3])
def test_conteggi_uguali_alla_forza_bruta(o):
    C, y = G.random((300, 6)) < 0.5, (G.random(300) < 0.5).astype(float)
    conta = R.Conta(C, o)
    N, U = conta.tratto(y, 20, 280)
    combo = [k for k in itertools.product(range(6), repeat=o) if list(k) == sorted(k)]
    assert len(N) == len(combo)
    nomi, viste = list("abcdef"), {}
    for i in range(len(N)):
        viste[conta.nome(i, nomi)] = (N[i], U[i])
        a = conta.attive(np.array([i]), 20, 280)[:, 0]
        assert a.sum() == N[i] and y[20:280][a].sum() == U[i]
    for k in combo:
        m = C[20:280][:, list(k)].all(1)
        assert viste[" + ".join(dict.fromkeys(nomi[j] for j in k))] == (m.sum(), y[20:280][m].sum())


@pytest.mark.parametrize("o,g", [(1, None), (2, None), (2, 1461), (3, None), (3, 1461)])
def test_ricerca_non_vede_il_futuro(o, g):
    C, c = K.condizioni(K.caratteristiche(D)).iloc[:, ::9].to_numpy(), D["close"].to_numpy()
    q = D.index.searchsorted(pd.Timestamp("2022-07-01", tz="UTC"))
    for h in (1, 30):
        a = R.cammina(R.Conta(C, o), np.nan_to_num(K.esito(c, h)), D.index, h, g)
        b = R.cammina(R.Conta(C[:q], o), np.nan_to_num(K.esito(c[:q], h)), D.index[:q], h, g)
        assert (a[0][:q] == b[0]).all() and np.array_equal(a[1][:q], b[1], equal_nan=True)


def test_trova_una_regola_vera_e_non_quella_finta():
    """Mercato in cui dopo un giorno di rialzo il successivo sale 8 volte su 10."""
    g, s = np.random.default_rng(1), [1]
    for _ in range(len(D) - 1):
        s.append(s[-1] if g.random() < 0.8 else -s[-1])
    c = 100 * np.exp(np.cumsum(np.array(s) * g.uniform(0.005, 0.03, len(D))))
    y, C = K.esito(c, 1), np.c_[np.r_[False, np.diff(np.log(c)) > 0], g.random((len(D), 5)) < 0.5]
    pred, prom, _ = R.cammina(R.Conta(C, 2), np.nan_to_num(y), D.index, 1, None)
    p = R.punteggio(pred, y, D.index, 1)
    assert p["azzeccate"] > 0.75 and p["vantaggio"] > 0.2 and abs(np.nanmean(prom) - p["azzeccate"]) < 0.04
    z = K.segno_casuale(pd.DataFrame({k: c for k in ("open", "high", "low", "close")}, index=D.index), 4)["close"].to_numpy()
    v = R.punteggio(R.cammina(R.Conta(np.c_[np.r_[False, np.diff(z) > 0], C[:, 1:]], 2), np.nan_to_num(K.esito(z, 1)), D.index, 1, None)[0], K.esito(z, 1), D.index, 1)
    assert abs(v["vantaggio"]) < 0.05


def test_mercato_finto_conserva_volatilita_deriva_e_candele():
    x, r0, r1 = K.segno_casuale(D, 9), np.diff(np.log(D["close"])), None
    r1 = np.diff(np.log(x["close"]))
    assert np.allclose(np.abs(r1 - r0.mean()), np.abs(r0 - r0.mean()))
    assert (x["high"] >= x[["open", "close"]].max(axis=1) * (1 - 1e-9)).all() and (x["low"] <= x[["open", "close"]].min(axis=1) * (1 + 1e-9)).all()


def test_punteggio_a_mano():
    t = pd.date_range("2017-01-01", periods=10, tz="UTC")
    y, p = np.array([1, 1, 1, 0, 0, 1, 1, 0, 1, np.nan]), np.array([1, 0, -1, -1, 0, 1, 0, 1, 0, 1.0])
    z = R.punteggio(p, y, t, 2)
    b = 6 / 9
    assert z["n"] == 5 and z["azzeccate"] == 3 / 5 and z["n_indip"] == 4 and np.isclose(z["vantaggio"], 3 / 5 - (0.6 * b + 0.4 * (1 - b)))
    assert np.isclose(R.punteggio(np.ones(10), y, t, 1)["vantaggio"], 0)                      # sempre su: nessun vantaggio


def test_p_corretto_non_premia_il_migliore_di_tanti():
    g, falsi = np.random.default_rng(2), 0
    for _ in range(200):
        V = g.normal(0, np.linspace(0.01, 0.1, 40), (301, 40))
        r = pd.DataFrame({"vantaggio": V[0], "n": 1, "n_indip": 99, "azzeccate": 0.8} | {f"{k}_{n}": 1.0 for k in ("vant", "azz") for n, *_ in R.PERIODI} | {f"nind_{n}": 99 for n, *_ in R.PERIODI})
        falsi += R.giudica(r, V[1:])["obiettivo_70"].any()
    assert falsi <= 20                                                                       # attesi 10 su 200


def test_estremi_di_ciclo_e_previsioni_solo_dal_passato():
    c = np.full(len(D), 100.0)
    H = np.append(D.index.searchsorted(K.HALVING), len(D))
    for k in range(4):
        c[H[k] + 500], c[H[k] + 590 if k == 3 else H[k] + 870] = 200 + k, 50 - k
    v = CI.estremi(np.log(c), D.index)[0]
    assert v.tolist() == [[500, 370], [500, 370], [500, 370], [500, 90]]
    lc, q = np.log(D["close"].to_numpy()), H[3] + 200
    for h in (90, 365):
        assert (CI.analogo(lc, D.index, h)[:q] == CI.analogo(lc[:q], D.index[:q], h)).all()
        a, b = CI.estremi(lc, D.index), CI.estremi(lc[:q], D.index[:q])
        assert (CI.calendario(a, D.index, h)[0][:q] == CI.calendario(b, D.index[:q], h)[0]).all()
    assert (CI.analogo(lc, D.index, 90)[:H[1]] == 0).all()


def test_fasce_al_70_tengono_e_non_vedono_il_futuro():
    a, b = F.previsioni(D), F.previsioni(D.iloc[:4000])
    for k in a:
        assert np.allclose(a[k][1][:4000], b[k][1], equal_nan=True)
    v = F.valuta({k: x for k, x in a.items()}, D.index)
    assert v[(v["h"] <= 7)]["vera"].between(0.6, 0.8).all()
    y = F.bersagli(D, 3)
    i = 1000
    assert np.isclose(y["minimo"].iloc[i], np.log(D["low"].iloc[i + 1:i + 4].min() / D["close"].iloc[i])) and np.isclose(y["massimo"].iloc[i], np.log(D["high"].iloc[i + 1:i + 4].max() / D["close"].iloc[i]))


def test_modelli_trovano_un_segnale_vero_e_non_vedono_il_futuro():
    pytest.importorskip("sklearn")
    import modelli as M
    g = np.random.default_rng(3)
    X = g.normal(size=(len(D), 4))
    c = 100 * np.exp(np.cumsum(np.r_[0, 0.02 * np.sign(X[:-1, 0] + 0.4 * g.normal(size=len(D) - 1)) * g.uniform(0.5, 1.5, len(D) - 1)]))
    q = D.index.searchsorted(pd.Timestamp("2018-01-01", tz="UTC"))
    y = K.esito(c[:q + 1], 1)
    p = M.probabilita(X[:q + 1], np.nan_to_num(y), D.index[:q + 1], 1, 1461)
    w = q - 90
    assert np.allclose(M.probabilita(X[:w], np.nan_to_num(K.esito(c[:w], 1)), D.index[:w], 1, 1461), p[:w], equal_nan=True)
    r = M.valuta({(1, "f", "i"): (y, p)}, D.index[:q + 1], 300)
    assert (r[(r["modello"] == "MEDIA4") & (r["soglia"] == 0.7)]["azzeccate"] > 0.8).all() and r["p_corretto"].min() < 0.05


def test_specifica_v3_emette_una_volta_valuta_solo_il_maturato_e_copia_la_fase_storica(tmp_path, monkeypatch):
    import json

    import prospettico_v3 as P3
    s = P3.congela(D, "x", {h: (0.7, 0.6) for h in P3.ORIZZONTI}, [])
    monkeypatch.setattr(P3, "SPEC", tmp_path / "s.json")
    P3.SPEC.write_text(json.dumps(s))
    a, b = D.iloc[-231:-1], D.iloc[-230:]
    ora = lambda x: (x.index[-1] + pd.Timedelta(hours=10)).to_pydatetime()  # noqa: E731
    P3.passo(a, "x", ora(a), ora(a), "c", tmp_path)
    prima = {f: f.read_bytes() for f in tmp_path.rglob("*.jsonl")}
    assert len(prima) == 1 and "già presente" in P3.passo(a, "x", ora(a), ora(a), "c", tmp_path)[0] and "nessun esito maturato" in "\n".join(P3.stato(tmp_path))
    P3.passo(b, "x", ora(b), ora(b), "c", tmp_path)
    assert all(f.read_bytes() == v for f, v in prima.items()) and [f.name[-10:] for f in (tmp_path / "esiti").iterdir()] == ["h001.jsonl"]
    r = [json.loads(x) for x in next(iter(prima)).read_text().splitlines()]
    lc, i = np.log(D["close"].to_numpy()), len(D) - 2
    for x in r[:3]:
        assert (x["forecast"]["direzione"] == "su") == (CI.analogo(lc, D.index, x["horizon_days"])[i] > 0)
    q = next(x["forecast"] for x in r if x["experiment_id"] == "V3-D-fasce70" and x["horizon_days"] == 30)
    assert q["non_tocca_sotto_usd"] < q["chiude_sopra_usd"] < q["chiude_sotto_usd"] < q["non_tocca_sopra_usd"] and q["fascia_da_usd"] < q["chiude_sopra_usd"]
    with pytest.raises(ValueError):
        P3.emetti(a, s, (a.index[-1] + pd.Timedelta(days=1)).to_pydatetime(), ora(a), "x", "c")


def test_crolli_e_regolarita():
    import verifiche as W
    lc = np.log(np.array([1, 10, 8, 2, 5, 11, 12, 9, 2.5, 13, 14, 3, 4], float))
    assert W.crolli(lc, 0.7)[0] == [(1, 3, True), (6, 8, True), (10, 11, False)]
    assert W.regolarita([(0, 5, True), (100, 110, True), (230, 221, False)]) == (30.0, 6.0)
    x = W.percorsi_a_blocchi(D["close"].to_numpy(), 3, 180)
    assert x.shape == (3, len(D)) and np.isin(np.round(np.diff(x[0]), 9), np.round(np.diff(np.log(D["close"])), 9)).all()


def test_segnale_forza_v31_stessa_condizione_della_ricerca_e_giorni_muti(tmp_path, monkeypatch):
    import json

    import prospettico_v31 as P31
    C = K.condizioni(K.caratteristiche(D))["Bollinger50 > 2"].to_numpy() > 0
    assert np.array_equal(C, (P31.zeta(D["close"]) > P31.SOGLIA).to_numpy()) and 0 < C.sum() < len(C) / 2
    st = {str(h): {"azzeccate": 0.7, "sempre_su": 0.55} for h in P31.ORIZZONTI}
    monkeypatch.setattr(P31, "SPEC", tmp_path / "s.json")
    P31.SPEC.write_text(json.dumps(P31.congela(D, "x", st)))
    ora = lambda x: (x.index[-1] + pd.Timedelta(hours=10)).to_pydatetime()  # noqa: E731
    i, j = np.flatnonzero(C[300:-10])[-1] + 300, np.flatnonzero(~C[300:-10])[-1] + 300
    for n, (k, acceso) in enumerate(((i, True), (j, False))):
        g, a, b = tmp_path / str(n), D.iloc[k - 229:k + 1], D.iloc[k - 221:k + 9]
        P31.passo(a, "x", ora(a), ora(a), "c", g)
        r = [json.loads(x) for x in next((g / "previsioni").iterdir()).read_text().splitlines()]
        assert {x["forecast"]["direzione"] for x in r} == {"su" if acceso else None} and ("ACCESO" in "\n".join(P31.stato(g))) == acceso
        P31.passo(b, "x", ora(b), ora(b), "c", g)
        e = [json.loads(f.read_text()) for f in (g / "esiti").iterdir()]
        assert len(e) == 1 and e[0]["acceso"] == acceso and e[0]["outcome"]["su"] == bool(D["close"].iloc[k + 7] > D["close"].iloc[k]) and (e[0]["loss"] is None) == (not acceso)
    with pytest.raises(ValueError):
        P31.emetti(a, json.loads(P31.SPEC.read_text()), (a.index[-1] + pd.Timedelta(days=1)).to_pydatetime(), ora(a), "x", "c")


def test_condizioni_singole_tasso_di_base_per_tratto():
    import verifiche as W
    N, U, B = np.array([[[10.0], [10.0]]]), np.array([[[9.0], [3.0]]]), np.array([[0.9, 0.3]])
    n, z = W._forza_statistica(N, U, B, (0, 1))
    assert n[0, 0] == 20 and z[0, 0] == pytest.approx(0)       # accesa a caso in due periodi diversi: nessun vantaggio
