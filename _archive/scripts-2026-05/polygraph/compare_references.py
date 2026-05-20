#!/usr/bin/env python3
"""
Rigorous statistical comparison of reference sets for OOD scoring.

For each ISM round across all seeds, computes:
1. Pearson and Spearman correlation between OOD scores from each pair
2. Paired Wilcoxon signed-rank test for systematic bias
3. Bland-Altman analysis (mean difference, limits of agreement)
4. Concordance correlation coefficient (CCC)

Produces paper-quality figures: correlation plots, Bland-Altman plots,
and a summary table.

Usage:
    python compare_references.py \
        --trajectory-dir results/seed-exploration-log-gap-midbrain_hindbrain_boundary/ \
        --reference-sets zebrafish_atac,decima_train,decima_systematic \
        --output-dir results/polygraph_comparison/
"""

import argparse
import itertools
import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from scipy import stats


def load_reference_kmers(reference_set: str, k: int = 6, max_ref: int = 5000) -> np.ndarray:
    """Load reference set and compute k-mer embeddings."""
    import polygraph.sequence as pgseq
    from agenticcre.polygraph.reference import load_reference_sequences
    ref_df = load_reference_sequences(reference_set, max_sequences=max_ref)
    return pgseq.kmer_frequencies(ref_df, k=k, normalize=True).values


def compute_ood_scores(sequences: List[str], ref_kmers: np.ndarray, k: int = 6, n_neighbors: int = 10) -> np.ndarray:
    """Compute KNN distance for each sequence against a reference."""
    import polygraph.sequence as pgseq
    seqs_df = pd.DataFrame({"Sequence": sequences, "Group": "q"})
    query_kmers = pgseq.kmer_frequencies(seqs_df, k=k, normalize=True).values

    scores = []
    for q in query_kmers:
        dists = np.linalg.norm(ref_kmers - q, axis=1)
        sorted_dists = np.sort(dists)
        k_act = min(n_neighbors, len(sorted_dists))
        scores.append(float(np.mean(sorted_dists[:k_act])))
    return np.array(scores)


def concordance_correlation(x: np.ndarray, y: np.ndarray) -> float:
    """Lin's concordance correlation coefficient."""
    mx, my = x.mean(), y.mean()
    sx, sy = x.std(ddof=1), y.std(ddof=1)
    sxy = np.mean((x - mx) * (y - my))
    ccc = 2 * sxy / (sx**2 + sy**2 + (mx - my)**2)
    return float(ccc)


def bland_altman(x: np.ndarray, y: np.ndarray) -> Dict[str, float]:
    """Bland-Altman analysis: mean difference and limits of agreement."""
    diff = x - y
    mean_diff = float(np.mean(diff))
    std_diff = float(np.std(diff, ddof=1))
    return {
        "mean_diff": mean_diff,
        "std_diff": std_diff,
        "lower_loa": mean_diff - 1.96 * std_diff,
        "upper_loa": mean_diff + 1.96 * std_diff,
    }


def find_trajectories(base_dir: str) -> List[Tuple[str, Path]]:
    base = Path(base_dir)
    csvs = sorted(base.glob("**/trajectory.csv"))
    if not csvs:
        csvs = sorted(base.glob("**/*optimization*.csv"))
    return [(csv.parent.name, csv) for csv in csvs]


