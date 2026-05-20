#!/usr/bin/env python3
"""
Track OOD distance per ISM round and compare reference sets.

For each ISM trajectory, computes k-mer KNN distance at every round to
see how optimization affects the OOD profile over time. Optionally
compares multiple reference sets (ATAC peaks vs DanioDecima training).

Usage:
    # Single trajectory, both reference sets
    python ood_trajectory.py \
        --trajectory-dir results/seed-exploration-log-gap-midbrain_hindbrain_boundary/ \
        --output-dir results/polygraph_trajectory/

    # Specific reference sets
    python ood_trajectory.py \
        --trajectory-dir results/ \
        --reference-sets zebrafish_atac,decima_train \
        --output-dir results/polygraph_trajectory/
"""

import argparse
import json
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


def find_trajectory_csvs(base_dir: str) -> List[Tuple[str, Path]]:
    """Find all trajectory.csv files and their labels."""
    base = Path(base_dir)
    csvs = sorted(base.glob("**/trajectory.csv"))
    if not csvs:
        # Fall back to optimization CSVs
        csvs = sorted(base.glob("**/*optimization*.csv"))

    results = []
    for csv in csvs:
        label = csv.parent.name
        results.append((label, csv))
    return results


def compute_per_round_ood(
    trajectory_df: pd.DataFrame,
    ref_kmers: np.ndarray,
    seq_column: str = "sequence",
    k: int = 6,
    n_neighbors: int = 10,
) -> pd.DataFrame:
    """Compute OOD metrics for the sequence at each ISM round."""
    import polygraph.sequence as pgseq

    sequences = trajectory_df[seq_column].tolist()
    rounds = trajectory_df.get("round", range(len(sequences)))

    # Compute k-mer embeddings for all rounds at once
    seqs_df = pd.DataFrame({"Sequence": sequences, "Group": "designed"})
    kmer_matrix = pgseq.kmer_frequencies(seqs_df, k=k, normalize=True).values

    # Compute distances per round
    results = []
    for i, (rnd, kmer_vec) in enumerate(zip(rounds, kmer_matrix)):
        dists = np.linalg.norm(ref_kmers - kmer_vec, axis=1)
        sorted_dists = np.sort(dists)
        k_actual = min(n_neighbors, len(sorted_dists))

        seq = sequences[i]
        gc = (seq.upper().count("G") + seq.upper().count("C")) / len(seq)

        results.append({
            "round": int(rnd),
            "knn_distance": float(np.mean(sorted_dists[:k_actual])),
            "nearest_distance": float(sorted_dists[0]),
            "gc_content": gc,
        })

    return pd.DataFrame(results)


def load_reference_kmers(reference_set: str, k: int = 6, max_ref: int = 5000) -> np.ndarray:
    """Load reference set and compute k-mer embeddings."""
    import polygraph.sequence as pgseq
    from agenticcre.polygraph.reference import load_reference_sequences

    ref_df = load_reference_sequences(reference_set, max_sequences=max_ref)
    kmer_matrix = pgseq.kmer_frequencies(ref_df, k=k, normalize=True).values
    return kmer_matrix


