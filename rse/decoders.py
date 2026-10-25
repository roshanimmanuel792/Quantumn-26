"""Decoders. Each maps raw measurement records (shots x measurements, bool) to a decoded logical bit.

All decoders run on the same records, so their results are paired. See ARCHITECTURE.md §5.
"""
import numpy as np
import pymatching

from rse.circuits import syndrome_meas

# last-round syndrome (s0, s1) -> data qubit to flip; (0,0) flips nothing
LOOKUP = {(1, 0): 0, (1, 1): 1, (0, 1): 2}
DECODERS = ("raw", "majority", "last_round", "mwpm_history")
MAX_ML_DETECTORS = 18  # r <= 8: table of 2^19 floats


def raw(meas, rounds):
    return meas[:, 2 * rounds]


def majority(meas, rounds):
    return meas[:, 2 * rounds:2 * rounds + 3].sum(axis=1) >= 2


def syndromes(meas, rounds, mode):
    """(shots, rounds, 2) syndrome bits for each round and check."""
    return np.stack([np.stack([np.bitwise_xor.reduce(meas[:, sorted(syndrome_meas(t, j, mode))], axis=1)
                               for j in range(2)], axis=1) for t in range(rounds)], axis=1)


def last_round(meas, rounds, mode):
    s = syndromes(meas, rounds, mode)[:, -1]
    data = meas[:, 2 * rounds:2 * rounds + 3].copy()
    for (s0, s1), q in LOOKUP.items():
        data[(s[:, 0] == s0) & (s[:, 1] == s1), q] ^= True
    return data.sum(axis=1) >= 2


class MwpmHistory:
    """MWPM over all detection events. `model` is the noisy circuit the decoder assumes; records are
    converted with its m2d converter (its noiseless reference), whichever circuit produced them."""

    def __init__(self, model):
        self.m2d = model.compile_m2d_converter()
        self.matching = pymatching.Matching.from_detector_error_model(model.detector_error_model(decompose_errors=True))

    def __call__(self, meas, rounds):
        dets, _ = self.m2d.convert(measurements=meas, separate_observables=True)
        flip = self.matching.decode_batch(dets)[:, 0].astype(bool)
        return raw(meas, rounds) ^ flip


def joint_distribution(dem):
    """Exact P(detection pattern, observable flip) under an (undecomposed) detector error model.
    Index = detector bits + (flip << num_detectors). Mechanisms in a DEM are independent, so each one
    mixes the distribution with a copy XOR-shifted by its symptom mask."""
    n = dem.num_detectors
    dist = np.zeros(2 ** (n + 1))
    dist[0] = 1.0
    idx = np.arange(dist.size)
    for inst in dem.flattened():
        if inst.type != "error":
            continue
        mask = 0
        for t in inst.targets_copy():
            if t.is_relative_detector_id():
                mask ^= 1 << t.val
            elif t.is_logical_observable_id():
                mask ^= 1 << n
        p = inst.args_copy()[0]
        dist = (1 - p) * dist + p * dist[idx ^ mask]
    return dist


class MlHistory:
    """Exact maximum-likelihood decoding over all detection events: flip when P(pattern, flip) >
    P(pattern, no flip). The table has 2^(n+1) entries, so it is used only up to r = 8 (18 detectors);
    it measures how close MWPM gets to the best possible use of the syndrome history."""

    def __init__(self, model):
        dem = model.detector_error_model()
        n = dem.num_detectors
        if n > MAX_ML_DETECTORS:
            raise ValueError(f"exact ML table needs 2^{n + 1} entries; use MWPM for this many rounds")
        dist = joint_distribution(dem)
        self.flip = dist[2 ** n:] > dist[:2 ** n]
        self.m2d = model.compile_m2d_converter()
        self.weights = 1 << np.arange(n)

    def __call__(self, meas, rounds):
        dets, _ = self.m2d.convert(measurements=meas, separate_observables=True)
        return raw(meas, rounds) ^ self.flip[dets.astype(np.int64) @ self.weights]


def decode_all(meas, rounds, mode, mwpm, ml=None):
    out = {
        "raw": raw(meas, rounds),
        "majority": majority(meas, rounds),
        "last_round": last_round(meas, rounds, mode),
        "mwpm_history": mwpm(meas, rounds),
    }
    if ml is not None:
        out["ml_history"] = ml(meas, rounds)
    return out
