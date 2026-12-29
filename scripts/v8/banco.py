"""Backtest V8: il banco di prova. Un metodo è una posizione tra -1 e +1 decisa alla chiusura di una candela: guadagna il rendimento della candela dopo, meno i costi.

Prova: 01/01/2024 - 07/12/2025 (101 settimane). Controprova: 2018-2023 (313 settimane). Di ogni metodo restano tre numeri per settimana: guadagno, esposizione, costi.
"""

from __future__ import annotations

import itertools
import sys
from pathlib import Path

QUI = Path(__file__).resolve().parent
sys.path[:0] = [str(QUI), str(QUI.parent / "v7")]
import comune as C  # noqa: E402  (imposta anche i percorsi di V6, V4, V3 e V2)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

BASE = C.REPO / "analysis" / "backtest-v8"
DA, META, FINE = (pd.Timestamp(x, tz="UTC").as_unit("ns") for x in ("2018-01-01", "2024-01-01", C.FINE))
SETTIMANE, PRIMA = (FINE - DA).days // 7, (META - DA).days // 7                # 414 in tutto, 313 di controprova
PASSI = {"1h": 168, "2h": 84, "4h": 42, "6h": 28, "8h": 21, "12h": 14, "1d": 7, "1w": 1}      # candele per settimana
PASSATO, PROVA = slice(0, PRIMA), slice(PRIMA, SETTIMANE)
BIENNI = {"2018-19": slice(0, 104), "2020-21": slice(104, 209), "2022-23": slice(209, 313), "2024-25": slice(313, 414)}
ANNO24, ANNO25 = slice(313, 366), slice(366, 414)                              # 2024 e 2025, a settimane intere
COSTO, SOSIA = 0.001, 0.70                                                     # costo per ogni cambio di posizione di 1; correlazione oltre la quale due metodi sono sosia
VERSIONI = ("compra e vende", "solo compra", "solo vende")
VERSI = ("segui", "contrario")
SEME, GIRI = C.SEME, C.GIRI
F = np.float32


