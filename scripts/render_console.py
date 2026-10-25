"""Render captured console logs (results/run_logs/*.txt) as terminal-style images for the report.

The text is the program's real output, unchanged; when a log is too long for one image, the omitted
lines are marked explicitly in the image.
"""
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
LOGS, FIG = ROOT / "results" / "run_logs", ROOT / "figures"
BG, FG, PROMPT, DIM = "#1e1e1e", "#d4d4d4", "#6ccf6c", "#8a8a8a"
PROMPT_PREFIX = r"(.venv) E:\Quantumn> "


def render(command, lines, out, width_chars=150):
    lines = [l.rstrip("\n")[:width_chars] for l in lines]
    h = 0.17 * (len(lines) + 2) + 0.3
    fig = plt.figure(figsize=(13, h))
    fig.patch.set_facecolor(BG)
    y = 1 - 0.18 / h
    step = 0.17 / h
    fig.text(0.012, y, PROMPT_PREFIX + command, color=PROMPT, family="Consolas", size=8.5, va="top")
    for line in lines:
        y -= step
        color = DIM if line.startswith("    ...") else FG
        if re.search(r"\b(FAILED|ERROR)\b", line):
            color = "#f07070"
        fig.text(0.012, y, line, color=color, family="Consolas", size=8.5, va="top")
    fig.savefig(out, dpi=170, facecolor=BG)
    plt.close(fig)
    print("wrote", out)


def omit(lines, keep_head, keep_tail):
    if len(lines) <= keep_head + keep_tail:
        return lines
    n = len(lines) - keep_head - keep_tail
    return lines[:keep_head] + [f"    ... ({n} more lines in results/run_logs, omitted here for space) ..."] + lines[-keep_tail:]


def section(lines, start, stop=None):
    """Lines from the one starting with `start` up to (not including) the next one starting with `stop`."""
    i = next(k for k, l in enumerate(lines) if l.startswith(start))
    j = next((k for k, l in enumerate(lines[i + 1:], i + 1) if stop and l.startswith(stop)), len(lines))
    return lines[i:j]


if __name__ == "__main__":
    tests = (LOGS / "pytest.txt").read_text(encoding="utf-8").splitlines()
    render(r".venv\Scripts\python -m pytest -v", omit(tests, 14, 12), FIG / "console_tests.png")

    run = (LOGS / "run_all.txt").read_text(encoding="utf-8").splitlines()
    render(r".venv\Scripts\python scripts\run_all.py      (E0, QK and E1 shown)",
           section(run, "E0:", "QK:") + section(run, "QK:", "E1:") + section(run, "E1:", "E2:"),
           FIG / "console_run_e0_e1.png")
    render(r".venv\Scripts\python scripts\run_all.py      (E7 shown)", section(run, "E7:"), FIG / "console_run_e7.png")
