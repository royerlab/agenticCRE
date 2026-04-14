#!/usr/bin/env python3
"""
Saturation analysis for reference set size in Polygraph OOD scoring.

Tests whether the reference set size (N) is sufficient by sampling increasing
numbers of ATAC peaks and tracking convergence of:

1. Query-to-reference metrics (using fixed designed sequences as queries):
   - Mean KNN distance to reference
   - OOD percentile
   - Nearest-neighbor distance

2. Internal reference distribution metrics:
   - Median self-distance (pairwise KNN within reference)
   - 5th/25th/75th/95th percentiles of self-distance distribution
   - Mean GC content and std

If metrics plateau, the reference set is "representative enough".

Usage:
    python saturation_analysis.py \
        --query-dir /path/to/ism-trajectories/ \
        --output-dir results/saturation/

    # Custom N values
    python saturation_analysis.py \
        --query-dir /path/to/ism-trajectories/ \
        --n-values 100,250,500,1000,2000,5000,10000,20000 \
        --output-dir results/saturation/
"""

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd


# =============================================================================
# Constants
# =============================================================================

GENOME_FASTA = "/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/fasta/genome.fa"
ATAC_PEAKS_CSV = "/hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/data/annotated_data/objects_v2/all_peaks_annotated.csv"

DEFAULT_N_VALUES = [100, 250, 500, 1000, 2000, 5000, 10000, 20000, 50000]


def load_query_sequences_from_ism_dir(ism_dir: str) -> Tuple[List[str], List[str]]:
    """Extract final sequences from ISM trajectory CSVs."""
    ism_path = Path(ism_dir)
    csv_files = sorted(ism_path.glob("**/*optimization*.csv"))

    sequences = []
    labels = []

    for csv_file in csv_files:
        try:
            df = pd.read_csv(csv_file)
            seq_col = None
            for col in ["sequence", "Sequence", "best_sequence", "optimized_sequence"]:
                if col in df.columns:
                    seq_col = col
                    break
            if seq_col is None:
                continue
            final_seq = df[seq_col].iloc[-1]
            if isinstance(final_seq, str) and len(final_seq) >= 100:
                sequences.append(final_seq.upper())
                labels.append(csv_file.stem)
        except Exception:
            continue

    return sequences, labels


def load_query_sequences_from_fasta(fasta_path: str) -> Tuple[List[str], List[str]]:
    """Load sequences from FASTA file."""
    sequences, labels = [], []
    current_label, current_seq = None, []

    with open(fasta_path) as f:
        for line in f:
            line = line.strip()
            if line.startswith(">"):
                if current_label is not None:
                    sequences.append("".join(current_seq))
                    labels.append(current_label)
                current_label = line[1:].split()[0]
                current_seq = []
            else:
                current_seq.append(line.upper())
    if current_label is not None:
        sequences.append("".join(current_seq))
        labels.append(current_label)

    return sequences, labels


def build_reference_sample(peaks_df: pd.DataFrame, n: int, seed: int, genome) -> List[str]:
    """Sample n peaks and extract central 200bp sequences."""
    from scripts.polygraph.build_reference_set import (
        sample_diverse_peaks,
        extract_central_sequence,
    )

    sampled = sample_diverse_peaks(peaks_df, n, seed=seed)
    sequences = []
    for _, row in sampled.iterrows():
        seq = extract_central_sequence(genome, row["chrom"], row["start"], row["end"], 200)
        if seq:
            sequences.append(seq)
    return sequences


def compute_kmer_matrix(sequences: List[str], k: int = 6) -> np.ndarray:
    """Compute normalized k-mer frequency matrix."""
    import polygraph.sequence as pgseq

    df = pd.DataFrame({"Sequence": sequences, "Group": "x"})
    kmer = pgseq.kmer_frequencies(df, k=k, normalize=True)
    return kmer.values


