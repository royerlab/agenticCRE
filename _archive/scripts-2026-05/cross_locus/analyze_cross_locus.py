#!/usr/bin/env python3
"""
Cross-Locus ISM Analysis Script.

Reads metadata.json from all completed runs and generates:
1. Log-gap bar chart — grouped by seed, colored by locus (per cell type)
2. Seed rank stability — Spearman rank correlation between locus pairs
3. Convergence trajectories — log_gap vs round overlaid per seed across loci
4. Target/background decomposition — scatter plot
5. Summary table CSV — all 48 conditions

Usage:
    python analyze_cross_locus.py [--results_dir results/cross-locus]
"""

import argparse
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

LOCI = ["MHB_default", "pIGLET14a", "pIGLET24b"]
LOCUS_LABELS = {
    "MHB_default": "chr4 (MHB)",
    "pIGLET14a": "chr14 (pIGLET14a)",
    "pIGLET24b": "chr24 (pIGLET24b)",
}
LOCUS_COLORS = {
    "MHB_default": "#1f77b4",
    "pIGLET14a": "#ff7f0e",
    "pIGLET24b": "#2ca02c",
}
CELLTYPE_DIRS = {
    "MHB": "midbrain_hindbrain_boundary",
    "adaxial": "adaxial_cell",
}

# Existing chr4 (MHB_default) data from seed-exploration
CHR4_LOG_GAP_DIRS = {
    "MHB": "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-midbrain_hindbrain_boundary",
    "adaxial": "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-adaxial_cell",
}
CHR4_SIMPLE_DIRS = {
    "MHB": "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-mhb",
    "adaxial": "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-adaxial_cell",
}


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_all_results(results_dir: str, objective: str = "log_gap") -> pd.DataFrame:
    """Load results from pIGLET loci (new) + chr4 (existing seed-exploration data)."""
    records = []
    results_path = Path(results_dir)

    # --- Load new pIGLET results (metadata.json format) ---
    for celltype_name, celltype_dir in CELLTYPE_DIRS.items():
        celltype_path = results_path / celltype_dir
        if not celltype_path.exists():
            print(f"WARNING: {celltype_path} not found, skipping")
            continue

        for locus in ["pIGLET14a", "pIGLET24b"]:
            locus_path = celltype_path / locus
            if not locus_path.exists():
                print(f"WARNING: {locus_path} not found, skipping")
                continue

            for condition_dir in sorted(locus_path.iterdir()):
                if not condition_dir.is_dir():
                    continue
                metadata_file = condition_dir / "metadata.json"
                if not metadata_file.exists():
                    print(f"WARNING: {metadata_file} not found, skipping")
                    continue

                with open(metadata_file) as f:
                    meta = json.load(f)

                meta["celltype_label"] = celltype_name
                meta["locus"] = locus
                meta["locus_label"] = LOCUS_LABELS.get(locus, locus)
                records.append(meta)

    # --- Load existing chr4 (MHB_default) results ---
    if objective == "log_gap":
        chr4_dirs = CHR4_LOG_GAP_DIRS
    else:
        chr4_dirs = CHR4_SIMPLE_DIRS

    for celltype_name, chr4_dir in chr4_dirs.items():
        chr4_path = Path(chr4_dir)
        if not chr4_path.exists():
            print(f"WARNING: chr4 data not found at {chr4_path}, skipping")
            continue

        for condition_dir in sorted(chr4_path.iterdir()):
            if not condition_dir.is_dir() or condition_dir.name in ("logs", "figures"):
                continue

            if objective == "log_gap":
                # summary.json format (seed-exploration-log-gap)
                summary_file = condition_dir / "summary.json"
                if not summary_file.exists():
                    continue

                with open(summary_file) as f:
                    s = json.load(f)

                epsilon = s.get("ratio_epsilon", 0.1)
                target_mean = s["target_mean"]
                background_mean = s["background_mean"]
                log_gap = float(np.log(target_mean + epsilon) - np.log(background_mean + epsilon))
                traj_csv = condition_dir / "trajectory.csv"
                output_csv = str(traj_csv) if traj_csv.exists() else None

                records.append({
                    "condition_name": s.get("condition", condition_dir.name),
                    "target_celltype": s["target_celltype"],
                    "insertion_site": "MHB_default",
                    "timepoint": s["timepoint"],
                    "objective_mode": s["objective_mode"],
                    "seed": s.get("seed"),
                    "rounds_requested": s.get("rounds_requested", 100),
                    "rounds_completed": s["num_iterations"],
                    "converged": s["num_iterations"] < s.get("rounds_requested", 100),
                    "start_sequence": s.get("start_sequence"),
                    "best_sequence": s["best_sequence"],
                    "start_score": None,
                    "best_score": s["best_score"],
                    "improvement": None,
                    "target_mean": target_mean,
                    "background_mean": background_mean,
                    "log_gap": log_gap,
                    "log_gap_epsilon": epsilon,
                    "elapsed_seconds": s.get("elapsed_seconds"),
                    "output_csv": output_csv,
                    "celltype_label": celltype_name,
                    "locus": "MHB_default",
                    "locus_label": LOCUS_LABELS["MHB_default"],
                })
            else:
                # CSV-only format (seed-exploration simple specificity)
                csv_files = list(condition_dir.glob("evolved_promoter_*.csv"))
                if not csv_files:
                    continue
                csv_file = csv_files[0]
                traj = pd.read_csv(csv_file)
                last_row = traj.iloc[-1]

                target_mean = float(last_row["Target_Mean"])
                background_mean = float(last_row["Background_Mean"])
                specificity = float(last_row["Specificity"])
                epsilon = 0.1
                log_gap = float(np.log(target_mean + epsilon) - np.log(background_mean + epsilon))

                records.append({
                    "condition_name": condition_dir.name,
                    "target_celltype": None,
                    "insertion_site": "MHB_default",
                    "timepoint": "16hpf",
                    "objective_mode": "simple",
                    "seed": None,
                    "rounds_requested": 100,
                    "rounds_completed": int(last_row["Round"]),
                    "converged": int(last_row["Round"]) < 100,
                    "start_sequence": None,
                    "best_sequence": str(last_row["Current_Element"]),
                    "start_score": None,
                    "best_score": specificity,
                    "improvement": None,
                    "target_mean": target_mean,
                    "background_mean": background_mean,
                    "log_gap": log_gap,
                    "log_gap_epsilon": epsilon,
                    "elapsed_seconds": None,
                    "output_csv": str(csv_file),
                    "celltype_label": celltype_name,
                    "locus": "MHB_default",
                    "locus_label": LOCUS_LABELS["MHB_default"],
                })

        print(f"  Loaded chr4 {objective} data for {celltype_name}: "
              f"{sum(1 for r in records if r.get('locus') == 'MHB_default' and r.get('celltype_label') == celltype_name)} conditions")

    if not records:
        print("ERROR: No results found!")
        sys.exit(1)

    df = pd.DataFrame(records)
    print(f"Loaded {len(df)} total results across {df['celltype_label'].nunique()} cell types, "
          f"{df['locus'].nunique()} loci")
    return df


