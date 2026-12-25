"""Backtest V6: motore in C, bersagli, analisi tecnica e giudizio finale, su soli dati inventati."""

import itertools
import os
import shutil
import sys
from math import comb
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")                                  # i test girano già in parallelo
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

pytest.importorskip("talib")
if shutil.which("gcc") is None:
    pytest.skip("serve gcc", allow_module_level=True)
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "scripts" / "v6")]
import aggiunte_v6 as G  # noqa: E402
import bersagli as B  # noqa: E402
import esegui_v6 as V  # noqa: E402
import fuori as U  # noqa: E402
import insieme as Z  # noqa: E402
import leggi_v6 as L  # noqa: E402
import motore as M  # noqa: E402
import oggi_v6 as O  # noqa: E402
import pubblica_v6 as K  # noqa: E402
import quaterne_v6 as Q  # noqa: E402
import regole as R  # noqa: E402
import tecnica as T  # noqa: E402
import tutti as A6  # noqa: E402


def finto(n=1500, seme=0, inizio="2011-09-02", ore=24):
    """Candele inventate: passeggiata casuale con volumi."""
    g = np.random.default_rng(seme)
    x = np.log(100) + np.r_[0, (g.standard_t(4, (n, 8)) * 0.012 * (ore / 24) ** 0.5).ravel().cumsum()]
    b = np.lib.stride_tricks.sliding_window_view(x, 9)[::8]
    d = pd.DataFrame({"open": b[:, 0], "high": b.max(1), "low": b.min(1), "close": b[:, -1]}, pd.date_range(inizio, periods=n, freq=f"{ore}h", tz="UTC"))
    return np.exp(d).assign(volume=g.lognormal(5, 0.6, n))


def dati(n=2000, K=10, W=30, h=20, seme=1, tardi=True):
    g = np.random.default_rng(seme)
    A = g.normal(size=(n, K)).cumsum(0)
    if tardi:
        A[:700, 3], A[:1300, 5] = np.nan, np.nan
    Y = (g.random((n, W)) < 0.5).astype(np.float32)
    Y[n - h:] = 0
    return A, Y


# ---------------------------------------------------------------- motore
@pytest.mark.parametrize("s", [1, 2, 3, 4])
def test_motore_uguale_al_conto_semplice(s):
    A, Y = dati()
    c = M.prepara(A, Y, 500, 800, 20, 300.0)
    s0 = M.dispersione(c)
    a, b = M.cerca(c, s, 5, 40, s0), M.cerca_semplice(c, s, 5, s0)
    assert a["quante"] == len(b["S"])
    np.testing.assert_allclose(a["zmax"], b["zmax"], atol=2e-5)
    assert np.abs(a["sopra"] - b["sopra"]).max() <= 1
    veri = {tuple(q): (z, p) for q, z, p in zip(b["S"].tolist(), b["z"][:, 0], b["punti"][:, 0])}
    for q, z, p in zip(a["migliori"].tolist(), a["z"], a["punti"]):
        np.testing.assert_allclose((z, p), veri[tuple(q)], atol=2e-3)
    np.testing.assert_allclose(a["z"], np.sort(b["z"][:, 0])[::-1][:len(a["z"])], atol=2e-5)


def test_le_scelte_sono_le_migliori_fino_a_due_blocchi_prima():
    A, Y = dati(tardi=False, K=8)
    c = M.prepara(A, Y, 500, 800, 20, 300.0)
    s0 = M.dispersione(c)
    for s in (1, 2, 3):
        a, b = M.cerca(c, s, 4, 10, s0), M.cerca_semplice(c, s, 4, s0)
        for j, w in itertools.product(range(c.B.shape[1]), range(c.B.shape[2])):
            assert {tuple(sorted(x)) for x in a["scelte"][j, w].tolist() if x[0] >= 0} == b["scelte"][j][w]
    x = M.media_scelte(c, a["scelte"])
    j = c.B.shape[1] - 1
    w = next(w for w in range(c.B.shape[2]) if len(b["scelte"][j][w]) > 1)
    q = np.array([sorted(k) for k in b["scelte"][j][w]])
    np.testing.assert_allclose(x[c.inizio[j]:, w], (M.previsione(c, q, w)[c.inizio[j]:] - c.media[j, w]).mean(1), atol=1e-4)


def test_il_futuro_non_cambia_le_previsioni():
    A, Y = dati()
    h, taglio = 20, 1500
    A2, Y2 = A.copy(), Y.copy()
    A2[taglio:] += np.random.default_rng(9).normal(size=A2[taglio:].shape) * 5
    Y2[taglio - h:] = 1 - Y2[taglio - h:]                                      # gli esiti delle partenze da taglio - h in poi si conoscono dopo il taglio
    x, g = [], {"a": np.arange(4), "b": np.arange(4, 10)}
    for a, y in ((A, Y), (A2, Y2)):
        c = M.prepara(a, y, 500, 800, h, 300.0)
        r = M.cerca(c, 2, 5, 40, 1.0)
        p, m, _ = Z.prevedi(a, y, g, 500, 800, h, h)
        x.append([M.media_scelte(c, r["scelte"])[:taglio - c.primo], m[:taglio - c.primo], *[v[:taglio - c.primo] for v in p.values()]])
    for a, b in zip(*x):
        np.testing.assert_array_equal(a, b)
    assert sum(np.abs(a).max() > 0 for a in x[0]) >= len(x[0]) - 2              # 2 e 4 anni di frequenza: qui la storia non basta


