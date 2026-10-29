# Abstract

We simulate a distance-3 bit-flip repetition code (3 data qubits, 2 ancillas) through 1, 2 and 3 rounds of syndrome extraction. Each round uses mid-circuit measurement and ancilla reset, under circuit-level Pauli noise of strength p on every gate, idle step, measurement and reset. Four decoders run on the same 2×10⁶ shots: majority vote of the data, a last-round lookup table, minimum-weight perfect matching (MWPM) over the syndrome history, and exact maximum likelihood (ML) over that history. At p = 0.01, the best logical success probability falls from 0.99597 (1 round) to 0.99322 (2) and 0.99023 (3). The encoded qubit beats an unencoded qubit by about 7–10× in error rate, and history-based decoding beats data-only and last-round decoding from round 2 onward. An exhaustive fault-injection study shows how extraction itself causes failures: a CNOT fault midway through extraction produces a syndrome that points at the wrong qubit, and a decoder that trusts one round turns a correctable error into a logical error. When idle noise is ten times weaker than gate noise, skipping extraction altogether gives a lower error rate for every memory length we tested, up to 20 rounds.

**Keywords:** quantum error correction, repetition code, syndrome extraction, mid-circuit measurement, decoding, Stim, Qiskit.

# Chapter 1. Quantum Concepts and Principles

## 1.1 Introduction and problem statement

Qubits and quantum operations are noisy. Quantum error correction (QEC) spreads one *logical* qubit across several *physical* qubits so that errors can be detected and corrected without measuring, and so destroying, the stored information [1, 2]. Errors are found by measuring **stabilisers**: parity checks such as Z₀Z₁ ("are qubits 0 and 1 the same?"). These are copied onto extra **ancilla** qubits with CNOT gates, and the ancillas are then measured. The measured parity bits form the **syndrome**.

Syndrome extraction is itself built from noisy CNOTs, measurements and resets. It can damage the data it is checking and report syndromes that are wrong. Repeating the extraction gives more information, but it also adds more operations that can fail.

**Problem statement (Team 24):** *Run 3 rounds of syndrome measurement with ancilla reset or mid-circuit measurement and noisy gates. Compare logical fidelity after 1, 2, and 3 rounds, and explain why syndrome extraction itself can introduce errors.*

**Research question.** When syndrome extraction is repeated in a noisy circuit, does the extra syndrome information protect the logical state enough to make up for the extra faults the extraction adds?

## 1.2 Objectives and scope

1. Implement repeated syndrome extraction with mid-circuit measurement and ancilla reset (and compare against no reset).
2. Define the noise model precisely and apply it to every operation.
3. Compare logical success after 1, 2 and 3 rounds, with the same state, noise, decoders and metric throughout.
4. Compare decoders that use the syndrome history against simpler ones.
5. Measure where logical failures come from, and explain why extraction can introduce errors.
6. Validate the simulation independently, and report statistical uncertainty.

**In scope:** a distance-3 bit-flip repetition code, |0_L⟩ (and |1_L⟩) inputs, stochastic Pauli noise, simulation only. **Out of scope:** phase-error protection, coherent errors, leakage, real hardware, and the surface code (an optional extension that we did not do; see §5.11).

## 1.3 Core quantum principles used

- **Qubits vs classical bits.** A classical bit is 0 or 1 and can be copied and read freely. A qubit holds α|0⟩ + β|1⟩, cannot be copied (no-cloning), and measuring it collapses it. So quantum data cannot be protected by simply making copies and comparing them; it has to be *encoded* [1].
- **Superposition.** The code stores a logical qubit as α|000⟩ + β|111⟩. Error correction must keep α and β intact without ever learning them.
- **Entanglement.** For α, β ≠ 0 the encoded state is an entangled three-qubit state, and each extraction CNOT briefly entangles the ancilla with the data. When the ancilla is measured, it carries away only the *parity* information, not the logical information.
- **Measurement.** We use *mid-circuit* projective measurements of the ancillas. Measuring the parity Z₀Z₁ does not disturb α|000⟩ + β|111⟩, because both parts have the same parity. Measurement also *discretises* errors: after a parity measurement, a small unwanted rotation becomes either "no error" or "a full bit flip", which is why correcting a finite set of Pauli errors is enough [1].
- **Interference.** Our circuit uses only CNOTs, X gates, resets and Z-basis measurements, so interference plays no active role here. It would matter for codes that also detect phase errors, whose extraction circuits use Hadamard gates. That is one reason the repetition code does not protect phase information (§5.11).

## 1.4 Why quantum computing is relevant to this problem

The problem *is* a quantum-computing problem: useful quantum algorithms need long sequences of operations, and today's error rates are too high for long computations without error correction [4, 6]. Error correction can only work if the extraction circuits do not add more errors than they remove. This project studies exactly that trade-off at the smallest scale where it can be seen and explained gate by gate.

## 1.5 Background and related work

