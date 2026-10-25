# Architecture: Repeated Syndrome Extraction

Status: **plan approved** with these decisions: repetition code main, p = 0.01 headline plus sweep, surface code only as an optional extension after the main experiments pass, report drafted in Markdown and then poured into `QC Report.docx`.

## 1. Research question

When syndrome extraction is repeated 1, 2 or 3 times in a noisy circuit, does the extra syndrome information protect the logical qubit enough to make up for the extra faults the extraction circuit adds?

## 2. Technical choices

| Decision | Choice | Why |
|---|---|---|
| Code | Distance-3 **bit-flip repetition code**: 3 data qubits, 2 ancillas, stabilisers Z₀Z₁ and Z₁Z₂ | Small enough to draw and explain gate by gate, and it runs on Qiskit too. Corrects any single X fault. |
| Main simulator | **Stim** (stabilizer, circuit-level noise) | Supports mid-circuit measurement, reset, `MR`, and Pauli noise on every operation. Samples millions of shots per second, which matters because logical error rates are small (see §7). It also builds the detector error model the decoder needs. |
| Decoder | **PyMatching** (MWPM) on the detector error model Stim generates | The established decoder for repetition and surface codes. Its edge weights come from the same noise model we simulate. |
| Cross-check and diagrams | **Qiskit + Qiskit Aer** (kept small) | Rebuilds the same circuit independently with a native Aer noise model. Used for: (a) the labelled circuit diagram, (b) checking that Qiskit and Stim give identical measurement records for noiseless circuits and for a few deliberately injected faults, (c) one small noisy statistical comparison, and (d) the density-matrix check of the fidelity assumptions in §6. It is not a second full experiment. It also covers the rubric's platform evaluation. |
| Statistics | Wilson 95 % binomial interval | Behaves well when there are few errors, unlike the normal approximation. |

### Why not a surface code as the main experiment?

A distance-3 rotated surface code (17 qubits) protects against both X and Z errors, which the repetition code does not. Hand-building its extraction schedule correctly, including the CNOT ordering that avoids hook errors, is a lot of work for a 5-mark implementation criterion, and nothing it adds is needed to answer the research question. **Optional extension E6** runs Stim's built-in, library-generated d=3 surface-code memory circuit with the same noise parameters and the same decoder, clearly labelled as not our own circuit.

### Limitations of the repetition code (stated up front)

- It protects only against **bit flips (X)**. Z errors pass through unseen. A logical |+⟩ would **not** be protected, so all main experiments use Z-basis logical states (|0_L⟩, plus |1_L⟩ as a symmetry check).
- At distance 3 it corrects one fault. Two faults in the wrong places cause a logical error.
- Its weight-2 checks need no flag qubits: an ancilla fault can spread to at most one data qubit per CNOT, and the code already corrects single data errors. So we **do not** add flag qubits. A flag ancilla added without a real need would just be noisy decoration (see `docs/02` §2B).

## 3. Circuit (one round, ancilla reset mode)

```
q0 ──■───────────────────────────── (idle during M/R)
q1 ──┼────■────■──────────────────
q2 ──┼────┼────┼────■─────────────
a0 ──X────X────┼────┼───M─R──      a0 measures Z0Z1
a1 ───────────X────X───M─R──      a1 measures Z1Z2
     └layer 1┘ └layer 2┘
```

Actual schedule, two CNOT layers per round:
- Layer 1: `CX q0→a0`, `CX q1→a1` (q2 idles)
- Layer 2: `CX q1→a0`, `CX q2→a1` (q0 idles)
- Layer 3: measure-and-reset `a0, a1` (all data qubits idle)

Whole experiment for `r` rounds: reset all → prepare logical state → `r` rounds → measure all data qubits in Z. The logical observable is the decoded value of the data qubits.

### Ancilla modes (the "fault-aware ancilla handling" part)

| Mode | Per round | Syndrome bit sₜ | Noise exposure |
|---|---|---|---|
| `reset` (main) | `M` then `R` | mₜ | measurement flip + reset flip |
| `no_reset` | `M` only; ancilla keeps its value | mₜ ⊕ mₜ₋₁ | measurement flip only; no reset error, but a single bad measurement corrupts two consecutive syndromes |

