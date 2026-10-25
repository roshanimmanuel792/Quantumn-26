# Implementation Plan

See `ARCHITECTURE.md` for the reasoning behind each choice. Each stage ends with a check that must pass before the next stage starts. Failures are recorded in `TASKS.md`, never hidden.

## Decisions (team review, approved)

1. **Code:** distance-3 bit-flip repetition code. The report states plainly that it protects against bit flips only, not arbitrary quantum errors.
2. **Noise:** p = 0.01 as an *illustrative* headline value, with a sweep over lower and higher values. The meaning of `p` for each operation is defined in ARCHITECTURE §4. Results are checked for statistical meaningfulness (enough logical errors per point, confidence intervals).
3. **Surface code:** optional extension E6, attempted only after E0–E5 pass.
4. **Report:** drafted in Markdown in `report/`, and copied into `QC Report.docx` after the results are verified.
5. **Metric:** logical success probability. It is called "fidelity" only under the assumptions in ARCHITECTURE §6, and those assumptions are checked numerically.
6. **Single-fault tolerance:** measured in E0 by exhaustive injection, with any counterexamples reported. It is not asserted in the unit tests.
7. **Qiskit:** small checks only (Stage 4), not a second full experiment.

## Stage 0: Environment

- `requirements.txt` with pinned versions; set up with `python -m venv .venv` and `pip install -r requirements.txt`.
- **Check:** `import stim, pymatching, qiskit, qiskit_aer` succeeds.

## Stage 1: Circuits (`rse/circuits.py`)

- `Noise` dataclass: `p_gate, p_idle, p_meas, p_reset`, `Noise.uniform(p)`, and a flag for an ideal final readout.
- `build_memory_circuit(rounds, noise, mode="reset"|"no_reset", logical=0|1)`: schedule as in ARCHITECTURE §3, written out round by round (no `REPEAT`, so fault injection can walk the circuit), with `DETECTOR`s and `OBSERVABLE_INCLUDE(0)` on q0's final measurement.
- `build_physical_baseline(rounds, noise, logical)`: one qubit with reset noise, 3 idle layers per round, and a noisy readout.
- **Tests** (properties of the circuit itself):
  - with no noise, all detectors are 0 and the observable equals `logical`, for each mode and for r = 1, 2, 3;
  - `detector_error_model()` builds, so every detector is deterministic;
  - number of measurements = 2r + 3, number of detectors = 2r + 2;
  - an X error injected on q0, q1 or q2 before round 1 gives syndrome (1,0), (1,1) or (0,1) in every round;
  - a flipped ancilla result in round 2 of 3 (reset mode) fires exactly the two detectors just before and after it in time.

## Stage 2: Decoders (`rse/decoders.py`)

- Every decoder takes raw measurement records (shots × measurements, bool) and returns the decoded logical bit for each shot. `mwpm_history` uses Stim's m2d converter and `pymatching.Matching.from_detector_error_model`.
- **Tests:** every decoder is 100 % correct with no noise; the `last_round` lookup matches a hand-derived table; each single data X error before round 1 is corrected by `majority`, `last_round` and `mwpm_history`.

## Stage 3: Statistics (`rse/stats.py`)

- Wilson interval (via `scipy.stats.binomtest(...).proportion_ci("wilson")`), and an exact McNemar test for comparing two decoders on the same shots.
- **Tests:** a known value (k = 0, n = 100); the interval contains k/n and stays within [0, 1].

## Stage 4: E0, single-fault enumeration (`rse/faults.py`)

- Walk the noisy circuit. For each noise site (each target or target pair of a `DEPOLARIZE1/2`, `X_ERROR` or `M(p)`) and each Pauli it can apply, build a noiseless circuit with just that one fault inserted. All measurements are then deterministic, so one shot gives the exact record. Every decoder is applied to it.
- Output: `results/E0/single_faults.csv` (round count, mode, site, Pauli, outcome for each decoder) and a summary of the counterexamples.
- **Harness tests** (that the enumerator works, not what the outcome is): the site count matches a hand count for r = 1; injecting a known fault reproduces the record from the Stage 1 test.
- **Cross-check:** compare the injection results with Stim's own `dem.shortest_graphlike_error()`.

## Stage 5: Qiskit checks (`rse/qiskit_check.py`)