Shor's 1995 code first showed that quantum memory can be protected by encoding [2]. Dennis et al. analysed memories in which the syndrome measurements are themselves faulty. They showed that repeating the measurements and decoding the space–time history of syndrome *changes* handles measurement errors, using minimum-weight matching [3]. Fowler et al. review the surface code, its repeated extraction cycle, and matching decoders [4]. Kelly et al. ran repetition codes through repeated cycles of error detection on superconducting hardware and showed that bit-flip errors were suppressed [5]. Google Quantum AI ran surface-code memories over many extraction cycles and compared code distances 3 and 5 [6]. A single fault in an extraction circuit can spread through the CNOTs. Chao and Reichardt showed how "flag" ancillas can detect such spreading with few extra qubits [7]. Stim [8], PyMatching [9] and Qiskit [10] are the software tools used here.

# Chapter 2. Quantum Circuit and Gate Design

## 2.1 Code and logical state

- **Code:** distance-3 bit-flip repetition code. Data qubits d0, d1, d2; ancilla a0 measures Z₀Z₁, ancilla a1 measures Z₁Z₂. It corrects any single X (bit-flip) error and **no** Z (phase) errors.
- **Logical input:** |0_L⟩ = |000⟩ in all main runs. |1_L⟩ = |111⟩ is used as a symmetry check.
- **Output:** the decoded logical bit after a destructive Z readout of the data at the end.

## 2.2 Gates used and why

| Gate / operation | Where | Why it was chosen |
|---|---|---|
| CNOT (CX) | data → ancilla, 4 per round | copies a data qubit's bit value into the ancilla's parity without measuring the data |
| Mid-circuit measurement (Z basis) | ancillas, every round | reads the syndrome while the computation continues |
| Reset | ancillas after each measurement; all qubits at start | returns ancillas to \|0⟩ so they can be reused |
| X | data, only to prepare \|1_L⟩ | logical bit flip, for the symmetry check |
| Identity (idle) | qubits not used in a layer | marks where idle noise acts; real qubits keep decohering while they wait |

No Hadamard or phase gates are needed: the code measures only Z-type parities.

## 2.3 Circuit diagram

![One round of syndrome extraction](../figures/circuit_r1.png)

*Figure 1. One round of syndrome extraction followed by the final data readout (Qiskit drawing of the circuit we simulate). d = data qubits, a = ancillas, m = classical record. Barriers separate the time layers.*

| Layer | Operations | Idle | Purpose |
|---|---|---|---|
| 1 | CX d0→a0, CX d1→a1 | d2 | each ancilla collects the first qubit of its parity |
| 2 | CX d1→a0, CX d2→a1 | d0 | each ancilla collects the second qubit; a0 now holds d0⊕d1, a1 holds d1⊕d2 |
| 3 | measure a0, a1 (mid-circuit), then reset them to \|0⟩ | d0, d1, d2 | read the syndrome and prepare the ancillas for the next round |

Layers 1–3 are repeated r = 1, 2 or 3 times, and then all three data qubits are measured.

## 2.4 Step-by-step evolution of the state

1. **Start.** Reset gives |d0 d1 d2⟩|a0 a1⟩ = |000⟩|00⟩ = |0_L⟩|00⟩.
2. **Suppose a bit flip hits d1** before the round: the data becomes |010⟩.
3. **Layer 1:** CX d1→a1 sets a1 = 0⊕1 = 1; CX d0→a0 leaves a0 = 0.
4. **Layer 2:** CX d1→a0 sets a0 = 0⊕1 = 1; CX d2→a1 leaves a1 = 1.
5. **Layer 3:** measuring gives syndrome (a0, a1) = (1, 1), which means "the middle qubit flipped". The logical value is never revealed. The ancillas are reset to |00⟩.
6. Flips on d0 or d2 would have given (1, 0) or (0, 1). No error gives (0, 0).

For a superposition α|000⟩ + β|111⟩ with a flip on d1, both branches give the same syndrome (1,1), so the measurement locates the error without collapsing α and β. That is the key quantum idea behind the circuit.

## 2.5 Using the syndrome history: detection events

Let s_{t} be the syndrome in round t. The *detection events* are s_{1} (compared with the known starting value 0), then s_{t} ⊕ s_{t−1} for later rounds, and finally (parity of the measured data) ⊕ s_{r}. With r rounds there are 2r + 2 detection events. A data error that persists fires a detection event once, when it first appears. A one-off wrong measurement fires two detection events next to each other in time. That difference is what history-based decoding uses. Figure 13 (Appendix B) shows the full 3-round circuit with a bit flip injected on d1 after round 1. A noiseless run gives syndromes 00, 11, 11, so the change between rounds 1 and 2 dates the error.

## 2.6 Ancilla handling, and why no flag qubits

- **reset** (main mode): measure, then reset. The syndrome is the measured bit.
- **no_reset**: measure only. The ancilla keeps accumulating parities, so s_{t} = m_{t} ⊕ m_{t−1}, and each measurement result feeds two syndrome bits.

Each CNOT touches one data qubit and one ancilla, and each check involves only two data qubits. An ancilla fault can therefore reach at most one data qubit, which the code already corrects. Flag qubits [7] would only add more noisy operations, so we use none. Chapter 5 confirms this by brute force: matching and ML decoding correct every possible single fault.

# Chapter 3. Quantum–Classical Algorithm Analysis

## 3.1 The quantum algorithm used

