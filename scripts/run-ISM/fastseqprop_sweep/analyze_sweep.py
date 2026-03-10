#!/usr/bin/env python3
"""
Analyze FastSeqProp hyperparameter sweep results.

Discovers completed config_XX/summary.json files, builds a ranking table,
and generates figures for comparing configurations.

Outputs (in results/fastseqprop_sweep/):
  - sweep_summary.csv            — one row per config with all params + metrics
  - sweep_ranking.png            — bar chart of all configs ranked by score
  - sweep_heatmap_lr_vs_anneal.png — heatmap for core 4x4 grid (configs 0-15)
  - sweep_trajectory_top5.png    — trajectory overlays for top 5 configs

Usage:
    python scripts/run-ISM/fastseqprop_sweep/analyze_sweep.py
    python scripts/run-ISM/fastseqprop_sweep/analyze_sweep.py --results-dir results/fastseqprop_sweep
"""

import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# ISM baseline for adaxial cell (from results/adaxial_log_gap)
ISM_BASELINE_SCORE = 2.832

# Color scheme
CMAP_HEATMAP = "YlOrRd"
COLOR_ISM = "#E53935"
COLOR_FSP = "#2196F3"


def parse_args():
    parser = argparse.ArgumentParser(description="Analyze FastSeqProp sweep results")
    parser.add_argument(
        "--results-dir",
        default=None,
        help="Results directory (default: auto-detect repo_root/results/fastseqprop_sweep)",
    )
    return parser.parse_args()


def discover_results(results_dir: Path) -> list[dict]:
    """Find all completed config directories with summary.json."""
    summaries = []
    for config_dir in sorted(results_dir.glob("config_*")):
        summary_path = config_dir / "summary.json"
        if summary_path.exists():
            with open(summary_path) as f:
                data = json.load(f)
            data["_config_dir"] = str(config_dir)
            summaries.append(data)
    return summaries


def build_dataframe(summaries: list[dict]) -> pd.DataFrame:
    """Build a flat DataFrame from summary dicts."""
    rows = []
    for s in summaries:
        hp = s.get("hyperparams", {})
        rows.append({
            "config_id": s.get("config_id", -1),
            "label": s.get("label", ""),
            "learning_rate": hp.get("learning_rate"),
            "temperature_anneal": hp.get("temperature_anneal"),
            "entropy_weight": hp.get("entropy_weight"),
            "logit_normalization": hp.get("logit_normalization"),
            "max_iterations": hp.get("max_iterations"),
            "best_score": s.get("best_score"),
            "best_step": s.get("best_step"),
            "target_mean": s.get("target_mean"),
            "background_mean": s.get("background_mean"),
            "n_edits": s.get("n_edits"),
            "wall_time_seconds": s.get("wall_time_seconds"),
            "num_eval_steps": s.get("num_eval_steps"),
            "_config_dir": s.get("_config_dir"),
        })
    df = pd.DataFrame(rows)
    if len(df) > 0:
        df = df.sort_values("config_id").reset_index(drop=True)
    return df


def plot_ranking(df: pd.DataFrame, output_path: Path):
    """Bar chart of all configs ranked by best_score."""
    df_sorted = df.sort_values("best_score", ascending=False).reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(14, 7))
    colors = [COLOR_FSP] * len(df_sorted)

    bars = ax.barh(
        range(len(df_sorted)),
        df_sorted["best_score"],
        color=colors,
        edgecolor="white",
        linewidth=0.5,
    )

    # Mark the ISM baseline
    ax.axvline(x=ISM_BASELINE_SCORE, color=COLOR_ISM, linestyle="--", linewidth=2,
               label=f"ISM baseline ({ISM_BASELINE_SCORE:.3f})")

    # Labels
    labels = []
    for _, row in df_sorted.iterrows():
        cid = int(row["config_id"])
        label = row["label"]
        score = row["best_score"]
        labels.append(f"[{cid:2d}] {label}")

    ax.set_yticks(range(len(df_sorted)))
    ax.set_yticklabels(labels, fontsize=7, fontfamily="monospace")
    ax.invert_yaxis()

    ax.set_xlabel("Best log_gap Score", fontsize=12)
    ax.set_title("FastSeqProp Sweep: All Configs Ranked by Score\n(adaxial cell @ 16hpf, 1000 iterations)", fontsize=13)
    ax.legend(loc="lower right", fontsize=10)

    # Score annotations
    for i, (_, row) in enumerate(df_sorted.iterrows()):
        ax.text(row["best_score"] + 0.02, i, f"{row['best_score']:.3f}",
                va="center", fontsize=7)

    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {output_path}")


