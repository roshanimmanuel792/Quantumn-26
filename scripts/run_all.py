"""Run experiments. Usage: python scripts/run_all.py [E0 E1 ...]   (no args = all)"""
import csv
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from rse.circuits import MODES, Noise, build_memory_circuit
from rse.decoders import MwpmHistory, decode_all
from rse.experiment import noise_dict, run_encoded_idle, run_memory, run_physical, summarise, write
from rse.faults import enumerate_fault_pairs, enumerate_single_faults, graphlike_distance
from rse.qiskit_check import aer_noise, physical_correction_fidelity, qiskit_memory_circuit, sample
from rse.stats import mcnemar, wilson

ROUNDS = (1, 2, 3)


def e0():
    rows, summary = [], []
    for mode in MODES:
        for r in ROUNDS:
            faults = enumerate_single_faults(r, mode)
            rows += faults
            fails = Counter(name for f in faults for name in DECODERS
                            if not f[f"{name}_ok"])
            summary.append({"mode": mode, "rounds": r, "fault_sites": len(faults),
                            "graphlike_distance": graphlike_distance(r, mode),
                            **{f"{n}_failures": fails[n] for n in DECODERS}})
    out = write("E0", {"experiment": "E0 single-fault enumeration", "rounds": ROUNDS, "modes": MODES,
                       "logical": 0}, summary)
    write("E0/all_faults", {"experiment": "E0 per-fault outcomes"}, rows)
    return out


def qk():
    """Stage 5 steps 4-5: small noisy Stim-vs-Aer comparison, and the fidelity-assumption check."""
    p, shots, seed = 0.02, 100_000, 7
    rows = []
    for r in (1, 3):
        qk_meas = sample(qiskit_memory_circuit(r, "reset", 0), shots, aer_noise(p), seed=seed)
        st_circ = build_memory_circuit(r, Noise.uniform(p))
        st_meas = st_circ.compile_sampler(seed=seed).sample(shots)
        mwpm = MwpmHistory(st_circ)
        m2d = st_circ.compile_m2d_converter()
        for sim, meas in (("stim", st_meas), ("qiskit_aer", qk_meas)):
            for name, out in decode_all(meas, r, "reset", mwpm).items():
                if name in ("majority", "mwpm_history"):
                    rows.append({"check": "noisy_agreement", "simulator": sim, "rounds": r, "decoder": name,
                                 **summarise(out == 0)})
            dets, _ = m2d.convert(measurements=meas, separate_observables=True)
            for d, rate in enumerate(dets.mean(axis=0)):
                k = int(dets[:, d].sum())
                lo, hi = wilson(k, shots)
                rows.append({"check": "detector_rate", "simulator": sim, "rounds": r, "decoder": f"D{d}",
                             "shots": shots, "successes": k, "failures": shots - k, "P_s": rate,
                             "P_s_lo95": lo, "P_s_hi95": hi, "P_L": "", "weak_stats": ""})
    fid_shots = 20_000
    for r in (1, 2, 3):
        F = physical_correction_fidelity(r, p, fid_shots, seed)
        se = F.std(ddof=1) / np.sqrt(fid_shots)
        rows.append({"check": "fidelity_physical_correction", "simulator": "qiskit_aer_density_matrix",
                     "rounds": r, "decoder": "last_round(physical)", "shots": fid_shots, "successes": "",
                     "failures": "", "P_s": F.mean(), "P_s_lo95": F.mean() - 1.96 * se,
                     "P_s_hi95": F.mean() + 1.96 * se, "P_L": 1 - F.mean(), "weak_stats": ""})
        oks, _ = run_memory(r, Noise.uniform(p, ideal_final_readout=True), "reset", 0, 1_000_000, seed,
                            decoders=["last_round"])
        rows.append({"check": "fidelity_physical_correction", "simulator": "stim_ideal_final_readout",
                     "rounds": r, "decoder": "last_round(post-processed)", **summarise(oks["last_round"])})
    fig = Path(__file__).resolve().parent.parent / "figures"
    fig.mkdir(exist_ok=True)
    qiskit_memory_circuit(1, "reset", 0).draw("mpl", fold=-1).savefig(fig / "circuit_r1.png", dpi=200,
                                                                         bbox_inches="tight")
    return write("QK", {"experiment": "Qiskit cross-checks", "p": p, "noisy_shots": shots,
                        "fidelity_shots": fid_shots, "seed": seed, "noise": noise_dict(Noise.uniform(p))}, rows)


