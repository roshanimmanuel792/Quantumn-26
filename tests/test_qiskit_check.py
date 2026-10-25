import numpy as np
import pytest
from qiskit_aer import AerSimulator

from rse.circuits import MODES, Noise, build_memory_circuit
from rse.faults import injected_circuits
from rse.qiskit_check import extra_for, qiskit_memory_circuit, records, sample


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("rounds", (1, 2, 3))
@pytest.mark.parametrize("logical", (0, 1))
def test_noiseless_records_identical(rounds, mode, logical):
    stim_rec = build_memory_circuit(rounds, mode=mode, logical=logical).compile_sampler().sample(1)
    qk_rec = sample(qiskit_memory_circuit(rounds, mode, logical), shots=5)
    assert (qk_rec == stim_rec).all()


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("rounds", (1, 3))
def test_every_injected_fault_gives_identical_records(rounds, mode):
    noisy = build_memory_circuit(rounds, Noise.uniform(0.01), mode=mode)
    sites, stim_recs, qcs = [], [], []
    for site, c in injected_circuits(noisy, rounds):
        sites.append(site)
        stim_recs.append(c.compile_sampler().sample(1)[0])
        qcs.append(qiskit_memory_circuit(rounds, mode, 0, extra=extra_for(site)))
    qk = records(AerSimulator().run(qcs, shots=1, memory=True).result(), len(qcs))
    mismatches = [s for s, a, b in zip(sites, stim_recs, qk) if not np.array_equal(a, b[0])]
    assert not mismatches, mismatches[:5]
    # The check is not vacuous: many faults change the record.
    clean = noisy.without_noise().compile_sampler().sample(1)[0]
    assert sum(not np.array_equal(r, clean) for r in stim_recs) > len(sites) // 3
