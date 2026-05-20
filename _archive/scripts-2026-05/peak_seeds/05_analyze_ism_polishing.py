#!/usr/bin/env python3
"""Analyze ISM polishing results: peak seeds vs random seeds.

Generates comparison plots and statistics for the paper.

Usage:
    # All tissues
    python scripts/peak_seeds/05_analyze_ism_polishing.py

    # Single tissue
    python scripts/peak_seeds/05_analyze_ism_polishing.py --tissue muscle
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
import yaml
from scipy import stats


def load_config(config_path: str = None) -> dict:
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_atac_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def load_condition_results(ism_dir: Path) -> list:
    """Load all condition results from an ISM polishing directory."""
    results = []
    for cond_dir in sorted(ism_dir.iterdir()):
        if not cond_dir.is_dir():
            continue
        meta_path = cond_dir / "condition_meta.json"
        csv_path = cond_dir / "optimization.csv"

        if not meta_path.exists():
            continue

        with open(meta_path) as f:
            meta = json.load(f)

        trajectory = None
        if csv_path.exists():
            trajectory = pd.read_csv(csv_path)

        results.append({"meta": meta, "trajectory": trajectory, "dir": cond_dir})

    return results


def compute_convergence_round(trajectory: pd.DataFrame, fraction: float = 0.8) -> int:
    """Find the round at which score reaches `fraction` of final score."""
    if trajectory is None or len(trajectory) < 2:
        return 0

    col = "Specificity" if "Specificity" in trajectory.columns else "specificity"
    if col not in trajectory.columns:
        return 0

    scores = trajectory[col].values
    final = scores[-1]
    start = scores[0]
    threshold = start + fraction * (final - start)

    for i, s in enumerate(scores):
        if s >= threshold:
            return i
    return len(scores)


def hamming_distance(seq1: str, seq2: str) -> int:
    """Compute Hamming distance between two sequences."""
    return sum(c1 != c2 for c1, c2 in zip(seq1, seq2))


def analyze_tissue(
    tissue_name: str,
    tissue_config: dict,
    base_dir: Path,
    fig_dir: Path,
) -> dict:
    """Analyze ISM polishing results for one tissue type."""
    ism_dir = base_dir / tissue_name / "ism_polishing"
    if not ism_dir.exists():
        print(f"  WARNING: {ism_dir} not found. Skipping.")
        return None

    results = load_condition_results(ism_dir)
    if not results:
        print(f"  WARNING: No condition results found in {ism_dir}")
        return None

    label = tissue_config["tissue_label"]
    print(f"\n{'='*60}")
    print(f"Analyzing {tissue_name} ({label}): {len(results)} conditions")

    # Categorize by arm
    arms = {"A": [], "B": [], "C": []}
    for r in results:
        arm = r["meta"]["arm"]
        if arm in arms:
            arms[arm].append(r)

    # --- Analysis ---
    analysis = {"tissue": tissue_name, "label": label}

    # 1. Starting scores (round 0)
    for arm_name, arm_results in arms.items():
        starts = [r["meta"]["start_score"] for r in arm_results]
        analysis[f"arm_{arm_name}_start_mean"] = np.mean(starts) if starts else None
        analysis[f"arm_{arm_name}_start_std"] = np.std(starts) if starts else None

    # 2. Final scores
    for arm_name, arm_results in arms.items():
        finals = [r["meta"]["best_score"] for r in arm_results]
        analysis[f"arm_{arm_name}_best_mean"] = np.mean(finals) if finals else None
        analysis[f"arm_{arm_name}_best_std"] = np.std(finals) if finals else None

    # 3. Convergence rate (rounds to 80% of final)
    for arm_name, arm_results in arms.items():
        conv_rounds = [compute_convergence_round(r["trajectory"]) for r in arm_results]
        analysis[f"arm_{arm_name}_conv80_mean"] = np.mean(conv_rounds) if conv_rounds else None

    # 4. Print summary
    for arm_name in ["A", "B", "C"]:
        arm_label = {"A": "Random+ISM", "B": "Peak+ISM", "C": "Peak only"}[arm_name]
        n = len(arms[arm_name])
        if n > 0:
            start = analysis.get(f"arm_{arm_name}_start_mean", 0)
            best = analysis.get(f"arm_{arm_name}_best_mean", 0)
            print(f"  Arm {arm_name} ({arm_label}, n={n}): "
                  f"start={start:.3f} → best={best:.3f}")

    # Statistical test: peak+ISM vs random+ISM final scores
    if arms["A"] and arms["B"]:
        a_scores = [r["meta"]["best_score"] for r in arms["A"]]
        b_scores = [r["meta"]["best_score"] for r in arms["B"]]
        if len(a_scores) >= 2 and len(b_scores) >= 2:
            t_stat, p_val = stats.mannwhitneyu(b_scores, a_scores, alternative="greater")
            analysis["peak_vs_random_pvalue"] = float(p_val)
            print(f"  Peak+ISM vs Random+ISM: U-test p={p_val:.4f}")

    # --- Figures ---
    fig_tissue_dir = fig_dir / tissue_name
    fig_tissue_dir.mkdir(parents=True, exist_ok=True)

    # Figure A: Convergence trajectories
    _plot_trajectories(arms, label, fig_tissue_dir / "trajectories.png")

    # Figure B: Final score bar chart
    _plot_final_scores(arms, label, fig_tissue_dir / "final_scores.png")

    # Figure C: Starting score comparison
    _plot_starting_scores(arms, label, fig_tissue_dir / "starting_scores.png")

    return analysis


def _plot_trajectories(arms: dict, tissue_label: str, save_path: Path):
    """Plot ISM convergence trajectories by arm."""
    fig, ax = plt.subplots(figsize=(8, 5))

    colors = {"A": "#888888", "B": "#2196F3", "C": "#4CAF50"}
    labels = {"A": "Random+ISM", "B": "Peak+ISM", "C": "Peak only"}

    for arm_name in ["A", "B"]:
        for r in arms.get(arm_name, []):
            traj = r["trajectory"]
            if traj is None or len(traj) < 2:
                continue
            col = "Specificity" if "Specificity" in traj.columns else "specificity"
            if col not in traj.columns:
                continue
            round_col = "Round" if "Round" in traj.columns else "round"
            ax.plot(traj[round_col], traj[col],
                    color=colors[arm_name], alpha=0.4, linewidth=1)

    # Add mean trajectories
    for arm_name in ["A", "B"]:
        trajs = []
        for r in arms.get(arm_name, []):
            traj = r["trajectory"]
            if traj is None or len(traj) < 2:
                continue
            col = "Specificity" if "Specificity" in traj.columns else "specificity"
            if col in traj.columns:
                trajs.append(traj[col].values)
        if trajs:
            min_len = min(len(t) for t in trajs)
            aligned = np.array([t[:min_len] for t in trajs])
            mean_traj = aligned.mean(axis=0)
            ax.plot(range(min_len), mean_traj,
                    color=colors[arm_name], linewidth=2.5,
                    label=f"{labels[arm_name]} (mean)")

    # Add peak-only baseline
    for r in arms.get("C", []):
        score = r["meta"]["best_score"]
        ax.axhline(score, color=colors["C"], alpha=0.3, linestyle="--", linewidth=0.8)
    if arms.get("C"):
        mean_c = np.mean([r["meta"]["best_score"] for r in arms["C"]])
        ax.axhline(mean_c, color=colors["C"], linewidth=2, linestyle="--",
                    label=f"Peak only (mean={mean_c:.2f})")

    ax.set_xlabel("ISM Round")
    ax.set_ylabel("Log-gap Score")
    ax.set_title(f"{tissue_label}: ISM Convergence Trajectories")
    ax.legend()
    fig.tight_layout()
    fig.savefig(save_path, dpi=150)
    plt.close(fig)
    print(f"  Saved trajectories: {save_path}")


def _plot_final_scores(arms: dict, tissue_label: str, save_path: Path):
    """Bar chart of final scores by arm."""
    fig, ax = plt.subplots(figsize=(6, 4))

    arm_data = {}
    for arm_name, arm_label in [("C", "Peak only"), ("A", "Random+ISM"), ("B", "Peak+ISM")]:
        scores = [r["meta"]["best_score"] for r in arms.get(arm_name, [])]
        if scores:
            arm_data[arm_label] = scores

    positions = range(len(arm_data))
    colors = ["#4CAF50", "#888888", "#2196F3"][:len(arm_data)]

    for i, (label, scores) in enumerate(arm_data.items()):
        ax.bar(i, np.mean(scores), yerr=np.std(scores), color=colors[i],
               capsize=5, label=label, alpha=0.8)
        # Plot individual points
        ax.scatter([i] * len(scores), scores, color="black", s=20, zorder=5, alpha=0.6)

    ax.set_xticks(positions)
    ax.set_xticklabels(list(arm_data.keys()))
    ax.set_ylabel("Final Log-gap Score")
    ax.set_title(f"{tissue_label}: Final Scores by Seed Strategy")
    fig.tight_layout()
    fig.savefig(save_path, dpi=150)
    plt.close(fig)
    print(f"  Saved final scores: {save_path}")


def _plot_starting_scores(arms: dict, tissue_label: str, save_path: Path):
    """Box plot of starting scores (round 0) by arm."""
    fig, ax = plt.subplots(figsize=(5, 4))

    data = []
    labels = []
    for arm_name, arm_label in [("A", "Random"), ("B", "Peak"), ("C", "Peak")]:
        scores = [r["meta"]["start_score"] for r in arms.get(arm_name, [])]
        if scores:
            data.append(scores)
            labels.append(arm_label)

    if data:
        bp = ax.boxplot(data, labels=labels, patch_artist=True)
        colors = ["#888888", "#2196F3", "#4CAF50"][:len(data)]
        for patch, color in zip(bp["boxes"], colors):
            patch.set_facecolor(color)
            patch.set_alpha(0.5)

    ax.set_ylabel("Starting Log-gap Score (Round 0)")
    ax.set_title(f"{tissue_label}: Starting Scores")
    fig.tight_layout()
    fig.savefig(save_path, dpi=150)
    plt.close(fig)
    print(f"  Saved starting scores: {save_path}")


def make_combined_figure(all_analyses: list, fig_dir: Path):
    """Generate combined multi-tissue figure for paper."""
    if not all_analyses:
        return

    fig, axes = plt.subplots(1, 3, figsize=(15, 5))

    # Panel A: Starting scores (round 0)
    ax = axes[0]
    tissues = [a["label"] for a in all_analyses]
    x = np.arange(len(tissues))
    width = 0.35

    random_starts = [a.get("arm_A_start_mean", 0) or 0 for a in all_analyses]
    peak_starts = [a.get("arm_B_start_mean", 0) or 0 for a in all_analyses]
    random_std = [a.get("arm_A_start_std", 0) or 0 for a in all_analyses]
    peak_std = [a.get("arm_B_start_std", 0) or 0 for a in all_analyses]

    ax.bar(x - width/2, random_starts, width, yerr=random_std,
           label="Random seeds", color="#888888", capsize=3, alpha=0.8)
    ax.bar(x + width/2, peak_starts, width, yerr=peak_std,
           label="Peak seeds", color="#2196F3", capsize=3, alpha=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(tissues, rotation=30, ha="right")
    ax.set_ylabel("Starting Log-gap Score")
    ax.set_title("A) Round-0 Scores")
    ax.legend()

    # Panel B: Final scores (3 arms)
    ax = axes[1]
    random_best = [a.get("arm_A_best_mean", 0) or 0 for a in all_analyses]
    peak_ism_best = [a.get("arm_B_best_mean", 0) or 0 for a in all_analyses]
    peak_only = [a.get("arm_C_best_mean", 0) or 0 for a in all_analyses]

    w = 0.25
    ax.bar(x - w, peak_only, w, label="Peak only", color="#4CAF50", alpha=0.8)
    ax.bar(x, random_best, w, label="Random+ISM", color="#888888", alpha=0.8)
    ax.bar(x + w, peak_ism_best, w, label="Peak+ISM", color="#2196F3", alpha=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(tissues, rotation=30, ha="right")
    ax.set_ylabel("Final Log-gap Score")
    ax.set_title("B) Final Scores by Strategy")
    ax.legend()

    # Panel C: Improvement (best - start)
    ax = axes[2]
    random_improve = [b - s for b, s in zip(random_best, random_starts)]
    peak_improve = [b - s for b, s in zip(peak_ism_best, peak_starts)]

    ax.bar(x - width/2, random_improve, width,
           label="Random+ISM", color="#888888", alpha=0.8)
    ax.bar(x + width/2, peak_improve, width,
           label="Peak+ISM", color="#2196F3", alpha=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(tissues, rotation=30, ha="right")
    ax.set_ylabel("Score Improvement")
    ax.set_title("C) ISM Improvement")
    ax.legend()

    fig.suptitle("Peak Seeds vs Random Seeds: ISM Polishing Comparison", fontsize=14, y=1.02)
    fig.tight_layout()
    combined_path = fig_dir / "fig_ism_peak_vs_random.png"
    fig.savefig(combined_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved combined figure: {combined_path}")


def main():
    parser = argparse.ArgumentParser(description="Analyze ISM polishing results")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, default=None)
    parser.add_argument("--input-dir", type=str, default=None)
    args = parser.parse_args()

    config = load_config(args.config)
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent

    base_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peak-seeds"
    fig_dir = base_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    tissues = config["tissue_types"]
    if args.tissue:
        if args.tissue not in tissues:
            print(f"Unknown tissue '{args.tissue}'. Available: {list(tissues.keys())}")
            sys.exit(1)
        tissues = {args.tissue: tissues[args.tissue]}

    all_analyses = []
    for tissue_name, tissue_config in tissues.items():
        analysis = analyze_tissue(tissue_name, tissue_config, base_dir, fig_dir)
        if analysis:
            all_analyses.append(analysis)

    # Combined figure
    if len(all_analyses) > 1:
        make_combined_figure(all_analyses, fig_dir)

    # Save analysis summary
    if all_analyses:
        summary = pd.DataFrame(all_analyses)
        summary_path = base_dir / "ism_polishing_summary.csv"
        summary.to_csv(summary_path, index=False)
        print(f"\nSaved analysis summary: {summary_path}")


if __name__ == "__main__":
    main()
