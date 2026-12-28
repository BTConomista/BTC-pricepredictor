"""Test del Backtest V7. Dati sempre inventati."""

import sys
from math import erfc, sqrt
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("talib")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "v7"))
import comune as C  # noqa: E402
import mercati as M  # noqa: E402
import ore as O  # noqa: E402
import prova_simulatore as Q  # noqa: E402
import secolo as E  # noqa: E402
import simulatore as S  # noqa: E402


def ore_finte(n=24 * 1500, seme=1, inizio="2014-01-01 01:00"):
    g = np.random.default_rng(seme)
    c = 1000 * np.exp(np.cumsum(g.standard_t(5, n) * 0.004))
    o = np.r_[1000, c[:-1]]
    w = np.exp(np.abs(g.normal(0, 0.002, (2, n))))
    v = g.gamma(2, 1, n)
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * w[0], "low": np.minimum(o, c) / w[1], "close": c, "volume": v, "taker_buy_volume": v * g.uniform(0.3, 0.7, n)},
                        pd.date_range(inizio, periods=n, freq="h", tz="UTC").as_unit("ns"))


def test_la_lettura_si_ferma_prima_dei_prezzi_messi_da_parte(tmp_path):
    f = tmp_path / "x_1h.csv"
    f.write_text("open_time,open,high,low,close,volume\n2025-12-07T22:00:00Z,1,1,1,1,1\n2025-12-07T23:00:00Z,2,2,2,2,1\n2025-12-08T00:00:00Z,QUESTA RIGA NON SI LEGGE\n2025-12-07T21:00:00Z,9,9,9,9,9\n")
    d = C.orario("x", tmp_path)
    assert list(d["close"]) == [1, 2] and d.index[-1] == pd.Timestamp("2025-12-08", tz="UTC")
    f.write_text("open_time,open,high,low,close,volume\n2025-12-07T22:00:00Z,1,1,1,1,1\n2025-12-07T21:00:00Z,2,2,2,2,1\n")
    with pytest.raises(ValueError, match="ordine"):
        C.orario("x", tmp_path)


def test_candele_piu_lunghe_solo_se_finite():
    d = ore_finte(24 * 40 + 5)
    g = C.raggruppa(d, "D")
    assert len(g) == 40 and g["high"].iloc[0] == d["high"].iloc[:24].max() and g["close"].iloc[-1] == d["close"].iloc[24 * 40 - 1]
    x = pd.DataFrame({k: 1.0 for k in (*C.OHLC, "volume")}, pd.bdate_range("2025-10-01", "2025-12-05", tz="UTC"))
    assert C.raggruppa(x, "M").index[-1] == pd.Timestamp("2025-11-30", tz="UTC")


def test_correzione_per_il_numero_di_prove():
    g = np.random.default_rng(0)
    R = g.normal(size=(60, 200))
    minimi = [C.cambi_di_segno(g.normal(size=(60, 200)), 499, k)[2].min() for k in range(30)]
    assert np.mean(np.array(minimi) < 0.2) < 0.45
    R[:, 7] += 1.0
    t, p, pc = C.cambi_di_segno(R, 999)
    assert pc.argmin() == 7 and pc[7] < 0.01 and t[7] > 5 and np.all(pc >= p - 1e-12)


def test_i_segnali_orari_non_guardano_avanti():
    d = ore_finte(9000)
    k = 7500
    tutto, prima = O.segnali(d, 3000, 2), O.segnali(d.iloc[:k], 3000, 2)
    pd.testing.assert_frame_equal(tutto.loc[prima.index], prima)
    a, b = O.continui(d, d), O.continui(d.iloc[:k], d.iloc[:k])
    pd.testing.assert_frame_equal(a.iloc[:k], b)
    pd.testing.assert_frame_equal(O.orologio(d).iloc[:k], O.orologio(d.iloc[:k]))


