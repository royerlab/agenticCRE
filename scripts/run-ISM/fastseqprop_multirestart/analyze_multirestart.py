#!/usr/bin/env python3
"""
Analyze FastSeqProp multi-restart results.

Key outputs:
  - Best-of-N curve: how does max score improve as we add more restarts?
  - Per-group comparison: fast_explore vs moderate vs no_anneal
  - Sequence diversity within each HP group
  - Comparison to ISM baseline and HP sweep best
"""

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ISM_BASELINE = 2.832
HP_SWEEP_BEST = 1.974  # config 14 from HP sweep


def discover_results(results_dir: Path) -> list[dict]:
    summaries = []
    for d in sorted(results_dir.glob("config_*")):
        sp = d / "summary.json"
        if not sp.exists():
            continue
        s = json.load(open(sp))
        s["_config_dir"] = str(d)
        summaries.append(s)
    return summaries


def build_dataframe(summaries: list[dict]) -> pd.DataFrame:
    rows = []
    for s in summaries:
        hp = s.get("hyperparams", {})
        rows.append({
            "config_id": s.get("config_id", -1),
            "label": s.get("label", ""),
            "hp_group": s.get("hp_group", ""),
            "seed": s.get("seed", -1),
            "learning_rate": hp.get("learning_rate"),
            "temperature_anneal": hp.get("temperature_anneal"),
            "best_score": s.get("best_score"),
            "best_step": s.get("best_step"),
            "target_mean": s.get("target_mean"),
            "background_mean": s.get("background_mean"),
            "n_edits": s.get("n_edits"),
            "wall_time_seconds": s.get("wall_time_seconds"),
            "best_sequence": s.get("best_sequence", ""),
            "_config_dir": s.get("_config_dir"),
        })
    return pd.DataFrame(rows).sort_values("config_id").reset_index(drop=True)


def plot_best_of_n(df: pd.DataFrame, output_path: Path):
    """Best-of-N curve: max score as function of number of restarts."""
    groups = df["hp_group"].unique()
    colors = {"fast_explore": "#E53935", "moderate": "#2196F3", "no_anneal": "#4CAF50"}

    fig, ax = plt.subplots(figsize=(10, 6))

    for group in groups:
        gdf = df[df["hp_group"] == group].sort_values("seed")
        scores = gdf["best_score"].values
        n_seeds = len(scores)

        # For each N, compute best-of-N over 1000 bootstrap samples
        ns = range(1, n_seeds + 1)
        means = []
        lo = []
        hi = []
        for n in ns:
            # Bootstrap: sample n scores 1000 times, take max each time
            rng = np.random.default_rng(42)
            maxes = [scores[rng.choice(n_seeds, size=n, replace=False)].max() for _ in range(1000)]
            means.append(np.mean(maxes))
            lo.append(np.percentile(maxes, 5))
            hi.append(np.percentile(maxes, 95))

        color = colors.get(group, "gray")
        lr = gdf["learning_rate"].iloc[0]
        anneal = gdf["temperature_anneal"].iloc[0]
        label = f"{group} (lr={lr}, anneal={anneal})"
        ax.plot(list(ns), means, color=color, linewidth=2, label=label, marker="o", markersize=4)
        ax.fill_between(list(ns), lo, hi, color=color, alpha=0.15)

    ax.axhline(y=ISM_BASELINE, color="black", linestyle="--", linewidth=2,
               label=f"ISM baseline ({ISM_BASELINE:.3f})")
    ax.axhline(y=HP_SWEEP_BEST, color="gray", linestyle=":", linewidth=1.5,
               label=f"HP sweep best ({HP_SWEEP_BEST:.3f})")

    ax.set_xlabel("Number of Restarts (N)", fontsize=12)
    ax.set_ylabel("Best-of-N log_gap Score", fontsize=12)
    ax.set_title("Multi-Restart: Best-of-N Score vs Number of Restarts\n"
                 "(adaxial cell @ 16hpf, 1000 iter each, 90% CI from bootstrap)",
                 fontsize=13)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)
    ax.set_xticks(range(1, 17))

    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {output_path}")


