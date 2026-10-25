import numpy as np
import pytest
import stim

from rse.circuits import MODES, Noise, build_memory_circuit, build_physical_baseline

ROUNDS = (1, 2, 3)


def insert_before_first(circuit, gate_name, extra):
    i = next(k for k, inst in enumerate(circuit) if inst.name == gate_name)
    return circuit[:i] + stim.Circuit(extra) + circuit[i:]


def detectors(circuit, meas):
    return circuit.compile_m2d_converter().convert(measurements=meas, separate_observables=True)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("rounds", ROUNDS)
@pytest.mark.parametrize("logical", (0, 1))
def test_noiseless_is_deterministic(rounds, mode, logical):
    c = build_memory_circuit(rounds, mode=mode, logical=logical)
    dets, obs = c.compile_detector_sampler(seed=1).sample(1000, separate_observables=True)
    assert not dets.any()
    meas = c.compile_sampler(seed=1).sample(1000)
    assert (meas[:, 2 * rounds] == logical).all()  # observable = q0 final readout
    assert c.num_measurements == 2 * rounds + 3
    assert c.num_detectors == 2 * rounds + 2


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("rounds", ROUNDS)
def test_noisy_dem_builds(rounds, mode):
    # Stim raises if any detector or the observable is non-deterministic without noise.
    dem = build_memory_circuit(rounds, Noise.uniform(0.01), mode=mode).detector_error_model(decompose_errors=True)
    assert dem.num_detectors == 2 * rounds + 2


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("qubit, syndrome", [(0, (1, 0)), (1, (1, 1)), (2, (0, 1))])
def test_data_error_before_round1_gives_constant_syndrome(qubit, syndrome, mode):
    rounds = 3
    clean = build_memory_circuit(rounds, mode=mode)
    c = insert_before_first(clean, "CX", f"X {qubit}")
    meas = c.compile_sampler().sample(1)[0]
    for t in range(rounds):
        s = tuple(int(meas[2 * t + j]) ^ (int(meas[2 * t - 2 + j]) if mode == "no_reset" and t else 0)
                  for j in range(2))
        assert s == syndrome
    # A data error that persists only fires the first-round detectors. Convert with the clean
    # circuit: m2d compares against the reference sample of the circuit it was built from.
    dets, _ = detectors(clean, meas[None, :])
    assert np.flatnonzero(dets[0]).tolist() == [j for j in range(2) if syndrome[j]]


@pytest.mark.parametrize("mode", MODES)
def test_measurement_flip_fires_detectors_around_it(mode):
    rounds = 3
    c = build_memory_circuit(rounds, mode=mode)
    meas = c.compile_sampler().sample(1)
    meas[0, 2 * 1 + 0] ^= True  # flip a0's reported result in round 2 (t=1)
    dets, obs = detectors(c, meas)
    # detector index = 2t + j; final-round detectors are 2r, 2r+1
    # reset: s_1 alone is wrong -> D(t=1), D(t=2). no_reset: s_t = m_t^m_{t-1}, so s_1 and s_2 are
    # both wrong; D(t=2) cancels and the error shows at D(t=1) and the final-data detector.
    expected = [2, 4] if mode == "reset" else [2, 6]
    assert np.flatnonzero(dets[0]).tolist() == expected
    assert not obs.any()


def test_physical_baseline():
    c = build_physical_baseline(2, logical=1)
    assert c.compile_sampler().sample(10).all()
    noisy = build_physical_baseline(2, Noise.uniform(0.01))
    assert noisy.detector_error_model().num_observables == 1


def test_encoded_idle_baseline():
    from rse.circuits import build_encoded_idle_baseline
    for logical in (0, 1):
        meas = build_encoded_idle_baseline(3, logical=logical).compile_sampler().sample(10)
        assert meas.shape == (10, 3) and (meas == logical).all()
    # same number of idle layers as the memory circuit: 3 per round
    noisy = build_encoded_idle_baseline(2, Noise(p_idle=0.01))
    assert sum(inst.name == "DEPOLARIZE1" for inst in noisy) == 6