def test_un_segnale_orario_vero_si_trova_e_uno_a_caso_no():
    d = ore_finte(24 * 1400, inizio="2015-01-01 01:00")
    g = np.random.default_rng(3)
    P = pd.DataFrame(g.choice([-1.0, 0.0, 1.0], (len(d), 20), p=[0.1, 0.8, 0.1]), d.index, [f"s{k}" for k in range(20)])
    P["vero"] = np.sign(np.nan_to_num(C.dopo(d["close"].to_numpy(), 4))) * (g.random(len(d)) < 0.05)
    x = O.prove(d, P)
    assert x.iloc[0]["segnale"] == "vero" and x.iloc[0]["p_corretto"] < 0.01
    assert x.loc[x["segnale"] != "vero", "p_corretto"].min() > 0.05


def test_analisi_tecnica_su_altri_mercati(monkeypatch):
    def finto(nome):
        g = np.random.default_rng(sum(map(ord, nome)))
        c = 100 * np.exp(np.cumsum(g.standard_t(4, 3500) * 0.01))
        o = np.r_[100, c[:-1]]
        return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.004, "low": np.minimum(o, c) * 0.996, "close": c, "volume": g.gamma(2, 1, 3500)}, pd.bdate_range("2010-01-04", periods=3500, tz="UTC"))
    monkeypatch.setattr(M, "candele", finto)
    x, s = M.analisi_tecnica(["BTC", "ETH-USD", "A", "B", "C"], 1 if sys.platform == "win32" else 2)
    assert set(x["gruppo"]) == set(M.GRUPPI) and set(x["candele"]) == set(M.TEMPI)
    assert not x["regge"].any() and x["azzeccate"][x["casi"] > 500].between(0.4, 0.6).all() and s["correlazione"].abs().max() < 1


def test_rapporti_di_fibonacci():
    r, e = M.rapporti(np.array([100.0, 200, 138.2, 238.2, 50]))
    assert np.allclose(r, [0.618, 100 / 61.8, 1.882]) and np.allclose(e, [1.0])
    g = np.random.default_rng(2)
    x = np.r_[g.uniform(0.2, 1, 5000), g.normal(0.618, 0.004, 150)]
    f, z = M.eccesso(x, np.array([0.618, 0.45]))
    assert f[0] > 1.8 and z[0] > 5 and abs(z[1]) < 3
    p = np.exp(g.uniform(np.log(10000), np.log(99000), 4000))
    t = M.tondi({1.5: np.column_stack([np.r_[p, np.full(200, 50010.0)], np.ones(4200)])})
    assert t.loc[t["inversioni"] == "massimi", "p"].iloc[0] < 0.001


def test_ciclo_della_borsa():
    assert [E.elezione(a).date().isoformat() for a in (1926, 2018, 2022, 2026)] == ["1926-11-02", "2018-11-06", "2022-11-08", "2026-11-03"]
    t = pd.bdate_range("1926-07-01", "2025-12-05")
    r = pd.Series(np.random.default_rng(4).normal(0.0003, 0.01, len(t)), t)
    assert E.somma(r, t[100], 10) == pytest.approx(r[(t > t[100]) & (t <= t[100] + pd.Timedelta(days=10))].sum())
    assert np.isnan(E.somma(r, pd.Timestamp("2025-06-01"), 365)) and np.isnan(E.somma(r, pd.Timestamp("1926-11-02"), -365))
    q = np.zeros(len(t), bool)
    for a in range(1926, 2026, 4):
        q |= (t > E.elezione(a)) & (t <= E.elezione(a) + pd.Timedelta(days=365))
    x, fasi, _ = E.prova(r + q * 0.0008)
    assert x["p"].iloc[0] < 0.001 and fasi.loc[fasi["vantaggio"].idxmax(), "giorni_di_spostamento"] == 0 and x["cicli"].iloc[0] == 25


# ---------------------------------------------------------------- simulatore
@pytest.fixture(scope="module")
def giorni():
    o = ore_finte(24 * 2600, 5, "2011-09-01 01:00")
    return o, C.raggruppa(o, "D")[C.OHLC]


def test_lo_stato_usa_solo_il_passato(giorni):
    o, d = giorni
    for quale in S.MISURE:
        a, b = S.Stato(d, quale, o), S.Stato(d.iloc[:2001], quale, o.loc[:d.index[2000]])
        p, q = a.passato(2000), b.passato(2000)
        assert all(np.allclose(p[k], q[k]) for k in p)
        x, y = a.spinte(2000, 90, p["g"]), b.spinte(2000, 90, q["g"])
        assert all(np.allclose(x[k], y[k]) for k in S.SPINTE)
        assert np.allclose(x["media"], (x["storica"] + x["ciclo"] + x["power law"]) / 3)