P_MAIN = 0.01
DECODERS = ("raw", "majority", "last_round", "mwpm_history", "ml_history")


def _memory_rows(exp, rounds, noise, mode, logical, shots, seed, keep=False, **labels):
    oks, meas = run_memory(rounds, noise, mode, logical, shots, seed, keep=keep)
    rows = [summarise(oks[d], exp=exp, rounds=rounds, mode=mode, logical=logical, decoder=d, seed=seed,
                      **labels) for d in DECODERS]
    return rows, oks, meas


def _paired(oks, rounds, **labels):
    """McNemar on the same shots for each pair of decoders that the analysis compares."""
    out = []
    for a, b in (("mwpm_history", "majority"), ("mwpm_history", "last_round"), ("ml_history", "majority"),
                 ("ml_history", "mwpm_history")):
        a_only, b_only, p = mcnemar(oks[a], oks[b])
        out.append({**labels, "rounds": rounds, "decoder_a": a, "decoder_b": b,
                    "only_a_fails": a_only, "only_b_fails": b_only, "mcnemar_p": p})
    return out


def e1():
    shots, rows, paired, arrays = 2_000_000, [], [], {}
    noise = Noise.uniform(P_MAIN)
    for r in ROUNDS:
        seed = 100 + r
        rr, oks, meas = _memory_rows("E1", r, noise, "reset", 0, shots, seed, keep=True)
        rows += rr
        paired += _paired(oks, r)
        rows.append(summarise(run_physical(r, noise, 0, shots, seed), exp="E1", rounds=r, mode="physical",
                              logical=0, decoder="physical_baseline", seed=seed))
        noiseless, _, _ = _memory_rows("E1", r, Noise(), "reset", 0, 10_000, seed)
        rows += [{**x, "decoder": x["decoder"] + "@noiseless"} for x in noiseless]
        arrays[f"meas_r{r}"] = np.packbits(meas, axis=1)
        arrays[f"meas_r{r}_nbits"] = np.array(meas.shape[1])
    config = {"experiment": "E1 headline: 1/2/3 rounds at p=0.01", "noise": noise_dict(noise), "mode": "reset",
              "logical": 0, "shots": shots, "seeds": {r: 100 + r for r in ROUNDS},
              "syndromes_npz": "meas_r{r}: np.packbits of raw records (shots x 2r+3), Stim measurement order"}
    write("E1/paired", {"experiment": "E1 paired decoder comparison (McNemar)"}, paired)
    return write("E1", config, rows, **arrays)


E2_P = {0.001: 10_000_000, 0.002: 10_000_000, 0.005: 4_000_000, 0.01: 2_000_000, 0.02: 1_000_000, 0.05: 1_000_000}


def e2():
    rows, paired = [], []
    for i, (p, shots) in enumerate(E2_P.items()):
        noise = Noise.uniform(p)
        for r in ROUNDS:
            seed = 200 + 10 * i + r
            rr, oks, _ = _memory_rows("E2", r, noise, "reset", 0, shots, seed, p=p)
            rows += rr
            paired += _paired(oks, r, p=p)
            rows.append(summarise(run_physical(r, noise, 0, shots, seed), exp="E2", rounds=r, mode="physical",
                                  logical=0, decoder="physical_baseline", seed=seed, p=p))
    write("E2/paired", {"experiment": "E2 paired decoder comparison (McNemar)"}, paired)
    return write("E2", {"experiment": "E2 noise sweep", "p_and_shots": E2_P, "mode": "reset", "logical": 0}, rows)