def plot_heatmap(df: pd.DataFrame, output_path: Path):
    """Heatmap of best_score for core 4x4 grid (configs 0-15)."""
    df_core = df[df["config_id"].between(0, 15)].copy()
    if len(df_core) == 0:
        print("  Skipping heatmap: no core grid configs found")
        return

    lr_vals = sorted(df_core["learning_rate"].unique())
    anneal_vals = sorted(df_core["temperature_anneal"].unique())

    grid = np.full((len(lr_vals), len(anneal_vals)), np.nan)
    for _, row in df_core.iterrows():
        i = lr_vals.index(row["learning_rate"])
        j = anneal_vals.index(row["temperature_anneal"])
        grid[i, j] = row["best_score"]

    fig, ax = plt.subplots(figsize=(8, 6))
    im = ax.imshow(grid, cmap=CMAP_HEATMAP, aspect="auto", origin="lower")

    # Annotate cells
    for i in range(len(lr_vals)):
        for j in range(len(anneal_vals)):
            val = grid[i, j]
            if not np.isnan(val):
                text_color = "white" if val > np.nanmedian(grid) else "black"
                ax.text(j, i, f"{val:.3f}", ha="center", va="center",
                        fontsize=11, fontweight="bold", color=text_color)

    ax.set_xticks(range(len(anneal_vals)))
    ax.set_xticklabels([str(v) for v in anneal_vals], fontsize=10)
    ax.set_yticks(range(len(lr_vals)))
    ax.set_yticklabels([str(v) for v in lr_vals], fontsize=10)
    ax.set_xlabel("Temperature Anneal Rate", fontsize=12)
    ax.set_ylabel("Learning Rate", fontsize=12)
    ax.set_title(
        f"FastSeqProp Sweep: LR vs Anneal Rate\n"
        f"(entropy=0.01, logit_norm=True, ISM baseline={ISM_BASELINE_SCORE:.3f})",
        fontsize=13,
    )

    cbar = fig.colorbar(im, ax=ax, label="Best log_gap Score")

    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {output_path}")


def plot_trajectories_top5(df: pd.DataFrame, results_dir: Path, output_path: Path):
    """Overlay trajectory curves for top 5 configs."""
    df_top = df.nlargest(5, "best_score")

    fig, ax = plt.subplots(figsize=(10, 6))
    colors = plt.cm.tab10(np.linspace(0, 0.5, 5))

    for idx, (_, row) in enumerate(df_top.iterrows()):
        traj_path = Path(row["_config_dir"]) / "trajectory.csv"
        if not traj_path.exists():
            continue

        traj = pd.read_csv(traj_path)

        # Find the score column (actual output uses 'hard_score')
        score_col = None
        for candidate in ["hard_score", "best_score", "score", "specificity_score"]:
            if candidate in traj.columns:
                score_col = candidate
                break

        step_col = None
        for candidate in ["step", "iteration", "eval_step"]:
            if candidate in traj.columns:
                step_col = candidate
                break

        if score_col is None or step_col is None:
            print(f"  Warning: Could not find score/step columns in {traj_path}")
            print(f"  Available columns: {list(traj.columns)}")
            continue

        cid = int(row["config_id"])
        label = f"[{cid}] {row['label']} ({row['best_score']:.3f})"
        ax.plot(traj[step_col], traj[score_col], color=colors[idx],
                linewidth=2, label=label, alpha=0.85)

    # ISM baseline
    ax.axhline(y=ISM_BASELINE_SCORE, color=COLOR_ISM, linestyle="--", linewidth=2,
               label=f"ISM baseline ({ISM_BASELINE_SCORE:.3f})")

    ax.set_xlabel("Step", fontsize=12)
    ax.set_ylabel("log_gap Score", fontsize=12)
    ax.set_title("FastSeqProp Sweep: Top 5 Trajectories\n(adaxial cell @ 16hpf)", fontsize=13)
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {output_path}")


