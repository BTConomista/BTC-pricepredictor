#!/usr/bin/env python3
"""Causal historical touch pilot. No downloads, no live or model promotion."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import numpy as np
import live_touch as t

METHODS = ("FREQ", "VOL30", "EWMA30", "RANGE30")
PROTOCOL_SHA = "b0218eb6fb59b095f68b5141304f5c654f36715f23e9b50cb65323c24d7698b0"
SPEC_SHA = "1b812812e33c0750fcc31ea13b094d00a76a379e5aedd2dfb448af3ddf9455b5"
TRAIN_SHA = "4b7841fdb89eacc9700e9f2ca2ed6f35c7a068f0151347de2e1ffb7a8c677b47"
CODE_SHA = "17b5c7bb8e86f7e464024ebb591b28e45ed4dd71712deaa7ab2ba54e1775d2e7"


def scales(ohlc):
    close = ohlc[:, 3]
    ret2 = np.log(close[1:] / close[:-1]) ** 2
    range2 = np.log(ohlc[:, 1] / ohlc[:, 2]) ** 2 / (4 * np.log(2))
    n = t.SIGMA_DAYS
    w = 0.94 ** np.arange(n - 1, -1, -1)
    w /= w.sum()
    ewma = np.full(len(close), np.nan)
    park = ewma.copy()
    if len(close) > n:
        ewma[n:] = np.sqrt(np.maximum(np.lib.stride_tricks.sliding_window_view(ret2, n) @ w, t.MIN_SIGMA ** 2))
        # Same earliest eligible origin as the close-return scale.
        park[n:] = np.sqrt(np.maximum(np.lib.stride_tricks.sliding_window_view(range2, n)[1:].mean(1), t.MIN_SIGMA ** 2))
    return {"VOL30": t.volume_scale(close), "EWMA30": ewma, "RANGE30": park}


def predictions(b):
    origins, e, _ = t.historical_paths(b)
    ix = np.flatnonzero([b.dates[i] >= t.VALID_START for i in origins])
    ix = ix[ix >= t.MIN_FIT + t.GAP + max(t.HORIZONS)]
    if not len(ix):
        raise t.GateError("no eligible pre-cutoff validation")
    s = {m: a[origins] for m, a in scales(b.ohlc).items()}
    q = np.stack([t.distances(0, t.GRID), t.distances(1, t.GRID)])
    shape = (len(ix), len(t.HORIZONS), 2, len(t.GRID))
    p = {m: np.empty(shape) for m in METHODS}
    y = np.empty(shape, bool)
    for row, i in enumerate(ix):
        n = i - t.GAP - max(t.HORIZONS) + 1
        if n < t.MIN_FIT or origins[n - 1] + t.GAP + max(t.HORIZONS) > origins[i]:
            raise t.GateError("training label not mature")
        for k, _ in enumerate(t.HORIZONS):
            for side in range(2):
                paths = e[k, side, :n]
                p["FREQ"][row, k, side] = t.prob(paths, q[side])
                for name, a in s.items():
                    p[name][row, k, side] = t.prob(paths / a[:n], q[side] / a[i])
                y[row, k, side] = e[k, side, i] >= q[side]
    for a in p.values():
        if not (np.isfinite(a).all() and (a > 0).all() and (a < 1).all()):
            raise t.GateError("invalid probability")
        if (np.diff(a, axis=3) > 1e-12).any() or (np.diff(a, axis=1) < -1e-12).any():
            raise t.GateError("nonmonotone probability")
    return origins[ix], p, y


def cell_metrics(p, y):
    out = {}
    for k, h in enumerate(t.HORIZONS):
        dis = np.arange(0, len(y), h + t.GAP)
        for side in range(2):
            for j, r in enumerate(t.GRID):
                yy = y[:, k, side, j]
                out[t.cell_key(h, side, r)] = {}
                for name, a in p.items():
                    pp = a[:, k, side, j]
                    out[t.cell_key(h, side, r)][name] = {
                        "all": t.losses(pp, yy), "disjoint": t.losses(pp[dis], yy[dis])}
    return out


def simultaneous_bounds(diff, block=180, nboot=1999, seed=20261225):
    """Paired circular-block, common centered max-absolute error bound."""
    n, m = diff.shape
    if n < block or block < 1 or nboot < 1 or not np.isfinite(diff).all():
        raise ValueError("invalid bootstrap input")
    avg = diff.mean(0)
    rng = np.random.default_rng(seed)
    extended = np.concatenate((diff, diff[:block]))
    cum = np.vstack((np.zeros((1, m)), np.cumsum(extended, axis=0)))
    lengths = np.minimum(block, n - np.arange(0, n, block))
    starts = rng.integers(0, n, size=(nboot, len(lengths)))
    means = (cum[starts + lengths] - cum[starts]).sum(1) / n
    radius = float(np.quantile(np.max(np.abs(means - avg), axis=1), 0.95, method="higher"))
    return avg, radius


def screen(metrics, name, lower, min_supported=70):
    cells = [c for c in metrics.values() if t.supported(c["FREQ"])]
    if not cells:
        raise t.GateError("no supported baseline cells")
    f = float(np.mean([c["FREQ"]["disjoint"]["brier"] for c in cells]))
    v = float(np.mean([c[name]["disjoint"]["brier"] for c in cells]))
    fl = float(np.mean([c["FREQ"]["disjoint"]["log_loss"] for c in cells]))
    vl = float(np.mean([c[name]["disjoint"]["log_loss"] for c in cells]))
    damage = max(c[name][split]["brier"] - c["FREQ"][split]["brier"] for c in cells for split in ("all", "disjoint"))
    misses = sum(not t.supported(c[name]) for c in cells)
    flags = {"enough_supported_cells": len(cells) >= min_supported,
             "candidate_keeps_all_support": misses == 0,
             "disjoint_gain_over_2pct": v < f * .98,
             "disjoint_log_loss_improves": vl < fl,
             "max_cell_damage_at_most_0_01": damage <= .01,
             "positive_simultaneous_lower_bound": bool(lower > 0)}
    return {"supported_baseline_cells": len(cells), "lost_cells": misses,
            "freq_disjoint_brier": f, "candidate_disjoint_brier": v,
            "relative_brier_gain": 1 - v / f, "freq_disjoint_log_loss": fl,
            "candidate_disjoint_log_loss": vl, "max_cell_brier_damage": damage,
            "flags": flags, "historical_screen_pass": all(flags.values())}


def run(a):
    for path, target in ((a.protocol, PROTOCOL_SHA), (a.spec, SPEC_SHA)):
        if t.digest(path.read_bytes()) != target:
            raise t.GateError("protocol/spec mismatch")
    if t.code_hash() != CODE_SHA:
        raise t.GateError("pinned code mismatch")
    # Manifest validation and exact SHA enforced before reading the price export.
    if t.load_json(a.manifest).get("sha256") != TRAIN_SHA:
        raise t.GateError("unapproved historical input")
    b = t.load_bars(a.history, a.manifest, "training")
    spec = t.load_json(a.spec)
    t.validate_spec(spec, b)
    origins, p, y = predictions(b)
    metrics = cell_metrics(p, y)
    for key, c in metrics.items():
        for name in ("FREQ", "VOL30"):
            for split in ("all", "disjoint"):
                for metric, v in c[name][split].items():
                    if not np.isclose(v, spec["metrics"][key][name][split][metric], rtol=0, atol=1e-12):
                        raise t.GateError("historical comparison deviates from frozen spec")
    base = (p["FREQ"] - y) ** 2
    blocks = []
    for name in METHODS[1:]:
        gains = (base - (p[name] - y) ** 2).mean(axis=(2, 3))
        blocks.append(np.column_stack((gains, gains.mean(axis=1))))
    avg, radius = simultaneous_bounds(np.concatenate(blocks, axis=1))
    output = {"status": "historical_exploratory_not_independent_or_live_proof",
              "protocol_sha256": PROTOCOL_SHA, "training_sha256": b.sha256,
              "pinned_spec_sha256": SPEC_SHA, "pinned_baseline_verified": True,
              "validation_origins": len(origins), "first_origin": str(b.dates[origins[0]]),
              "last_origin": str(b.dates[origins[-1]]), "historical_vintage": b.manifest["vintage_class"],
              "horizons": list(t.HORIZONS), "bootstrap_common_radius": radius,
              "disjoint_windows": {str(h): len(np.arange(0, len(origins), h+t.GAP)) for h in t.HORIZONS},
              "results": {}}
    for i, name in enumerate(METHODS[1:]):
        x = avg[i*8:(i+1)*8]
        output["results"][name] = {
            "mean_brier_gain": {str(h): {"estimate": float(g), "lower": float(g-radius), "upper": float(g+radius)}
                                for h, g in zip((*t.HORIZONS, "overall"), x)},
            "screen": screen(metrics, name, x[-1]-radius)}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "results.json").write_bytes(t.json_bytes(output))
    with (a.out / "cells.csv").open("w", newline="") as f:
        keys = ["cell", "method", "split", "n", "hits", "non_hits", "brier", "log_loss", "mean_probability", "observed_rate", "calibration_gap", "supported"]
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        for key, c in metrics.items():
            for method, v in c.items():
                for split, vals in v.items():
                    writer.writerow({"cell": key, "method": method, "split": split, **vals, "supported": t.supported(v)})
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("history", "manifest", "spec", "protocol", "out"):
        parser.add_argument("--"+arg, type=Path, required=True)
    run(parser.parse_args())
