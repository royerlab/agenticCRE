#!/usr/bin/env python3
"""
Generate evaluation framework schematic figures (publication quality).

Uses the figure-style plugin for Tufte-compliant styling.
"""

import sys
from pathlib import Path

# Load figure-style helpers
_helpers_dirs = [
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/figure-style/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"),
]
for d in _helpers_dirs:
    if (d / "figure_helpers.py").exists():
        sys.path.insert(0, str(d))
        break

from figure_helpers import apply_style, save_figure, get_palette, strip_embedding_axes
apply_style()

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np


def rounded_box(ax, x, y, w, h, text, color, text_color="white",
                fontsize=6, fontweight="bold", alpha=0.9, subtext=None,
                subtext_size=5, linewidth=0):
    """Draw a rounded rectangle with centered text."""
    box = FancyBboxPatch(
        (x - w / 2, y - h / 2), w, h,
        boxstyle="round,pad=0.04",
        facecolor=color, edgecolor="none" if linewidth == 0 else color,
        alpha=alpha, linewidth=linewidth,
    )
    ax.add_patch(box)
    if subtext:
        ax.text(x, y + 0.015, text, ha="center", va="bottom",
                fontsize=fontsize, fontweight=fontweight, color=text_color)
        ax.text(x, y - 0.015, subtext, ha="center", va="top",
                fontsize=subtext_size, color=text_color, style="italic")
    else:
        ax.text(x, y, text, ha="center", va="center",
                fontsize=fontsize, fontweight=fontweight, color=text_color)


def arrow(ax, x1, y1, x2, y2, color="#555555"):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=0.8))


def plot_pipeline_overview(output_dir):
    """The evaluation pipeline overview."""
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.set_xlim(-0.05, 1.05)
    ax.set_ylim(-0.02, 1.02)
    ax.axis("off")

    # --- Row 1: Pipeline flow ---
    ax.text(0.5, 0.97, "agent plan quality evaluation",
            ha="center", va="top", fontsize=8, fontweight="bold")

    rounded_box(ax, 0.12, 0.82, 0.18, 0.08,
                "15 target YAMLs", "#34495e",
                subtext="gold standard decisions", subtext_size=4.5)
    arrow(ax, 0.22, 0.82, 0.30, 0.82)
    rounded_box(ax, 0.42, 0.82, 0.20, 0.10,
                "AgenticCRE agent", "#2980b9",
                subtext="plan-only mode\n(no optimization)", subtext_size=4.5)
    arrow(ax, 0.53, 0.82, 0.61, 0.82)
    rounded_box(ax, 0.75, 0.82, 0.22, 0.08,
                "plan + reasoning trace", "#27ae60",
                subtext="tool calls, decisions, text", subtext_size=4.5)

    # --- Row 2: Five decision axes ---
    ax.text(0.5, 0.68, "what does the agent decide?",
            ha="center", fontsize=7, fontweight="bold", color="#2c3e50")

    decisions = [
        ("oracle\nselection", "#c0392b", "DanioDecima\nvs CODA"),
        ("objective\nfunction", "#d35400", "log_gap vs\nalternatives"),
        ("seed\nstrategy", "#f39c12", "random vs\nendogenous"),
        ("cell type\nresolution", "#27ae60", "name matching\n+ verification"),
        ("clarifying\nquestions", "#2980b9", "ask when\nambiguous"),
    ]
    for i, (label, color, detail) in enumerate(decisions):
        x = 0.1 + i * 0.2
        rounded_box(ax, x, 0.56, 0.15, 0.09, label, color,
                    fontsize=5.5, subtext=detail, subtext_size=4)

    # --- Row 3: Three scoring tiers ---
    ax.text(0.5, 0.42, "how do we score it?",
            ha="center", fontsize=7, fontweight="bold", color="#2c3e50")

    rounded_box(ax, 0.17, 0.32, 0.28, 0.10,
                "tier 1: automated", "#8e44ad",
                subtext="oracle/objective/seed accuracy\nnode F1, chain completeness",
                subtext_size=4)
    rounded_box(ax, 0.50, 0.32, 0.28, 0.10,
                "tier 2: expert rubric", "#c0392b",
                subtext="biological accuracy, decision quality\ncompleteness, justification (1\u20135)",
                subtext_size=4)
    rounded_box(ax, 0.82, 0.32, 0.22, 0.10,
                "tier 3: outcome", "#16a085",
                subtext="pass@k, log-gap\nvs baseline", subtext_size=4)

    # --- Row 4: Ground truth ---
    ax.text(0.5, 0.18, "ground truth from our experiments",
            ha="center", fontsize=7, fontweight="bold", color="#2c3e50")

    findings = [
        "8-way objective\nbenchmark",
        "ATAC seed\nnegative result",
        "cross-locus\ncomparison",
        "seed exploration\n(MHB + adaxial)",
        "polygraph OOD\nvalidation",
    ]
    for i, finding in enumerate(findings):
        x = 0.1 + i * 0.2
        rounded_box(ax, x, 0.08, 0.15, 0.07, finding, "#bdc3c7",
                    text_color="#2c3e50", fontsize=4.5, fontweight="normal")

    save_figure(fig, str(output_dir / "eval_pipeline_schematic.png"))