Quantum error correction is not a speed-up algorithm like Grover's or Shor's. It is a **hybrid quantum–classical loop**. The quantum part is the repeated syndrome-extraction circuit (Chapter 2), which produces a stream of syndrome bits. The classical part is the **decoder**, which turns that stream into a decision about which error happened and so what the logical value is. We compare four classical decoders on identical quantum data.

## 3.2 Equivalent classical algorithm

The classical equivalent is the **3-bit repetition code with majority voting**: store a bit three times, read all three, take the majority. It corrects any single flipped bit. The quantum version cannot copy or read the data mid-way, so it learns only parities through ancillas. Its decoder must also cope with the parity measurements being wrong, which has no counterpart in the classical code.

## 3.3 Comparison table

| Strategy | Information used | Time per shot | Space / resources | Scalability | Practical limit seen here |
|---|---|---|---|---|---|
| Classical repetition (majority) | the bits themselves | O(n) | n bits | any size | needs copying and reading; impossible for quantum data |
| `majority` (quantum, data only) | final destructive data readout | O(n) | n data qubits (+ ancillas if extraction runs) | any size | ignores ancillas; errors pile up over rounds (§5.3) |
| `last_round` lookup | last syndrome only | O(1) table lookup | table of 2^{checks} entries | small codes | fooled by mid-extraction faults (§5.5) |
| `mwpm_history` (MWPM) | all detection events + final readout | polynomial (matching algorithm) | graph with one node per detection event | standard for large codes [3, 4, 9] | picks the single likeliest error chain, not the likeliest logical outcome (§5.4) |
| `ml_history` (exact ML) | the same history | O(1) after building the table | table of 2^{2r+3} probabilities | exponential; used only up to r = 8 | optimal for the assumed noise model; not scalable |

## 3.4 Where a quantum advantage does and does not apply

No computational speed-up is claimed or possible here: QEC is overhead. The quantum code does something the classical code cannot, which is protect *quantum* information (α, β) against bit flips. The decoding is entirely classical, and its speed and accuracy matter: a better classical decoder lowered the logical error rate measurably on the same quantum data (Chapter 5).

# Chapter 4. Implementation Details

## 4.1 Methodology

Following our proposed solution, we combine two ideas and **test** them rather than assuming they help.

- **A: Syndrome-history decoding.** Turn the syndromes from all rounds into detection events and decode them with MWPM (scalable) and exact ML (optimal reference). Compare both against data-only and last-round decoders **on the same shots**, using an exact McNemar test.
- **B: Fault-aware extraction.** Model the whole ancilla life cycle explicitly (reset → CNOTs → mid-circuit measurement → reset), put noise on every operation, then:
  - inject every possible single fault, and every pair of faults, one at a time;
  - switch noise sources on one at a time;
  - compare measure-and-reset with measure-without-reset;
  - compare running extraction with not running it at all.

## 4.2 Tools, platform and evaluation

| Tool | Used for | Strengths | Limitations | Cost / access |
|---|---|---|---|---|
| Stim 1.16.0 [8] | main sampling (10⁶–10⁷ shots per point) and detector error models | fast (each 2×10⁶-shot configuration was sampled and decoded in a few seconds on our machine); native mid-circuit measurement and reset | only Clifford circuits with Pauli noise | free, open source |
| PyMatching 2.4.0 [9] | MWPM decoding | standard, fast, reads Stim's error model directly | approximate (single best chain) | free, open source |
| Qiskit 2.6.1 + Aer 0.18.0 [10] | independent rebuild, cross-checks, density-matrix fidelity check, circuit diagram | general noise models, conditional gates, density matrices | much slower; not practical for 10⁷ shots | free, open source |
| IBM Quantum hardware | not used | real noise, dynamic circuits | queue time, limited free access; results would mix in noise we cannot control | free tier with limits |

We chose a **simulator over hardware** because the study needs controlled, adjustable noise (each source switched on separately) and millions of shots per point.

## 4.3 Noise model

One parameter p, illustrative and not a hardware calibration:

| Location | What p means | Stim | Qiskit Aer |
|---|---|---|---|
| after each CNOT | one of the 15 non-identity two-qubit Paulis, each with prob. p/15 | DEPOLARIZE2(p) | explicit Pauli error, 15 terms |
| after an idle step or X gate | X, Y or Z, each with prob. p/3 | DEPOLARIZE1(p) | explicit Pauli error |
| measurement | the *reported* bit is flipped with prob. p; the qubit is not disturbed | M(p) | readout error |
| after reset | qubit left in \|1⟩ with prob. p | X_ERROR(p) | X error on reset |

Under this model, a CNOT flips its data qubit with probability 8p/15 and an idle step does so with probability 2p/3. This matters in §5.7.

## 4.4 Implementation steps and key code

1. `rse/circuits.py` builds the noisy circuit for r rounds, the detection events and two baselines (an unencoded qubit; the data with no extraction).
2. `rse/decoders.py` implements the four decoders. The exact-ML decoder builds a table of P(detection pattern, logical flip) from Stim's error model.
3. `rse/faults.py` injects single faults and pairs of faults one at a time.
4. `rse/qiskit_check.py` rebuilds the circuit in Qiskit for the cross-checks.
5. `scripts/run_all.py` runs every experiment and writes `config.json` and `summary.csv`. `scripts/make_figures.py` produces every figure and table in this report from those files.
6. 87 automated tests (pytest) check the circuits, decoders, statistics and fault injection; all pass.

