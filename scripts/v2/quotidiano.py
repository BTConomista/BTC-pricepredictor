"""Passo giornaliero di tutte le specifiche prospettiche attive. E' il solo comando che l'attivita' pianificata lancia.

  python scripts/v2/quotidiano.py

1. scarica le ultime chiusure dalla fonte registrata; 2. emette la previsione del giorno per ogni specifica attiva, se manca;
3. valuta quelle scadute; 4. riscrive STATO.md, il riassunto leggibile. Previsioni ed esiti gia' scritti non si toccano mai.
Una specifica nuova si aggiunge a PASSI: l'attivita' pianificata non va riscritta.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent.parent / "v3"), str(Path(__file__).resolve().parent.parent / "v4")]
import pandas as pd  # noqa: E402

import esperimenti as X  # noqa: E402
import prospettico as P  # noqa: E402
import prospettico_v3 as P3  # noqa: E402
import prospettico_v31 as P31  # noqa: E402
import prospettico_v4 as P4  # noqa: E402
import volatilita as V  # noqa: E402

STATO = P.CARTELLA / "STATO.md"


def leggi(cartella: Path) -> list[dict]:
    return [json.loads(z) for f in sorted(Path(cartella).glob("*.jsonl")) for z in f.read_text().splitlines()]


def passo_v2(d, sha, preso, ora, cartella=P.CARTELLA) -> list[str]:
    """Emette e valuta la v2.0. Ritorna le righe di resoconto."""
    spec = json.loads((P.CARTELLA / f"specifica_{P.VERSIONE}.json").read_text())
    giorno, note = (d.index[-1] - pd.Timedelta(days=1)).date().isoformat(), []
    if (cartella / "previsioni" / f"{giorno}.jsonl").exists():
        note.append(f"v2.0: previsione sulla chiusura del {giorno} già presente")
    else:
        P.salva(P.emetti(d, spec, datetime.now(timezone.utc) if ora is None else ora, preso, sha, X.commit()), cartella / "previsioni")
        note.append(f"v2.0: emessa la previsione sulla chiusura del {giorno}")
    n = 0
    for f in sorted((cartella / "previsioni").glob("*.jsonl")):
        r = [json.loads(z) for z in f.read_text().splitlines()]
        for h in V.ORIZZONTI:
            g = cartella / "esiti" / f"{f.stem}_h{h:02d}.jsonl"
            e = [] if g.exists() else P.esiti([z for z in r if z["horizon_days"] == h], d, preso)
            if e:
                g.parent.mkdir(parents=True, exist_ok=True)
                with g.open("x") as k:
                    k.write("".join(json.dumps(z) + "\n" for z in e))
                n += 1
    return note + [f"v2.0: {n} nuovi gruppi di esiti"]


def stato_v2(cartella=P.CARTELLA) -> list[str]:
    r = leggi(cartella / "previsioni")
    ultimo = max(x["origin_close_utc"] for x in r)
    u = [x for x in r if x["origin_close_utc"] == ultimo]
    prende = lambda e, m, h: next(x for x in u if x["experiment_id"] == e and x["model_id"] == m and x["horizon_days"] == h)  # noqa: E731
    k = lambda v: f"{v:,.0f}".replace(",", ".")  # noqa: E731
    out = ["## Volatilità, intervalli e barriere (v2.0)", "", f"Ultima chiusura usata: {(pd.Timestamp(ultimo) - pd.Timedelta(days=1)):%d/%m/%Y}, {k(u[0]['origin_price_usd'])} $. Intervalli e volatilità con GARCH.", ""]
    for h in V.ORIZZONTI:
        q, v = prende("V2-2A-intervalli", "GARCH", h)["forecast"], prende("V2-1-volatilita", "GARCH", h)["forecast"]["vol_annua"]
        out.append(f"- **{h} {'giorno' if h == 1 else 'giorni'}** (chiusura del {pd.Timestamp(prende('V2-1-volatilita', 'GARCH', h)['target_at_utc']) - pd.Timedelta(days=1):%d/%m/%Y}): "
                   f"50% tra {k(q['q25_usd'])} e {k(q['q75_usd'])} $; 90% tra {k(q['q05_usd'])} e {k(q['q95_usd'])} $; volatilità annua {100 * v:.0f}%.")
    e = leggi(cartella / "esiti")
    out += ["", f"Giorni emessi: {len({x['origin_close_utc'] for x in r})}. Errore medio finora, modello GARCH contro il suo benchmark (più basso è meglio):", ""]
    for h in V.ORIZZONTI:
        for esp, base, m, nome in (("V2-1-volatilita", "PERS30", "qlike", "volatilità, QLIKE"), ("V2-2A-intervalli", "EMP", "pinball_pct", "intervalli, pinball %")):
            z = {b: [x["loss"][m] for x in e if x["experiment_id"] == esp and x["model_id"] == b and x["horizon_days"] == h] for b in ("GARCH", base)}
            if z["GARCH"]:
                out.append(f"- {h}g, {nome}: {sum(z['GARCH']) / len(z['GARCH']):.3f} contro {sum(z[base]) / len(z[base]):.3f} ({len(z['GARCH'])} esiti)")
    return out + ([] if e else ["- nessun esito maturato"])


def passo_v3(d, sha, preso, ora) -> list[str]:
    return P3.passo(d, sha, preso, ora, X.commit())


def passo_v31(d, sha, preso, ora) -> list[str]:
    return P31.passo(d, sha, preso, ora, X.commit())


def passo_v4(d, sha, preso, ora) -> list[str]:
    return P4.passo(d, sha, preso, ora, X.commit())


def stato_ciclo() -> list[str]:
    s = json.loads(P3.SPEC.read_text())
    return ["## Calendario del ciclo (v3.0, congelato)", "", "Date attese dagli intervalli dei tre crolli oltre il 75%. Tre casi soli: indicazione, non previsione affidabile.", "",
            *[f"- {x['evento']}: intorno al {x['data_attesa'][8:]}/{x['data_attesa'][5:7]}/{x['data_attesa'][:4]}" for x in s["calendario"]]]


PASSI, STATI = [passo_v2, passo_v3, passo_v31, passo_v4], [stato_v2, P4.stato, P3.stato, P31.stato, stato_ciclo]


def main():
    d, sha, preso = P.recenti(datetime.now(timezone.utc), os.environ.get("EXPLORE21_KEY"))
    note, errori = [], []
    for p in PASSI:                                                            # un guasto in una specifica non ferma le altre
        try:
            note += p(d, sha, preso, None)
        except Exception as e:  # noqa: BLE001
            errori.append(f"ERRORE in {p.__name__}: {e!r}")
    falliti = len(errori)
    righe = ["# Stato delle previsioni", "", f"Riscritto dal passo giornaliero il {preso:%d/%m/%Y} alle {preso:%H:%M} UTC. Gli originali sono nei file `.jsonl` e non cambiano mai.", ""]
    for s in STATI:
        try:
            righe += s() + [""]
        except Exception as e:  # noqa: BLE001
            errori.append(f"ERRORE nel riassunto {s.__name__}: {e!r}")
    if errori:
        righe += ["## Problemi", "", *[f"- {e}" for e in errori], ""]
    STATO.write_text("\n".join(righe) + "\nData: Explore21 (https://charts.explore21.com), CC BY 4.0. Ricerca, non un consiglio di investimento.\n")
    print("\n".join(note + errori + [str(STATO)]))
    if falliti == len(PASSI):                 # si ferma solo se non è uscita nessuna previsione
        raise SystemExit(1)


if __name__ == "__main__":
    main()