def compute_metrics(
    query_kmers: np.ndarray,
    ref_kmers: np.ndarray,
    n_neighbors: int = 10,
    n_self_sample: int = 500,
    seed: int = 42,
) -> Dict[str, float]:
    """Compute query-to-ref and internal reference metrics."""
    rng = np.random.RandomState(seed)

    # --- Query-to-reference metrics ---
    query_knn_dists = []
    query_nearest_dists = []

    for q in query_kmers:
        dists = np.linalg.norm(ref_kmers - q, axis=1)
        sorted_dists = np.sort(dists)
        k_actual = min(n_neighbors, len(sorted_dists))
        query_nearest_dists.append(float(sorted_dists[0]))
        query_knn_dists.append(float(np.mean(sorted_dists[:k_actual])))

    # Reference self-distances for OOD percentile
    n_sample = min(n_self_sample, len(ref_kmers))
    sample_idx = rng.choice(len(ref_kmers), n_sample, replace=False)
    ref_self_knn = []
    for i in sample_idx:
        dists_i = np.linalg.norm(ref_kmers - ref_kmers[i], axis=1)
        sorted_i = np.sort(dists_i)
        k_actual = min(n_neighbors, len(sorted_i) - 1)
        ref_self_knn.append(float(np.mean(sorted_i[1 : k_actual + 1])))  # exclude self
    ref_self_knn = np.array(ref_self_knn)

    # OOD percentile for each query
    ood_percentiles = []
    for qd in query_knn_dists:
        ood_percentiles.append(float(np.mean(ref_self_knn < qd) * 100))

    # --- Internal reference distribution metrics ---
    # Pairwise KNN within reference (sampled)
    ref_self_nearest = []
    for i in sample_idx:
        dists_i = np.linalg.norm(ref_kmers - ref_kmers[i], axis=1)
        ref_self_nearest.append(float(np.sort(dists_i)[1]))  # nearest non-self

    ref_self_nearest = np.array(ref_self_nearest)

    return {
        # Query metrics
        "query_mean_knn_dist": float(np.mean(query_knn_dists)),
        "query_std_knn_dist": float(np.std(query_knn_dists)),
        "query_mean_nearest_dist": float(np.mean(query_nearest_dists)),
        "query_mean_ood_percentile": float(np.mean(ood_percentiles)),
        "query_std_ood_percentile": float(np.std(ood_percentiles)),
        # Internal reference distribution
        "ref_self_knn_median": float(np.median(ref_self_knn)),
        "ref_self_knn_p5": float(np.percentile(ref_self_knn, 5)),
        "ref_self_knn_p25": float(np.percentile(ref_self_knn, 25)),
        "ref_self_knn_p75": float(np.percentile(ref_self_knn, 75)),
        "ref_self_knn_p95": float(np.percentile(ref_self_knn, 95)),
        "ref_self_knn_mean": float(np.mean(ref_self_knn)),
        "ref_self_knn_std": float(np.std(ref_self_knn)),
        "ref_self_nearest_median": float(np.median(ref_self_nearest)),
        "ref_self_nearest_p5": float(np.percentile(ref_self_nearest, 5)),
        "ref_self_nearest_p95": float(np.percentile(ref_self_nearest, 95)),
    }


