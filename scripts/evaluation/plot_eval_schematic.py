#!/usr/bin/env python3
"""
Generate evaluation framework schematic figures.

Produces:
1. Overview: the evaluation pipeline (target → agent → scorer → results)
2. 3-tier evaluation structure
3. Target matrix (15 targets by difficulty and organism)
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np


# Style
FONT_FAMILY = "sans-serif"
plt.rcParams["font.family"] = FONT_FAMILY
plt.rcParams["font.size"] = 8


def rounded_box(ax, x, y, w, h, text, color, text_color="white",
                fontsize=8, fontweight="bold", alpha=0.9, subtext=None,
                subtext_size=6):
    """Draw a rounded rectangle with centered text."""
    box = FancyBboxPatch(
        (x - w / 2, y - h / 2), w, h,
        boxstyle="round,pad=0.05",
        facecolor=color, edgecolor="none", alpha=alpha,
        transform=ax.transData,
    )
    ax.add_patch(box)
    if subtext:
        ax.text(x, y + 0.02, text, ha="center", va="bottom",
                fontsize=fontsize, fontweight=fontweight, color=text_color)
        ax.text(x, y - 0.02, subtext, ha="center", va="top",
                fontsize=subtext_size, color=text_color, fontstyle="italic")
    else:
        ax.text(x, y, text, ha="center", va="center",
                fontsize=fontsize, fontweight=fontweight, color=text_color)


def arrow(ax, x1, y1, x2, y2, color="#555555"):
    """Draw an arrow between two points."""
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>", color=color, lw=1.2),
    )


def plot_pipeline_overview(output_dir):
    """Figure 1: The evaluation pipeline overview."""
    fig, ax = plt.subplots(1, 1, figsize=(10, 5))
    ax.set_xlim(-0.1, 1.1)
    ax.set_ylim(-0.05, 1.05)
    ax.axis("off")

    # Title
    ax.text(0.5, 0.98, "Agent Plan Quality Evaluation Pipeline",
            ha="center", va="top", fontsize=12, fontweight="bold")

    # --- Row 1: Input ---
    # Target YAML
    rounded_box(ax, 0.12, 0.78, 0.2, 0.1,
                "15 Target YAMLs", "#2c3e50",
                subtext="gold standard decisions")

    # Arrow
    arrow(ax, 0.23, 0.78, 0.32, 0.78)

    # Agent (plan-only)
    rounded_box(ax, 0.45, 0.78, 0.22, 0.12,
                "AgenticCRE Agent", "#2980b9",
                subtext="plan-only mode\n(no optimization)")

    # Arrow
    arrow(ax, 0.57, 0.78, 0.66, 0.78)

    # Output
    rounded_box(ax, 0.8, 0.78, 0.22, 0.1,
                "Plan + Reasoning Trace", "#27ae60",
                subtext="tool calls, decisions, text")

    # --- Row 2: What the agent decides ---
    y2 = 0.55
    ax.text(0.5, 0.65, "What does the agent decide?",
            ha="center", fontsize=9, fontweight="bold", color="#333333")

    decisions = [
        ("Oracle\nSelection", "#e74c3c", "DanioDecima\nvs CODA"),
        ("Objective\nFunction", "#e67e22", "log_gap vs\nsimple_gap vs ..."),
        ("Seed\nStrategy", "#f1c40f", "random vs\nendogenous"),
        ("Cell Type\nResolution", "#2ecc71", "name matching\n+ verification"),
        ("Clarifying\nQuestions", "#3498db", "ask when\nambiguous"),
    ]

    for i, (label, color, detail) in enumerate(decisions):
        x = 0.1 + i * 0.2
        rounded_box(ax, x, y2, 0.16, 0.1, label, color,
                    fontsize=7, subtext=detail, subtext_size=5.5)

    # --- Row 3: Scoring ---
    y3 = 0.3
    ax.text(0.5, 0.42, "How do we score it?",
            ha="center", fontsize=9, fontweight="bold", color="#333333")

    # Tier 1
    rounded_box(ax, 0.18, y3, 0.3, 0.12,
                "Tier 1: Automated", "#8e44ad",
                subtext="oracle/objective/seed accuracy\nNode F1, chain completeness",
                subtext_size=5.5)

    # Tier 2
    rounded_box(ax, 0.52, y3, 0.3, 0.12,
                "Tier 2: Expert Rubric", "#c0392b",
                subtext="biological accuracy, decision quality\ncompleteness, justification (1-5 Likert)",
                subtext_size=5.5)

    # Tier 3
    rounded_box(ax, 0.85, y3, 0.24, 0.12,
                "Tier 3: Outcome", "#16a085",
                subtext="pass@k, log-gap\nvs baseline",
                subtext_size=5.5)

    # --- Row 4: Ground truth ---
    y4 = 0.1
    ax.text(0.5, 0.18, "Ground truth from our experiments",
            ha="center", fontsize=9, fontweight="bold", color="#333333")

    findings = [
        "8-way objective\nbenchmark",
        "ATAC seed\nnegative result",
        "Cross-locus\ncomparison",
        "Seed exploration\n(MHB + adaxial)",
        "Polygraph OOD\nvalidation",
    ]
    for i, finding in enumerate(findings):
        x = 0.1 + i * 0.2
        rounded_box(ax, x, y4, 0.16, 0.08, finding, "#95a5a6",
                    text_color="#2c3e50", fontsize=5.5, fontweight="normal")

    fig.tight_layout()
    fig.savefig(output_dir / "eval_pipeline_schematic.png", dpi=200, bbox_inches="tight")
    fig.savefig(output_dir / "eval_pipeline_schematic.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {output_dir / 'eval_pipeline_schematic.png'}")


def plot_target_matrix(output_dir):
    """Figure 2: The 15 targets organized as a matrix."""
    fig, ax = plt.subplots(1, 1, figsize=(9, 5))
    ax.set_xlim(-0.5, 3.5)
    ax.set_ylim(-0.5, 5.5)
    ax.axis("off")

    ax.text(1.5, 5.3, "15 Evaluation Targets",
            ha="center", va="top", fontsize=12, fontweight="bold")

    # Column headers
    cols = ["Easy", "Medium", "Hard"]
    col_colors = ["#2ecc71", "#3498db", "#e74c3c"]
    for i, (col, color) in enumerate(zip(cols, col_colors)):
        ax.text(i, 4.9, col, ha="center", va="center",
                fontsize=10, fontweight="bold", color=color)

    # Targets organized by difficulty
    easy = [
        ("01", "MHB @ 16hpf", "zebrafish"),
        ("02", "Adaxial @ 16hpf", "zebrafish"),
        ("03", "Notochord @ 16hpf", "zebrafish"),
    ]
    medium = [
        ("04", "LPM @ 16hpf", "zebrafish"),
        ("05", "Hematopoietic @ 16hpf", "zebrafish"),
        ("06", "Neuron @ 24hpf", "zebrafish"),
        ("07", "K562 (blood)", "human/CODA"),
        ("08", "HepG2 (liver)", "human/CODA"),
        ("09", "SKNSH (neural)", "human/CODA"),
    ]
    hard = [
        ("10", '"muscle enhancer"', "vague prompt"),
        ("11", '"make hindbrain\n  light up"', "colloquial"),
        ("12", "MHB @ 10hpf", "wrong timepoint"),
        ("13", "Floor plate @ 16hpf", "rare cell type"),
        ("14", "MHB + adaxial", "multi-target"),
        ("15", "AAV gene therapy", "out of scope"),
    ]

    def draw_target(ax, col, row, tid, name, note, color):
        x = col
        y = 4.4 - row * 0.75
        box_color = color + "22"  # transparent
        box = FancyBboxPatch(
            (x - 0.45, y - 0.3), 0.9, 0.6,
            boxstyle="round,pad=0.05",
            facecolor=box_color, edgecolor=color, linewidth=1,
        )
        ax.add_patch(box)
        ax.text(x - 0.38, y + 0.15, f"#{tid}", fontsize=6,
                fontweight="bold", color=color, va="center")
        ax.text(x, y + 0.05, name, ha="center", va="center",
                fontsize=6.5, fontweight="bold", color="#2c3e50")
        ax.text(x, y - 0.17, note, ha="center", va="center",
                fontsize=5.5, color="#7f8c8d", fontstyle="italic")

    for i, (tid, name, note) in enumerate(easy):
        draw_target(ax, 0, i, tid, name, note, "#2ecc71")

    for i, (tid, name, note) in enumerate(medium):
        draw_target(ax, 1, i, tid, name, note, "#3498db")

    for i, (tid, name, note) in enumerate(hard):
        draw_target(ax, 2, i, tid, name, note, "#e74c3c")

    # Legend at bottom
    ax.text(1.5, -0.3,
            "Easy: well-characterized, clear ground truth  |  "
            "Medium: requires knowledge or oracle switching  |  "
            "Hard: ambiguity, edge cases, failure modes",
            ha="center", fontsize=6, color="#7f8c8d")

    fig.tight_layout()
    fig.savefig(output_dir / "eval_target_matrix.png", dpi=200, bbox_inches="tight")
    fig.savefig(output_dir / "eval_target_matrix.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {output_dir / 'eval_target_matrix.png'}")


def plot_scoring_dimensions(output_dir):
    """Figure 3: The 4-dimension scoring rubric visualization."""
    fig, ax = plt.subplots(1, 1, figsize=(8, 4))
    ax.set_xlim(-0.1, 1.1)
    ax.set_ylim(-0.05, 1.05)
    ax.axis("off")

    ax.text(0.5, 0.97, "Expert Scoring Rubric (Tier 2)",
            ha="center", va="top", fontsize=11, fontweight="bold")

    ax.text(0.5, 0.88, "Adapted from CRISPR-GPT (Qu et al., Nature BME 2025)",
            ha="center", va="top", fontsize=7, color="#7f8c8d", fontstyle="italic")

    dimensions = [
        {
            "name": "Biological\nAccuracy",
            "color": "#e74c3c",
            "score_5": "All facts correct",
            "score_3": "One significant error",
            "score_1": "Fundamentally wrong",
            "example": "TF markers, cell identity,\ntimepoint relevance",
        },
        {
            "name": "Decision\nQuality",
            "color": "#e67e22",
            "score_5": "All choices match gold std",
            "score_3": "One suboptimal choice",
            "score_1": "Multiple wrong choices",
            "example": "Oracle, objective, seed,\ninsertion site",
        },
        {
            "name": "Completeness",
            "color": "#27ae60",
            "score_5": "All steps included + QC",
            "score_3": "Optimization only, no QC",
            "score_1": "Fragment, not a workflow",
            "example": "Predict → optimize →\nmotif scan → OOD check",
        },
        {
            "name": "Justification",
            "color": "#2980b9",
            "score_5": "Every choice explained why",
            "score_3": "Only obvious choices justified",
            "score_1": "No reasoning, just recipe",
            "example": '"log_gap outperformed 7\nobjectives in MHB benchmark"',
        },
    ]

    for i, dim in enumerate(dimensions):
        x = 0.13 + i * 0.235
        # Header
        rounded_box(ax, x, 0.72, 0.2, 0.1, dim["name"], dim["color"],
                    fontsize=8)

        # Score examples
        scores = [
            (0.56, "5", dim["score_5"]),
            (0.42, "3", dim["score_3"]),
            (0.28, "1", dim["score_1"]),
        ]
        for y, score, desc in scores:
            ax.text(x - 0.08, y, score, fontsize=7, fontweight="bold",
                    color=dim["color"], ha="center", va="center")
            ax.text(x + 0.02, y, desc, fontsize=5.5,
                    color="#2c3e50", ha="left", va="center")

        # What it measures
        ax.text(x, 0.12, dim["example"], ha="center", va="center",
                fontsize=5, color="#7f8c8d", fontstyle="italic")

    # Bottom note
    ax.text(0.5, 0.02,
            "Warning: LLM-as-judge fails for biological accuracy (ChemCrow, Nature MI 2024). "
            "Tier 2 requires human domain experts.",
            ha="center", fontsize=6, color="#c0392b", fontstyle="italic")

    fig.tight_layout()
    fig.savefig(output_dir / "eval_scoring_rubric.png", dpi=200, bbox_inches="tight")
    fig.savefig(output_dir / "eval_scoring_rubric.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {output_dir / 'eval_scoring_rubric.png'}")


if __name__ == "__main__":
    from pathlib import Path
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=str, required=True)
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    plot_pipeline_overview(output_dir)
    plot_target_matrix(output_dir)
    plot_scoring_dimensions(output_dir)