One extraction round (from `rse/circuits.py`):

```python
for pairs, idle in (([0, 3, 1, 4], [2]), ([1, 3, 2, 4], [0])):   # two CNOT layers
    c.append("CX", pairs)
    _noise(c, "DEPOLARIZE2", pairs, noise.p_gate)
    _noise(c, "DEPOLARIZE1", idle, noise.p_idle)
c.append("MR" if mode == "reset" else "M", ANC, noise.p_meas)    # mid-circuit measure (+reset)
if mode == "reset":
    _noise(c, "X_ERROR", ANC, noise.p_reset)
_noise(c, "DEPOLARIZE1", DATA, noise.p_idle)                      # data idle during measurement
```

Exact maximum-likelihood decoding (from `rse/decoders.py`): every independent error mechanism mixes the probability table with a copy of itself shifted by that mechanism's symptoms.

```python
for inst in dem.flattened():
    ...
    dist = (1 - p) * dist + p * dist[idx ^ mask]
self.flip = dist[2 ** n:] > dist[:2 ** n]    # flip when P(pattern, flip) > P(pattern, no flip)
```

The full source code is in the project repository, **https://github.com/roshanimmanuel792/Quantumn-26** (Appendix C). The console output of an actual run is shown in Appendix B (Figures 10–12).

## 4.5 Simulation setup

- **Qubits:** 5 (3 data + 2 ancillas). **Backend:** Stim stabilizer simulator; Qiskit Aer for checks.
- **Shots:** 2×10⁶ per point for the headline experiment; 10⁶–10⁷ for the noise sweep. Fixed seeds, recorded in each `config.json`.
- **Uncertainty:** 95 % Wilson intervals; exact McNemar tests for comparing decoders on the same shots.

| ID | Purpose | Settings |
|---|---|---|
| E0 | every single fault, injected and decoded | r = 1–3, both ancilla modes |
| **E1** | **headline: 1, 2, 3 rounds** | p = 0.01, reset, \|0_L⟩, 2×10⁶ shots, all decoders + unencoded and noiseless baselines |
| E2 | noise sweep | p ∈ {0.001, 0.002, 0.005, 0.01, 0.02, 0.05} |
| E3 / E3b | reset vs no reset, and why | p = 0.01; single noise sources; all fault pairs at r = 2 |
| E4 | one noise source at a time; ideal final readout | p = 0.01, 5×10⁶ shots |
| E5 / E5b | \|1_L⟩ vs \|0_L⟩; with noiseless preparation | p = 0.01 |
| E7 | extraction vs **no extraction** for the same duration | uniform noise and idle-light noise (p_{idle} = p/10); r = 1–20 |

# Chapter 5. Results, Validation and Interpretation

## 5.1 What is measured: success probability, error rate and fidelity

- **Logical success probability** P_{s}: the fraction of shots whose decoded logical bit equals the prepared bit. **This is what we measure.**
- **Logical error rate** P_{L} = 1 − P_{s}, for the whole experiment after r rounds, not per round.
- **Logical-state fidelity** F = ⟨ψ_L|ρ_L|ψ_L⟩: the overlap of the decoded logical state with the target. In general this is *not* the same quantity as P_{s}.

For our setting, F = P_{s} holds **only under all four of these assumptions**:
- A1: the noise is stochastic Pauli noise;
- A2: the input is a Z eigenstate, and all gates map basis states to basis states;
- A3: the final readout is ideal;
- A4: F is defined with respect to the same decoder's correction followed by ideal unencoding.

A1, A2 and A4 hold in all our runs. A3 holds only in the "ideal final readout" variant of E4. **The main results are therefore reported as success probability, not fidelity.** We verified F = P_{s} numerically for the A3 case (§5.2).

## 5.2 Validation

| Check | Result |
|---|---|
| Noiseless circuits: every detection event 0, every decoder correct (r = 1–3, both modes, \|0_L⟩ and \|1_L⟩) | pass; also 10 000/10 000 noiseless shots in E1 |
| Hand-predicted syndromes for injected X errors and measurement flips (theory vs simulation) | pass |
| **Qiskit vs Stim, every single fault injected** (r = 1, 3; both modes) | identical records for every fault |
| Qiskit vs Stim, noisy, p = 0.02, 10⁵ shots: decoder success and detection rates | 19 comparisons, all consistent (max \|z\| = 1.46) |
| **Fidelity check**: Aer density matrix with the correction applied as real gates, then ideal unencoding, vs Stim P_{s} with ideal readout | r = 1: F = 0.97877 vs 0.97900; r = 2: 0.96575 vs 0.96648; r = 3: 0.95021 vs 0.95103 (all \|z\| ≤ 1.08) |
| Exact-ML table vs brute-force enumeration of all 2⁹ error subsets (r = 1) | max difference 2×10⁻¹⁶ |
| Classical-limit check: the unencoded qubit's error rate scales as p¹ and the code's as p² at low p (theory: distance 3 needs two faults) | slopes 0.98–1.00 vs 1.96–2.02 (§5.5) |

