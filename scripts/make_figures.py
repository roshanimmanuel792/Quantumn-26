"""Figures and tables, generated only from results/*/summary.csv and results/E1/syndromes.npz."""
import csv
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from rse.circuits import Noise, build_memory_circuit  # noqa: E402

RES, FIG = ROOT / "results", ROOT / "figures"
FIG.mkdir(exist_ok=True)

# Reference palette (dataviz skill, light mode), categorical slots in fixed order; ordinal ramp for rounds.
SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
DECODER_STYLE = {
    "majority": ("#2a78d6", "o", "majority (data only)"),
    "last_round": ("#eb6834", "s", "last-round lookup"),
    "mwpm_history": ("#1baf7a", "^", "MWPM over history"),
    "ml_history": ("#eda100", "D", "exact ML over history"),
}
PHYSICAL = ("#8a8984", "--", "unencoded qubit")
ROUND_RAMP = {1: "#86b6ef", 2: "#2a78d6", 3: "#104281"}

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "text.color": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False,
    "axes.spines.right": False, "font.size": 10, "lines.linewidth": 2, "lines.markersize": 7,
    "legend.frameon": False,
})


def load(exp):
    rows = list(csv.DictReader(open(RES / exp / "summary.csv")))
    for r in rows:
        for k in ("P_s", "P_s_lo95", "P_s_hi95", "P_L"):
            if r.get(k) not in (None, ""):
                r[k] = float(r[k])
    return rows


def pick(rows, **kw):
    return [r for r in rows if all(str(r.get(k)) == str(v) for k, v in kw.items())]


def pl_err(rs):
    """P_L with asymmetric Wilson error bars (P_L interval = 1 - P_s interval)."""
    pl = np.array([r["P_L"] for r in rs])
    lo = np.array([1 - r["P_s_hi95"] for r in rs])
    hi = np.array([1 - r["P_s_lo95"] for r in rs])
    return pl, np.vstack([pl - lo, hi - pl])


def ps_err(rs):
    ps = np.array([r["P_s"] for r in rs])
    return ps, np.vstack([ps - [r["P_s_lo95"] for r in rs], [r["P_s_hi95"] for r in rs] - ps])


def save(fig, name):
    fig.savefig(FIG / name, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("wrote", FIG / name)


def fig_e1():
    rows = load("E1")
    rounds = [1, 2, 3]
    fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4), gridspec_kw={"wspace": 0.35})
    for d, (color, marker, label) in DECODER_STYLE.items():
        rs = [pick(rows, decoder=d, rounds=r)[0] for r in rounds]
        ps, err = ps_err(rs)
        a.errorbar(rounds, ps, yerr=err, color=color, marker=marker, label=label, capsize=3)
        pl, err = pl_err(rs)
        b.errorbar(rounds, pl, yerr=err, color=color, marker=marker, label=label, capsize=3)
        if d in ("last_round", "majority"):  # MWPM/ML end points nearly coincide; the legend identifies them
            b.annotate(label, (3, pl[-1]), xytext=(6, 0), textcoords="offset points", va="center", color=INK2,
                       fontsize=8)
    rs = [pick(rows, decoder="physical_baseline", rounds=r)[0] for r in rounds]
    pl, err = pl_err(rs)
    b.errorbar(rounds, pl, yerr=err, color=PHYSICAL[0], ls=PHYSICAL[1], marker="o", label=PHYSICAL[2], capsize=3)
    b.annotate(PHYSICAL[2], (3, pl[-1]), xytext=(6, 0), textcoords="offset points", va="center", color=INK2, fontsize=8)
    a.set(xlabel="syndrome-extraction rounds", ylabel="logical success probability $P_s$", xticks=rounds,
          title="(a) Success probability, p = 0.01")
    b.set(xlabel="syndrome-extraction rounds", ylabel="logical error rate $P_L = 1 - P_s$ (log)", xticks=rounds,
          yscale="log", title="(b) Error rate vs unencoded qubit", xlim=(0.8, 3.9))
    a.legend(loc="lower left", fontsize=8)
    fig.text(0.01, -0.03, "2,000,000 shots per point, |0_L> input, reset mode; error bars: 95% Wilson intervals "
             "(smaller than markers where not visible).", fontsize=8, color=INK2)
    save(fig, "e1_success_vs_rounds.png")


def fig_e2():
    rows = load("E2")
    ps = sorted({float(r["p"]) for r in rows})
    fig, axes = plt.subplots(1, 3, figsize=(12, 4), sharey=True)
    for ax, r in zip(axes, (1, 2, 3)):
        for d, (color, marker, label) in DECODER_STYLE.items():
            rs = [pick(rows, decoder=d, rounds=r, p=p)[0] for p in ps]
            pl, err = pl_err(rs)
            ax.errorbar(ps, pl, yerr=err, color=color, marker=marker, label=label, capsize=2)
        rs = [pick(rows, decoder="physical_baseline", rounds=r, p=p)[0] for p in ps]
        pl, err = pl_err(rs)
        ax.errorbar(ps, pl, yerr=err, color=PHYSICAL[0], ls=PHYSICAL[1], marker="o", label=PHYSICAL[2], capsize=2)
        ax.set(xscale="log", yscale="log", xlabel="physical error parameter p", title=f"{r} round{'s' * (r > 1)}")
    axes[0].set_ylabel("logical error rate $P_L$")
    axes[0].legend(fontsize=8, loc="upper left")
    save(fig, "e2_noise_sweep.png")