def plot_score_distribution(df: pd.DataFrame, output_path: Path):
    """Box/strip plot of scores by HP group."""
    groups = ["fast_explore", "moderate", "no_anneal"]
    colors = {"fast_explore": "#E53935", "moderate": "#2196F3", "no_anneal": "#4CAF50"}

    fig, ax = plt.subplots(figsize=(8, 6))

    for i, group in enumerate(groups):
        gdf = df[df["hp_group"] == group]
        scores = gdf["best_score"].values
        lr = gdf["learning_rate"].iloc[0]
        anneal = gdf["temperature_anneal"].iloc[0]

        # Jittered strip
        jitter = np.random.default_rng(42).uniform(-0.15, 0.15, len(scores))
        ax.scatter(np.full_like(scores, i) + jitter, scores,
                   color=colors[group], alpha=0.6, s=40, zorder=3)

        # Box stats
        ax.boxplot([scores], positions=[i], widths=0.4, showfliers=False,
                   patch_artist=True,
                   boxprops=dict(facecolor=colors[group], alpha=0.3),
                   medianprops=dict(color="black", linewidth=2))

    ax.axhline(y=ISM_BASELINE, color="black", linestyle="--", linewidth=2,
               label=f"ISM baseline ({ISM_BASELINE:.3f})")
    ax.axhline(y=HP_SWEEP_BEST, color="gray", linestyle=":", linewidth=1.5,
               label=f"HP sweep best ({HP_SWEEP_BEST:.3f})")

    ax.set_xticks(range(len(groups)))
    labels = []
    for group in groups:
        gdf = df[df["hp_group"] == group]
        lr = gdf["learning_rate"].iloc[0]
        anneal = gdf["temperature_anneal"].iloc[0]
        labels.append(f"{group}\nlr={lr}, anneal={anneal}")
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel("Best log_gap Score", fontsize=12)
    ax.set_title("Multi-Restart: Score Distribution by HP Group\n(16 seeds each)", fontsize=13)
    ax.legend(fontsize=9, loc="lower right")
    ax.grid(True, alpha=0.3, axis="y")

    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {output_path}")


def plot_trajectories_best_per_group(df: pd.DataFrame, output_path: Path):
    """Best trajectory from each HP group overlaid."""
    groups = ["fast_explore", "moderate", "no_anneal"]
    colors = {"fast_explore": "#E53935", "moderate": "#2196F3", "no_anneal": "#4CAF50"}

    fig, ax = plt.subplots(figsize=(10, 6))

    for group in groups:
        gdf = df[df["hp_group"] == group]
        best_row = gdf.loc[gdf["best_score"].idxmax()]
        traj_path = Path(best_row["_config_dir"]) / "trajectory.csv"
        if not traj_path.exists():
            continue

        traj = pd.read_csv(traj_path)
        score_col = "hard_score" if "hard_score" in traj.columns else "score"
        step_col = "step" if "step" in traj.columns else "iteration"

        lr = best_row["learning_rate"]
        anneal = best_row["temperature_anneal"]
        seed = best_row["seed"]
        label = f"{group} seed={int(seed)} ({best_row['best_score']:.3f})"
        ax.plot(traj[step_col], traj[score_col], color=colors[group],
                linewidth=2, label=label, alpha=0.85)

    ax.axhline(y=ISM_BASELINE, color="black", linestyle="--", linewidth=2,
               label=f"ISM baseline ({ISM_BASELINE:.3f})")

    ax.set_xlabel("Step", fontsize=12)
    ax.set_ylabel("log_gap Score", fontsize=12)
    ax.set_title("Multi-Restart: Best Trajectory per HP Group", fontsize=13)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {output_path}")