def plot_results(all_scores: Dict, ref_names: List[str], output_dir: Path):
    """Generate paper-quality comparison figures."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pairs = list(itertools.combinations(ref_names, 2))
    n_pairs = len(pairs)

    # --- Figure 1: Correlation scatter plots ---
    fig, axes = plt.subplots(1, n_pairs, figsize=(4.5 * n_pairs, 4), squeeze=False)

    for col, (ref_a, ref_b) in enumerate(pairs):
        ax = axes[0, col]
        scores_a = all_scores[ref_a]
        scores_b = all_scores[ref_b]

        ax.scatter(scores_a, scores_b, alpha=0.3, s=8, color="#2c3e50", edgecolors="none")

        # Identity line
        lims = [min(scores_a.min(), scores_b.min()), max(scores_a.max(), scores_b.max())]
        margin = (lims[1] - lims[0]) * 0.05
        lims = [lims[0] - margin, lims[1] + margin]
        ax.plot(lims, lims, "--", color="#e74c3c", linewidth=0.8, alpha=0.6)

        # Stats
        r_pearson, p_pearson = stats.pearsonr(scores_a, scores_b)
        r_spearman, p_spearman = stats.spearmanr(scores_a, scores_b)
        ccc = concordance_correlation(scores_a, scores_b)

        ax.text(0.05, 0.95,
                f"Pearson r = {r_pearson:.4f}\nSpearman ρ = {r_spearman:.4f}\nCCC = {ccc:.4f}",
                transform=ax.transAxes, fontsize=6, va="top",
                bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8))

        ax.set_xlabel(f"KNN distance ({ref_a})", fontsize=8)
        ax.set_ylabel(f"KNN distance ({ref_b})", fontsize=8)
        ax.set_title(f"{ref_a} vs {ref_b}", fontsize=9, fontweight="bold")
        ax.tick_params(axis="both", labelsize=6)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.set_xlim(lims)
        ax.set_ylim(lims)
        ax.set_aspect("equal")

    fig.suptitle("Reference Set Correlation (All Seeds × All Rounds)", fontsize=10, fontweight="bold")
    fig.tight_layout()
    fig.savefig(output_dir / "reference_correlation.png", dpi=200, bbox_inches="tight")
    fig.savefig(output_dir / "reference_correlation.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {output_dir / 'reference_correlation.png'}")

    # --- Figure 2: Bland-Altman plots ---
    fig, axes = plt.subplots(1, n_pairs, figsize=(4.5 * n_pairs, 4), squeeze=False)

    for col, (ref_a, ref_b) in enumerate(pairs):
        ax = axes[0, col]
        scores_a = all_scores[ref_a]
        scores_b = all_scores[ref_b]

        mean_ab = (scores_a + scores_b) / 2
        diff_ab = scores_a - scores_b

        ba = bland_altman(scores_a, scores_b)

        ax.scatter(mean_ab, diff_ab, alpha=0.3, s=8, color="#2c3e50", edgecolors="none")
        ax.axhline(ba["mean_diff"], color="#e74c3c", linewidth=1, label=f"Mean: {ba['mean_diff']:.5f}")
        ax.axhline(ba["upper_loa"], color="#3498db", linewidth=0.8, linestyle="--",
                    label=f"+1.96 SD: {ba['upper_loa']:.5f}")
        ax.axhline(ba["lower_loa"], color="#3498db", linewidth=0.8, linestyle="--",
                    label=f"-1.96 SD: {ba['lower_loa']:.5f}")

        ax.set_xlabel(f"Mean KNN distance", fontsize=8)
        ax.set_ylabel(f"Difference ({ref_a} - {ref_b})", fontsize=8)
        ax.set_title(f"Bland-Altman: {ref_a} vs {ref_b}", fontsize=9, fontweight="bold")
        ax.tick_params(axis="both", labelsize=6)
        ax.legend(fontsize=5, frameon=False, loc="upper right")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.tight_layout()
    fig.savefig(output_dir / "bland_altman.png", dpi=200, bbox_inches="tight")
    fig.savefig(output_dir / "bland_altman.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {output_dir / 'bland_altman.png'}")

    # --- Figure 3: Per-seed correlation heatmap ---
    # Compute per-seed Pearson r for each pair
    seed_names = sorted(set(all_scores.get("_seed_labels", [])))
    if not seed_names:
        return

    fig, axes = plt.subplots(1, n_pairs, figsize=(4 * n_pairs, 3.5), squeeze=False)

    for col, (ref_a, ref_b) in enumerate(pairs):
        ax = axes[0, col]
        per_seed_r = []
        for seed in seed_names:
            mask = np.array(all_scores["_seed_labels"]) == seed
            sa = all_scores[ref_a][mask]
            sb = all_scores[ref_b][mask]
            r, _ = stats.pearsonr(sa, sb)
            per_seed_r.append(r)

        bars = ax.barh(range(len(seed_names)), per_seed_r, color="#3498db", alpha=0.7)
        ax.set_yticks(range(len(seed_names)))
        ax.set_yticklabels(seed_names, fontsize=5)
        ax.set_xlabel("Pearson r", fontsize=8)
        ax.set_title(f"{ref_a} vs {ref_b}", fontsize=8, fontweight="bold")
        ax.set_xlim(0.8, 1.0)
        ax.tick_params(axis="x", labelsize=6)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        # Add value labels
        for bar, r in zip(bars, per_seed_r):
            ax.text(r - 0.005, bar.get_y() + bar.get_height() / 2,
                    f"{r:.3f}", va="center", ha="right", fontsize=5, color="white")

    fig.suptitle("Per-Seed Pearson Correlation Between Reference Sets", fontsize=10, fontweight="bold")
    fig.tight_layout()
    fig.savefig(output_dir / "per_seed_correlation.png", dpi=200, bbox_inches="tight")
    fig.savefig(output_dir / "per_seed_correlation.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {output_dir / 'per_seed_correlation.png'}")


def main():
    parser = argparse.ArgumentParser(description="Rigorous reference set comparison")
    parser.add_argument("--trajectory-dir", type=str, required=True)
    parser.add_argument("--reference-sets", type=str, required=True,
                        help="Comma-separated reference set names")
    parser.add_argument("--output-dir", type=str, required=True)
    parser.add_argument("--k", type=int, default=6)
    parser.add_argument("--max-ref", type=int, default=5000)
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    ref_names = [r.strip() for r in args.reference_sets.split(",")]

    # Load references
    ref_kmers = {}
    for name in ref_names:
        print(f"Loading reference: {name}...")
        ref_kmers[name] = load_reference_kmers(name, k=args.k, max_ref=args.max_ref)
        print(f"  {ref_kmers[name].shape[0]} sequences")

    # Find trajectories
    trajectories = find_trajectories(args.trajectory_dir)
    print(f"\nFound {len(trajectories)} trajectories")

    # Compute OOD scores for every sequence at every round
    all_scores = {name: [] for name in ref_names}
    all_scores["_seed_labels"] = []
    all_scores["_rounds"] = []

    for label, csv_path in trajectories:
        print(f"\nProcessing: {label}")
        traj_df = pd.read_csv(csv_path)

        seq_col = None
        for col in ["sequence", "Sequence", "best_sequence"]:
            if col in traj_df.columns:
                seq_col = col
                break
        if seq_col is None:
            continue

        sequences = traj_df[seq_col].tolist()
        rounds = traj_df.get("round", list(range(len(sequences)))).tolist()

        for name in ref_names:
            scores = compute_ood_scores(sequences, ref_kmers[name], k=args.k)
            all_scores[name].extend(scores.tolist())

        all_scores["_seed_labels"].extend([label] * len(sequences))
        all_scores["_rounds"].extend(rounds)

    # Convert to arrays
    for name in ref_names:
        all_scores[name] = np.array(all_scores[name])

    n_total = len(all_scores[ref_names[0]])
    print(f"\nTotal data points: {n_total} (seeds × rounds)")

    # --- Pairwise statistical comparison ---
    pairs = list(itertools.combinations(ref_names, 2))
    results_table = []

    print(f"\n{'='*70}")
    print("STATISTICAL COMPARISON")
    print(f"{'='*70}")

    for ref_a, ref_b in pairs:
        sa = all_scores[ref_a]
        sb = all_scores[ref_b]

        r_pearson, p_pearson = stats.pearsonr(sa, sb)
        r_spearman, p_spearman = stats.spearmanr(sa, sb)
        ccc = concordance_correlation(sa, sb)
        ba = bland_altman(sa, sb)
        wilcoxon_stat, wilcoxon_p = stats.wilcoxon(sa, sb)

        row = {
            "ref_a": ref_a,
            "ref_b": ref_b,
            "n": n_total,
            "pearson_r": round(r_pearson, 6),
            "pearson_p": p_pearson,
            "spearman_rho": round(r_spearman, 6),
            "spearman_p": p_spearman,
            "ccc": round(ccc, 6),
            "wilcoxon_stat": wilcoxon_stat,
            "wilcoxon_p": wilcoxon_p,
            "mean_diff": round(ba["mean_diff"], 7),
            "std_diff": round(ba["std_diff"], 7),
            "lower_loa": round(ba["lower_loa"], 7),
            "upper_loa": round(ba["upper_loa"], 7),
        }
        results_table.append(row)

        print(f"\n--- {ref_a} vs {ref_b} ---")
        print(f"  Pearson r     = {r_pearson:.6f}  (p = {p_pearson:.2e})")
        print(f"  Spearman rho  = {r_spearman:.6f}  (p = {p_spearman:.2e})")
        print(f"  CCC           = {ccc:.6f}")
        print(f"  Wilcoxon      = {wilcoxon_stat:.1f}  (p = {wilcoxon_p:.2e})")
        print(f"  Bland-Altman  = {ba['mean_diff']:.7f} +/- {ba['std_diff']:.7f}")
        print(f"  95% LoA       = [{ba['lower_loa']:.7f}, {ba['upper_loa']:.7f}]")

    # Save results
    results_df = pd.DataFrame(results_table)
    csv_path = output_dir / "reference_comparison_stats.csv"
    results_df.to_csv(csv_path, index=False)
    print(f"\nSaved: {csv_path}")

    # Plot
    plot_results(all_scores, ref_names, output_dir)

    # Save raw scores for reproducibility
    scores_df = pd.DataFrame({
        "seed": all_scores["_seed_labels"],
        "round": all_scores["_rounds"],
        **{name: all_scores[name] for name in ref_names},
    })
    scores_df.to_csv(output_dir / "all_ood_scores.csv", index=False)
    print(f"Saved: {output_dir / 'all_ood_scores.csv'}")


if __name__ == "__main__":
    main()