Both are real hardware options. The problem statement allows either, and comparing them is one of our experiments.

### Single-fault tolerance is measured, not assumed

The hope is that no single fault (at any gate, idle, measurement or reset location, of any Pauli type) causes a logical failure for `mwpm_history`. Whether this holds depends on the exact schedule, the detector definitions at the time boundaries, the decoder and the ancilla mode. Experiment **E0** checks it by brute force: every fault location × every Pauli in its channel, injected one at a time, then every decoder applied. All counterexamples are reported, for every decoder, whatever the outcome.

## 4. Noise model (circuit-level, one parameter `p`)

`p` is an **illustrative** parameter, not a claim about any particular hardware. Its exact meaning for each operation:

| Location | Meaning of `p` | Stim | Qiskit Aer (explicit `pauli_error`, so `p` means the same thing) |
|---|---|---|---|
| After each CNOT | with prob. `p`, one of the 15 non-identity two-qubit Paulis, each `p/15` | `DEPOLARIZE2(p)` | `pauli_error` over the 15 Paulis at `p/15` + `II` at `1−p` on `cx` |
| After each single-qubit gate (X for |1_L⟩) | with prob. `p`, X, Y or Z, each `p/3` | `DEPOLARIZE1(p)` | `pauli_error` X/Y/Z at `p/3` on `x` |
| Idle qubit, per layer | same as single-qubit gate | `DEPOLARIZE1(p)` | same, on an explicit `id` |
| Measurement | the **reported bit** is flipped with prob. `p`; the qubit itself is not disturbed | `M(p)` | `ReadoutError([[1−p,p],[p,1−p]])` |
| After each reset | qubit left in \|1⟩ instead of \|0⟩ with prob. `p` | `R` then `X_ERROR(p)` | `pauli_error` X at `p` on `reset` |

Note: Aer's `depolarizing_error(λ, n)` is **not** the same parameter (λ includes the identity term, so for one qubit each Pauli gets λ/4). That is why the Qiskit model uses explicit Pauli lists.

Every probability can be switched off on its own (`p_gate`, `p_idle`, `p_meas`, `p_reset`). That is what makes the **noise-source ablation** in E4 possible: it measures *which* part of syndrome extraction does the damage.

**Why extraction can add errors** (what E4 tests):
1. `DEPOLARIZE2` after a data–ancilla CNOT can put X on the **data** qubit, so checking a qubit can damage it.
2. Correlated faults: one two-qubit fault can flip a data qubit *and* the ancilla. That creates confusing syndromes, which is why the decoder needs the history.
3. Measurement and reset flips produce false syndromes. A decoder that trusts a single round "corrects" an error that never happened.
4. Each extra round adds three layers of idling for the data qubits.
5. (Z faults spread from ancilla to data through CNOT. They are harmless for |0_L⟩ but would hurt phase information. This is discussed, not simulated, because the repetition code cannot see them.)

## 5. Decoders (all run on the **same** sampled shots, so the comparison is paired)

