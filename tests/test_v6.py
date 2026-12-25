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
import bersagli as B  # noqa: E402
import esegui_v6 as V  # noqa: E402
import fuori as U  # noqa: E402
import insieme as Z  # noqa: E402
import motore as M  # noqa: E402
import regole as R  # noqa: E402
import tecnica as T  # noqa: E402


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
    y, q = B.gara(m, -0.05, 0.07, 40)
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