def fig_e3():
    rows = load("E3")
    rounds = [1, 2, 3]
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    for ax, d in zip(axes, ("mwpm_history", "ml_history")):
        for mode, color, ls in (("reset", "#2a78d6", "-"), ("no_reset", "#eb6834", "--")):
            rs = [pick(rows, decoder=d, rounds=r, mode=mode)[0] for r in rounds]
            pl, err = pl_err(rs)
            ax.errorbar(rounds, pl, yerr=err, color=color, ls=ls, marker="o", capsize=3,
                        label="measure + reset" if mode == "reset" else "measure, no reset")
        ax.set(xlabel="syndrome-extraction rounds", xticks=rounds, title=DECODER_STYLE[d][2])
    axes[0].set_ylabel("logical error rate $P_L$")
    axes[0].legend(fontsize=8)
    save(fig, "e3_reset_vs_noreset.png")


E4_ORDER = ["gate_only", "idle_only", "meas_only", "reset_only", "all", "all_ideal_final_readout"]
E4_LABEL = {"gate_only": "CNOT only", "idle_only": "idle only", "meas_only": "measurement only",
            "reset_only": "reset only", "all": "all sources", "all_ideal_final_readout": "all, ideal\nfinal readout"}


def fig_e4(decoder="mwpm_history"):
    rows = load("E4")
    x = np.arange(len(E4_ORDER))
    w = 0.26
    fig, ax = plt.subplots(figsize=(10, 4))
    for i, r in enumerate((1, 2, 3)):
        rs = [pick(rows, decoder=decoder, rounds=r, variant=v)[0] for v in E4_ORDER]
        pl, err = pl_err(rs)
        ax.bar(x + (i - 1) * w, pl, w - 0.02, yerr=err, color=ROUND_RAMP[r], label=f"{r} round{'s' * (r > 1)}",
               capsize=2, edgecolor=SURFACE, linewidth=1)
    ax.set_xticks(x, [E4_LABEL[v] for v in E4_ORDER])
    ax.set(ylabel=f"logical error rate $P_L$ ({DECODER_STYLE[decoder][2]})",
           title="Which part of the circuit causes logical errors? (p = 0.01 on the listed sources only)")
    ax.grid(axis="x", visible=False)
    ax.legend(fontsize=8)
    save(fig, "e4_ablation.png")


def fig_detection_rates():
    data = np.load(RES / "E1" / "syndromes.npz")
    r = 3
    meas = np.unpackbits(data[f"meas_r{r}"], axis=1, count=int(data[f"meas_r{r}_nbits"])).astype(bool)
    c = build_memory_circuit(r, Noise.uniform(0.01))
    dets, _ = c.compile_m2d_converter().convert(measurements=meas, separate_observables=True)
    rate = dets.mean(axis=0).reshape(r + 1, 2)  # detector 2t+j
    x = np.arange(r + 1)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    for j, (color, label) in enumerate((("#2a78d6", "check Z0Z1 (a0)"), ("#eb6834", "check Z1Z2 (a1)"))):
        ax.bar(x + (j - 0.5) * 0.38, rate[:, j], 0.36, color=color, label=label, edgecolor=SURFACE, linewidth=1)
    ax.set_xticks(x, ["round 1", "round 2", "round 3", "final data\nreadout"])
    ax.set(ylabel="fraction of shots with a detection event",
           title="Detection-event rate per comparison (E1, 3 rounds, p = 0.01)")
    ax.grid(axis="x", visible=False)
    ax.legend(fontsize=8)
    save(fig, "e1_detection_rates.png")


def fig_e7():
    rows = load("E7/long")
    labels = {"model": {"uniform": "uniform noise (idle = gate = p)", "idle_light": "idle-light (idle = p/10)"}}
    series = [("extraction+mwpm_history", "#1baf7a", "^", "-", "extraction + MWPM"),
              ("extraction+ml_history", "#eda100", "D", "-", "extraction + exact ML (r <= 8)"),
              ("no_extraction+majority", "#8a8984", "o", "--", "no extraction, majority")]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for ax, model in zip(axes, ("uniform", "idle_light")):
        for dec, color, marker, ls, label in series:
            rs = sorted(pick(rows, model=model, decoder=dec), key=lambda r: int(r["rounds"]))
            x = [int(r["rounds"]) for r in rs]
            pl, err = pl_err(rs)
            ax.errorbar(x, pl, yerr=err, color=color, marker=marker, ls=ls, label=label, capsize=2, markersize=5)
            if "ml" not in dec:  # the ML line ends at r = 8, inside the other lines; the legend names it
                ax.annotate(label.split(",")[0], (x[-1], pl[-1]), xytext=(5, 0),
                            textcoords="offset points", va="center", fontsize=8, color=INK2)
        ax.axvspan(0.5, 3.5, color=GRID, alpha=0.5, lw=0)
        ax.set(yscale="log", xlabel="rounds (time the data is stored)", title=labels["model"][model], xlim=(0.5, 26))
    axes[0].set_ylabel("logical error rate $P_L$")
    axes[0].legend(fontsize=8, loc="lower right")
    fig.text(0.01, -0.03, "Shaded: the 1-3 rounds the assignment asks about. p = 0.01 on gates, measurement and reset; "
             "2,000,000 shots per point; 95% Wilson intervals.", fontsize=8, color=INK2)
    save(fig, "e7_extraction_vs_none.png")


