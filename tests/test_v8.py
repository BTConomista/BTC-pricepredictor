"""V8: il banco conta giusto, nessuna regola guarda avanti, il giudizio riconosce un metodo vero e non si fa ingannare dal caso."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "v8"))
import apprendimento as A  # noqa: E402
import banco as B  # noqa: E402
import combinazioni as K  # noqa: E402
import esterni as X  # noqa: E402
import gestione as G  # noqa: E402
import orologio as R  # noqa: E402
import prezzi as P  # noqa: E402
import serie as Z  # noqa: E402


@pytest.fixture(scope="module")
def ore():
    """Candele orarie inventate, dal 2016 alla fine della prova."""
    g = np.random.default_rng(1)
    t = pd.date_range(pd.Timestamp("2016-01-01 01:00", tz="UTC"), B.FINE, freq="h").as_unit("ns")
    s = 0.006 * np.exp(0.5 * np.sin(np.arange(len(t)) / 700))
    c = 20000 * np.exp(np.cumsum(s * g.standard_t(5, len(t)) / 1.3))
    o = np.r_[20000, c[:-1]]
    su, giu = (np.exp(s * g.exponential(0.5, len(t))) for _ in range(2))
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * su, "low": np.minimum(o, c) / giu, "close": c, "volume": g.gamma(2, 100, len(t))}, t.rename("t"))


@pytest.fixture(scope="module")
def b(ore):
    return B.Banco(ore)


def test_il_banco_conta_giusto(b):
    n = len(b.t["1d"])
    S = pd.DataFrame({"nome": ["sempre dentro", "un giorno solo", "corto"]})
    p = np.zeros((n, 3), np.int8)
    p[:, 0], p[2200, 1], p[2195:2205, 2] = 1, 1, -1
    m = B.Magazzino.da(b, p, "1d", S)
    i = {k: j for j, k in enumerate(zip(m.S["nome"], m.S["versione"]))}
    assert set(i) == {("sempre dentro", "solo compra"), ("un giorno solo", "solo compra"), ("corto", "solo vende")}      # niente doppioni
    e = m.eccesso(B.PROVA)
    assert abs(e[:, i["sempre dentro", "solo compra"]].sum()) < 1e-4                                                        # tenere sempre vale zero
    r = b.r["1d"]
    assert m.g[:, i["un giorno solo", "solo compra"]].sum() == pytest.approx(r[2200], abs=1e-6)
    assert m.k[:, i["un giorno solo", "solo compra"]].sum() == pytest.approx(2 * B.COSTO)
    assert m.g[:, i["corto", "solo vende"]].sum() == pytest.approx(-r[2195:2205].sum(), abs=1e-6)
    x = B.racconto(b, np.ones(n), "1d", B.PROVA)
    assert x["guadagno"] == pytest.approx(x["tenere"]) and x["operazioni"] == 0
    x = B.racconto(b, p[:, 1], "1d", B.PROVA)
    assert x["guadagno"] == pytest.approx((1 + r[2200] - B.COSTO) * (1 - B.COSTO) - 1) and x["operazioni"] == 1


def test_le_griglie_sono_coerenti(b):
    giorno = np.random.default_rng(0).choice([-1, 0, 1], len(b.t["1d"])).astype(np.int8)
    S = pd.DataFrame({"nome": ["x"]})
    a = B.Magazzino.da(b, giorno[:, None], "1d", S)
    q = B.Magazzino.da(b, b.su(giorno, b.t["1d"], "4h")[:, None], "4h", S)
    assert np.allclose(a.k, q.k, atol=1e-6) and np.corrcoef(a.g[:, 0], q.g[:, 0])[0, 1] > 0.99


@pytest.mark.parametrize("passo,lungo", [("4h", 300), ("1d", 200)])
def test_le_regole_tecniche_non_guardano_avanti(ore, passo, lungo):
    from esegui_v8 import candele
    d = candele(ore, passo).iloc[-2500:]
    corto = d.iloc[:-300]
    for (f, n, x), (_, n2, y) in zip(P.tutte(d, lungo), P.tutte(corto, lungo)):
        comuni = [k for k in n if k in n2]
        i, j = [n.index(k) for k in comuni], [n2.index(k) for k in comuni]
        diversi = (x[:, i][600:len(corto)] != y[:, j][600:]).any(0)
        assert (len(comuni) >= 0.9 * len(n) or f == "sequenze di candele") and not diversi.any(), (f, len(comuni), len(n), [k for k, v in zip(comuni, diversi) if v][:5])


def test_le_regole_di_giornata_non_guardano_avanti(ore):
    d = ore.iloc[-8000:]
    corto = d.iloc[:-1000]
    for (f, n, x), (_, n2, y) in zip(P.giornata(d), P.giornata(corto)):
        comuni = [k for k in n if k in n2]
        i, j = [n.index(k) for k in comuni], [n2.index(k) for k in comuni]
        diversi = (x[:, i][2000:len(corto)] != y[:, j][2000:]).any(0)
        assert len(comuni) > 5 and not diversi.any(), (f, [k for k, v in zip(comuni, diversi) if v][:5])


def test_mattoni():
    e = np.array([0, 1, 0, 0, -1, 0, 0, 0])
    assert P.tieni(e, 2).tolist() == [0, 1, 1, 0, -1, -1, 0, 0]
    x = np.array([np.nan, 50, 75, 60, 45, 20, 40, 55.0])
    assert P.fino_a_meta(x, 70, 30, 50).tolist() == [0, 0, 1, 1, 0, -1, -1, 0]
    assert P.fino_all_opposto(x > 70, x < 30).tolist() == [0, 0, 1, 1, 1, -1, -1, -1]
    g = np.array([0, 0, 0, 1, 1, 1])
    assert P.nel_giorno(np.array([0, 1, 0, 0, 0, 0], bool), np.array([0, 0, 0, 0, 1, 0], bool), g).tolist() == [0, 1, 1, 0, -1, -1]


def test_sequenze():
    o, c = np.zeros(200) + 10, np.tile([11, 11, 9, 11, 9.0], 40)
    f, n, x = next(P.sequenze(pd.DataFrame({"open": o, "close": c}), 100))
    assert x[:, n.index("dopo la sequenza ++-")].tolist()[:10] == [0, 0, 1, 0, 0, 0, 0, 1, 0, 0]


def test_stop_e_obiettivo():
    c = np.array([100, 101, 103, 104, 90, 95, 96.0])
    s = np.array([0, 1, 1, 1, 1, -1, -1], np.int8)
    assert G.con_stop(s, c, c, c, None, 0.02).tolist() == [0, 1, 1, 0, 0, -1, -1]                                        # +2,97% alla chiusura successiva
    assert G.con_stop(s, c, c, c, 0.05, None).tolist() == [0, 1, 1, 1, 0, -1, -1]


def test_un_dato_vale_solo_dopo_l_uscita():
    t = pd.date_range("2024-01-01", periods=6, freq="D", tz="UTC").as_unit("ns")
    d = pd.DataFrame({"available_at": pd.to_datetime(["2024-01-02T12:00Z", "2024-01-04T00:00Z"], utc=True)})
    assert np.array_equal(X.nota(d, [1.0, 2.0], t), [np.nan, np.nan, 1, 2, 2, 2], equal_nan=True)
    assert np.isnan(X.nota(d, [1.0, 2.0], t, pd.Timedelta(days=1))[-1])
    x = np.random.default_rng(0).normal(size=1500).cumsum()
    a, z = X.giornaliere(x), X.giornaliere(x[:1200])
    assert all((a[k][:1200] == z[k]).all() for k in a)


def test_orologio(b):
    D, nomi, fam = R.disegni()
    assert D.shape == (168, len(nomi)) and nomi[0] == "da lun 00 a lun 01" and sum(f == "finestre della settimana" for f in fam) == 168 * 167
    m = R.settimanali(b)
    for j in (0, 5000, len(nomi) - 1):
        q = B.Magazzino.da(b, np.tile(D[:, j], B.SETTIMANE)[:, None].astype(np.int8), "1h", pd.DataFrame({"nome": ["x"]}))
        assert np.allclose(m.g[:, j], q.g[:, 0], atol=1e-5) and np.allclose(m.k[1:, j], q.k[1:, 0], atol=1e-6)


def test_sosia_e_massimi():
    g = np.random.default_rng(2)
    e = g.normal(size=(101, 300)).astype(np.float32)
    e[:, 1], e[:, 2] = -e[:, 0], 3 * e[:, 0]
    q = B.sosia(B.normali(e))
    assert q[0] == q[1] == q[2] and len(np.unique(q)) == 298
    assert np.array_equal(q, B.sosia(B.normali(e * g.choice([-1, 1], (101, 1)).astype(np.float32))))                        # il segno del mercato non conta
    k, E = np.zeros_like(e), B.segni(999, 101)
    M = B.massimi(e, k, E)
    z = np.abs(B.t_e_costo(e, k)[0])
    assert B.p_tutti(M, z.max()) > 0.02 and np.allclose(M, np.abs(E @ B.normali(e)).max(1), atol=1e-4)
    forte = np.c_[e, g.normal(0.9, 1, 101)].astype(np.float32)
    t = B.t_e_costo(forte, np.zeros_like(forte))[0]
    assert t.argmax() == 300 and B.p_tutti(B.massimi(forte, np.zeros_like(forte), E), t[300]) < 0.01
    assert B.pbo(e, k, quante=300)["pbo"] > 0.25 and B.pbo(forte, np.zeros_like(forte), quante=300)["pbo"] < 0.05


def test_bayes():
    p = np.array([0.4, 0.4, 0.4, 0.0])
    x = B.aggiorna(p, np.full(4, 3.0), np.array([np.nan, 0.0, 4.0, 4.0]))
    assert x[0] == pytest.approx(0.4) and x[1] == pytest.approx(0.25, abs=0.02) and x[2] > 0.9 and x[3] == 0
    assert B.prima_del_passato(np.array([10, 5, 2, 0]), np.array([10, 4, 0.5, 0.1])).tolist() == pytest.approx([0, 0.2, 0.75, 0.75])


def test_se_niente_fosse_vero():
    import giudizio as J
    g, livelli = np.random.default_rng(3), np.round(np.arange(2.5, 5, 0.1), 1)
    giri = []
    for _ in range(200):                                                        # 300 gruppi inutili a giro, metà dei quali con un passato
        z = np.sort(np.abs(g.normal(size=300)))[::-1]
        z = z[z >= 2.5]
        giri.append(((z[:, None] >= livelli).sum(0), z, np.where(g.random(len(z)) < 0.5, g.normal(size=len(z)), np.nan)))
    q = J.se_niente_fosse_vero(giri, livelli)
    assert len(q) == 200 and q["piu_alta"].between(0, 1).all() and q["piu_alta"].median() < 0.6
    prima = np.array([0.0, 0.2, 0.7])
    assert J.di_partenza(prima, np.array([2.5, 3.0, 3.5]), np.array([2.4, 2.5, 3.2, 9.0])).tolist() == [0.0, 0.0, 0.2, 0.7]


def test_i_metodi_famosi_hanno_nomi_unici():
    from noti import FAMOSI
    assert len({x[0] for x in FAMOSI}) == len(FAMOSI) == 46 and {x[5] for x in FAMOSI} == {"segui", "contrario"}


def test_combinazioni(monkeypatch):
    s = np.array([[1, 1, -1], [1, -1, 0], [-1, -1, 1], [0, 1, 1]], np.int8)
    monkeypatch.setattr(K, "TERNE", 3)
    pezzi = K.prepara(s)
    assert pezzi == [("coppie", 0), ("coppie", 1), ("terne", 0)]
    for pezzo in pezzi:
        Q, chi = K.stati(pezzo)
        assert Q.shape[1] == len(chi)
        for c, q in zip(chi, Q.T):
            assert np.array_equal(K.stato(tuple(int(v) for v in c if v >= 0), s), q)
    assert K.stato((0, 1, 0), s).tolist() == [1, 0, -1, 0] and K.stato((0, 1, 1), s).tolist() == [0, 1, 0, 0]
    assert K.nome((0, 1, 2, 3), ["a", "b", "c"]) == "maggioranza di [a], contrario di [b], contrario di [c]"


def test_guadagni_e_chi_batte_tenere():
    import giudizio as J
    g, x, k = np.array([[0.1, 0.0], [-0.2, 0.0]]), np.array([[7.0, 0.0], [7.0, 0.0]]), np.array([[0.001, 0.0], [0.0, 0.0]])
    q = B.guadagni(g, x, k)
    assert q[0, 0] == pytest.approx(1.099 * 0.8 - 1) and q[1, 0] == pytest.approx(0.899 * 1.2 - 1) and np.isnan(q[:, 1]).all()
    r = J.quanti_battono(np.array([[0.5, 2.0, 3.0, np.nan]]), np.array([[9.0, -0.5, 9.0, 9.0]]), 1.0, 2.0)
    assert r["metodi"] == 3 and r["battono_2024_25"] == pytest.approx(2 / 3) and r["battono_2018_23_chi_batte_dal_2024"] == 0.5 and r["in_perdita_2018_23_chi_batte_dal_2024"] == 0.5 and r["in_tutti_e_due"] == pytest.approx(1 / 3)


def test_il_gruppo_non_guarda_avanti(b):
    import gruppo as U
    g = np.random.default_rng(5)
    n = len(b.t["1d"])
    P = g.choice(np.array([-1, 0, 1], np.int8), (n, 40))
    P[: 157 * 7, 0] = np.sign(b.r["1d"][: 157 * 7])                              # un metodo che conosce il futuro, ma solo fino al 2020
    m = B.Magazzino.da(b, P, "1d", pd.DataFrame({"nome": np.arange(40), "famiglia": "x", "rivista": False}))
    T = U.Tutti.__new__(U.Tutti)
    T.base, T.v, T.s, T.nomi = m, np.empty((0, 5), np.int16), None, []
    T.t, T.c = ({y: m.punteggi(slice(0, d.start))[k] for y, d in U.ANNI.items()} for k in (0, 1))
    i, v = T.scelti(2021, 5, np.ones(len(m), bool), candidati=60)
    assert m.S["nome"].iloc[i[0]] == 0 and v[0] == 1 and len(i) == 5
    x, e, k = U.portafoglio(m.scegli(i[:1]), v[:1], U.ANNI[2021])
    q = U.numeri(x, e, k, b.r["1w"][U.ANNI[2021]], B.segni(499, 257))
    assert len(x) == 52 and q["p"] > 0.01 and q["guadagno"] == pytest.approx(np.prod(1 + x) - 1)      # nel 2021 torna un metodo qualunque


def test_modelli_e_serie_non_guardano_avanti():
    from sklearn.linear_model import LogisticRegression
    g = np.random.default_rng(4)
    L, r = g.normal(size=(1600, 4)).astype(np.float32), g.normal(0, 0.02, 1600)
    f = lambda y, z: A.cammina(z, (y > 0).astype(int), 3, 900, 1600, 730, lambda: LogisticRegression(), 28)  # noqa: E731
    r2, L2 = r.copy(), L.copy()
    r2[1298:], L2[1301:] = g.normal(0, 0.02, 302), 0                                                                        # l'esito della riga 1298 si conosce alla 1301
    assert np.array_equal(f(r, L)[:1301], f(r2, L2)[:1301], equal_nan=True)
    lc, altro = np.cumsum(r), np.cumsum(np.r_[r[:1300], g.normal(0, 0.05, 300)])
    prove = [lambda x: Z.autoregressivi(np.diff(x, prepend=0), 900, 7, (3,), (250,))[3, 250], lambda x: Z.regimi(np.diff(x, prepend=0), 900, 2, giri=5), lambda x: Z.analogie(x, 20, (3,), (25,))[3, 25],
             lambda x: Z.fourier(x, 180, 3, 7), lambda x: Z.holt(x, 0.1, 0.05)]
    for k, h in enumerate(prove):
        assert np.allclose(h(lc)[:1300], h(altro)[:1300], equal_nan=True), k
        assert np.isfinite(h(lc)[1000:]).all(), k


def test_mercato_spostato():
    """Lo spostamento di zero settimane dà il punteggio normale; una regola che conosce il mercato vince solo lì."""
    import superstiti as Q
    g = np.random.default_rng(3)
    w = 400
    r = g.normal(0, 0.03, w * 7).astype(np.float32)
    P = np.column_stack([np.where(g.random(w * 7) < 0.65, np.sign(r), -np.sign(r)), g.choice([-1, 1], w * 7)]).astype(np.float32)
    k = B.COSTO * np.abs(np.diff(P, axis=0, prepend=0)).sum(0)
    z = Q.spostati(P, r, k, np.r_[0, np.arange(20, 381, 5)])
    e = (P * (r - r.mean())[:, None]).reshape(w, 7, 2).sum(1)
    assert z[0] == pytest.approx((np.abs(e.sum(0)) - k) / np.sqrt((e ** 2).sum(0)), abs=1e-3)
    assert z[0, 0] > z[1:, 0].max() + 3 and abs(z[0, 1]) < 6
    P[: 7 * 100] = 0                                                             # troppo poche settimane attive: non conta
    assert np.isneginf(Q.spostati(P, r, k, np.array([0]))).all()


def test_finestra_della_notte():
    import notte as N
    t = pd.date_range(B.DA - pd.Timedelta(hours=1), B.FINE + pd.Timedelta(hours=1), freq="h")
    c = pd.Series(100.0, t)
    c[t.hour == 23] = 101.0                                                      # ogni giorno alle 23 vale l'1% in più
    r = N.finestra(c, 21, 2)
    assert len(r) == 7 * B.SETTIMANE and np.allclose(r, 0.01) and np.allclose(N.finestra(c, 23, 2), 100 / 101 - 1) and np.allclose(N.finestra(c, 3, 2), 0)
    q = N.riga(r, "2024-25")
    assert q["giorni"] == 707 and q["giorni_su"] == 1 and q["guadagno_costo_0,10%"] == pytest.approx((1.01 * 0.999 ** 2) ** 707 - 1)


def test_quanti_metodi_diversi(b, monkeypatch):
    """Sei copie dello stesso metodo contano per uno, e i costi tolgono chi si muove troppo."""
    import otto_anni as O
    g = np.random.default_rng(9)
    v = np.where(g.random(B.SETTIMANE) < 0.7, 1.0, -1.0)
    Z = B.normali(np.column_stack([v + 0.05 * g.normal(size=B.SETTIMANE) for _ in range(6)] + [g.normal(size=B.SETTIMANE) for _ in range(20)]))
    monkeypatch.setattr(O, "_g", {"Z": Z, "c": np.full(26, 1.0, np.float32)})
    q = dict(zip(O.J.COSTI, O._trovati(np.ones(B.SETTIMANE, np.float32))))
    k = list(O.LIVELLI).index(5.0)
    assert q["nessuno"][k] == 1 and (np.diff(q["nessuno"]) <= 0).all() and (q["0,10%"] <= q["nessuno"]).all()


# ---------------------------------------------------------------- modello a ore congelato
def ore_finte(n: int, seme: int = 4) -> pd.DataFrame:
    g = np.random.default_rng(seme)
    t = pd.date_range("2024-01-01 01:00", periods=n, freq="h", tz="UTC").as_unit("ns")
    c = 50000 * np.exp(np.cumsum(g.normal(0, 0.005, n)))
    o = np.r_[50000, c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.002, "low": np.minimum(o, c) * 0.998, "close": c, "volume": g.lognormal(3, 1, n)}, t)


def test_alberi_congelati_uguali_a_sklearn():
    import modello_ore as M
    g = np.random.default_rng(1)
    X = g.normal(size=(6000, 5)).astype(np.float32)
    y = (X[:, 0] + 0.5 * X[:, 1] * (X[:, 2] > 0) + g.normal(size=6000) > 0).astype(int)
    m = M.modello().fit(X, y)
    p = M.OV.probabilita(X, M.nodi(m, 12), 12, float(m._baseline_prediction.ravel()[0]))
    assert np.allclose(p, m.predict_proba(X)[:, 1], atol=1e-9)


def test_modello_congelato_non_guarda_avanti():
    import modello_ore as M
    k = M.carica()                                                               # controlla anche l'impronta degli alberi
    assert set(k["alberi"]["ore"]) == set(M.ORE_AVANTI) and k["s"]["addestrato_al"].startswith("2025-12-08 00:00")
    d = ore_finte(M.OV.SERVONO + 260)
    P = M.posizioni(d, k)
    assert len(P) == 260 and P.between(0, 1).all() and P.std() > 0
    pd.testing.assert_series_equal(M.posizioni(d.iloc[:-60], k), P.iloc[:-60])


def test_registro_del_modello(tmp_path):
    import modello_ore as M
    d = ore_finte(24 * 5)
    P = pd.Series(np.random.default_rng(0).random(len(d)), d.index)
    da = pd.Timestamp("2024-01-02", tz="UTC")
    q = M.giorni(d["close"], P, da)
    assert list(q["giorno"]) == ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"]      # l'1 è prima dell'inizio
    c, p = d["close"], P
    g = [t for t in d.index if t.floor("D") == da]
    a = np.prod([1 + p[t] * (c[t + M.ORA] / c[t] - 1) - 0.001 * abs(p[t] - p[t - M.ORA]) for t in g]) - 1
    assert q["costi_0,10%"].iloc[0] == pytest.approx(a, abs=2e-6) and q["comprare_e_tenere"].iloc[0] == pytest.approx(c[da + M.GIORNO] / c[da] - 1, abs=2e-6)
    f = tmp_path / "giorni.csv"
    assert len(M.registra(q.iloc[:2], f)) == 2
    cambiati = q.assign(cambi=99.0)
    r = M.registra(cambiati, f)                                                  # i giorni già scritti restano com'erano
    assert len(r) == 4 and r["cambi"].iloc[1] == q["cambi"].iloc[1] and r["cambi"].iloc[3] == 99 and len(pd.read_csv(f)) == 4
    testo = M.pagina(d.index[-1], P, r, {"quota_media_2018_25": 0.18})
    assert "Dal 2024-01-02 al 2024-01-05, 4 giorni" in testo and f"Quota in Bitcoin adesso: {100 * P.iloc[-1]:.0f}%" in testo


def test_prova_di_conferma(b):
    """Sui dati finti: gli stessi numeri del banco, un indovino passa, una moneta no."""
    import conferma as Q
    r, g = b.r["1h"][-168 * 60:], np.random.default_rng(2)
    indovino = np.where(g.random(len(r)) < 0.56, np.sign(r), -np.sign(r)).clip(0)
    q = Q.giudica(indovino, r, 4999)
    P = np.r_[np.zeros(168 * (B.SETTIMANE - 60)), indovino]
    m = B.Magazzino.da(b, P[:, None], "1h", pd.DataFrame({"i": [0]})).scegli([0])
    t, c = m.punteggi(slice(B.SETTIMANE - 60, B.SETTIMANE))
    assert q["settimane"] == 60 and q["punteggio"] == pytest.approx(t[0], abs=2e-3) and q["punteggio 0,10%"] == pytest.approx(t[0] - c[0], abs=4e-3) and q["p"] < 0.001
    assert Q.giudica(g.integers(0, 2, len(r)).astype(float), r, 4999)["p"] > 0.01
    x = pd.Series(np.r_[np.full(21, 100.0), 99, 98, 97, np.full(24, 100.0)], pd.date_range("2024-01-02 00:00", periods=48, freq="h", tz="UTC"))
    assert Q.sera(x, False).sum() == 4 and Q.sera(x, True).sum() == 2 and Q.sera(x, True).iloc[21] == 1      # solo la prima sera arriva dopo un calo
