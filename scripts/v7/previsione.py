"""Previsioni dal vivo v7.0.

    python scripts/v7/previsione.py                               # ogni giorno: una previsione, gli esiti maturati, la verifica delle ore, la pagina da leggere
    python scripts/v7/previsione.py --congela --dati CARTELLA     # una volta sola, con i prezzi giornalieri verificati fino al 07/12/2025

Ogni previsione parte dal prezzo di adesso e vale dalla prima ora intera successiva. Un file per giorno, mai riscritto; gli esiti vanno in file separati.
"""

from __future__ import annotations

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import hashlib
import json
import subprocess
import urllib.request
from pathlib import Path

import comune as C
import numpy as np
import ore_vive as OV
import pandas as pd
import simulatore as S

import fasce as V3
import prospettico_v4 as V4
import volatilita as V

VERSIONE = "v7.0"
CARTELLA = C.BASE / "prospettico"
SPEC, FORME, ALBERI = (CARTELLA / f for f in ("specifica_v7.0.json", "forme_v7.0.csv", "alberi_v7.0.csv"))
SPEC_V3 = C.REPO / "analysis" / "backtest-v3" / "prospettico" / "specifica_v3.0.json"
URL = "https://www.bitstamp.net/api/v2/ohlc/btcusd/"
GIORNI_LETTI = 231                                              # 200 per il livello medio della volatilità, 30 perché il filtro vada a regime
MAI_PRIMA = pd.Timestamp("2026-05-09", tz="UTC")                # i prezzi messi da parte finiscono l'8/05/2026: non si scaricano
LIVELLI = (40000, 45000, 50000, 55000, 60000)                   # sempre questi, più i multipli di 5.000 $ entro il 25% dal prezzo
GARE = ((45000, 55000), (40000, 55000), (45000, 60000), (40000, 60000))      # queste se il prezzo sta in mezzo, più i due multipli di 5.000 $ più vicini
GRADINO, ATTORNO = 5000, 0.25
TOCCHI, DIREZIONI, FASCE, TEMPO = (1, 3, 7, 14, 30, 60, 90), (7, 30, 90, 180, 365), (7, 30, 90), 90
FORMULE = ("senza ciclo", "con il ciclo")                       # la prima è la principale
PERCORSI = 10_000
MARGINE = pd.Timedelta(minutes=10)                              # se all'ora mancano meno di 10 minuti, si parte da quella dopo
ORA, GIORNO = pd.Timedelta(hours=1), pd.Timedelta(days=1)
CODICE = ("comune.py", "simulatore.py", "ore.py", "ore_vive.py", "previsione.py")


def impronta(*file: Path) -> str:
    return hashlib.sha256(b"".join(Path(f).read_bytes() for f in file)).hexdigest()


def codice() -> str:
    return impronta(*(C.QUI / f for f in CODICE), Path(V4.__file__), Path(V.__file__))


