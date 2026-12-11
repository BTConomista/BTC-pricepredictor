"""Genera data/INVENTARIO.md: l'elenco completo dei dati raccolti, per area.

Uso:  python scripts/make_inventory.py   (da rilanciare dopo ogni download)
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
BTC = ROOT / "data" / "btc"

# area del README -> categorie del catalogo
AREAS = {
    "Prezzi BTC": [],
    "Macro USA: inflazione": ["inflazione"],
    "Versioni storiche ALFRED (macro USA)": ["vintage"],
    "Macro USA: lavoro": ["lavoro"],
    "Crescita, PIL, fiducia, immobiliare": ["crescita", "immobiliare", "sentiment_macro"],
    "Aspettative (inflazione, tassi, case, lavoro, borsa)": ["aspettative"],
    "Debito pubblico e conti pubblici": ["fiscale"],
    "Politica monetaria e liquidità": ["politica_monetaria", "liquidita"],
    "Tassi e obbligazioni USA": ["tassi", "obbligazioni"],
    "Tassi esteri (Europa, Giappone)": ["tassi_esteri"],
    "Credito e stress finanziario": ["credito"],
    "Volatilità e incertezza": ["volatilita", "incertezza", "geopolitica", "crisi_bancarie"],
    "Calendario eventi macro (FOMC)": ["eventi_macro"],
    "Azionario USA": ["azionario"],
    "Grandi tecnologiche": ["azionario_tech"],
    "Azionario estero": ["azionario_estero"],
    "Futures (indici, Treasury, valute)": ["futures"],
    "Posizionamento, open interest e funding (CFTC, Binance)": ["posizionamento", "derivati", "derivati_crypto"],
    "Capitalizzazioni di mercato": ["capitalizzazione", "mercato"],
    "Valute": ["valute"],
    "Metalli": ["metalli"],
    "Energia e materie prime": ["energia", "agricole", "materie_prime"],
    "Mining (aziende e hardware)": ["mining", "hardware_mining"],
    "Crypto, ETF e azioni legate a BTC": ["crypto", "etf_btc", "crypto_equity", "stablecoin"],
    "Dominance (BTC, ETH, altcoin, stablecoin)": ["dominance"],
    "On-chain": ["onchain_attivita", "onchain_mining", "onchain_supply", "onchain_exchange",
                 "onchain_infrastruttura", "onchain_holder", "onchain_valutazione"],
    "Sentiment e attenzione": ["sentiment", "attenzione"],
    "Placebo (controllo dei falsi positivi)": ["placebo"],
}
STATUS = {"ok": "ok", "serve_vintage": "serve vintage", "rivista_senza_vintage": "rivista",
          "rischio_hindsight": "**hindsight**", "vintage": "tutte le versioni"}


def btc_section() -> list[str]:
    out = ["Fonti incrociate per scovare gli errori di una sola piattaforma (`data/btc/`).", ""]
    rows = []
    for f in sorted(BTC.glob("*.csv")):
        df = pd.read_csv(f, usecols=[0])
        d = pd.to_datetime(df.iloc[:, 0], utc=True)
        rows.append(f"- `{f.name}`: {d.min():%Y-%m-%d} → {d.max():%Y-%m-%d}, {len(df):,} righe")
    return out + rows


def main() -> None:
    cat = pd.read_csv(ROOT / "data" / "external" / "catalog.csv")
    used = {c for cs in AREAS.values() for c in cs}
    missing = sorted(set(cat["category"]) - used)
    areas = dict(AREAS)
    if missing:
        areas["Altro"] = missing
    lines = [
        "# Inventario dei dati raccolti",
        "",
        "Generato da `scripts/make_inventory.py` a partire da `data/external/catalog.csv`. Non modificarlo a mano.",
        "",
        f"- **{len(cat)} serie esterne** più i prezzi BTC da 9 fonti.",
        "- Stato point-in-time: " + ", ".join(f"{STATUS[k]} {v}" for k, v in cat["pit_status"].value_counts().items()) + ".",
        "  - *ok*: utilizzabile per addestrare.",
        "  - *serve vintage*: rivista dopo l'uscita; prima di usarla servono le versioni storiche ALFRED.",
        "  - *rivista*: rivista da una fonte che non conserva le versioni passate.",
        "  - *hindsight*: ricostruita col senno di poi, da escludere.",
        "  - *tutte le versioni*: tabella delle versioni ALFRED, da leggere con `as_known_at()`.",
        "  - Versioni ALFRED: la data di uscita viene da ALFRED, l'ora è assegnata per serie e non verificata uscita per uscita (`release_time_verified = False`).",
        "",
        "Colonne: serie, descrizione, frequenza, periodo coperto, stato.",
        "",
        "## Indice",
        "",
    ]
    lines += [f"- [{a}](#{a.lower().replace(' ', '-').replace(',', '').replace(':', '').replace('(', '').replace(')', '')})"
              for a in areas]
    for area, cats in areas.items():
        lines += ["", f"## {area}", ""]
        if area == "Prezzi BTC":
            lines += btc_section()
            continue
        sub = cat[cat["category"].isin(cats)].sort_values(["category", "file"])
        for _, r in sub.iterrows():
            proxy = f" — *proxy di {r['proxy_of']}, non un sostituto*" if isinstance(r.get("proxy_of"), str) and r["proxy_of"] else ""
            lines.append(f"- `{r['file']}`: {r['description']} ({r['frequency']}, {r['first']} → {r['last']}; "
                         f"{STATUS[r['pit_status']]}){proxy}")
    tfp = ROOT / "data" / "external" / "timeframes" / "catalog.csv"
    if tfp.exists():
        tf = pd.read_csv(tfp)
        tf["fonte"] = tf["base_file"].str.split("/").str[0].replace({"timeframes": "yahoo"})
        lines += ["", "## Altri timeframe (1h, 4h, 1d, 1w, 1M)", "",
                  f"Generati da `scripts/download_intraday.py` e `scripts/build_timeframes.py`: **{len(tf)} file**, "
                  "elencati uno per uno in [`external/timeframes/catalog.csv`](external/timeframes/catalog.csv). "
                  "Stesse convenzioni delle candele BTC; stesso stato point-in-time della serie di partenza.", ""]
        for t in ["1h", "4h", "1d", "1w", "1M"]:
            sub = tf[tf["timeframe"] == t]
            if len(sub):
                by = ", ".join(f"{k} {v}" for k, v in sub["fonte"].value_counts().items())
                lines.append(f"- **{t}**: {len(sub)} file ({by}), dal {pd.to_datetime(sub['first']).min():%d/%m/%Y}")
    out = ROOT / "data" / "INVENTARIO.md"
    out.write_text("\n".join(lines) + "\n")
    print(f"{out}: {len(cat)} serie in {len(areas)} aree")


if __name__ == "__main__":
    main()
