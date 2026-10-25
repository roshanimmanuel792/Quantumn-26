"""Sampling + bookkeeping shared by all experiments. Every run writes config.json and summary.csv."""
import csv
import json
import platform
import sys
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

import numpy as np

from rse.circuits import build_encoded_idle_baseline, build_memory_circuit, build_physical_baseline
from rse.decoders import MlHistory, MwpmHistory, decode_all
from rse.stats import wilson

RESULTS = Path(__file__).resolve().parent.parent / "results"
CHUNK = 1_000_000


def environment():
    return {"python": sys.version.split()[0], "platform": platform.platform(),
            **{p: version(p) for p in ("stim", "pymatching", "qiskit", "qiskit-aer", "numpy", "scipy")}}


def write(exp_id, config, rows, **arrays):
    out = RESULTS / exp_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(json.dumps({**config, "environment": environment()}, indent=2, default=str))
    with open(out / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    if arrays:
        np.savez_compressed(out / "syndromes.npz", **arrays)
    return out


def summarise(ok, **labels):
    n, k = len(ok), int(ok.sum())
    lo, hi = wilson(k, n)
    return {**labels, "shots": n, "successes": k, "failures": n - k,
            "P_s": k / n, "P_s_lo95": lo, "P_s_hi95": hi, "P_L": 1 - k / n,
            "weak_stats": (n - k) < 20}


def run_memory(rounds, noise, mode, logical, shots, seed, decoders=None, keep=False):
    """Sample `shots` of the memory circuit and decode with every decoder on the same shots.

    Returns ({decoder: ok bool array}, kept raw records or None)."""
    circuit = build_memory_circuit(rounds, noise, mode=mode, logical=logical)
    mwpm = MwpmHistory(circuit)
    ml = MlHistory(circuit) if decoders is None or "ml_history" in decoders else None
    sampler = circuit.compile_sampler(seed=seed)
    oks, kept = {}, []
    for start in range(0, shots, CHUNK):
        meas = sampler.sample(min(CHUNK, shots - start))
        for name, out in decode_all(meas, rounds, mode, mwpm, ml).items():
            if decoders is None or name in decoders:
                oks.setdefault(name, []).append(out == logical)
        if keep:
            kept.append(meas)
    return {k: np.concatenate(v) for k, v in oks.items()}, (np.concatenate(kept) if keep else None)


def run_physical(rounds, noise, logical, shots, seed):
    c = build_physical_baseline(rounds, noise, logical)
    meas = c.compile_sampler(seed=seed).sample(shots)
    return meas[:, 0] == logical


def run_encoded_idle(rounds, noise, logical, shots, seed):
    meas = build_encoded_idle_baseline(rounds, noise, logical).compile_sampler(seed=seed).sample(shots)
    return (meas.sum(axis=1) >= 2) == logical


def noise_dict(noise):
    return asdict(noise)
