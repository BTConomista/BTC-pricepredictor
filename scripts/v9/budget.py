"""Backtest V9: le regole sul budget. Ogni riga dice quanta parte del budget dare a un metodo oggi, da 0 a 1, sapendo solo il passato.

L'elenco è fissato prima di vedere i risultati. Il contesto (mercato, notizie, sentiment, probabilità dei modelli) arriva da contesto.py come due colonne: quota per chi vuole comprare, quota per chi vuole vendere.
"""

from __future__ import annotations

import conto as M
import numpy as np
import pandas as pd

TUTTA = M.FINESTRE.index(None)
W = {n: k for k, n in enumerate(M.FINESTRE)}                                   # giorni -> indice della finestra
NOME = {7: "7 giorni", 14: "14 giorni", 30: "30 giorni", 60: "60 giorni", 90: "90 giorni", 180: "6 mesi", 365: "un anno", None: "tutto il passato"}


BANDE = ("oscillazioni di Bitcoin al 40% l'anno", "in proporzione al modello a ore", "in proporzione a quanto è sicuro il guadagno passato, tutto il passato", "mezzo Kelly, tutto il passato", "titoli delle notizie: con il tono")
CLIMI = ("tendenza e volatilità", "Fear & Greed", "tono delle notizie", "giorno della settimana")


