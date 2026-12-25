"""Le medie mobili hanno contato qualcosa nella storia di BTC? Studio DESCRITTIVO.

Non è un backtest di una strategia: non si simulano operazioni, commissioni o leva.
Si guarda cosa è successo al prezzo DOPO certi eventi e lo si confronta con quello
che succedeva in media in un giorno qualunque (o con linee "finte" di controllo).

Holdout: si usano solo candele chiuse prima di HOLDOUT_START, e un rendimento futuro
viene calcolato solo se la sua finestra finisce prima dell'holdout.

Parti:
  A. golden cross e death cross (50/200, semplici ed esponenziali);
  B. prezzo sopra o sotto la media (50, 100, 200 giorni): cosa succede nei 30 giorni dopo;
  C. Mayer multiple (prezzo / media 200 giorni) e rendimenti a 6 e 12 mesi;
  D. media 200 settimane ai minimi dei cicli;
  E. la media fa da supporto/resistenza? Confronto con linee di controllo parallele;
  F. quante volte il prezzo attraversa la media 200 giorni (falsi segnali).

Uso:  python scripts/study_moving_averages.py   (dopo build_indicators.py)
Output: analysis/medie_mobili.md e analysis/medie_mobili_*.csv
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
IND = REPO / "data" / "btc" / "indicators"
OUT = REPO / "analysis"
TODAY = pd.Timestamp.now(tz="UTC").normalize()
HOLDOUT_START = pd.Timestamp("2025-12-08", tz="UTC")
RNG = np.random.default_rng(0)
TESTS: list[str] = []  # registro di tutti i confronti fatti (per i test multipli)


def load(tf: str) -> pd.DataFrame:
    df = pd.read_csv(IND / f"btc_{tf}.csv", parse_dates=["open_time", "available_at"])
    df = df[df["available_at"] < HOLDOUT_START].reset_index(drop=True)
    return df


def fwd(df: pd.DataFrame, k: int) -> pd.Series:
    """Rendimento logaritmico delle k candele successive (NaN se finirebbe nell'holdout)."""
    return np.log(df["close"].shift(-k) / df["close"])


def pct(x: float) -> str:
    return "n.d." if pd.isna(x) else f"{np.expm1(x) * 100:+.1f}%"


def boot_p(pool: np.ndarray, n: int, observed: float, draws: int = 20000) -> float:
    """Quota di campioni casuali (n giorni qualunque) con media >= osservata, in valore
    assoluto rispetto alla media generale (test a due code)."""
    pool = pool[~np.isnan(pool)]
    if n == 0 or len(pool) == 0:
        return np.nan
    m = np.array([RNG.choice(pool, n).mean() for _ in range(draws)])
    return float((np.abs(m - pool.mean()) >= abs(observed - pool.mean())).mean())


# ------------------------------------------------------------------ A. incroci
def part_a(d: pd.DataFrame) -> tuple[list[str], pd.DataFrame]:
    L, rows = [], []
    H = {"30g": 30, "90g": 90, "180g": 180, "365g": 365}
    F = {h: fwd(d, k) for h, k in H.items()}
    prev90 = np.log(d["close"] / d["close"].shift(90))
    for col, name in [("cross_50_200", "medie semplici 50/200"), ("cross_ema_50_200", "medie esponenziali 50/200")]:
        for sign, label in [(1, "golden cross"), (-1, "death cross")]:
            ev = d.index[d[col] == sign]
            for i in ev:
                rows.append({"tipo": f"{label} ({name})", "data": d.at[i, "open_time"].date(),
                             "prezzo": d.at[i, "close"], "rend_90g_prima": np.expm1(prev90[i]),
                             **{f"rend_{h}_dopo": np.expm1(F[h][i]) for h in H}})
            L.append(f"- **{label.capitalize()} ({name})**: {len(ev)} eventi dal 2011.")
            L.append(f"  - Nei 90 giorni PRIMA dell'incrocio il prezzo si era già mosso in media di "
                     f"{pct(np.nanmean(prev90[ev]))}.")
            for h in H:
                x = F[h][ev].dropna()
                if len(x) < 3:
                    continue
                base = F[h].dropna()
                p = boot_p(F[h].values, len(x), x.mean())
                TESTS.append(f"A {label} {name} {h}")
                L.append(f"  - {h} dopo: media {pct(x.mean())}, mediana {pct(x.median())}, positivi "
                         f"{(x > 0).mean():.0%} (n={len(x)}). Giorno qualunque: media {pct(base.mean())}, "
                         f"positivi {(base > 0).mean():.0%}. p = {p:.2f}")
    return L, pd.DataFrame(rows)


# ------------------------------------------------------------------ B. sopra/sotto la media
def part_b(d: pd.DataFrame) -> list[str]:
    L = []
    f30 = fwd(d, 30)
    vol30 = np.log(d["close"]).diff().shift(-1)[::-1].rolling(30).std()[::-1] * np.sqrt(365)
    step = d.index[(d.index % 30 == 0)]  # un'osservazione ogni 30 giorni: finestre non sovrapposte
    for n in (50, 100, 200):
        a = d[f"above_sma_{n}"]
        s = pd.DataFrame({"a": a[step], "r": f30[step], "v": vol30[step]}).dropna()
        up, dn = s[s.a == 1], s[s.a == 0]
        diff = up.r.mean() - dn.r.mean()
        se = np.sqrt(up.r.var() / len(up) + dn.r.var() / len(dn))
        TESTS.append(f"B sma{n}")
        L.append(f"- **Media {n} giorni** ({len(s)} finestre di 30 giorni non sovrapposte):")
        L.append(f"  - sopra la media ({len(up)} volte): 30 giorni dopo in media {pct(up.r.mean())}, positivi "
                 f"{(up.r > 0).mean():.0%}, volatilità annua {up.v.mean():.0%};")
        L.append(f"  - sotto la media ({len(dn)} volte): in media {pct(dn.r.mean())}, positivi "
                 f"{(dn.r > 0).mean():.0%}, volatilità annua {dn.v.mean():.0%};")
        L.append(f"  - differenza {diff * 100:+.1f} punti log, t = {diff / se:.1f} "
                 f"({'sopra' if abs(diff / se) > 2 else 'sotto'} la soglia convenzionale di 2).")
        yr = d.loc[s.index, "open_time"].dt.year
        for lab, m in [("2011-2017", yr <= 2017), ("2018-holdout", yr >= 2018)]:
            u, b = s[m & (s.a == 1)].r, s[m & (s.a == 0)].r
            L.append(f"  - solo {lab}: sopra {pct(u.mean())} (n={len(u)}), sotto {pct(b.mean())} (n={len(b)})")
    return L


# ------------------------------------------------------------------ C. Mayer multiple
def part_c(d: pd.DataFrame) -> list[str]:
    L = []
    bins = [0, 0.8, 1.0, 1.5, 2.4, 10]
    labels = ["< 0,8", "0,8-1", "1-1,5", "1,5-2,4", "> 2,4"]
    m = pd.cut(d["mayer_multiple"], bins, labels=labels)
    for k, h in [(180, "6 mesi"), (365, "12 mesi")]:
        f = fwd(d, k)
        L.append(f"- **Rendimento a {h}** per fascia di Mayer multiple:")
        for lab in labels:
            x = f[m == lab].dropna()
            if x.empty:
                continue
            yrs = d.loc[x.index, "open_time"].dt.year.nunique()
            L.append(f"  - {lab}: {len(x)} giorni in {yrs} anni diversi; mediana {pct(x.median())}, "
                     f"positivi {(x > 0).mean():.0%}")
        TESTS.append(f"C mayer {h}")
    L.append("- I giorni consecutivi condividono quasi tutta la finestra futura: le osservazioni "
             "indipendenti sono poche (circa una per anno e fascia).")
    return L


# ------------------------------------------------------------------ D. 200 settimane
def part_d(w: pd.DataFrame) -> list[str]:
    L = []
    lows = {"2015": ("2014-10-01", "2015-12-31"), "2018": ("2018-09-01", "2019-03-31"),
            "2022": ("2022-06-01", "2023-01-31")}
    valid = w.dropna(subset=["sma_200"])
    L.append(f"- La media 200 settimane esiste dal {valid['open_time'].iloc[0]:%m/%Y} "
             f"(servono quasi 4 anni di dati). Settimane chiuse sotto: "
             f"{(valid['close'] < valid['sma_200']).sum()} su {len(valid)}.")
    for cyc, (a, b) in lows.items():
        s = valid[(valid.open_time >= a) & (valid.open_time <= b)]
        if s.empty:
            continue
        i = s["low"].idxmin()
        L.append(f"- Minimo del ciclo {cyc} (settimana del {s.at[i, 'open_time']:%d/%m/%Y}): minimo "
                 f"{s.at[i, 'low'] / s.at[i, 'sma_200'] - 1:+.0%} rispetto alla media 200 settimane; "
                 f"chiusure sotto la media nel periodo: {(s['close'] < s['sma_200']).sum()} settimane.")
    L.append("- Sono solo 3 cicli: è una regolarità da tenere d'occhio, non una regola.")
    return L


# ------------------------------------------------------------------ E. supporto / resistenza
def touches(d: pd.DataFrame, line: pd.Series, tol: float, k: int, side: str) -> pd.Series:
    """Esiti dei 'tocchi' di una linea. side='supporto': il prezzo arriva da sopra e la
    sfiora con il minimo; esito 1 se k candele dopo chiude ancora sopra la linea del tocco.
    side='resistenza': arriva da sotto e la sfiora con il massimo; esito 1 se k candele
    dopo chiude ancora sotto. Dopo un evento si saltano k candele (niente doppi conteggi)."""
    c, lo, hi = d["close"].values, d["low"].values, d["high"].values
    ln = line.values
    out, nxt = {}, 0
    for i in range(1, len(d) - k):
        if i < nxt or np.isnan(ln[i]) or np.isnan(ln[i - 1]):
            continue
        if side == "supporto":
            hit = c[i - 1] > ln[i - 1] * (1 + tol) and lo[i] <= ln[i] * (1 + tol)
            res = c[i + k] > ln[i]
        else:
            hit = c[i - 1] < ln[i - 1] * (1 - tol) and hi[i] >= ln[i] * (1 - tol)
            res = c[i + k] < ln[i]
        if hit:
            out[i] = int(res)
            nxt = i + k
    return pd.Series(out, dtype=float)


def part_e() -> tuple[list[str], pd.DataFrame]:
    L, rows = [], []
    cfg = {"4h": (0.005, 6, [50, 100, 200]), "1d": (0.01, 10, [50, 100, 200]), "1w": (0.02, 4, [20, 50, 200])}
    scales = [0.90, 0.95, 1.05, 1.10]
    for tf, (tol, k, ns) in cfg.items():
        d = load(tf)
        for n in ns:
            for side in ("supporto", "resistenza"):
                real = touches(d, d[f"sma_{n}"], tol, k, side)
                plac = pd.concat([touches(d, d[f"sma_{n}"] * s, tol, k, side) for s in scales])
                if len(real) < 10:
                    continue
                diff = real.mean() - plac.mean()
                se = np.sqrt(real.mean() * (1 - real.mean()) / len(real) + plac.mean() * (1 - plac.mean()) / len(plac))
                TESTS.append(f"E {tf} sma{n} {side}")
                rows.append({"timeframe": tf, "media": n, "ruolo": side, "tolleranza": tol, "candele_dopo": k,
                             "n_tocchi": len(real), "tiene_media": real.mean(), "n_controllo": len(plac),
                             "tiene_controllo": plac.mean(), "differenza": diff, "z": diff / se})
    r = pd.DataFrame(rows)
    for _, x in r.iterrows():
        L.append(f"- {x['timeframe']}, media {x['media']}, {x['ruolo']}: tiene {x['tiene_media']:.0%} su "
                 f"{x['n_tocchi']} tocchi; linee di controllo {x['tiene_controllo']:.0%} su {x['n_controllo']}; "
                 f"differenza {x['differenza'] * 100:+.0f} punti (z = {x['z']:.1f})")
    return L, r


# ------------------------------------------------------------------ F. falsi segnali
def part_f(d: pd.DataFrame) -> list[str]:
    a = d["above_sma_200"].dropna()
    flips = a.diff().fillna(0) != 0
    idx = a.index[flips]
    back = [(a.loc[i:i + 10] != a.loc[i]).any() for i in idx]
    yrs = (d.loc[a.index[-1], "open_time"] - d.loc[a.index[0], "open_time"]).days / 365.25
    return [f"- Il prezzo ha attraversato la media 200 giorni {len(idx)} volte in {yrs:.0f} anni "
            f"(circa {len(idx) / yrs:.0f} all'anno).",
            f"- Nel {np.mean(back):.0%} dei casi è tornato dall'altra parte entro 10 giorni: "
            "molti attraversamenti sono falsi segnali."]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    d, w = load("1d"), load("1w")
    a_lines, a_tab = part_a(d)
    b_lines = part_b(d)
    c_lines = part_c(d)
    d_lines = part_d(w)
    e_lines, e_tab = part_e()
    f_lines = part_f(d)
    a_tab.to_csv(OUT / "medie_mobili_incroci.csv", index=False, float_format="%.4f")
    e_tab.to_csv(OUT / "medie_mobili_supporti.csv", index=False, float_format="%.4f")
    L = ["# Medie mobili e prezzo di BTC: cosa è successo in passato", "",
         f"Generato da `scripts/study_moving_averages.py` il {TODAY:%d/%m/%Y}. **Studio descrittivo, non un backtest.**", "",
         f"- Dati CoinMarketCap fino al {HOLDOUT_START:%d/%m/%Y}; gli ultimi 12 mesi (holdout) non sono usati.",
         "- Rendimenti in variazione percentuale; `p` = probabilità di ottenere una differenza così grande "
         "scegliendo a caso lo stesso numero di giorni (sotto 0,05 = difficile da spiegare col caso).",
         f"- Confronti fatti in tutto: **{len(TESTS)}**. Con tanti confronti, qualche p sotto 0,05 esce per caso "
         f"(circa {len(TESTS) * 0.05:.0f} attesi): conta solo ciò che è forte e coerente tra timeframe.", "",
         "## A. Golden cross e death cross (giornaliero)", ""] + a_lines + [
         "", "Elenco degli eventi: `analysis/medie_mobili_incroci.csv`.", "",
         "## B. Prezzo sopra o sotto la media", ""] + b_lines + [
         "", "## C. Mayer multiple (prezzo / media 200 giorni)", ""] + c_lines + [
         "", "## D. Media 200 settimane e minimi dei cicli", ""] + d_lines + [
         "", "## E. La media fa da supporto o resistenza?", "",
         "- **Tocco**: il prezzo arriva da sopra (supporto) o da sotto (resistenza) e la sfiora "
         "(tolleranza 0,5% su 4h, 1% su 1d, 2% su 1w).",
         "- **Tiene**: dopo 6 candele (4h), 10 (1d) o 4 (1w) il prezzo è ancora dalla stessa parte.",
         "- **Linee di controllo**: la stessa media spostata di -10%, -5%, +5%, +10%. Hanno la stessa "
         "forma e lo stesso trend, ma nessun trader le guarda. Se la media vera tiene molto più spesso, "
         "allora conta come livello; se tiene quanto le linee di controllo, l'effetto è solo il trend.", ""] + e_lines + [
         "", "Tabella completa: `analysis/medie_mobili_supporti.csv`.", "",
         "## F. Attraversamenti della media 200 giorni", ""] + f_lines + [""]
    (OUT / "medie_mobili.md").write_text("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    import sys as _guard_sys
    from pathlib import Path as _GuardPath
    _guard_sys.path.insert(0, str(_GuardPath(__file__).resolve().parents[0]))
    from forecast_integrity import block_legacy
    block_legacy("study_moving_averages.py")
    main()