# ---------------------------------------------------------------- prezzi
def scarica(adesso: pd.Timestamp) -> pd.DataFrame:
    """Candele orarie Bitstamp degli ultimi 231 giorni. L'ultima è quella in corso: la sua chiusura è il prezzo di adesso."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    da, righe = adesso.floor("D") - GIORNI_LETTI * GIORNO, []
    if da < MAI_PRIMA:
        raise ValueError("La finestra comprende prezzi messi da parte")
    while da <= adesso:
        q = urllib.request.Request(f"{URL}?step=3600&limit=1000&start={int(da.timestamp())}", headers={"User-Agent": "btc-pricepredictor/7"})
        with urllib.request.urlopen(q, timeout=60) as r:
            righe += json.load(r)["data"]["ohlc"]
        da += 1000 * ORA
    return candele(pd.DataFrame(righe), adesso)


def candele(x: pd.DataFrame, adesso: pd.Timestamp) -> pd.DataFrame:
    x = x.astype(float).drop_duplicates("timestamp").sort_values("timestamp")
    x.index = pd.to_datetime(x.pop("timestamp"), unit="s", utc=True).dt.as_unit("ns") + ORA
    x = x[x.index - ORA <= adesso][[*C.OHLC, "volume"]].rename_axis("t")
    attese = pd.date_range(adesso.floor("D") - GIORNI_LETTI * GIORNO + ORA, adesso.floor("h") + ORA, freq="h")
    if not x.index.equals(attese.as_unit("ns")) or not (x[C.OHLC] > 0).all().all():
        raise ValueError("Candele orarie mancanti, doppie o non valide")
    return x


# ---------------------------------------------------------------- congelamento
def congela(d: pd.DataFrame, ore: pd.DataFrame, storico: dict, adesso: pd.Timestamp, cartella: Path = CARTELLA) -> dict:
    """Tutti i numeri che servono a emettere, stimati una volta sola sui prezzi fino al 07/12/2025."""
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    cartella.mkdir(parents=True, exist_ok=True)
    s = S.Stato(d, "orario", ore)
    i = len(d) - 1
    p, k = s.passato(i), np.arange(s.inizio, len(d))
    r, h, fase = s.r[k], s.h[k, p["g"]], (s.t[k] - S.GENESI).days.to_numpy()
    storica = r.sum() / h.sum()
    ciclo = S.spinta_ciclo(fase, r, h, np.arange(S.ANNI4), storica)
    forme = pd.DataFrame(np.column_stack([p["Z"], p["m"]]), columns=["massimo", "minimo", "chiusura", "varianza"]).sort_values("chiusura")
    with (cartella / FORME.name).open("x") as f:
        forme.to_csv(f, index=False, float_format="%.6f")
    alberi, basi = OV.addestra(ore)
    with (cartella / ALBERI.name).open("x") as f:
        alberi.to_csv(f, index=False)
    spec = {"versione": VERSIONE, "congelata_utc": adesso.isoformat(timespec="seconds"), "stimata_fino_a": (d.index[-1] - GIORNO).date().isoformat(), "a": float(p["a"]), "f": float(p["f"]), "percorsi": PERCORSI,
            "spinta_storica": round(float(storica), 6), "spinta_ciclo_per_fase": [round(float(x), 6) for x in ciclo], "alberi": basi, "ore_dal_vivo_da": adesso.ceil("D").isoformat(),
            "sha256": {FORME.name: impronta(cartella / FORME.name), ALBERI.name: impronta(cartella / ALBERI.name), V4.SPEC.name: impronta(V4.SPEC), SPEC_V3.name: impronta(SPEC_V3)},
            "metodi": {"tocchi": "media tra v4.0 e il simulatore (scelta dopo i risultati); accanto i due metodi", "gare e direzione": "simulatore, volatilità dalle candele orarie, spinta storica; accanto il ciclo di 4 anni", "fasce": "v3.0 (volatilità EWMA)", "prossime ore": "alberi decisionali su candele orarie"}, "storico": storico}
    with (cartella / SPEC.name).open("x") as f:
        f.write(json.dumps(spec, ensure_ascii=False, indent=1) + "\n")
    return spec


def carica(cartella: Path = CARTELLA) -> dict:
    """Specifica, forme dei giorni passati e alberi, con le impronte controllate."""
    s = json.loads((cartella / SPEC.name).read_text())
    for f, x in ((cartella / FORME.name, FORME.name), (cartella / ALBERI.name, ALBERI.name), (V4.SPEC, V4.SPEC.name), (SPEC_V3, SPEC_V3.name)):
        if impronta(f) != s["sha256"][x]:
            raise ValueError(f"{x} è cambiato dopo il congelamento")
    return {"s": s, "forme": pd.read_csv(cartella / FORME.name).to_numpy(float), "alberi": pd.read_csv(cartella / ALBERI.name, float_precision="round_trip"),
            "v4": json.loads(V4.SPEC.read_text()), "v3": json.loads(SPEC_V3.read_text())}


# ---------------------------------------------------------------- previsione
def volatilita_oggi(d: pd.DataFrame, ore: pd.DataFrame, a: float, f: float) -> tuple[float, float]:
    """Varianza prevista per il prossimo giorno e livello medio, con gli stessi conti di simulatore.Stato ma sui soli giorni letti."""
    M = pd.Series(S.misura(d, "orario", ore), d.index).ffill(limit=2)
    L = (np.log(d["close"]).diff() ** 2).rolling(S.LUNGO).mean()
    x = pd.DataFrame({"L": L, "x": M * L / M.rolling(S.LUNGO).mean()}).dropna().to_numpy()
    if len(x) < 25:
        raise ValueError("Troppi pochi giorni per la volatilità")
    h = x[0, 0]
    for livello, oggi in x[1:]:
        h = (1 - f) * livello + a * oggi + (f - a) * h
    return h, x[-1, 0]


def livelli(p0: float) -> list[int]:
    vicini = range(int(p0 * (1 - ATTORNO) // GRADINO + 1) * GRADINO, int(p0 * (1 + ATTORNO) // GRADINO) * GRADINO + 1, GRADINO)
    return sorted(v for v in {*LIVELLI, *vicini} if v != p0)


def gare(p0: float) -> list[tuple[int, int]]:
    g = int(p0 // GRADINO) * GRADINO
    return list(dict.fromkeys(x for x in ((g, g + GRADINO), *GARE) if x[0] < p0 < x[1]))


def pareggio(w: tuple[np.ndarray, ...], g: float, u: float) -> float:
    """Prezzo di partenza da cui i due livelli hanno la stessa probabilità di arrivare per primi."""
    a, b = float(g), float(u)
    for _ in range(14):
        m = (a + b) / 2
        su, giu, _ = S.gara(*w, g / m - 1, u / m - 1)
        a, b = (m, b) if su < giu else (a, m)
    return round((a + b) / 2, 0)


def emetti(ore: pd.DataFrame, k: dict, adesso: pd.Timestamp, commit: str, emessa: pd.Timestamp) -> dict:
    """`adesso`: quando si sono letti i prezzi. `emessa`: quando si scrive la previsione."""
    s, p0 = k["s"], float(ore["close"].iloc[-1])
    chiuse = ore[ore.index <= adesso]
    d = C.raggruppa(chiuse, "D")
    inizio = (emessa + MARGINE).ceil("h")
    h, L = volatilita_oggi(d, chiuse, s["a"], s["f"])
    p = {"h": h, "L": L, "a": s["a"], "f": s["f"], "Z": k["forme"][:, :3], "m": k["forme"][:, 3]}
    lungo = max(DIREZIONI)
    x = S.percorsi(p, lungo, s["percorsi"], np.random.default_rng([C.SEME, inizio.date().toordinal()]))
    fase = ((inizio - S.GENESI).days + 1 + np.arange(lungo)) % S.ANNI4
    W = {FORMULE[0]: S.con_spinta(x, np.full(lungo, s["spinta_storica"])), FORMULE[1]: S.con_spinta(x, np.array(s["spinta_ciclo_per_fase"])[fase])}
    d230 = d.iloc[-V4.P.FINESTRA:]
    scale = V4.scale_oggi(d230, k["v4"])
    e = float(np.sqrt(max(float(V.ewma(np.log(d230["close"]).diff() ** 2, k["v3"]["ewma_lambda"]).iloc[-1]), V.PAVIMENTO) / 365))
    q = {f"{a:.0%}": (V3.LIVELLI.index(z), V3.LIVELLI.index(round(1 - z, 2))) for a, z in ((0.7, 0.15), (0.8, 0.10))}
    X = OV.ingredienti(chiuse).to_numpy()[-1:]
    tondo = lambda v: round(float(v), 4)  # noqa: E731
    tocchi, chi, breve = {}, {}, {n: tuple(z[:TEMPO] for z in w[1:]) for n, w in W.items()}
    for g, u in gare(p0):
        chi[f"{g}|{u}"] = {n: dict(zip(("prima_su", "prima_giu", "nessuno"), map(tondo, S.gara(*w, g / p0 - 1, u / p0 - 1)))) | {"pareggio_usd": pareggio(w, g, u)} for n, w in breve.items()}
    for g in TOCCHI:
        sim = {n: S.tocchi(*w[:2], [v / p0 - 1 for v in livelli(p0)], [g])[0] for n, w in breve.items()}
        v4 = [V4.probabilita(p0, v, g, k["v4"], scale)["p"] for v in livelli(p0)]
        tocchi[str(g)] = {str(v): {"p": tondo((v4[j] + sim[FORMULE[0]][j]) / 2), "v4.0": tondo(v4[j]), "simulatore": tondo(sim[FORMULE[0]][j]), "simulatore con il ciclo": tondo(sim[FORMULE[1]][j])} for j, v in enumerate(livelli(p0))}
    return {"versione": s["versione"], "emessa_utc": emessa.isoformat(timespec="seconds"), "vale_da_utc": inizio.isoformat(), "prezzo_usd": p0, "prezzo_letto_utc": adesso.isoformat(timespec="seconds"), "ultima_ora_chiusa_utc": chiuse.index[-1].isoformat(), "fonte": "Bitstamp BTC/USD, candele orarie",
            "commit": commit, "sha256_codice": codice(), "sha256_dati_letti": hashlib.sha256(ore.to_csv().encode()).hexdigest(), "volatilita_annua": tondo(np.sqrt(365 * h)), "tocchi": tocchi,
            "chi_arriva_prima_entro_90_giorni": chi,
            "piu_alto_di_adesso": {str(g): {n: tondo((w[0][g - 1] > 0).mean()) for n, w in W.items()} for g in DIREZIONI},
            "fasce_usd": {str(g): {n: [round(p0 * float(np.exp(k["v3"]["quantili"][str(g)]["chiusura"][j] * e * np.sqrt(g))), 2) for j in jj] for n, jj in q.items()} for g in FASCE},
            "prossime_ore_piu_alto": {str(n): tondo(OV.probabilita(X, k["alberi"], n, s["alberi"][str(n)]["base"])[0]) for n in OV.ORIZZONTI}}


def scrivi(f: Path, x: dict) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("x", encoding="utf-8") as h:                    # "x": fallisce se esiste già
        h.write(json.dumps(x, ensure_ascii=False, allow_nan=False, indent=1) + "\n")


# ---------------------------------------------------------------- esiti
def finestra(f: dict, ore: pd.DataFrame, giorni: int) -> pd.DataFrame | None:
    """Le candele orarie chiuse della finestra, solo se ci sono tutte."""
    a = pd.Timestamp(f["vale_da_utc"])
    w = ore[(ore.index > a) & (ore.index <= a + giorni * GIORNO)]
    return w if len(w) == 24 * giorni else None


def arrivo(w: pd.DataFrame, giu: float, su: float) -> str:
    s, z = S.primo((w["high"].to_numpy() >= su)[:, None])[0], S.primo((w["low"].to_numpy() <= giu)[:, None])[0]
    return "nessuno" if s == z == len(w) else "ordine_non_osservabile" if s == z else "prima_su" if s < z else "prima_giu"


def esito(f: dict, ore: pd.DataFrame, giorni: int, spec: dict) -> dict | None:
    """L'esito di un orizzonte, solo a finestra finita. `ore`: candele chiuse."""
    t1, p0 = pd.Timestamp(f["vale_da_utc"]) + giorni * GIORNO, f["prezzo_usd"]
    w = finestra(f, ore, giorni) if giorni <= TEMPO else None
    if t1 not in ore.index or (w is None and giorni <= TEMPO):
        return None
    c = float(ore["close"].loc[t1])
    o = {"emessa_utc": f["emessa_utc"], "giorni": giorni, "fine_utc": t1.isoformat(), "chiusura_usd": c}
    if w is not None:
        lo, hi = float(w["low"].min()), float(w["high"].max())
        T = f["tocchi"][str(giorni)]
        y = {v: (lo <= float(v)) if float(v) < p0 else (hi >= float(v)) for v in T}
        o |= {"minimo_usd": lo, "massimo_usd": hi, "toccati": [int(v) for v in y if y[v]], "brier_tocchi": {m: round(float(np.mean([(x[m] - y[v]) ** 2 for v, x in T.items()])), 5) for m in next(iter(T.values()))}}
    if str(giorni) in f["piu_alto_di_adesso"]:
        su, base = c > p0, spec["storico"]["piu_alto"].get(str(giorni))
        o |= {"piu_alto": su, "brier_direzione": {n: round((p - su) ** 2, 5) for n, p in f["piu_alto_di_adesso"][str(giorni)].items()} | ({"frequenza storica": round((base - su) ** 2, 5)} if base else {})}
    if str(giorni) in f["fasce_usd"]:
        o |= {"dentro_fascia": {n: a <= c <= b for n, (a, b) in f["fasce_usd"][str(giorni)].items()}}
    if giorni == TEMPO:
        o["chi_e_arrivato_prima"] = {}
        for n, p in f["chi_arriva_prima_entro_90_giorni"].items():
            a = arrivo(w, *map(float, n.split("|")))
            o["chi_e_arrivato_prima"][n] = {"esito": a} | ({f"perdita {m}": round(-float(np.log((x[a] * PERCORSI + 0.5) / (PERCORSI + 1))), 5) for m, x in p.items()} if a in ("prima_su", "prima_giu", "nessuno") else {})
    return o


