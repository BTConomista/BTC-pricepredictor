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


def test_combinazioni():
    s = np.array([[1, 1, -1], [1, -1, 0], [-1, -1, 1], [0, 1, 1]], np.int8)
    for sorgente in (K.coppie(s), K.terne(s)):
        for chi, Q in sorgente:
            for c, q in zip(chi, Q.T):
                assert np.array_equal(K.stato(tuple(int(v) for v in c), s), q)
    assert K.stato((0, 1, 0), s).tolist() == [1, 0, -1, 0] and K.stato((0, 1, 1), s).tolist() == [0, 1, 0, 0]
    assert K.nome((0, 1, 2, 3), ["a", "b", "c"]) == "maggioranza di [a], contrario di [b], contrario di [c]"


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