def e3():
    shots, rows = 2_000_000, []
    for mode in MODES:
        for r in ROUNDS:
            rows += _memory_rows("E3", r, Noise.uniform(P_MAIN), mode, 0, shots, 300 + r)[0]
    return write("E3", {"experiment": "E3 reset vs no_reset", "noise": noise_dict(Noise.uniform(P_MAIN)),
                        "shots": shots}, rows)


E4_VARIANTS = {
    "all": Noise.uniform(P_MAIN),
    "gate_only": Noise(p_gate=P_MAIN),
    "idle_only": Noise(p_idle=P_MAIN),
    "meas_only": Noise(p_meas=P_MAIN),
    "reset_only": Noise(p_reset=P_MAIN),
    "all_ideal_final_readout": Noise.uniform(P_MAIN, ideal_final_readout=True),
}


def e4():
    shots, rows = 5_000_000, []
    for i, (name, noise) in enumerate(E4_VARIANTS.items()):
        for r in ROUNDS:
            rows += _memory_rows("E4", r, noise, "reset", 0, shots, 400 + 10 * i + r, variant=name)[0]
    return write("E4", {"experiment": "E4 noise-source ablation", "shots": shots,
                        "variants": {k: noise_dict(v) for k, v in E4_VARIANTS.items()}}, rows)


def e5():
    shots, rows = 2_000_000, []
    for logical in (0, 1):
        for r in ROUNDS:
            rows += _memory_rows("E5", r, Noise.uniform(P_MAIN), "reset", logical, shots, 500 + 10 * logical + r)[0]
    return write("E5", {"experiment": "E5 |0_L> vs |1_L> symmetry", "noise": noise_dict(Noise.uniform(P_MAIN)),
                        "shots": shots}, rows)


def e3b():
    """Why is no_reset worse? (a) each noise source alone, both modes, same seeds; (b) all fault pairs at r=2."""
    shots, rows = 2_000_000, []
    variants = {**{k: v for k, v in E4_VARIANTS.items() if k.endswith("_only")},
                "all_but_reset": Noise(p_gate=P_MAIN, p_idle=P_MAIN, p_meas=P_MAIN), "all": Noise.uniform(P_MAIN)}
    for i, (name, noise) in enumerate(variants.items()):
        for r in (2, 3):
            for mode in MODES:
                oks, _ = run_memory(r, noise, mode, 0, shots, 600 + 10 * i + r, decoders=["ml_history"])
                rows.append(summarise(oks["ml_history"], exp="E3b", variant=name, rounds=r, mode=mode,
                                      decoder="ml_history"))
    pairs = [{"mode": mode, "rounds": 2, "fault_pair": "+".join(k), "pairs": n, "ml_failures": f}
             for mode in MODES for k, (n, f) in sorted(enumerate_fault_pairs(2, mode).items())]
    write("E3b/pairs", {"experiment": "E3b all fault pairs, r=2, ml_history (unweighted counts)"}, pairs)
    return write("E3b", {"experiment": "E3b reset vs no_reset by noise source", "shots": shots,
                         "variants": {k: noise_dict(v) for k, v in variants.items()},
                         "note": "both modes use the same seed for each (variant, rounds)"}, rows)


def e5b():
    """E5 follow-up: |1_L> with the logical-X preparation made noiseless."""
    shots, rows = 2_000_000, []
    for r in ROUNDS:
        noise = Noise.uniform(P_MAIN, p_prep_gate=0.0)
        rows += _memory_rows("E5b", r, noise, "reset", 1, shots, 500 + 10 + r, variant="noiseless_prep_X")[0]
    return write("E5b", {"experiment": "E5b |1_L> with noiseless preparation X gates",
                         "noise": noise_dict(Noise.uniform(P_MAIN, p_prep_gate=0.0)), "shots": shots,
                         "note": "seeds equal E5 logical=1 seeds"}, rows)


E7_MODELS = {
    "uniform": Noise.uniform(P_MAIN),
    "idle_light": Noise(p_gate=P_MAIN, p_idle=P_MAIN / 10, p_meas=P_MAIN, p_reset=P_MAIN),
}