def load_trajectory(csv_path: str) -> pd.DataFrame:
    """Load optimization trajectory CSV."""
    if not os.path.exists(csv_path):
        return None
    df = pd.read_csv(csv_path)
    # Normalize column names to lowercase
    df.columns = df.columns.str.lower()
    return df


# ---------------------------------------------------------------------------
# Figure 1: Log-gap bar chart
# ---------------------------------------------------------------------------

def plot_log_gap_bars(df: pd.DataFrame, figures_dir: str):
    """Bar chart of final log_gap per seed, grouped by locus, per cell type."""
    celltypes = sorted(df["celltype_label"].unique())
    fig, axes = plt.subplots(1, len(celltypes), figsize=(8 * len(celltypes), 6), squeeze=False)

    for ax, ct in zip(axes[0], celltypes):
        ct_df = df[df["celltype_label"] == ct].copy()
        conditions = sorted(ct_df["condition_name"].unique())
        n_conditions = len(conditions)
        n_loci = len(LOCI)
        width = 0.25
        x = np.arange(n_conditions)

        for i, locus in enumerate(LOCI):
            locus_df = ct_df[ct_df["locus"] == locus].set_index("condition_name")
            vals = [locus_df.loc[c, "log_gap"] if c in locus_df.index else 0 for c in conditions]
            ax.bar(x + i * width, vals, width, label=LOCUS_LABELS[locus],
                   color=LOCUS_COLORS[locus], alpha=0.85)

        ax.set_xticks(x + width)
        ax.set_xticklabels(conditions, rotation=45, ha="right", fontsize=8)
        ax.set_ylabel("Log-gap (eps=0.1)")
        ax.set_title(f"{ct}")
        ax.legend(fontsize=8)
        ax.axhline(0, color="gray", linestyle="--", linewidth=0.5)

    fig.suptitle("Cross-Locus ISM: Final Log-Gap by Seed and Locus", fontsize=14, y=1.02)
    plt.tight_layout()
    out = os.path.join(figures_dir, "log_gap_bars.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


# ---------------------------------------------------------------------------
# Figure 2: Seed rank stability
# ---------------------------------------------------------------------------

def plot_rank_stability(df: pd.DataFrame, figures_dir: str):
    """Scatter plot of seed rank at chr4 vs pIGLET sites + Spearman rho."""
    celltypes = sorted(df["celltype_label"].unique())
    locus_pairs = [("MHB_default", "pIGLET14a"), ("MHB_default", "pIGLET24b"),
                   ("pIGLET14a", "pIGLET24b")]

    fig, axes = plt.subplots(len(celltypes), len(locus_pairs),
                              figsize=(5 * len(locus_pairs), 5 * len(celltypes)),
                              squeeze=False)

    for row, ct in enumerate(celltypes):
        ct_df = df[df["celltype_label"] == ct]

        for col, (loc_a, loc_b) in enumerate(locus_pairs):
            ax = axes[row][col]
            a_df = ct_df[ct_df["locus"] == loc_a][["condition_name", "log_gap"]].set_index("condition_name")
            b_df = ct_df[ct_df["locus"] == loc_b][["condition_name", "log_gap"]].set_index("condition_name")

            # Align on common conditions
            common = a_df.index.intersection(b_df.index)
            if len(common) < 3:
                ax.text(0.5, 0.5, "Insufficient data", ha="center", va="center",
                        transform=ax.transAxes)
                continue

            a_vals = a_df.loc[common, "log_gap"].values
            b_vals = b_df.loc[common, "log_gap"].values

            # Rank
            a_rank = stats.rankdata(a_vals)
            b_rank = stats.rankdata(b_vals)
            rho, pval = stats.spearmanr(a_vals, b_vals)

            ax.scatter(a_rank, b_rank, color="#333", s=50, zorder=3)
            # Label points
            for k, cond in enumerate(common):
                label = cond.replace("random_seed", "s").replace("endogenous_", "e:")
                ax.annotate(label, (a_rank[k], b_rank[k]), fontsize=7,
                            xytext=(4, 4), textcoords="offset points")

            # Diagonal
            lims = [0, max(a_rank.max(), b_rank.max()) + 1]
            ax.plot(lims, lims, "k--", alpha=0.3)
            ax.set_xlabel(f"Rank @ {LOCUS_LABELS[loc_a]}")
            ax.set_ylabel(f"Rank @ {LOCUS_LABELS[loc_b]}")
            ax.set_title(f"{ct}: rho={rho:.2f} (p={pval:.3f})")

    fig.suptitle("Cross-Locus Seed Rank Stability (Spearman)", fontsize=14, y=1.02)
    plt.tight_layout()
    out = os.path.join(figures_dir, "rank_stability.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


# ---------------------------------------------------------------------------
# Figure 3: Convergence trajectories
# ---------------------------------------------------------------------------

def plot_convergence(df: pd.DataFrame, figures_dir: str):
    """Log-gap vs round, overlaid for same seed across 3 loci."""
    celltypes = sorted(df["celltype_label"].unique())

    for ct in celltypes:
        ct_df = df[df["celltype_label"] == ct]
        conditions = sorted(ct_df["condition_name"].unique())

        # Layout: one subplot per condition
        ncols = min(4, len(conditions))
        nrows = int(np.ceil(len(conditions) / ncols))
        fig, axes = plt.subplots(nrows, ncols, figsize=(5 * ncols, 4 * nrows), squeeze=False)

        for idx, condition in enumerate(conditions):
            ax = axes[idx // ncols][idx % ncols]

            for locus in LOCI:
                row = ct_df[(ct_df["condition_name"] == condition) & (ct_df["locus"] == locus)]
                if len(row) == 0:
                    continue
                csv_path = row.iloc[0].get("output_csv")
                if csv_path is None or not os.path.exists(csv_path):
                    continue

                traj = load_trajectory(csv_path)
                if traj is None:
                    continue

                # Compute log_gap per round from trajectory
                epsilon = 0.1
                if "target_mean" in traj.columns and "background_mean" in traj.columns:
                    lg = np.log(traj["target_mean"] + epsilon) - np.log(traj["background_mean"] + epsilon)
                    rounds = traj["round"] if "round" in traj.columns else range(len(lg))
                    ax.plot(rounds, lg, label=LOCUS_LABELS[locus], color=LOCUS_COLORS[locus],
                            linewidth=1.5)

            ax.set_title(condition.replace("random_seed", "seed=").replace("endogenous_", "endo:"),
                         fontsize=9)
            ax.set_xlabel("Round")
            ax.set_ylabel("Log-gap")
            if idx == 0:
                ax.legend(fontsize=7)

        # Hide empty subplots
        for idx in range(len(conditions), nrows * ncols):
            axes[idx // ncols][idx % ncols].set_visible(False)

        fig.suptitle(f"Convergence Trajectories: {ct}", fontsize=14, y=1.02)
        plt.tight_layout()
        out = os.path.join(figures_dir, f"convergence_{ct.lower()}.png")
        fig.savefig(out, dpi=150, bbox_inches="tight")
        plt.close(fig)
        print(f"  Saved: {out}")


# ---------------------------------------------------------------------------
# Figure 4: Target/background decomposition
# ---------------------------------------------------------------------------

def plot_target_background(df: pd.DataFrame, figures_dir: str):
    """Scatter: x=target_mean, y=background_mean, colored by locus."""
    celltypes = sorted(df["celltype_label"].unique())
    fig, axes = plt.subplots(1, len(celltypes), figsize=(7 * len(celltypes), 6), squeeze=False)

    for ax, ct in zip(axes[0], celltypes):
        ct_df = df[df["celltype_label"] == ct]

        for locus in LOCI:
            loc_df = ct_df[ct_df["locus"] == locus]
            ax.scatter(loc_df["background_mean"], loc_df["target_mean"],
                       label=LOCUS_LABELS[locus], color=LOCUS_COLORS[locus],
                       s=60, alpha=0.8, edgecolors="white", linewidth=0.5)

        # Diagonal line (equal target/background)
        lims = [0, max(ct_df["target_mean"].max(), ct_df["background_mean"].max()) * 1.1]
        ax.plot(lims, lims, "k--", alpha=0.3, label="target = background")

        ax.set_xlabel("Background mean expression")
        ax.set_ylabel("Target mean expression")
        ax.set_title(f"{ct}")
        ax.legend(fontsize=8)

    fig.suptitle("Target vs Background Expression by Locus", fontsize=14, y=1.02)
    plt.tight_layout()
    out = os.path.join(figures_dir, "target_background.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


# ---------------------------------------------------------------------------
# Summary table
# ---------------------------------------------------------------------------

def write_summary_table(df: pd.DataFrame, results_dir: str):
    """Write summary CSV with all conditions."""
    cols = [
        "celltype_label", "locus", "locus_label", "condition_name",
        "seed", "insertion_site", "objective_mode",
        "best_score", "start_score", "improvement",
        "target_mean", "background_mean", "log_gap",
        "rounds_completed", "converged", "elapsed_seconds",
    ]
    available_cols = [c for c in cols if c in df.columns]
    summary = df[available_cols].sort_values(["celltype_label", "condition_name", "locus"])

    out = os.path.join(results_dir, "cross_locus_summary.csv")
    summary.to_csv(out, index=False)
    print(f"  Saved: {out}")

    # Print key stats
    print("\n--- Summary Statistics ---")
    for ct in sorted(df["celltype_label"].unique()):
        ct_df = df[df["celltype_label"] == ct]
        print(f"\n{ct}:")
        for locus in LOCI:
            loc_df = ct_df[ct_df["locus"] == locus]
            if len(loc_df) == 0:
                continue
            lg = loc_df["log_gap"]
            print(f"  {LOCUS_LABELS[locus]:25s}: n={len(loc_df)}, "
                  f"log_gap={lg.mean():.3f} +/- {lg.std():.3f} "
                  f"[{lg.min():.3f}, {lg.max():.3f}]")

    # Cross-locus Spearman correlations
    print("\n--- Spearman Rank Correlations ---")
    for ct in sorted(df["celltype_label"].unique()):
        ct_df = df[df["celltype_label"] == ct]
        for loc_a, loc_b in [("MHB_default", "pIGLET14a"), ("MHB_default", "pIGLET24b"),
                              ("pIGLET14a", "pIGLET24b")]:
            a = ct_df[ct_df["locus"] == loc_a].set_index("condition_name")["log_gap"]
            b = ct_df[ct_df["locus"] == loc_b].set_index("condition_name")["log_gap"]
            common = a.index.intersection(b.index)
            if len(common) >= 3:
                rho, pval = stats.spearmanr(a[common], b[common])
                print(f"  {ct}: {LOCUS_LABELS[loc_a]} vs {LOCUS_LABELS[loc_b]}: "
                      f"rho={rho:.3f}, p={pval:.4f}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Cross-Locus ISM Analysis")
    parser.add_argument("--results_dir",
                        default="/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus",
                        help="Root results directory")
    parser.add_argument("--objective", default="log_gap", choices=["log_gap", "simple"],
                        help="Objective function used (determines which chr4 data to load)")
    args = parser.parse_args()

    print(f"Loading results (objective={args.objective})...")
    df = load_all_results(args.results_dir, objective=args.objective)

    figures_dir = os.path.join(args.results_dir, "figures")
    os.makedirs(figures_dir, exist_ok=True)

    print("\nGenerating figures...")
    plot_log_gap_bars(df, figures_dir)
    plot_rank_stability(df, figures_dir)
    plot_convergence(df, figures_dir)
    plot_target_background(df, figures_dir)

    print("\nWriting summary table...")
    write_summary_table(df, args.results_dir)

    print("\nDone!")


if __name__ == "__main__":
    main()