| Name | Uses | Role |
|---|---|---|
| `raw` | final value of q0 only, no correction | unencoded reference *inside* the same circuit |
| `majority` | final data readout only (ignores every ancilla) | do the ancillas help at all? |
| `last_round` | lookup table on the **last** ancilla syndrome, applied to the final data, then majority | the "trust one snapshot" strategy |
| `mwpm_history` | detection events from **all** rounds + final readout, PyMatching | proposed approach A |
| `ml_history` | the same detection events, decoded by exact maximum likelihood (a lookup table of P(pattern, flip) computed from Stim's detector error model) | *added during E1*: an upper bound on what the history can give, used to separate "history doesn't help" from "MWPM is approximate". Feasible only up to r = 8. |

Baselines (not decoders of the same shots): an **unencoded qubit** with the same reset, idle and readout noise for the same number of layers, and **no extraction**: the 3 data qubits idle for the same duration with no ancillas, then a majority vote (added for E7).

Detection events: round 1 compares against the known-zero initial syndrome, round t compares against round t−1, and a final detector compares the parity of the measured data with the last round. Stim refuses to build a detector error model if a detector is not deterministic without noise, which is a built-in correctness check.

## 6. Metric

**What the experiment measures:**
- **Logical success probability** P_s = (shots whose decoded logical bit equals the prepared bit) / shots.
- **Logical error rate** P_L = 1 − P_s. It is *per experiment* (after r rounds), not per round, unless explicitly converted.

**What it does not automatically measure:** **logical-state fidelity** F = ⟨ψ_L|ρ_L|ψ_L⟩. Here ρ_L is the logical-qubit state obtained by applying the decoder's recovery and then an *ideal* unencoding map to the data qubits. We report P_s as F **only when all of these assumptions hold**:

| # | Assumption | Holds in our main experiment? |
|---|---|---|
| A1 | All noise is stochastic Pauli noise (no coherent errors, amplitude damping or leakage) | Yes, by construction of the noise model |
| A2 | The input is a Z eigenstate (\|0_L⟩ or \|1_L⟩), and every gate maps computational-basis states to basis states (R, X, CNOT, Z-measurement) | Yes |
| A3 | The final readout of the data is **ideal** | **No** in the main runs (readout is noisy). **Yes** in the E4 "ideal final readout" variant |
| A4 | Fidelity is defined relative to the same decoder's recovery, followed by ideal unencoding | By definition |

*Argument:* by A1 and A2, each simulated run ends in a computational-basis state |x⟩ times a global phase. Z errors give only a phase on such states. A Z measurement does not disturb |x⟩, so applying the decoder's X correction after an ideal readout (A3) gives the same logical outcome as applying it coherently before. The recovered logical state in each run is therefore |0_L⟩ or |1_L⟩, and F = Pr[recovered = target] = P_s.

*Verification (not just the argument):* a Qiskit Aer density-matrix run applies the `last_round` correction **physically** with classically conditioned X gates, then an ideal majority-unencoding circuit, and reads F = ⟨0|ρ_q0|0⟩. That F is compared with Stim's P_s for the same decoder with ideal final readout (r = 1, 2, 3). If they disagree, the assumption is wrong and gets reported.

**Reporting rule:** main results are labelled "logical success probability". The word "fidelity" is used only for the A3-satisfying variant, or when quoting the problem statement. Outside these assumptions (coherent errors, a |+_L⟩ input, noisy readout) P_s and F can differ, and this code gives no information about phase errors at all.

## 7. Expected behaviour (to test, not to assume)

In a memory experiment each round also means more elapsed time, so P_s *after r rounds* would be expected to fall roughly linearly in r for small p. That is not by itself proof that extraction "hurts". The informative comparisons are:
- the decoders against each other on the same shots (does history help?);
- the encoded result against an **unencoded single qubit** given the same number of layers of the same noise (does the code help at all?);
- the noise-source ablation (which operation causes the extra errors?).

At p = 10⁻³ we expect P_L of roughly 10⁻⁵. Resolving that needs about 10⁷ shots, which is why Stim is the main simulator.

## 8. Code layout

```
rse/                  # Python package: "repeated syndrome extraction"
  circuits.py         # build_memory_circuit(rounds, noise, mode, logical) -> stim.Circuit
                      # build_physical_baseline(rounds, noise) -> stim.Circuit
  decoders.py         # raw / majority / last_round / mwpm_history
  stats.py            # Wilson interval, paired decoder comparison
  faults.py           # E0: enumerate + inject every single fault
  qiskit_check.py     # same circuit in Qiskit + Aer noise model; diagram export
  experiment.py       # runs a config, saves results
configs/*.json        # every experiment's parameters (p, shots, seed, modes, rounds)
scripts/run_all.py    # runs every experiment from configs/ -> results/
scripts/make_figures.py
tests/                # pytest
results/<exp>/        # config.json, summary.csv, syndromes.npz (raw records, bit-packed)
figures/              # PNGs used by the report
report/               # written only after the results are verified
```