Small and staged; each step must pass before the next.
1. Build the same circuit in Qiskit and export `figures/circuit_r1.png` (labelled).
2. Noiseless: Qiskit and Stim give identical records for r = 1, 2, 3 in both modes (bit order mapped).
3. A handful of injected single faults: identical records in Qiskit and Stim.
4. One noisy comparison: p = 0.02, r = 1 and 3, 10⁵ shots, `majority` and `mwpm_history` error rates agreeing within their 95 % intervals.
5. Fidelity assumption check (ARCHITECTURE §6): density matrix with physical `last_round` correction against Stim's P_s with ideal final readout, r = 1, 2, 3.

## Stage 6: Experiments (`configs/`, `scripts/run_all.py`)

Fixed seeds. Logical |0_L⟩ unless stated. Shots per noise level target ≥ 100 logical errors per point, capped at 10⁷. Any point with < 20 errors is flagged as statistically weak.

| ID | What | Rounds | p | Modes / decoders |
|---|---|---|---|---|
| E0 | single-fault enumeration | 1, 2, 3 | n/a | both modes; all decoders |
| **E1 (headline)** | success after 1, 2, 3 rounds | 1, 2, 3 | 0.01 | reset; all decoders + physical baseline + noiseless baseline |
| E2 | noise sweep | 1, 2, 3 | 0.001, 0.002, 0.005, 0.01, 0.02, 0.05 | reset; mwpm_history, last_round, majority, physical |
| E3 | ancilla handling | 1, 2, 3 | 0.01 | reset vs no_reset; mwpm_history |
| E4 | what extraction costs | 1, 2, 3 | 0.01 | one noise source at a time (gate / idle / meas / reset) + ideal final readout (the A3 case: P_s = F) |
| E5 | symmetry check | 1, 2, 3 | 0.01 | logical = 1 against E1 |
| E6 (optional) | surface code | 1, 2, 3 | 0.01 | Stim-generated rotated d=3, memory_z and memory_x; mwpm |

**Added during the work** (each prompted by a result that needed explaining; see TASKS.md):

| ID | Why it was added | What |
|---|---|---|
| E3b | no_reset was worse than expected | each noise source alone in both modes, plus all fault pairs at r = 2 |
| E5b | \|1_L⟩ was slightly worse than \|0_L⟩ | \|1_L⟩ with noiseless preparation X gates |
| E7 | to answer the research question directly | extraction vs **no extraction** for the same duration, under uniform noise and idle-light noise (p_idle = p/10), r = 1–3 and a longer sweep up to r = 20 |

**Stored:** `config.json` (all parameters, seed, package versions), `summary.csv` (shots, errors, P_s, P_L, 95 % CI per rounds × decoder), and `syndromes.npz` for E1 (bit-packed raw records + detection events).

## Stage 7: Figures and tables (`scripts/make_figures.py`)

1. **Headline:** P_s against rounds (E1), one line per decoder, error bars, physical baseline.
2. P_L against p (E2), log-log axes.
3. Reset vs no-reset (E3).
4. Noise-source ablation (E4).
5. Detection-event rate per round and per ancilla (E1 history).
6. E0 counterexample table.

All of these are generated from `results/` only.

## Stage 8: Report

Draft in `report/report.md` from `results/*/summary.csv`. Each reference is cited only after its DOI or arXiv ID is checked. Then copy into `QC Report.docx` (Times New Roman 12 pt, single spacing). Candidate references (unverified until checked):

- Nielsen & Chuang, *Quantum Computation and Quantum Information* (2010).
- Shor, PRA 52, R2493 (1995).
- Dennis, Kitaev, Landahl & Preskill, J. Math. Phys. 43, 4452 (2002).
- Fowler, Mariantoni, Martinis & Cleland, PRA 86, 032324 (2012).
- Kelly et al., Nature 519, 66 (2015): repeated rounds of a repetition code on hardware.
- Chao & Reichardt, PRL 121, 050502 (2018): flag qubits.
- Gidney, Quantum 5, 497 (2021): Stim.
- Higgott, ACM TQC 3(3) (2022); Higgott & Gidney, arXiv:2303.15933: PyMatching.
- Google Quantum AI, Nature 614, 676 (2023).
- Javadi-Abhari et al., arXiv:2405.08810 (2024): Qiskit.