def elenco(contesti: list[str]) -> pd.DataFrame:
    """Una riga per regola: gruppo, nome, tipo del motore, parametri. `contesti`: nomi delle colonne del contesto."""
    R: list[dict] = []

    def r(gruppo, nome, tipo, a=1.0, b=0.0, k=0.0, finestra=0, j1=0, j2=0):
        R.append({"gruppo": gruppo, "nome": nome, "tipo": M.TIPI.index(tipo), "a": a, "b": b, "k": k, "finestra": finestra, "j1": j1, "j2": j2})

    # A. quota fissa
    for q in (1.0, 0.5, 0.25, 0.10):
        r("fissa", f"fissa {q:.0%}", "fisso", q)
    r("fissa", "importo fisso, rivisto a gennaio", "importo", 1.0)
    r("fissa", "importo fisso del 25%, rivisto a gennaio", "importo", 0.25)

    # B. probabilità: quante volte il metodo ha avuto ragione finora
    for n in (90, 365, None):
        r("probabilità", f"tutto se ha azzeccato più del 50% dei giorni, {NOME[n]}", "freq_soglia", 0.50, 0, 30, W[n])
        r("probabilità", f"in proporzione alla probabilità (0 al 50%, tutto al 60%), {NOME[n]}", "freq_lineare", 0.10, 0, 30, W[n])
    r("probabilità", "tutto se ha azzeccato più del 53%, un anno", "freq_soglia", 0.53, 0, 30, W[365])
    r("probabilità", "tutto se ha azzeccato più del 55%, un anno", "freq_soglia", 0.55, 0, 30, W[365])
    for n in (365, None):
        for q, s in ((1.0, "Kelly intero"), (0.5, "mezzo Kelly"), (0.25, "un quarto di Kelly")):
            r("probabilità", f"{s}, {NOME[n]}", "kelly", q, 0, 90, W[n])
    r("probabilità", "un decimo di Kelly, tutto il passato", "kelly", 0.10, 0, 90, TUTTA)
    r("probabilità", "Kelly intero sulle giocate", "kelly_giocate", 1.0, 0, 10)
    r("probabilità", "un quarto di Kelly sulle giocate", "kelly_giocate", 0.25, 0, 10)
    for n in (90, 365, None):
        r("probabilità", f"in proporzione a quanto è sicuro il guadagno passato, {NOME[n]}", "fiducia", 2.0, 0, 0, W[n])
    r("probabilità", "tutto se il guadagno passato è sicuro all'80%, un anno", "fiducia_soglia", 0.84, 0, 0, W[365])
    r("probabilità", "tutto se il guadagno passato è sicuro al 90%, tutto il passato", "fiducia_soglia", 1.28, 0, 0, TUTTA)
    r("probabilità", "tutto se il guadagno passato è sicuro al 95%, tutto il passato", "fiducia_soglia", 1.64, 0, 0, TUTTA)

    # C. ultimi risultati
    for n in (7, 14, 30, 60, 90, 180, 365):
        r("ultimi risultati", f"solo se è in guadagno negli ultimi {NOME[n]}" if n < 180 else f"solo se è in guadagno in {NOME[n]}", "somma", 1.0, 0, 0, W[n])
    for n in (7, 30, 90, 365):
        r("ultimi risultati", f"solo se è in perdita negli ultimi {NOME[n]}" if n < 180 else f"solo se è in perdita in {NOME[n]}", "somma", -1.0, 0, 0, W[n])
    r("ultimi risultati", "tutto se è in guadagno in 90 giorni, altrimenti un quarto", "somma", 1.0, 0.25, 0, W[90])
    for i, n in enumerate(M.MEDIE):
        r("ultimi risultati", f"solo se la curva dei guadagni è sopra la sua media di {n} giorni", "curva", 1.0, 0, 0, i)
    r("ultimi risultati", "solo se la curva dei guadagni è sotto la sua media di 90 giorni", "curva", -1.0, 0, 0, 1)
    for n in (2, 3, 5):
        r("ultimi risultati", f"fermo dopo {n} giocate perse di fila, finché non ne azzecca una", "perse_di_fila", n, 0, 1)
    r("ultimi risultati", "solo dopo una giocata vinta", "vinte_di_fila", 1, 0)
    r("ultimi risultati", "solo dopo una giocata persa", "perse_di_fila", 1, 1, 0)
    r("ultimi risultati", "solo se ha vinto più di metà delle ultime giocate", "ultime_giocate", 0.5, 0)
    r("ultimi risultati", "martingala: raddoppia dopo ogni perdita, da un ottavo", "martingala", 1 / 8)
    r("ultimi risultati", "martingala: raddoppia dopo ogni perdita, da un trentaduesimo", "martingala", 1 / 32)
    r("ultimi risultati", "antimartingala: raddoppia dopo ogni vincita, da un ottavo", "antimartingala", 1 / 8)
    r("ultimi risultati", "d'Alembert: +10 punti dopo una perdita, −10 dopo una vincita", "dalembert")
    r("ultimi risultati", "d'Alembert al contrario: +10 punti dopo una vincita, −10 dopo una perdita", "controdalembert")
    for q in (0.10, 0.20, 0.40):
        r("ultimi risultati", f"meno budget man mano che il metodo scende dal massimo, zero a −{q:.0%}", "carta_dd", q)
    r("ultimi risultati", "più budget man mano che il metodo scende dal massimo, tutto a −20%", "compra_dd", 0.20)

    # D. rischio
    for n in (30, 90):
        for o in (0.20, 0.40):
            r("rischio", f"budget per avere oscillazioni del {o:.0%} l'anno, dagli ultimi {n} giorni del metodo", "vol_propria", o, 0, 0, W[n])
    r("rischio", "fermo fino a fine mese dopo −5%", "stop_mese", 0.05, 99.0)
    r("rischio", "fermo fino a fine mese dopo −10%", "stop_mese", 0.10, 99.0)
    r("rischio", "fermo fino a fine mese dopo +10%", "stop_mese", 0.99, 0.10)
    r("rischio", "fermo fino a fine mese dopo −5% o +10%", "stop_mese", 0.05, 0.10)
    r("rischio", "si salva l'80% del capitale di gennaio (CPPI, 3 volte il cuscino)", "cppi", 3.0, 0.80)
    r("rischio", "si salva l'80% del massimo raggiunto (TIPP, 3 volte il cuscino)", "tipp", 3.0, 0.80)
    r("rischio", "si salva il 90% del massimo raggiunto (TIPP, 5 volte il cuscino)", "tipp", 5.0, 0.90)

    # E. come si entra e si esce da una giocata
    for q in (0.03, 0.05, 0.10):
        r("giocata", f"stop alla giocata a −{q:.0%}", "stop_giocata", q, 99.0)
    r("giocata", "obiettivo della giocata a +5%", "stop_giocata", 99.0, 0.05)
    r("giocata", "obiettivo della giocata a +10%", "stop_giocata", 99.0, 0.10)
    r("giocata", "stop a −5% e obiettivo a +10%", "stop_giocata", 0.05, 0.10)
    r("giocata", "mediare al ribasso: un quarto, più un quarto ogni −3%", "media_ribasso", 0.03)
    r("giocata", "aggiungere quando va bene: un quarto, più un quarto ogni +3%", "piramide", 0.03)
    r("giocata", "entrare un quinto al giorno", "graduale", 5.0)
    r("giocata", "entrare un ventesimo al giorno", "graduale", 20.0)
    r("giocata", "solo i primi 3 giorni di ogni giocata", "fresco", 3.0)
    r("giocata", "solo i primi 10 giorni di ogni giocata", "fresco", 10.0)
    r("giocata", "solo dopo 3 giorni che il segnale regge", "maturo", 3.0)

    # F. in quali climi il metodo ha funzionato finora
    for j, n in enumerate(CLIMI):
        r("climi", f"solo nel clima in cui finora ha guadagnato: {n}", "clima", j1=j)
        r("climi", f"in proporzione a quanto è sicuro il guadagno passato nello stesso clima: {n}", "clima_fiducia", 2.0, j1=j)
    r("probabilità", "la quota fissa che finora avrebbe reso di più (0, 25, 50, 75 o 100%)", "ottima")

    # G. contesto: mercato, probabilità dei modelli, notizie, sentiment, caso
    for j, c in enumerate(contesti):
        g, n = c.split(": ", 1)
        r(g, n, "contesto", j1=j)

    # H. due regole insieme, scelte prima
    dove = {x["nome"]: i for i, x in enumerate(R)}
    coppie = [("mezzo Kelly, tutto il passato", "oscillazioni di Bitcoin al 40% l'anno"), ("solo se è in guadagno in un anno", "oscillazioni di Bitcoin al 40% l'anno"), ("solo se è in guadagno in un anno", "con la tendenza dei 200 giorni"),
              ("solo se è in guadagno in un anno", "in proporzione al modello a ore"), ("in proporzione a quanto è sicuro il guadagno passato, tutto il passato", "con la tendenza dei 200 giorni"),
              ("in proporzione al modello a ore", "oscillazioni di Bitcoin al 40% l'anno"), ("con la tendenza dei 200 giorni", "oscillazioni di Bitcoin al 40% l'anno"),
              ("meno budget man mano che il metodo scende dal massimo, zero a −20%", "oscillazioni di Bitcoin al 40% l'anno"), ("con la tendenza dei 200 giorni", "titoli delle notizie: con il tono"),
              ("solo se è in guadagno in un anno", "titoli delle notizie: con il tono"), ("si salva l'80% del massimo raggiunto (TIPP, 3 volte il cuscino)", "oscillazioni di Bitcoin al 40% l'anno")]
    for a, b in coppie:
        if a in dove and b in dove:
            r("due insieme", f"{a} × {b}", "prodotto", j1=dove[a], j2=dove[b])

    # I. meno cambi: ci si sposta solo quando la quota giusta è lontana almeno 20 punti da quella che si ha
    for n in BANDE:
        if n in dove:
            r("meno cambi", f"{n}, solo spostamenti di oltre 20 punti", "banda", 0.20, j1=dove[n])

    # L. tutte le regole insieme: la media, e quella che finora ha reso di più su quel metodo (scelta il primo del mese)
    q = pd.DataFrame(R)
    fine = int((~q["gruppo"].isin(["a caso", "due insieme", "meno cambi"])).to_numpy().nonzero()[0].max())      # i budget a caso stanno dopo tutte le altre
    for g in ("probabilità", "ultimi risultati", "notizie e sentiment"):
        i = np.flatnonzero(q["gruppo"].to_numpy() == g)
        if len(i):
            i = max(np.split(i, np.flatnonzero(np.diff(i) > 1) + 1), key=len)
            r("tutte insieme", f"media delle regole: {g}", "media", j1=int(i[0]), j2=int(i[-1]))
    r("tutte insieme", "media di tutte le regole", "media", j1=0, j2=fine)
    r("tutte insieme", "ogni mese la regola che finora ha reso di più su questo metodo", "migliore", 0, j1=0, j2=fine)
    r("tutte insieme", "ogni mese la regola che ha reso di più negli ultimi 12 mesi su questo metodo", "migliore", 1, j1=0, j2=fine)
    return pd.DataFrame(R)