def tables():
    out = ["# Generated tables (scripts/make_figures.py; do not edit by hand)\n"]

    def fmt(r):
        return (f"{r['P_s']:.5f} | [{r['P_s_lo95']:.5f}, {r['P_s_hi95']:.5f}] | {r['P_L']:.2e} | "
                f"{r['failures']}/{r['shots']}{' (weak)' if r['weak_stats'] == 'True' else ''}")

    rows = load("E1")
    out += ["## E1: p = 0.01, reset mode, |0_L>\n", "| Rounds | Decoder | P_s | 95% CI | P_L | failures/shots |",
            "|---:|---|---:|---|---:|---:|"]
    for r in rows:
        if "@" not in r["decoder"] and r["decoder"] != "raw":
            out.append(f"| {r['rounds']} | {r['decoder']} | {fmt(r)} |")
    out += ["\nNoiseless baseline: " + ", ".join(sorted({f"{r['decoder']} r={r['rounds']}: {r['successes']}/{r['shots']}"
                                                         for r in rows if "@noiseless" in r["decoder"]})) + "\n"]
    out += ["## E1 paired comparisons (same shots; exact McNemar)\n",
            "| Rounds | A | B | only A fails | only B fails | p-value |", "|---:|---|---|---:|---:|---:|"]
    for r in csv.DictReader(open(RES / "E1" / "paired" / "summary.csv")):
        out.append(f"| {r['rounds']} | {r['decoder_a']} | {r['decoder_b']} | {r['only_a_fails']} | "
                   f"{r['only_b_fails']} | {float(r['mcnemar_p']):.1e} |")
    out += ["\n## E0: single-fault enumeration (failures out of all single-fault sites)\n"]
    e0 = list(csv.DictReader(open(RES / "E0" / "summary.csv")))
    out += ["| " + " | ".join(e0[0]) + " |", "|" + "---|" * len(e0[0])]
    out += ["| " + " | ".join(r.values()) + " |" for r in e0]
    e2 = load("E2")
    out += ["\n## E2 low-noise scaling: least-squares slope of log P_L vs log p over p = 0.001, 0.002, 0.005\n",
            "| Decoder | r = 1 | r = 2 | r = 3 |", "|---|---:|---:|---:|"]
    for d in ("physical_baseline", "last_round", "majority", "mwpm_history", "ml_history"):
        cells = []
        for r in (1, 2, 3):
            pts = [(float(x["p"]), x["P_L"]) for x in pick(e2, decoder=d, rounds=r) if float(x["p"]) <= 0.005]
            cells.append(f"{np.polyfit(*np.log([[a for a, _ in pts], [b for _, b in pts]]), 1)[0]:.2f}")
        out.append(f"| {d} | " + " | ".join(cells) + " |")
    out += ["\n## E3b pairs: all fault pairs at r = 2, ml_history failures (unweighted)\n",
            "| fault pair | reset: failing/pairs | no_reset: failing/pairs |", "|---|---:|---:|"]
    pairs = list(csv.DictReader(open(RES / "E3b" / "pairs" / "summary.csv")))
    for fp in sorted({p["fault_pair"] for p in pairs}):
        cell = {p["mode"]: f"{p['ml_failures']}/{p['pairs']}" for p in pairs if p["fault_pair"] == fp}
        out.append(f"| {fp} | {cell.get('reset', '-')} | {cell.get('no_reset', '-')} |")
    for exp, key in (("E2", "p"), ("E3", "mode"), ("E3b", "variant"), ("E4", "variant"), ("E5", "logical"),
                     ("E5b", "variant"), ("E7", "model"), ("E7/long", "model")):
        rows = load(exp)
        out += [f"\n## {exp}\n", f"| {key} | Rounds | Decoder | P_s | 95% CI | P_L | failures/shots |",
                "|---|---:|---|---:|---|---:|---:|"]
        out += [f"| {r[key]} | {r['rounds']} | {r['decoder']} | {fmt(r)} |" for r in rows if r["decoder"] != "raw"]
    (RES / "tables.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("wrote", RES / "tables.md")


if __name__ == "__main__":
    fig_e1(); fig_e2(); fig_e3(); fig_e4(); fig_e7(); fig_detection_rates(); tables()
