"""Backtest V4: solo dati inventati."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts" / "v4"))
import tocchi as T  # noqa: E402, I001
import altri as A  # noqa: E402
import quattro as Q  # noqa: E402
import ritocco as R  # noqa: E402
import dati  # noqa: E402

D = dati.sintetiche(3600)
S = T.scale(D)


def test_estremi_a_mano():
    d = pd.DataFrame({"close": [100, 90, 95, 120.0], "low": [99, 80, 94, 95.0], "high": [101, 105, 96, 130.0]})
    giu, su = T.estremi(d, 2)
    assert np.exp(-giu[0]) == pytest.approx(0.8) and np.exp(su[0]) == pytest.approx(1.05) and np.exp(su[1]) == pytest.approx(130 / 90)
    assert np.isnan(giu[2:]).all() and giu[1] == pytest.approx(np.log(90 / 94))


def test_nessuno_sguardo_al_futuro():
    """Cambiare i prezzi dopo t non cambia le probabilità emesse fino a t."""
    k = 3000
    e = D.copy()
    e.iloc[k + 1:] *= 1.7
    for h in (1, 14, 90):
        _, a = T.probabilita(D, h, S)
        _, b = T.probabilita(e, h, T.scale(e))
        for m in T.METODI:
            np.testing.assert_allclose(a[m][:k + 1], b[m][:k + 1])


def test_freq_e_il_conteggio_dei_soli_esiti_maturi():
    h, i, x = 14, T.PASSO, T.DISTANZE.index(-0.10)
    a = D.index.searchsorted(T.DA)
    i = a + h + 730 + 5 * T.PASSO
    y, P = T.probabilita(D, h, S)
    assert P["FREQ"][i, x] == pytest.approx(y[a:i - h + 1, x].mean()) and np.isnan(P["FREQ"][a + h + 729, x])


def test_probabilita_monotone_e_brown():
    _, P = T.probabilita(D, 30, S)
    v = np.isfinite(P["GARCH"]).all(1)
    for m in T.METODI:
        p = P[m][v]
        assert (np.diff(p[:, :6], axis=1) <= 1e-12).all() and (np.diff(p[:, 6:], axis=1) <= 1e-12).all() and (p >= 0).all() and (p <= 1).all()
    assert T.brown([0, 1.959964]) == pytest.approx([1, 0.05], abs=1e-6)


def test_calibrazione_a_mano():
    assert T.calibrazione(np.full(10, 0.25), np.r_[np.ones(5), np.zeros(5)]) == pytest.approx(0.25)
    assert T.calibrazione(np.r_[np.full(4, 0.5), np.full(4, 1.0)], np.r_[1, 1, 0, 0, 1, 1, 1, 1.0]) == pytest.approx(0)


def test_ufficiale_regola():
    t = pd.DataFrame([{"h": 7, "metodo": "EWMA", "brier": 0.10, "promosso": True}, {"h": 7, "metodo": "MEDIA", "brier": 0.09, "promosso": False}, {"h": 7, "metodo": "GARCH", "brier": 0.11, "promosso": True}])
    u = T.ufficiale(t)
    assert u[7] == "EWMA" and u[30] == "FREQ"


def test_economia_conti_a_mano():
    p, r = np.array([True, True, False, True]), np.array([0.1, -0.1, 0.5, 0.2])
    np.testing.assert_allclose(A.conto(p, r, 0.01), [0.09, -0.1, -0.01, 0.19])
    m = A.metriche(np.array([1.0, -0.5, 0.0]))
    assert m["perdita_massima_pct"] == pytest.approx(-50) and m["annuo_pct"] == pytest.approx(0)


def test_eventi_trova_un_effetto_inventato_e_non_altri(monkeypatch):
    d = dati.sintetiche()                                  # arriva al 2025: servono tutti i trienni
    g = d.index - pd.Timedelta(days=1)
    date = g[(g.dayofweek == 2) & (g.year >= 2017)][::6]
    r = np.log(d["close"]).diff().fillna(0).to_numpy().copy()
    r[g.isin(date)] *= 3
    d["close"] = 100 * np.exp(np.cumsum(r))
    altre = g[(g.dayofweek == 4) & (g.year >= 2017)][::5]
    monkeypatch.setattr(A, "giorni", lambda: {"vero": date, "finto": altre})
    t = A.eventi(d, 1000).set_index(["evento", "misura"])
    assert t.loc[("vero", "mossa"), "promosso"] and not t.loc[[("vero", "su"), ("finto", "mossa"), ("finto", "su")], "promosso"].any()


# ---------------------------------------------------------------- D
def test_crolli_a_mano():
    n = 140
    c = np.full(n, 100.0)
    c[60:] = 70.0
    low = c * 0.99
    low[60], low[63] = 72.0, 60.0                          # crollo il giorno 60 (-28%), minimo tre giorni dopo
    c[82:] = 80.0
    low[82:] = 79.0
    low[90] = 72.5                                         # 8 giorni dopo la partenza (82)
    d = pd.DataFrame({"open": c, "high": c, "low": low, "close": c}, index=pd.date_range("2020-01-02", periods=n, freq="D", tz="UTC"))
    r = R.crolli(d, -0.09).iloc[0]
    assert r["crollo"] == "2020-03-01" and r["minimo_il"] == "2020-03-04" and r["partenza"] == "2020-03-23"
    assert r["calo_pct"] == pytest.approx(-40) and r["rimbalzo_pct"] == pytest.approx(100 * (80 / 60 - 1))
    assert r["tocca_7"] == 0 and r["tocca_14"] == 1 and r["sotto_il_minimo_30"] == 0 and np.isnan(r["tocca_60"])


def test_differenza_trova_quella_inventata():
    g = np.random.default_rng(1)
    v = np.repeat(g.random(100) < 0.4, 30)
    e = g.normal(0, 0.3, 3000) + 0.2 * v
    o, lo, hi, p = R.differenza(e, v, 14, 1000)
    assert o == pytest.approx(0.2, abs=0.05) and lo < 0.2 < hi and p < 0.01
    assert R.differenza(g.normal(0, 0.3, 3000), v, 14, 1000)[3] > 0.05


# ---------------------------------------------------------------- E
def test_terzi_solo_passato():
    x = np.random.default_rng(0).normal(size=900)
    y = x.copy()
    y[700:] += 50
    a, b = Q.terzi(x), Q.terzi(y)
    assert np.isnan(a[:364]).all() and np.array_equal(a[364:700], b[364:700]) and set(np.unique(a[364:])) == {-1, 0, 1}


def test_spostamenti():
    g = np.random.default_rng(3)
    s = np.repeat(g.choice([-1.0, 0, 1], 60), 20)
    assert Q.spostamenti(s, 0.5 + 0.3 * s + g.normal(0, 0.5, 1200), 90)[1] < 0.01 < Q.spostamenti(s, g.normal(0, 0.5, 1200), 90)[1]


def test_zone_e_massimo_gia_noto():
    z = Q.zone(D)
    k = 2500
    assert z["pos90"].between(0, 1).sum() == len(D) - 89
    assert z["affollamento"].iloc[k] == pytest.approx((np.abs(D["close"].iloc[k - 199:k + 1] / D["close"].iloc[k] - 1) <= 0.05).mean())
    assert z["dd"].iloc[k] == pytest.approx(D["close"].iloc[k] / D["high"].iloc[:k + 1].max() - 1)
    # le ultime 230 barre con il massimo passato danno gli stessi numeri della serie intera
    prima = D.iloc[:k - 229]
    m = int(np.argmax(prima["high"].to_numpy()))
    pd.testing.assert_series_equal(Q.zone(D.iloc[k - 229:k + 1], (prima["high"].iloc[m], prima.index[m])).iloc[-1], z.iloc[k], check_names=False)


def test_logistica_nessuno_sguardo_al_futuro_e_trova_il_segnale():
    g = np.random.default_rng(5)
    t = pd.date_range("2018-01-01", periods=2500, freq="D", tz="UTC")
    X = pd.DataFrame(g.normal(size=(2500, 2)), index=t, columns=["a", "b"])
    y = (X["a"] + g.normal(0, 1, 2500) > 0).to_numpy(float)
    p = Q.cammina(X, y, 7)
    z = y.copy()
    k = t.searchsorted(Q.INIZIO) + 5 * Q.RISTIMA
    z[k - 7 + 1:] = 1 - z[k - 7 + 1:]                      # esiti non ancora maturi alla quinta ristima
    q = Q.cammina(X, z, 7)
    np.testing.assert_array_equal(p[:k + Q.RISTIMA], q[:k + Q.RISTIMA])
    v = np.isfinite(p)
    assert ((p[v] > 0.5) == (y[v] > 0.5)).mean() > 0.7
    assert np.nanmax(np.abs(Q.frequenza(y, 7)[100] - y[:94].mean())) < 1e-12
