from collections import Counter

from rse.faults import enumerate_single_faults


def test_site_count_matches_hand_count_r1():
    rows = enumerate_single_faults(1, "reset")
    by_channel = Counter(r["channel"] for r in rows)
    # resets: 5 qubits at prep + 2 ancillas after MR -> 7 X faults
    assert by_channel["X_ERROR"] == 7
    # 4 CNOTs x 15 Paulis
    assert by_channel["DEPOLARIZE2"] == 60
    # idle: q2 (cx1) + q0 (cx2) + 3 data (meas_reset) = 5 qubits x 3 Paulis
    assert by_channel["DEPOLARIZE1"] == 15
    # 2 ancilla results + 3 final data results
    assert by_channel["MR"] == 2 and by_channel["M"] == 3


def test_known_fault_is_located_and_corrected():
    rows = enumerate_single_faults(3, "reset")
    # X on q1 while idle in round 1 after the ancillas are measured: a plain data error
    row = next(r for r in rows if r["where"] == "round1:meas_reset" and r["channel"] == "DEPOLARIZE1"
               and r["qubits"] == "1" and r["pauli"] == "X")
    assert row["majority_ok"] and row["mwpm_history_ok"]
    # Z on a data qubit never changes a Z-basis record, so every decoder succeeds
    assert all(r["raw_ok"] for r in rows if r["channel"] == "DEPOLARIZE1" and r["pauli"] == "Z")
