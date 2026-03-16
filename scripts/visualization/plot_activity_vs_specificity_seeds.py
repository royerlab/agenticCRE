#!/usr/bin/env python
"""Scatter plot: target activity vs specificity for all MHB seed exploration results.

Overlays results from two ISM objective functions:
  - simple-gap (target - offtarget)
  - log-gap    (log(target+eps) - log(offtarget+eps))

Two panels measure final outcomes:
  1. y-axis = simple gap
  2. y-axis = log-gap

Points colored by seed type (random vs endogenous), shaped by objective function.
"""

import glob
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# ── Paths ────────────────────────────────────────────────────────────────────
# Simple-gap objective results (main repo)
SIMPLEGAP_ROUND1 = "results/seed-exploration-mhb"
SIMPLEGAP_EXTENDED = "results/seed-exploration-midbrain_hindbrain_boundary-extended-seeds"

# Log-gap objective results (obj-functions worktree)
OBJ_FUNC_BASE = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-obj-functions"
LOGGAP_MHB = os.path.join(OBJ_FUNC_BASE, "results/seed-exploration-log-gap-midbrain_hindbrain_boundary")

OUT_DIR = os.path.join(SIMPLEGAP_ROUND1, "figures")
os.makedirs(OUT_DIR, exist_ok=True)

EPS = 1e-2  # epsilon for log-gap metric


def load_final_row(csv_path, condition_name):
    """Load the last round from a trajectory CSV. Handles both column name conventions."""
    df = pd.read_csv(csv_path)
    final = df.iloc[-1]
    # Handle uppercase (simple-gap runs) vs lowercase (log-gap runs) columns
    target_col = "Target_Mean" if "Target_Mean" in df.columns else "target_mean"
    bg_col = "Background_Mean" if "Background_Mean" in df.columns else "background_mean"
    round_col = "Round" if "Round" in df.columns else "round"
    return {
        "condition": condition_name,
        "target": final[target_col],
        "offtarget": final[bg_col],
        "round": final[round_col],
    }


def collect_seeds(results_dirs, objective_label):
    """Collect final-round data from a list of result directories."""
    records = []
    for results_dir in results_dirs:
        if not os.path.isdir(results_dir):
            print(f"  Warning: {results_dir} not found, skipping")
            continue
        for condition_dir in sorted(os.listdir(results_dir)):
            full_path = os.path.join(results_dir, condition_dir)
            if not os.path.isdir(full_path) or condition_dir in ("figures", "logs"):
                continue
            csvs = glob.glob(os.path.join(full_path, "*.csv"))
            if not csvs:
                continue
            rec = load_final_row(csvs[0], condition_dir)
            rec["type"] = "endogenous" if condition_dir.startswith("endogenous") else "random"
            rec["objective"] = objective_label
            records.append(rec)
    return records


def collect_all():
    """Collect from both objective functions and compute metrics."""
    records = []
    print("Loading simple-gap objective seeds...")
    records += collect_seeds([SIMPLEGAP_ROUND1, SIMPLEGAP_EXTENDED], "simple-gap")
    print("Loading log-gap objective seeds...")
    records += collect_seeds([LOGGAP_MHB], "log-gap")

    df = pd.DataFrame(records)
    df["specificity_gap"] = df["target"] - df["offtarget"]
    df["specificity_loggap"] = np.log(df["target"] + EPS) - np.log(df["offtarget"] + EPS)
    return df


def make_label(row):
    """Short label for each point."""
    name = row["condition"]
    if name.startswith("endogenous_"):
        return name.replace("endogenous_", "")
    elif name.startswith("random_"):
        return name.replace("random_", "s=").replace("seed", "")
    return name


def plot_scatter(df, specificity_col, ylabel, title_suffix, filename):
    """Scatter plot with 4 groups: {random,endogenous} x {simple-gap,log-gap}."""
    fig, ax = plt.subplots(figsize=(9, 6.5))

    # Color = seed type, marker = objective
    style = {
        ("random", "simple-gap"):     {"color": "#1f77b4", "marker": "o", "facecolors": "#1f77b4"},
        ("endogenous", "simple-gap"):  {"color": "#d62728", "marker": "o", "facecolors": "#d62728"},
        ("random", "log-gap"):        {"color": "#1f77b4", "marker": "D", "facecolors": "none"},
        ("endogenous", "log-gap"):     {"color": "#d62728", "marker": "D", "facecolors": "none"},
    }

    for (seed_type, obj), sty in style.items():
        mask = (df["type"] == seed_type) & (df["objective"] == obj)
        sub = df[mask]
        if len(sub) == 0:
            continue
        is_open = sty["facecolors"] == "none"
        ax.scatter(
            sub["target"],
            sub[specificity_col],
            c=sty["facecolors"] if not is_open else "none",
            edgecolors=sty["color"],
            marker=sty["marker"],
            s=90,
            linewidths=1.8 if is_open else 0.5,
            label=f"{seed_type} / {obj} ({len(sub)})",
            zorder=3,
        )

    # Annotate
    for _, row in df.iterrows():
        label = make_label(row)
        ax.annotate(
            label,
            (row["target"], row[specificity_col]),
            textcoords="offset points",
            xytext=(6, 4),
            fontsize=6.5,
            alpha=0.7,
        )

    ax.set_xlabel("Target Activity (MHB 16hpf)", fontsize=12)
    ax.set_ylabel(ylabel, fontsize=12)
    ax.set_title(f"MHB Seeds: Target Activity vs {title_suffix}\n"
                 f"(filled circle = simple-gap obj, open diamond = log-gap obj)",
                 fontsize=12)
    ax.legend(fontsize=9.5, framealpha=0.9, loc="best")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()

    out_path = os.path.join(OUT_DIR, filename)
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    print(f"Saved: {out_path}")
    plt.close(fig)


def main():
    df = collect_all()
    for obj in ["simple-gap", "log-gap"]:
        sub = df[df["objective"] == obj]
        n_rand = (sub["type"] == "random").sum()
        n_endo = (sub["type"] == "endogenous").sum()
        print(f"\n{obj}: {len(sub)} seeds ({n_rand} random, {n_endo} endogenous)")

    print("\n" + df[["condition", "type", "objective", "target", "offtarget",
                      "specificity_gap", "specificity_loggap"]].to_string(index=False))

    plot_scatter(
        df,
        specificity_col="specificity_gap",
        ylabel="Specificity (target - offtarget)",
        title_suffix="Simple Gap Metric",
        filename="07_activity_vs_specificity_gap.png",
    )

    plot_scatter(
        df,
        specificity_col="specificity_loggap",
        ylabel=f"Specificity  log(target+{EPS}) - log(offtarget+{EPS})",
        title_suffix="Log-Gap Metric",
        filename="08_activity_vs_specificity_loggap.png",
    )


if __name__ == "__main__":
    main()