def verifica_ore(ore: pd.DataFrame, k: dict, giorno: pd.Timestamp, P: dict[int, np.ndarray]) -> dict | None:
    """Il modello orario congelato su tutte le 24 ore di una giornata UTC finita."""
    q = (ore.index >= giorno) & (ore.index < giorno + GIORNO)
    if q.sum() != 24 or ore.index[-1] < giorno + GIORNO + (max(OV.ORIZZONTI) - 1) * ORA:
        return None
    out = {"giorno": giorno.date().isoformat(), "versione": k["s"]["versione"]}
    for h, p in P.items():
        r = C.dopo(ore["close"].to_numpy(float), h)[q]
        x, su, base = p[q], r > 0, k["s"]["alberi"][str(h)]["su"]
        g = np.sign(x - 0.5) * r
        out[f"{h}h"] = {"ore": 24, "azzeccate": int(((x > 0.5) == su).sum()), "salite": int(su.sum()), "somma_brier": round(float(((x - su) ** 2).sum()), 5), "somma_brier_base": round(float(((base - su) ** 2).sum()), 5),
                        "guadagno_lordo_pct": round(100 * float(g.sum()), 4), "convinte": int((np.abs(x - 0.5) >= 0.1).sum()), "convinte_azzeccate": int((((x > 0.5) == su) & (np.abs(x - 0.5) >= 0.1)).sum())}
    return out


