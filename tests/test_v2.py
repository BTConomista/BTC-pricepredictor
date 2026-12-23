"""Backtest V2: test sintetici. Nessun dato di mercato viene letto."""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "scripts" / "v2"), str(REPO / "scripts")]
import backtest_engine as E  # noqa: E402
import barriere as B  # noqa: E402
import dati  # noqa: E402
import intervalli as I  # noqa: E402
import macro as MA  # noqa: E402
import modelli_btc as MB  # noqa: E402
import prospettico as P  # noqa: E402
import statistica as st  # noqa: E402
import volatilita as V  # noqa: E402

TAGLI = (2500, 2750)          # si butta tutto ciò che viene dopo: le previsioni già emesse non devono cambiare


@pytest.fixture(scope="module")
def d():
    return dati.sintetiche(3000)


@pytest.fixture(scope="module")
def vol(d):
    return V.previsioni(d["close"])


def uguali(pieno, corto, colonne=None):
    p = pieno.loc[corto.index]
    c = colonne or list(corto.columns)
    pd.testing.assert_frame_equal(p[c], corto[c], check_exact=False, rtol=1e-9, check_freq=False)


# ------------------------------------------------------------------ dati
def grezzo(giorni, extra=""):
    r = ["date,btc_open_usd,btc_high_usd,btc_low_usd,btc_close_usd" + (",eur" if extra else "")]
    r += [f"{g:%Y-%m-%d},10,12,9,11{extra}" for g in giorni]
    return ("\n".join(r) + "\n").encode()


def test_registro_fail_closed(tmp_path, monkeypatch):
    raw = grezzo(pd.date_range("2020-01-01", periods=5))
    import hashlib
    reg = {dati.SERIE: {"file": "x.csv", "sha256": hashlib.sha256(raw).hexdigest(), "verifica": "fixture inventata"}}
    monkeypatch.setattr(dati, "registro", lambda: reg)
    (tmp_path / "x.csv").write_bytes(raw)
    assert len(dati.carica(tmp_path)) == 5
    (tmp_path / "x.csv").write_bytes(raw + b"\n")
    with pytest.raises(E.InputNotCleared):
        dati.carica(tmp_path)
    with pytest.raises(E.InputNotCleared):
        dati.carica(REPO / "data" / "btc")
    reg.clear()
    with pytest.raises(E.InputNotCleared):
        dati.carica(tmp_path)