def compute_within_group_diversity(df: pd.DataFrame):
    """Pairwise Hamming distance within each HP group."""
    for group in df["hp_group"].unique():
        gdf = df[df["hp_group"] == group]
        seqs = gdf["best_sequence"].values
        n = len(seqs)
        if n < 2:
            continue
        dists = []
        for i in range(n):
            for j in range(i + 1, n):
                d = sum(1 for a, b in zip(seqs[i], seqs[j]) if a != b)
                dists.append(d)
        dists = np.array(dists)
        print(f"  {group:15s}: mean={dists.mean():.1f}, min={dists.min()}, "
              f"max={dists.max()} (out of 200bp)")


def print_summary(df: pd.DataFrame):
    print()
    print("=" * 100)
    print("FASTSEQPROP MULTI-RESTART - RESULTS")
    print("=" * 100)
    print(f"  Completed configs: {len(df)}/48")
    print(f"  ISM baseline: {ISM_BASELINE:.3f}")
    print(f"  HP sweep best: {HP_SWEEP_BEST:.3f}")
    print()

    for group in ["fast_explore", "moderate", "no_anneal"]:
        gdf = df[df["hp_group"] == group]
        if len(gdf) == 0:
            continue
        scores = gdf["best_score"].values
        lr = gdf["learning_rate"].iloc[0]
        anneal = gdf["temperature_anneal"].iloc[0]
        best_row = gdf.loc[gdf["best_score"].idxmax()]
        print(f"  {group} (lr={lr}, anneal={anneal}):")
        print(f"    N={len(gdf)} seeds")
        print(f"    Scores: mean={scores.mean():.3f}, std={scores.std():.3f}, "
              f"min={scores.min():.3f}, max={scores.max():.3f}")
        print(f"    Best: seed={int(best_row['seed'])}, score={best_row['best_score']:.3f}, "
              f"step={int(best_row['best_step'])}")
        print()

    # Overall best
    best = df.loc[df["best_score"].idxmax()]
    print(f"  OVERALL BEST: config {int(best['config_id'])} ({best['label']})")
    print(f"    Score: {best['best_score']:.3f}")
    print(f"    Seed: {int(best['seed'])}, HP group: {best['hp_group']}")
    print(f"    Gap to ISM: {ISM_BASELINE - best['best_score']:.3f} "
          f"({100 * best['best_score'] / ISM_BASELINE:.1f}% of ISM)")
    print()

    # Best-of-16 vs best-of-1 improvement
    for group in ["fast_explore", "moderate", "no_anneal"]:
        gdf = df[df["hp_group"] == group]
        if len(gdf) == 0:
            continue
        scores = gdf["best_score"].values
        improvement = scores.max() - scores.mean()
        print(f"  {group}: best-of-16 lifts score by {improvement:.3f} over mean single run")

    print()
    print("WITHIN-GROUP SEQUENCE DIVERSITY (Hamming distance):")
    compute_within_group_diversity(df)
    print("=" * 100)


def main():
    repo_root = Path(__file__).parent.parent.parent.parent
    results_dir = repo_root / "results" / "fastseqprop_multirestart"

    if not results_dir.exists():
        print(f"ERROR: {results_dir} not found")
        sys.exit(1)

    summaries = discover_results(results_dir)
    if len(summaries) == 0:
        print("ERROR: No completed configs found")
        sys.exit(1)

    print(f"Found {len(summaries)} completed configs")
    df = build_dataframe(summaries)

    # Save CSV
    csv_path = results_dir / "multirestart_summary.csv"
    df_save = df.drop(columns=["_config_dir", "best_sequence"])
    df_save.to_csv(csv_path, index=False)
    print(f"  Saved: {csv_path}")

    # Figures
    print()
    print("Generating figures...")
    plot_best_of_n(df, results_dir / "multirestart_best_of_n.png")
    plot_score_distribution(df, results_dir / "multirestart_distribution.png")
    plot_trajectories_best_per_group(df, results_dir / "multirestart_best_trajectories.png")

    # Console summary
    print_summary(df)


if __name__ == "__main__":
    main()
