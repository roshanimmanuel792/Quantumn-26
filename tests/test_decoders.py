import itertools

import numpy as np
import pytest

from rse.circuits import MODES, Noise, build_memory_circuit
from rse.decoders import LOOKUP, MlHistory, MwpmHistory, decode_all, joint_distribution, last_round
from rse.stats import mcnemar, wilson
from tests.test_circuits import insert_before_first

ROUNDS = (1, 2, 3)


def model(rounds, mode):
    return MwpmHistory(build_memory_circuit(rounds, Noise.uniform(0.01), mode=mode))


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("rounds", ROUNDS)
@pytest.mark.parametrize("logical", (0, 1))
def test_noiseless_all_decoders_correct(rounds, mode, logical):
    meas = build_memory_circuit(rounds, mode=mode, logical=logical).compile_sampler(seed=2).sample(200)
    for name, out in decode_all(meas, rounds, mode, model(rounds, mode)).items():
        assert (out == logical).all(), name


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("rounds", ROUNDS)
@pytest.mark.parametrize("qubit", (0, 1, 2))
def test_single_data_error_corrected(rounds, mode, qubit):
    c = insert_before_first(build_memory_circuit(rounds, mode=mode), "CX", f"X {qubit}")
    meas = c.compile_sampler().sample(1)
    out = decode_all(meas, rounds, mode, model(rounds, mode))
    for name in ("majority", "last_round", "mwpm_history"):
        assert not out[name][0], name
    assert out["raw"][0] == (qubit == 0)


def test_ml_joint_distribution_matches_brute_force():
    dem = build_memory_circuit(1, Noise.uniform(0.01)).detector_error_model()
    n = dem.num_detectors
    errs = [(i.args_copy()[0], sum(1 << t.val if t.is_relative_detector_id() else 1 << n for t in i.targets_copy()))
            for i in dem.flattened() if i.type == "error"]
    brute = np.zeros(2 ** (n + 1))
    for bits in itertools.product([0, 1], repeat=len(errs)):
        pr, mask = 1.0, 0
        for b, (p, m) in zip(bits, errs):
            pr *= p if b else 1 - p
            mask ^= m if b else 0
        brute[mask] += pr
    assert np.allclose(joint_distribution(dem), brute, atol=1e-15)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("rounds", ROUNDS)
def test_ml_noiseless_and_single_data_error(rounds, mode):
    noisy = build_memory_circuit(rounds, Noise.uniform(0.01), mode=mode)
    ml = MlHistory(noisy)
    assert not ml(build_memory_circuit(rounds, mode=mode).compile_sampler().sample(50), rounds).any()
    for q in range(3):
        c = insert_before_first(build_memory_circuit(rounds, mode=mode), "CX", f"X {q}")
        assert not ml(c.compile_sampler().sample(1), rounds)[0]


def test_lookup_table_matches_hand_derivation():
    # Z0Z1, Z1Z2 parities of each single-flip data pattern
    for q in range(3):
        x = [int(i == q) for i in range(3)]
        assert LOOKUP[(x[0] ^ x[1], x[1] ^ x[2])] == q
    assert (0, 0) not in LOOKUP


def test_last_round_uses_only_last_syndrome():
    # Hand-built record, r=2 reset: round 1 says "q0 flipped", round 2 says nothing, data clean.
    meas = np.array([[1, 0, 0, 0, 0, 0, 0]], dtype=bool)
    assert not last_round(meas, 2, "reset")[0]
    # Every 7-bit record decodes to a boolean without error.
    allrec = np.array(list(itertools.product([0, 1], repeat=7)), dtype=bool)
    assert last_round(allrec, 2, "reset").shape == (128,)


def test_wilson_known_values():
    lo, hi = wilson(0, 100)
    assert lo == 0 and hi == pytest.approx(0.0370, abs=1e-4)
    lo, hi = wilson(50, 100)
    assert lo < 0.5 < hi and 0 <= lo and hi <= 1


def test_mcnemar():
    a = np.array([True] * 10 + [False] * 5)
    b = np.array([True] * 15)
    assert mcnemar(a, b)[:2] == (5, 0)
    assert mcnemar(a, a) == (0, 0, 1.0)