# ---------------------------------------------------------------- pagina
def numero(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def pct(p: float) -> str:
    return "meno dell'1%" if p < 0.01 else "più del 99%" if p > 0.99 else f"{100 * p:.0f}%"


def pagina(k: dict, cartella: Path) -> str:
    leggi = lambda c: [json.loads(f.read_text()) for f in sorted((cartella / c).glob("*.json"))]  # noqa: E731
    F, E, H, st = leggi("previsioni"), leggi("esiti"), leggi("ore"), k["s"]["storico"]
    f, (a, b) = F[-1], FORMULE
    quando = lambda t: f"{pd.Timestamp(t):%d/%m/%Y alle %H:%M} UTC"  # noqa: E731
    out = ["# Ultima previsione v7.0", "", f"Emessa il {quando(f['emessa_utc'])}. Prezzo in quel momento: **{numero(f['prezzo_usd'])} $**. Vale dal {quando(f['vale_da_utc'])}.", "",
           "È ricerca, non un consiglio di investimento.", "", "## Chi arriva prima, entro 90 giorni", "", "Pareggio: se il prezzo di partenza fosse più alto di così, sarebbe più probabile il livello sopra.", ""]
    for n, p in f["chi_arriva_prima_entro_90_giorni"].items():
        g, u = (numero(float(v)) for v in n.split("|"))
        x, y = p[a], p[b]
        out.append(f"- **{g} o {u} $:** prima {g} **{pct(x['prima_giu'])}**, prima {u} **{pct(x['prima_su'])}**, nessuno dei due {pct(x['nessuno'])}. Con il ciclo di 4 anni: {pct(y['prima_giu'])}, {pct(y['prima_su'])}, {pct(y['nessuno'])}. Pareggio a {numero(x['pareggio_usd'])} $.")
    out += ["", "## Probabilità di toccare un livello", "", "Conta anche un tocco di un istante. Tra parentesi i due metodi di cui il numero è la media: v4.0 e simulatore.", ""]
    for v in f["tocchi"]["7"]:
        d = f"{100 * (float(v) / f['prezzo_usd'] - 1):+.1f}%".replace(".", ",").replace("-", "−")
        out.append(f"- **{numero(float(v))} $** ({d}): " + "; ".join(f"{g} giorni **{pct(x['p'])}** ({pct(x['v4.0'])} e {pct(x['simulatore'])})" for g in (7, 30, 90) for x in [f["tocchi"][str(g)][v]]) + ".")
    out += ["", "## Dove sarà il prezzo", ""]
    for g in DIREZIONI:
        x, z = f["piu_alto_di_adesso"][str(g)], f["fasce_usd"].get(str(g))
        out.append(f"- **Tra {g} giorni:** " + (f"7 volte su 10 tra {numero(z['70%'][0])} e {numero(z['70%'][1])} $; " if z else "") + f"più alto di adesso {pct(x[a])}, con il ciclo {pct(x[b])}." + ("" if str(g) not in st["piu_alto"] else f" Dal 2017 è successo nel {pct(st['piu_alto'][str(g)])} dei casi."))
    out += ["", "## Prossime ore", "", f"- Dalle {pd.Timestamp(f['ultima_ora_chiusa_utc']):%H:%M} UTC: più alto dopo 1 ora {pct(f['prossime_ore_piu_alto']['1'])}, dopo 4 ore {pct(f['prossime_ore_piu_alto']['4'])}. Serve a verificare il modello, non a operare: le commissioni superano il vantaggio.", "",
            "## Quanto fidarsi", "", *(f"- {r}" for r in st["affidabilita"]), "", "## Verifica dal vivo", "", f"- **Previsioni emesse:** {len(F)}. **Finestre finite:** {len(E)}. Nessun giudizio prima di 30 finestre non sovrapposte."]
    for g in TOCCHI:
        z = [e["brier_tocchi"] for e in E if e["giorni"] == g and "brier_tocchi" in e]
        if z:
            m = {k: f"{np.mean([x[k] for x in z]):.3f}".replace(".", ",") for k in ("p", "v4.0", "simulatore")}
            out.append(f"- **Tocchi a {g} {'giorno' if g == 1 else 'giorni'}:** errore {m['p']} (v4.0 {m['v4.0']}, simulatore {m['simulatore']}) su {len(z)} finestre, sovrapposte.")
    for g in FASCE:
        z = [e["dentro_fascia"]["70%"] for e in E if e["giorni"] == g]
        if z:
            out.append(f"- **Fascia al 70% a {g} giorni:** prezzo dentro {sum(z)} volte su {len(z)}.")
    for h in OV.ORIZZONTI:
        z = [x[f"{h}h"] for x in H]
        if z:
            n = sum(x["ore"] for x in z)
            out.append(f"- **Modello a {h} {'ora' if h == 1 else 'ore'}:** {sum(x['azzeccate'] for x in z)} giuste su {n} ({100 * sum(x['azzeccate'] for x in z) / n:.1f}%); dire sempre «su» ne avrebbe azzeccate il {100 * sum(x['salite'] for x in z) / n:.1f}%.")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- ogni giorno
def passo(ore: pd.DataFrame, k: dict, adesso: pd.Timestamp, commit: str, cartella: Path = CARTELLA, emessa: pd.Timestamp | None = None) -> list[str]:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    note, chiuse = [], ore[ore.index <= adesso]
    f = cartella / "previsioni" / f"{adesso:%Y-%m-%d}.json"
    if f.exists():
        note.append(f"previsione del {adesso:%d/%m/%Y} già presente")
    else:
        scrivi(f, emetti(ore, k, adesso, commit, emessa or pd.Timestamp.now(tz="UTC").as_unit("ns")))
        note.append(f"emessa la previsione del {adesso:%d/%m/%Y}")
    n = 0
    for f in sorted((cartella / "previsioni").glob("*.json")):
        x = json.loads(f.read_text())
        for g in sorted({*TOCCHI, *DIREZIONI}):
            e = cartella / "esiti" / f"{f.stem}_{g:03d}.json"
            if not e.exists() and (o := esito(x, chiuse, g, k["s"])):
                scrivi(e, o)
                n += 1
    note.append(f"{n} finestre finite")
    da, n = max(pd.Timestamp(k["s"]["ore_dal_vivo_da"]), chiuse.index[0].ceil("D") + (OV.SERVONO // 24 + 1) * GIORNO), 0
    giorni = [g for g in pd.date_range(da, adesso.floor("D"), freq="D") if not (cartella / "ore" / f"{g:%Y-%m-%d}.json").exists()]
    if giorni:
        X = OV.ingredienti(chiuse).to_numpy()
        P = {h: OV.probabilita(X, k["alberi"], h, k["s"]["alberi"][str(h)]["base"]) for h in OV.ORIZZONTI}
        for g in giorni:
            if o := verifica_ore(chiuse, k, g, P):
                scrivi(cartella / "ore" / f"{g:%Y-%m-%d}.json", o)
                n += 1
    note.append(f"{n} giornate di ore verificate")
    (cartella / "ULTIMA.md").write_text(pagina(k, cartella), encoding="utf-8")
    return note


def storico(risultati: Path) -> dict:
    """Quello che la pagina dice sull'affidabilità, letto dai risultati pubblicati."""
    leggi, uno = lambda n: pd.read_csv(risultati / f"{n}.csv"), lambda v: f"{100 * v:.1f}%".replace(".", ",")  # noqa: E731
    b = leggi("simulatore_bersagli").query("spinta == 'storica'").set_index("bersaglio")
    y = leggi("controllo_gare").set_index("gara").loc["45 o 55"]
    f = leggi("controllo_fasce").query("metodo == 'V3' and fascia == '70%'").set_index("giorni")["dentro"]
    a = leggi("controllo_alberi").query("modello == 'dal vivo' and borsa == 'Bitstamp' and ritardo_ore == 0 and anno == 'tutti'").set_index("ore")
    r90 = b.loc["direzione 90 giorni"]
    return {"piu_alto": {str(h): round(float(b.loc[f"direzione {h} giorni", "successo_sopra"]), 4) for h in (7, 30, 90)},
            "affidabilita": [f"**45.000 o 55.000 $:** dal 2017, partendo alle distanze del 28/12/2026 (−7,6% e +12,9%), il lato basso è arrivato prima {100 * (1 - y['prima_su']):.0f} volte su 100. Con l'incertezza statistica: da {100 * (1 - y['ic_alto']):.0f} a {100 * (1 - y['ic_basso']):.0f}.",
                             f"**Direzione a 90 giorni:** il simulatore è troppo ottimista. In media diceva {100 * r90['previsto_sopra']:.0f}%, è successo nel {100 * r90['successo_sopra']:.0f}% dei casi.",
                             f"**Fasce al 70%:** dal 2017 il prezzo è rimasto dentro {100 * f[7]:.0f} volte su 100 a 7 giorni, {100 * f[30]:.0f} a 30 e {100 * f[90]:.0f} a 90.",
                             f"**Prossime ore:** nel 2018-25 il modello ha azzeccato il {uno(a.loc[1, 'azzeccate'])} delle ore e il {uno(a.loc[4, 'azzeccate'])} dei periodi di 4 ore, su {numero(a.loc[1, 'casi'])} prove."]}


def main() -> None:
    # Audit: nessuna lettura/scrittura reale senza nuova approvazione verificata.
    raise RuntimeError('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')
    a = argparse.ArgumentParser()
    a.add_argument("--congela", action="store_true")
    a.add_argument("--dati", type=Path)
    x = a.parse_args()
    adesso = pd.Timestamp.now(tz="UTC").as_unit("ns")
    if x.congela:
        import dati
        d = dati.carica(x.dati)
        d.index = d.index.as_unit("ns")
        congela(d, C.orario(), storico(C.BASE / "risultati"), adesso)
        print("congelata:", SPEC)
        return
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=C.REPO, capture_output=True, text=True, check=True).stdout.strip()
    k = carica()
    ore = scarica(adesso)
    print("; ".join(passo(ore, k, adesso, commit)))


if __name__ == "__main__":
    main()
