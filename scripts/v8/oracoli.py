"""Backtest V8: previsioni di modelli già addestrati su altre serie (Chronos di Amazon, TimesFM di Google). Gira in un ambiente a parte con torch; legge solo le chiusure preparate da `--prepara`.

    python scripts/v8/oracoli.py --prepara --lavoro CARTELLA                    # nell'ambiente del repository
    ALTRO_AMBIENTE/bin/python scripts/v8/oracoli.py --modello bolt --passo 1d --lavoro CARTELLA
"""

# Audit 29/12/2026: blocco prima delle dipendenze/letture reali.
if __name__ == "__main__":
    raise SystemExit('V7-V9 sospesi: fonti, vintage, valutazione e ricevute non verificati. Solo ricerca sintetica isolata; nessun holdout. Vedi analysis/forecast-maintenance/v7-v9-audit.md')

import argparse
import time
from pathlib import Path

import numpy as np

STORIA, AVANTI = 512, 7
MODELLI = {"bolt": ("Chronos-Bolt", "amazon/chronos-bolt-small"), "chronos2": ("Chronos-2", "amazon/chronos-2"), "timesfm": ("TimesFM 2.5", "google/timesfm-2.5-200m-pytorch")}


def prepara(lavoro: Path) -> None:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import banco as B
    from esegui_v8 import candele
    b = B.Banco(B.C.orario())
    for passo in ("1d", "4h"):
        d = candele(b.ore, passo)
        i = d.index.searchsorted(b.t[passo], side="right") - 1
        lc = np.log(d["close"].to_numpy(float))
        np.savez(lavoro / f"chiusure_{passo}.npz", V=np.stack([lc[k - STORIA + 1:k + 1] for k in i]).astype(np.float32), t0=b.t[passo][0].value)


def prevedi(modello: str, V: np.ndarray) -> np.ndarray:
    import torch
    torch.set_num_threads(2)
    nome = MODELLI[modello][1]
    if modello == "timesfm":
        import timesfm
        m = timesfm.TimesFM_2p5_200M_torch.from_pretrained(nome)
        m.compile(timesfm.ForecastConfig(max_context=STORIA, max_horizon=16, normalize_inputs=True, per_core_batch_size=64))
        return np.concatenate([np.asarray(m.forecast(horizon=AVANTI, inputs=list(V[a:a + 64]))[0]) for a in range(0, len(V), 64)])
    from chronos import BaseChronosPipeline
    p = BaseChronosPipeline.from_pretrained(nome, device_map="cpu", dtype=torch.float32)
    out = []
    for a in range(0, len(V), 128):
        x = torch.tensor(V[a:a + 128])
        q = p.predict_quantiles(x[:, None, :] if modello == "chronos2" else x, prediction_length=AVANTI, quantile_levels=[0.5])[0]
        q = torch.stack(list(q)) if isinstance(q, (list, tuple)) else q
        out.append(q.reshape(len(x), AVANTI).numpy())
    return np.concatenate(out)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--prepara", action="store_true")
    a.add_argument("--modello", choices=MODELLI)
    a.add_argument("--passo", default="1d")
    a.add_argument("--primi", type=int)
    a.add_argument("--lavoro", type=Path, required=True)
    x = a.parse_args()
    if x.prepara:
        prepara(x.lavoro)
    else:
        z = np.load(x.lavoro / f"chiusure_{x.passo}.npz")
        V = z["V"][:x.primi]
        inizio = time.time()
        M = prevedi(x.modello, V) - V[:, -1:]
        print(x.modello, x.passo, M.shape, round(time.time() - inizio, 1), "s; più su", (M[:, 0] > 0).mean().round(3))
        if not x.primi:
            np.savez(x.lavoro / f"oracolo_{x.modello}_{x.passo}.npz", nome=MODELLI[x.modello][0], passo=x.passo, mediana=M.astype(np.float32), t0=z["t0"])
