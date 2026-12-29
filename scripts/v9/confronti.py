"""Backtest V9: quattro domande a parte. Quando un modello è più sicuro ha ragione più spesso? Le notizie aggiungono qualcosa agli stessi modelli? Un modello che giudica i metodi sceglie davvero quelli giusti? Che cosa resta se si compra qualche ora dopo il segnale?

    python scripts/v9/confronti.py --v8 CARTELLA --lavoro CARTELLA
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
from pathlib import Path

import conto as M
import famosi
import fonti as FO
import giorni as G
import numpy as np
import pandas as pd
import pronostici as Q
import tutti_i_budget as E
import uno_per_uno
from matched_comparison import (valid_probability, realized_return, binary_up, paired_losses, finite_mean, full_weeks, block_interval)

B, F = G.B, np.float32
RITARDI = (0, 1, 2, 4)                                                          # ore tra il segnale e l'ordine
COPPIE = (("prezzo", "prezzo e notizie"), ("tutto", "tutto e notizie"))
PEZZI = ("2018-22", "dal 2023", "dal 2024", "otto anni")


def blocchi(D: np.ndarray, giri: int = 2000, lungo: int = 13) -> tuple[float, float, float]:
    """Media e intervallo al 95% di una serie settimanale, ricampionando blocchi di 13 settimane."""
    return block_interval(D, draws=giri, block=lungo, seed=B.SEME)


GRUPPI = {"ml": "apprendimento automatico", "ml_notizie": "apprendimento automatico con le notizie", "insiemi": "tutti gli indicatori insieme (V6)", "scelte": "le migliori combinazioni di V6", "regole3": "regole di V3", "modelli3": "modelli di V3", "logistiche4": "logistiche di V4",
          "oracoli": "modelli già addestrati", "combinazioni_2017_7": "combinazioni di indicatori (V5), a 7 giorni", "combinazioni_2017_30": "combinazioni di indicatori (V5), a 30 giorni", "combinazioni_2017_90": "combinazioni di indicatori (V5), a 90 giorni"}
BORDI = (0, 0.025, 0.05, 0.10, 0.15, 0.20, 0.50001)


def sicurezza(b: B.Banco, lavoro: Path) -> pd.DataFrame:
    """Per fascia di sicurezza (distanza dal 50%): quante volte il lato più probabile è uscito davvero, quante sarebbe uscito dicendo sempre «su», e quanto ha reso in media ogni previsione."""
    t = pd.date_range(B.DA, B.FINE, freq="D")
    c = b.ore["close"].reindex(t).to_numpy(float)
    righe = []
    for g, nome in GRUPPI.items():
        P, _, s = Q.carica(lavoro / "p", g)
        somme = {p: np.zeros((len(BORDI) - 1, 4)) for p in PEZZI}
        esclusi = {p: {"probabilita_non_valide": 0, "esito_mancante": 0, "neutrali": 0} for p in PEZZI}
        for h, q in s.groupby("h"):
            h, n = int(h), len(c) - 1 - int(h) + 1
            r = realized_return(c, h)
            X = np.asarray(P[:, q.index], float)[:n]
            for p in PEZZI:
                z = E.settimane(p)
                f = slice(z.start * 7, min(z.stop * 7, n))
                x, y = X[f], r[f][:, None]
                valido, esito = valid_probability(x), np.broadcast_to(np.isfinite(y), x.shape)
                esclusi[p]["probabilita_non_valide"] += int((~valido).sum())
                esclusi[p]["esito_mancante"] += int((valido & ~esito).sum())
                esclusi[p]["neutrali"] += int((valido & esito & (x == 0.5)).sum())
                ok = valido & esito & (x != 0.5)
                k = np.minimum(np.digitize(np.abs(x - 0.5), BORDI), len(BORDI) - 1) - 1
                su = x > 0.5
                for j, v in enumerate((np.ones_like(x), su == (y > 0), np.broadcast_to(y > 0, x.shape), np.where(su, y, -y))):
                    somme[p][:, j] += np.bincount(k[ok], v[ok].astype(float), len(BORDI) - 1)
        for p, m in somme.items():
            if not m[:, 0].sum():
                righe.append({"gruppo": nome, "periodo": p, "previsioni": 0, "stato": "nessun_esito_comparabile", **esclusi[p]})
            for i, (n, giuste, sempre, resa) in enumerate(m):
                if n:
                    righe.append({"gruppo": nome, "periodo": p, "sicurezza_da": 0.5 + BORDI[i], "sicurezza_a": min(1.0, 0.5 + BORDI[i + 1]), "previsioni": int(n), "quota": n / m[:, 0].sum(), "azzeccate": giuste / n, "sempre_su": sempre / n, "resa_media": resa / n, "stato": "comparabile_descrittivo", **esclusi[p]})
    return pd.DataFrame(righe)


def notizie(b: B.Banco, lavoro: Path) -> pd.DataFrame:
    """Gli stessi algoritmi, orizzonti e memorie, con e senza le serie di notizie e sentiment. Brier: più basso è meglio."""
    P0, S0, s0 = Q.carica(lavoro / "p", "ml")
    P1, S1, s1 = Q.carica(lavoro / "p", "ml_notizie")
    t = pd.date_range(B.DA, B.FINE, freq="D")
    c = b.ore["close"].reindex(t).to_numpy(float)
    if s0["nome"].duplicated().any() or s1["nome"].duplicated().any():
        raise ValueError("nomi dei modelli duplicati")
    dove = {n: i for i, n in enumerate(s0["nome"])}
    f = FO.Probabilita(lavoro / "p", ["ml", "ml_notizie"], b, varianti=[(0, 0)])
    righe = []
    for senza, con in (*COPPIE, (None, "solo notizie")):
        i1 = np.flatnonzero(s1["nome"].str.contains(f" su {con}, ", regex=False))
        i0 = np.array([dove[s1["nome"].iloc[i].replace(f" su {con}, ", f" su {senza}, ")] for i in i1]) if senza else None
        h = s1["h"].to_numpy()[i1]
        e1, e0 = np.full((len(t) - 1, len(i1)), np.nan), np.full((len(t) - 1, len(i1)), np.nan)
        for k, (a, o) in enumerate(zip(i1, h)):
            o = int(o)
            y = binary_up(realized_return(c, o))
            n = len(y)
            if senza and int(s0["h"].iloc[i0[k]]) != o:
                raise ValueError("orizzonti dei gemelli diversi")
            # Senza modello gemello, la baseline deve essere quella della
            # stessa colonna con notizie, stessa memoria/cadenza/orizzonte.
            comparator = P0[:n, i0[k]] if senza else S1[:n, a]
            e0[:n, k], e1[:n, k] = paired_losses(comparator, P1[:n, a], y)
        d = finite_mean(e1 - e0, axis=1)
        ab = []
        for modo in (0, 1):
            m = (np.r_[i1 + len(s0), i0] if senza else i1 + len(s0)) * len(Q.MODI) + modo
            f.prepara(m)
            x = f.blocco(m)[0]
            ab.append({p: _abilita(x, b, p) for p in PEZZI})
        for p in PEZZI:
            z = E.settimane(p)
            w = d[z.start * 7:z.stop * 7]
            w = full_weeks(w)  # calendario stabile, non comprimere settimane senza dati
            v, basso, alto = blocchi(w)
            differenze = (e1 - e0)[z.start * 7:z.stop * 7]
            per_modello = finite_mean(differenze, axis=0)
            validi = np.isfinite(per_modello)
            r = {"senza": senza or "frequenza solita", "con": con, "periodo": p, "modelli": len(i1),
                 "modelli_con_supporto_comune": int(validi.sum()), "coppie_esito_valide": int(np.isfinite(differenze).sum()),
                 "settimane_calendario": len(w), "settimane_complete": int(np.isfinite(w).sum()),
                 "brier_in_piu": v, "brier_basso": basso, "brier_alto": alto,
                 "quota_migliorati": float((per_modello[validi] < 0).mean()) if validi.any() else np.nan,
                 "intervallo_descrittivo_non_aggiustato": True}
            for modo, a in zip(("lato_piu_probabile", "rispetto_al_solito"), ab):
                n = len(i1)
                r |= {f"abilita_con_{modo}": a[p][0][:n].mean(), f"positivi_con_{modo}": (a[p][1][:n] > 0).mean()}
                if senza:
                    r |= {f"abilita_senza_{modo}": a[p][0][n:].mean(), f"positivi_senza_{modo}": (a[p][1][n:] > 0).mean()}
            righe.append(r)
    return pd.DataFrame(righe)


def notizie_per_modello(b: B.Banco, lavoro: Path) -> pd.DataFrame:
    """Lo stesso confronto, un algoritmo alla volta: Brier con e senza notizie, tutti e due contro la frequenza solita dei rialzi. Sotto zero è meglio della frequenza solita."""
    P0, S0, s0 = Q.carica(lavoro / "p", "ml")
    P1, S1, s1 = Q.carica(lavoro / "p", "ml_notizie")
    c = b.ore["close"].reindex(pd.date_range(B.DA, B.FINE, freq="D")).to_numpy(float)
    if s0["nome"].duplicated().any() or s1["nome"].duplicated().any():
        raise ValueError("nomi dei modelli duplicati")
    dove, righe = {n: i for i, n in enumerate(s0["nome"])}, []
    for senza, con in COPPIE:
        for i in np.flatnonzero(s1["nome"].str.contains(f" su {con}, ", regex=False)):
            nome, h = s1["nome"].iloc[i], int(s1["h"].iloc[i])
            j = dove[nome.replace(f" su {con}, ", f" su {senza}, ")]
            if int(s0["h"].iloc[j]) != h:
                raise ValueError("orizzonti dei gemelli diversi")
            y = binary_up(realized_return(c, h))
            n = len(y)
            prima, dopo, solita = paired_losses(P0[:n, j], P1[:n, i], y, S0[:n, j], S1[:n, i])
            r = {"algoritmo": nome.split(" su ")[0], "senza": senza, "con": con, "giorni_avanti": h, "memoria": nome.split(" giorni, ")[1]}
            for p in PEZZI:
                z = E.settimane(p)
                q = slice(z.start * 7, min(z.stop * 7, n))
                r |= {f"senza_notizie {p}": float(finite_mean(prima[q] - solita[q])),
                      f"con_notizie {p}": float(finite_mean(dopo[q] - solita[q])),
                      f"coppie_esito_valide {p}": int(np.isfinite(prima[q]).sum())}
            righe.append(r)
    return pd.DataFrame(righe)


def _abilita(x: dict[str, np.ndarray], b: B.Banco, p: str) -> tuple[np.ndarray, np.ndarray]:
    """Abilità netta e guadagno a budget pieno."""
    z = E.settimane(p)
    r = b.r["1d"]
    prima = np.vstack([np.zeros((1, x["s"].shape[1]), F), x["e"][:-1]])
    n = x["g"] - E.COSTO * (np.abs(x["s"] - prima) + x["u"])
    s = slice(z.start * 7, z.stop * 7)
    e = (n - r[s].mean() * x["x"])[s].reshape(z.stop - z.start, 7, -1).sum(1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.nan_to_num(e.sum(0) / np.sqrt((e ** 2).sum(0))), np.log(np.maximum(0.05, 1 + n[s])).sum(0)


def giudice(b: B.Banco, v8: Path, lavoro: Path) -> pd.DataFrame:
    """Per ogni giudice e lettura: tutti i 2.200 metodi insieme, in parti uguali. Abilità dell'insieme, e probabilità che la differenza rispetto a non avere il giudice sia fortuna (4.000 mercati a segni casuali).
    Un giudice può migliorare anche solo facendo operare di meno: per questo c'è pure l'abilità prima dei costi, con la sua probabilità."""
    f = E.apri("giudice", b, v8, lavoro)
    r, W = b.r["1d"], B.SETTIMANE
    n = len(f.quali)
    netto, espo, cambi = (np.zeros((len(f.scheda), G.T)) for _ in range(3))
    for a in range(0, n, 256):
        j = np.arange(a, min(n, a + 256))
        d, _ = f.base.blocco(f.quali[j])
        for m in range(len(f.scheda)):
            q = np.asarray(f.quote[m][:, j], F)
            x = {k: v * q for k, v in d.items()}
            prima = np.vstack([np.zeros((1, len(j)), F), x["e"][:-1]])
            k = (np.abs(x["s"] - prima) + x["u"]).sum(1) / n
            cambi[m] += k
            netto[m] += x["g"].sum(1) / n - E.COSTO * k
            espo[m] += x["x"].sum(1) / n
    segni, righe = np.random.default_rng([B.SEME, 14]).choice([-1.0, 1.0], (4000, W)), []
    base = len(f.scheda) - 1                                                   # l'ultima riga: senza giudice
    for p in PEZZI:
        z = E.settimane(p)
        s = slice(z.start * 7, z.stop * 7)
        e = (netto - r[s].mean() * espo)[:, s].reshape(len(netto), -1, 7).sum(2)
        t = lambda v: v.sum(-1) / np.sqrt((v ** 2).sum(-1))  # noqa: E731
        lordo = e + E.COSTO * cambi[:, s].reshape(len(netto), -1, 7).sum(2)
        D = e - e[base]
        for m in range(len(netto)):
            caso = t(D[m] * segni[:, z]) if m != base else np.zeros(1)
            vero, prova = t(lordo[m]), t(lordo[m] * segni[:, z])
            righe.append({"giudice": f.scheda["famiglia"].iloc[m], "lettura": f.scheda["nome"].iloc[m], "periodo": p, "guadagno": np.prod(1 + netto[m, s]) - 1, "investito": np.abs(espo[m, s]).mean(), "abilita": t(e[m]),
                          "abilita_in_piu": t(D[m]) if m != base else 0.0, "p_fortuna": (1 + (caso >= t(D[m])).sum()) / 4001 if m != base else np.nan,
                          "cambi_all_anno": cambi[m, s].sum() / ((z.stop - z.start) / 52.18), "guadagno_senza_costi": np.prod(1 + netto[m, s] + E.COSTO * cambi[m, s]) - 1, "abilita_senza_costi": vero, "p_senza_costi": (1 + (prova >= vero).sum()) / 4001})
    return pd.DataFrame(righe)


def in_ritardo(s: np.ndarray, c: pd.Series, ore: int) -> np.ndarray:
    """Guadagni netti, giorno per giorno, di posizioni decise alle 00:00 e messe `ore` ore dopo. L'ultimo giorno si ferma all'ultimo prezzo ammesso."""
    x = c.reindex(pd.date_range(B.DA, B.FINE, freq="D") + pd.Timedelta(hours=ore), method="ffill").to_numpy(float)
    return s * (x[1:] / x[:-1] - 1)[:, None] - E.COSTO * np.abs(np.diff(s, axis=0, prepend=np.zeros((1, s.shape[1]))))


def ritardo(b: B.Banco, v8: Path, lavoro: Path) -> pd.DataFrame:
    """Modelli e metodi conosciuti che decidono una volta al giorno, tutto il budget. Chi dal 2023 è sempre rimasto dentro non conta: per lui il ritardo non cambia niente."""
    f = E.apri("modelli", b, v8, lavoro)
    q = uno_per_uno.elenco(f, np.array(list(uno_per_uno.GRUPPI.values()))[f.scheda["file"]], np.arange(len(f.scheda)))
    f.prepara(q["numero"].to_numpy())
    s = [f.blocco(j)[0]["s"] for j in np.array_split(q["numero"].to_numpy(), 24)]
    m, d = famosi.metodi(b, v8, lavoro)
    di_giorno = (d["u"] == 0).all(0) & (d["s"] == d["e"]).all(0)
    s = np.concatenate([*s, d["s"][:, di_giorno]], axis=1).astype(float)
    gruppo = np.r_[q["gruppo"].to_numpy(), np.full(di_giorno.sum(), "metodi conosciuti")]
    versione = np.r_[q["versione"].to_numpy(), np.full(di_giorno.sum(), "solo compra")]
    z = E.settimane("dal 2023")
    conta, righe = ~(s[z.start * 7:z.stop * 7] == 1).all(0), []
    for ore in RITARDI:
        n = 1 + in_ritardo(s, b.ore["close"], ore)
        for p in PEZZI:
            z = E.settimane(p)
            g = n[z.start * 7:z.stop * 7].prod(0) - 1
            for v in ("compra e vende", "solo compra"):
                for k in ("tutti i modelli", *dict.fromkeys(gruppo)):
                    i = conta & (versione == v) & ((gruppo == k) if k != "tutti i modelli" else (gruppo != "metodi conosciuti"))
                    if i.any():
                        righe.append({"gruppo": k, "versione": v, "ore_di_ritardo": ore, "periodo": p, "metodi": int(i.sum()), "in_positivo": (g[i] > 0).mean(), "guadagno_tipico": np.median(g[i])})
    return pd.DataFrame(righe)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--v8", type=Path, required=True)
    a.add_argument("--lavoro", type=Path, required=True)
    a.add_argument("--risultati", type=Path, default=G.BASE / "risultati")
    a.add_argument("--solo", help="una tabella sola")
    x = a.parse_args()
    M.libreria()
    x.risultati.mkdir(parents=True, exist_ok=True)
    banco = B.Banco(B.C.orario())
    for nome, f in (("sicurezza", lambda: sicurezza(banco, x.lavoro)), ("confronto_notizie", lambda: notizie(banco, x.lavoro)), ("confronto_notizie_per_modello", lambda: notizie_per_modello(banco, x.lavoro)), ("confronto_giudice", lambda: giudice(banco, x.v8, x.lavoro)), ("ritardo", lambda: ritardo(banco, x.v8, x.lavoro))):
        if x.solo not in (None, nome):
            continue
        d = f()
        d.to_csv(x.risultati / f"{nome}.csv", index=False, float_format="%.5g")
        print(nome, d.shape, flush=True)