def test_holdout_e_buchi_rifiutati():
    with pytest.raises(E.InputNotCleared):
        dati.barre(grezzo(pd.date_range("2025-12-05", periods=4)))
    assert dati.barre(grezzo(pd.date_range("2025-12-04", periods=4))).index[-1] == E.HOLDOUT_START
    with pytest.raises(ValueError):
        dati.barre(grezzo(pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-04"])))


def test_colonna_aggiunta_non_cambia_hash():
    g = pd.date_range("2020-01-01", periods=5)
    assert dati.canonico(grezzo(g)) == dati.canonico(grezzo(g, ",7"))


def test_registro_reale_completo():
    s = dati.registro()[dati.SERIE]
    assert all(s[k] for k in ("url", "sha256", "licenza", "attribuzione", "verifica", "file"))
    assert s["url"].endswith("to=2025-12-07")


# ------------------------------------------------------------------ statistica
def test_bootstrap_errore_standard_con_dipendenza():
    g = np.random.default_rng(0)
    e, x = g.normal(size=4000), np.zeros(4000)
    for i in range(1, 4000):
        x[i] = 0.7 * x[i - 1] + e[i]
    vero = 1 / 0.3 / np.sqrt(4000)
    assert st.medie_bootstrap(x, 30, 3000).std() == pytest.approx(vero, rel=0.2)
    assert st.medie_bootstrap(x, 1.0001, 3000).std() < 0.6 * vero       # ricampionare barre singole sottostima
    M = st.medie_bootstrap(np.c_[x, x], 14, 200)
    assert np.allclose(M[:, 0], M[:, 1]) and M.shape == (200, 2)


def test_bootstrap_rifiuta_buchi():
    with pytest.raises(ValueError):
        st.medie_bootstrap(np.array([1.0, np.nan]), 7, 10)


def test_holm():
    assert np.allclose(st.holm([0.01, 0.04, 0.03, 0.005]), [0.03, 0.06, 0.06, 0.02])


def test_spa_e_confronto_dimensione_e_potenza():
    g, rif, rif1 = np.random.default_rng(1), 0, 0
    for k in range(120):
        e = g.normal(size=(600, 5))
        x = e.copy()
        for i in range(1, 600):
            x[i] = 0.4 * x[i - 1] + e[i]
        rif += st.spa(x, 14, 300, seme=k) < 0.05
        rif1 += st.confronto(pd.DataFrame(x[:, :1]), 14, 300)["p"].iloc[0] < 0.05
    assert rif <= 15 and rif1 <= 15                       # attesi circa 6 falsi allarmi su 120
    x[:, 2] += 0.35
    assert st.spa(x, 14, 1000) < 0.01


# ------------------------------------------------------------------ niente futuro
@pytest.mark.parametrize("n", TAGLI)
def test_volatilita_senza_futuro(d, vol, n):
    for h, f in V.previsioni(d["close"].iloc[:n]).items():
        uguali(vol[h], f, list(f.columns[1:]))


@pytest.mark.parametrize("n", TAGLI)
def test_intervalli_senza_futuro(d, vol, n):
    pieno, corto = I.previsioni(d["close"], vol), I.previsioni(d["close"].iloc[:n], {h: f.iloc[:n - (len(d) - len(f))] for h, f in vol.items()})
    for h in corto:
        for m in corto[h]["q"]:
            uguali(pieno[h]["q"][m], corto[h]["q"][m])


@pytest.mark.parametrize("n", TAGLI)
def test_barriere_senza_futuro(d, n):
    pieno, corto = B.previsioni(d), B.previsioni(d.iloc[:n])
    for k in corto:
        uguali(pieno[k], corto[k], [c for c in corto[k] if c != "stato"])
    uguali(B.livelli(d), B.livelli(d.iloc[:n]))
    p, c = B.supporti_resistenze(d), B.supporti_resistenze(d.iloc[:n])
    c = c[c["stato"] >= 0]
    for h in (7, 30):
        uguali(p[p["h"] == h], c[c["h"] == h])


@pytest.mark.parametrize("n", TAGLI)
def test_modelli_e_blocchi_senza_futuro(d, n):
    pieno, corto = MB.previsioni_prezzo(d["close"]), MB.previsioni_prezzo(d["close"].iloc[:n])
    for h in corto:
        uguali(pieno[h], corto[h], [*MB.MODELLI, "momento"])
    pieno, corto = MB.blocchi(d), MB.blocchi(d.iloc[:n])
    for k in corto:
        assert len(corto[k])
        uguali(pieno[k], corto[k])


# ------------------------------------------------------------------ volatilità
def test_bersaglio_e_persistenza(d, vol):
    r = np.log(d["close"]).diff().to_numpy()
    i = 2500
    t = d.index[i]
    for h in V.ORIZZONTI:
        assert vol[h].loc[t, "y"] == pytest.approx(365 / h * (r[i + 1:i + 1 + h] ** 2).sum())
        assert vol[h].loc[t, "PERS"] == pytest.approx(max(365 / h * (r[i + 1 - h:i + 1] ** 2).sum(), V.PAVIMENTO))
        assert vol[h]["y"].iloc[-h:].isna().all() and np.isfinite(vol[h]["y"].iloc[-h - 1])


def test_garch_ritrova_i_parametri():
    g, n = np.random.default_rng(3), 8000
    r, v = np.empty(n), 1e-3
    for i in range(n):
        r[i] = np.sqrt(v) * g.normal()
        v = 1e-3 * 0.04 + 0.08 * r[i] ** 2 + 0.88 * v
    A, S = V.garch_stati(r ** 2)
    k, _ = V.garch_stima(r ** 2, A, S, n)
    a, phi = V._griglia()
    assert abs(a[k] - 0.08) <= 0.03 and abs(phi[k] - 0.96) <= 0.025
    assert V.garch_h(2e-3, 1e-3, 0.9, 1) == pytest.approx(365 * 2e-3) and V.garch_h(2e-3, 1e-3, 0.9, 5000) == pytest.approx(365e-3, rel=0.01)


def test_qlike_minima_sulla_varianza_vera():
    y = np.random.default_rng(0).chisquare(1, 200_000) * 0.4
    L = [V.qlike(y, f).mean() for f in (0.2, 0.4, 0.8)]
    assert np.argmin(L) == 1


def test_confronti_volatilita(vol):
    t, spa = V.confronti(vol, 200)
    assert len(t) == 15 and (t["p_holm"] >= t["p"]).all() and len(spa) == 5
    assert (t.groupby("h")["n"].nunique() == 1).all()          # stesse date per tutti
    assert len(V.aggiunte_dopo_i_risultati(vol, 200)) == 9 and "promosso" not in V.aggiunte_dopo_i_risultati(vol, 200)


# ------------------------------------------------------------------ intervalli
def test_quantili_solo_maturati():
    z = np.arange(1000.0)
    q = I.quantili_maturati(z, 7)
    assert q[800, 2] == np.median(z[:794]) and np.isnan(q[300]).all()


def test_pinball_e_interval_score():
    y, q = np.array([1.2]), np.array([[0.8, 0.9, 1.0, 1.1, 1.15]])
    assert np.allclose(I.pinball(y, q), [[0.05 * 0.4, 0.25 * 0.3, 0.5 * 0.2, 0.75 * 0.1, 0.95 * 0.05]])
    assert I.interval_score(1.2, 0.8, 1.15, 0.1) == pytest.approx(0.35 + 20 * 0.05)


def test_intervalli_calibrati_su_dati_inventati(d, vol):
    met, conf, _ = I.valuta(I.previsioni(d["close"], vol), 200)
    h1 = met[met["h"] == 1].set_index("modello")
    assert ((h1["cop90"] - 0.9).abs() < 0.03)[["PERS30", "EWMA", "HAR", "GARCH"]].all()
    assert abs(h1.loc["EMP", "cop90"] - 0.9) < 0.06 and np.allclose(h1.loc["EMP", "sotto50"], 0.5, atol=0.05)
    assert len(conf) == 15 and (met.groupby("h")["n"].nunique() == 1).all()


# ------------------------------------------------------------------ barriere
def finte(h_, l_, c=100.0):
    n = len(h_)
    return pd.DataFrame({"open": c, "high": h_, "low": l_, "close": c}, index=pd.date_range("2020-01-01", periods=n, tz="UTC"))


def test_stati_ambiguita_e_censura():
    x = finte([100, 101, 111, 100, 100, 112, 100], [100, 99, 99, 88, 99, 88, 99])
    up, dn = B.percorsi(x, 2)
    s = B.stato(up, dn, np.log(1.1), -np.log(0.9))
    #  t=0 sale a 111 · t=1 sale prima di scendere · t=2 scende · t=3 e t=4: entrambe il giorno 5 · t=5, t=6 finestra incompleta
    assert s.tolist() == [0, 0, 1, 3, 3, -1, -1]
    assert B.stato(up, dn, 5.0, 5.0)[:5].tolist() == [2] * 5


def test_rottura_immediata_a_fine_campione_resta_censurata():
    x = finte([100, 100, 150], [100, 100, 100])
    assert B.stato(*B.percorsi(x, 2), 0.1, 0.1).tolist() == [0, -1, -1]


def test_forma_chiusa_contro_simulazione():
    g, passi = np.random.default_rng(5), 2000
    w = np.cumsum(g.normal(0, 1 / np.sqrt(passi), (6000, passi)), axis=1)
    c = 0.5826 / np.sqrt(passi)                               # correzione per osservazione discreta
    for a, b in ((1, 1), (1, 2), (0.5, 1.5)):
        s = B.stato(np.maximum.accumulate(w, 1), np.minimum.accumulate(w, 1), a - c, b - c)
        assert np.allclose(np.bincount(s, minlength=3)[:3] / 6000, B.prob_rw(a, b)[0], atol=0.02)
    assert B.prob_rw(2, 1)[0][1] == pytest.approx(B.prob_rw(1, 2)[0][0])


def test_supporti_resistenze_senza_effetto_su_dati_inventati(d):
    e = B.supporti_resistenze(d)
    t = B.valuta_livelli(e, 500)
    assert set(e["stato"].unique()) <= {-2, -1, 0, 1, 2, 3} and len(t) == 4
    assert (t["p_holm"] > 0.01).all()


# ------------------------------------------------------------------ modelli BTC
def test_regressione_crescente():
    g = np.random.default_rng(2)
    x = np.log(np.arange(900, 2400.0))
    y = 3 * x + g.normal(size=len(x))
    a, b = MB.ols_crescente(x, y)
    for i in (999, 1400, len(x) - 1):
        assert np.allclose([b[i], a[i]], np.polyfit(x[:i + 1], y[:i + 1], 1), rtol=1e-6)
    assert np.isnan(a[998])


def test_stesse_formule_dei_modelli_giornalieri(d):
    """Power Law, Rainbow e Cycle Repeat coincidono con models/run.py quando ricevono gli stessi prezzi."""
    import importlib.util
    m = importlib.util.spec_from_file_location("quattro_modelli", REPO / "models" / "run.py")
    R = importlib.util.module_from_spec(m)
    m.loader.exec_module(R)
    c = dati.sintetiche(5300)["close"] * 1e4          # models/run.py arrotonda al centesimo
    giorni = [x.date() for x in c.index - pd.Timedelta(days=1)]
    prezzi = dict(zip(giorni, c.to_numpy()))
    o = giorni[-31]
    noti = {k: v for k, v in prezzi.items() if k <= o}
    r = R.series_models(noti, {k: v * 19e6 for k, v in noti.items()}, {k: 900.0 + i / 10 for i, k in enumerate(noti)}, o)
    f = MB.previsioni_prezzo(c)
    for x in r["forecasts"]:
        g = f[x["horizon_calendar_days_from_observation"]].iloc[-31]
        for m, k in (("POWER_LAW", "power_law_usd"), ("RAINBOW", "rainbow_hpr_mid_usd"), ("CYCLE", "cycle_repeat_scenario_usd")):
            assert np.exp(g[m]) == pytest.approx(x[k], rel=1e-4)


def test_offerta_da_protocollo():
    g = pd.to_datetime(["2012-11-28", "2016-07-09", "2020-05-11", "2024-04-20", "2026-12-22"], utc=True)
    s = MB.offerta(g)
    assert np.allclose(s[:4], [10.5e6, 15.75e6, 18.375e6, 19.6875e6])
    rap = s[4] / (s[4] - MB.offerta(g[4:] - pd.Timedelta(days=365))[0])
    assert rap == pytest.approx(123.395, rel=0.03)             # rapporto pubblicato nello snapshot del 22/12/2026


def test_rainbow_non_esiste_prima_del_terzo_halving(d):
    f = MB.previsioni_prezzo(dati.sintetiche(3400)["close"])[1]["RAINBOW"]
    assert f.first_valid_index() == pd.Timestamp("2020-05-12", tz="UTC")


def test_logistica_al_minimo():
    g = np.random.default_rng(4)
    X = g.normal(size=(3000, 2))
    y = (g.random(3000) < 1 / (1 + np.exp(-(-2 + X[:, 0])))).astype(float)
    w = MB.logistica(X, y, 1.0)
    assert np.allclose(w, [-2, 1, 0], atol=0.2)
    assert np.isfinite(MB.logistica(X * 50, (X[:, 0] > 0).astype(float), 10.0)).all()      # classi separabili


def test_vecchie_fotografie(tmp_path):
    def foto(g, p, emessa):
        o = pd.Timestamp(g)
        return {"closed_day_utc": g, "issued_at_utc": emessa, "forecasts": [
            {"horizon_calendar_days_from_observation": h, "target_close_day_utc": (o + pd.Timedelta(days=h)).date().isoformat(), "unchanged_price_baseline_usd": p,
             "power_law_usd": 2 * p, "stock_to_flow_constant_ratio_usd": p, "rainbow_hpr_mid_usd": p, "cycle_repeat_scenario_usd": p} for h in (1, 7, 30)]}
    for g, p, e in (("2030-01-01", 100, "2030-01-02T07:00:00+00:00"), ("2030-01-02", 110, "2030-01-04T07:00:00+00:00"), ("2030-01-03", 99, "2030-01-04T07:00:00+00:00")):
        (tmp_path / f"{g}.json").write_text(json.dumps(foto(g, p, e)))
    t = P.fotografie(tmp_path).set_index("modello")
    assert (t["n"] == 1).all()                                  # la seconda è stata emessa a esito già noto: esclusa
    assert t.loc["POWER_LAW", "mae_pct"] == pytest.approx(100 * 90 / 110)


# ------------------------------------------------------------------ macro
def aspettativa(**k):
    return {"id": "a1", "evento": "PCE", "periodo": "2030-01", "periodo_fine": "2030-02-01T00:00:00Z", "tipo": "survey", "valore": 0.2, "unita": "% m/m", "fonte": "f",
            "url": "https://example.org", "diritti": "inventato", "vintage_fonte": "2030-02-01", "catturato_at_utc": "2030-02-10T10:00:00Z",
            "evento_at_utc": "2030-02-27T13:30:00Z", "evento_verificato": True} | k


def test_aspettativa_solo_prima_dell_evento(tmp_path):
    f = tmp_path / "a.jsonl"
    MA.aggiungi(f, aspettativa())
    prima = f.read_bytes()
    for r in (aspettativa(id="a2", catturato_at_utc="2030-02-27T13:30:00Z"), aspettativa(id="a3", evento_verificato=False), aspettativa(),
              aspettativa(id="a4", tipo="dato precedente"), aspettativa(id="a5", diritti=""), aspettativa(id="a6", catturato_at_utc="2030-02-10T10:00:00")):
        with pytest.raises(ValueError):
            MA.aggiungi(f, r)
    assert f.read_bytes() == prima
    MA.aggiungi(f, aspettativa(id="a7", evento_verificato=False, evento_at_utc=None, catturato_at_utc="2030-01-20T10:00:00Z"))
    assert f.read_bytes().startswith(prima)


def test_sorpresa_prima_uscita_e_scala_solo_passata():
    g = np.random.default_rng(0)
    A, U = [], []
    for i, m in enumerate(pd.date_range("2028-01-01", periods=14, freq="MS", tz="UTC")):
        t = m + pd.Timedelta(days=40, hours=13)
        A += [aspettativa(id=f"v{i}", periodo=str(i), valore=9.0, catturato_at_utc=(t - pd.Timedelta(days=9)).isoformat()),
              aspettativa(id=f"n{i}", periodo=str(i), valore=0.2, catturato_at_utc=(t - pd.Timedelta(days=1)).isoformat()),
              aspettativa(id=f"d{i}", periodo=str(i), valore=5.0, catturato_at_utc=(t + pd.Timedelta(days=1)).isoformat())]
        U += [{"evento": "PCE", "periodo": str(i), "valore": 0.2 + g.normal(0, 0.1), "unita": "% m/m", "uscita_at_utc": t.isoformat()},
              {"evento": "PCE", "periodo": str(i), "valore": 7.0, "unita": "% m/m", "uscita_at_utc": (t + pd.Timedelta(days=30)).isoformat()}]
    s = MA.sorprese(A, U)
    assert len(s) == 14 and (s["atteso"] == 0.2).all() and s["sorpresa"].abs().max() < 1
    assert s["z"].isna().sum() == 8 and s["z"].iloc[9] == pytest.approx(s["sorpresa"].iloc[9] / s["sorpresa"].iloc[:9].std())
    pd.testing.assert_series_equal(MA.sorprese(A[:30], U[:20])["z"], s["z"].iloc[:10])


def test_event_study_e_previsione_separati():
    g = np.random.default_rng(1)
    idx = pd.date_range("2030-01-01", periods=60 * 24 * 90, freq="min", tz="UTC")
    r = g.normal(0, 1e-4, len(idx))
    t = pd.Timestamp("2030-02-13T13:30", tz="UTC")
    r[idx.get_loc(t) + 1] += 0.02
    p = pd.Series(100 * np.exp(np.cumsum(r)), index=idx)
    e = MA.event_study(p, pd.DatetimeIndex([t]))
    assert (e["rango"] == 1).all() and (e["rend"] > 0.015).all() and (e["controlli"] >= 8).all()
    k = MA.dopo_evento(p, pd.DataFrame({"t": [t], "z": [1.0]}))
    assert k["ingresso_at"].iloc[0] > t and abs(k["rend"].iloc[0]) < 0.015          # il salto non è una previsione
    assert np.isnan(MA.event_study(p.drop(t), pd.DatetimeIndex([t]))["rend"]).all()     # un minuto mancante non si riporta


# ------------------------------------------------------------------ prospettico
@pytest.fixture(scope="module")
def emissione(d):
    spec = P.congela(d.iloc[:2700], "x")
    w = d.iloc[2700 - P.FINESTRA + 60:2760]
    ora = w.index[-1].to_pydatetime() + timedelta(hours=7)
    return spec, w, ora, P.emetti(w, spec, ora, ora - timedelta(minutes=1), "sha", "commit")


def test_emissione_completa_e_coerente(d, emissione):
    spec, w, ora, r = emissione
    assert len(r) == 3 * (6 + 6 + 9)
    chiavi = {"experiment_id", "model_id", "version", "code_sha256", "input_sha256", "issued_at_utc", "input_available_at_utc", "target_at_utc", "horizon_days",
              "currency", "instrument", "forecast", "baseline_id", "coverage"}
    assert all(chiavi <= set(x) and x["input_available_at_utc"] <= x["issued_at_utc"] < x["target_at_utc"] for x in r)
    v, piena = P.varianze(w["close"], spec), V.previsioni(d["close"].iloc[:2760])
    for h in V.ORIZZONTI:
        for m in ("PERS", "PERS30", "EWMA"):
            assert v[h][m] == pytest.approx(piena[h][m].iloc[-1], rel=1e-4)
    # lo stato GARCH ricostruito da 230 giorni coincide con quello dell'intera storia, a parità di parametri
    a, phi = V._griglia()
    q = (np.log(d["close"]).diff() ** 2)[d.index >= V.ADDESTRA_DA].to_numpy()[:2760 - (len(d) - (d.index >= V.ADDESTRA_DA).sum())]
    A, S = V.garch_stati(q)
    g = int(np.argmin(abs(a - spec["garch"]["alfa"]) + abs(phi - a - spec["garch"]["beta"])))
    s = spec["garch"]["varianza_media_giornaliera"]
    assert v[1]["GARCH"] == pytest.approx(365 * (s * A[-1, g] + S[-1, g]), rel=1e-2)
    for x in r:
        if "q50_usd" in x["forecast"]:
            assert list(x["forecast"].values()) == sorted(x["forecast"].values())
        if "p_none" in x["forecast"]:
            assert sum(x["forecast"].values()) == pytest.approx(1, abs=1e-4)


def test_emissione_tardiva_o_doppia_rifiutata(tmp_path, emissione):
    spec, w, ora, r = emissione
    tardi = w.index[-1].to_pydatetime() + timedelta(days=1)
    with pytest.raises(ValueError):
        P.emetti(w, spec, tardi, tardi, "s", "c")
    with pytest.raises(ValueError):
        P.emetti(w, spec, ora, w.index[-1].to_pydatetime() - timedelta(hours=1), "s", "c")
    f = P.salva(r, tmp_path)
    prima = f.read_bytes()
    with pytest.raises(FileExistsError):
        P.salva(r, tmp_path)
    assert f.read_bytes() == prima


def test_esiti_solo_a_maturazione(d, emissione):
    _, w, _, r = emissione
    fino = d.iloc[:2767]                                       # sette chiusure dopo l'origine
    e = P.esiti(r, fino, fino.index[-1].to_pydatetime())
    assert {x["horizon_days"] for x in e} == {1, 7} and len(e) == 42
    v = next(x for x in e if x["horizon_days"] == 7 and x["model_id"] == "EWMA" and "vol_annua" in x["outcome"])
    assert v["outcome"]["vol_annua"] ** 2 == pytest.approx(V.previsioni(fino["close"])[7]["y"].loc[w.index[-1]])
    s = {x["outcome"]["stato"] for x in e if "stato" in x["outcome"]}
    assert s <= {"p_upper_first", "p_lower_first", "p_none", "ambigua"}


def test_barre_recenti_mai_il_giorno_in_corso():
    g = pd.date_range("2030-01-01", periods=240)
    ora = datetime(2030, 8, 28, 9, tzinfo=timezone.utc)        # l'ultima riga (28/08) è la candela ancora aperta
    d, _ = P.barre_recenti(grezzo(g), ora)
    assert d.index[-1] == pd.Timestamp("2030-08-28", tz="UTC") and len(d) == P.FINESTRA
    with pytest.raises(ValueError):
        P.barre_recenti(grezzo(g), ora + timedelta(days=2))


def test_cli_senza_dati_non_scrive(tmp_path):
    import importlib.util
    s = importlib.util.spec_from_file_location("esperimenti_v2", REPO / "scripts" / "v2" / "esperimenti.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    with pytest.raises(SystemExit):
        m.main(["volatilita"])
    with pytest.raises(E.InputNotCleared):
        m.esegui(["volatilita"], tmp_path, REPO / "analysis" / "nuova")
    with pytest.raises(FileNotFoundError):
        m.esegui(["volatilita"], tmp_path, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_passo_giornaliero_emette_una_volta_e_valuta_solo_il_maturato(tmp_path):
    import quotidiano as Q
    d = P.dati.sintetiche(3000)
    a, b = d.iloc[:-1].iloc[-P.FINESTRA:], d.iloc[-P.FINESTRA:]
    t = lambda x: (x.index[-1] + pd.Timedelta(hours=10)).to_pydatetime()  # noqa: E731
    Q.passo_v2(a, "x", t(a), t(a), tmp_path)
    prima = {f: f.read_bytes() for f in tmp_path.rglob("*.jsonl")}
    assert len(prima) == 1 and "già presente" in Q.passo_v2(a, "x", t(a), t(a), tmp_path)[0]
    assert "nessun esito maturato" in "\n".join(Q.stato_v2(tmp_path))
    Q.passo_v2(b, "x", t(b), t(b), tmp_path)
    assert all(f.read_bytes() == v for f, v in prima.items())
    e = list((tmp_path / "esiti").glob("*.jsonl"))
    assert len(e) == 1 and e[0].stem.endswith("_h01") and "(1 esiti)" in "\n".join(Q.stato_v2(tmp_path))


def test_un_guasto_in_una_specifica_non_ferma_le_altre(tmp_path, monkeypatch, capsys):
    import quotidiano as Q

    def rotto(*_):
        raise RuntimeError("guasto")
    monkeypatch.setattr(Q.P, "recenti", lambda *_: (None, "x", datetime(2030, 1, 1, tzinfo=timezone.utc)))
    monkeypatch.setattr(Q, "STATO", tmp_path / "S.md")
    monkeypatch.setattr(Q, "STATI", [lambda: ["## Sana"]])
    monkeypatch.setattr(Q, "PASSI", [rotto, lambda *_: ["emessa"]])
    Q.main()
    s = Q.STATO.read_text()
    assert "## Sana" in s and "ERRORE in rotto" in s and "emessa" in capsys.readouterr().out
    monkeypatch.setattr(Q, "PASSI", [rotto])
    with pytest.raises(SystemExit):
        Q.main()