def test_contro_le_formule_esatte():
    """Moto casuale con volatilità costante: il tocco vale erfc(k / radice di 2h), la gara a / (a + b)."""
    g, passi = np.random.default_rng(8), 400
    w = np.cumsum(g.normal(0, 1 / sqrt(passi), (6000, passi)), 1)
    Z = np.column_stack([np.maximum(w.max(1), 0), np.minimum(w.min(1), 0), w[:, -1]])
    s = 0.02
    p = {"h": s * s, "L": s * s, "a": 0.1, "f": 0.9, "Z": Z - Z[:, 2].mean(), "m": np.ones(len(Z))}
    x = S.con_spinta(S.percorsi(p, 90, 30000, g), np.zeros(90))
    P = S.tocchi(x[1], x[2], (-0.10, 0.10), (7, 30, 90))
    for j, h in enumerate((7, 30, 90)):
        for k, soglia in enumerate((-np.log(0.9), np.log(1.1))):
            assert P[j, k] == pytest.approx(erfc(soglia / (s * sqrt(2 * h))), abs=0.025)
    v = S.gara(x[1], x[2], x[3], -0.08, 0.13)
    a, b = -np.log(0.92), np.log(1.13)
    assert v.sum() == pytest.approx(1) and v[0] / v[:2].sum() == pytest.approx(a / (a + b), abs=0.03)
    su = S.con_spinta(S.percorsi(p, 90, 30000, g), np.full(90, 2.0))
    assert (su[0][-1] > 0).mean() == pytest.approx(0.5 * erfc(-2 * s * sqrt(90) / sqrt(2)), abs=0.02)


def test_esiti_delle_gare(giorni):
    o, d = giorni
    i = 1000
    c, t = d["close"].iloc[i], d.index[i]
    x = o.copy()
    q = (x.index > t) & (x.index <= t + pd.Timedelta(days=90))
    x.loc[q, ["open", "high", "low", "close"]] = c
    assert (Q.esiti_gare(d, x, np.array([i])) == 2).all()
    x.loc[t + pd.Timedelta(hours=30), "high"] = c * 1.30
    assert (Q.esiti_gare(d, x, np.array([i])) == 0).all()
    x.loc[t + pd.Timedelta(hours=30), "low"] = c * 0.70
    assert (Q.esiti_gare(d, x, np.array([i])) == 3).all()
    x.loc[t + pd.Timedelta(hours=20), "low"] = c * 0.70
    assert (Q.esiti_gare(d, x, np.array([i])) == 1).all()
    x.loc[t, "high"] = c * 9                                      # l'ora che finisce alla partenza è già passato
    assert (Q.esiti_gare(d, x, np.array([i])) == 1).all()


def test_il_giro_completo_del_simulatore(giorni):
    o, d = giorni
    I = np.array([1500, 1507, 1514])
    R = Q.simula(d, o, "orario", I, quanti=300, processi=1)
    n = len(S.SPINTE)
    assert R["tocchi"].shape == (3, n, 7, 12) and R["gare"].shape == (3, n, 4, 3) and R["quantili"].shape == (3, n, 3, 7)
    assert ((R["tocchi"] >= 0) & (R["tocchi"] <= 1)).all() and np.allclose(R["gare"].sum(3), 1)
    assert (np.diff(R["tocchi"], axis=2) >= 0).all() and (np.diff(R["quantili"], axis=3) >= 0).all()
    W = Q.perdite_spinta(R, np.array([[0, 1, 2, 3]] * 3), np.ones((3, 3)))
    assert np.isnan(W[:, :, 3]).all() and np.isfinite(np.delete(W, 3, 2)).all()
    v = pd.Series(50.0, d.index[300:])
    k = Q.scala_opzioni(S.Stato(d, "orario", o), v)
    assert np.isfinite(k[600:]).all() and np.isnan(k[:400]).all()
