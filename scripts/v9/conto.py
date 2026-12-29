"""Backtest V9: compila e chiama il motore del budget (conto.c). In fondo, lo stesso conto scritto in modo semplice, un metodo e una regola alla volta, per i controlli."""

from __future__ import annotations

import ctypes
import hashlib
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

SORGENTE = Path(__file__).with_name("conto.c")
OPZIONI = ["-O3", "-march=native", "-mprefer-vector-width=512", "-ffast-math", "-fno-finite-math-only", "-shared", "-fPIC"]
TIPI = ("fisso", "importo", "freq_soglia", "freq_lineare", "kelly", "fiducia", "fiducia_soglia", "somma", "curva", "perse_di_fila", "vinte_di_fila", "martingala", "antimartingala", "dalembert", "controdalembert",
        "carta_dd", "compra_dd", "stop_mese", "cppi", "tipp", "stop_giocata", "media_ribasso", "piramide", "graduale", "fresco", "maturo", "contesto", "vol_propria", "prodotto", "ultime_giocate", "kelly_giocate",
        "clima", "clima_fiducia", "ottima", "banda", "media", "migliore")
FINESTRE = (7, 14, 30, 60, 90, 180, 365, None)                                 # le stesse di conto.c; None: tutta la storia
MEDIE = (30, 90, 200)
CLASSI, QUOTE = 8, (0.25, 0.50, 0.75, 1.0)                                    # classi al massimo per clima; quote provate dalla regola «ottima»
F, I = np.float32, np.int32
_lib = None


def libreria() -> ctypes.CDLL:
    global _lib
    if _lib is None:
        k = hashlib.sha256(SORGENTE.read_bytes() + " ".join(OPZIONI).encode()).hexdigest()[:16]
        so = Path(tempfile.gettempdir()) / f"conto_v9_{os.getuid()}_{k}.so"
        if not so.exists():
            prova = so.with_suffix(f".{os.getpid()}")
            subprocess.run([os.environ.get("CC", "gcc"), *OPZIONI, "-o", str(prova), str(SORGENTE), "-lm"], check=True, capture_output=True)
            os.replace(prova, so)
        _lib = ctypes.CDLL(str(so))
    return _lib


def _p(x: np.ndarray):
    return x.ctypes.data_as(ctypes.c_void_p)


def _c(x, tipo=F) -> np.ndarray:
    return np.ascontiguousarray(x, tipo)