def print_summary(df: pd.DataFrame):
    """Print ranked summary to console."""
    df_ranked = df.sort_values("best_score", ascending=False).reset_index(drop=True)

    print()
    print("=" * 100)
    print("FASTSEQPROP HYPERPARAMETER SWEEP — RESULTS")
    print("=" * 100)
    print(f"  Completed configs: {len(df)}/28")
    print(f"  ISM baseline (adaxial): {ISM_BASELINE_SCORE:.3f}")
    print()

    # Top 10
    print("TOP 10 CONFIGURATIONS:")
    print("-" * 100)
    print(f"{'Rank':>4}  {'ID':>3}  {'Label':<45}  {'Score':>7}  {'Step':>5}  {'Edits':>5}  {'Time':>6}")
    print("-" * 100)

    for rank, (_, row) in enumerate(df_ranked.head(10).iterrows(), 1):
        wall = row['wall_time_seconds']
        time_str = f"{wall/60:.1f}m" if pd.notna(wall) else "N/A"
        print(
            f"{rank:>4}  {int(row['config_id']):>3}  {row['label']:<45}  "
            f"{row['best_score']:>7.3f}  {int(row['best_step']):>5}  "
            f"{int(row['n_edits']):>5}  {time_str:>6}"
        )

    print("-" * 100)
    print()

    # Gap analysis
    best_fsp = df_ranked.iloc[0]["best_score"]
    gap = ISM_BASELINE_SCORE - best_fsp
    pct = (best_fsp / ISM_BASELINE_SCORE) * 100

    print(f"Best FSP score:    {best_fsp:.3f}")
    print(f"ISM baseline:      {ISM_BASELINE_SCORE:.3f}")
    print(f"Gap:               {gap:.3f} ({pct:.1f}% of ISM)")
    print()

    if best_fsp > 2.0:
        print(">>> PROMISING: Best FSP > 2.0 — hyperparameter tuning helps significantly")
    elif best_fsp > 1.8:
        print(">>> MARGINAL: Best FSP ≈ 1.8 — minimal improvement over defaults")
    else:
        print(">>> LOCAL OPTIMA: All configs plateau below 1.8 — algorithmic changes needed")
    print()

    # Internal control check
    baseline_row = df[df["config_id"] == 5]
    if len(baseline_row) > 0:
        ctrl_score = baseline_row.iloc[0]["best_score"]
        print(f"Internal control (config 5): {ctrl_score:.3f}  (expected ≈1.779)")
        if abs(ctrl_score - 1.779) > 0.3:
            print("  WARNING: Control deviates significantly from expected value!")
    else:
        print("Internal control (config 5): NOT FOUND")

    print("=" * 100)


def main():
    args = parse_args()

    if args.results_dir:
        results_dir = Path(args.results_dir)
    else:
        # Auto-detect
        repo_root = Path(__file__).parent.parent.parent.parent
        results_dir = repo_root / "results" / "fastseqprop_sweep"

    if not results_dir.exists():
        print(f"ERROR: Results directory not found: {results_dir}")
        sys.exit(1)

    print(f"Scanning: {results_dir}")

    # Discover and load results
    summaries = discover_results(results_dir)
    if len(summaries) == 0:
        print("ERROR: No completed configs found (no summary.json files)")
        sys.exit(1)

    print(f"Found {len(summaries)} completed configs")

    df = build_dataframe(summaries)

    # Save CSV
    csv_path = results_dir / "sweep_summary.csv"
    df_save = df.drop(columns=["_config_dir"])
    df_save.to_csv(csv_path, index=False)
    print(f"  Saved: {csv_path}")

    # Generate figures
    print()
    print("Generating figures...")
    plot_ranking(df, results_dir / "sweep_ranking.png")
    plot_heatmap(df, results_dir / "sweep_heatmap_lr_vs_anneal.png")
    plot_trajectories_top5(df, results_dir, results_dir / "sweep_trajectory_top5.png")

    # Print console summary
    print_summary(df)


if __name__ == "__main__":
    main()
