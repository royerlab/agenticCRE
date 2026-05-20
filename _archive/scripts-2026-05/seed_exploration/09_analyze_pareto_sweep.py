#!/usr/bin/env python3
"""
Analyze Pareto sweep results: 20 seeds × 4 objectives = 80 conditions.

Loads all CSVs from the sweep, evaluates every final sequence on ALL metrics
regardless of which objective was used during optimization, and produces
paper-ready Pareto front figures.

Generates:
  1. Pareto front: Target vs Log-gap (colored by objective)
  2. Pareto front: Target vs Gap (colored by objective)
  3. Objective comparison: final metric distributions by objective
  4. Trajectory density: all 8000 points in Target × Log-gap space
  5. Per-objective trajectory paths in Target × Background space
  6. Seed consistency: does the same seed land in the same region across objectives?

Usage:
    python scripts/seed_exploration/09_analyze_pareto_sweep.py

    # Custom results dir
    python scripts/seed_exploration/09_analyze_pareto_sweep.py \
        --results-dir results/pareto-sweep-midbrain_hindbrain_boundary

    # Check progress of running jobs
    python scripts/seed_exploration/09_analyze_pareto_sweep.py --progress
"""

import argparse
import os
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

OBJECTIVE_META = {
    "simple": {
        "label": "Gap (T - B)",
        "color": "#2196F3",
        "marker": "o",
    },
    "log_gap_eps01": {
        "label": "Log-gap (ε=0.1)",
        "color": "#4CAF50",
        "marker": "s",
    },
    "log_gap_eps001": {
        "label": "Log-gap (ε=0.01)",
        "color": "#FF9800",
        "marker": "D",
    },
    "target_only": {
        "label": "Target only",
        "color": "#E53935",
        "marker": "^",
    },
}

DEFAULT_RESULTS_DIR = "results/pareto-sweep-midbrain_hindbrain_boundary"


def parse_args():
    parser = argparse.ArgumentParser(description="Analyze Pareto sweep results")
    parser.add_argument("--results-dir", default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--output-dir", default=None,
                        help="Output dir for figures (default: {results-dir}/figures)")
    parser.add_argument("--progress", action="store_true",
                        help="Just report completion progress, don't generate figures")
    parser.add_argument("--repo-root", default=None)
    return parser.parse_args()


def find_repo_root():
    path = Path(__file__).resolve()
    for parent in [path] + list(path.parents):
        if (parent / ".git").exists():
            return parent
    return Path.cwd()


def discover_results(results_dir):
    """Discover all completed CSV results from the sweep."""
    results = []
    results_path = Path(results_dir)

    if not results_path.exists():
        print(f"ERROR: Results directory not found: {results_dir}")
        return results

    for obj_dir in sorted(results_path.iterdir()):
        if not obj_dir.is_dir() or obj_dir.name in ("logs", "figures"):
            continue

        obj_name = obj_dir.name

        for seed_dir in sorted(obj_dir.iterdir()):
            if not seed_dir.is_dir():
                continue

            csvs = list(seed_dir.glob("evolved_promoter_*_single.csv"))
            if not csvs:
                continue

            seed_match = re.search(r"seed_?(\d+)", seed_dir.name)
            seed = int(seed_match.group(1)) if seed_match else -1

            results.append({
                "objective": obj_name,
                "seed": seed,
                "csv_path": str(csvs[0]),
                "dir": str(seed_dir),
            })

    return results


def report_progress(results_dir):
    """Report how many jobs have completed."""
    results_path = Path(results_dir)
    if not results_path.exists():
        print(f"Results directory not found: {results_dir}")
        return

    total_expected = 80  # 20 seeds × 4 objectives
    completed = 0
    by_objective = {}

    for obj_dir in sorted(results_path.iterdir()):
        if not obj_dir.is_dir() or obj_dir.name in ("logs", "figures"):
            continue

        obj_name = obj_dir.name
        obj_count = 0

        for seed_dir in sorted(obj_dir.iterdir()):
            if not seed_dir.is_dir():
                continue
            csvs = list(seed_dir.glob("evolved_promoter_*_single.csv"))
            if csvs:
                # Check if CSV has data (not just header)
                try:
                    df = pd.read_csv(csvs[0])
                    if len(df) > 0:
                        obj_count += 1
                        completed += 1
                except Exception:
                    pass

        by_objective[obj_name] = obj_count

    print(f"\nPareto Sweep Progress: {completed}/{total_expected} ({100*completed/total_expected:.0f}%)")
    print(f"{'Objective':<20s} {'Completed':>10s} {'Expected':>10s}")
    print("-" * 42)
    for obj_name in sorted(OBJECTIVE_META.keys()):
        n = by_objective.get(obj_name, 0)
        print(f"{obj_name:<20s} {n:>10d} {'20':>10s}")

    # Check for running/pending SLURM jobs
    print(f"\nCheck SLURM status: squeue -u $USER -n pareto_midbrain_hindbrain_boundary")


