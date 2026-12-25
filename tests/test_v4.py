"""Backtest V4: solo dati inventati."""

from __future__ import annotations

import json
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts" / "v4"))
import tocchi as T  # noqa: E402, I001
import altri as A  # noqa: E402
import dopo as DO  # noqa: E402
import escursione as F  # noqa: E402
import prospettico_v4 as P4  # noqa: E402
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


# ---------------------------------------------------------------- specifica v4.0
@pytest.fixture(scope="module")
def spec():
    cal = pd.DataFrame([{"h": h, "metodo": m, "scarto": 0.02} for h in P4.ORIZZONTI for m in T.METODI])
    return P4.congela(D, {h: "EWMA" if h < 30 else "MEDIA" if h == 30 else "FREQ" for h in P4.ORIZZONTI}, cal)


def test_v40_uguale_allo_studio(spec):
    """All'ultima chiusura la specifica congelata ridà le probabilità dello studio."""
    p0, x = float(D["close"].iloc[-1]), P4.scale_oggi(D.iloc[-230:], spec)
    for h in (1, 7, 30, 90):
        _, q = T.probabilita(D, h, S)
        for j, dist in enumerate(T.DISTANZE):
            r = P4.probabilita(p0, p0 * (1 + dist), h, spec, x)
            for m in T.METODI:
                assert r[m] == pytest.approx(q[m][-1, j], abs=0.015), (h, dist, m)
        assert r["p"] == r[spec["metodo"][str(h)]]


def test_v40_emissione_ed_esiti(spec):
    d = D.iloc[-230:].copy()
    d *= 49_187 / d["close"].iloc[-1]
    t = d.index[-1].to_pydatetime()
    ora = timedelta(hours=2)
    r = P4.emetti(d, spec, t + ora, t + ora, "x", "y")
    assert list(r[0]["forecast"]) == [str(k) for k in range(30_000, 70_000, 5_000)] and len(r) == len(P4.ORIZZONTI)
    p = [r[3]["forecast"][k]["p"] for k in ("30000", "35000", "40000", "45000")]
    assert p == sorted(p) and r[2]["forecast"]["45000"]["p"] <= r[4]["forecast"]["45000"]["p"]
    assert all(v["min"] <= v["p"] <= v["max"] for x in r for v in x["forecast"].values())
    for a, b in ((t + timedelta(days=1), t + ora), (t + ora, t - ora), (t + ora, t + 2 * ora)):
        with pytest.raises(ValueError):
            P4.emetti(d, spec, a, b, "x", "y")
    f = pd.DataFrame({"open": 49e3, "high": [50e3, 51e3, 49e3], "low": [48e3, 44.9e3, 46e3], "close": 49e3}, index=pd.date_range(t, periods=4, freq="D")[1:])
    e = P4.esiti(r, pd.concat([d, f]), t + timedelta(days=3))
    assert [x["horizon_days"] for x in e] == [1, 3] and e[0]["outcome"]["toccati"] == ["50000"] and e[1]["outcome"]["toccati"] == ["45000", "50000"]
    v = r[0]["forecast"]
    assert e[0]["loss"]["brier"] == pytest.approx(np.mean([(v[k]["p"] - (k == "50000")) ** 2 for k in v]), abs=1e-5)


def test_v40_passo_non_riscrive(spec, tmp_path, monkeypatch):
    monkeypatch.setattr(P4, "SPEC", tmp_path / "s.json")
    P4.SPEC.write_text(json.dumps(spec))
    d, ora = D.iloc[-230:], D.index[-1].to_pydatetime() + timedelta(hours=3)
    assert "emessa" in P4.passo(d, "x", ora, ora, "c", tmp_path)[0]
    prima = next((tmp_path / "previsioni").glob("*.jsonl")).read_bytes()
    assert "già presente" in P4.passo(d, "x", ora, ora, "c", tmp_path)[0] and next((tmp_path / "previsioni").glob("*.jsonl")).read_bytes() == prima
    s = "\n".join(P4.stato(tmp_path))
    assert "Probabilità di toccare un livello" in s and "nessun esito maturato" in s


