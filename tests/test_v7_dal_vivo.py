"""Backtest V7, parte dal vivo: alberi congelati, nessuno sguardo al futuro, file che non si riscrivono, esiti letti sulle ore."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "v7"))
pytest.importorskip("talib")
pytest.importorskip("sklearn")
import comune as C  # noqa: E402
import ore as O  # noqa: E402
import ore_vive as OV  # noqa: E402
import previsione as F  # noqa: E402
import simulatore as S  # noqa: E402

ORA = pd.Timedelta(hours=1)
STORICO = {"piu_alto": {"7": 0.553, "30": 0.577, "90": 0.606}, "affidabilita": ["prova"]}


def ore_finte(da: str, giorni: int, seme: int = 1, prezzo: float = 48000.0) -> pd.DataFrame:
    g, n = np.random.default_rng(seme), giorni * 24
    c = prezzo * np.exp(np.cumsum(g.standard_t(5, n) * 0.004))
    o = np.r_[prezzo, c[:-1]]
    a = np.abs(g.normal(0, 0.002, (2, n)))
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * (1 + a[0]), "low": np.minimum(o, c) * (1 - a[1]), "close": c, "volume": g.gamma(2, 10, n)},
                        index=pd.date_range(pd.Timestamp(da, tz="UTC") + ORA, periods=n, freq="h").as_unit("ns").rename("t"))


@pytest.fixture(scope="module")
def pronto(tmp_path_factory):
    """Una specifica congelata su prezzi inventati, dal 2015 al 07/12/2025."""
    cartella = tmp_path_factory.mktemp("v7")
    ore = ore_finte("2018-01-01", 2898)                          # finisce alla chiusura del 07/12/2025
    d = C.raggruppa(ore, "D")
    F.congela(d, ore, STORICO, pd.Timestamp("2026-12-28 22:30", tz="UTC"), cartella)
    return cartella, d, ore


def attuali(adesso: pd.Timestamp, seme: int = 3) -> pd.DataFrame:
    x = ore_finte(str((adesso.floor("D") - F.GIORNI_LETTI * F.GIORNO).date()), F.GIORNI_LETTI + 2, seme)
    return x[x.index - ORA <= adesso]


def test_gli_alberi_congelati_danno_le_probabilita_di_sklearn(pronto):
    cartella, _, ore = pronto
    k, X = F.carica(cartella), OV.ingredienti(ore).to_numpy()
    r = C.dopo(ore["close"].to_numpy(), 4)
    q = np.isfinite(r)
    m = O.modello().fit(X[q], (r[q] > 0).astype(float))
    p = OV.probabilita(X[-3000:], k["alberi"], 4, k["s"]["alberi"]["4"]["base"])
    assert np.abs(p - m.predict_proba(X[-3000:])[:, 1]).max() < 1e-12


def test_231_giorni_bastano(pronto):
    """Volatilità e ingredienti letti sugli ultimi 231 giorni coincidono con quelli di tutta la storia."""
    cartella, d, ore = pronto
    k, s = F.carica(cartella), S.Stato(d, "orario", ore)
    corte = ore.iloc[-F.GIORNI_LETTI * 24:]
    h, L = F.volatilita_oggi(C.raggruppa(corte, "D"), corte, k["s"]["a"], k["s"]["f"])
    p = s.passato(len(d) - 1)
    assert np.isclose(h, p["h"], rtol=2e-2) and np.isclose(L, p["L"], rtol=1e-6)
    a, b = OV.ingredienti(ore).iloc[-480:], OV.ingredienti(corte).iloc[-480:]
    assert (a - b).abs().max().max() < 2e-3


def test_il_ciclo_congelato_e_quello_del_simulatore(pronto):
    cartella, d, ore = pronto
    k, s = F.carica(cartella), S.Stato(d, "orario", ore)
    p = s.passato(len(d) - 1)
    r = slice(s.inizio, len(d))
    fase = (s.t[r] - S.GENESI).days.to_numpy()
    assert np.isclose(k["s"]["spinta_storica"], s.spinte(len(d) - 1, 5, p["g"])["storica"][0], atol=1e-6)
    v = S.spinta_ciclo(fase, s.r[r], s.h[r, p["g"]], np.array([5000, 5000 + S.ANNI4]), k["s"]["spinta_storica"])
    assert np.isclose(v[0], v[1]) and np.isclose(v[0], k["s"]["spinta_ciclo_per_fase"][5000 % S.ANNI4], atol=1e-4)


def test_previsione_completa_coerente_e_senza_futuro(pronto):
    cartella, _, _ = pronto
    k, adesso = F.carica(cartella), pd.Timestamp("2026-12-28 22:40:10", tz="UTC")
    ore = attuali(adesso)
    p0 = float(ore["close"].iloc[-1])
    f = F.emetti(ore, k, adesso, "x", adesso)
    assert pd.Timestamp(f["vale_da_utc"]) == pd.Timestamp("2026-12-28 23:00", tz="UTC") and f["prezzo_usd"] == p0
    json.dumps(f, allow_nan=False)
    assert all(abs(x["p"] - (x["v4.0"] + x["simulatore"]) / 2) < 2e-4 for g in f["tocchi"].values() for x in g.values())
    for g in F.TOCCHI:                                          # più lontano = meno probabile; più tempo = più probabile
        for m in ("p", "v4.0", "simulatore", "simulatore con il ciclo"):
            v = [f["tocchi"][str(g)][str(x)][m] for x in F.livelli(p0)]
            assert all(0 <= x <= 1 for x in v)
            sotto = [v[i] for i, x in enumerate(F.livelli(p0)) if x < p0]
            sopra = [v[i] for i, x in enumerate(F.livelli(p0)) if x > p0]
            assert sotto == sorted(sotto) and sopra == sorted(sopra, reverse=True)
    for x in (str(v) for v in F.livelli(p0)):
        s = [f["tocchi"][str(g)][x]["simulatore"] for g in F.TOCCHI]
        assert s == sorted(s)
    for x in f["chi_arriva_prima_entro_90_giorni"].values():
        assert all(abs(p["prima_su"] + p["prima_giu"] + p["nessuno"] - 1) < 2e-3 for p in x.values())
        assert all((p["prima_su"] > p["prima_giu"]) == (p0 > p["pareggio_usd"]) for p in x.values())
    for v in f["fasce_usd"].values():
        assert v["80%"][0] < v["70%"][0] < p0 < v["70%"][1] < v["80%"][1]
    # la candela in corso cambia solo il prezzo di partenza: la volatilità e il modello orario usano le ore finite
    altra = ore.copy()
    altra.iloc[-1, altra.columns.get_loc("high")] *= 3
    g = F.emetti(altra, k, adesso, "x", adesso)
    assert g["volatilita_annua"] == f["volatilita_annua"] and g["prossime_ore_piu_alto"] == f["prossime_ore_piu_alto"] and g["tocchi"] == f["tocchi"]


def test_a_ridosso_dell_ora_si_parte_da_quella_dopo(pronto):
    k, adesso = F.carica(pronto[0]), pd.Timestamp("2026-12-28 22:55:00", tz="UTC")
    assert F.emetti(attuali(adesso), k, adesso, "x", adesso)["vale_da_utc"].startswith("2026-12-29T00:00")


def test_un_file_al_giorno_mai_riscritto_ed_esiti(pronto, tmp_path):
    cartella, _, _ = pronto
    k, prima = F.carica(cartella), pd.Timestamp("2026-12-28 22:40", tz="UTC")
    lungo = ore_finte("2026-05-11", 300)
    note = F.passo(lungo[lungo.index - ORA <= prima], k, prima, "x", tmp_path, prima)
    f = tmp_path / "previsioni" / "2026-12-28.json"
    testo = f.read_text()
    assert "emessa" in note[0] and "già presente" in F.passo(lungo[lungo.index - ORA <= prima], k, prima, "y", tmp_path, prima)[0] and f.read_text() == testo
    with pytest.raises(FileExistsError):
        F.scrivi(f, {})
    x = json.loads(testo)
    # un minuto prima della fine l'esito a 1 giorno non esiste; subito dopo sì
    fine = pd.Timestamp(x["vale_da_utc"]) + F.GIORNO
    assert F.esito(x, lungo[lungo.index <= fine - ORA], 1, k["s"]) is None
    e = F.esito(x, lungo[lungo.index <= fine], 1, k["s"])
    w = lungo[(lungo.index > fine - F.GIORNO) & (lungo.index <= fine)]
    assert e["massimo_usd"] == w["high"].max() and e["minimo_usd"] == w["low"].min()
    e = F.esito(x, lungo[lungo.index <= fine + 89 * F.GIORNO], 90, k["s"]) if lungo.index[-1] >= fine + 89 * F.GIORNO else None
    assert e is None or set(e["chi_e_arrivato_prima"]) == set(x["chi_arriva_prima_entro_90_giorni"])
    dopo = fine + 9 * ORA                                       # il giorno dopo: esito a 1 giorno e una giornata intera di ore solo se è finita
    F.passo(lungo[(lungo.index - ORA <= dopo) & (lungo.index > dopo.floor("D") - F.GIORNI_LETTI * F.GIORNO)], k, dopo, "x", tmp_path, dopo)
    assert (tmp_path / "esiti" / "2026-12-28_001.json").exists() and not (tmp_path / "esiti" / "2026-12-28_003.json").exists()
    assert (tmp_path / "ore" / "2026-12-29.json").exists() and not (tmp_path / "ore" / "2026-12-30.json").exists()
    z = json.loads((tmp_path / "ore" / "2026-12-29.json").read_text())
    assert z["1h"]["ore"] == 24 and 0 <= z["1h"]["azzeccate"] <= 24
    assert "Chi arriva prima" in (tmp_path / "ULTIMA.md").read_text()


def test_ordine_di_arrivo():
    w = pd.DataFrame({"high": [101.0, 111, 100], "low": [99.0, 100, 89]})
    assert F.arrivo(w, 90, 110) == "prima_su" and F.arrivo(w, 99, 110) == "prima_giu" and F.arrivo(w, 80, 120) == "nessuno"
    assert F.arrivo(pd.DataFrame({"high": [120.0], "low": [80.0]}), 90, 110) == "ordine_non_osservabile"


def test_niente_prezzi_messi_da_parte_e_niente_buchi():
    with pytest.raises(ValueError, match="messi da parte"):
        F.scarica(pd.Timestamp("2026-12-20", tz="UTC"))
    adesso = pd.Timestamp("2026-12-28 22:40", tz="UTC")
    x = attuali(adesso)
    grezzo = x.reset_index(drop=True).assign(timestamp=((x.index - ORA).as_unit("s").asi8).astype(str))
    pd.testing.assert_frame_equal(F.candele(grezzo, adesso), x, check_freq=False)
    with pytest.raises(ValueError, match="mancanti"):
        F.candele(grezzo.drop(index=50), adesso)


def test_specifica_manomessa(pronto, tmp_path):
    import shutil
    for f in pronto[0].iterdir():
        if f.is_file():
            shutil.copy(f, tmp_path)
    (tmp_path / F.FORME.name).write_text("massimo,minimo,chiusura,varianza\n0,0,0,1\n")
    with pytest.raises(ValueError, match="è cambiato"):
        F.carica(tmp_path)


def test_livelli_e_gare_seguono_il_prezzo():
    assert F.livelli(48600.0) == [40000, 45000, 50000, 55000, 60000] and F.gare(48600.0) == [(45000, 50000), *F.GARE]
    assert F.livelli(50000.0) == [40000, 45000, 55000, 60000]
    assert F.gare(72300.0) == [(70000, 75000)] and set(F.LIVELLI) < set(F.livelli(72300.0)) and max(F.livelli(72300.0)) == 90000


def test_le_fasce_delle_prossime_ore_usano_solo_il_passato():
    import fasce_ore as FO
    g = np.random.default_rng(3)
    t = pd.date_range("2015-01-01 01:00", "2019-12-31 23:00", freq="h", tz="UTC")
    c = pd.Series(100 * np.exp(np.cumsum(0.004 * g.standard_t(5, len(t)))), t)
    d = FO.prova(c, range(2018, 2020)).query("anno == 'tutti'")
    assert d["dentro_70%"].between(0.67, 0.73).all() and d["dentro_90%"].between(0.88, 0.92).all()
    fine = pd.Timestamp("2018-01-01", tz="UTC")
    dopo = c.where(c.index <= fine, c * 5)                       # il futuro cambia, i quantili no
    assert all(FO.quantili(c, h, fine) == FO.quantili(dopo, h, fine) for h in FO.ORIZZONTI)
    k = t.get_loc(fine)
    assert FO.volatilita(c).iloc[:k + 1].equals(FO.volatilita(dopo).iloc[:k + 1])
    f = FO.adesso(c, c, 200.0)
    assert all(q["90%"][0] < q["70%"][0] < 200 < q["70%"][1] < q["90%"][1] for q in f.values())
