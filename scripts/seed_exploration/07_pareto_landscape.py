#!/usr/bin/env python3
"""
Dense Pareto landscape analysis using ALL intermediate trajectory points.

Instead of only final-round values, this uses every round from every seed/condition
to map the "reachable" region of the (Target Expression, Specificity) space.

Key question: Does the Decima prediction landscape have an inherent trade-off
between target expression and specificity?

Generates:
  1. Dense scatter of all trajectory points in Target × Log-gap space
  2. Pareto envelope estimation from trajectory points
  3. Target × Background heatmap (density of reachable solutions)
  4. Specificity frontier: how does the Pareto front evolve over rounds?
  5. Metric comparison: gap vs log-gap vs ratio Pareto envelopes

Usage:
    python scripts/seed_exploration/07_pareto_landscape.py
    python scripts/seed_exploration/07_pareto_landscape.py --output-dir results/pareto-landscape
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
from matplotlib.colors import LogNorm
from matplotlib.lines import Line2D
from scipy import stats

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

RESULTS_DIRS = {
    "mhb": [
        "results/seed-exploration-mhb",
        "results/seed-exploration-midbrain_hindbrain_boundary-extended-seeds",
    ],
    "adaxial": [
        "results/seed-exploration-adaxial_cell",
    ],
}

CELLTYPE_TITLES = {
    "mhb": "MHB (Midbrain-Hindbrain Boundary)",
    "adaxial": "Adaxial Cell",
}


def parse_args():
    parser = argparse.ArgumentParser(description="Dense Pareto landscape analysis")
    parser.add_argument("--output-dir", default="results/pareto-landscape")
    parser.add_argument("--repo-root", default=None)
    return parser.parse_args()


def find_repo_root():
    path = Path(__file__).resolve()
    for parent in [path] + list(path.parents):
        if (parent / ".git").exists():
            return parent
    return Path.cwd()


def discover_and_load(repo_root):
    """Load ALL trajectory data (every round) for all conditions."""
    all_data = {}

    for celltype, dirs in RESULTS_DIRS.items():
        all_points = []  # Every (round, target, background, condition) tuple
        conditions = []
        seen = set()

        for rel_dir in dirs:
            abs_dir = repo_root / rel_dir
            if not abs_dir.exists():
                continue

            for d in sorted(abs_dir.iterdir()):
                if not d.is_dir() or d.name in ("logs", "figures", "figures_combined"):
                    continue

                csvs = list(d.glob("evolved_promoter_*_single.csv"))
                if not csvs or d.name in seen:
                    continue
                seen.add(d.name)

                try:
                    df = pd.read_csv(csvs[0])
                except Exception as e:
                    print(f"  ERROR: {d.name}: {e}")
                    continue

                # Determine condition type
                if d.name.startswith("random_seed"):
                    seed_match = re.search(r"seed(\d+)", d.name)
                    label = f"seed={seed_match.group(1)}" if seed_match else d.name
                    cond_type = "random"
                elif d.name.startswith("endogenous_"):
                    label = d.name.replace("endogenous_", "")
                    cond_type = "endogenous"
                else:
                    label = d.name
                    cond_type = "unknown"

                # Add derived columns
                df["log_gap"] = np.log(
                    df["Target_Mean"] / df["Background_Mean"].clip(lower=1e-6)
                )
                df["ratio"] = df["Target_Mean"] / df["Background_Mean"].clip(lower=1e-6)
                df["condition"] = d.name
                df["label"] = label
                df["cond_type"] = cond_type

                all_points.append(df)
                conditions.append({
                    "name": d.name,
                    "label": label,
                    "type": cond_type,
                    "trajectory": df,
                    "final_target": float(df["Target_Mean"].iloc[-1]),
                    "final_background": float(df["Background_Mean"].iloc[-1]),
                    "final_gap": float(df["Specificity"].iloc[-1]),
                    "final_log_gap": float(df["log_gap"].iloc[-1]),
                    "final_ratio": float(df["ratio"].iloc[-1]),
                })

        if all_points:
            combined = pd.concat(all_points, ignore_index=True)
            all_data[celltype] = {
                "combined": combined,
                "conditions": conditions,
                "n_conditions": len(conditions),
                "n_points": len(combined),
            }
            print(f"  {celltype}: {len(conditions)} conditions, {len(combined)} total points")

    return all_data


def compute_pareto_envelope(x, y, n_bins=50):
    """
    Compute Pareto envelope (upper boundary) by binning x and taking max y per bin.

    Returns smoothed envelope coordinates.
    """
    valid = np.isfinite(x) & np.isfinite(y)
    x, y = x[valid], y[valid]

    bins = np.linspace(x.min(), x.max(), n_bins + 1)
    bin_centers = []
    bin_maxes = []

    for i in range(len(bins) - 1):
        mask = (x >= bins[i]) & (x < bins[i + 1])
        if mask.sum() > 0:
            bin_centers.append((bins[i] + bins[i + 1]) / 2)
            bin_maxes.append(y[mask].max())

    return np.array(bin_centers), np.array(bin_maxes)


def plot_dense_landscape(data, output_dir, celltype, celltype_title):
    """
    Plot 1: Dense scatter of ALL trajectory points in Target × Specificity space.

    Color = round number (early=light, late=dark).
    """
    df = data["combined"]
    conditions = data["conditions"]

    fig, axes = plt.subplots(1, 3, figsize=(20, 7))

    metrics = [
        ("Specificity", "Specificity (T - B)"),
        ("log_gap", "Log-gap (log T/B)"),
        ("ratio", "Fold enrichment (T / B)"),
    ]

    for ax, (ycol, ylabel) in zip(axes, metrics):
        # Scatter all points, colored by round
        sc = ax.scatter(
            df["Target_Mean"], df[ycol],
            c=df["Round"], cmap="viridis", s=3, alpha=0.3,
            rasterized=True,
        )

        # Overlay final points
        for cond in conditions:
            color = "#E53935" if cond["type"] == "endogenous" else "#2196F3"
            marker = "s" if cond["type"] == "endogenous" else "o"
            traj = cond["trajectory"]
            ax.scatter(
                traj["Target_Mean"].iloc[-1], traj[ycol].iloc[-1],
                color=color, marker=marker, s=60, alpha=0.9,
                edgecolors="white", linewidths=0.5, zorder=10,
            )

        # Pareto envelope
        env_x, env_y = compute_pareto_envelope(
            df["Target_Mean"].values, df[ycol].values, n_bins=40
        )
        if len(env_x) > 2:
            ax.plot(env_x, env_y, color="red", linewidth=2.5, alpha=0.7,
                    label="Pareto envelope", zorder=8)

        # Correlation of final points
        finals_t = [c["final_target"] for c in conditions]
        finals_m = [c[f"final_{ycol.lower()}" if ycol != "Specificity" else "final_gap"]
                     for c in conditions]
        r = np.corrcoef(finals_t, finals_m)[0, 1]
        ax.text(0.05, 0.95, f"r(finals) = {r:.3f}",
                transform=ax.transAxes, fontsize=10, fontweight="bold", va="top",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="lightyellow", alpha=0.8))

        ax.set_xlabel("Target Expression", fontsize=12)
        ax.set_ylabel(ylabel, fontsize=12)
        ax.grid(True, alpha=0.15)

    # Colorbar for round
    cbar = fig.colorbar(sc, ax=axes, shrink=0.6, pad=0.02)
    cbar.set_label("ISM Round", fontsize=11)

    fig.suptitle(
        f"{celltype_title}: Dense Pareto Landscape ({data['n_points']} points from {data['n_conditions']} conditions)\n"
        f"Every ISM round plotted — color = optimization round (early→late)",
        fontsize=13, y=1.04,
    )

    plt.tight_layout()
    outpath = os.path.join(output_dir, f"01_dense_landscape_{celltype}.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_density_heatmap(data, output_dir, celltype, celltype_title):
    """
    Plot 2: 2D histogram / density of reachable (Target, Background) space.
    """
    df = data["combined"]

    fig, axes = plt.subplots(1, 2, figsize=(16, 7))

    # Left: Target vs Background density
    ax = axes[0]
    h = ax.hist2d(
        df["Target_Mean"], df["Background_Mean"],
        bins=50, cmap="YlOrRd", norm=LogNorm(),
        rasterized=True,
    )
    fig.colorbar(h[3], ax=ax, label="Count (log scale)")

    # Iso-specificity lines
    t_max = df["Target_Mean"].max() * 1.05
    for gap in [0.5, 1.0, 2.0, 5.0, 10.0]:
        t_line = np.linspace(gap, t_max, 100)
        b_line = t_line - gap
        valid = b_line >= 0
        if any(valid):
            ax.plot(t_line[valid], b_line[valid], "w--", alpha=0.3, linewidth=0.8)
            ax.text(t_line[valid][-1], b_line[valid][-1], f"gap={gap:.0f}",
                    fontsize=7, color="white", alpha=0.5)

    # T=B diagonal
    lim = max(ax.get_xlim()[1], ax.get_ylim()[1])
    ax.plot([0, lim], [0, lim], "w:", alpha=0.5, linewidth=1, label="T = B")
    ax.set_xlabel("Target Expression", fontsize=12)
    ax.set_ylabel("Background Expression", fontsize=12)
    ax.set_title("Reachable Expression Space (all rounds)", fontsize=13)
    ax.legend(fontsize=9, loc="upper left")

    # Right: Target vs Log-gap density
    ax = axes[1]
    valid = np.isfinite(df["log_gap"])
    h = ax.hist2d(
        df.loc[valid, "Target_Mean"], df.loc[valid, "log_gap"],
        bins=50, cmap="YlOrRd", norm=LogNorm(),
        rasterized=True,
    )
    fig.colorbar(h[3], ax=ax, label="Count (log scale)")
    ax.set_xlabel("Target Expression", fontsize=12)
    ax.set_ylabel("Log-gap (log T/B)", fontsize=12)
    ax.set_title("Reachable Specificity Space (all rounds)", fontsize=13)

    fig.suptitle(f"{celltype_title}: Density of Designed Sequences in Expression Space",
                 fontsize=14, y=1.02)
    plt.tight_layout()

    outpath = os.path.join(output_dir, f"02_density_heatmap_{celltype}.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_pareto_evolution(data, output_dir, celltype, celltype_title):
    """
    Plot 3: How does the Pareto front evolve over rounds?

    At each round R, take all conditions' values at round R, compute Pareto front.
    """
    conditions = data["conditions"]
    rounds_to_show = [5, 10, 20, 50, 75, 100]

    fig, axes = plt.subplots(1, 2, figsize=(16, 7))

    cmap = plt.cm.plasma
    n_rounds = len(rounds_to_show)

    for ax_idx, (ycol, ylabel) in enumerate([
        ("Specificity", "Specificity (gap)"),
        ("log_gap", "Log-gap"),
    ]):
        ax = axes[ax_idx]

        for i, r in enumerate(rounds_to_show):
            color = cmap(i / (n_rounds - 1))

            # Collect all conditions at round r
            targets_at_r = []
            specs_at_r = []
            for cond in conditions:
                traj = cond["trajectory"]
                row = traj[traj["Round"] == r]
                if len(row) > 0:
                    targets_at_r.append(float(row["Target_Mean"].iloc[0]))
                    specs_at_r.append(float(row[ycol].iloc[0]))

            if len(targets_at_r) < 3:
                continue

            targets_at_r = np.array(targets_at_r)
            specs_at_r = np.array(specs_at_r)

            # Scatter
            ax.scatter(targets_at_r, specs_at_r, color=color, s=30, alpha=0.6, zorder=5)

            # Pareto envelope at this round
            points = np.column_stack([targets_at_r, specs_at_r])
            pareto_idx = []
            for j in range(len(points)):
                dominated = False
                for k in range(len(points)):
                    if j == k:
                        continue
                    if (points[k, 0] >= points[j, 0] and points[k, 1] >= points[j, 1] and
                            (points[k, 0] > points[j, 0] or points[k, 1] > points[j, 1])):
                        dominated = True
                        break
                if not dominated:
                    pareto_idx.append(j)

            if len(pareto_idx) > 1:
                pareto_idx = np.array(pareto_idx)
                sort_order = np.argsort(targets_at_r[pareto_idx])
                ax.plot(
                    targets_at_r[pareto_idx][sort_order],
                    specs_at_r[pareto_idx][sort_order],
                    color=color, linewidth=1.5, alpha=0.7,
                    label=f"Round {r}",
                )

        ax.set_xlabel("Target Expression", fontsize=12)
        ax.set_ylabel(ylabel, fontsize=12)
        ax.legend(fontsize=9, loc="lower right")
        ax.grid(True, alpha=0.15)

    fig.suptitle(
        f"{celltype_title}: Pareto Front Evolution Over Optimization Rounds",
        fontsize=14, y=1.02,
    )
    plt.tight_layout()

    outpath = os.path.join(output_dir, f"03_pareto_evolution_{celltype}.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_target_specificity_tradeoff(data, output_dir, celltype, celltype_title):
    """
    Plot 4: Final-round Target vs Specificity with linear fit + residuals.

    Shows whether there's a systematic trade-off or if the cloud is random.
    """
    conditions = data["conditions"]

    fig, axes = plt.subplots(1, 2, figsize=(16, 7))

    for ax_idx, (metric_key, ylabel) in enumerate([
        ("final_gap", "Specificity (gap)"),
        ("final_log_gap", "Log-gap"),
    ]):
        ax = axes[ax_idx]

        targets = np.array([c["final_target"] for c in conditions])
        metrics = np.array([c[metric_key] for c in conditions])

        # Scatter
        for cond in conditions:
            color = "#E53935" if cond["type"] == "endogenous" else "#2196F3"
            marker = "s" if cond["type"] == "endogenous" else "o"
            ax.scatter(
                cond["final_target"], cond[metric_key],
                color=color, marker=marker, s=80, alpha=0.8,
                edgecolors="white", linewidths=0.5, zorder=5,
            )
            ax.annotate(
                cond["label"],
                (cond["final_target"], cond[metric_key]),
                textcoords="offset points", xytext=(6, 4),
                fontsize=7, alpha=0.7,
            )

        # Linear regression
        slope, intercept, r_value, p_value, std_err = stats.linregress(targets, metrics)
        x_fit = np.linspace(targets.min() * 0.95, targets.max() * 1.05, 100)
        y_fit = slope * x_fit + intercept
        ax.plot(x_fit, y_fit, "k--", alpha=0.4, linewidth=1.5,
                label=f"Linear fit (r={r_value:.3f}, p={p_value:.3f})")

        # 95% prediction interval
        n = len(targets)
        x_mean = targets.mean()
        se_pred = std_err * np.sqrt(1 + 1/n + (x_fit - x_mean)**2 / ((n-1) * targets.std()**2))
        t_crit = stats.t.ppf(0.975, n - 2)
        ax.fill_between(x_fit, y_fit - t_crit * se_pred, y_fit + t_crit * se_pred,
                        alpha=0.1, color="gray", label="95% prediction interval")

        ax.set_xlabel("Target Expression", fontsize=12)
        ax.set_ylabel(ylabel, fontsize=12)
        ax.legend(fontsize=9)
        ax.grid(True, alpha=0.15)

        # Annotate trade-off assessment
        if r_value > 0.7:
            verdict = "No trade-off\n(positive correlation)"
            vcolor = "#4CAF50"
        elif r_value < -0.3:
            verdict = "Trade-off exists\n(negative correlation)"
            vcolor = "#E53935"
        elif abs(r_value) < 0.3:
            verdict = "Independent\n(no correlation)"
            vcolor = "#FF9800"
        else:
            verdict = "Weak relationship"
            vcolor = "#9E9E9E"

        ax.text(0.95, 0.05, verdict, transform=ax.transAxes,
                fontsize=11, fontweight="bold", color=vcolor,
                ha="right", va="bottom",
                bbox=dict(boxstyle="round,pad=0.4", facecolor="white",
                          edgecolor=vcolor, alpha=0.9))

    fig.suptitle(
        f"{celltype_title}: Target Expression vs Specificity — Trade-off Assessment\n"
        f"({len(conditions)} conditions, final round only)",
        fontsize=13, y=1.04,
    )
    plt.tight_layout()

    outpath = os.path.join(output_dir, f"04_tradeoff_assessment_{celltype}.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_extrapolation_estimate(data, output_dir, celltype, celltype_title):
    """
    Plot 5: What would the Pareto front look like with more seeds?

    Bootstrap analysis: subsample conditions, compute Pareto front size,
    extrapolate to larger N.
    """
    conditions = data["conditions"]
    n_total = len(conditions)

    if n_total < 6:
        print(f"  Skipping extrapolation for {celltype}: too few conditions ({n_total})")
        return

    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    for ax_idx, (metric_key, ylabel) in enumerate([
        ("final_gap", "Gap Pareto"),
        ("final_log_gap", "Log-gap Pareto"),
    ]):
        ax = axes[ax_idx]

        targets = np.array([c["final_target"] for c in conditions])
        metrics = np.array([c[metric_key] for c in conditions])

        # Subsample analysis: for each N from 3 to n_total, sample N conditions
        # and compute the Pareto front size
        n_bootstrap = 200
        sample_sizes = list(range(3, n_total + 1))
        pareto_fracs = {n: [] for n in sample_sizes}

        rng = np.random.RandomState(42)
        for n_sample in sample_sizes:
            for _ in range(n_bootstrap):
                idx = rng.choice(n_total, size=n_sample, replace=False)
                sub_t = targets[idx]
                sub_m = metrics[idx]

                # Count Pareto-optimal points
                n_pareto = 0
                for i in range(n_sample):
                    dominated = False
                    for j in range(n_sample):
                        if i == j:
                            continue
                        if (sub_t[j] >= sub_t[i] and sub_m[j] >= sub_m[i] and
                                (sub_t[j] > sub_t[i] or sub_m[j] > sub_m[i])):
                            dominated = True
                            break
                    if not dominated:
                        n_pareto += 1

                pareto_fracs[n_sample].append(n_pareto / n_sample)

        # Plot: fraction of Pareto-optimal vs sample size
        means = [np.mean(pareto_fracs[n]) for n in sample_sizes]
        q25 = [np.percentile(pareto_fracs[n], 25) for n in sample_sizes]
        q75 = [np.percentile(pareto_fracs[n], 75) for n in sample_sizes]

        ax.plot(sample_sizes, means, "b-o", markersize=4, linewidth=2, label="Mean Pareto fraction")
        ax.fill_between(sample_sizes, q25, q75, alpha=0.2, color="blue", label="25-75th percentile")

        # Extrapolate with power law fit: f(N) = a * N^b
        log_n = np.log(sample_sizes)
        log_f = np.log(means)
        valid = np.isfinite(log_f)
        if valid.sum() > 2:
            slope, intercept, _, _, _ = stats.linregress(log_n[valid], log_f[valid])
            n_extrap = np.arange(3, 101)
            f_extrap = np.exp(intercept) * n_extrap ** slope
            ax.plot(n_extrap, f_extrap, "r--", alpha=0.5, linewidth=1.5,
                    label=f"Power law fit (exponent={slope:.2f})")

            # Annotate prediction for N=50, 100
            for n_pred in [50, 100]:
                f_pred = np.exp(intercept) * n_pred ** slope
                n_pareto_pred = f_pred * n_pred
                ax.axvline(x=n_pred, color="gray", alpha=0.2, linestyle=":")
                ax.text(n_pred, f_pred + 0.02,
                        f"N={n_pred}:\n~{f_pred:.0%} Pareto\n(~{n_pareto_pred:.0f} pts)",
                        fontsize=8, ha="center", va="bottom",
                        bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))

        ax.set_xlabel("Number of seeds sampled", fontsize=12)
        ax.set_ylabel("Fraction Pareto-optimal", fontsize=12)
        ax.set_title(ylabel, fontsize=12)
        ax.legend(fontsize=9)
        ax.grid(True, alpha=0.15)
        ax.set_ylim(0, 1.05)

    fig.suptitle(
        f"{celltype_title}: Pareto Front Scaling — How Many Seeds Do We Need?\n"
        f"(Bootstrap from {n_total} existing conditions, extrapolated to N=100)",
        fontsize=13, y=1.04,
    )
    plt.tight_layout()

    outpath = os.path.join(output_dir, f"05_pareto_extrapolation_{celltype}.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def print_summary(all_data):
    """Print summary statistics."""
    print("\n" + "=" * 70)
    print("SUMMARY: Pareto Landscape Analysis")
    print("=" * 70)

    for celltype, data in all_data.items():
        conditions = data["conditions"]
        title = CELLTYPE_TITLES.get(celltype, celltype)
        print(f"\n--- {title} ---")
        print(f"Conditions: {data['n_conditions']}")
        print(f"Total trajectory points: {data['n_points']}")

        targets = [c["final_target"] for c in conditions]
        gaps = [c["final_gap"] for c in conditions]
        log_gaps = [c["final_log_gap"] for c in conditions]

        r_gap = np.corrcoef(targets, gaps)[0, 1]
        r_loggap = np.corrcoef(targets, log_gaps)[0, 1]

        print(f"\nFinal-round correlations:")
        print(f"  Target vs Gap:     r = {r_gap:.3f}")
        print(f"  Target vs Log-gap: r = {r_loggap:.3f}")

        # Spread metrics
        cv_target = np.std(targets) / np.mean(targets)
        cv_gap = np.std(gaps) / np.mean(gaps)
        cv_loggap = np.std(log_gaps) / np.mean(log_gaps)

        print(f"\nCoefficient of Variation:")
        print(f"  Target:  {cv_target:.1%}")
        print(f"  Gap:     {cv_gap:.1%}")
        print(f"  Log-gap: {cv_loggap:.1%}")

        print(f"\nInterpretation:")
        if r_loggap > 0.7:
            print(f"  No Pareto trade-off: high target → high specificity (both metrics)")
            print(f"  More seeds would NOT reveal a trade-off — just fill the positive cloud")
        elif r_loggap < -0.3:
            print(f"  TRADE-OFF EXISTS: more seeds would reveal a clearer Pareto front")
        elif abs(r_loggap) < 0.3:
            print(f"  Target and specificity appear INDEPENDENT")
            print(f"  More seeds would reveal a 2D cloud with a Pareto boundary at the top-right")
        else:
            print(f"  Weak positive correlation — trade-off structure may emerge with more seeds")
            print(f"  The log-gap metric (r={r_loggap:.3f}) shows more potential for trade-off than gap (r={r_gap:.3f})")


def main():
    args = parse_args()
    repo_root = Path(args.repo_root) if args.repo_root else find_repo_root()
    output_dir = repo_root / args.output_dir
    os.makedirs(output_dir, exist_ok=True)

    print("=" * 60)
    print("Dense Pareto Landscape Analysis")
    print("=" * 60)

    # Load ALL data
    print("\n--- Loading all trajectory data ---")
    all_data = discover_and_load(repo_root)

    for celltype, data in all_data.items():
        title = CELLTYPE_TITLES.get(celltype, celltype)
        print(f"\n{'='*60}")
        print(f"Analyzing: {title}")
        print(f"{'='*60}")

        plot_dense_landscape(data, str(output_dir), celltype, title)
        plot_density_heatmap(data, str(output_dir), celltype, title)
        plot_pareto_evolution(data, str(output_dir), celltype, title)
        plot_target_specificity_tradeoff(data, str(output_dir), celltype, title)
        plot_extrapolation_estimate(data, str(output_dir), celltype, title)

    print_summary(all_data)

    print(f"\nAll figures saved to: {output_dir}")
    print("Done.")


if __name__ == "__main__":
    main()
