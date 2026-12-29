"""V9: il conto del budget è giusto, nessuna regola guarda avanti, la fortuna si misura come dichiarato."""

import itertools
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "v9"))
import giorni as G  # noqa: E402  (imposta i percorsi)
import altre_idee as I  # noqa: E402
import budget  # noqa: E402
import conto as M  # noqa: E402
import contesto as X  # noqa: E402
import famosi  # noqa: E402
import fonti as FO  # noqa: E402
import giudice as J  # noqa: E402
import notizie as N  # noqa: E402
import oggi_budget as oggi  # noqa: E402
import portafogli as PF  # noqa: E402
import pronostici as Q  # noqa: E402
import rapporto  # noqa: E402
import scommesse as W  # noqa: E402
import tutti_i_budget as E  # noqa: E402
import uno_per_uno  # noqa: E402
import uso_reale as U  # noqa: E402

B, F, COSTO = G.B, np.float32, 0.001
PUBBLICATE = pd.read_csv(G.BASE / "regole_budget.csv")
GIORNI = 7 * 120                                                               # storia corta: basta a provare tutto


def contesti() -> list[str]:
    q = PUBBLICATE[PUBBLICATE["tipo"] == "contesto"].sort_values("j1")
    return [f"{g}: {n}" for g, n in zip(q["gruppo"], q["nome"])]


