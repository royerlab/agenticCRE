#!/usr/bin/env python3
"""
*** DEPRECATED -- NOT THE PUBLICATION RENDERER. DO NOT USE FOR SI-7. ***

    The manuscript figure is produced by
        scripts/visualization/publication/plot_si7_plan_quality.py
    which is style-verified, asserts its ground truth before rendering, and
    emits vector PDF + SVG. Use that. This script is retained only because
    docs/manuscript/si-component-map-2026-08-03.md (lines 313, 444) designates
    its command, and removing it would strand that reference.

    Two independent reasons not to trust this script's numbers:

    1. It counted unscoreable cells as failures. The score columns take the
       literal value "n/a", which is in pandas' DEFAULT NA sentinel list, so the
       plain `pd.read_csv` on line ~143 turned those 5 cells into NaN. The guard
       on line ~46, `~df[dim].isin(["n/a", "error"])`, then failed to exclude
       them -- they were no longer the *string* "n/a" -- so they stayed in the
       denominator and were scored as wrong. Fixed 2026-08-11 by reading with
       keep_default_na=False, but the two scripts still differ in styling and
       only plot_si7_plan_quality.py checks its own output.

    2. It renders `oracle_score` as "Oracle" accuracy. Before 2026-08-11 that
       column also carried the behavioural verdict for targets 10/11/12/14/15,
       so any figure made from an older CSV pools two different measurements
       into one bar. Regenerate the CSV with scripts/evaluation/score_plans.py
       before plotting anything from it.

    It also uses RdYlGn (not colourblind-safe) and rasterises its heatmap.

    Background: docs/superpowers/specs/2026-08-11-si7-respec-design.md

Generate Figure 3A: Agent plan quality evaluation results.

Produces plots from Tier 1 + Tier 2 evaluation scores.

Usage:
    python plot_eval_results.py \
        --tier1 results/eval_plan_quality/tier1_scores.csv \
        --metrics results/eval_plan_quality/eval_metrics.json \
        --output-dir results/eval_plan_quality/figures/
"""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


AXIS_LABEL_SIZE = 8
TICK_LABEL_SIZE = 6
TITLE_SIZE = 9


def plot_tier1_accuracy(tier1_df: pd.DataFrame, output_dir: Path):
    """Plot decision accuracy per dimension, grouped by difficulty."""
    dimensions = ["oracle_score", "objective_score", "seed_strategy_score"]
    dim_labels = ["Oracle", "Objective", "Seed Strategy"]
    difficulties = ["easy", "medium", "hard"]
    diff_colors = {"easy": "#2ecc71", "medium": "#3498db", "hard": "#e74c3c"}

    fig, ax = plt.subplots(1, 1, figsize=(6, 4))

    x = np.arange(len(dimensions))
    width = 0.25

    for i, diff in enumerate(difficulties):
        accuracies = []
        for dim in dimensions:
            diff_df = tier1_df[tier1_df["difficulty"] == diff]
            valid = diff_df[~diff_df[dim].isin(["n/a", "error"])][dim]
            if len(valid) > 0:
                correct = ((valid == "correct") | (valid == "acceptable")).sum()
                accuracies.append(correct / len(valid) * 100)
            else:
                accuracies.append(0)

        offset = (i - 1) * width
        bars = ax.bar(x + offset, accuracies, width, label=diff,
                      color=diff_colors[diff], alpha=0.8)
        # Value labels
        for bar, acc in zip(bars, accuracies):
            if acc > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1,
                        f"{acc:.0f}%", ha="center", va="bottom", fontsize=5)

    ax.set_xlabel("Decision Dimension", fontsize=AXIS_LABEL_SIZE)
    ax.set_ylabel("Accuracy (%)", fontsize=AXIS_LABEL_SIZE)
    ax.set_title("Agent Decision Accuracy by Difficulty", fontsize=TITLE_SIZE, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(dim_labels, fontsize=TICK_LABEL_SIZE)
    ax.tick_params(axis="y", labelsize=TICK_LABEL_SIZE)
    ax.set_ylim(0, 115)
    ax.legend(fontsize=TICK_LABEL_SIZE, frameon=False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout()
    fig.savefig(output_dir / "fig3a_decision_accuracy.png", dpi=200, bbox_inches="tight")
    fig.savefig(output_dir / "fig3a_decision_accuracy.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {output_dir / 'fig3a_decision_accuracy.png'}")


def plot_per_target_heatmap(tier1_df: pd.DataFrame, output_dir: Path):
    """Plot per-target heatmap of decision correctness."""
    dimensions = ["oracle_score", "objective_score", "seed_strategy_score"]
    dim_labels = ["Oracle", "Objective", "Seed"]

    # Map scores to numeric
    score_map = {"correct": 2, "acceptable": 1, "wrong": 0, "missing": -1, "n/a": np.nan, "error": np.nan}

    matrix = []
    labels = []
    for _, row in tier1_df.iterrows():
        values = [score_map.get(row[dim], np.nan) for dim in dimensions]
        matrix.append(values)
        labels.append(f"{row['target_id']} ({row['difficulty'][0].upper()})")

    matrix = np.array(matrix, dtype=float)

    fig, ax = plt.subplots(1, 1, figsize=(4, 6))
    cmap = plt.cm.RdYlGn
    cmap.set_bad(color="lightgray")

    im = ax.imshow(matrix, cmap=cmap, aspect="auto", vmin=-1, vmax=2)

    ax.set_xticks(range(len(dim_labels)))
    ax.set_xticklabels(dim_labels, fontsize=TICK_LABEL_SIZE)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=TICK_LABEL_SIZE)
    ax.set_title("Per-Target Decision Correctness", fontsize=TITLE_SIZE, fontweight="bold")

    # Annotate cells
    for i in range(len(labels)):
        for j in range(len(dim_labels)):
            val = matrix[i, j]
            if np.isnan(val):
                text = "n/a"
            elif val == 2:
                text = "correct"
            elif val == 1:
                text = "ok"
            elif val == 0:
                text = "wrong"
            else:
                text = "miss"
            ax.text(j, i, text, ha="center", va="center", fontsize=5,
                    color="white" if val in (0, 2) else "black")

    fig.tight_layout()
    fig.savefig(output_dir / "fig3a_target_heatmap.png", dpi=200, bbox_inches="tight")
    fig.savefig(output_dir / "fig3a_target_heatmap.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {output_dir / 'fig3a_target_heatmap.png'}")


def main():
    parser = argparse.ArgumentParser(description="Plot evaluation results")
    parser.add_argument("--tier1", type=str, required=True)
    parser.add_argument("--metrics", type=str, default=None)
    parser.add_argument("--output-dir", type=str, required=True)
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(
        "\n*** DEPRECATED: this is NOT the SI-7 publication renderer. ***\n"
        "    Use scripts/visualization/publication/plot_si7_plan_quality.py.\n"
        "    See this file's module docstring for why these panels are not\n"
        "    trustworthy (RdYlGn, no ground-truth assertions, rasterised grid).\n"
    )

    # keep_default_na=False is MANDATORY: "n/a" is a pandas default NA sentinel,
    # so a plain read turns unscoreable cells into NaN, which then survive the
    # isin(["n/a"]) guard in plot_tier1_accuracy and are counted as failures.
    # dtype=str preserves the zero-padded target ids 01..09.
    tier1_df = pd.read_csv(
        args.tier1, keep_default_na=False, dtype={"target_id": str}
    )

    plot_tier1_accuracy(tier1_df, output_dir)
    plot_per_target_heatmap(tier1_df, output_dir)


if __name__ == "__main__":
    main()