def test_un_segnale_vero_si_trova_e_il_rumore_no():
    g = np.random.default_rng(3)
    n, K, W, h = 3000, 12, 60, 5
    A = np.zeros((n, K))
    for t in range(1, n):
        A[t] = 0.95 * A[t - 1] + g.normal(size=K)
    r = g.normal(size=(n, W))
    r[1:, 0] += 0.25 * np.tanh(A[:-1, 4] / 3)
    c = r.cumsum(0)
    Y = np.zeros((n, W), np.float32)
    Y[:-h] = c[h:] > c[:-h]
    m = M.prepara(A, Y, 500, 800, h, 50.0 * h)
    o = M.cerca(m, 1, 5, 12)
    assert o["migliori"][0, 0] == 4 and o["zmax"][0] > o["zmax"][1:].max()
    p, base, a0 = Z.prevedi(A, Y, {"con": np.arange(6), "senza": np.arange(6, 12)}, 500, 800, h, h)
    s = slice(800 - a0, n - h - a0)
    q = {k: Z.giudizio(Z.punti(x[s], base[s], Y[800:n - h])[None], 0.1)["p"][0] for k, x in p.items()}
    assert q["lineare: con"] < 0.02 and q["simili: con"] < 0.02 and q["lineare: senza"] > 0.05


# ---------------------------------------------------------------- bersagli
def test_mondi_uguali_alle_candele_di_v5():
    d = finto(5211)[["open", "high", "low", "close"]]
    m = B.mondi(d, 6)
    for k in (0, 5):
        f = np.log(B.F.candele(d, B.tagli(d.index), 6, k))
        for c in m:
            np.testing.assert_allclose(m[c][:, k + 1], f[c], atol=1e-10)
    for a, b in itertools.pairwise(B.tagli(d.index)):                          # ogni tratto sale quanto quello vero
        np.testing.assert_allclose(m["close"][b] - m["close"][a], m["close"][b, 0] - m["close"][a, 0], atol=1e-10)


def test_gara_contro_il_conto_lento():
    d = finto(700, 4)
    m = {k: np.log(d[[k]].to_numpy()) for k in ("open", "high", "low", "close")}
    y, q = B.gara_proxy_legacy(m, -0.05, 0.07, 40)
    a, b = np.log(0.95), np.log(1.07)
    for t in range(660):
        r = (float(m["close"][t + 40, 0] - m["close"][t, 0] > (a + b) / 2), 0)
        for k in range(1, 41):
            o, su, giu = m["open"][t + k, 0] - m["close"][t, 0], m["high"][t + k, 0] - m["close"][t, 0] >= b, m["low"][t + k, 0] - m["close"][t, 0] <= a
            if su or giu:
                r = (float(su and (not giu or b - o < o - a)), k)
                break
        assert (y[t, 0], q[t, 0]) == r
    assert not y[660:].any()