def load_all_results(results):
    """Load trajectory data and compute derived metrics for all conditions."""
    loaded = []

    for r in results:
        try:
            df = pd.read_csv(r["csv_path"])
            if len(df) == 0:
                continue

            # Final-round values
            final = df.iloc[-1]
            target = float(final["Target_Mean"])
            background = float(final["Background_Mean"])

            # Always compute all metrics from raw Target/Background
            gap = target - background
            log_gap_01 = np.log(target + 0.1) - np.log(background + 0.1)
            log_gap_001 = np.log(target + 0.01) - np.log(background + 0.01)
            ratio = target / max(background, 1e-6)

            # Per-round derived metrics
            df["gap"] = df["Target_Mean"] - df["Background_Mean"]
            df["log_gap_01"] = np.log(df["Target_Mean"] + 0.1) - np.log(df["Background_Mean"].clip(lower=1e-6) + 0.1)
            df["log_gap_001"] = np.log(df["Target_Mean"] + 0.01) - np.log(df["Background_Mean"].clip(lower=1e-6) + 0.01)
            df["ratio"] = df["Target_Mean"] / df["Background_Mean"].clip(lower=1e-6)

            r.update({
                "trajectory": df,
                "n_rounds": int(final["Round"]),
                "target": target,
                "background": background,
                "gap": gap,
                "log_gap_01": log_gap_01,
                "log_gap_001": log_gap_001,
                "ratio": ratio,
                "final_sequence": final.get("Current_Element", ""),
            })
            loaded.append(r)

        except Exception as e:
            print(f"  ERROR loading {r['csv_path']}: {e}")

    return loaded


def compute_pareto_front(x, y):
    """Compute 2D Pareto front (maximize both x and y). Returns indices."""
    n = len(x)
    is_pareto = np.ones(n, dtype=bool)
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if x[j] >= x[i] and y[j] >= y[i] and (x[j] > x[i] or y[j] > y[i]):
                is_pareto[i] = False
                break
    idx = np.where(is_pareto)[0]
    return idx[np.argsort(x[idx])]


# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------


def plot_pareto_target_vs_metric(results, output_dir, metric_key, metric_label, filename):
    """Scatter: Target expression vs a specificity metric, colored by objective."""
    fig, ax = plt.subplots(figsize=(10, 8))

    targets = np.array([r["target"] for r in results])
    metrics = np.array([r[metric_key] for r in results])

    # Pareto front (maximize both)
    pareto_idx = compute_pareto_front(targets, metrics)
    if len(pareto_idx) > 1:
        ax.plot(targets[pareto_idx], metrics[pareto_idx],
                color="black", linewidth=2, alpha=0.4, linestyle="-", zorder=3,
                label=f"Pareto front ({len(pareto_idx)} pts)")

    # Scatter by objective
    for obj_name, meta in OBJECTIVE_META.items():
        obj_results = [r for r in results if r["objective"] == obj_name]
        if not obj_results:
            continue

        t = [r["target"] for r in obj_results]
        m = [r[metric_key] for r in obj_results]

        ax.scatter(t, m, color=meta["color"], marker=meta["marker"],
                   s=80, alpha=0.8, edgecolors="white", linewidths=0.5,
                   label=meta["label"], zorder=5)

    # Annotate Pareto-optimal points
    for idx in pareto_idx:
        r = results[idx]
        ax.annotate(
            f"s{r['seed']}\n({r['objective'][:3]})",
            (r["target"], r[metric_key]),
            textcoords="offset points", xytext=(6, -8),
            fontsize=6, alpha=0.7,
        )

    # Correlation
    r_val = np.corrcoef(targets, metrics)[0, 1]
    ax.text(0.05, 0.95, f"r = {r_val:.3f} (all {len(results)} pts)",
            transform=ax.transAxes, fontsize=11, fontweight="bold", va="top",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="lightyellow", alpha=0.8))

    ax.set_xlabel("Target Expression", fontsize=13)
    ax.set_ylabel(metric_label, fontsize=13)
    ax.set_title(f"MHB Pareto Landscape: Target vs {metric_label}\n"
                 f"({len(results)} conditions: 20 seeds × {len(OBJECTIVE_META)} objectives)",
                 fontsize=13)
    ax.legend(fontsize=9, loc="lower right")
    ax.grid(True, alpha=0.15)

    plt.tight_layout()
    out = os.path.join(output_dir, filename)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")

    return pareto_idx


