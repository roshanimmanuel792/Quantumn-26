# Problem Statement: Repeated Syndrome Extraction

## 1. Problem statement

Run **three rounds of quantum error-correction syndrome measurement** using ancilla reset or mid-circuit measurement and noisy quantum gates. Compare the logical fidelity after 1, 2, and 3 rounds, and explain why syndrome extraction itself can introduce errors.

## 2. What the problem is asking

Quantum computers are sensitive to noise. A quantum error-correction code stores information in a protected logical state and uses additional qubits, called **ancilla qubits**, to measure syndromes. A syndrome provides information that can help identify errors without directly measuring the logical information itself.

The task is to repeat this syndrome-measurement process for up to three rounds and investigate whether repeating it improves or reduces the reliability of the logical state.

## 3. Key terms

- **Data qubits:** Physical qubits that collectively encode the logical information.
- **Ancilla qubits:** Extra qubits used to extract syndrome information.
- **Syndrome:** Measurement information that helps reveal whether an error may have occurred.
- **Syndrome-extraction round:** One complete cycle of preparing/using ancillas, interacting with data qubits, and measuring syndrome information.
- **Mid-circuit measurement:** Measuring a qubit before the entire quantum circuit has finished.
- **Ancilla reset:** Returning an ancilla to a known state so it can be used again.
- **Noisy gates:** Quantum gates that have a nonzero probability of introducing errors.
- **Logical fidelity:** A measure of how closely the final logical state matches the intended target state.

## 4. Why repeated rounds matter

A single syndrome measurement may be wrong because measurements are noisy. Repeating the measurement gives a history of syndrome outcomes, which can help distinguish a genuine data error from a faulty measurement.

However, every additional round uses more gates, measurements, and possibly resets. Those operations can also fail. Therefore, more rounds do not automatically mean better fidelity.

## 5. Required experiment

1. Choose and document a quantum error-correction code.
2. Prepare a known logical input state.
3. Implement syndrome extraction with ancilla reset or mid-circuit measurement.
4. Add a documented noise model for gates and measurements; include reset noise if reset is used.
5. Run comparable experiments with 1, 2, and 3 syndrome-extraction rounds.
6. Apply a consistent decoding/correction procedure, or clearly state if the experiment evaluates uncorrected syndrome extraction.
7. Estimate and compare logical fidelity after each experiment.
8. Explain how gate, measurement, reset, and error-propagation faults may affect the results.

## 6. Expected outputs

- A description or diagram of the circuit and the chosen code.
- The noise probabilities and simulation settings.
- A table containing fidelity after 1, 2, and 3 rounds.
- A plot of logical fidelity versus number of rounds.
- An explanation of whether extra rounds helped, hurt, or had mixed effects.
- A discussion of limitations and statistical uncertainty.

## 7. Important scientific requirements

Do not assume fidelity must decrease or increase with every additional round. The result depends on the code, circuit, noise model, decoder, and metric used.

Keep the initial state, noise assumptions, decoding method, and fidelity definition consistent across the comparisons. State the number of simulation shots or trials. Distinguish logical-state fidelity from logical-bit success probability or logical error rate; they are not interchangeable.

## 8. Core research question

**When syndrome extraction is repeated in a noisy quantum circuit, does the additional error information improve protection of the logical state enough to outweigh the extra faults introduced by the extraction process?**
