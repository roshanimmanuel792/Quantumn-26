# Repeated Syndrome Extraction in Noisy Quantum Circuits
encoding and decoding of 3 bit

Repository: https://github.com/roshanimmanuel792/Quantumn-26

23CS2037 Quantum Computing, IA-3, Team 24. Distance-3 bit-flip repetition code with 1–3 rounds of noisy syndrome extraction (mid-circuit measurement + ancilla reset), decoded several ways, simulated in Stim and cross-checked in Qiskit Aer.

Design: `ARCHITECTURE.md` · Plan: `IMPLEMENTATION_PLAN.md` · Progress and findings: `TASKS.md` · Report: `report/`

**Report:** [`report/Team24_QC_Report.pdf`](report/Team24_QC_Report.pdf) (Word version: `report/Team24_QC_Report.docx`; source text: `report/report.md`)

## Rubric coverage (40 marks)

| # | Criterion | Marks | Where it is covered |
|---|---|---:|---|
| 1 | Quantum Concepts & Principles | 5 | Report Ch. 1: problem, objectives, superposition / entanglement / measurement / qubits vs bits, related work |
| 2 | Quantum Circuit / Gate Design | 5 | Ch. 2: gates and why, labelled circuit diagram, step-by-step state evolution, detection events; `rse/circuits.py` |
| 3 | Quantum–Classical Algorithm Analysis | 5 | Ch. 3: QEC as a quantum–classical loop, classical repetition code, comparison table, where advantage does / doesn't apply |
| 4 | Implementation & Simulation | 5 | Ch. 4: tools and platform evaluation, noise model, code, simulation setup; `rse/`, `scripts/`, 87 tests |
| 5 | Results, Validation & Interpretation | 10 | Ch. 5: validation table (Stim vs Qiskit, fidelity check), E0–E7 results with 95 % intervals, error analysis, interpretation, limitations, challenges; `results/` |
| 6 | Technology Evaluation & Report Submission | 5 | §4.2 platform evaluation, §5.11–5.12 limitations and prospects; report in the course template (`report/`) |
| 7 | Certification (IBM Quantum Business Foundations) | 5 | Certification section: both team members' certificates with Credly verification links |

Program output from an actual run is captured in `results/run_logs/` and shown in the report (Appendix B, Figures 10–12).

## Setup (Windows, Python 3.12)

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Run

```
.venv\Scripts\python -m pytest -q                      # all tests
.venv\Scripts\python scripts\run_all.py                # every experiment -> results/<ID>/
.venv\Scripts\python scripts\run_all.py E1 E7          # selected experiments
.venv\Scripts\python scripts\make_figures.py           # figures/*.png and results/tables.md
.venv\Scripts\python scripts\render_console.py         # run-log images figures/console_*.png
.venv\Scripts\python scripts\build_report.py           # report/Team24_QC_Report.docx + .pdf (needs MS Word)
.venv\Scripts\python scripts\export_visualizer.py      # visualizer/: QASM for IBM Quantum Composer, Quirk links
python scripts\quirk_screenshots.py                    # figures/quirk_*.png (needs Playwright + Chromium, internet)
```

**Interactive demo:** open `visualizer/syndrome_lab.html` in any browser (no install, no login). Place faults on the 3-round circuit, play it, and compare the decoders; the page also charts the project's results from `results/tables.md`.

To see the circuit run gate by gate, open a link in `visualizer/quirk_links.md` (Quirk, in the browser, no login; 1–3 rounds). The `visualizer/*.qasm` files are the exact project circuits for IBM Quantum Composer (needs an IBM login).

Single test: `.venv\Scripts\python -m pytest -q tests/test_decoders.py::test_mcnemar`

Each `results/<ID>/` holds `config.json` (parameters, seeds, package versions) and `summary.csv`. `results/E1/syndromes.npz` holds the raw bit-packed measurement records. Seeds are fixed. Stim's documentation says a seed reproduces the exact samples only for the same series of calls, the same Stim version, and a machine with the same SIMD width. Re-running these scripts unchanged on the same machine reproduces the numbers; elsewhere, expect statistically equivalent rather than bit-identical numbers.

## Layout

`rse/circuits.py` circuits and noise · `rse/decoders.py` decoders · `rse/faults.py` single and paired fault injection · `rse/qiskit_check.py` the independent Qiskit build · `rse/stats.py` Wilson intervals, McNemar test · `rse/experiment.py` sampling and result files
