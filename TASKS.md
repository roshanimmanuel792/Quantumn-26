# Tasks

Legend: `[ ]` todo · `[x]` done · `[!]` blocked or failed (see note)

## Planning
- [x] Read `docs/01–03` and the assignment PDF and report template
- [x] Write `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `TASKS.md`
- [x] Team review: approved with changes (precise fidelity assumptions, single-fault property measured not assumed, smaller Qiskit scope)

## Stage 0: Environment
- [x] `requirements.txt` (pinned), `.venv`, imports succeed. Added `pylatexenc` for the Qiskit circuit drawer.

## Stage 1: Circuits
- [x] `Noise` + `build_memory_circuit` (reset / no_reset, logical 0/1, ideal-final-readout flag)
- [x] `build_physical_baseline`
- [x] Tests pass. Note: a first version of the injected-error test failed because Stim's m2d converter was built from the *injected* circuit, so its reference already contained the error. The test was fixed; decoders always convert with the clean model circuit.

## Stage 2: Decoders
- [x] raw, majority, last_round, mwpm_history
- [x] **Added `ml_history`** (exact maximum likelihood over the detector error model) after E1 showed MWPM losing to majority at r = 1. The investigation is in the note under Stage 6.
- [x] Tests, including the ML table against brute-force enumeration

## Stage 3: Statistics
- [x] Wilson interval + exact McNemar paired comparison, with tests

## Stage 4: E0 single-fault enumeration
- [x] Enumerator + harness tests
- [x] Run. **Result:** majority, mwpm_history and ml_history: 0 failures over every single-fault site (r = 1–3, both modes). `last_round`: 8 failures per configuration, all two-qubit faults on q1 during the last round's CNOTs, which create a syndrome that points at the wrong qubit. `raw`: fails whenever q0 is hit (expected). Stim's graphlike distance is 3 in every configuration, which is consistent.

## Stage 5: Qiskit checks
- [x] Circuit diagram (`figures/circuit_r1.png`)
- [x] Noiseless records identical (r = 1–3, both modes, logical 0/1)
- [x] **Every** injected single fault gives identical Stim and Qiskit records (r = 1, 3; both modes)
- [x] Noisy comparison (p = 0.02, 10⁵ shots): 19 comparisons (decoder success + per-detector rates), max |z| = 1.46
- [x] Fidelity-assumption check: density-matrix F with physical correction agrees with Stim P_s (ideal final readout) for r = 1, 2, 3 (|z| ≤ 1.08)

## Stage 6: Experiments
- [x] E1 headline. **Investigated:** at r = 1, MWPM is significantly worse than majority (McNemar p ≈ 7e-29). Cause: one syndrome pattern (a = 01, data = 010) and its mirror image. The exact probabilities are P(no flip) = 7.1e-4 vs P(flip) = 4.5e-4, but MWPM picks the single most likely error chain and ignores the other chains that lead to the same result (plus the approximation from splitting multi-detector errors into edges). ML matches majority at r = 1 and beats both from r = 2 on.
- [x] E2 sweep. Low-p slope of log P_L against log p: unencoded ≈ 1.0, majority/MWPM/ML ≈ 2.0, last_round 1.2–1.4 (its single-fault failures from E0 show up as a linear term).
- [x] E3 reset vs no-reset: no_reset is worse at r = 2, 3 (significant) and indistinguishable at r = 1.
- [x] E3b follow-up. My first hypothesis (ancilla X errors persisting without reset) was **refuted**: with each noise source alone, both modes give identical failure counts. The penalty appears only when measurement errors combine with gate or idle faults. The pair enumeration at r = 2 shows more failing pairs involving a measurement fault (138 → 184), consistent with each result entering two syndrome bits when there is no reset.
- [x] E4 ablation: gate and idle failures grow with r; measurement-only and reset-only stay flat at ≈ 3e-4 (≈ 3p²: two of the three *final data readouts* or *initial data resets* wrong). Most failures in the all-sources run come from combinations of different sources (the single-source rates add up to well below the total).
- [x] E5: |1_L⟩ is slightly worse. E5b confirms the cause: with noiseless preparation X gates, |1_L⟩ matches |0_L⟩.
- [x] E7 extraction vs no extraction. Uniform noise: extraction (ML) is better at every r, and the gap grows. Idle-light noise: **no extraction is better at every r up to 20** (no crossover observed).
- [ ] E6 surface code (optional). **Not done**; listed as future work.

## Stage 7: Figures and tables
- [x] `scripts/make_figures.py` → `figures/*.png`, `results/tables.md`. Palette validated (dataviz validator); figures checked visually and label collisions fixed.

## Stage 8: Report
- [x] References checked: 9 DOIs resolved via the Crossref API; arXiv:2405.08810 confirmed on arXiv. arXiv:2303.15933 could not be fetched (connection error), so it is **not cited** unless confirmed later.
- [x] `report/report.md` drafted from verified results (every number traced to `results/`; awaiting team review)
- [x] Report restructured into the template's chapter order; `scripts/build_report.py` builds `report/Team24_QC_Report.docx` (template-based; the original `QC Report.docx` is untouched) and `report/Team24_QC_Report.pdf` (39 pages, via Word). CONTENTS page numbers come from the rendered PDF (two passes). docx passes the schema validator; every page was inspected visually.
- [x] Certificates: both team members' IBM Quantum Business Foundations certificates included, with Credly verification links.
- [x] Appendix C trimmed from the full source (~15 pages) to `rse/circuits.py` plus a file table, because the full listing dominated the report; the complete code ships with the project files. Report is 27 pages.
- [x] Final consistency pass: report tables generated from `results/`; prose numbers checked against `results/tables.md`.

## Stage 9: Repository and program output
- [x] Full rerun with output captured to `results/run_logs/` (pytest: 87 passed; all experiments; figures). The regenerated `results/tables.md` is byte-identical to the one the report was built from.
- [x] `scripts/render_console.py` turns the logs into images (report Appendix B, Figures 10–12); omitted lines are marked in the image.
- [x] Report: Appendix C is now the repository link plus a file table; §4.4 points to the repository.
- [x] Pushed to https://github.com/roshanimmanuel792/Quantumn-26 (private).

## Stage 10: Visualization
- [x] `scripts/export_visualizer.py`: Quirk links (1–3 rounds, with and without an injected X on d1; fresh ancillas per round stand in for reset) and OpenQASM files for IBM Quantum Composer. Quirk syndromes checked by replaying the same columns in Qiskit.
- [x] Figure 13 (Appendix B): the 3-round project circuit with X on d1 after round 1; a noiseless Aer run gives syndromes 00, 11, 11 and data 010 (asserted in the script). Report still 27 pages.
- [x] `scripts/quirk_screenshots.py` (Playwright, headless Chromium) opened all 6 Quirk links with no page errors; the readouts match the expected syndromes. Figures 14–15 added; report is 28 pages.
- [x] `visualizer/syndrome_lab.html`: standalone interactive page (fault placement, playback, syndrome history, majority / last-round / fewest-faults history decoders, charts of E1, E4, E7 from `results/tables.md`). Node check: every single fault is fixed by its history decoder; last-round fails only on X on d1 between its CNOTs in the last round (as in E0); the two-fault scenario fails all three.
- [ ] IBM Quantum Composer path not demonstrated (needs an IBM login); Quirk is the demo tool.
