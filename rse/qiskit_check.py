"""Independent Qiskit/Aer rebuild of the memory circuit, for small cross-checks (IMPLEMENTATION_PLAN Stage 5).

Clbit k of register `m` holds Stim measurement k, so records compare directly after reversing Aer's
bit strings. Noise uses explicit Pauli lists so `p` means exactly what it means in Stim (ARCHITECTURE §4).
"""
import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.quantum_info import Operator
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, ReadoutError, pauli_error

from rse.faults import PAULIS_2Q


def qiskit_memory_circuit(rounds, mode="reset", logical=0, extra=None, final_measure=True,
                          last_syndrome_reg=False):
    """`extra` = {spot: [(gate, qubit), ...]} inserts Paulis at named spots, for fault-injection checks.
    `last_syndrome_reg` measures the last round's ancillas into their own 2-bit register `syn` instead."""
    extra = extra or {}
    m = ClassicalRegister(2 * rounds + 3, "m")
    qc = QuantumCircuit(QuantumRegister(3, "d"), QuantumRegister(2, "a"), m)  # qubit indices 0-2 data, 3-4 ancilla
    syn = None
    if last_syndrome_reg:
        syn = ClassicalRegister(2, "syn")
        qc.add_register(syn)

    def spot(name):
        for gate, qubit in extra.get(name, []):
            getattr(qc, gate)(qubit)

    qc.reset(range(5))
    spot("prep")
    if logical:
        qc.x([0, 1, 2])
    qc.barrier()
    for t in range(rounds):
        qc.cx(0, 3); qc.cx(1, 4); qc.id(2)
        spot(f"r{t}:cx1"); qc.barrier()
        qc.cx(1, 3); qc.cx(2, 4); qc.id(0)
        spot(f"r{t}:cx2"); qc.barrier()
        spot(f"r{t}:pre_meas")
        last = last_syndrome_reg and t == rounds - 1
        qc.measure([3, 4], [syn[0], syn[1]] if last else [m[2 * t], m[2 * t + 1]])
        spot(f"r{t}:post_meas")
        if mode == "reset":
            qc.reset([3, 4])
            spot(f"r{t}:post_reset")
        qc.id([0, 1, 2])
        qc.barrier()
    if final_measure:
        spot("final")
        qc.measure([0, 1, 2], [m[2 * rounds + k] for k in range(3)])
    return qc


def extra_for(site):
    """Translate an E0 fault site (rse.faults) into `extra` insertions for the Qiskit circuit."""
    where, ch, qubits, pauli = site["where"], site["channel"], list(map(int, site["qubits"].split("-"))), site["pauli"]
    if pauli == "meas_flip":  # flip the reported bit only: X, measure, X back
        if where == "final_readout":
            return {"final": [("x", qubits[0])]}
        t = int(where[5]) - 1
        return {f"r{t}:pre_meas": [("x", qubits[0])], f"r{t}:post_meas": [("x", qubits[0])]}
    if where == "prep":
        return {"prep": [(pauli.lower(), qubits[0])]}
    t, layer = int(where[5]) - 1, where.split(":")[1]
    gates = [(g.lower(), q) for g, q in zip(pauli, qubits) if g != "I"]
    if layer in ("cx1", "cx2"):
        return {f"r{t}:{layer}": gates}
    return {f"r{t}:post_reset" if ch == "X_ERROR" else f"r{t}:post_meas": gates}


def aer_noise(p, noisy_x=True):
    nm = NoiseModel()
    nm.add_all_qubit_quantum_error(pauli_error([("X", p / 3), ("Y", p / 3), ("Z", p / 3), ("I", 1 - p)]),
                                   ["id", "x"] if noisy_x else ["id"])
    nm.add_all_qubit_quantum_error(pauli_error([(P, p / 15) for P in PAULIS_2Q] + [("II", 1 - p)]), ["cx"])
    nm.add_all_qubit_quantum_error(pauli_error([("X", p), ("I", 1 - p)]), ["reset"])
    nm.add_all_qubit_readout_error(ReadoutError([[1 - p, p], [p, 1 - p]]))
    return nm


def records(result, n_circuits=None):
    """Aer memory strings -> bool arrays in Stim measurement order."""
    def conv(mem):
        return np.array([[c == "1" for c in reversed(s)] for s in mem], dtype=bool)
    if n_circuits is None:
        return conv(result.get_memory())
    return [conv(result.get_memory(i)) for i in range(n_circuits)]


def sample(qc, shots, noise=None, seed=None):
    sim = AerSimulator(noise_model=noise, seed_simulator=seed)
    return records(sim.run(qc, shots=shots, memory=True).result())


def ideal_decoder_unitary():
    """Ideal 3-qubit majority unencoding: CX 0->1, CX 0->2, Toffoli(1,2 -> 0); logical bit ends on q0."""
    d = QuantumCircuit(3)
    d.cx(0, 1); d.cx(0, 2); d.ccx(1, 2, 0)
    return Operator(d).data


def physical_correction_fidelity(rounds, p, shots, seed):
    """Apply the last-round lookup correction *physically* (classically conditioned X), then the ideal
    unencoder, and return per-shot fidelities F = <0|rho_q0|0> (reset mode, |0_L>)."""
    qc = qiskit_memory_circuit(rounds, "reset", 0, final_measure=False, last_syndrome_reg=True)
    syn = qc.cregs[1]
    for value, q in ((1, 0), (3, 1), (2, 2)):  # register value = s0 + 2*s1; matches rse.decoders.LOOKUP
        with qc.if_test((syn, value)):
            qc.x(q)
    qc.save_density_matrix([0, 1, 2], label="rho", pershot=True)
    sim = AerSimulator(method="density_matrix", noise_model=aer_noise(p, noisy_x=False), seed_simulator=seed)
    rhos = np.array([np.asarray(r) for r in sim.run(qc, shots=shots).result().data(0)["rho"]])
    U = ideal_decoder_unitary()
    diag = np.real(np.einsum("ij,sjk,ik->si", U, rhos, U.conj()))
    return diag[:, ::2].sum(axis=1)  # q0 = 0 <=> even basis index (little-endian)