def corri(d: dict[str, np.ndarray], regole: pd.DataFrame, contesto: tuple[np.ndarray, np.ndarray], calendario: tuple[np.ndarray, np.ndarray], climi: np.ndarray, costo: float, lato: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """d: g, x, u, s, e (giorni x metodi). climi: classe di ogni giorno (giorni x climi). Ritorna guadagno netto, esposizione e cambi per regola, settimana e metodo."""
    T, M = d["g"].shape
    R, su, giu = len(regole), _c(contesto[0]), _c(contesto[1])
    if su.shape != giu.shape or su.shape[0] != T or T % 7 or not all(d[k].shape == (T, M) for k in "xuse"):
        raise ValueError("Forme disallineate")
    a, b, k = (np.empty((R, T // 7, M), F) for _ in range(3))
    G, X, U, S, E = (_c(d[q]) for q in "gxuse")
    L = _c(np.zeros(M) if lato is None else lato)
    q = {c: _c(regole[c], t) for c, t in (("tipo", I), ("a", F), ("b", F), ("k", F), ("finestra", I), ("j1", I), ("j2", I))}
    anno, mese = (_c(x, np.uint8) for x in calendario)
    cl = _c(climi, I)
    if cl.shape[0] != T or cl.min() < 0 or cl.max() >= CLASSI:
        raise ValueError("Climi sbagliati")
    e = libreria().corri(T, M, R, su.shape[1], ctypes.c_float(costo), _p(G), _p(X), _p(U), _p(S), _p(E), _p(L), _p(su), _p(giu), _p(q["tipo"]), _p(q["a"]), _p(q["b"]), _p(q["k"]), _p(q["finestra"]), _p(q["j1"]), _p(q["j2"]), _p(anno), _p(mese), cl.shape[1], _p(cl),
                         _p(a), _p(b), _p(k))
    if e:
        raise RuntimeError(f"Motore: errore {e}")
    return a, b, k


def riassumi(a: np.ndarray, b: np.ndarray, k: np.ndarray, periodi: list[tuple[int, int]], mu, risparmi=(0.0,)) -> dict[str, np.ndarray]:
    """Per regola, periodo e metodo. `cresce` ha anche il costo (regole, costi, periodi, metodi): 1,20 vuol dire +20%. `t`: abilità netta in errori standard."""
    R, W, M = a.shape
    P, Q = len(periodi), len(risparmi)
    o = {n: np.empty((R, P, M), F) for n in ("e1", "e2", "espo", "cambi", "caduta")} | {"cresce": np.empty((R, Q, P, M), F)}
    da, fino, m, r = _c([x for x, _ in periodi], I), _c([x for _, x in periodi], I), _c(mu), _c(risparmi)
    libreria().riassumi(R, W, M, P, Q, _p(da), _p(fino), _p(m), _p(r), _p(a), _p(b), _p(k), _p(o["cresce"]), _p(o["e1"]), _p(o["e2"]), _p(o["espo"]), _p(o["cambi"]), _p(o["caduta"]))
    with np.errstate(divide="ignore", invalid="ignore"):
        o["t"] = np.where(o["e2"] > 0, o["e1"] / np.sqrt(o["e2"]), np.nan).astype(F)
    return o


# ---------------------------------------------------------------- lo stesso conto, scritto in modo semplice
def semplice(d: dict[str, np.ndarray], regole: pd.DataFrame, contesto: tuple[np.ndarray, np.ndarray], calendario: tuple[np.ndarray, np.ndarray], climi: np.ndarray, costo: float, lato: float = 0.0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Un metodo solo (vettori lunghi quanto i giorni), in doppia precisione. Serve a controllare il motore: lento apposta."""
    taglia, segno = (lambda v: min(1.0, max(0.0, v))), (lambda v: 1 if v > 1e-6 else -1 if v < -1e-6 else 0)
    g, x, u, s, e = (np.asarray(d[q], float) for q in "gxuse")
    T, R = len(g), len(regole)
    A, B, K = (np.zeros((R, T // 7)) for _ in range(3))
    n, viva = np.zeros(T), np.zeros(T, bool)
    q = regole.to_dict("records")
    conto = [{"w": 1.0, "w0": 1.0, "p": 0.0, "anno": 1.0, "mese": 1.0, "picco": 1.0, "fermo": False, "f": 0.0} for _ in q]
    carta = picco = 1.0
    giocate: list[float] = []                                                  # risultati delle giocate chiuse
    tp, durata, da, dc, wr = 0.0, 0, 0.5, 0.5, 0.5
    foto: list[list[float]] = []                                               # conti di tutte le regole la sera prima di ogni primo del mese
    for t in range(T):
        chiude = t > 0 and viva[t - 1] and (u[t - 1] > 1e-6 or segno(s[t]) != segno(e[t - 1]))
        if chiude:
            giocate.append(tp)
            v = 1 if tp > 0 else -1
            da, dc, wr, tp = min(1, max(0.1, da - 0.1 * v)), min(1, max(0.1, dc + 0.1 * v)), wr + ((v > 0) - wr) * 0.1, 0.0
        if chiude or segno(s[t]) == 0:
            durata = 0
        fila = next((i for i, v in enumerate(reversed(giocate)) if (v > 0) != (giocate[-1] > 0)), len(giocate)) if giocate else 0
        perse, vinte = (0, fila) if giocate and giocate[-1] > 0 else (fila, 0)
        dd = 1 - carta / picco
        curva = np.cumsum(n[:t])
        ieri = [o["w"] for o in conto]
        for r, z in enumerate(q):
            o, tipo, a, b, k = conto[r], TIPI[z["tipo"]], z["a"], z["b"], z["k"]
            w = FINESTRE[z["finestra"]] or t
            h = slice(max(0, t - w), t)
            y1, y2, vinti, attivi = n[h].sum(), (n[h] ** 2).sum(), int((viva[h] & (n[h] > 0)).sum()), int(viva[h].sum())
            if tipo == "fisso":
                f = a
            elif tipo == "importo":
                o["anno"] = o["w"] if calendario[0][t] else o["anno"]
                f = min(1, a * o["anno"] / o["w"])
            elif tipo == "freq_soglia":
                f = 1 if vinti + k / 2 > a * (attivi + k) + 1e-3 else b
            elif tipo == "freq_lineare":
                f = taglia(((vinti + k / 2) / (attivi + k) - 0.5) / a)
            elif tipo == "kelly":
                f = taglia(a * (y1 / (attivi + k)) / ((y2 + 1e-9) / (attivi + 1e-6)))
            elif tipo in ("fiducia", "fiducia_soglia"):
                f = y1 / math.sqrt(y2 + 1e-9)
                f = taglia(f / a) if tipo == "fiducia" else 1 if f > a else b
            elif tipo == "somma":
                f = 1 if a * y1 > 0 else b
            elif tipo == "curva":
                m = MEDIE[z["finestra"]]
                f = 1 if t and a * (curva[-1] - curva[max(0, t - m):].mean()) > 1e-5 else b
            elif tipo in ("perse_di_fila", "vinte_di_fila"):
                f = (b if perse >= a else k) if tipo[0] == "p" else 1 if vinte >= a else b
            elif tipo in ("martingala", "antimartingala"):
                f = min(1, a * 2 ** min(10, perse if tipo[0] == "m" else vinte))
            elif tipo in ("dalembert", "controdalembert"):
                f = da if tipo[0] == "d" else dc
            elif tipo in ("carta_dd", "compra_dd"):
                f = taglia(1 - dd / a if tipo == "carta_dd" else dd / a)
            elif tipo == "stop_mese":
                o["mese"] = o["w"] if calendario[1][t] else o["mese"]
                f = 0 if o["w"] / o["mese"] - 1 < -a or o["w"] / o["mese"] - 1 > b else 1
            elif tipo == "cppi":
                o["anno"] = o["w"] if calendario[0][t] else o["anno"]
                f = taglia(a * (1 - b * o["anno"] / o["w"]))
            elif tipo == "tipp":
                o["picco"] = max(o["picco"], o["w"])
                f = taglia(a * (1 - b * o["picco"] / o["w"]))
            elif tipo == "stop_giocata":
                o["fermo"] = tp < -a or tp > b or (o["fermo"] and not chiude)
                f = 0 if o["fermo"] else 1
            elif tipo in ("media_ribasso", "piramide"):
                f = min(1, 0.25 + 0.25 * math.floor(max(0.0, -tp if tipo[0] == "m" else tp) / a))
            elif tipo == "graduale":
                f = min(1, (durata + 1) / a)
            elif tipo in ("fresco", "maturo"):
                f = float(durata < a) if tipo == "fresco" else float(durata >= a)
            elif tipo == "contesto":
                v = s[t] if abs(s[t]) > 1e-6 else lato
                p, m = contesto[0][t, z["j1"]], contesto[1][t, z["j1"]]
                f = p if v > 1e-6 else m if v < -1e-6 else (p + m) / 2
            elif tipo == "vol_propria":
                f = min(1, a / math.sqrt(y2 * 365 / max(1, min(t, w)) + 1e-9))
            elif tipo == "prodotto":
                f = conto[z["j1"]]["f"] * conto[z["j2"]]["f"]
            elif tipo == "ultime_giocate":
                f = 1 if wr > a else b
            elif tipo == "kelly_giocate":
                v, m = [y for y in giocate if y > 0], [-y for y in giocate if y <= 0]
                p = (len(v) + k / 2) / (len(giocate) + k)
                f = taglia(a * (p / ((sum(m) + 1e-4) / (len(m) + 1e-2)) - (1 - p) / ((sum(v) + 1e-4) / (len(v) + 1e-2)))) if giocate else 0
            elif tipo in ("clima", "clima_fiducia"):
                uguali = n[:t][climi[:t, z["j1"]] == climi[t, z["j1"]]]
                f = (1 if uguali.sum() > 0 else b) if tipo == "clima" else taglia(uguali.sum() / (a * math.sqrt((uguali ** 2).sum() + 1e-9)))
            elif tipo == "ottima":
                y = [0.0, *(np.log(np.maximum(0.05, 1 + v * n[:t])).sum() for v in QUOTE)]
                f = (0.0, *QUOTE)[int(np.argmax(y))]
            elif tipo == "banda":
                f = conto[z["j1"]]["f"] if abs(conto[z["j1"]]["f"] - o["f"]) > a else o["f"]
            elif tipo == "media":
                f = np.mean([conto[i]["f"] for i in range(z["j1"], z["j2"] + 1)])
            elif tipo == "migliore":
                if calendario[1][t] or t == 0:
                    prima = foto[-12] if a > 0 and len(foto) >= 12 else [1.0] * R
                    meglio = 0.0
                    for i in range(z["j1"], z["j2"] + 1):
                        v = ieri[i] / prima[i] if a > 0 else ieri[i]
                        if v > meglio * 1.00001:                               # a parità vale la prima dell'elenco
                            o["scelta"], meglio = i, v
                f = conto[o["scelta"]]["f"]
            o["f"] = f
            cambi = abs(f * s[t] - o["p"]) + f * u[t]
            o["w"] *= max(0.05, 1 + f * g[t] - costo * cambi)
            o["p"] = f * e[t]
            B[r, t // 7] += f * x[t]
            K[r, t // 7] += cambi
            if t % 7 == 6:
                A[r, t // 7], o["w0"] = o["w"] / o["w0"] - 1, o["w"]
        if calendario[1][t]:
            foto.append(ieri)
        n[t] = g[t] - costo * (abs(s[t] - (e[t - 1] if t else 0)) + u[t])
        viva[t] = abs(x[t]) > 1e-6 or u[t] > 1e-6
        carta *= max(0.05, 1 + n[t])
        picco, tp, durata = max(picco, carta), tp + n[t], durata + int(viva[t])
    return A, B, K