# ---------------------------------------------------------------- controlli aggiunti dopo
def test_una_distanza_non_cambia_le_altre():
    y, P = T.probabilita(D, 7, S)
    prima, j = T.DISTANZE, T.DISTANZE.index(-0.10)
    a, b = DO.una_distanza(D, 7, S, -0.10)
    assert T.DISTANZE == prima and np.array_equal(a, y[:, j], equal_nan=True)
    assert all(np.allclose(b[m], P[m][:, j], equal_nan=True) for m in T.METODI)
    r = DO.simili(D, {h: "EWMA" for h in DO.ORIZZONTI}, -0.085, {h: 0.3 for h in DO.ORIZZONTI}).set_index(["h", "giorni_scelti"])
    assert (r.loc[7, "giorni"].drop("tutti i giorni") <= r.loc[(7, "tutti i giorni"), "giorni"]).all() and r.loc[(7, "tutti i giorni"), "finestre_indipendenti"] <= r.loc[(7, "tutti i giorni"), "giorni"] / 7 + 1


def test_minimi_di_ciclo():
    """Due crolli del 90%: dopo il primo il prezzo torna vicino al minimo, dopo il secondo no."""
    t = pd.date_range("2013-07-01", periods=2400, freq="D", tz="UTC")
    x = np.interp(np.arange(2400), [0, 200, 500, 519, 540, 900, 1200, 1219, 1240, 2399], np.log([50, 100, 10, 14, 10.5, 200, 20, 28, 60, 900]))
    c = pd.Series(np.exp(x), t)
    r = DO.minimi(pd.DataFrame({"open": c, "high": c, "low": c, "close": c}), 1.1)
    assert r["giorni_dal_massimo"].tolist() == [300, 300] and np.allclose(r["calo_pct"], -90)
    assert r["toccato_dopo_giorni"].iloc[0] == pytest.approx(18, abs=1) and np.isnan(r["toccato_dopo_giorni"].iloc[1])


# ---------------------------------------------------------------- F, volatilità da massimi e minimi
def test_garman_klass_a_mano():
    d = pd.DataFrame({"open": [100.0, 100], "high": [110.0, 105], "low": [100.0, 105], "close": [105.0, 105]})
    g = F.garman_klass(d)
    assert g[0] == pytest.approx(0.5 * np.log(1.1) ** 2 - (2 * np.log(2) - 1) * np.log(1.05) ** 2)
    assert g[1] == pytest.approx(0.01 ** 2 / 365)          # candela incoerente: pavimento, mai varianza negativa


def test_escursione_non_guarda_avanti():
    """Cambiare i prezzi dopo t non cambia né le scale né le probabilità fino a t."""
    k, e = 3000, D.copy()
    e.iloc[k + 1:] *= 1.7
    e.iloc[k + 1:, e.columns.get_loc("high")] *= 1.3
    a, b = F.scale(D), F.scale(e)
    for m in F.NUOVI:
        for h in (1, 30, 90):
            np.testing.assert_allclose(a[m][h][:k + 1], b[m][h][:k + 1])
    np.testing.assert_allclose(F.con_scala(D, 30, a["HAR_ESC"][30])[:k + 1], F.con_scala(e, 30, b["HAR_ESC"][30])[:k + 1])


def test_har_impara_la_persistenza():
    """Varianza che alterna 400 giorni bassi e 400 alti: la previsione segue il regime."""
    n = 3000
    t = pd.date_range("2013-06-01", periods=n, freq="D", tz="UTC")
    alto = (np.arange(n) // 400) % 2 == 1
    g = pd.Series(np.where(alto, 9e-4, 1e-4) * np.random.default_rng(3).gamma(8, 1 / 8, n), t)
    p, centro = F.har(g, 7), np.arange(n) % 400 > 60
    v = np.isfinite(p) & centro & (np.arange(n) % 400 < 390)
    assert np.median(p[v & alto]) == pytest.approx(9e-4, rel=0.25) and np.median(p[v & ~alto]) == pytest.approx(1e-4, rel=0.25)


def test_valuta_scala_uguale_non_vince():
    """Se la scala nuova coincide con quella ufficiale la differenza è zero e nulla è promosso."""
    vera, lunga = F.scale, dati.sintetiche(5400)          # arriva fino all'ultimo triennio
    try:
        F.scale = lambda d: {m: T.scale(d)["EWMA"] for m in F.NUOVI}
        r = F.valuta(lunga, {h: "EWMA" for h in F.ORIZZONTI}, B=200)
    finally:
        F.scale = vera
    assert len(r) == 14 and np.allclose(r["brier"], r["brier_ufficiale"]) and not r["promosso"].any()