# ---------------------------------------------------------------- regole
@pytest.mark.parametrize("s", [1, 2, 3])
def test_regole_contro_il_conto_lento(s):
    g = np.random.default_rng(2)
    n, K, W, taglio = 1000, 12, 20, 620
    C = np.repeat(g.random((n // 5, K)) < 0.5, 5, 0)
    di = (np.arange(K) // 2).astype(np.int32)
    C[:, 1::2] &= ~C[:, ::2]
    Y = np.repeat(g.random((n // 5, W)) < 0.5, 5, 0).astype(np.float32)
    o = R.cerca(C, di, Y, taglio, s, 5.0, 12, 30)
    z, righe = np.zeros(W), []
    for c in itertools.combinations(range(K), s):
        q = C[:, list(c)].all(1)
        a, b = q[:taglio].sum(), q[taglio:].sum()
        if len(set(di[list(c)])) < s or min(a, b) < 12:
            continue
        D1, D2 = Y[:taglio][q[:taglio]].sum(0) - a * Y[:taglio].mean(0), Y[taglio:][q[taglio:]].sum(0) - b * Y[taglio:].mean(0)
        D = D1 + D2
        v = np.abs((D - D.mean()) / max(D.std(), 5))
        z1 = (D1 - D1.mean()) / max(D1.std(), 5)
        z = np.maximum(z, v)
        righe.append((v[0], np.abs(z1), np.sign(z1) * D2, b))
    assert o["quante"] == len(righe)
    np.testing.assert_allclose(o["zmax"], z, atol=1e-5)
    np.testing.assert_allclose(o["z"], sorted((r[0] for r in righe), reverse=True)[:len(o["z"])], atol=1e-5)
    for w in range(W):
        x = sorted(righe, key=lambda r: -r[1][w])[:R.QUANTE]
        assert o["verifica"][w] == pytest.approx(sum(r[2][w] for r in x) / sum(r[3] for r in x), abs=1e-6)


def test_terzi_solo_sul_passato():
    x = np.random.default_rng(0).normal(size=900).cumsum()
    x[:50] = np.nan
    s = R.terzi(pd.DataFrame({"a": x, "b": np.sign(x)}), 100)
    for t in (120, 149, 150, 400, 899):
        q = x[50:t]
        lo, hi = np.quantile(q, (1 / 3, 2 / 3))
        assert s["a"].iloc[t] == (0 if t - 50 < 100 else int(x[t] > hi) - int(x[t] < lo))
    assert (s["b"].to_numpy() == np.nan_to_num(np.sign(x))).all()


def test_dopo_i_segnali():
    E = pd.DataFrame({"su": [1, 0, 0, 0] * 50, "mai": 0, "giu": [0, -1, 0, 0] * 50})
    Y = np.random.default_rng(0).integers(0, 2, (200, 40)).astype(np.float32)
    Y[::4, 0] = 1
    r = R.dopo_i_segnali(E, Y, 1.0).set_index("segnale")
    assert list(r.index) == ["su", "giu"]
    assert r.loc["su", "azzeccate"] == 1 and r.loc["su", "p"] == 1 / 40 and r.loc["su", "volte"] == 50
    assert r.loc["giu", "azzeccate"] == pytest.approx(1 - Y[1::4, 0].mean())


# ---------------------------------------------------------------- analisi tecnica
def test_tecnica_non_guarda_avanti():
    d, q = finto(1100, 5), finto(6600, 6, ore=4)
    q = q * [*(d["close"].iloc[0] / q["close"].iloc[0] for _ in range(4)), 1]
    taglio = 1000
    a, _ = T.tabella(d, q)
    b, _ = T.tabella(d.iloc[:taglio], q[q.index <= d.index[taglio - 1]])
    pd.testing.assert_frame_equal(a.iloc[:taglio], b, check_freq=False, rtol=1e-6, atol=1e-6)
    ea, eb = T.segnali(d, q), T.segnali(d.iloc[:taglio], q[q.index <= d.index[taglio - 1]])
    for k in ea:
        pd.testing.assert_frame_equal(ea[k].iloc[:taglio], eb[k], check_freq=False)
    assert a.iloc[-1].notna().mean() > 0.95


def tracciato(punti, passo=10):
    """Candele che vanno dritte da un punto al successivo."""
    c = np.concatenate([np.linspace(a, b, passo, endpoint=False) for a, b in itertools.pairwise(punti)] + [[punti[-1]]])
    i = pd.date_range("2020-01-01", periods=len(c), freq="D", tz="UTC")
    return pd.DataFrame({"open": np.r_[c[0], c[:-1]], "high": c + 0.2, "low": c - 0.2, "close": c, "volume": 1.0}, i)


def test_figure_e_armonici_su_disegni_perfetti():
    base = [100, 98, 100, 98, 100]                                             # due settimane per far partire l'ATR
    fig = lambda punti, k=1.5: T.figure(d := tracciato(base + punti), T.inversioni(d, k))  # noqa: E731
    assert (fig([120, 110, 120, 95])["doppio"] == -1).any()                    # doppio massimo, rotto in basso
    assert (fig([80, 90, 80, 105])["doppio"] == 1).any()
    assert (fig([120, 110, 130, 110, 120, 90])["testa_spalle"] == -1).any()
    assert (fig([80, 90, 70, 90, 80, 110])["testa_spalle"] == 1).any()
    x, a = 100.0, 140.0                                                        # Gartley rialzista: B 0,618 di XA, C 0,618 di AB, D 0,786 di XA
    b = a - 0.618 * (a - x)
    c = b + 0.618 * (a - b)
    e = a - 0.786 * (a - x)
    d = tracciato([110, 108, 110, 108, 110, x, a, b, c, e, e + 12])
    r = T.armonici(d, T.inversioni(d, 1.5))
    assert (r["a_gartley"] == 1).sum() == 1 and not (r["a_gartley"] == -1).any()


def test_divergenza_ribassista():
    d = tracciato([100, 98, 100, 98, 100, 130, 122, 132, 118])
    S = T.inversioni(d, 1.5)
    r = T.divergenze(d, S)
    assert (r["d_rsi"] == -1).any() and not (r["d_rsi"] == 1).any()


# ---------------------------------------------------------------- dati esterni
def test_un_valore_non_esiste_prima_di_essere_uscito(monkeypatch):
    t = pd.date_range("2020-01-01", periods=10, freq="D", tz="UTC")
    f = pd.DataFrame({"date": ["2020-01-01", "2020-01-02", "2020-01-03"], "available_at": pd.to_datetime(["2020-01-04 12:00", "2020-01-05 00:00", "2020-01-08 13:30"], utc=True), "value": [1.0, 2.0, 3.0]})
    monkeypatch.setattr(U, "_file", lambda _: f)
    x = U.nota("x", "value", t)
    assert x.isna().sum() == 4 and x.iloc[4] == 2 and x.iloc[7] == 2 and x.iloc[8] == 3


def test_macro_con_le_cifre_di_allora(monkeypatch):
    mesi = pd.date_range("2018-01-01", periods=24, freq="MS")
    v = pd.DataFrame({"date": mesi.strftime("%Y-%m-%d"), "available_at": pd.to_datetime(mesi + pd.Timedelta(days=45), utc=True), "value": 100 * 1.01 ** np.arange(24)})
    rivista = v.iloc[[-1]].assign(available_at=v["available_at"].iloc[-1] + pd.Timedelta(days=30), value=200.0)
    monkeypatch.setattr(U, "_file", lambda _: pd.concat([v, rivista], ignore_index=True))
    t = pd.DatetimeIndex([v["available_at"].iloc[-1], rivista["available_at"].iloc[0]])
    r = U.macro("X", "crescita", t)
    assert r["x_anno"].iloc[0] == pytest.approx(12 * np.log(1.01)) and r["x_anno"].iloc[1] == pytest.approx(np.log(200 / (100 * 1.01**11)))


def test_trasformazioni():
    x = pd.Series(np.exp(np.arange(500) * 0.001), pd.date_range("2020-01-01", periods=500, tz="UTC"))
    assert U.trasforma("a", x, U.P)["a_28"].iloc[-1] == pytest.approx(0.028)
    assert set(U.trasforma("a", x, U.R)) == {"a", "a_28", "a_91", "a_anno"}
    assert U.residuo(np.log(x), pd.Series(np.arange(500.0), x.index), 100).abs().max() < 1e-9


# ---------------------------------------------------------------- giudizio
def test_corretto_conta_il_mercato_vero():
    m = np.r_[5.0, np.arange(1, 100) / 25]
    assert Z.corretto(np.array([5.0]), m)[0] == pytest.approx(1 / 100)
    assert Z.corretto(np.array([0.0]), m)[0] == 1


def test_episodi_lontani_tra_loro():
    D = np.abs(np.arange(200)[None, :] - 77.2).astype(float) + 1
    k = Z.episodi(D)[0]
    assert k[0] == 77 and (np.diff(np.sort(k[k >= 0])) >= Z.LONTANI // Z.OGNI).all()


def test_una_cella_intera_e_la_promozione():
    d = finto(5211, 8)
    g = np.random.default_rng(8)
    X = pd.DataFrame({f"i{k}": g.normal(size=len(d)).cumsum() for k in range(8)}, d.index)
    S = pd.DataFrame({"indicatore": list(X), "famiglia": "oscillatori", "file": "", "di_allora": [k != 2 for k in range(8)], "blocco": ["analisi tecnica", "economia e liquidità"] * 4})
    m = B.mondi(d, 29)
    E = {"incroci": T.incroci(d)}
    r = V.cella(("direzione", 7, "dal 2017"), d, X, S, E, m, None, R.terzi(X))
    u = r["riassunto"].set_index("quante_insieme")
    assert [u["combinazioni"][s] for s in (1, 2, 3)] == [comb(u["indicatori"][s], s) for s in (1, 2, 3)] and u["indicatori"][1] == 9
    k = r["combinazioni"].iloc[0]
    p = r["previsioni scelte"]["le 25 migliori, media di tutti i gruppi"]
    assert len(p) == k["giorni"] == len(r["y"]) == len(d) - 7 - B.riga(d.index, "2017-01-01")
    o = V.giudica([r])
    assert all(0 < v["p_corretto"].min() <= 1 for n, v in o.items() if n != "riassunto")
    assert not any(v["promosso"].any() for n, v in o.items() if n != "riassunto")      # con 30 mercati p non può scendere sotto l'1%
    r["massimi"]["insieme"] = np.r_[9.0, np.zeros(299)]
    t = r["insieme"].set_index("modello")
    assert not t["di_allora"]["lineare: analisi tecnica"] and t["di_allora"]["lineare: economia e liquidità"] and t["di_allora"]["media: solo dati di allora"] and not t["di_allora"]["media: tutto"]
    colonne = ["z", "tolto", "tolto_2017-20", "tolto_2021-22", "tolto_2023-25"]
    t.loc["lineare: economia e liquidità", colonne] = 9.0, 0.1, 0.1, 0.1, 0.1
    t.loc["media: solo dati di allora", colonne] = 9.0, 0.1, 0.1, -0.1, 0.1
    t.loc["media: tutto", colonne] = 9.0, 0.1, 0.1, 0.1, 0.1
    r["insieme"] = t.reset_index()
    u = V.giudica([r])["insieme"]
    assert u.loc[u["promosso"], "modello"].tolist() == ["lineare: economia e liquidità"]


# ---------------------------------------------------------------- letture dopo la ricerca
def test_guadagni_e_soldi():
    d = finto(400, 5)
    m = {k: np.log(d[[k]].to_numpy()) for k in ("open", "high", "low", "close")}
    a, b = -0.05, 0.08
    g, (y, quando) = L.guadagni(m, a, b, 30), B.gara_proxy_legacy(m, a, b, 30)
    for i in range(0, 370, 7):
        atteso = d["close"].iloc[i + 30] / d["close"].iloc[i] - 1 if quando[i, 0] == 0 else b if y[i, 0] else a
        np.testing.assert_allclose(g[i, 0], atteso, atol=1e-9)
    x = np.full((370, 3), 0.1, np.float32)
    x[:100] = -0.1
    r = L.soldi(x, np.tile(y[:370], 3), np.tile(g[:370], 3), d.index[:370], {})
    np.testing.assert_allclose([r["ottimista"], r["medio_se_ottimista"], r["medio_se_no"], r["sopra_prima_se_no"], r["p"]], [270, g[100:370, 0].mean(), g[:100, 0].mean(), y[:100, 0].mean(), 1], rtol=1e-5)


def test_con_tendenza_contro_una_simulazione():
    g = np.random.default_rng(3)
    x = (0.004 + g.normal(size=(4000, 1500)).astype(np.float32) * 0.02).cumsum(1)
    a, b = np.log1p(-0.15), np.log1p(0.25)
    su, giu = (x >= b).argmax(1) + 9999 * ~(x >= b).any(1), (x <= a).argmax(1) + 9999 * ~(x <= a).any(1)
    p = L.con_tendenza(np.array([0.004, 0.0]), 0.02**2, -0.15, 0.25)
    np.testing.assert_allclose(p[0], (su < giu).mean(), atol=0.03)
    np.testing.assert_allclose(p[1], -a / (b - a))


def test_voti_contro_il_conto_lento():
    d, g = finto(5200, 6), np.random.default_rng(0)
    X = pd.DataFrame({"a": g.normal(size=5200).cumsum(), "segnale": g.integers(-1, 2, 5200).astype(float), "spento": g.integers(-1, 2, 5200).astype(float)}, d.index)
    S = pd.DataFrame({"indicatore": list(X), "blocco": "analisi tecnica", "famiglia": "tendenza"})
    x = pd.Series({"a": 1e6, "segnale": -1.0, "spento": 0.0})
    r = O.voti(("direzione", 30, "dal 2017"), d, X, S, x, B.mondi(d, 9)).set_index("indicatore")
    assert list(r.index) == ["a", "segnale"] and r.loc["a", "terzo"] == "alto"
    i0, n = B.riga(d.index, "2017-01-01"), len(d) - 30
    y, t = B.direzione({"close": np.log(d[["close"]].to_numpy())}, 30)[i0:n, 0], R.terzi(X)
    for k, v in (("a", 1), ("segnale", -1)):
        q = t[k].to_numpy()[i0:n] == v
        np.testing.assert_allclose(r.loc[k, ["giorni", "successo", "solito"]].astype(float), [q.sum(), y[q].mean(), y.mean()], atol=1e-6)


def test_giorni_simili_lontani_tra_loro():
    d, g = finto(3000, 7), np.random.default_rng(1)
    X = pd.DataFrame(g.normal(size=(3000, 4)).cumsum(0), d.index, list("abcd"))
    S = pd.DataFrame({"indicatore": list(X), "blocco": ["analisi tecnica", "analisi tecnica", "sentiment e attenzione", "controllo"]})
    r, c = O.simili(d, X, S, X.iloc[1500])                                     # «oggi» identico a un giorno passato
    assert r["giorno"][0] == (d.index[1500] - pd.Timedelta(days=1)).date() and r["distanza"][0] < 1e-6 and r["distanza"].is_monotonic_increasing
    assert np.diff(sorted(pd.to_datetime(r["giorno"]))).min() >= pd.Timedelta(days=30)
    np.testing.assert_allclose(c.iloc[30, 0], d["close"].iloc[1530] / d["close"].iloc[1500] - 1)


def test_ogni_mercato_con_i_suoi_indicatori():
    """La regressione su tutti i mercati insieme è quella di insieme.prevedi, un mercato alla volta."""
    g = np.random.default_rng(4)
    X, Y = g.normal(size=(1500, 3, 4)).astype(np.float32), g.integers(0, 2, (1500, 4)).astype(np.float32)
    X[:300, 1], X[:500, 2] = np.nan, np.nan
    gruppi = {"uno": np.array([0]), "due": np.array([1, 2])}
    P, a0 = G.lineare(X, Y, gruppi, 700, 900, 30, 30, 50)
    for w in range(4):
        atteso, _, b0 = Z.prevedi(X[:, :, w].astype(float), Y[:, [w]], gruppi, 700, 900, 30, 30, 50)
        assert a0 == b0
        for k in gruppi:
            np.testing.assert_allclose(P[k][:, w], atteso[f"lineare: {k}"][:, 0], atol=2e-5)
    x = P["due"]
    r, z = G.giudica(x[:700], Y[a0:a0 + 700] - 0.5, pd.date_range("2016-06-01", periods=700, tz="UTC"))
    e = Y[a0:a0 + 700, 0] - 0.5
    np.testing.assert_allclose(r["tolto"], (e**2 - (e - x[:700, 0]) ** 2).mean(), atol=1e-6)
    assert len(z) == 4 and {"tolto_2014-16", "tolto_2017-20"} <= set(r)


def test_indicatori_ricalcolati_come_nella_ricerca(monkeypatch):
    d = finto(2000, 8)
    monkeypatch.setattr(G, "spiega", lambda t: {"power_law": np.log((t - pd.Timestamp("2009-01-03", tz="UTC")).days.to_numpy(float))})
    X = G.indicatori({k: np.log(d[[k]].to_numpy()) for k in ("open", "high", "low", "close")}, d.index)
    pl = U.residuo(np.log(d["close"]), pd.Series(np.log((d.index - pd.Timestamp("2009-01-03", tz="UTC")).days.to_numpy(float)), d.index))
    zone = G.A.I.Q.zone(d)
    for k, atteso in (("power_law", pl), ("rainbow", pl / pl.expanding(365).std()), ("dd", zone["dd"]), ("g_ath", zone["g_ath"])):
        np.testing.assert_allclose(X[k][:, 0], atteso, atol=1e-8)


def test_fasce_contro_il_conto_lento():
    d = finto(5200, 9)
    m, t, n = B.mondi(d, 1), d.index, len(d)
    pl = pd.Series(np.random.default_rng(2).uniform(-1.2, 0.8, n), t)
    lento = np.full((n, 3, 4, 1), np.nan, np.float32)
    for a, h in enumerate(B.TOCCO):
        for b, v in enumerate(B.LIVELLI):
            for i in range(1900, n - h):
                lento[i, a, b] = d["low"].iloc[i + 1:i + h + 1].min() <= d["close"].iloc[i] * (1 + v) if v < 0 else d["high"].iloc[i + 1:i + h + 1].max() >= d["close"].iloc[i] * (1 + v)
    r = G.fasce({"d": d, "m": m, "X": pd.DataFrame({"power_law": pl}), "errori": lento - 0.3}).set_index(["bersaglio", "fascia"])
    q = np.asarray((pl > -0.6) & (pl <= -0.3) & (t >= pd.Timestamp("2017-01-01", tz="UTC"))) & (np.arange(n) < n - 30)
    np.testing.assert_allclose(r.loc[("-20% entro 30 giorni", "(-0.6, -0.3]"), ["giorni", "successo", "detto"]].astype(float), [q.sum(), lento[q, 1, 2, 0].mean(), 0.3], atol=1e-5)
    q = np.asarray((pl > 0.4) & (t >= pd.Timestamp("2013-01-01", tz="UTC"))) & (np.arange(n) < n - B.TEMPO)
    y = B.gara_proxy_legacy({k: v[:, :1] for k, v in m.items()}, *B.GARE["45k o 60k"])[0][:, 0]
    np.testing.assert_allclose(r.loc[("45k o 60k", "(0.4, ]"), ["giorni", "successo"]].astype(float), [q.sum(), y[q].mean()], atol=1e-5)


def test_gare_di_oggi():
    basi = pd.DataFrame([{"bersaglio": g, "metodo": k, "p": p} for g in B.GARE for k, p in (("solo distanze, nessuna tendenza", 0.4), ("tendenza di 4 anni e volatilità di 90 giorni", 0.5))])
    s = pd.DataFrame([{"bersaglio": g, "si_parte_da": k, "insieme": i, "spostamento": x} for g in B.GARE for k, x in (("solo distanze", 0.1), ("tendenza di 4 anni", 0.04)) for i in (G.CORREZIONE, "altro")])
    r = G.gare_oggi(s, basi).set_index(["bersaglio", "metodo"])["p"]
    np.testing.assert_allclose(r["40k o 60k"].to_numpy(), [0.4, 0.5, 0.5, 0.54, 0.485])


def test_alberi_con_meno_mercati_di_quelli_preparati(tmp_path, monkeypatch):
    d, g = finto(5200, 10), np.random.default_rng(3)
    X = pd.DataFrame(g.normal(size=(5200, 6)), d.index, [f"x{i}" for i in range(6)])
    S = pd.DataFrame({"indicatore": list(X), "famiglia": "tendenza", "file": "", "di_allora": True, "blocco": "analisi tecnica"})
    pd.to_pickle({"d": d, "X": X, "S": S, "m": B.mondi(d, 5)}, tmp_path / "preparato.pkl")
    monkeypatch.setattr(V, "PRINCIPALI", [("direzione", 30, "dal 2021")])
    V.alberi(tmp_path, mondi=2, processi=1)
    r = pd.read_csv(tmp_path / "alberi.csv")
    assert r["mercati"][0] == 2 and r["p"][0] in (0.5, 1.0) and abs(r["tolto"][0]) < 0.1


def test_quaterne_con_il_primo_indicatore():
    """Le stesse z della ricerca completa, solo per le combinazioni che contengono il primo; il motore vero resta com'era."""
    d, g = finto(5211, 11), np.random.default_rng(11)
    X = pd.DataFrame({f"i{k}": g.normal(size=len(d)) for k in range(7)}, d.index)
    X[Q.PRIMO] = X["i0"] + 1.5 * g.normal(size=len(d))                         # somiglia a i0 per 0,55: nella ricerca restava fuori dalle quaterne
    S = pd.DataFrame({"indicatore": list(X), "famiglia": "oscillatori", "file": "", "di_allora": True, "blocco": "analisi tecnica"})
    assert Q.PRIMO in A6.scelti(X, S, "dal 2017", 0.70) and Q.PRIMO not in A6.scelti(X, S, "dal 2017", 0.40)
    m, sorgente = B.mondi(d, 9), M.SORGENTE
    s, r, z = Q.cella(("direzione", 30, "dal 2017"), {"d": d, "X": X, "S": S, "m": m, "errori": None}, elenco=2000)
    assert M.SORGENTE == sorgente and s["combinazioni"] == comb(s["indicatori"] - 1, 3) == 56 and s["indicatori"] == 9 and len(z) == 10
    assert r["combinazione"].str.startswith(Q.PRIMO).all() and abs(r["z"][0] - z[0]) < 1e-4 and r["z"].is_monotonic_decreasing
    A = np.c_[X[[Q.PRIMO, *(f"i{k}" for k in range(6))]].to_numpy()]
    Y, h, peso, prima = V.bersaglio(m, None, "direzione", 30)
    c = M.prepara(A, Y, 1000, 2000, h, 50.0, prima)
    s0 = M.dispersione(c)
    tutto, col = M.cerca_semplice(c, 4, 25, s0), Q.cerca_col_primo(c, elenco=2000, s0=s0)
    k = tutto["S"][:, 0] == 0
    np.testing.assert_allclose(col["zmax"], tutto["z"][k].max(0), atol=2e-3)
    assert col["quante"] == k.sum() == 20 == len(col["z"]) and {tuple(x) for x in col["migliori"]} == {tuple(x) for x in tutto["S"][k]}


def test_pubblica_alleggerisce_e_non_sovrascrive(tmp_path):
    C, R0, D = tmp_path / "c", tmp_path / "r", tmp_path / "fuori"
    C.mkdir()
    R0.mkdir()
    u = pd.DataFrame([{"bersaglio": b, "arena": a, "quante_insieme": q, "combinazione": n, "blocchi": "analisi tecnica", "di_allora": True, "z": z, "p_corretto": 0.5} for b, a in (("45k o 55k", "dal 2014"), ("30 giorni", "dal 2017")) for q, n, z in ((1, "x", 1.0), (1, "y", 2.0), (2, "x + y", 3.0))])
    u.to_csv(C / "combinazioni.csv", index=False)
    for k in K.INTERI:
        if k != "taratura":
            pd.DataFrame({"a": [1]}).to_csv(C / f"{k}.csv", index=False)
    for k in K.OGGI:
        pd.DataFrame({"a": [1]}).to_csv(R0 / f"{k}_2026-12-24.csv", index=False)
    pd.DataFrame({"bersaglio": ["45k o 55k", "40k o 55k", "30 giorni"], "arena": ["dal 2014", "dal 2014", "dal 2014"]}).to_csv(R0 / "voti_2026-12-24.csv", index=False)
    (C / "meta.json").write_text("{}")
    assert K.main(C, R0, "2026-12-24", D) == ["taratura"] and not (D / "taratura.csv").exists()
    s = pd.read_csv(D / "singoli.csv")
    assert s["indicatore"].tolist() == ["y", "x"] and s["z_medio"].tolist() == [2, 1] and s["45k o 55k, dal 2014"].tolist() == [2, 1]
    assert len(pd.read_csv(D / "combinazioni.csv")) == 2 and pd.read_csv(D / "voti_2026-12-24.csv")["bersaglio"].tolist() == ["45k o 55k"]
    pd.DataFrame({"a": [3]}).to_csv(C / "taratura.csv", index=False)            # arriva dopo: si aggiunge
    assert K.main(C, R0, "2026-12-24", D) == [] and pd.read_csv(D / "taratura.csv")["a"].tolist() == [3]
    pd.DataFrame({"a": [4]}).to_csv(C / "taratura.csv", index=False)
    with pytest.raises(FileExistsError):                                       # diversa da quella pubblicata: si ferma
        K.main(C, R0, "2026-12-24", D)
    assert pd.read_csv(D / "taratura.csv")["a"].tolist() == [3]


def test_media_dei_quattro_su_tutti_i_mercati(monkeypatch):
    """La versione su tutti i mercati dà sul vero lo stesso errore di metodi(); i conti dei giorni indovinati tornano con quelli fatti a mano."""
    d = finto(4200, 12)
    t, m = d.index, B.mondi(d, 6)
    monkeypatch.setattr(G, "spiega", lambda t: {k: np.log((t - pd.Timestamp("2009-01-03", tz="UTC")).days.to_numpy(float)) + (i > 0) * np.sin(np.arange(len(t)) / (50 * i + 40)) for i, k in enumerate(("power_law", *G.MODELLI))})
    X = {k: v[:, 0] for k, v in G.indicatori(m, t).items()}
    dati_ = {"d": d, "m": m, "X": pd.DataFrame(X, t)}
    monkeypatch.setattr(B, "ARENE", {k: B.ARENE[k] for k in ("dal 2014", "dal 2017")})
    monkeypatch.setattr(B, "GARE", {k: B.GARE[k] for k in ("45k o 55k", "40k o 60k")})
    r = G.quattro(dati_).set_index(["bersaglio", "arena"])
    e, _ = G.metodi(dati_)
    e = e[e["metodo"] == "media dei quattro"].set_index("bersaglio")
    for g, a in r.index:
        assert abs(0.25 - r.loc[(g, a), "tolto_a_una_moneta"] - e.loc[g, f"errore {a}"]) < 1e-6
    x = np.stack([G.indicatori(m, t)[k] for k in ("power_law", "rainbow")], 1).astype(np.float32)
    P, y, s = G.media_dei_quattro(m, t, x, "45k o 55k")
    q = r.loc[("45k o 55k", "dal 2014")]
    assert abs(q["giusti"] - ((P[:, 0] > 0.5) == (y[:, 0] > 0.5)).mean()) < 1e-9 and len(P) == q["giorni"] == len(d) - B.TEMPO - B.riga(t, "2014-01-01")
    v = G.vicino(dati_, pd.Series({"45k o 55k": 0.5})).set_index("periodo")
    k = np.abs(P[:, 0] - 0.5) <= 0.02
    assert v.loc["tutti", "giorni"] == k.sum() == v.drop("tutti")["giorni"].sum()
    if k.any():
        assert abs(v.loc["tutti", "successo"] - y[k, 0].mean()) < 1e-9
    else:
        assert np.isnan(v.loc["tutti", "successo"])


def test_celle_buone_per_fortuna(tmp_path):
    g = np.random.default_rng(1)
    comune = g.normal(size=100)
    for i in range(4):
        z = {f"combinazioni {s}": (comune if s < 3 else g.normal(size=100)).copy() for s in (1, 2, 3)}
        z["combinazioni 1"][0] = 9.0                                           # il vero vince ovunque
        z["combinazioni 2"][0] = -9.0
        pd.to_pickle({"massimi": z}, tmp_path / f"cella_{i:02d}.pkl")
    r = G.celle(tmp_path).set_index("quante_insieme")
    assert r.loc[1, "sotto_5"] == 4 and r.loc[2, "sotto_5"] == 0 and r.loc[2, "p"] == 1
    assert abs(r.loc[1, "p"] - 0.04) < 1e-9 and abs(r.loc[2, "sotto_5_per_caso"] - 4 * 4 / 99) < 1e-9      # celle uguali: i 4 mercati migliori le vincono tutte


def test_con_i_dati(monkeypatch):
    """Con un indicatore che conosce il futuro la correzione lo trova e aiuta; senza aggiunte resta la media dei quattro; oggi cambia solo con i valori di oggi."""
    d, g = finto(4200, 21), np.random.default_rng(21)
    t, m = d.index, B.mondi(d, 5)
    monkeypatch.setattr(G, "spiega", lambda t: {k: np.log((t - pd.Timestamp("2009-01-03", tz="UTC")).days.to_numpy(float)) + (i > 0) * np.sin(np.arange(len(t)) / (50 * i + 40)) for i, k in enumerate(("power_law", *G.MODELLI))})
    monkeypatch.setattr(B, "ARENE", {"dal 2014": B.ARENE["dal 2014"]})
    monkeypatch.setattr(B, "GARE", {"45k o 55k": B.GARE["45k o 55k"]})
    y = B.gara_proxy_legacy(m, *B.GARE["45k o 55k"])[0][:, 0]
    X = pd.DataFrame({f"i{k}": g.normal(size=len(d)) for k in range(6)}, t).assign(spia=y + 0.7 * g.normal(size=len(d)))
    S = pd.DataFrame({"indicatore": list(X), "famiglia": "oscillatori", "file": "", "di_allora": True, "blocco": "analisi tecnica"})
    D = {"d": d, "m": m, "X": X, "S": S}
    oggi, quando, detto = pd.Series({**dict.fromkeys(X, 0.0), "spia": 3.0}).drop("i5"), t[-1] + pd.Timedelta(days=30), pd.Series({"45k o 55k": 0.5})
    r = G.con_i_dati(D, oggi, quando, detto, quanti=(1, 3)).set_index("aggiunta")
    q = G.quattro(D).iloc[0]
    assert abs(r.loc["niente", "giusti"] - q["giusti"]) < 1e-9 and abs(0.25 - r.loc["niente", "errore"] - q["tolto_a_una_moneta"]) < 1e-6 and r.loc["niente", "p_tolto"] == 1 and r.loc["niente", "oggi"] == 0.5
    assert r.loc["col senno di poi: spia", "tolto_alla_media"] > 0.05 and r.loc["fino a quel giorno: 1", "tolto_alla_media"] > 0.03 and r.loc["fino a quel giorno: 1", "p_tolto"] == 1 / 6
    assert r.loc["col senno di poi: spia", "oggi"] > 0.6 and np.isnan(r.loc["i due conti senza Power Law", "oggi"])
    s = G.con_i_dati(D, oggi.replace(3.0, -2.0), quando, detto, quanti=(1, 3)).set_index("aggiunta")
    assert s.loc["col senno di poi: spia", "oggi"] < 0.4
    k = [c for c in r if c not in ("bersaglio", "arena", "oggi")]
    np.testing.assert_allclose(r[k], s[k])


def test_senno_di_poi():
    t = pd.date_range("2012-01-01", "2025-12-07", tz="UTC")
    u = pd.DataFrame({"tipo": "gara", "bersaglio": "45k o 55k", "arena": "dal 2014", "combinazione": ["curva5_30_91", "prima", "sempre"], "tolto_2014-16": [0.0, 0.03, 0.02], "tolto_2017-20": [0.0, -0.01, 0.02], "tolto_2021-22": [0.05, -0.01, 0.02], "tolto_2023-25": [0.08, -0.01, np.nan]})
    r = G.senno(pd.concat([u, u.assign(arena="dal 2017")]), t, "curva5_30_91").set_index("scelta_a_fine")
    assert list(r.index) == ["2016", "2020", "2022"] and r["posto"].tolist() == [3, 3, 2] and r["posto_dopo"].tolist() == [1, 1, 1]
    assert abs(r.loc["2016", "dopo_i_primi_1"] + 0.01) < 1e-9 and r.loc["2016", "prima_e_dopo"] < 0
    a, b = (t >= "2021-01-01") & (t < "2023-01-01"), (t >= "2023-01-01") & (t < t[len(t) - B.TEMPO])
    assert abs(r.loc["2020", "dopo_i_primi_1"] - 0.02 * a.sum() / (a.sum() + b.sum())) < 1e-9


def test_falsi_allarmi():
    d = finto(5211, 5)
    g, r = B.tagli(d.index), np.log(d["close"]).diff().to_numpy()[1:]
    pd.testing.assert_frame_equal(G.inventato(d, 2, B.F.BLOCCO), V.finto(d, 2, B.F.SEME + 1))
    dove = pd.Series(np.arange(len(d)), d["volume"].to_numpy())                # il volume, tutto diverso, dice da quale giorno viene ogni riga
    for media, di_fila in ((B.F.BLOCCO, 1 - 1 / B.F.BLOCCO), (1, 0)):
        a = G.inventato(d, 2, media)
        s, k = np.log(a["close"]).diff().to_numpy()[1:], dove[a["volume"].to_numpy()].to_numpy()[1:]
        for x, y in itertools.pairwise(g):
            assert abs(s[x:y].sum() - r[x:y].sum()) < 1e-9 and k[x:y].min() > x and k[x:y].max() <= y      # stessa salita, giorni dello stesso tratto
            assert abs((np.diff(k[x:y]) == 1).mean() - di_fila) < 0.03
    t = G.falsi_allarmi(d, 4, 19, 2)
    assert t["prove"].tolist() == [4, 8] * 4 and t["giorni_per_pezzo"].tolist() == [B.F.BLOCCO] * 4 + [1] * 4
    p = []                                                                     # una riga rifatta a mano
    for k in range(4):
        E, esiti = G._inventati((d, k, 1, 19))
        Y, h, peso = esiti[1]
        u = R.dopo_i_segnali(E.iloc[B.riga(d.index, "2017-01-01"):len(d) - h], Y[B.riga(d.index, "2017-01-01"):len(d) - h], peso)
        z = u.attrs["massimi"]
        assert abs(u["z"].abs().max() - z[0]) < 1e-9
        p.append((z >= z[0] - 1e-9).mean())
    v = t[(t["giorni_per_pezzo"] == 1) & (t["bersaglio"] == "30 giorni") & (t["segnali"] == "propri")].iloc[0]
    assert abs(v["p_medio"] - np.mean(p)) < 1e-12 and v["sotto_5"] == np.mean(np.array(p) <= 0.05)