## 5.3 Headline result: logical success after 1, 2 and 3 rounds (E1)

![E1 results](../figures/e1_success_vs_rounds.png)

*Figure 2. (a) Logical success probability against the number of extraction rounds, p = 0.01. (b) The same data as error rate on a log scale, with an unencoded qubit for comparison. 2×10⁶ shots per point; 95 % Wilson intervals (mostly smaller than the markers).*

<!-- TABLE: E1 -->

*Table 1. E1, p = 0.01, reset mode, |0_L⟩. The noiseless baseline was 10 000/10 000 for every decoder and round count.*

1. **Success falls with every extra round, for every decoder.** This is a memory experiment, so each round also means more time and more noisy operations. It does not by itself mean that extraction "hurts" (§5.7).
2. **The code helps a lot.** The best decoder's error rate is 9.6× lower than the unencoded qubit's after 1 round and 7.6× lower after 3.
3. **History decoding helps from round 2 onward.** At r = 3, ML fails on 2750 shots that majority gets right, while majority fails on 11 270 shots that ML gets right (McNemar p < 10⁻³⁰⁰). At r = 1 the two are statistically indistinguishable (606 vs 650, p = 0.22).

## 5.4 An unexpected result: MWPM is worse than majority at 1 round

On the same shots, MWPM fails on 1454 shots that majority gets right, versus 913 the other way (p = 7×10⁻²⁹). We investigated. Every one of those shots has one of just two records: syndrome (0,1) with data 010, or its mirror image. Computing the exact probabilities under our noise model gives P(no logical flip) = 7.1×10⁻⁴ and P(flip) = 4.5×10⁻⁴. The ratio, 1.59, matches the sampled ratio 1444/890 = 1.62. MWPM chooses the **single most likely chain** of errors, which here implies a flip, and ignores the many other chains that lead to the no-flip outcome. The exact-ML decoder makes the better choice. So **using the history is not automatically better than ignoring it**: the decoder matters. From r = 2 onward MWPM is clearly better than majority, and ML is better still.

## 5.5 Why syndrome extraction itself introduces errors (E0, E2, E4)

**Every single fault, injected one at a time (E0).**

<!-- TABLE: E0 -->

*Table 2. Number of single-fault sites that each decoder decodes wrongly. "raw" reads one data qubit with no correction.*

MWPM and ML survive every single fault, which agrees with Stim's independently computed circuit distance of 3. **`last_round` fails on 8 single faults in every configuration**, and all eight are two-qubit faults on d1 during the *last* round's CNOTs. For example, an X lands on d1 *between* its two CNOTs. a1 has already copied the old value of d1, and a0 then copies the new one. The syndrome reads (1,0), which means "d0 flipped". The decoder flips d0, and the data now holds two errors, so the majority vote gives the wrong answer. **The extraction circuit has turned one correctable fault into a syndrome that points at the wrong qubit.** A decoder that compares rounds, or checks against the final data, is not fooled.

![E2 noise sweep](../figures/e2_noise_sweep.png)

*Figure 3. Logical error rate against the physical error parameter p (E2).*

The noise sweep shows the same effect statistically. At low p, the log-log slope of P_{L} against p is 1.0 for an unencoded qubit and about 2.0 for majority, MWPM and ML (two faults are needed). For `last_round` it is 1.2–1.4: its single-fault failures add a term that grows linearly with p.

![E4 ablation](../figures/e4_ablation.png)

*Figure 4. MWPM logical error rate with p = 0.01 applied only to the listed noise source (E4).*

- **CNOT noise and idle noise** cause failures that grow with the number of rounds (CNOT only: 1.44×10⁻⁴ → 5.61×10⁻⁴ → 1.01×10⁻³; idle only: 2.09×10⁻⁴ → 5.87×10⁻⁴ → 9.20×10⁻⁴). Each round adds data-touching CNOTs and idle time.
- **Measurement-only and reset-only noise stay flat** at about 3×10⁻⁴ for r = 1, 2, 3. That is about 3p², two of the three *final data readouts* or *initial data resets* being wrong. **Ancilla measurement and reset errors in the middle rounds are absorbed by history decoding.**
- The single-source error rates add up to only about 9.6×10⁻⁴ at r = 1, against 4.32×10⁻³ with every source on. **Most failures come from combinations of different kinds of fault.**
- With an ideal final readout, the error rate falls to 2.48×10⁻³ (r = 1) and 8.51×10⁻³ (r = 3). This is the case where P_{s} equals the logical-state fidelity (§5.1): **F = 0.99752, 0.99447 and 0.99149 after 1, 2 and 3 rounds** (MWPM).

## 5.6 Ancilla handling: reset vs no reset (E3, E3b)

![E3 reset vs no reset](../figures/e3_reset_vs_noreset.png)

*Figure 5. Measure-and-reset vs measure-without-reset (E3).*