def plot_trajectories(
    all_results: Dict[str, Dict[str, pd.DataFrame]],
    output_dir: Path,
):
    """Plot per-round OOD distance for all seeds x reference sets."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ref_sets = list(next(iter(all_results.values())).keys())
    n_refs = len(ref_sets)
    seed_names = list(all_results.keys())

    # Color palette for seeds
    cmap = plt.cm.tab10
    seed_colors = {name: cmap(i % 10) for i, name in enumerate(seed_names)}

    fig, axes = plt.subplots(1, n_refs, figsize=(5 * n_refs, 4), squeeze=False)

    for col, ref_name in enumerate(ref_sets):
        ax = axes[0, col]
        for seed_name in seed_names:
            df = all_results[seed_name][ref_name]
            is_endogenous = "endogenous" in seed_name
            linestyle = "--" if is_endogenous else "-"
            ax.plot(
                df["round"], df["knn_distance"],
                label=seed_name, color=seed_colors[seed_name],
                linewidth=1.2, linestyle=linestyle, alpha=0.8,
            )

        ax.set_xlabel("ISM round", fontsize=8)
        ax.set_ylabel("k-mer KNN distance", fontsize=8)
        ax.set_title(f"Reference: {ref_name}", fontsize=9, fontweight="bold")
        ax.tick_params(axis="both", labelsize=6)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    # Single legend outside
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(
        handles, labels, loc="center right", fontsize=6,
        bbox_to_anchor=(1.15, 0.5), frameon=False,
    )

    fig.suptitle("OOD Distance Per ISM Round", fontsize=10, fontweight="bold")
    fig.tight_layout()
    fig.savefig(output_dir / "ood_trajectory.png", dpi=200, bbox_inches="tight")
    fig.savefig(output_dir / "ood_trajectory.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {output_dir / 'ood_trajectory.png'}")

    # --- GC content trajectory ---
    fig, axes = plt.subplots(1, n_refs, figsize=(5 * n_refs, 4), squeeze=False)

    for col, ref_name in enumerate(ref_sets):
        ax = axes[0, col]
        for seed_name in seed_names:
            df = all_results[seed_name][ref_name]
            is_endogenous = "endogenous" in seed_name
            linestyle = "--" if is_endogenous else "-"
            ax.plot(
                df["round"], df["gc_content"],
                label=seed_name, color=seed_colors[seed_name],
                linewidth=1.2, linestyle=linestyle, alpha=0.8,
            )

        ax.axhspan(0.35, 0.55, alpha=0.08, color="green", label="typical GC range")
        ax.set_xlabel("ISM round", fontsize=8)
        ax.set_ylabel("GC content", fontsize=8)
        ax.set_title(f"GC Content Over ISM Rounds", fontsize=9, fontweight="bold")
        ax.tick_params(axis="both", labelsize=6)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.tight_layout()
    fig.savefig(output_dir / "gc_trajectory.png", dpi=200, bbox_inches="tight")
    fig.savefig(output_dir / "gc_trajectory.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {output_dir / 'gc_trajectory.png'}")

    # --- Reference comparison: overlay both ref sets for each seed ---
    if n_refs >= 2:
        ref_colors = {"zebrafish_atac": "#e74c3c", "decima_train": "#3498db"}
        n_seeds = len(seed_names)
        n_cols = min(4, n_seeds)
        n_rows = (n_seeds + n_cols - 1) // n_cols

        fig, axes = plt.subplots(n_rows, n_cols, figsize=(4 * n_cols, 3 * n_rows), squeeze=False)
        for idx, seed_name in enumerate(seed_names):
            row, col = idx // n_cols, idx % n_cols
            ax = axes[row, col]
            for ref_name in ref_sets:
                df = all_results[seed_name][ref_name]
                color = ref_colors.get(ref_name, f"C{ref_sets.index(ref_name)}")
                ax.plot(
                    df["round"], df["knn_distance"],
                    label=ref_name, color=color, linewidth=1.2, alpha=0.8,
                )
            ax.set_title(seed_name, fontsize=7, fontweight="bold")
            ax.tick_params(axis="both", labelsize=5)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            if idx == 0:
                ax.legend(fontsize=5, frameon=False)

        # Hide empty subplots
        for idx in range(n_seeds, n_rows * n_cols):
            axes[idx // n_cols, idx % n_cols].set_visible(False)

        fig.suptitle("Reference Set Comparison Per Seed", fontsize=10, fontweight="bold")
        fig.supxlabel("ISM round", fontsize=8)
        fig.supylabel("k-mer KNN distance", fontsize=8)
        fig.tight_layout()
        fig.savefig(output_dir / "reference_comparison.png", dpi=200, bbox_inches="tight")
        fig.savefig(output_dir / "reference_comparison.pdf", bbox_inches="tight")
        plt.close(fig)
        print(f"Saved: {output_dir / 'reference_comparison.png'}")


def main():
    parser = argparse.ArgumentParser(description="Track OOD distance per ISM round")
    parser.add_argument("--trajectory-dir", type=str, required=True,
                        help="Directory containing trajectory.csv files (searched recursively)")
    parser.add_argument("--output-dir", type=str, required=True)
    parser.add_argument("--reference-sets", type=str, default="zebrafish_atac,decima_train",
                        help="Comma-separated reference set names")
    parser.add_argument("--k", type=int, default=6)
    parser.add_argument("--max-ref", type=int, default=5000)

    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    ref_names = [r.strip() for r in args.reference_sets.split(",")]

    # Load reference k-mer embeddings
    ref_kmers_dict = {}
    for ref_name in ref_names:
        print(f"Loading reference: {ref_name}...")
        ref_kmers_dict[ref_name] = load_reference_kmers(ref_name, k=args.k, max_ref=args.max_ref)
        print(f"  {ref_kmers_dict[ref_name].shape[0]} sequences")

    # Find trajectory CSVs
    trajectories = find_trajectory_csvs(args.trajectory_dir)
    if not trajectories:
        print(f"No trajectory files found in {args.trajectory_dir}")
        return
    print(f"\nFound {len(trajectories)} trajectories")

    # Compute per-round OOD for each trajectory x reference set
    all_results = {}  # seed_name -> {ref_name -> DataFrame}

    for label, csv_path in trajectories:
        print(f"\nProcessing: {label}")
        traj_df = pd.read_csv(csv_path)

        # Find sequence column
        seq_col = None
        for col in ["sequence", "Sequence", "best_sequence"]:
            if col in traj_df.columns:
                seq_col = col
                break
        if seq_col is None:
            print(f"  Skipping: no sequence column found")
            continue

        seed_results = {}
        for ref_name in ref_names:
            ood_df = compute_per_round_ood(
                traj_df, ref_kmers_dict[ref_name],
                seq_column=seq_col, k=args.k,
            )
            seed_results[ref_name] = ood_df

            # Summary
            r0 = ood_df.iloc[0]["knn_distance"]
            r_last = ood_df.iloc[-1]["knn_distance"]
            delta = r_last - r0
            direction = "increased" if delta > 0 else "decreased"
            print(f"  {ref_name}: round 0={r0:.5f} -> round {len(ood_df)-1}={r_last:.5f} ({direction} by {abs(delta):.5f})")

        all_results[label] = seed_results

    # Save per-round data
    for label, seed_results in all_results.items():
        for ref_name, ood_df in seed_results.items():
            csv_out = output_dir / f"ood_trajectory_{label}_{ref_name}.csv"
            ood_df.to_csv(csv_out, index=False)

    print(f"\nSaved {len(all_results) * len(ref_names)} trajectory CSVs to {output_dir}")

    # Plot
    plot_trajectories(all_results, output_dir)

    # Summary table
    summary_rows = []
    for label, seed_results in all_results.items():
        row = {"seed": label}
        for ref_name, ood_df in seed_results.items():
            row[f"{ref_name}_start"] = round(ood_df.iloc[0]["knn_distance"], 5)
            row[f"{ref_name}_end"] = round(ood_df.iloc[-1]["knn_distance"], 5)
            row[f"{ref_name}_delta"] = round(ood_df.iloc[-1]["knn_distance"] - ood_df.iloc[0]["knn_distance"], 5)
        summary_rows.append(row)

    summary_df = pd.DataFrame(summary_rows)
    summary_path = output_dir / "ood_trajectory_summary.csv"
    summary_df.to_csv(summary_path, index=False)
    print(f"\nSummary table: {summary_path}")
    print(summary_df.to_string(index=False))


if __name__ == "__main__":
    main()