def plot_saturation(results_df: pd.DataFrame, output_dir: Path):
    """Generate saturation plots."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    n_values = results_df["n_ref"].values

    fig, axes = plt.subplots(2, 2, figsize=(12, 10))

    # --- Panel A: Query KNN distance ---
    ax = axes[0, 0]
    ax.errorbar(
        n_values,
        results_df["query_mean_knn_dist"],
        yerr=results_df["query_std_knn_dist"],
        marker="o", capsize=4, color="#e74c3c", linewidth=2,
    )
    ax.set_xlabel("Reference set size (N)")
    ax.set_ylabel("Mean KNN distance")
    ax.set_title("A. Query-to-Reference KNN Distance")
    ax.set_xscale("log")
    ax.grid(True, alpha=0.3)

    # --- Panel B: OOD percentile ---
    ax = axes[0, 1]
    ax.errorbar(
        n_values,
        results_df["query_mean_ood_percentile"],
        yerr=results_df["query_std_ood_percentile"],
        marker="s", capsize=4, color="#3498db", linewidth=2,
    )
    ax.axhline(50, color="grey", linestyle="--", alpha=0.5, label="50th percentile")
    ax.set_xlabel("Reference set size (N)")
    ax.set_ylabel("OOD percentile (%)")
    ax.set_title("B. Query OOD Percentile")
    ax.set_xscale("log")
    ax.legend()
    ax.grid(True, alpha=0.3)

    # --- Panel C: Internal reference self-distance distribution ---
    ax = axes[1, 0]
    ax.fill_between(
        n_values,
        results_df["ref_self_knn_p5"],
        results_df["ref_self_knn_p95"],
        alpha=0.15, color="#2ecc71", label="5th-95th pctl",
    )
    ax.fill_between(
        n_values,
        results_df["ref_self_knn_p25"],
        results_df["ref_self_knn_p75"],
        alpha=0.3, color="#2ecc71", label="25th-75th pctl",
    )
    ax.plot(
        n_values, results_df["ref_self_knn_median"],
        marker="^", color="#27ae60", linewidth=2, label="median",
    )
    ax.set_xlabel("Reference set size (N)")
    ax.set_ylabel("Self KNN distance")
    ax.set_title("C. Internal Reference Distribution")
    ax.set_xscale("log")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    # --- Panel D: Nearest-neighbor distance (ref internal) ---
    ax = axes[1, 1]
    ax.fill_between(
        n_values,
        results_df["ref_self_nearest_p5"],
        results_df["ref_self_nearest_p95"],
        alpha=0.2, color="#9b59b6", label="5th-95th pctl",
    )
    ax.plot(
        n_values, results_df["ref_self_nearest_median"],
        marker="D", color="#8e44ad", linewidth=2, label="median",
    )
    ax.set_xlabel("Reference set size (N)")
    ax.set_ylabel("Nearest-neighbor distance")
    ax.set_title("D. Reference Nearest-Neighbor Distance")
    ax.set_xscale("log")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    fig.suptitle("Reference Set Saturation Analysis", fontsize=14, fontweight="bold")
    fig.tight_layout()
    fig.savefig(output_dir / "saturation_analysis.png", dpi=150)
    fig.savefig(output_dir / "saturation_analysis.pdf")
    plt.close(fig)
    print(f"Saved plot: {output_dir / 'saturation_analysis.png'}")


def main():
    parser = argparse.ArgumentParser(description="Saturation analysis for reference set size")

    query_group = parser.add_mutually_exclusive_group(required=True)
    query_group.add_argument("--query-dir", type=str, help="ISM trajectory directory")
    query_group.add_argument("--query-fasta", type=str, help="FASTA with query sequences")

    parser.add_argument("--output-dir", type=str, required=True)
    parser.add_argument(
        "--n-values", type=str, default=None,
        help="Comma-separated N values (default: 100,250,500,1000,2000,5000,10000,20000,50000)",
    )
    parser.add_argument("--k", type=int, default=6, help="K-mer size")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--genome", type=str, default=GENOME_FASTA)
    parser.add_argument("--peaks", type=str, default=ATAC_PEAKS_CSV)

    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    n_values = [int(x) for x in args.n_values.split(",")] if args.n_values else DEFAULT_N_VALUES

    # --- Load query sequences ---
    if args.query_dir:
        query_seqs, query_labels = load_query_sequences_from_ism_dir(args.query_dir)
    else:
        query_seqs, query_labels = load_query_sequences_from_fasta(args.query_fasta)

    if not query_seqs:
        print("Error: no query sequences loaded")
        sys.exit(1)

    print(f"Query sequences: {len(query_seqs)} ({', '.join(query_labels[:5])}{'...' if len(query_labels) > 5 else ''})")

    # Precompute query k-mers
    query_kmers = compute_kmer_matrix(query_seqs, k=args.k)

    # --- Load peaks ---
    print(f"\nLoading ATAC peaks...")
    peaks = pd.read_csv(args.peaks)

    # Import helpers from sibling build script
    import importlib.util
    _build_script = Path(__file__).resolve().parent / "build_reference_set.py"
    _spec = importlib.util.spec_from_file_location("build_reference_set", _build_script)
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    sample_diverse_peaks = _mod.sample_diverse_peaks
    extract_central_sequence = _mod.extract_central_sequence
    load_genome = _mod.load_genome

    print(f"Loading genome...")
    genome = load_genome(args.genome)

    # --- Run saturation analysis ---
    results = []
    for n in n_values:
        t0 = time.time()
        print(f"\n--- N = {n:,} ---")

        # Sample and extract reference sequences
        sampled = sample_diverse_peaks(peaks, n, seed=args.seed)
        ref_seqs = []
        for _, row in sampled.iterrows():
            seq = extract_central_sequence(genome, row["chrom"], row["start"], row["end"], 200)
            if seq:
                ref_seqs.append(seq)

        actual_n = len(ref_seqs)
        print(f"  Extracted: {actual_n:,} valid sequences")

        # Compute k-mers
        ref_kmers = compute_kmer_matrix(ref_seqs, k=args.k)

        # Compute metrics
        metrics = compute_metrics(query_kmers, ref_kmers, n_neighbors=10, seed=args.seed)
        metrics["n_ref"] = actual_n
        metrics["n_requested"] = n

        # GC content
        ref_gc = []
        for s in ref_seqs:
            ref_gc.append((s.count("G") + s.count("C")) / len(s))
        metrics["ref_gc_mean"] = float(np.mean(ref_gc))
        metrics["ref_gc_std"] = float(np.std(ref_gc))

        elapsed = time.time() - t0
        metrics["elapsed_sec"] = round(elapsed, 1)

        results.append(metrics)
        print(f"  Query KNN dist:  {metrics['query_mean_knn_dist']:.6f}")
        print(f"  Query OOD pctl:  {metrics['query_mean_ood_percentile']:.1f}%")
        print(f"  Ref self median: {metrics['ref_self_knn_median']:.6f}")
        print(f"  Ref NN median:   {metrics['ref_self_nearest_median']:.6f}")
        print(f"  Time: {elapsed:.1f}s")

    genome.close()

    # --- Save results ---
    results_df = pd.DataFrame(results)
    csv_path = output_dir / "saturation_results.csv"
    results_df.to_csv(csv_path, index=False)
    print(f"\nSaved results: {csv_path}")

    # Plot
    plot_saturation(results_df, output_dir)

    # Summary
    print(f"\n{'='*60}")
    print("SATURATION SUMMARY")
    print(f"{'='*60}")
    last = results[-1]
    second_last = results[-2] if len(results) > 1 else results[-1]
    delta_knn = abs(last["query_mean_knn_dist"] - second_last["query_mean_knn_dist"])
    delta_pctl = abs(last["query_mean_ood_percentile"] - second_last["query_mean_ood_percentile"])
    print(f"Final N={last['n_ref']:,}:")
    print(f"  Query KNN dist:     {last['query_mean_knn_dist']:.6f} (delta from prev: {delta_knn:.6f})")
    print(f"  Query OOD pctl:     {last['query_mean_ood_percentile']:.1f}% (delta: {delta_pctl:.1f}%)")
    print(f"  Ref self KNN med:   {last['ref_self_knn_median']:.6f}")
    print(f"  Ref NN median:      {last['ref_self_nearest_median']:.6f}")

    if delta_knn < 0.001 and delta_pctl < 2.0:
        print(f"\n  --> SATURATED: metrics stable between N={second_last['n_ref']:,} and N={last['n_ref']:,}")
    else:
        print(f"\n  --> NOT YET SATURATED: consider increasing N beyond {last['n_ref']:,}")


if __name__ == "__main__":
    main()
