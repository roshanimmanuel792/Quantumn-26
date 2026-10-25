"""Distance-3 bit-flip repetition code memory circuits (see ARCHITECTURE.md §3-4).

Qubits: data q0, q1, q2 = 0, 1, 2; ancillas a0 (Z0Z1), a1 (Z1Z2) = 3, 4.
Measurement order: round t ancillas at indices 2t, 2t+1, then final data at 2r, 2r+1, 2r+2.
"""
from dataclasses import dataclass

import stim

DATA = (0, 1, 2)
ANC = (3, 4)
MODES = ("reset", "no_reset")


@dataclass(frozen=True)
class Noise:
    p_gate: float = 0.0
    p_idle: float = 0.0
    p_meas: float = 0.0
    p_reset: float = 0.0
    ideal_final_readout: bool = False
    p_prep_gate: float | None = None  # noise on the logical-X preparation gates; None = same as p_gate

    @property
    def prep(self):
        return self.p_gate if self.p_prep_gate is None else self.p_prep_gate

    @classmethod
    def uniform(cls, p, **overrides):
        return cls(**{"p_gate": p, "p_idle": p, "p_meas": p, "p_reset": p, **overrides})


def _noise(c, name, targets, p):
    if p > 0:
        c.append(name, targets, p)


def syndrome_meas(t, j, mode):
    """Measurement indices whose XOR is the syndrome bit of check j in round t."""
    if mode == "reset" or t == 0:
        return {2 * t + j}
    return {2 * t + j, 2 * (t - 1) + j}  # no_reset: ancilla accumulates, so take the change


def build_memory_circuit(rounds, noise=Noise(), mode="reset", logical=0):
    assert rounds >= 1 and mode in MODES and logical in (0, 1)
    c = stim.Circuit()
    n_meas = 0

    def rec(indices):
        return [stim.target_rec(i - n_meas) for i in sorted(indices)]

    c.append("R", DATA + ANC)
    _noise(c, "X_ERROR", DATA + ANC, noise.p_reset)
    if logical:
        c.append("X", DATA)
        _noise(c, "DEPOLARIZE1", DATA, noise.prep)
    c.append("TICK")

    for t in range(rounds):
        for pairs, idle in (([0, 3, 1, 4], [2]), ([1, 3, 2, 4], [0])):
            c.append("CX", pairs)
            _noise(c, "DEPOLARIZE2", pairs, noise.p_gate)
            _noise(c, "DEPOLARIZE1", idle, noise.p_idle)
            c.append("TICK")
        c.append("MR" if mode == "reset" else "M", ANC, noise.p_meas)
        if mode == "reset":
            _noise(c, "X_ERROR", ANC, noise.p_reset)
        _noise(c, "DEPOLARIZE1", DATA, noise.p_idle)
        n_meas += 2
        for j in range(2):
            prev = syndrome_meas(t - 1, j, mode) if t else set()
            c.append("DETECTOR", rec(syndrome_meas(t, j, mode) ^ prev), [j, t])
        c.append("TICK")

    c.append("M", DATA, 0.0 if noise.ideal_final_readout else noise.p_meas)
    n_meas += 3
    for j in range(2):
        data_parity = {2 * rounds + j, 2 * rounds + j + 1}
        c.append("DETECTOR", rec(data_parity ^ syndrome_meas(rounds - 1, j, mode)), [j, rounds])
    c.append("OBSERVABLE_INCLUDE", rec({2 * rounds}), 0)
    return c


def build_encoded_idle_baseline(rounds, noise=Noise(), logical=0):
    """The 3 data qubits held for the same duration (3 layers/round) with NO syndrome extraction, then read
    out; decoded by majority. Answers: is running the extraction circuit better than not running it?"""
    c = stim.Circuit()
    c.append("R", DATA)
    _noise(c, "X_ERROR", DATA, noise.p_reset)
    if logical:
        c.append("X", DATA)
        _noise(c, "DEPOLARIZE1", DATA, noise.prep)
    for _ in range(3 * rounds):
        _noise(c, "DEPOLARIZE1", DATA, noise.p_idle)
        c.append("TICK")
    c.append("M", DATA, 0.0 if noise.ideal_final_readout else noise.p_meas)
    return c


def build_physical_baseline(rounds, noise=Noise(), logical=0):
    """One unencoded qubit exposed to the same reset, idle (3 layers/round) and readout noise."""
    c = stim.Circuit()
    c.append("R", [0])
    _noise(c, "X_ERROR", [0], noise.p_reset)
    if logical:
        c.append("X", [0])
        _noise(c, "DEPOLARIZE1", [0], noise.prep)
    for _ in range(3 * rounds):
        _noise(c, "DEPOLARIZE1", [0], noise.p_idle)
        c.append("TICK")
    c.append("M", [0], 0.0 if noise.ideal_final_readout else noise.p_meas)
    c.append("OBSERVABLE_INCLUDE", [stim.target_rec(-1)], 0)
    return c
