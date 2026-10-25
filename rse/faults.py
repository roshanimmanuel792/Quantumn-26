"""E0: inject every single fault the noise model allows, one at a time, and decode (ARCHITECTURE.md §3)."""
import itertools

import numpy as np
import stim

from rse.circuits import Noise, build_memory_circuit
from rse.decoders import MlHistory, MwpmHistory, decode_all

NOISE_GATES = {"DEPOLARIZE1", "DEPOLARIZE2", "X_ERROR"}
PAULIS_2Q = [a + b for a, b in itertools.product("IXYZ", repeat=2) if a + b != "II"]


def _strip(inst):
    """The noiseless version of an instruction (None for pure noise channels)."""
    if inst.name in NOISE_GATES:
        return None
    if inst.name in ("M", "MR"):
        return stim.CircuitInstruction(inst.name, inst.targets_copy())
    return inst


def _sites(inst):
    """(qubits, pauli label, replacement circuit) for each single fault this instruction can cause."""
    q = [t.value for t in inst.targets_copy()]
    if inst.name == "DEPOLARIZE1":
        for qubit, p in itertools.product(q, "XYZ"):
            yield (qubit,), p, stim.Circuit(f"{p} {qubit}")
    elif inst.name == "X_ERROR":
        for qubit in q:
            yield (qubit,), "X", stim.Circuit(f"X {qubit}")
    elif inst.name == "DEPOLARIZE2":
        for a, b in zip(q[::2], q[1::2]):
            for p in PAULIS_2Q:
                c = stim.Circuit()
                for gate, qubit in zip(p, (a, b)):
                    if gate != "I":
                        c.append(gate, [qubit])
                yield (a, b), p, c
    elif inst.name in ("M", "MR") and inst.gate_args_copy() and inst.gate_args_copy()[0] > 0:
        for i, qubit in enumerate(q):  # flip one reported result; keep measurement order
            c = stim.Circuit()
            for k, other in enumerate(q):
                c.append(inst.name, [other], 1.0 if k == i else 0.0)
            yield (qubit,), "meas_flip", c


def _where(ticks, rounds):
    if ticks == 0:
        return "prep"
    layer = ticks - 1
    if layer >= 3 * rounds:
        return "final_readout"
    return f"round{layer // 3 + 1}:" + ("cx1", "cx2", "meas_reset")[layer % 3]


def injected_circuits(noisy, rounds):
    """Yield (site description, noiseless circuit with exactly that one fault inserted)."""
    insts = list(noisy)
    ticks = 0
    for idx, inst in enumerate(insts):
        if inst.name == "TICK":
            ticks += 1
        for qubits, pauli, replacement in _sites(inst):
            c = stim.Circuit()
            for k, other in enumerate(insts):
                if k == idx:
                    c += replacement
                elif (s := _strip(other)) is not None:
                    c.append(s)
            yield {"where": _where(ticks, rounds), "channel": inst.name,
                   "qubits": "-".join(map(str, qubits)), "pauli": pauli}, c


def enumerate_single_faults(rounds, mode, logical=0):
    noisy = build_memory_circuit(rounds, Noise.uniform(0.01), mode=mode, logical=logical)
    mwpm, ml = MwpmHistory(noisy), MlHistory(noisy)
    rows = []
    for site, c in injected_circuits(noisy, rounds):
        meas = c.compile_sampler().sample(1)  # noiseless + one Pauli: fully deterministic
        out = decode_all(meas, rounds, mode, mwpm, ml)
        rows.append({"rounds": rounds, "mode": mode, **site,
                     **{f"{name}_ok": bool(v[0] == logical) for name, v in out.items()}})
    return rows


def _channel_class(name):
    return "meas" if name in ("M", "MR") else name


def enumerate_fault_pairs(rounds, mode, logical=0):
    """Every pair of single faults at different noise instructions, decoded by ml_history. Returns per
    channel-class pair: (number of pairs, number decoded wrongly). Unweighted by probability."""
    noisy = build_memory_circuit(rounds, Noise.uniform(0.01), mode=mode, logical=logical)
    ml = MlHistory(noisy)
    insts = list(noisy)
    sites = [(i, inst.name, rep) for i, inst in enumerate(insts) for _, _, rep in _sites(inst)]
    recs, labels = [], []
    for (i1, n1, rep1), (i2, n2, rep2) in itertools.combinations(sites, 2):
        if i1 == i2:
            continue  # two outcomes of one channel instance are one event, covered by E0
        c = stim.Circuit()
        for k, other in enumerate(insts):
            if k in (i1, i2):
                c += rep1 if k == i1 else rep2
            elif (s := _strip(other)) is not None:
                c.append(s)
        recs.append(c.compile_sampler().sample(1)[0])
        labels.append(tuple(sorted((_channel_class(n1), _channel_class(n2)))))
    fail = ml(np.array(recs), rounds) != logical
    out = {}
    for label, f in zip(labels, fail):
        n, k = out.get(label, (0, 0))
        out[label] = (n + 1, k + int(f))
    return out


def graphlike_distance(rounds, mode):
    dem = build_memory_circuit(rounds, Noise.uniform(0.01), mode=mode).detector_error_model(decompose_errors=True)
    return len(dem.shortest_graphlike_error())