def plot_objective_comparison(results, output_dir):
    """Box/strip plots comparing final metrics across objectives."""
    fig, axes = plt.subplots(1, 4, figsize=(20, 6))

    metrics = [
        ("target", "Target Expression"),
        ("background", "Background Expression"),
        ("gap", "Specificity (gap)"),
        ("log_gap_01", "Log-gap (ε=0.1)"),
    ]

    df = pd.DataFrame([{
        "objective": r["objective"],
        "seed": r["seed"],
        "target": r["target"],
        "background": r["background"],
        "gap": r["gap"],
        "log_gap_01": r["log_gap_01"],
    } for r in results])

    for ax, (col, label) in zip(axes, metrics):
        obj_names = list(OBJECTIVE_META.keys())
        positions = range(len(obj_names))

        for i, obj_name in enumerate(obj_names):
            obj_data = df[df["objective"] == obj_name][col]
            if len(obj_data) == 0:
                continue

            meta = OBJECTIVE_META[obj_name]

            # Strip plot (jittered)
            jitter = np.random.RandomState(42).uniform(-0.15, 0.15, len(obj_data))
            ax.scatter(
                np.full(len(obj_data), i) + jitter,
                obj_data.values,
                color=meta["color"], alpha=0.6, s=40, edgecolors="white", linewidths=0.3,
            )

            # Mean + std bar
            mean = obj_data.mean()
            std = obj_data.std()
            ax.errorbar(i, mean, yerr=std, color="black", capsize=5, capthick=1.5,
                        linewidth=1.5, zorder=10)
            ax.scatter([i], [mean], color="black", s=60, zorder=11, marker="_")

        ax.set_xticks(positions)
        ax.set_xticklabels([OBJECTIVE_META[o]["label"] for o in obj_names],
                           rotation=25, ha="right", fontsize=9)
        ax.set_ylabel(label, fontsize=11)
        ax.grid(True, alpha=0.15, axis="y")

    fig.suptitle("MHB: Final Metrics by Objective Function", fontsize=14, y=1.02)
    plt.tight_layout()

    out = os.path.join(output_dir, "03_objective_comparison.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


def plot_dense_trajectory_landscape(results, output_dir):
    """All trajectory points in Target × Log-gap space, colored by objective."""
    fig, axes = plt.subplots(1, 2, figsize=(18, 8))

    # Left: colored by objective
    ax = axes[0]
    for obj_name, meta in OBJECTIVE_META.items():
        obj_results = [r for r in results if r["objective"] == obj_name]
        for r in obj_results:
            df = r["trajectory"]
            ax.scatter(df["Target_Mean"], df["log_gap_01"],
                       color=meta["color"], s=1, alpha=0.15, rasterized=True)

        # Final points
        for r in obj_results:
            ax.scatter(r["target"], r["log_gap_01"],
                       color=meta["color"], marker=meta["marker"],
                       s=50, alpha=0.8, edgecolors="white", linewidths=0.3, zorder=5)

    ax.set_xlabel("Target Expression", fontsize=12)
    ax.set_ylabel("Log-gap (ε=0.1)", fontsize=12)
    ax.set_title("Trajectories colored by objective", fontsize=12)
    ax.grid(True, alpha=0.15)

    # Legend for objectives
    legend_elements = [
        Line2D([0], [0], marker=meta["marker"], color="w",
               markerfacecolor=meta["color"], markersize=8, label=meta["label"])
        for meta in OBJECTIVE_META.values()
    ]
    ax.legend(handles=legend_elements, fontsize=9, loc="lower right")

    # Right: colored by round
    ax = axes[1]
    all_dfs = []
    for r in results:
        df = r["trajectory"].copy()
        df["objective"] = r["objective"]
        all_dfs.append(df)

    if all_dfs:
        combined = pd.concat(all_dfs, ignore_index=True)
        sc = ax.scatter(combined["Target_Mean"], combined["log_gap_01"],
                        c=combined["Round"], cmap="viridis", s=1, alpha=0.15,
                        rasterized=True)
        fig.colorbar(sc, ax=ax, label="ISM Round", shrink=0.8)

    # Pareto envelope
    if all_dfs:
        from scipy import stats as sp_stats
        # Bin by target expression, take max log_gap per bin
        targets_all = combined["Target_Mean"].values
        loggaps_all = combined["log_gap_01"].values
        valid = np.isfinite(targets_all) & np.isfinite(loggaps_all)
        t_bins = np.linspace(targets_all[valid].min(), targets_all[valid].max(), 50)
        env_x, env_y = [], []
        for i in range(len(t_bins) - 1):
            mask = (targets_all >= t_bins[i]) & (targets_all < t_bins[i + 1]) & valid
            if mask.sum() > 0:
                env_x.append((t_bins[i] + t_bins[i + 1]) / 2)
                env_y.append(loggaps_all[mask].max())
        if len(env_x) > 2:
            ax.plot(env_x, env_y, color="red", linewidth=2, alpha=0.6,
                    label="Pareto envelope", zorder=8)

    ax.set_xlabel("Target Expression", fontsize=12)
    ax.set_ylabel("Log-gap (ε=0.1)", fontsize=12)
    ax.set_title("All trajectories (colored by round)", fontsize=12)
    ax.legend(fontsize=9, loc="lower right")
    ax.grid(True, alpha=0.15)

    fig.suptitle(f"MHB: Dense Pareto Landscape ({sum(len(r['trajectory']) for r in results)} points)",
                 fontsize=14, y=1.02)
    plt.tight_layout()

    out = os.path.join(output_dir, "04_dense_landscape.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


def plot_seed_consistency(results, output_dir):
    """Do seeds land in consistent regions across objectives?"""
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Build seed × objective matrix
    seeds = sorted(set(r["seed"] for r in results))
    obj_names = list(OBJECTIVE_META.keys())

    for ax, (metric, ylabel) in zip(axes, [("target", "Target Expression"), ("log_gap_01", "Log-gap (ε=0.1)")]):
        for obj_name in obj_names:
            meta = OBJECTIVE_META[obj_name]
            obj_results = sorted([r for r in results if r["objective"] == obj_name],
                                 key=lambda r: r["seed"])
            if not obj_results:
                continue

            seed_vals = [r["seed"] for r in obj_results]
            metric_vals = [r[metric] for r in obj_results]

            ax.plot(seed_vals, metric_vals, color=meta["color"], marker=meta["marker"],
                    markersize=6, alpha=0.7, linewidth=1, label=meta["label"])

        ax.set_xlabel("Seed", fontsize=12)
        ax.set_ylabel(ylabel, fontsize=12)
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.15)
        ax.set_xticks(seeds[::2])  # Show every other seed to avoid crowding

    fig.suptitle("MHB: Seed Consistency Across Objectives", fontsize=14, y=1.02)
    plt.tight_layout()

    out = os.path.join(output_dir, "05_seed_consistency.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


def plot_target_vs_background_by_objective(results, output_dir):
    """Target vs Background scatter, one panel per objective."""
    n_obj = len(OBJECTIVE_META)
    fig, axes = plt.subplots(1, n_obj, figsize=(5 * n_obj, 5), squeeze=False)

    all_targets = [r["target"] for r in results]
    all_bgs = [r["background"] for r in results]
    lim = max(max(all_targets), max(all_bgs)) * 1.1

    for ax, (obj_name, meta) in zip(axes[0], OBJECTIVE_META.items()):
        obj_results = [r for r in results if r["objective"] == obj_name]

        for r in obj_results:
            ax.scatter(r["background"], r["target"],
                       color=meta["color"], marker=meta["marker"],
                       s=60, alpha=0.8, edgecolors="white", linewidths=0.3)
            ax.annotate(str(r["seed"]), (r["background"], r["target"]),
                        textcoords="offset points", xytext=(4, 3), fontsize=6, alpha=0.6)

        ax.plot([0, lim], [0, lim], "k--", alpha=0.2)
        ax.set_xlabel("Background Expression", fontsize=11)
        ax.set_ylabel("Target Expression", fontsize=11)
        ax.set_title(meta["label"], fontsize=11)
        ax.set_xlim(0, lim)
        ax.set_ylim(0, lim)
        ax.set_aspect("equal")
        ax.grid(True, alpha=0.15)

    fig.suptitle("MHB: Target vs Background by Objective", fontsize=14, y=1.02)
    plt.tight_layout()

    out = os.path.join(output_dir, "06_target_vs_background_by_obj.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


def print_summary(results):
    """Print summary statistics."""
    print(f"\n{'='*70}")
    print(f"PARETO SWEEP SUMMARY")
    print(f"{'='*70}")
    print(f"Total conditions loaded: {len(results)}")

    for obj_name in OBJECTIVE_META:
        obj_results = [r for r in results if r["objective"] == obj_name]
        if not obj_results:
            continue
        targets = [r["target"] for r in obj_results]
        gaps = [r["gap"] for r in obj_results]
        log_gaps = [r["log_gap_01"] for r in obj_results]

        print(f"\n  {OBJECTIVE_META[obj_name]['label']} (n={len(obj_results)}):")
        print(f"    Target:   {np.mean(targets):.3f} +/- {np.std(targets):.3f} [{np.min(targets):.3f}, {np.max(targets):.3f}]")
        print(f"    Gap:      {np.mean(gaps):.3f} +/- {np.std(gaps):.3f} [{np.min(gaps):.3f}, {np.max(gaps):.3f}]")
        print(f"    Log-gap:  {np.mean(log_gaps):.3f} +/- {np.std(log_gaps):.3f} [{np.min(log_gaps):.3f}, {np.max(log_gaps):.3f}]")

    # Cross-objective Pareto
    targets = np.array([r["target"] for r in results])
    log_gaps = np.array([r["log_gap_01"] for r in results])
    gaps = np.array([r["gap"] for r in results])

    pareto_loggap = compute_pareto_front(targets, log_gaps)
    pareto_gap = compute_pareto_front(targets, gaps)

    print(f"\n  Pareto front (Target × Log-gap): {len(pareto_loggap)} / {len(results)} ({100*len(pareto_loggap)/len(results):.0f}%)")
    print(f"  Pareto front (Target × Gap):     {len(pareto_gap)} / {len(results)} ({100*len(pareto_gap)/len(results):.0f}%)")

    # Which objectives dominate the Pareto front?
    for metric_name, pareto_idx in [("Log-gap", pareto_loggap), ("Gap", pareto_gap)]:
        obj_counts = {}
        for idx in pareto_idx:
            obj = results[idx]["objective"]
            obj_counts[obj] = obj_counts.get(obj, 0) + 1
        print(f"\n  Pareto front composition ({metric_name}):")
        for obj_name in OBJECTIVE_META:
            n = obj_counts.get(obj_name, 0)
            if n > 0:
                print(f"    {OBJECTIVE_META[obj_name]['label']}: {n} ({100*n/len(pareto_idx):.0f}%)")

    # Correlation matrix
    print(f"\n  Correlation matrix (all {len(results)} conditions):")
    metrics_dict = {
        "Target": targets,
        "Background": np.array([r["background"] for r in results]),
        "Gap": gaps,
        "Log-gap": log_gaps,
        "Ratio": np.array([r["ratio"] for r in results]),
    }
    names = list(metrics_dict.keys())
    vals = list(metrics_dict.values())
    print(f"{'':>12s}", end="")
    for n in names:
        print(f"{n:>12s}", end="")
    print()
    for i, ni in enumerate(names):
        print(f"{ni:>12s}", end="")
        for j in range(len(names)):
            r = np.corrcoef(vals[i], vals[j])[0, 1]
            print(f"{r:12.3f}", end="")
        print()


def main():
    args = parse_args()
    repo_root = Path(args.repo_root) if args.repo_root else find_repo_root()
    results_dir = repo_root / args.results_dir

    if args.progress:
        report_progress(str(results_dir))
        return

    output_dir = args.output_dir or str(results_dir / "figures")
    os.makedirs(output_dir, exist_ok=True)

    print("=" * 60)
    print("Pareto Sweep Analysis")
    print("=" * 60)
    print(f"Results dir: {results_dir}")
    print(f"Output dir:  {output_dir}")

    # Discover results
    print("\n--- Discovering results ---")
    results = discover_results(str(results_dir))
    print(f"  Found {len(results)} completed conditions")

    if len(results) < 4:
        print("ERROR: Too few results to analyze. Check SLURM jobs.")
        report_progress(str(results_dir))
        return

    # Load data
    print("\n--- Loading trajectories ---")
    results = load_all_results(results)
    print(f"  Loaded {len(results)} conditions")

    if len(results) == 0:
        print("ERROR: No valid results loaded.")
        return

    # Generate plots
    print("\n--- Generating figures ---")

    plot_pareto_target_vs_metric(
        results, output_dir,
        "log_gap_01", "Log-gap (ε=0.1)",
        "01_pareto_target_vs_loggap.png",
    )
    plot_pareto_target_vs_metric(
        results, output_dir,
        "gap", "Specificity (gap = T - B)",
        "02_pareto_target_vs_gap.png",
    )
    plot_objective_comparison(results, output_dir)
    plot_dense_trajectory_landscape(results, output_dir)
    plot_seed_consistency(results, output_dir)
    plot_target_vs_background_by_objective(results, output_dir)

    # Summary
    print_summary(results)

    print(f"\nAll figures saved to: {output_dir}")
    print("Done.")


if __name__ == "__main__":
    main()