Without reset, MWPM's error rate is 4.32×10⁻³, 8.04×10⁻³ and 1.15×10⁻² for r = 1, 2, 3, against 4.23×10⁻³, 7.29×10⁻³ and 1.05×10⁻² with reset. That is worse at r = 2 and 3 (z ≈ 8.6 at r = 2) and indistinguishable at r = 1, even though no-reset avoids reset errors. **Our first hypothesis was wrong.** We expected an ancilla error to persist into the next round without a reset. But with any *single* noise source on, both modes give identical failure counts (E3b). The penalty appears only when measurement errors **combine** with gate or idle faults. Enumerating all fault pairs at r = 2 shows more failing pairs involving a measurement fault without reset (184 vs 138, unweighted). This fits the structure: without reset, each measurement result enters two syndrome bits, so one misread distorts two consecutive syndromes.

## 5.7 Is extraction worth it at all? (E7)

All the comparisons above still *run* the noisy extraction. E7 compares that with not running it at all: the three data qubits sit idle for the same duration and are then read out by majority vote.

<!-- TABLE: E7 -->

*Table 3. Extraction with exact-ML decoding vs no extraction (E7), with 95 % intervals.*

![E7 extraction vs none](../figures/e7_extraction_vs_none.png)

*Figure 6. Extraction vs no extraction for longer memories. The shaded region is the 1–3 rounds of the problem statement.*

The answer to the research question **depends on how noisy the extraction operations are compared with simply waiting**. Under uniform noise, extraction with history decoding wins at every r, and the gap widens (MWPM 6.1×10⁻² vs 0.198 at r = 20). Under idle-light noise, **extraction loses at every r we tested, up to 20**: the CNOTs put errors onto the data faster than idling does, and the code's final majority vote already catches a single idle error. We saw no crossover up to r = 20 and do not extrapolate beyond it.

## 5.8 Symmetry check (E5, E5b)

|1_L⟩ is slightly worse than |0_L⟩: ML error rate 5.48×10⁻³ vs 3.96×10⁻³ at r = 1. Making the three preparation X gates noiseless (E5b) brings |1_L⟩ back in line with |0_L⟩ (ML failures 8041, 13 900, 19 524 vs 7924, 13 598, 19 519). The asymmetry comes from preparation, not from extraction or decoding.

## 5.9 Error analysis

- **Shot (sampling) variation.** Every point uses 10⁶–10⁷ shots and has at least 399 logical failures (the smallest count, at p = 0.001), so the 95 % intervals are small. They are shown as error bars and listed in the generated tables. Decoders are compared on the same shots, which removes most shot noise from those comparisons.
- **Noise and decoherence.** Decoherence is represented only as depolarising noise per idle step. Energy relaxation (T1), dephasing (T2), leakage and crosstalk are not modelled separately.
- **Simulator vs hardware.** Two independent simulators agree within statistics (§5.2). Real hardware would add non-Pauli and correlated noise, and its measurement takes much longer than a gate, which would increase idle errors during extraction.
- **Model knowledge.** The MWPM and ML decoders are given the exact noise probabilities. On hardware these must be estimated, so the decoder results here are optimistic.

## 5.10 Interpretation: why syndrome extraction can introduce errors

1. **Checking touches the data.** Every round puts each data qubit through one or two CNOTs. A two-qubit fault can flip the data qubit directly. CNOT and idle noise are the only sources whose failure rate grows with the number of rounds (E4).
2. **Faults in the middle of extraction create misleading syndromes.** Acting on one such syndrome turns one error into two (E0; the p¹ term in E2).
3. **Measurements lie.** A wrong ancilla readout looks like a data error if only one round is used. History decoding absorbs these, but they still matter in combination with other faults (E4).
4. **Ancilla handling has costs either way.** Reset can fail. Skipping reset makes each measurement error affect two syndromes (E3, E3b).
5. **More rounds means more time**, so idle noise builds up.
6. **The decoder can waste the information** (MWPM at r = 1, §5.4).
7. **If the extraction gates are noisy enough compared with idling, running extraction can do worse than not running it at all** (E7).

**Was the objective met?** Yes. We compared logical success (and, under stated assumptions, fidelity) after 1, 2 and 3 rounds with consistent conditions and quantified uncertainty, and we explained extraction-induced errors with direct evidence. The combined approach of history decoding plus fault-aware analysis did what it was meant to. History decoding keeps ancilla measurement and reset errors from growing with r and avoids misleading-syndrome failures. The fault analysis shows where the remaining errors come from and that the benefit depends on the gate-to-idle noise ratio. We do **not** claim this combination is new or better than established methods. It is the standard approach [3, 4], evaluated carefully.

## 5.11 Limitations

- **Bit flips only.** The repetition code does not protect against phase errors, so only Z-basis states were tested. A logical |+⟩ would not be protected.
- **Idealised noise.** Uniform stochastic Pauli noise; no coherent errors, leakage, crosstalk or T1-type asymmetry; a measurement is assumed to take one layer. E7 shows that conclusions depend on these ratios.
- **Decoders know the exact noise model**, which flatters them.
- **Destructive final readout.** Success probability equals fidelity only with an ideal final readout (verified for that case).
- **Exact ML does not scale.** It is a reference here, not a practical decoder.
- **Simulation only**; no hardware runs. **The surface-code extension was not done.**

## 5.12 Current challenges and industry applications