class Banco:
    """Rendimenti sulle griglie di decisione. `ore`: candele orarie, indice = chiusura."""

    def __init__(self, ore: pd.DataFrame):
        self.ore, self.t, self.r = ore, {}, {}
        for k, m in PASSI.items():
            t = pd.date_range(DA, FINE, freq=pd.Timedelta(hours=168 // m))
            x = ore["close"].reindex(t).to_numpy(float)
            if not np.isfinite(x).all():
                raise ValueError("Mancano candele orarie")
            self.t[k], self.r[k] = t[:-1], x[1:] / x[:-1] - 1

    def su(self, x: np.ndarray, indice: pd.DatetimeIndex, passo: str) -> np.ndarray:
        """Stati decisi alle chiusure `indice`, letti sulla griglia di decisione: vale l'ultima chiusura."""
        i = indice.searchsorted(self.t[passo], side="right") - 1
        if (i < 0).any():
            raise ValueError("Storia troppo corta")
        return x[i]

    def media(self, passo: str, dove: slice) -> float:
        m = PASSI[passo]
        return float(self.r[passo][dove.start * m:dove.stop * m].mean())

    def settimane(self, P: np.ndarray, passo: str, pezzo: int = 400) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Guadagno lordo, esposizione (in candele) e costi: (settimane, 2, metodi). Prima la parte comprata, poi quella venduta."""
        m, r = PASSI[passo], self.r[passo].astype(F)[:, None]
        G, X, K = (np.empty((SETTIMANE, 2, P.shape[1]), F) for _ in range(3))
        for a in range(0, P.shape[1], pezzo):
            p = np.nan_to_num(P[:, a:a + pezzo].astype(F))
            somma = lambda v: v.reshape(SETTIMANE, m, -1).sum(1)  # noqa: E731
            for j, q in enumerate((np.maximum(p, 0), np.minimum(p, 0))):
                G[:, j, a:a + pezzo], X[:, j, a:a + pezzo] = somma(q * r), somma(q)
                K[:, j, a:a + pezzo] = COSTO * somma(np.abs(np.diff(q, axis=0, prepend=np.zeros((1, q.shape[1]), F))))
        return G, X, K


class Magazzino:
    """Tutti i metodi provati: guadagno lordo, esposizione e costi per settimana, e una scheda con una riga per metodo."""

    def __init__(self, b: Banco, g, x, k, S: pd.DataFrame):
        if not g.shape == x.shape == k.shape == (SETTIMANE, len(S)):
            raise ValueError("Scheda disallineata")
        self.b, self.g, self.x, self.k, self.S = b, g, x, k, S.reset_index(drop=True)

    @classmethod
    def da(cls, b: Banco, P: np.ndarray, passo: str, S: pd.DataFrame) -> Magazzino:
        """Compra e vende, solo compra, solo vende. Via quelle senza operazioni e i doppioni: chi non vende mai non ha due versioni."""
        G, X, K = b.settimane(P, passo)
        attivo = (X != 0).any(0)
        tieni = np.r_[attivo.all(0), attivo[0], attivo[1]]
        tre = lambda v: np.concatenate([v.sum(1), v[:, 0], v[:, 1]], axis=1)[:, tieni]  # noqa: E731
        T = pd.concat([S.assign(passo=passo, versione=v) for v in VERSIONI], ignore_index=True)[tieni]
        return cls(b, tre(G), tre(X), tre(K), T)

    @classmethod
    def unisci(cls, parti: list[Magazzino]) -> Magazzino:
        return cls(parti[0].b, *(np.concatenate([getattr(m, n) for m in parti], axis=1) for n in "gxk"), pd.concat([m.S for m in parti], ignore_index=True))

    def scegli(self, i) -> Magazzino:
        return Magazzino(self.b, self.g[:, i], self.x[:, i], self.k[:, i], self.S.iloc[i] if np.asarray(i).dtype != bool else self.S[i])

    def __len__(self) -> int:
        return len(self.S)

    def eccesso(self, dove: slice) -> np.ndarray:
        """Guadagno in più rispetto ad avere sempre la stessa quantità media: il mercato che sale nel periodo vale zero."""
        mu = self.S["passo"].map({p: self.b.media(p, dove) for p in PASSI}).to_numpy(F)
        return self.g[dove] - self.x[dove] * mu

    def punteggi(self, dove: slice) -> tuple[np.ndarray, np.ndarray]:
        """t del guadagno lordo in eccesso, e costo nella stessa unità."""
        return t_e_costo(self.eccesso(dove), self.k[dove])

    def netti(self, dove: slice) -> np.ndarray:
        """Punteggi netti (2, metodi): chi segue la regola, chi fa il contrario."""
        t, c = self.punteggi(dove)
        return np.stack([t - c, -t - c])


def guadagni(g: np.ndarray, x: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Guadagno composto settimana per settimana, dopo i costi: (2, metodi), chi segue la regola e chi fa il contrario. NaN se non opera mai."""
    q = np.stack([np.expm1(np.log1p(np.maximum(v * g - k, -0.9999)).sum(0)) for v in (1, -1)]).astype(F)
    q[:, ~(x != 0).any(0)] = np.nan
    return q


def t_e_costo(e: np.ndarray, k: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    s = np.sqrt((e ** 2).sum(0))
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(s > 0, e.sum(0) / s, np.nan), np.where(s > 0, k.sum(0) / s, np.nan)


def segni(giri: int, settimane: int, seme: int = SEME) -> np.ndarray:
    return np.random.default_rng(seme).choice(np.array([-1, 1], F), (giri, settimane))


def normali(e: np.ndarray) -> np.ndarray:
    s = np.sqrt((e ** 2).sum(0))
    return np.divide(e, s, out=np.zeros_like(e), where=s > 0).astype(F)


def massimi(e: np.ndarray, k: np.ndarray, E: np.ndarray, pezzo: int = 4000) -> np.ndarray:
    """Il miglior punteggio netto tra tutti i metodi, in ogni giro in cui il mercato ha segni a caso (uguali per tutti i metodi)."""
    out = np.full(len(E), -np.inf, F)
    for a in range(0, e.shape[1], pezzo):
        z, c = normali(e[:, a:a + pezzo]), t_e_costo(e[:, a:a + pezzo], k[:, a:a + pezzo])[1].astype(F)
        ok = np.isfinite(c)
        if ok.any():
            np.maximum(out, (np.abs(E @ z[:, ok]) - c[ok]).max(1), out=out)
    return out


def p_solo(e: np.ndarray, k: np.ndarray, E: np.ndarray, z: np.ndarray) -> np.ndarray:
    """p a una coda di ogni metodo provato da solo: quota di giri a segni casuali in cui farebbe almeno così bene."""
    c = t_e_costo(e, k)[1].astype(F)
    return (1 + (E @ normali(e) - c >= z - 1e-5).sum(0)) / (len(E) + 1)


def p_tutti(massimo: np.ndarray, z) -> np.ndarray:
    m = np.sort(massimo)
    return (1 + len(m) - np.searchsorted(m, np.asarray(z) - 1e-5, side="left")) / (len(m) + 1)


# ---------------------------------------------------------------- sosia
def sosia(Z: np.ndarray, soglia: float = SOSIA, pezzo: int = 2000) -> np.ndarray:
    """Gruppo di ogni metodo: il capogruppo con cui i guadagni settimanali sono più allineati, se oltre la soglia, in un verso o nell'altro. Cambiare segno al mercato non cambia i gruppi."""
    n = Z.shape[1]
    gruppo, capi, quanti = np.full(n, -1), np.empty((Z.shape[0], 1024), F), 0
    for a in range(0, n, pezzo):
        z = Z[:, a:a + pezzo]
        mio = np.full(z.shape[1], -1)
        if quanti:
            R = np.abs(z.T @ capi[:, :quanti])
            j = R.argmax(1)
            ok = R[np.arange(len(j)), j] > soglia
            mio[ok] = j[ok]
        liberi = np.flatnonzero(mio < 0)
        if len(liberi):
            Q = np.abs(z[:, liberi].T @ z[:, liberi]) > soglia
            resta = np.ones(len(liberi), bool)
            for x in range(len(liberi)):
                if not resta[x]:
                    continue
                if quanti == capi.shape[1]:
                    capi = np.concatenate([capi, np.empty_like(capi)], axis=1)
                capi[:, quanti] = z[:, liberi[x]]
                presi = resta & Q[x]
                presi[x] = True
                mio[liberi[presi]] = quanti
                resta &= ~presi
                quanti += 1
        gruppo[a:a + pezzo] = mio
    return gruppo


class Gruppi:
    """Massimo di ogni gruppo di sosia lungo l'ultimo asse."""

    def __init__(self, gruppo: np.ndarray):
        self.ordine = np.argsort(gruppo, kind="stable")
        self.inizi = np.r_[0, np.flatnonzero(np.diff(gruppo[self.ordine])) + 1]

    def massimo(self, v: np.ndarray) -> np.ndarray:
        return np.maximum.reduceat(v[..., self.ordine], self.inizi, axis=-1)


def quota_falsi(e: np.ndarray, k: np.ndarray, gruppo: np.ndarray, E: np.ndarray, livelli: np.ndarray, pezzo: int = 100) -> tuple[np.ndarray, np.ndarray]:
    """Per ogni livello: gruppi trovati almeno a quel punteggio, e gruppi trovati in ognuno dei giri a caso (giri x livelli)."""
    q, Z = Gruppi(gruppo), normali(e)
    c = np.nan_to_num(t_e_costo(e, k)[1], nan=np.inf).astype(F)
    conta = lambda T: (q.massimo(np.abs(T) - c)[..., None] >= livelli).sum(-2)  # noqa: E731
    return conta(Z.sum(0)), np.concatenate([conta(E[a:a + pezzo] @ Z) for a in range(0, len(E), pezzo)])


# ---------------------------------------------------------------- quanto è probabile che sia vero
def prima_del_passato(trovati: np.ndarray, attesi: np.ndarray) -> np.ndarray:
    """1 - quota di falsi per livello, mai negativa e mai più bassa di quella di un livello meno severo."""
    v = 1 - np.divide(attesi, trovati, out=np.ones_like(attesi, dtype=float), where=trovati > 0)
    return np.maximum.accumulate(np.clip(v, 0, 1))


def aggiorna(prima: np.ndarray, z24: np.ndarray, z18: np.ndarray, anni24: float = 707 / 365.25, anni18: float = 2191 / 365.25) -> np.ndarray:
    """Teorema di Bayes. Se il metodo è vero, nel 2018-23 dovrebbe avere metà della forza vista dal 2024; ma metà del peso va a «è vero solo dal 2024», e allora il passato non dice niente."""
    atteso = 0.5 * np.maximum(z24, 0) * np.sqrt(anni18 / anni24)
    x = 0.5 + 0.5 * np.exp(np.clip(atteso * np.nan_to_num(z18) - atteso ** 2 / 2, -50, 50))
    x = np.where(np.isfinite(z18), x, 1.0)
    return prima * x / (prima * x + 1 - prima)


def pbo(e: np.ndarray, k: np.ndarray, parti: int = 16, quante: int = 2000, pezzo: int = 4000, seme: int = SEME) -> dict[str, float]:
    """Probabilità di overfitting: il migliore di metà dei blocchi di settimane, in che posto finisce nell'altra metà (0 = ultimo, 1 = primo)?"""
    w = np.array_split(np.arange(len(e)), parti)
    meta = np.array([[i in c for i in range(parti)] for c in itertools.combinations(range(parti), parti // 2)], F)
    meta = meta[np.random.default_rng(seme).permutation(len(meta))[:quante]]
    n = np.array([len(x) for x in w], F)
    ok = np.flatnonzero((e ** 2).sum(0) > 0)

    def sharpe(i, segno):
        x = segno * e[:, i] - k[:, i]
        a, b = np.stack([x[q].sum(0) for q in w]), np.stack([(x[q] ** 2).sum(0) for q in w])
        f = lambda M: (M @ a) / (M @ n)[:, None] / np.sqrt(np.maximum((M @ b) / (M @ n)[:, None] - ((M @ a) / (M @ n)[:, None]) ** 2, 1e-12))  # noqa: E731
        return f(meta), f(1 - meta)

    migliore, fuori, r = np.full(len(meta), -np.inf), np.zeros(len(meta)), np.arange(len(meta))
    pezzi = [(ok[a:a + pezzo], s) for a in range(0, len(ok), pezzo) for s in (1, -1)]
    for i, s in pezzi:
        d, f = sharpe(i, s)
        j = d.argmax(1)
        su = d[r, j] > migliore
        migliore[su], fuori[su] = d[r, j][su], f[r, j][su]
    posto = sum((sharpe(i, s)[1] < fuori[:, None]).sum(1) for i, s in pezzi) / (2 * len(ok))
    return {"pbo": float((posto < 0.5).mean()), "posto_mediano": float(np.median(posto)), "perde_dopo": float((fuori <= 0).mean()),
            "sharpe_dentro": float(np.median(migliore) * np.sqrt(52)), "sharpe_fuori": float(np.median(fuori) * np.sqrt(52))}


# ---------------------------------------------------------------- racconto di un metodo
def racconto(b: Banco, P: np.ndarray, passo: str, dove: slice, costo: float = COSTO) -> dict[str, float]:
    """Guadagno composto, tenere Bitcoin nello stesso periodo, operazioni, caduta massima, candele azzeccate."""
    m = PASSI[passo]
    q = slice(dove.start * m, dove.stop * m)
    p, r = np.nan_to_num(np.asarray(P, float)), b.r[passo]
    cambi = np.abs(np.diff(p, prepend=0.0))
    x = (p * r - costo * cambi)[q]
    e = np.cumprod(1 + x)
    dentro, anni = p[q] != 0, len(x) / m / 52.1775
    return {"guadagno": e[-1] - 1, "tenere": np.prod(1 + r[q]) - 1, "all_anno": e[-1] ** (1 / anni) - 1 if e[-1] > 0 else -1.0, "caduta": (e / np.maximum.accumulate(np.r_[1.0, e])[1:] - 1).min(),
            "operazioni": cambi[q].sum() / 2, "nel_mercato": dentro.mean(), "posizione_media": p[q].mean(), "sharpe": x.mean() / x.std() * np.sqrt(m * 52.1775) if x.std() > 0 else np.nan,
            "azzeccate": (np.sign(p[q][dentro]) == np.sign(r[q][dentro])).mean() if dentro.any() else np.nan}
