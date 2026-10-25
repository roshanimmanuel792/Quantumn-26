# Proposed Solution: Repeated Syndrome Extraction

## 1. Goal

Build a controlled simulation that compares logical-state fidelity after 1, 2, and 3 rounds of syndrome extraction. The solution combines two complementary ideas:

1. **Syndrome-history decoding:** Interpret changes across multiple rounds instead of treating each measurement as an isolated result.
2. **Fault-aware ancilla handling and circuit design:** Reduce the chance that faults in ancilla preparation, gates, measurement, or reset damage the data qubits.

Together, these ideas address both sides of the problem: extracting useful information from noisy measurements and reducing the errors caused by the extraction circuit itself.

## 2. The two approaches

### Approach A — Decode the syndrome history

A syndrome measurement can be wrong. Looking at a single round may not reveal whether an unusual result came from a data-qubit error or a faulty measurement.

Instead, record syndrome results across rounds and calculate **detection events**: changes between successive syndrome measurements. A decoder then uses the pattern and the assumed noise model to estimate the most likely error explanation.

For a small demonstration, use a simple rule-based decoder or a suitable decoder for the chosen code. For a surface-code-style experiment, a minimum-weight perfect-matching (MWPM) decoder is one established option. Use a decoder compatible with the selected circuit and noise model.

**Why it helps:** It uses the time history of measurements to reduce the effect of isolated measurement faults.

**Limitation:** A decoder can choose the wrong explanation, especially when faults are correlated or the noise model is inaccurate.

### Approach B — Make extraction ancilla-aware and fault-aware

Design the extraction circuit so that the ancilla lifecycle and gate ordering are explicit. Prepare ancillas, use them to extract syndrome information, measure them mid-circuit, and reset or replace them before reuse.

Include realistic noise for the operations used. If the chosen simulator and code support it, investigate leakage or flagged faults as an extension. A flag ancilla can help indicate when a circuit fault may have propagated in a dangerous way, but a correct flag-based circuit must be designed for the chosen code; it should not be added as an arbitrary extra measurement.

**Why it helps:** It makes the source of extraction-related faults visible and can limit or identify dangerous fault propagation.

**Limitation:** Reset, measurement, and extra flag operations also cost time and can introduce noise. The circuit must be evaluated rather than assumed to be better.

## 3. Combined workflow

1. **Choose the code.** Start with a small repetition code for a beginner-friendly demonstration, or use a small surface-code circuit if the assignment expects protection against both bit-flip and phase-flip errors.
2. **Define the logical input.** Use the same known logical state for each experiment.
3. **Build one extraction round.** Specify ancilla preparation, data–ancilla gates, measurement, and reset or reuse.
4. **Add a noise model.** Include gate and measurement noise. Include reset noise when reset is used. Record all probabilities.
5. **Create 1-, 2-, and 3-round variants.** Keep the code, input state, noise settings, decoder, and evaluation method consistent.
6. **Record syndrome history.** Save every round's measurement results, not just the final round.
7. **Decode consistently.** Use syndrome changes and a decoder appropriate to the selected code. Clearly state whether corrections are applied physically, tracked in software, or evaluated in post-processing.
8. **Evaluate logical fidelity.** Use a metric suitable for the circuit and simulator. If using shots, repeat enough trials to estimate uncertainty.
9. **Compare results.** Plot fidelity against the number of rounds and explain the observed trend.
10. **Run a useful control.** Compare the noisy experiment with an ideal/noiseless baseline. Optionally compare history-based decoding with a simple final-round-only strategy.

## 4. Suggested results table

Fill this table with measured results; do not invent values.

| Experiment | Number of rounds | Logical fidelity | Uncertainty / confidence interval |
|---|---:|---:|---|
| A | 1 | To be measured | To be estimated |
| B | 2 | To be measured | To be estimated |
| C | 3 | To be measured | To be estimated |

Also record the code, physical-qubit count, noise probabilities, number of shots, decoder, and fidelity definition.

## 5. How to interpret the results

- **Fidelity improves with more rounds:** The additional syndrome information and decoding benefit outweighed the extra circuit noise under the tested conditions.
- **Fidelity decreases with more rounds:** Added gates, measurements, resets, or fault propagation may have outweighed the benefit of extra information.
- **Fidelity changes non-monotonically:** The trade-off varies with round count; sampling variation and decoder behavior may also contribute.
- **Little measurable change:** The chosen noise rates, code, circuit, or sample size may not reveal a clear difference.

These are interpretations, not guaranteed outcomes.

## 6. Why this combined solution is useful

The first approach improves how the program interprets noisy syndrome data. The second approach examines how the circuit creates and manages those data. They are complementary: better decoding cannot fully compensate for a badly designed extraction circuit, and a careful circuit still benefits from interpreting multiple noisy measurements intelligently.

The combination is suitable for a project because it supports both quantitative evaluation (fidelity after 1, 2, and 3 rounds) and a meaningful technical explanation of extraction-induced errors.

## 7. Scope and limitations

- This is a proposed experiment, not a claim that a new error-correction method has been proven superior.
- A three-qubit repetition code is an accessible starting point but does not correct arbitrary quantum errors by itself.
- A full surface-code experiment is more realistic but substantially more complex.
- Use a decoder that matches the chosen code and circuit.
- Report statistical uncertainty and avoid claiming improvement based on tiny differences without sufficient trials.
- State clearly whether the reported metric is logical-state fidelity, logical measurement success, or logical error rate.

## 8. Final proposed solution in one sentence

**Combine syndrome-history decoding with fault-aware ancilla reset/reuse and extraction-circuit design, then experimentally compare logical fidelity after one, two, and three noisy syndrome-extraction rounds to determine when the extra information is worth the extra noise.**