**Challenges.** Error correction multiplies the qubit count: even this smallest code needs 5 physical qubits for one partly protected logical qubit, and codes that protect against all errors need many more [4]. Physical error rates must sit well below the level where extraction starts to do more harm than good, a level we saw move with the gate-to-idle noise ratio. Decoding must keep pace with the hardware's extraction cycle, so fast and accurate classical decoders are an active engineering problem [9]. Experiments are now running many extraction rounds and showing that larger codes can suppress errors [6], but large-scale fault tolerance has not yet been demonstrated.

**Applications.** Long quantum algorithms, such as quantum simulation of molecules and materials, or factoring [1], are expected to need error-corrected logical qubits. Repeated syndrome extraction is the basic cycle that every such machine must run continuously, which is why understanding its own error budget matters to anyone building or buying quantum computing capability.

# Chapter 6. Conclusion

We implemented and validated repeated syndrome extraction for a distance-3 repetition code, with mid-circuit measurement and ancilla reset, under circuit-level noise. At p = 0.01 the best logical success probability was 0.99597, 0.99322 and 0.99023 after 1, 2 and 3 rounds, with a 7–10× lower error rate than an unencoded qubit. With an ideal final readout, where success probability equals fidelity, the logical fidelity was 0.99752, 0.99447 and 0.99149. Using the syndrome history improved on simpler decoders from the second round onward, provided the decoder makes good use of it. We showed concretely why extraction introduces errors: data-touching CNOTs, mid-extraction faults that create misleading syndromes, measurement and reset errors, and accumulated idle time. We also showed that whether extraction pays off depends on how noisy its operations are compared with leaving the qubits alone.

**Future work:** the distance-3 surface code, which protects against both bit and phase errors; noise models from real device calibration data; running the circuit on IBM Quantum hardware with dynamic circuits; distance 5; and locating the extraction/no-extraction crossover for intermediate noise ratios.

# References

[1] M. A. Nielsen and I. L. Chuang, *Quantum Computation and Quantum Information*, 10th anniversary ed. Cambridge, U.K.: Cambridge Univ. Press, 2010, doi: 10.1017/CBO9780511976667.

[2] P. W. Shor, "Scheme for reducing decoherence in quantum computer memory," *Phys. Rev. A*, vol. 52, no. 4, pp. R2493–R2496, 1995, doi: 10.1103/PhysRevA.52.R2493.

[3] E. Dennis, A. Kitaev, A. Landahl, and J. Preskill, "Topological quantum memory," *J. Math. Phys.*, vol. 43, no. 9, pp. 4452–4505, 2002, doi: 10.1063/1.1499754.

[4] A. G. Fowler, M. Mariantoni, J. M. Martinis, and A. N. Cleland, "Surface codes: Towards practical large-scale quantum computation," *Phys. Rev. A*, vol. 86, 032324, 2012, doi: 10.1103/PhysRevA.86.032324.

[5] J. Kelly *et al.*, "State preservation by repetitive error detection in a superconducting quantum circuit," *Nature*, vol. 519, pp. 66–69, 2015, doi: 10.1038/nature14270.

[6] Google Quantum AI, "Suppressing quantum errors by scaling a surface code logical qubit," *Nature*, vol. 614, pp. 676–681, 2023, doi: 10.1038/s41586-022-05434-1.

[7] R. Chao and B. W. Reichardt, "Quantum error correction with only two extra qubits," *Phys. Rev. Lett.*, vol. 121, 050502, 2018, doi: 10.1103/PhysRevLett.121.050502.

[8] C. Gidney, "Stim: a fast stabilizer circuit simulator," *Quantum*, vol. 5, p. 497, 2021, doi: 10.22331/q-2021-07-06-497.

[9] O. Higgott, "PyMatching: A Python package for decoding quantum codes with minimum-weight perfect matching," *ACM Trans. Quantum Comput.*, vol. 3, no. 3, pp. 1–16, 2022, doi: 10.1145/3505637.

[10] A. Javadi-Abhari *et al.*, "Quantum computing with Qiskit," arXiv:2405.08810, 2024.

# Certification: IBM Quantum Business Foundations

![IBM Quantum Business Foundations certificate, Raghav Ganapathy R V](../figures/certificate_raghav.png)

*Figure 7. IBM Quantum Business Foundations certificate of Raghav Ganapathy R V (URK24CS1280), issued by IBM on Jul 16, 2026.*

![IBM Quantum Business Foundations certificate, Roshan Immanuel E](../figures/certificate_roshan.png)

*Figure 8. IBM Quantum Business Foundations certificate of Roshan Immanuel E (URK24CS1268), issued by IBM on Jul 16, 2026.*

| Team member | Credential | Issued | Verification |
|---|---|---|---|
| Roshan Immanuel E (URK24CS1268) | IBM Quantum Business Foundations | Jul 16, 2026 | https://www.credly.com/badges/7b49c342-0615-4072-9b45-2e79d9b308d3 |
| Raghav Ganapathy R V (URK24CS1280) | IBM Quantum Business Foundations | Jul 16, 2026 | https://www.credly.com/badges/b8e02c42-170f-4826-815e-94b73f17af00 |