FISSE = ("fissa 100%", "fissa 50%", "fissa 25%", "fissa 10%")


def controlla(R: pd.DataFrame, colonne: int) -> None:
    if R["nome"].duplicated().any() or (R.loc[R["tipo"] == M.TIPI.index("contesto"), "j1"] >= colonne).any():
        raise ValueError("Regole doppie o contesto mancante")
    p = R[R["tipo"].isin([M.TIPI.index(k) for k in ("prodotto", "banda", "media", "migliore")])]
    if (np.maximum(p["j1"], p["j2"]).to_numpy() >= p.index.to_numpy()).any():
        raise ValueError("Una regola fatta di altre deve venire dopo le sue parti")


def solo_metodo(R: pd.DataFrame) -> np.ndarray:
    """Vero per le regole che guardano solo il metodo: i suoi risultati, il suo rischio, le sue giocate. Falso per quelle che usano, anche in parte, un'idea sul mercato (tendenza, halving, modelli, notizie) o la sorte."""
    tipo, q = [M.TIPI[t] for t in R["tipo"]], R["j1"].to_numpy()
    j2, o = R["j2"].to_numpy(), np.zeros(len(R), bool)
    for r, t in enumerate(tipo):                                               # chi è fatto di altre regole viene sempre dopo di loro
        o[r] = False if t == "contesto" else o[q[r]] and o[j2[r]] if t == "prodotto" else o[q[r]] if t == "banda" else o[q[r]:j2[r] + 1].all() if t in ("media", "migliore") else True
    return o