@pytest.fixture(scope="module")
def prova():
    """Mercato, contesto e metodi inventati: chi compra e vende, chi solo compra, chi lavora anche dentro la giornata, chi ha posizioni a metà."""
    g = np.random.default_rng(5)
    t = pd.date_range("2020-06-01", periods=GIORNI, freq="D", tz="UTC")
    r = 0.035 * g.standard_t(4, GIORNI) / 1.4 + 0.001
    s = np.stack([np.repeat(g.choice([-1, 0, 1], GIORNI // 5 + 1), 5)[:GIORNI], (g.random(GIORNI) < 0.6) * 1.0, np.repeat(g.uniform(-1, 1, GIORNI // 9 + 1), 9)[:GIORNI], g.choice([-1, 1], GIORNI)], 1)
    d = {"g": s * r[:, None], "x": s.copy(), "u": np.zeros_like(s), "s": s.copy(), "e": s.copy()}
    dentro = g.random(GIORNI) < 0.3                                            # l'ultimo metodo a volte chiude durante la giornata
    d["g"][dentro, 3] *= 0.4
    d["x"][dentro, 3] *= 0.5
    d["u"][dentro, 3], d["e"][dentro, 3] = 1, 0
    R = budget.elenco(contesti())
    J_ = len(contesti())
    return {"d": {k: v.astype(F) for k, v in d.items()}, "R": R, "contesto": (g.random((GIORNI, J_)).astype(F), g.random((GIORNI, J_)).astype(F)), "calendario": X.calendario(t),
            "climi": np.column_stack([g.integers(0, 4, GIORNI), g.integers(0, 3, GIORNI), g.integers(0, 3, GIORNI), np.arange(GIORNI) % 7]).astype(np.int32), "lato": np.array([0, 1, 0, 0], F)}


def corri(p, d=None, **k):
    return M.corri(p["d"] if d is None else d, p["R"], k.get("contesto", p["contesto"]), p["calendario"], k.get("climi", p["climi"]), COSTO, p["lato"], k.get("tratto"))


def test_le_regole_sono_quelle_pubblicate():
    R = budget.elenco(contesti())
    budget.controlla(R, len(contesti()))
    assert len(R) == len(PUBBLICATE) == 164 and list(R["nome"]) == list(PUBBLICATE["nome"])
    assert [M.TIPI[k] for k in R["tipo"]] == list(PUBBLICATE["tipo"])
    np.testing.assert_allclose(R[["a", "b", "k", "j1", "j2"]], PUBBLICATE[["a", "b", "k", "j1", "j2"]])


@pytest.mark.parametrize("m", range(4))
def test_il_motore_fa_gli_stessi_conti_della_versione_lenta(prova, m):
    A, Be, K, _ = corri(prova)
    a, b, k = M.semplice({c: v[:, m] for c, v in prova["d"].items()}, prova["R"], prova["contesto"], prova["calendario"], prova["climi"], COSTO, float(prova["lato"][m]))
    for nome, veloce, lento in (("guadagno", A, a), ("esposizione", Be, b), ("cambi", K, k)):
        scarto = np.abs(veloce[:, :, m] - lento).max(1)
        assert scarto.max() < 2e-3, (nome, prova["R"]["nome"].iloc[int(scarto.argmax())], scarto.max())


def test_chi_perde_tutto_non_rompe_il_conto(prova):
    """200 cambi al giorno mangiano il 20% del capitale ogni giorno: dopo due anni resta meno del numero più piccolo che si può scrivere. Le settimane restano comunque quelle giuste."""
    d = {k: v[:, 1:2].copy() for k, v in prova["d"].items()}
    d["u"][:] = 200 * (d["s"] != 0)
    A, Be, K, _ = corri(prova | {"lato": np.array([1.0], F)}, d)
    a, b, _ = M.semplice({c: v[:, 0] for c, v in d.items()}, prova["R"], prova["contesto"], prova["calendario"], prova["climi"], COSTO, 1.0)
    assert np.isfinite(A).all() and np.isfinite(Be).all() and np.isfinite(K).all()
    assert np.log1p(a[0].astype(float)).sum() < -95                            # il capitale vero è sotto 1e-41
    resta = (np.cumprod(1 + a.astype(float), axis=1) > 1e-25).all(0)           # finché a tutte le regole resta un capitale, il conto è lo stesso della versione lenta
    assert 40 < resta.sum() < len(resta)
    np.testing.assert_allclose(A[:, resta, 0], a[:, resta], atol=2e-3)


def test_le_quote_scritte_sono_quelle_del_conto(prova):
    """Il budget di ogni giorno, rimesso nel conto a mano, dà gli stessi guadagni, la stessa esposizione e gli stessi cambi."""
    d = {k: v.astype(float) for k, v in prova["d"].items()}
    T, n = d["g"].shape
    q = np.full((len(prova["R"]), T, n), np.nan, F)
    A, Be, K, _ = M.corri(prova["d"], prova["R"], prova["contesto"], prova["calendario"], prova["climi"], COSTO, prova["lato"], quote=q)
    assert np.isfinite(q).all() and q.min() >= 0 and q.max() <= 1
    ieri = np.concatenate([np.zeros_like(q[:, :1]), q[:, :-1] * d["e"][:-1]], axis=1)
    cambi = np.abs(q * d["s"] - ieri) + q * d["u"]
    cresce = np.maximum(0.05, 1 + q * d["g"] - COSTO * cambi)
    a_settimane = lambda x: x.reshape(len(q), T // 7, 7, n)  # noqa: E731
    np.testing.assert_allclose(A, a_settimane(cresce).prod(2) - 1, atol=3e-5)
    np.testing.assert_allclose(Be, a_settimane(q * d["x"]).sum(2), atol=1e-4)
    np.testing.assert_allclose(K, a_settimane(cambi).sum(2), atol=1e-4)


def test_chi_non_investe_resta_fermo_e_non_va_in_positivo(prova):
    """Con budget zero il capitale resta uguale all'ultima cifra: dopo anni di arrotondamenti non deve sembrare un guadagno."""
    A, Be, K, _ = corri(prova)
    vuote = (Be == 0) & (K == 0)
    assert vuote.any() and (A[vuote] == 0).all()


def test_un_conto_fatto_a_mano():
    """10.000 euro, budget fisso del 25%, compra e tiene: +10% il primo giorno, −10% il secondo, poi fermo."""
    T = 28
    r = np.zeros(T)
    r[:2] = 0.10, -0.10
    s = np.zeros((T, 1))
    s[:3] = 1
    d = {"g": s * r[:, None], "x": s, "u": 0 * s, "s": s, "e": s}
    R = budget.elenco(contesti())
    z = np.zeros((T, len(contesti())), F)
    A, _, K, C = M.corri(d, R, (z, z), (np.zeros(T, np.uint8), np.zeros(T, np.uint8)), np.zeros((T, 4), np.int32), COSTO)
    i = list(R["nome"]).index("fissa 25%")
    atteso = (1 + 0.25 * 0.10 - COSTO * 0.25) * (1 - 0.25 * 0.10) * (1 - COSTO * 0.25) - 1
    assert A[i, 0, 0] == pytest.approx(atteso, abs=1e-6) and np.abs(A[i, 1:]).max() == 0
    assert K[i, 0, 0] == pytest.approx(0.5) and C[i, 0, 0] == pytest.approx(0.75)


def test_nessuna_regola_guarda_avanti(prova):
    """Se cambia il futuro (metodi, contesto e climi dalla settimana 70), le settimane prima restano identiche. E dopo cambiano: la prova sa accorgersene."""
    q, g = 70, np.random.default_rng(6)
    vero = corri(prova)[:3]
    d = {k: v.copy() for k, v in prova["d"].items()}
    c = [v.copy() for v in prova["contesto"]]
    climi = prova["climi"].copy()
    for v in (*d.values(), *c, climi):
        v[q * 7:] = v[q * 7:][g.permutation(GIORNI - q * 7)]
    falso = corri(prova, d, contesto=tuple(c), climi=climi)[:3]
    for x, y in zip(vero, falso):
        np.testing.assert_array_equal(x[:, :q], y[:, :q])
        assert np.abs(x[:, q:] - y[:, q:]).max() > 1e-3


def test_se_una_regola_barasse_si_vedrebbe(prova):
    """Errore messo apposta: se il contesto di oggi conoscesse il segno di oggi, il guadagno esploderebbe."""
    r = prova["d"]["g"][:, 1] / np.where(prova["d"]["s"][:, 1] == 0, 1, prova["d"]["s"][:, 1])
    i = int(np.flatnonzero(prova["R"]["tipo"] == M.TIPI.index("contesto"))[0])
    spia = tuple(np.repeat(((r > 0) if k == 0 else (r < 0)).astype(F)[:, None], len(contesti()), 1) for k in range(2))
    onesto, baro = (np.log1p(corri(prova, contesto=c)[0][i, :, 1]).sum() for c in (prova["contesto"], spia))
    assert baro > onesto + 3


def test_periodi_e_punteggi(prova):
    A, Be, K, C = corri(prova, tratto=np.repeat([0, 1, 2], [40 * 7, 50 * 7, 30 * 7]))
    pezzi, mu = [(0, 40), (40, 90), (90, 120)], 0.0007
    o = M.periodo(M.tratti(A, Be, K, pezzi, COSTO, (0.0, COSTO)), slice(1, 3), mu, COSTO)
    a, b, k = (v[:, 40:].astype(float) for v in (A, Be, K))
    w = np.cumprod(1 + a, axis=1)
    np.testing.assert_allclose(o["cresce"][0], w[:, -1], rtol=1e-3)
    np.testing.assert_allclose(o["cresce"][1], np.prod(1 + a + COSTO * k, axis=1), rtol=1e-3)                                # senza costi
    np.testing.assert_allclose(o["caduta"], (w / np.maximum(1, np.maximum.accumulate(w, axis=1)) - 1).min(1).clip(max=0), atol=2e-3)
    e = a + COSTO * k - mu * b
    q = (e ** 2).sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        t = np.where(q > 2e-8, (e.sum(1) - COSTO * k.sum(1)) / np.sqrt(q), 0)      # con budget quasi nulli il punteggio non ha senso: vale zero
    np.testing.assert_allclose(np.where(q > 2e-8, np.nan_to_num(o["t"]), 0), t, atol=5e-3)
    x = np.abs(prova["d"]["x"])
    assert C[0].sum(0) == pytest.approx(x.sum(0), rel=1e-4)                                                                    # regola 0: budget fisso al 100%


def test_mercati_a_segni_casuali(prova):
    A, Be, K, _ = corri(prova)
    caso = M.Caso([(0, 120), (33, 101)], [0.001, 0.0004], 120, mondi=40)
    for j, (a, z, mu) in enumerate(((0, 120, 0.001), (33, 101, 0.0004))):
        e = (A - mu * Be)[:, a:z].astype(float)
        q = (e ** 2).sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            t = np.where(q > 1e-8, np.einsum("wt,rtm->wrm", caso.segni[:, a:z], e) / np.sqrt(q), 0)
        np.testing.assert_allclose(caso.massimi(A, Be)[j], t.max((1, 2)), atol=2e-3)


def test_chi_era_in_testa(prova):
    A, Be, K, _ = corri(prova)
    fin, mu = np.array([[0, 60], [47, 73]]), np.array([0.001, -0.0002])
    chi, v = M.scorri(A, Be, K, fin, mu, COSTO, np.array([[0.1, 0.8], [0.05, 1.0]], F))
    attesi = 0
    for f, (a, z) in enumerate(fin):
        l, e = np.log1p(A[:, a:z].astype(float)).sum(1), (A + COSTO * K - mu[f] * Be)[:, a:z].astype(float)
        with np.errstate(invalid="ignore", divide="ignore"):
            t = np.nan_to_num((e.sum(1) - COSTO * K[:, a:z].sum(1)) / np.sqrt((e ** 2).sum(1)), nan=-99)
        for c, (x, s) in enumerate(((l, (0.1, 0.05)[f]), (t, (0.8, 1.0)[f]))):
            q = (chi[:, 0] == f) & (chi[:, 1] == c)
            np.testing.assert_allclose(v[q], x[chi[q, 2], chi[q, 3]], atol=2e-3)
            attesi += int((x > s + 2e-3).sum())
    assert len(v) >= attesi > 0


def test_le_probabilita_diventano_posizioni_senza_guardare_avanti():
    g = np.random.default_rng(8)
    n, h, taglio = 900, 7, 600
    c = 100 * np.exp(np.cumsum(np.r_[0, 0.03 * g.standard_normal(n)]))
    P = np.clip(0.5 + 0.1 * g.standard_normal((n, 3)), 0.02, 0.98)
    S, vol = np.full((n, 3), 0.52), np.full(n, 0.03)
    P2, c2 = P.copy(), c.copy()
    P2[taglio:] = 1 - P2[taglio:]
    c2[taglio + 1:] = c2[taglio + 1:][::-1]
    uno, due = (dict(Q.modi(p, S, h, vol, k)) for p, k in ((P, c), (P2, c2)))
    assert list(uno) == list(Q.MODI) and len(uno) == 16
    for k in uno:
        np.testing.assert_allclose(uno[k][:taglio], due[k][:taglio], atol=1e-6)
        assert np.abs(uno[k]).max() <= 1
    x = np.where(P[:, 0] > 0.5, 1, -1)                                         # ogni giorno si decide su un settimo del budget e lo si tiene sette giorni
    assert uno[Q.MODI[0]][50, 0] == pytest.approx(x[44:51].mean(), abs=1e-6)


def test_le_scommesse_ora_per_ora():
    g = np.random.default_rng(9)
    t = pd.date_range(B.DA, B.FINE, freq="h").as_unit("ns")
    c = 20000 * np.exp(np.cumsum(0.012 * g.standard_normal(len(t))))
    o = np.r_[c[0], c[:-1]] * np.where(g.random(len(t)) < 0.01, np.exp(0.05 * g.standard_normal(len(t))), 1)                # ogni tanto un buco tra una candela e l'altra
    ore = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.01, "low": np.minimum(o, c) / 1.01, "close": c}, t)

    class Finto:
        pass
    b = Finto()
    b.ore = ore
    giu, su, giorni = -0.06, 0.09, 20
    q = np.where(g.random(G.T) < 0.5, g.choice([-1, 1, 0.5], G.T), 0).astype(F)
    x = W.simula(q, W.Uscite(b, giu, su, giorni))
    H, L, O, C = (ore[k].to_numpy() for k in ("high", "low", "open", "close"))
    y = {k: np.zeros(G.T) for k in "gxuse"}
    d = 0
    while d < G.T:
        if q[d] == 0:
            d += 1
            continue
        v, alto, basso, k, chiusa = float(q[d]), C[d * 24] * (1 + su), C[d * 24] * (1 + giu), 0, False
        while not chiusa and d + k < G.T and k < giorni:
            j = d + k
            y["s"][j] = v
            for i in range(24):
                n = j * 24 + 1 + i
                a, z = H[n] >= alto, L[n] <= basso
                if a or z:
                    p = (basso if v > 0 else alto) if a and z else alto if a else basso
                    p = max(p, O[n]) if p == alto and O[n] > alto else min(p, O[n]) if p == basso and O[n] < basso else p
                    y["g"][j], y["x"][j], y["u"][j], chiusa = v * (p / C[j * 24] - 1), v * (i + 0.5) / 24, abs(v), True
                    break
            else:
                y["g"][j], y["x"][j], y["e"][j] = v * (C[(j + 1) * 24] / C[j * 24] - 1), v, v
            k += 1
        d += k
    for k in y:
        np.testing.assert_allclose(x[k], y[k], atol=1e-5)


def test_vantaggio_e_kelly():
    a, b = 0.10, 0.20                                                          # il caso dice 1/3
    p = np.array([1 / 3, 0.40, 0.28])
    x = W.letture(p, np.full(3, 0.35), -a, b)
    assert x["qualunque vantaggio"].tolist() == [0, 1, -1] or abs(p[0] - a / (a + b)) < 1e-12
    assert x["vantaggio oltre 5 punti"][1:].tolist() == [1, -1]
    assert x["un quarto di Kelly"][1] == pytest.approx((0.40 / a - 0.60 / b) / 4) and x["un quarto di Kelly"][2] == pytest.approx((0.28 / a - 0.72 / b) / 4)
    assert x["rispetto al solito"].tolist() == [-1, 1, -1]


def test_le_notizie_valgono_da_quando_si_leggono(tmp_path):
    assert N.giorno(pd.Series(pd.to_datetime(["2024-03-01 22:59", "2024-03-01 23:01"], utc=True))).dt.day.tolist() == [1, 2]      # dopo le 23:00 conta per il giorno dopo
    d = pd.DataFrame({"voce": [1.0, 2.0, 3.0]}, index=pd.date_range("2024-03-01", periods=3, freq="D"))
    N.scrivi(d, N.G1, tmp_path, "x.csv")
    z = pd.read_csv(tmp_path / "x.csv")
    assert z["available_at"].tolist() == ["2024-03-02T00:00:00Z", "2024-03-03T00:00:00Z", "2024-03-04T00:00:00Z"]
    t = pd.date_range("2024-02-29", periods=6, freq="D", tz="UTC").as_unit("ns")
    v = N.X.nota(q := N.X.tabella("x.csv", tmp_path), q["voce"], t, 21 * N.G1)
    assert np.isnan(v[:2]).all() and v[2:5].tolist() == [1, 2, 3]


def test_portafogli_e_giudice_guardano_solo_il_passato():
    g = np.random.default_rng(10)
    S = np.repeat(g.choice([-1, 0, 1], (G.T // 7, 150)), 7, axis=0).astype(F)
    r = (0.03 * g.standard_normal(G.T)).astype(F)
    taglio = PF.PRIMA + 40 * PF.OGNI
    r2 = r.copy()
    r2[taglio:] = -r2[taglio:]
    w = PF.pesi(PF.netti(S, r)[:400].astype(float))
    assert all(x.min() >= 0 and (abs(x.sum() - 1) < 1e-6 or x.sum() == 0) for x in w.values()) and np.count_nonzero(w["i primi 10"]) <= 10
    vecchie, PF.MEMORIE = PF.MEMORIE, {"90 giorni": 90}
    try:
        (_, uno), (_, due) = (PF._portafogli(("prova", S, x)) for x in (r, r2))
    finally:
        PF.MEMORIE = vecchie
    for k in uno:
        np.testing.assert_allclose(uno[k][:taglio], due[k][:taglio], atol=1e-6)
    assert any(np.abs(uno[k][taglio + 60:] - due[k][taglio + 60:]).max() > 0.01 for k in uno)
    a, b = (J.passato({"g": S * x[:, None], "x": S, "u": 0 * S, "s": S, "e": S}) for x in (r, r2))
    for k in a:
        np.testing.assert_allclose(a[k][:taglio + 1], b[k][:taglio + 1], atol=1e-5)


def test_niente_sosia_e_chi_si_segue():
    g = np.random.default_rng(11)
    x = g.standard_normal((3, 60))
    X_ = np.stack([x[0], x[0] + 0.1 * x[1], x[1], x[2]])
    assert U.diversi(X_, 3) == [0, 2, 3]


def test_versioni_e_versi():
    S = np.array([[100, 50, -100], [-100, 0, 0]] * 3, np.int8)
    f = FO.Stati(S, pd.DataFrame({"famiglia": ["a", "a", "b"], "nome": ["uno", "due", "tre"]}), np.array([0.1, -0.1] * 3))
    chi = [(f.nome(i), int(f.v[i]), int(f.z[i])) for i in range(len(f))]
    assert chi == [("uno", v, z) for v, z in itertools.product(range(3), range(2))] + [("due", 1, 0), ("due", 1, 1), ("tre", 2, 0), ("tre", 2, 1)]      # chi non vende mai ha una versione sola
    d, lato = f.blocco(np.arange(len(f)))
    assert d["s"][:2, 0].tolist() == [1, -1] and d["s"][:2, 1].tolist() == [-1, 1] and d["s"][:2, 2].tolist() == [1, 0]
    np.testing.assert_allclose(d["g"][:, 1], -d["g"][:, 0])
    assert lato.tolist() == [0, 0, 1, -1, -1, 1, 1, -1, -1, 1]


def test_quali_regole_guardano_solo_il_metodo():
    """Nessuna idea sul mercato, nessuna notizia, nessuna sorte: nemmeno dentro le regole fatte di altre regole."""
    R = budget.elenco(contesti())
    v = budget.solo_metodo(R)
    da_solo = R["gruppo"].isin(("fissa", "probabilità", "ultimi risultati", "rischio", "giocata", "climi"))
    assert v[da_solo].all() and not v[R["gruppo"].isin(("mercato", "probabilità dei modelli", "notizie e sentiment", "a caso"))].any()
    assert set(R["nome"][v & ~da_solo]) == {"in proporzione a quanto è sicuro il guadagno passato, tutto il passato, solo spostamenti di oltre 20 punti", "mezzo Kelly, tutto il passato, solo spostamenti di oltre 20 punti",
                                            "media delle regole: probabilità", "media delle regole: ultimi risultati"}


def test_le_somme_per_famiglia_sono_giuste():
    """Quote, medie, scelte fatte sul passato, migliori e chi era in testa: rifatti qui nel modo più semplice, metodo per metodo."""
    g = np.random.default_rng(12)
    t = pd.date_range(B.DA, periods=G.T, freq="D")
    r = 0.03 * g.standard_t(5, G.T) + 0.0005
    S = (100 * np.repeat(g.choice([-1, 0, 1], (G.T // 7, 5)), 7, axis=0)).astype(np.int8)
    f = FO.Stati(S, pd.DataFrame({"famiglia": ["una"] * 5, "nome": list("abcde")}), r)
    J_ = len(contesti())
    R = budget.elenco(contesti())
    mu = {p: float(r[E.settimane(p).start * 7:E.settimane(p).stop * 7].mean()) for p in (*E.PERIODI, *E.SOLO_PRIMA)}
    fin = E.finestre()
    imp = {"R": R, "contesto": (g.random((G.T, J_)).astype(F), g.random((G.T, J_)).astype(F)), "climi": np.zeros((G.T, 4), np.int32), "calendario": X.calendario(t), "tratto": E.tratto_del_giorno(), "mu": mu, "tenere": dict.fromkeys(E.PERIODI, 1.2), "cassa": dict.fromkeys(E.PERIODI, 1.05),
           "fin": fin, "mu_fin": np.array([r[a * 7:z * 7].mean() for a, z in fin]), "caso": M.Caso([(E.settimane(p).start, E.settimane(p).stop) for p in E.PROVE], [mu[p] for p in E.PROVE], B.SETTIMANE, mondi=20), "scelta": (R["gruppo"] != "a caso").to_numpy(), "pure": budget.solo_metodo(R)}
    i = np.arange(len(f))
    E._g.clear()
    E._g.update(imp, fonte=f)
    _, o, (tutte, _) = E.lavora(("una", i))
    d, lato = f.blocco(i)
    A, Be, K, C = (x.astype(float) for x in M.corri(d, R, imp["contesto"], imp["calendario"], imp["climi"], COSTO, lato, imp["tratto"]))
    cresce, abil, vive = {}, {}, {}
    for j, p in enumerate((*E.PERIODI, *E.SOLO_PRIMA)):
        z = E.settimane(p)
        a, b, k = (x[:, z] for x in (A, Be, K))
        w = np.cumprod(1 + a, axis=1)
        e = a + COSTO * k - mu[p] * b
        q = (e ** 2).sum(1)
        cresce[p], vive[p] = w[:, -1], np.abs(d["x"][z.start * 7:z.stop * 7]).sum(0) > 0
        abil[p] = np.where(q > 1e-8, (a - mu[p] * b).sum(1) / np.sqrt(np.maximum(q, 1e-12)), 0)      # con budget quasi nulli il punteggio vale zero
        netta = ~((q > 3e-9) & (q < 3e-8)).any(1)                              # le regole con un metodo proprio sul confine non si confrontano
        if p in E.SOLO_PRIMA:
            continue
        v, giorni = vive[p], 7 * (z.stop - z.start)
        assert o.n[j] == v.sum()
        for conto, soglia in ((o.su[0, :, j], 1), (o.batte[:, j], 1.2), (o.oltre[:, j], 1.05)):       # chi sta a un milionesimo dalla soglia può cadere da una parte o dall'altra
            assert (((w[:, -1] > soglia + 2e-5) & v).sum(1) <= conto).all() and (conto <= ((w[:, -1] > soglia - 2e-5) & v).sum(1)).all()
        fermo = ((np.abs(w[:, -1] - 1) <= 1e-6) & v).sum(1)
        assert (np.abs(o.fermi[:, j] - fermo) <= 1).all()
        assert (np.abs(o.salvati[:, j] - ((w[:, -1] > 1) & (w[0, -1] <= 1) & v).sum(1)) <= 1).all() and o.salvati[0, j] == 0
        np.testing.assert_allclose(o.somme["log"][:, j], np.log(w[:, -1])[:, v].sum(1), atol=0.02)
        np.testing.assert_allclose(o.somme["caduta"][:, j], (w / np.maximum(1, np.maximum.accumulate(w, axis=1)) - 1).min(1)[:, v].sum(1), atol=0.02)
        np.testing.assert_allclose(o.somme["cambi"][:, j], k.sum(1)[:, v].sum(1) * 365 / giorni, rtol=1e-3, atol=1e-3)
        np.testing.assert_allclose(o.somme["dt"][netta, j], (abil[p] - abil[p][0])[netta][:, v].sum(1), atol=0.08)
        assert netta.mean() > 0.9
        assert o.casse[:, j].sum() == v.sum() * len(R)
    np.testing.assert_allclose(o.somme["capitale"][:, -1], C.sum(1)[:, vive["otto anni"]].sum(1) / G.T, rtol=1e-3, atol=1e-4)
    ok = np.flatnonzero(imp["scelta"])
    pure = np.flatnonzero(imp["pure"])
    for j, (prima, dopo) in enumerate(E.SCELTE):                               # la regola migliore fino al 2022 (o al 2023), e come va dopo: tra tutte, e tra quelle che guardano solo il metodo
        v = np.flatnonzero(vive[prima] & vive[dopo])
        for k, (chi, conto) in enumerate(((ok, cresce), (ok, abil), (pure, cresce), (pure, abil))):
            scelta = chi[conto[prima][chi].argmax(0)]
            assert o.scelte["n"][j, k + 1] == len(v) and abs(o.scelte["su"][j, k + 1] - sum(cresce[dopo][scelta[m], m] > 1 + 1e-6 for m in v)) <= k % 2      # per abilità i pari merito si spezzano in modo diverso
            q = {c: o.scelte[c][j, k + 1] for c in ("salvati", "persi", "su")}
            assert q["su"] == o.scelte["su"][j, 0] + q["salvati"] - q["persi"]
            assert o.quali[j, k].sum() == len(v) and (k % 2 or all(o.quali[j, k, q] == sum(scelta[v] == q) for q in np.unique(scelta[v])))
        assert list(o.con_senno[j]) == [sum((cresce[dopo][chi, m] > 1 + 1e-6).any() for m in v) for chi in (ok, pure)]
    alto = o.cima["dal 2024", "guadagno"][0]
    assert alto[0] == pytest.approx(cresce["dal 2024"][ok].max(), rel=1e-4) and cresce["dal 2024"][int(alto[2]), int(alto[1])] == pytest.approx(alto[0], rel=1e-4)
    chi, valori = tutte                                                        # chi era in testa all'ultimo giro, guardando tutto il passato, per guadagno
    q = (chi[:, 0] == len(fin) - 1) & (chi[:, 1] == 0)
    assert np.exp(valori[q].max()) == pytest.approx(np.prod(1 + A[ok, :fin[-1, 1]], axis=1).max(), rel=1e-3)


def test_regole_divise_per_quante_volte_si_opera():
    """Una famiglia che opera poco e una che opera molto finiscono in righe diverse; le medie sono tra famiglie, non tra metodi; quelle troppo piccole restano fuori."""
    R, k = budget.elenco(contesti()), len(rapporto.P)
    a_caso = (R["gruppo"] == "a caso").to_numpy()

    def conto(n, cambi, su, dt):
        z = np.full((len(R), k), float(n))
        return types.SimpleNamespace(n=np.full(k, n), su=np.stack([z * su] * 3), somme={"cambi": z * cambi, "t": z * -1.0, "dt": z * np.where(a_caso, 0.0, dt)[:, None]})

    vuote = {f: {"famiglie": {"x": conto(100, 10, 0.4, 0.0)}} for f in rapporto.CASO}
    d = rapporto.cambi_e_regole({**vuote, "semplici": {"famiglie": {"piano": conto(50, 12, 0.5, 0.1), "piano, tanti": conto(5000, 24, 0.3, 0.3), "svelta": conto(80, 600, 0.1, 2.0), "minuscola": conto(3, 600, 1.0, 9.0)}}}, R)
    x = d[(d["periodo"] == "dal 2023") & (d["chi"] == "metodi veri")].set_index("cambi_all_anno")
    assert list(x.index) == ["fino a 25", "oltre 250"] and list(x["famiglie"]) == [2, 1] and list(x["metodi"]) == [5050, 80]
    assert x.loc["fino a 25", "in_positivo_budget_100"] == pytest.approx(0.4) and x.loc["fino a 25", "abilita_in_piu: probabilità"] == pytest.approx(0.2)
    assert x.loc["oltre 250", "abilita_in_piu: probabilità"] == pytest.approx(2.0) and x["abilita_in_piu: a caso"].eq(0).all()


def test_il_controllo_sui_budget_vede_chi_sa_il_futuro_e_non_premia_il_caso():
    """Su chi tiene Bitcoin: una regola che conosce già la settimana deve risultare non fortuna anche contando le altre 163; con contesti a caso quasi nessun'altra deve passare."""
    g = np.random.default_rng(3)
    t = pd.date_range(B.DA, periods=G.T, freq="D")
    r = 0.03 * g.standard_t(5, G.T)
    J_ = len(contesti())
    R = budget.elenco(contesti())
    c = np.repeat(g.random((B.SETTIMANE, J_)), 7, axis=0).astype(F)
    spia = int(np.flatnonzero(R["tipo"] == M.TIPI.index("contesto"))[0])
    c[:, R["j1"].iloc[spia]] = np.repeat(r.reshape(-1, 7).sum(1) > 0, 7)
    b = types.SimpleNamespace(r={"1d": r})
    g_ = {"R": R, "contesto": (c, c), "climi": np.zeros((G.T, 4), np.int32), "calendario": X.calendario(t), "tratto": E.tratto_del_giorno()}
    o = rapporto.aiuto(b, g_, np.ones(G.T), 1.0, mondi=200, blocco=100)
    for k in ("segni girati", "budget spostati"):
        assert o[f"p {k}, 164 regole otto anni"].iloc[spia] < 0.01 and o[f"p {k} otto anni"].iloc[0] == 1
        altre = (o[f"p {k}, 164 regole otto anni"] < 0.05).to_numpy() & (R["gruppo"] == "mercato").to_numpy() & (np.arange(len(R)) != spia)
        assert altre.sum() <= 1
    misure = rapporto.tutte_le_regole(b, g_, np.ones(G.T))["abilità otto anni"].fillna(0)
    np.testing.assert_allclose(o["abilità aggiunta otto anni"], misure - misure.iloc[0], atol=0.02)


def test_ogni_metodo_si_conta_una_volta_sola(monkeypatch):
    """I lavori coprono tutti i metodi, senza ripeterne, e non si portano dietro l'elenco intero."""
    f = FO.Fonte()
    f.fam, f.tipo, f.famiglie = np.repeat([0, 1], [5000, 300]).astype(np.int16), np.zeros(5300, np.int8), ["una", "due"]
    visti = []

    class Finta:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def map(self, _, lavori):
            visti.extend(lavori)
            return []
    monkeypatch.setattr(E, "ProcessPoolExecutor", Finta)
    E.conta(f, {}, dico=lambda *a, **k: None)
    assert sorted(np.concatenate([i for _, i in visti]).tolist()) == list(range(5300))
    assert all(i.base is None for _, i in visti) and {k for k, _ in visti} == {"una", "due"}


def test_periodi_dichiarati():
    t = pd.date_range(B.DA, periods=G.T, freq="D")
    inizio = {k: t[E.settimane(k).start * 7].strftime("%Y-%m-%d") for k in E.PERIODI}
    assert inizio["dal 2023"] == "2023-01-02" and inizio["dal 2024"] == "2024-01-01" and inizio["dall'elezione di Trump"] == "2024-11-11" and inizio["da Trump in carica"] == "2025-01-20"
    assert t[-1] == pd.Timestamp("2025-12-07", tz="UTC") and all(E.settimane(k).stop == B.SETTIMANE for k in ("dal 2023", "dal 2024", "da Trump in carica", "otto anni"))


def test_accumulo_fatto_a_mano():
    """100 euro al mese per tre mesi. Subito: 1 BTC a 100, 2 a 50, 0,5 a 200, tolto lo 0,10%. Chi aspetta il secondo mese ne compra 4 a 50 e tiene da parte gli ultimi 100."""
    quote = np.array([[1, 0], [1, 1], [1, 0.0]])
    vale, ferma = I.accumula(quote, np.array([1.0, 0.5, 2.0]), 4.0)
    assert np.allclose(vale, [(1 + 2 + 0.5) * 0.999 * 4 / 3, (4 * 0.999 * 4 + 1) / 3])
    assert np.isclose(ferma[0], 0) and np.isclose(ferma[1], (1 + 0 + 1 / (1 + 4 * 0.999 * 2)) / 3)
    vale, _ = I.accumula(quote, np.array([1.0, 0.5, 2.0]), 4.0, np.array([1.01, 1.02, 1.03]))
    assert np.isclose(vale[1], ((1.01 + 1) / 0.5 * 0.999 * 4 + 1.03) / 3)


def test_leva_come_il_conto_ora_per_ora(tmp_path):
    g, h = np.random.default_rng(3), B.SETTIMANE * 168
    r = 0.006 * g.standard_normal(h)
    c = np.r_[1.0, np.cumprod(1 + r)]
    t = pd.date_range(B.DA, periods=h + 1, freq="h")
    ore = pd.DataFrame({"low": np.minimum(c, np.r_[1.0, c[:-1]]) * 0.999, "close": c}, index=t)
    q = np.round(np.repeat(g.random(h // 6), 6), 2)
    np.save(tmp_path / "media_vivo.npy", q)
    d = I.leva(types.SimpleNamespace(r={"1h": r}, t={"1h": t[:-1]}, ore=ore), tmp_path).set_index(["metodo", "leva"])
    assert np.isclose(d.loc[("tenere Bitcoin", 1), "guadagno otto anni"], c[-1] * 0.999 - 1, atol=1e-3)      # al 100% non c'è niente da rimettere a posto
    for chi, k in (("modello a ore", 2), ("tenere Bitcoin", 3)):
        soldi, dentro = 1.0, 0.0                                                # capitale, valore dei Bitcoin comprati (anche a prestito)
        for i in range(h):
            if chi == "modello a ore" or i % 24 == 0:
                vuole = k * (q[i] if chi == "modello a ore" else 1) * soldi
                costo = abs(vuole - dentro) * 0.001
                dentro = vuole
            else:
                costo = 0
            soldi = soldi + dentro * r[i] - max(0, dentro - soldi) * I.PRESTITO / 8766 - costo
            dentro *= 1 + r[i]
        assert np.isclose(np.log1p(d.loc[(chi, k), "guadagno otto anni"]), np.log(soldi), atol=0.02)


def test_due_salvadanai_fatti_a_mano():
    """Metà tiene, metà segue un modello che entra solo la seconda ora; dopo quattro ore le due metà si rimettono pari, e lo spostamento si paga."""
    r, q = np.array([0.10, 0.20, 0.0, -0.10, 0.0, 0.0, 0.0, 0.0]), np.array([0, 1.0, 0, 0, 0, 0, 0, 0])
    vale, dentro = I.due_salvadanai(r, q, 0.5, 0 * r, ogni=4)
    tiene, segue = 0.5 * 1.1 * 1.2 * 0.9, 0.5 * 1.2 * (1 - COSTO) * (1 - COSTO)         # il modello paga quando entra e quando esce
    assert vale[1] == pytest.approx(0.5 * 1.1 * 1.2 + 0.5 * 1.2 * (1 - COSTO)) and vale[3] == pytest.approx(tiene + segue)
    assert dentro[0] == 0.5 and dentro[1] == pytest.approx((0.55 + 0.5) / 1.05)
    assert vale[4] == pytest.approx(tiene + segue - COSTO * abs(tiene - (tiene + segue) / 2))
    solo, _ = I.due_salvadanai(r, 0 * r, 1.0, 0 * r, ogni=4)
    assert solo[-1] == pytest.approx(np.prod(1 + r))                                 # chi tiene e basta non paga niente
    fermo, _ = I.due_salvadanai(0 * r, 0 * r, 0.0, np.full(8, 0.001), ogni=4)
    assert fermo[-1] == pytest.approx(1.001 ** 8)


def test_seguire_il_migliore_tra_i_famosi():
    """Si sceglie chi è andato meglio fino a quel giorno: se cambia il futuro cambia il risultato, non la scelta."""
    g = np.random.default_rng(21)
    T = pd.DataFrame({"tipo": ["metodi famosi"] * 3 + ["riferimenti"], "metodo": ["a", "b", "c", "tenere"]})
    R, W = budget.elenco(contesti()), B.SETTIMANE
    A = g.normal(0, 0.01, (len(R), W, 4)).astype(F)
    A[7, :300, 1] += 0.02                                                      # il migliore fino alla settimana 300: metodo b con la regola 7
    A[:, :, 3] += 0.10                                                         # chi tiene non si può scegliere
    Be, K = np.full_like(A, 3.5), np.zeros_like(A)
    fin = E.finestre()
    imp = {"R": R, "fin": fin, "mu_fin": np.zeros(len(fin)), "scelta": (R["gruppo"] != "a caso").to_numpy()}
    o = famosi.uso(T, imp, A, Be, K)["testa"]
    x = o["scelti"].query("guarda == 'tutto il passato' and criterio == 'guadagno'").set_index("settimana")
    assert set(o["scelti"]["metodo"]) <= {"a", "b", "c"} and x.loc[:300, "metodo"].eq("b").all() and x.loc[:300, "regola"].eq(R["nome"].iloc[7]).all()
    atteso = np.prod(1 + A[7, 261:265, 1].astype(float) - np.r_[COSTO * 0.5, 0, 0, 0]) - 1      # entrare costa sulla metà del capitale che è in Bitcoin
    assert x.loc[261, "dopo"] == pytest.approx(atteso, rel=1e-4)
    A2 = A.copy()
    A2[:, 301:] = g.normal(0, 0.05, A2[:, 301:].shape)
    y = famosi.uso(T, imp, A2, Be, K)["testa"]["scelti"].query("guarda == 'tutto il passato' and criterio == 'guadagno'").set_index("settimana")
    assert (x.loc[:301, ["metodo", "regola"]] == y.loc[:301, ["metodo", "regola"]]).all(axis=None) and x.loc[301, "dopo"] != y.loc[301, "dopo"]


def test_registro_dal_vivo(tmp_path):
    """I budget di ogni giorno si aggiungono e basta, uno al giorno; il conto torna con quello fatto a mano; una fonte che manca lascia il budget di prima."""
    f, t = tmp_path / "vivo.csv", pd.Timestamp("2026-12-29 09:46", tz="UTC")
    chiusure = pd.Series(np.linspace(60000, 50000, 230), pd.date_range(end=t.floor("D"), periods=230))
    x = {"prezzo": 50000.0, "ora": t, "chiusure": chiusure, "modello": 0.2, "vix": 15.0, "vix del": t, "paura": 20, "paura del": t}
    assert oggi.dal_vivo(f) is None
    oggi.registra(t, x, f)
    prima = f.read_text()
    oggi.registra(t + pd.Timedelta(hours=5), x | {"prezzo": 1.0}, f)
    assert f.read_text() == prima                                              # stesso giorno: niente
    scritte = pd.read_csv(f).set_index("regola")["budget"]
    assert scritte[oggi.MEDIA] == pytest.approx(np.mean([v for _, v, _ in oggi.quote(x, t)]), abs=1e-4)
    oggi.registra(t + pd.Timedelta(days=1), {k: v for k, v in x.items() if k != "paura"} | {"prezzo": 55000.0, "modello": 0.0}, f)
    assert f.read_text().startswith(prima)
    da, v = oggi.dal_vivo(f, 44000.0)
    assert da == "2026-12-29T09:46:00Z"
    assert v["fissa 100%"] == pytest.approx((1.1 - COSTO) * 0.8 - 1) and v["fissa 50%"] == pytest.approx((1.05 - COSTO / 2) * 0.9 - 1)
    assert v["modello a ore di V8"] == pytest.approx((1.02 - COSTO * 0.2) * (1 - COSTO * 0.2) - 1)
    assert v["Fear & Greed: contro la folla"] == pytest.approx((1.08 - COSTO * 0.8) * (1 - 0.8 * 0.2) - 1)
    testo = oggi.pagina(t, x, pd.DataFrame({"regola": PUBBLICATE["nome"], "guadagno dal 2023": 0.1, "guadagno dal 2024": -0.2}), (da, v))
    righe = [r for r in testo.splitlines() if r.startswith("|")]
    assert len({r.count("|") for r in righe}) == 1 and "Dal vivo, dal 29/12/2026" in righe[0] and "−12,1%" in righe[-1]


def test_modelli_uno_per_uno(tmp_path):
    """Ogni riga dell'elenco è davvero quel modello, letto «tutto sul lato più probabile»: i conti tornano con quelli fatti a mano."""
    g = np.random.default_rng(22)
    n, r = G.T, g.normal(0.001, 0.03, G.T)
    P = np.clip(0.5 + g.normal(0, 0.1, (n, 3)), 0, 1).astype(F)
    np.savez(tmp_path / "p_prova.npz", P=P, S=np.full((n, 3), 0.52, F))
    pd.DataFrame({"nome": ["a", "b", "c"], "h": 1, "famiglia": "prova"}).to_pickle(tmp_path / "p_prova.pkl")
    ore = pd.DataFrame({"close": 100.0}, index=pd.date_range(B.DA - pd.Timedelta(days=61), B.FINE, freq="h"))
    f = FO.Probabilita(tmp_path, ["prova"], types.SimpleNamespace(r={"1d": r}, ore=ore))
    q = uno_per_uno.elenco(f, np.full(3, "x", object), np.array([0, 2]))
    assert list(q["modello"]) == ["a", "c", "a", "c"] and list(q["versione"]) == ["compra e vende"] * 2 + ["solo compra"] * 2
    R, c = budget.elenco(contesti()), np.zeros((n, len(contesti())), F)
    imp = {"R": R, "pure": budget.solo_metodo(R), "contesto": (c, c), "calendario": X.calendario(pd.date_range(B.DA, periods=n, freq="D")), "climi": np.zeros((n, 4), np.int32), "tratto": E.tratto_del_giorno()}
    with np.errstate(divide="ignore", invalid="ignore"):                       # qui il prezzo inventato è fermo: volatilità zero
        o = uno_per_uno.righe(f, q, imp, r)
    for k, (m, solo_compra) in enumerate([(0, False), (2, False), (0, True), (2, True)]):
        s = np.sign(P[:, m].astype(float) - 0.5)
        s = np.maximum(s, 0) if solo_compra else s
        w = (1 + s * r - np.abs(np.diff(np.r_[0, s])) * COSTO).reshape(-1, 7)
        for p in ("dal 2023", "dal 2024", "otto anni"):
            assert 1 + o[f"budget pieno {p}"].iloc[k] == pytest.approx(w[E.settimane(p)].prod(), rel=0.003)
    assert not o.drop(columns=["_guadagni", "_bitcoin"]).isna().any(axis=None)
    q = uno_per_uno.fortuna(o, r)
    for p in ("dal 2023", "otto anni"):                                        # l'abilità è la stessa misura che si confronta con il caso
        z = E.settimane(p)
        e = np.stack(o["_guadagni"], 1)[z] - r[z.start * 7:z.stop * 7].mean() * np.stack(o["_bitcoin"], 1)[z]
        assert (q[f"abilità {p}"] <= e.sum(0) / np.sqrt((e ** 2).sum(0)) + 1e-3).all()      # la misura toglie anche i costi
    # un modello che indovina davvero resta raro anche contando tutti; gli altri no
    o = pd.concat([o] * 5, ignore_index=True)
    finto = g.normal(0, 0.02, (len(o), B.SETTIMANE)).astype(F)
    finto[0] += 0.012
    o["_guadagni"], o["_bitcoin"] = list(finto), list(np.zeros_like(finto))
    for p in ("dal 2023", "dal 2024", "otto anni"):
        w = finto[:, E.settimane(p)]
        o[f"abilità {p}"] = w.sum(1) / np.sqrt((w ** 2).sum(1))
    q = uno_per_uno.fortuna(o, r)
    assert "_guadagni" not in q and q["p contando tutti otto anni"].iloc[0] < 0.01 and (q["p contando tutti otto anni"].iloc[1:] > 0.05).all()
    assert (q["p contando tutti dal 2023"] >= q["p da solo dal 2023"]).all() and 0.3 < q["p da solo otto anni"].iloc[1:].mean() < 0.7


def test_ordine_in_ritardo():
    """Con ritardo zero i guadagni sono quelli del motore; con un'ora di ritardo si compra e si vende al prezzo di un'ora dopo; dopo l'ultima ora ammessa non serve nessun prezzo."""
    import confronti
    g = np.random.default_rng(12)
    ore = pd.date_range(B.DA, B.FINE, freq="h")
    c = pd.Series(100 * np.exp(np.cumsum(g.normal(0, 0.005, len(ore)))), ore)
    s = g.choice([-1.0, 0.0, 0.5, 1.0], (G.T, 3))
    mezzanotte = c.reindex(pd.date_range(B.DA, B.FINE, freq="D")).to_numpy()
    prima = np.vstack([np.zeros((1, 3)), s[:-1]])
    np.testing.assert_allclose(confronti.in_ritardo(s, c, 0), s * (mezzanotte[1:] / mezzanotte[:-1] - 1)[:, None] - E.COSTO * np.abs(s - prima), atol=1e-12)
    n = confronti.in_ritardo(s, c, 1)
    k = 100
    entra, esce = c[B.DA + pd.Timedelta(days=k, hours=1)], c[B.DA + pd.Timedelta(days=k + 1, hours=1)]
    np.testing.assert_allclose(n[k], s[k] * (esce / entra - 1) - E.COSTO * np.abs(s[k] - s[k - 1]), atol=1e-12)
    ultimo = c[B.FINE] / c[B.FINE - pd.Timedelta(hours=23)] - 1                 # l'ultimo giorno finisce a mezzanotte dell'8 dicembre
    np.testing.assert_allclose(n[-1], s[-1] * ultimo - E.COSTO * np.abs(s[-1] - s[-2]), atol=1e-12)


def test_anno_per_anno():
    """Ogni settimana conta una volta sola, nell'anno in cui comincia; messi in fila gli anni ridanno il guadagno di tutto il periodo."""
    import altre_idee
    w = np.random.default_rng(4).normal(0.003, 0.05, (3, B.SETTIMANE))
    a = altre_idee.per_anno(w)
    assert list(a) == [str(x) for x in range(2018, 2026)]
    np.testing.assert_allclose(np.prod([1 + v for v in a.values()], axis=0), np.prod(1 + w, axis=1))
    da_2023, da_2024 = E.settimane("dal 2023").start, E.settimane("dal 2024").start
    np.testing.assert_allclose(1 + a["2023"], np.prod(1 + w[:, da_2023:da_2024], axis=1))


def test_regola_scelta_per_tutta_la_famiglia():
    """La regola si sceglie sul 2018-22 e basta: quella che va bene solo dopo non si può scegliere, e i budget a caso non contano."""
    R, k = budget.elenco(contesti()), len(rapporto.P)
    prima, dopo = rapporto.P.index("2018-22"), rapporto.P.index("dal 2023")
    hal, caso = int(np.flatnonzero(R["nome"].str.startswith("con il ciclo dell'halving"))[0]), int(np.flatnonzero(R["gruppo"] == "a caso")[0])

    def conto(buona):
        su = np.full((3, len(R), k), 30.0)
        su[0, buona, prima], su[0, buona, dopo], su[0, 5, dopo], su[0, caso, prima] = 60, 45, 90, 99
        return types.SimpleNamespace(n=np.full(k, 100), su=su, somme={"dt": su[0] - 30.0})

    vuote = {f: {"famiglie": {"x": conto(2)}} for f in rapporto.CASO}
    o = rapporto.regola_per_famiglia({**vuote, "semplici": {"famiglie": {"una": conto(hal), "due": conto(3)}}}, R).set_index(["tra", "scelta per", "chi"])
    x = o.loc[("tutte le regole", "più metodi in guadagno", "metodi veri")]
    assert x["famiglie"] == 2 and x["budget pieno dal 2023"] == pytest.approx(0.3) and x["regola scelta dal 2023"] == pytest.approx(0.45) and x["famiglie che migliorano dal 2023"] == 1
    assert o.loc[("tutte meno l'halving", "più abilità", "metodi veri"), "regola scelta dal 2023"] == pytest.approx((0.3 + 0.45) / 2)


def test_da_ogni_partenza():
    """Partendo da ogni settimana, il guadagno è quello delle n settimane dopo, composto; nessuna partenza va oltre la fine."""
    import altre_idee
    w = np.random.default_rng(14).normal(0.002, 0.06, (2, B.SETTIMANE))
    for n in altre_idee.DURATE.values():
        y = altre_idee.da_ogni_partenza(w, n)
        assert y.shape == (2, B.SETTIMANE - n + 1)
        for k in (0, 100, B.SETTIMANE - n):
            np.testing.assert_allclose(y[:, k], np.prod(1 + w[:, k:k + n], axis=1) - 1)


def test_in_guadagno_in_tutti_i_periodi():
    """Serve un guadagno in ognuno dei cinque periodi: chi ne sbaglia uno, o non investe mai, non conta."""
    import altre_idee
    A = np.zeros((1, B.SETTIMANE, 4), np.float32)
    A[0, :, 0] = 0.001                                                          # sempre in guadagno
    A[0, :, 1] = 0.001
    A[0, E.settimane("da Trump in carica"), 1] = -0.0001                        # perde solo nell'ultimo periodo
    A[0, E.settimane("dal 2023"), 2] = 0.01                                     # fermo fino al 2022
    assert altre_idee.sempre_in_guadagno(A).tolist() == [[True, False, False, False]]


def test_quale_in_testa():
    """In testa c'è chi ha reso di più fino alla sera prima: quello che succede dopo non conta."""
    a = np.zeros((3, 10, 2))
    a[1, 0:4] = [0.02, -0.02]                                                   # la regola 1 rende al primo metodo e perde sul secondo
    a[2, 4:] = 0.5                                                              # la 2 esplode dalla quinta settimana
    q = I.quale_in_testa(a, np.array([4, 5, 9]))
    assert q[0].tolist() == [1, 0] and q[1].tolist() == [2, 2] and q[2].tolist() == [2, 2]


def test_segnali_spostati():
    """Si spostano le posizioni, non i guadagni: ogni giorno guadagna il rendimento vero di quel giorno."""
    import altre_idee
    caso = np.random.default_rng(3)
    x, r = caso.integers(0, 2, (G.T, 3)).astype(np.float32), caso.normal(0, 0.03, G.T).astype(np.float32)
    q = altre_idee.segnali_spostati({"g": x * r[:, None], "x": x, "u": 0 * x, "s": x, "e": x}, r, 10)
    np.testing.assert_array_equal(q["s"][70:], x[:-70])
    np.testing.assert_array_equal(q["s"][:70], x[-70:])
    np.testing.assert_allclose(q["g"], q["s"] * r[:, None])


def test_che_cosa_succede_dopo():
    """Il guadagno dopo g giorni parte dal giorno segnato, i giorni senza ancora un esito non contano, un buco lungo apre un altro episodio."""
    import altre_idee
    c = np.ones(G.T + 1)
    c[100:110], c[1000:] = 0.5, 2.0                                              # scende al giorno 100, risale al 110; raddoppia al 1000
    q = np.zeros(G.T, bool)
    q[[95, 96, 103, 995, G.T - 1]] = True
    o = altre_idee.dopo(c, q, 7)
    assert o["giorni"] == 4 and o["episodi"] == 2                               # l'ultimo giorno non ha ancora un esito; 95, 96 e 103 sono lo stesso episodio
    assert o["piu_su"] == 0.5                                                   # 95 e 96 scendono, 103 risale, 995 sale
    assert o["episodi_piu_su_dal_primo_giorno"] == 1 and o["guadagno_tipico"] == 0.25
    assert 0 < o["p_spostando"] < 0.05                                          # quasi ovunque il prezzo è fermo: con altri giorni non va mai così bene
    assert altre_idee.dopo(c, np.ones(G.T, bool), 30)["p_spostando"] == 1


def test_media_delle_regole():
    """Una quota sempre uguale non ha nessun merito; una media che sa già il futuro sì, anche contando le altre. La media di tutte non comprende i budget a caso, e le 12 sono proprio quelle lette ogni giorno."""
    import altre_idee
    nomi = [f"{k}: {n}" for k, n in zip(["mercato"] * 9 + ["notizie e sentiment"] * 4 + ["probabilità dei modelli", "a caso"], [*altre_idee.LETTE[:8], "altra", *altre_idee.LETTE[8:], "un modello", "sorte"])]
    su = np.random.default_rng(8).random((G.T, len(nomi)))
    Q = altre_idee.medie(nomi, su)
    np.testing.assert_allclose(Q["media di tutte le 14 regole su mercato, notizie e modelli"], su[:, :14].mean(1))
    np.testing.assert_allclose(list(Q.values())[-1], np.delete(su, [8, 13, 14], 1).mean(1))
    x = {"chiusure": pd.Series(np.linspace(100, 50, 231)), "vix": 15.0, "paura": 12, "giornali": 0.8}
    assert {n for n, _, _ in oggi.quote(x, pd.Timestamp("2026-12-29", tz="UTC"))} == set(altre_idee.LETTE)

    r, uno = np.random.default_rng(9).normal(0.001, 0.03, G.T), np.ones(G.T)
    d = {"g": r, "x": uno, "u": 0 * uno, "s": uno, "e": uno}
    settimana = np.repeat(r.reshape(-1, 7).sum(1) > 0, 7)
    altre = np.concatenate([uno[None], np.repeat(np.random.default_rng(10).random((20, B.SETTIMANE)), 7, axis=1)])
    o = pd.DataFrame(altre_idee.contro_quota_fissa({"metà": 0.5 * uno, "sa il futuro": 0.25 + 0.5 * settimana}, altre, d, r)).set_index("budget")
    assert o.loc["metà", "guadagno otto anni"] == pytest.approx(o.loc["metà", "quota fissa uguale, guadagno otto anni"]) and o.loc["metà", "caduta otto anni"] == pytest.approx(o.loc["metà", "quota fissa uguale, caduta otto anni"])
    assert o.loc["sa il futuro", "p contando anche le 164 regole otto anni"] < 0.01 and o.loc["sa il futuro", "guadagno otto anni"] > o.loc["sa il futuro", "quota fissa uguale, guadagno otto anni"]
    assert o.loc["sa il futuro", "caduta otto anni"] > o.loc["metà", "caduta otto anni"]
    F_ = np.random.default_rng(12).random((4, G.T))
    np.testing.assert_allclose(altre_idee.abilita(F_, r), rapporto.spostando(F_, d, r)[0][0])
    pescate = altre_idee.a_sorte(su, r, 3, 30)
    assert pescate.shape == (30, len(rapporto.P)) and np.isfinite(pescate).all() and abs(altre_idee.a_sorte(np.ones((G.T, 5)), r, 2, 3)).max() < 1e-12


def test_fortuna_delle_regole(tmp_path):
    """Una regola che aiuta davvero resta rara anche contando tutte le altre; i segnali tirati a caso non entrano nella media."""
    import rapporto
    g = np.random.default_rng(31)
    fonti = ["semplici"] * 20 + ["modelli"] * 10 + ["caso_giorni", "caso_ore"]
    regole, periodi = 12, 3
    comune = g.normal(0, 0.1, (1, 201, 4, regole, periodi))                      # gli stessi mercati per tutte le famiglie
    v = comune + g.normal(0, 0.05, (len(fonti), 201, 4, regole, periodi))
    v[:30, 0, 1, 5] = 0.6                                                        # la regola 5 aiuta nel mercato vero
    v[30:, 0, 1, 7] = 50.0                                                       # la 7 fa salire solo i segnali tirati a caso
    v[:30, 0, 1, 7] = 0.0
    np.savez(tmp_path / "caso_esatto.npz", valori=v, periodi=np.array(["a", "b", "c"]), stati=np.array(["t", "dt", "su", "log"]))
    pd.DataFrame({"fonte": fonti, "famiglia": range(len(fonti)), "metodi": 64}).to_csv(tmp_path / "caso_esatto_famiglie.csv", index=False)
    o = rapporto.fortuna(tmp_path)
    np.testing.assert_allclose(o["dt"][5], 0.6)
    np.testing.assert_allclose(o["dt"][7], 0.0, atol=1e-12)
    assert (o["p"][5] < 0.01).all() and (o["p_tutte"][5] < 0.01).all() and (o["p_tutte"][7] > 0.3).all()
    assert (o["p_tutte"] >= o["p"] - 0.02).all()
    # il migliore: chi non ha un'abilità da misurare (sempre fermo) non è raro, è 100%
    c = np.arange(1000.0)
    assert rapporto.per_caso(c, np.nan) == 1 and rapporto.per_caso(c, 1e9) == 1 / 1001 and rapporto.per_caso(c, 500) == 501 / 1001


def test_controllo_in_piu(prova, tmp_path):
    """Senza l'halving chi sceglie tra le regole non lo può usare; con tutte le coppie di mesi, 18 e 30 è proprio la regola pubblicata; la tabella conta giusto."""
    import caso_esatto as K
    R = prova["R"]
    halving = R.index[R["nome"].str.contains("halving")][0]
    g = {"R": R, "contesto": prova["contesto"]}
    for prima, dopo in zip(g["contesto"], K.senza_halving(g)["contesto"]):
        tolte = (dopo == 1).all(0)
        assert np.flatnonzero(tolte).tolist() == [R.loc[halving, "j1"]] and np.array_equal(prima[:, ~tolte], dopo[:, ~tolte]) and not (prima == 1).all(0).any()
    m = K.altri_mesi(g)
    assert len(m["R"]) == 1 + len(K.MESI) == 57 and m["contesto"][0].shape == (G.T, len(K.MESI)) and m["R"]["nome"].is_unique
    dentro = pd.Series(m["contesto"][0][:, K.MESI.index((18, 30))], pd.date_range(B.DA, periods=G.T, freq="D"))
    assert dentro["2023-01-02":"2025-10-19"].all() and not dentro["2025-10-20":].any() and not dentro["2022-01-01":"2022-11-11"].any() and np.array_equal(m["contesto"][0] + m["contesto"][1], np.ones((G.T, len(K.MESI))))

    caso, n, regole = np.random.default_rng(12), 201, len(R)
    fonti = ["semplici"] * 6 + ["caso_giorni"]
    v = caso.normal(0, 0.1, (1, n, 4, regole, len(rapporto.P))) + np.zeros((7, 1, 1, 1, 1))
    mese, ferma = R.index[R["nome"] == "ogni mese la regola che finora ha reso di più su questo metodo"][0], R.index[R["nome"] == "media delle regole: ultimi risultati"][0]
    v[:, 0, 1, [halving, mese]] = 0.6                                            # tutte e due sembrano aiutare
    np.savez(tmp_path / "caso_esatto.npz", valori=v, stati=np.array(K.STATI))
    pd.DataFrame({"fonte": fonti}).to_csv(tmp_path / "caso_esatto_famiglie.csv", index=False)
    i = np.array([ferma, mese])
    w = v[:, :, :, i].copy()
    w[:, 0, 1, 1] = 0.0                                                          # ma la seconda, senza l'halving, non aggiunge niente
    np.savez(tmp_path / "caso_esatto_senza_halving.npz", valori=w, regole=i)
    w = caso.normal(0, 0.1, (1, n, 4, 57, len(rapporto.P))) + np.zeros((7, 1, 1, 1, 1))
    w[:, :, 1, 1 + K.MESI.index((18, 30))] = v[:, :, 1, halving]
    np.savez(tmp_path / "caso_esatto_mesi.npz", valori=w)
    o = rapporto.controllo_in_piu(tmp_path, R).set_index(["controllo", "periodo"])
    q = o.xs("otto anni", level="periodo")
    assert q.loc["ogni mese la regola migliore finora: tutte le regole", "p_contando_tutto"] < 0.05 and 0.3 < q.loc["ogni mese la regola migliore finora: senza l'halving", "p_da_sola"] < 0.7
    assert q.filter(like="coppie di mesi", axis=0)["p_contando_tutto"].iloc[0] >= q.loc["halving, mesi 18 e 30: tutte le regole", "p_contando_tutto"]
    w[:, :, 1, 1 + K.MESI.index((18, 30))] += 0.01
    np.savez(tmp_path / "caso_esatto_mesi.npz", valori=w)
    with pytest.raises(ValueError, match="non è la stessa"):
        rapporto.controllo_in_piu(tmp_path, R)

    # budget spostati nel tempo: solo le regole che dipendono dalla data, e la riga 0 è quella vera
    t = K.solo_mercato(g)["R"]
    assert t["nome"].tolist() == ["fissa 100%", *R.loc[(R["tipo"] == M.TIPI.index("contesto")) & (R["gruppo"] != "a caso"), "nome"]] and len(t) == 45 and {"con la tendenza dei 50 giorni", R.loc[halving, "nome"]} < set(t["nome"])
    h, dove = t.index[t["nome"] == R.loc[halving, "nome"]][0], R.set_index("nome").index.get_indexer(t["nome"])
    for oscilla, rara in ((0.1, True), (3.0, False)):                            # spostandola cambia poco: l'aiuto vero è raro; se cambia quanto l'aiuto, no
        z = caso.normal(0, 0.1, (1, B.SETTIMANE, 4, len(t), len(rapporto.P))) + np.zeros((7, 1, 1, 1, 1))
        z[:, :, 1, h] *= oscilla / 0.1
        z[:, 0, 1] = v[:, 0, 1][:, dove]
        np.savez(tmp_path / "caso_esatto_spostati.npz", valori=z, regole=t["nome"].to_numpy(str))
        o = rapporto.regole_spostate(tmp_path, R)
        p = o[o["periodo"] == "otto anni"].set_index("regola")["p_contando_tutte"]
        assert len(o) == 44 * len(rapporto.P) and (p[R.loc[halving, "nome"]] < 0.05) == rara
    z[:, 0, 1, h] += 0.01
    np.savez(tmp_path / "caso_esatto_spostati.npz", valori=z, regole=t["nome"].to_numpy(str))
    with pytest.raises(ValueError, match="diversi"):
        rapporto.regole_spostate(tmp_path, R)


def test_famiglia_con_budget_spostati():
    """Spostata di k settimane, una regola usa il budget di k settimane prima, sul mercato vero; senza spostarla viene il conto normale."""
    import caso_esatto as K
    g, T = np.random.default_rng(21), G.T
    r = 0.03 * g.standard_normal(T)
    s = np.stack([np.ones(T), np.repeat(g.choice([-1.0, 1.0], T // 7 + 1), 7)[:T]], 1).astype(F)
    d = {"g": s * r[:, None].astype(F), "x": s, "u": np.zeros_like(s), "s": s, "e": s}
    R = K.solo_mercato({"R": budget.elenco(contesti())})["R"]
    su = (g.random((T // 7, len(contesti()))) < 0.5).repeat(7, axis=0).astype(F)
    base = {"R": R, "contesto": (su, 1 - su), "calendario": X.calendario(pd.date_range(B.DA, periods=T, freq="D")), "climi": np.zeros((T, 4), np.int32), "tratto": np.zeros(T, np.int32)}
    prima = dict(K._d)
    try:
        def prove(contesto, avanti):
            K._d.clear()
            K._d.update(dati=[(d, np.zeros(2, F))], g={**base, "contesto": contesto}, segni=np.ones((len(avanti), B.SETTIMANE)), avanti=avanti, r=r)
            return K._famiglia(0)
        o = prove(base["contesto"], np.array([0, 5]))
        spostato = prove(tuple(np.concatenate([v[-35:], v[:-35]]) for v in base["contesto"]), np.array([0]))
    finally:
        K._d.clear()
        K._d.update(prima)
    np.testing.assert_allclose(o[1], spostato[0], atol=1e-6)
    assert not np.allclose(o[0, 1], o[1, 1], atol=0.01) and np.allclose(o[0, :, 0], o[1, :, 0], atol=1e-6)      # la quota fissa non cambia


def test_elenco_dei_famosi():
    nomi = [x[0] for x in (*famosi.FAMOSI, *famosi.NOTIZIE)]
    assert len(set(nomi)) == len(nomi) == 46 + 13
    assert {x for c in famosi.INSIEME for x in c} <= set(nomi) and len(set(famosi.INSIEME)) == 14


def test_quote_di_oggi_e_pagina():
    adesso = pd.Timestamp("2026-10-01 05:00", tz="UTC")                          # quasi 30 mesi dopo l'halving: fuori
    t = pd.date_range(end=adesso.floor("D"), periods=231, freq="D")
    c = pd.Series(100 * np.exp(0.01 * np.cumsum(np.resize([1.0, -1.0, 2.0, -3.0], 231))), t)
    x = {"chiusure": c, "prezzo": 100.0, "ora": adesso.floor("h"), "modello": 0.07, "paura": 12, "paura del": t[-1], "vix": 30.0, "vix del": t[-2], "giornali": 0.84, "giornali del": t[-9]}
    q = {n: v for n, v, _ in oggi.quote(x, adesso)}
    assert set(q) <= set(PUBBLICATE["nome"])                                     # gli stessi nomi del backtest: la pagina legge i guadagni da lì
    assert q["con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)"] == 0 and dict((n, v) for n, v, _ in oggi.quote(x, adesso + pd.Timedelta(days=30)))["con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)"] == 1
    assert q["con la tendenza dei 200 giorni"] + q["contro la tendenza dei 200 giorni"] == 1
    assert q["con la tendenza dei 50 giorni"] == float(c.iloc[-1] > c.iloc[-50:].mean())
    assert q["Fear & Greed: con la folla"] == pytest.approx(0.12) and q["Fear & Greed: compra solo sotto 25, vendi solo sopra 75"] == 1
    assert q["meno budget quando la borsa ha paura (15 diviso VIX)"] == pytest.approx(0.5) and q["solo con VIX sopra 20"] == 1
    oscilla = np.log(c).diff().iloc[-30:].std() * np.sqrt(365)
    assert q["oscillazioni di Bitcoin al 20% l'anno"] == pytest.approx(min(1, 0.2 / oscilla))
    storia = pd.DataFrame({"regola": PUBBLICATE["nome"], "guadagno dal 2023": 0.1, "guadagno dal 2024": -0.2})
    testo = oggi.pagina(adesso, x, storia)
    assert "| Con la tendenza dei 200 giorni | **" in testo and "+10% | −20% |" in testo and "7% del capitale" in testo
    dopo = [oggi.pagina(adesso + pd.Timedelta(days=g), x, storia, None, pd.read_csv(oggi.MEDIE), pd.read_csv(oggi.SITUAZIONI)) for g in (0, 30)]
    assert f"**La media di queste regole dice {100 * np.mean(list(q.values())):.0f}%.**" in dopo[0]
    assert "la regola dell'halving dice fuori" in dopo[0] and "la regola dell'halving dice dentro" in dopo[1] and "nan" not in dopo[0] + dopo[1]
    # il rientro dell'halving: si vede nella tabella, e la pagina avvisa se va peggio delle altre volte
    dic = pd.Timestamp("2026-12-29 05:00", tz="UTC")
    c = pd.Series(80000.0, pd.date_range(end=dic.floor("D"), periods=231, freq="D"))
    for prezzo, avviso in ((48000.0, True), (72000.0, False)):
        y = {"chiusure": c + np.arange(231) % 2, "prezzo": prezzo, "ora": dic, "modello": 0.0}
        testo = oggi.pagina(dic, y, storia)
        assert "mese 32, rientrata il 21/10/2026 a 80.00" in testo and f"da allora −{100 - prezzo / 800:.0f}%" in testo and ("Questo giro non somiglia ai precedenti" in testo) == avviso
    assert oggi.rientro({"chiusure": c.loc["2026-10-22":]}, dic) is None and oggi.rientro({"chiusure": c}, pd.Timestamp("2026-10-20", tz="UTC")) is None
    # la frase sui due controlli della fortuna segue la tabella pubblicata
    p = pd.read_csv(oggi.TENERE).set_index("regola").loc[[n for n, *_ in oggi.quote(y | {"vix": 20.0, "paura": 50, "giornali": 0.5}, dic)]]
    girati, spostati = (p[f"p {k}, 164 regole otto anni"] for k in ("segni girati", "budget spostati"))
    assert len(p) == 12 and girati.index[girati < 0.05].tolist() == [p.index[0]] and "halving" in p.index[0] and (spostati > 0.05).all() and f"{100 * girati.iloc[0]:.0f} volte su 100 per caso con il primo, {100 * spostati.iloc[0]:.0f} con il più severo" in testo
    assert (p[[f"p {k}, 164 regole dal 2023" for k in ("segni girati", "budget spostati")]] > 0.05).all(axis=None)
    pubblicati = pd.read_csv(oggi.G.BASE / "risultati" / "halving_rientri.csv")
    assert pubblicati["rientro"].tolist() == ["2015-05-31", "2019-01-09", "2022-11-11"] and -pubblicati["momento peggiore in un anno"].min() == pytest.approx(oggi.PEGGIO, abs=5e-4)
    assert (oggi.del_(0.84), oggi.del_(0.9), oggi.del_(0.08), oggi.del_(0.11), oggi.del_(0.18)) == ("dell'84%", "del 90%", "dell'8%", "dell'11%", "del 18%")


def test_oggi_va_avanti_se_manca_una_fonte(monkeypatch, tmp_path):
    """Il VIX non risponde, i giornali sono fermi da mesi: restano le altre regole, e la pagina dice che cosa manca."""
    adesso = pd.Timestamp("2027-01-10 05:00", tz="UTC")
    h = pd.DataFrame({"close": 100.0 + np.arange(231 * 24) % 37}, pd.date_range(end=adesso, periods=231 * 24, freq="h"))
    monkeypatch.setattr(oggi, "ore", lambda t: h)
    monkeypatch.setattr(oggi.M, "carica", lambda: None)
    monkeypatch.setattr(oggi.M, "posizioni", lambda h, m: pd.Series([0.2], h.index[-1:]))

    def leggi(url):
        if url == oggi.FONTI["vix"]:
            raise OSError("non risponde")
        return b'{"data": [{"value": "40", "timestamp": "%d"}]}' % int((adesso - pd.Timedelta(hours=5)).timestamp())

    monkeypatch.setattr(oggi, "leggi", leggi)
    monkeypatch.setattr(oggi.lettura, "storia", lambda: None)
    monkeypatch.setattr(oggi.lettura, "leggi", lambda h, prima: dict.fromkeys(oggi.lettura.NOMI, 0.0) | {oggi.lettura.SIMILI: 5 / 7, "fino a": h.index[-1]})
    monkeypatch.setattr(oggi.pd, "read_excel", lambda *a, **k: pd.DataFrame({"date": pd.date_range(end="2026-08-01", periods=400), "News Sentiment": np.arange(400.0)}))
    x = oggi.segnali(adesso)
    assert x["mancano"] == ["vix", "giornali"] and x["paura"] == 40
    assert x["conosciuti"].pop("fino a") == adesso.floor("D")                   # si decide sulle candele chiuse a mezzanotte, come nel backtest
    nomi = {n for n, _, _ in oggi.quote(x, adesso)}
    assert "Fear & Greed: con la folla" in nomi and not any("VIX" in n or "giornali" in n for n in nomi)
    testo = oggi.pagina(adesso, x, pd.DataFrame({"regola": PUBBLICATE["nome"], "guadagno dal 2023": 0.1, "guadagno dal 2024": -0.2}))
    assert "**Non letto oggi:** VIX." in testo and "**Non letto oggi:** tono dei giornali di economia." in testo and "Fear & Greed del 10/01." in testo
    assert "Sei metodi conosciuti" not in testo
    q = pd.DataFrame({"regola": PUBBLICATE["nome"], "guadagno dal 2023": 0.1, "guadagno dal 2024": -0.2})
    oggi.registra(adesso, x, tmp_path / "vivo.csv")
    assert pd.read_csv(tmp_path / "vivo.csv").set_index("regola")["budget"][oggi.lettura.SIMILI] == pytest.approx(0.7143)
    testo = oggi.pagina(adesso, x, q, oggi.dal_vivo(tmp_path / "vivo.csv", x["prezzo"]), None, None, pd.read_csv(oggi.FAMOSI))
    seconda = [r for r in testo.split("## Sei metodi conosciuti")[1].splitlines() if r.startswith("|")]
    assert len(seconda) == 8 and len({r.count("|") for r in seconda}) == 1 and seconda[2].startswith(f"| {oggi.lettura.SIMILI} | **71%** |") and "**1 su 6 dicono di stare dentro**" in testo


def test_lettura_dei_metodi_conosciuti():
    """La lettura dal vivo fa gli stessi conti di V8; con un mercato che sale o che scende dice quello che deve."""
    import cicli
    import fuori
    import lettura
    import serie
    caso = np.random.default_rng(8)
    lc = np.cumsum(caso.normal(0.001, 0.03, 900))
    v8 = serie.liscia(serie.segno(serie.analogie(lc, 30, (7,), (25,))[7, 25]), 7)
    for t in (700, 800, 900):
        assert lettura.simili(lc[:t], lc[:10]) == pytest.approx(max(0, v8[t - 1]))
    giorni = pd.date_range("2012-01-01", "2025-06-01", tz="UTC").as_unit("ns")
    c = pd.Series(np.exp(np.cumsum(caso.normal(0.001, 0.03, len(giorni)))), giorni)
    x = pd.Series(np.log((giorni - lettura.GENESI).days.to_numpy(float)), giorni)
    assert lettura.power_law(c) == pytest.approx(fuori.residuo(np.log(c), x).iloc[-1], abs=1e-6)
    assert np.sign(lettura.stessa_fase(c)) == cicli.analogo(np.log(c.to_numpy()), giorni, 90)[-1]
    ore = pd.date_range("2026-05-10 01:00", periods=231 * 24, freq="h", tz="UTC").as_unit("ns")
    for verso in (1, -1):
        p = 100 * np.exp(verso * np.linspace(0, 1, len(ore)) + 0.01 * np.sin(np.arange(len(ore)) / 15))
        h = pd.DataFrame({"open": np.r_[p[0], p[:-1]], "high": p * 1.001, "low": p * 0.999, "close": p, "volume": 1.0}, ore)
        y = lettura.leggi(h, c)
        assert list(y) == list(lettura.NOMI) and all(0 <= v <= 1 for v in y.values())
        assert [y[n] for n in (lettura.NUVOLA, lettura.MOMENTO, lettura.STRUTTURA)] == [float(verso > 0)] * 3


def test_oggi_non_scarica_i_prezzi_messi_da_parte(monkeypatch):
    monkeypatch.setattr(oggi, "leggi", lambda url: pytest.fail("non doveva scaricare niente"))
    with pytest.raises(ValueError, match="messi da parte"):
        oggi.ore(pd.Timestamp("2026-12-01", tz="UTC"))