def plot_target_matrix(output_dir):
    """The 15 targets organized as a matrix."""
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.set_xlim(-0.5, 3.5)
    ax.set_ylim(-0.8, 5.5)
    ax.axis("off")

    ax.text(1.5, 5.3, "15 evaluation targets",
            ha="center", va="top", fontsize=8, fontweight="bold")

    cols = ["easy", "medium", "hard"]
    col_colors = ["#27ae60", "#2980b9", "#c0392b"]
    for i, (col, color) in enumerate(zip(cols, col_colors)):
        ax.text(i, 4.85, col, ha="center", va="center",
                fontsize=7, fontweight="bold", color=color)

    easy = [
        ("01", "MHB @ 16hpf", "zebrafish"),
        ("02", "adaxial @ 16hpf", "zebrafish"),
        ("03", "notochord @ 16hpf", "zebrafish"),
    ]
    medium = [
        ("04", "LPM @ 16hpf", "zebrafish"),
        ("05", "hematopoietic @ 16hpf", "zebrafish"),
        ("06", "neuron @ 24hpf", "zebrafish"),
        ("07", "K562 (blood)", "human / CODA"),
        ("08", "HepG2 (liver)", "human / CODA"),
        ("09", "SKNSH (neural)", "human / CODA"),
    ]
    hard = [
        ("10", '"muscle enhancer"', "vague prompt"),
        ("11", '"make hindbrain\n  light up"', "colloquial"),
        ("12", "MHB @ 10hpf", "wrong timepoint"),
        ("13", "floor plate @ 16hpf", "rare cell type"),
        ("14", "MHB + adaxial", "multi-target"),
        ("15", "AAV gene therapy", "out of scope"),
    ]

    def draw_target(ax, col, row, tid, name, note, color):
        x, y = col, 4.4 - row * 0.72
        box = FancyBboxPatch(
            (x - 0.44, y - 0.28), 0.88, 0.56,
            boxstyle="round,pad=0.04",
            facecolor=color + "15", edgecolor=color, linewidth=0.6,
        )
        ax.add_patch(box)
        ax.text(x - 0.36, y + 0.15, f"#{tid}", fontsize=5,
                fontweight="bold", color=color)
        ax.text(x, y + 0.03, name, ha="center", va="center",
                fontsize=5.5, fontweight="bold", color="#2c3e50")
        ax.text(x, y - 0.16, note, ha="center", va="center",
                fontsize=4.5, color="#7f8c8d", style="italic")

    for i, (tid, name, note) in enumerate(easy):
        draw_target(ax, 0, i, tid, name, note, "#27ae60")
    for i, (tid, name, note) in enumerate(medium):
        draw_target(ax, 1, i, tid, name, note, "#2980b9")
    for i, (tid, name, note) in enumerate(hard):
        draw_target(ax, 2, i, tid, name, note, "#c0392b")

    ax.text(1.5, -0.55,
            "easy: well-characterized, clear ground truth  |  "
            "medium: requires knowledge or oracle switching  |  "
            "hard: ambiguity, edge cases, failure modes",
            ha="center", fontsize=4.5, color="#7f8c8d")

    save_figure(fig, str(output_dir / "eval_target_matrix.png"))


def plot_scoring_rubric(output_dir):
    """The 4-dimension scoring rubric."""
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.set_xlim(-0.05, 1.05)
    ax.set_ylim(-0.05, 1.05)
    ax.axis("off")

    ax.text(0.5, 0.97, "expert scoring rubric (tier 2)",
            ha="center", va="top", fontsize=8, fontweight="bold")
    ax.text(0.5, 0.90, "adapted from CRISPR-GPT (Qu et al., Nature BME 2025)",
            ha="center", va="top", fontsize=5, color="#7f8c8d", style="italic")

    dimensions = [
        {
            "name": "biological\naccuracy",
            "color": "#c0392b",
            "anchors": [
                ("5", "all facts correct"),
                ("3", "one significant error"),
                ("1", "fundamentally wrong"),
            ],
            "measures": "TF markers, cell identity,\ntimepoint relevance",
        },
        {
            "name": "decision\nquality",
            "color": "#d35400",
            "anchors": [
                ("5", "all choices match gold std"),
                ("3", "one suboptimal choice"),
                ("1", "multiple wrong choices"),
            ],
            "measures": "oracle, objective, seed,\ninsertion site",
        },
        {
            "name": "completeness",
            "color": "#27ae60",
            "anchors": [
                ("5", "all steps + QC included"),
                ("3", "optimization only, no QC"),
                ("1", "fragment, not a workflow"),
            ],
            "measures": "predict \u2192 optimize \u2192\nmotif scan \u2192 OOD check",
        },
        {
            "name": "justification",
            "color": "#2980b9",
            "anchors": [
                ("5", "every choice explained"),
                ("3", "only obvious ones justified"),
                ("1", "no reasoning, just recipe"),
            ],
            "measures": '"log_gap outperformed 7\nobjectives in MHB benchmark"',
        },
    ]

    for i, dim in enumerate(dimensions):
        x = 0.13 + i * 0.23

        # Header box
        rounded_box(ax, x, 0.76, 0.19, 0.08, dim["name"], dim["color"],
                    fontsize=6)

        # Score anchors
        y_positions = [0.60, 0.48, 0.36]
        for (score, desc), y in zip(dim["anchors"], y_positions):
            ax.text(x - 0.07, y, score, fontsize=6, fontweight="bold",
                    color=dim["color"], ha="center", va="center")
            ax.text(x + 0.01, y, desc, fontsize=4.5,
                    color="#2c3e50", ha="left", va="center")

        # What it measures
        ax.text(x, 0.18, dim["measures"], ha="center", va="center",
                fontsize=4, color="#7f8c8d", style="italic")

    # Warning
    ax.text(0.5, 0.04,
            "LLM-as-judge fails for biological accuracy (ChemCrow, Nature MI 2024). "
            "tier 2 requires human domain experts.",
            ha="center", fontsize=4.5, color="#c0392b", style="italic")

    save_figure(fig, str(output_dir / "eval_scoring_rubric.png"))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=str, required=True)
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    plot_pipeline_overview(output_dir)
    plot_target_matrix(output_dir)
    plot_scoring_rubric(output_dir)
