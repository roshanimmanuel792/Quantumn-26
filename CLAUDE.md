# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

University assignment (23CS2037 Quantum Computing, IA-3, Team 24: Raghav Ganapathy R V URK24CS1280, Roshan Immanuel E URK24CS1268). Problem #24: run 1–3 rounds of noisy syndrome extraction (mid-circuit measurement + ancilla reset), compare logical fidelity, and explain why extraction itself introduces errors. Inputs: `Team 24.pdf` (problem + 40-mark rubric), `QC Report.docx` (course template, **never modified**; the build reads it), `certificate.pdf` (Roshan's IBM Quantum Business Foundations certificate), `docs/` (problem, proposed solution, simple explanation).

## Commands (Windows, `.venv`, Python 3.12)

```
.venv\Scripts\python -m pytest -q                                  # 87 tests
.venv\Scripts\python -m pytest -q tests/test_decoders.py::test_mcnemar   # single test
.venv\Scripts\python scripts\run_all.py [E0 QK E1 E2 E3 E3b E4 E5 E5b E7]  # -> results/<ID>/
.venv\Scripts\python scripts\make_figures.py                       # figures/*.png, results/tables.md
.venv\Scripts\python scripts\build_report.py                       # report/Team24_QC_Report.docx + .pdf
```

`build_report.py` needs Microsoft Word: it calls `scripts/docx_to_pdf.ps1` (Word COM). Do not refresh all fields there; the template's logos are INCLUDEPICTURE fields pointing at a URL and Word hangs trying to fetch them.

## Architecture

- `rse/circuits.py`: Stim circuits. Qubits 0–2 data, 3–4 ancillas; measurement k = round t ancilla j at 2t+j, final data at 2r..2r+2. `Noise` holds p_gate/p_idle/p_meas/p_reset (definitions in ARCHITECTURE.md §4). `syndrome_meas()` encodes the reset vs no_reset syndrome definition and is shared by circuits and decoders.
- `rse/decoders.py`: all decoders take raw measurement records, so they compare on the same shots. `MwpmHistory`/`MlHistory` must be built from the *noisy model circuit* and convert records with its m2d converter (whose reference is the noiseless sample of that circuit). Converting with an injected-fault circuit hides the fault. Exact ML is limited to r ≤ 8.
- `rse/faults.py`: deterministic single- and pair-fault injection, built by walking the flattened noisy circuit (no REPEAT blocks).
- `rse/qiskit_check.py`: independent hand-built Qiskit twin. Noise uses explicit Pauli lists because Aer's `depolarizing_error(λ)` is a different parameter from Stim's `DEPOLARIZE(p)`.
- `scripts/run_all.py`: one function per experiment. Each writes `results/<ID>/config.json` + `summary.csv` via `rse/experiment.py`.
- Report pipeline: `report/report.md` is the single source of prose; `scripts/build_report.py` renders it (headings, lists, tables, images, `<!-- TABLE: E1|E0|E7 -->` generated from CSVs, `<!-- SOURCE: path -->` code listings) into the template, then runs two passes to fill CONTENTS page numbers.

## Rules this project follows

- Never type numbers into the report by hand; they come from `results/` (tables are generated; prose numbers were checked against `results/tables.md`).
- Main results are "logical success probability"; call them "fidelity" only under the assumptions in ARCHITECTURE.md §6 (verified only for the ideal-final-readout case).
- Findings, failures and investigations are logged in `TASKS.md`.