def e7():
    """Is running syndrome extraction better than not running it (same duration, same data qubits)?"""
    shots, rows = 2_000_000, []
    for i, (model, noise) in enumerate(E7_MODELS.items()):
        for r in ROUNDS:
            seed = 700 + 10 * i + r
            oks, _ = run_memory(r, noise, "reset", 0, shots, seed, decoders=["majority", "mwpm_history", "ml_history"])
            rows += [summarise(oks[d], exp="E7", model=model, rounds=r, decoder=f"extraction+{d}", seed=seed)
                     for d in ("majority", "mwpm_history", "ml_history")]
            rows.append(summarise(run_encoded_idle(r, noise, 0, shots, seed), exp="E7", model=model, rounds=r,
                                  decoder="no_extraction+majority", seed=seed))
            rows.append(summarise(run_physical(r, noise, 0, shots, seed), exp="E7", model=model, rounds=r,
                                  decoder="physical_baseline", seed=seed))
    long_rows = []
    for i, (model, noise) in enumerate(E7_MODELS.items()):
        for r in E7_LONG_ROUNDS:
            seed = 750 + 100 * i + r
            decs = ["mwpm_history"] + (["ml_history"] if r <= 8 else [])
            oks, _ = run_memory(r, noise, "reset", 0, shots, seed, decoders=decs)
            long_rows += [summarise(oks[d], exp="E7long", model=model, rounds=r, decoder=f"extraction+{d}",
                                    seed=seed) for d in decs]
            long_rows.append(summarise(run_encoded_idle(r, noise, 0, shots, seed), exp="E7long", model=model,
                                       rounds=r, decoder="no_extraction+majority", seed=seed))
    write("E7/long", {"experiment": "E7 longer memories: where (if anywhere) extraction starts to pay off",
                      "rounds": E7_LONG_ROUNDS, "shots": shots}, long_rows)
    return write("E7", {"experiment": "E7 extraction vs no extraction", "shots": shots,
                        "models": {k: noise_dict(v) for k, v in E7_MODELS.items()}}, rows)


E7_LONG_ROUNDS = (1, 2, 3, 4, 5, 6, 8, 10, 15, 20)


EXPERIMENTS = {"E0": e0, "QK": qk, "E1": e1, "E2": e2, "E3": e3, "E3b": e3b, "E4": e4, "E5": e5, "E5b": e5b,
               "E7": e7}

SHOWN_DECODERS = {"majority", "mwpm_history", "ml_history", "physical_baseline", "extraction+ml_history",
                  "no_extraction+majority"}


def print_summary(out):
    """Echo the key rows of the summary.csv just written, so the console shows the results."""
    rows = list(csv.DictReader(open(out / "summary.csv")))
    labels = [k for k in ("simulator", "mode", "variant", "model", "p", "logical", "rounds", "decoder") if k in rows[0]]
    if "P_s" not in rows[0]:  # E0: fault-enumeration counts
        for r in rows:
            print(f"    mode={r['mode']:<8} rounds={r['rounds']} sites={r['fault_sites']:>3} distance={r['graphlike_distance']}"
                  f"  failures: raw={r['raw_failures']} majority={r['majority_failures']}"
                  f" last_round={r['last_round_failures']} mwpm={r['mwpm_history_failures']} ml={r['ml_history_failures']}")
        return
    for r in rows:
        if r.get("check", "") == "detector_rate" or r.get("decoder") not in SHOWN_DECODERS | {
                "last_round(physical)", "last_round(post-processed)"}:
            continue
        lab = "  ".join(f"{k}={r[k]}" for k in labels).replace("simulator=", "")
        count = f"{r['failures']}/{r['shots']} failed" if r["failures"] != "" else f"{r['shots']} shots"
        print(f"    {lab:<70} P_s={float(r['P_s']):.5f}  P_L={float(r['P_L']):.2e}  ({count})")


if __name__ == "__main__":
    for exp in sys.argv[1:] or EXPERIMENTS:
        t = time.time()
        out = EXPERIMENTS[exp]()
        print(f"{exp}: {out} ({time.time() - t:.1f}s)")
        print_summary(out)