**What was learned and how it relates to the project.** The course introduces the fundamentals of quantum computing, IBM's quantum technology, the limits of classical computing, and how to judge which business problems quantum computing suits and why. This project made one of those judgements concrete. A quantum advantage depends on keeping errors under control, and error control has its own cost: extra qubits, repeated extraction rounds, and fast classical decoding. Our results show that this cost can even outweigh the benefit when the extraction hardware is noisy. That is the kind of practical limitation the course teaches us to weigh when assessing whether, and when, quantum computing is ready for a given business problem.

# Appendix A. Reproducing the results

```text
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q                 # 87 tests
.venv\Scripts\python scripts\run_all.py           # every experiment -> results/<ID>/
.venv\Scripts\python scripts\make_figures.py      # figures/*.png and results/tables.md
.venv\Scripts\python scripts\render_console.py    # program-output figures from results/run_logs
.venv\Scripts\python scripts\build_report.py      # this report (Word + PDF)
```

Each `results/<ID>/` folder holds `config.json` (parameters, seeds, package versions) and `summary.csv`. `results/E1/syndromes.npz` holds the raw measurement records (syndrome history) of the headline experiment. The complete result tables, including every experiment not shown here in full, are in `results/tables.md`.

# Appendix B. Additional figures and program output

![Detection-event rates](../figures/e1_detection_rates.png)

*Figure 9. Fraction of shots with a detection event at each comparison (E1, 3 rounds, p = 0.01). Round-1 comparisons check one noisy ancilla measurement against the known starting value, while rounds 2 and 3 compare two noisy measurements. This is consistent with the lower round-1 rate; we did not break the rates down further.*

The figures below show the console output of running the project (`pytest`, then `scripts/run_all.py`), drawn from the captured logs in `results/run_logs/`. The text is the programs' real output, unchanged. Long logs are shortened, and the omitted lines are marked in the image.

![Test run](../figures/console_tests.png)

*Figure 10. Running the automated test suite: all 87 tests pass.*

![Experiment run E0-E1](../figures/console_run_e0_e1.png)

*Figure 11. Running the experiments: E0 single-fault counts, the Qiskit cross-checks (QK) and the headline E1 results.*

![Experiment run E7](../figures/console_run_e7.png)

*Figure 12. Running the experiments: E7, extraction vs no extraction.*

![Three rounds with an injected error](../figures/circuit_r3_error.png)

*Figure 13. The simulated circuit for 3 rounds, with an X (bit flip) inserted on d1 after round 1. A noiseless Aer run of this circuit gives syndromes m0m1 = 00, m2m3 = 11, m4m5 = 11 and data 010: the error appears in round 2 and stays, as a persistent data error should (§2.5). Drawn and checked by `scripts/export_visualizer.py`.*

The same idea can be stepped through gate by gate in the browser with Quirk, a free online quantum circuit simulator. The links (1 to 3 rounds, with and without an injected error) are in `visualizer/quirk_links.md` in the repository. Quirk has no reset, so each round there uses a fresh pair of ancillas, which plays the same role. The data start in the superposition (|000⟩ + |111⟩)/√2 (H, then two CNOTs), so the screenshots also show that the syndrome check leaves the superposition intact. Quirk circuits are noiseless. In Quirk's readouts, "On" means the wire is |1⟩.

![Quirk: one round, error and correction](../figures/quirk_3.png)

*Figure 14. Quirk, one round: an X on data wire 2 (d1), one syndrome round, then the correction X on d1. The ancillas read On, On (syndrome 11). After the correction the data are back in (|000⟩ + |111⟩)/√2: each data wire is still 50 %, and the only remaining amplitudes are data 000 and 111.*

![Quirk: three rounds with an error before round 2](../figures/quirk_6.png)

*Figure 15. Quirk, three rounds with an X on d1 before round 2. Wires 4–5 are the round-1 ancillas (Off, Off = 00), wires 6–7 round 2 (On, On = 11) and wires 8–9 round 3 (On, On = 11): the same history as Figure 13. Screenshots taken by `scripts/quirk_screenshots.py`.*

# Appendix C. Source code

**Source code repository: https://github.com/roshanimmanuel792/Quantumn-26**

The repository holds the complete, runnable project: source code, tests, experiment configurations, raw results, figures, run logs and this report. Appendix A gives the commands to reproduce everything. The key code is shown in §4.4.

| File | Contents |
|---|---|
| `rse/circuits.py` | noisy memory circuit, detection events, baselines |
| `rse/decoders.py` | majority, last-round, MWPM and exact-ML decoders |
| `rse/faults.py` | single- and pair-fault injection (E0, E3b) |
| `rse/qiskit_check.py` | independent Qiskit rebuild and cross-checks |
| `rse/stats.py`, `rse/experiment.py` | Wilson intervals, McNemar test, sampling and result files |
| `scripts/run_all.py`, `scripts/make_figures.py` | all experiments; all figures and tables |
| `scripts/build_report.py`, `scripts/render_console.py` | this report; the program-output figures |
| `scripts/export_visualizer.py`, `scripts/quirk_screenshots.py`, `visualizer/` | Figure 13, Quirk links and screenshots (Figures 14–15), QASM files |
| `tests/` | 87 automated tests |
| `results/` | every experiment's configuration, summary and run logs |
