"""Export the project's circuits for online quantum visualizers.

- visualizer/memory_r{1,2,3}_{reset,no_reset}.qasm: OpenQASM 2 of the exact Qiskit twin (rse/qiskit_check.py),
  for IBM Quantum Composer (paste into its code editor). Noise is not part of QASM; Composer shows the ideal circuit.
- visualizer/quirk_links.md: Quirk (algassert.com/quirk) links that show the state live, gate by gate.
"""
import json
import sys
import urllib.parse
from pathlib import Path

from qiskit import qasm2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rse.qiskit_check import qiskit_memory_circuit

OUT = Path(__file__).resolve().parent.parent / "visualizer"


def quirk_url(cols):
    return "https://algassert.com/quirk#circuit=" + urllib.parse.quote(json.dumps({"cols": cols}, separators=(",", ":")))


def quirk_round(t=0):
    # wires 0-2 data; round t uses fresh ancillas on wires 3+2t (Z0Z1) and 4+2t (Z1Z2), standing in for
    # reset, which Quirk lacks. Same CNOT order as rse/circuits.py.
    a, b = 3 + 2 * t, 4 + 2 * t

    def col(**g):
        return [g.get(f"w{w}", 1) for w in range(b + 1)]
    return [col(w0="•", **{f"w{a}": "X"}), col(w1="•", **{f"w{b}": "X"}),
            col(w1="•", **{f"w{a}": "X"}), col(w2="•", **{f"w{b}": "X"}),
            col(**{f"w{a}": "Measure", f"w{b}": "Measure"})]


def quirk_rounds(rounds, error_before=None):
    """`error_before` = round index before which an X error hits data qubit 1."""
    cols = [["H"], ["•", "X"], ["•", 1, "X"]]  # a|000> + b|111>, to show the logical superposition survives
    for t in range(rounds):
        if t == error_before:
            cols.append([1, "X"])
        cols += quirk_round(t)
    return cols


def quirk_links():
    links = {
        "1 round, clean: syndrome 00, logical state untouched": quirk_rounds(1),
        "1 round, X error on data qubit 1: syndrome 11 points at qubit 1": quirk_rounds(1, error_before=0),
        "1 round, X error on data qubit 1, then the correction": quirk_rounds(1, error_before=0) + [[1, "X"]],
        "2 rounds, clean: syndromes 00, 00": quirk_rounds(2),
        "3 rounds, clean: syndromes 00, 00, 00": quirk_rounds(3),
        "3 rounds, X error on data qubit 1 before round 2: syndromes 00, 11, 11": quirk_rounds(3, error_before=1),
    }
    return {k: quirk_url(v) for k, v in links.items()}


def three_round_error_figure():
    """Project circuit, 3 rounds, X on d1 after round 1; ideal Aer run gives the syndrome history."""
    from qiskit_aer import AerSimulator
    qc = qiskit_memory_circuit(3, "reset", 0, extra={"r0:post_reset": [("x", 1)]})
    counts = AerSimulator().run(qc, shots=100, seed_simulator=1).result().get_counts()
    assert len(counts) == 1, counts  # no noise, so every shot is identical
    bits = next(iter(counts))[::-1]  # Qiskit prints m[0] last
    syndromes = [bits[2 * t:2 * t + 2] for t in range(3)]
    assert syndromes == ["00", "11", "11"] and bits[6:] == "010", bits
    fig = OUT.parent / "figures" / "circuit_r3_error.png"
    qc.draw("mpl", fold=-1).savefig(fig, dpi=200, bbox_inches="tight")
    print("wrote", fig, "syndromes", syndromes, "data", bits[6:])


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    three_round_error_figure()
    for mode in ("reset", "no_reset"):
        for r in (1, 2, 3):
            path = OUT / f"memory_r{r}_{mode}.qasm"
            path.write_text(qasm2.dumps(qiskit_memory_circuit(r, mode)), encoding="utf-8")
            print("wrote", path)
    lines = ["# Quirk links (open in a browser)", "",
             "Wires 1-3 are data qubits d0-d2. Each round then gets its own pair of fresh ancillas (Z0Z1, Z1Z2): "
             "wires 4-5 for round 1, 6-7 for round 2, 8-9 for round 3. Quirk has no reset, so fresh ancillas do its job. "
             "These are ideal (noise-free) circuits for seeing the state; the noisy results are in `results/`.", ""]
    lines += [f"- [{name}]({url})" for name, url in quirk_links().items()]
    (OUT / "quirk_links.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", OUT / "quirk_links.md")
