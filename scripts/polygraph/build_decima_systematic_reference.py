#!/usr/bin/env python3
"""
Systematically tile DanioDecima training windows into non-overlapping 200-mers.

Computes:
1. Aggregate k-mer frequency distribution across ALL ~48M tiles (the true
   training distribution) — saved as a single vector for comparison.
2. A stratified subsample of ~20K tiles for Polygraph compatibility
   (uniformly sampled across genes and positions).
3. Per-tile metadata: gene, position, GC content.

This is the rigorous version of build_decima_fullwindow_reference.py —
systematic tiling instead of random sampling.

Usage:
    python build_decima_systematic_reference.py --output-dir data/references/
    python build_decima_systematic_reference.py --n-subsample 20000 --output-dir data/references/
"""

import argparse
from collections import Counter
from pathlib import Path

import h5py
import numpy as np
import pandas as pd


H5_PATH = "/hpc/projects/data.science/yangjoon.kim/zebrafish-seq2func-data/celltypes_chrom_split_v1/data.h5"
INT_TO_BASE = {0: "A", 1: "C", 2: "G", 3: "T"}
TILE_LEN = 200
K = 6
N_KMERS = 4 ** K  # 4096


def sequence_to_kmer_counts(seq_ints: np.ndarray, k: int = 6) -> np.ndarray:
    """Convert integer-encoded sequence to k-mer count vector (no Python loop)."""
    n = len(seq_ints)
    if n < k:
        return np.zeros(4 ** k, dtype=np.float64)

    # Compute k-mer indices using rolling hash
    powers = 4 ** np.arange(k - 1, -1, -1)
    # Build all k-mer windows
    indices = np.array([
        np.dot(seq_ints[i:i + k], powers) for i in range(n - k + 1)
    ])

    # Filter out k-mers containing N (value 4 would produce indices > 4^k)
    valid = indices < (4 ** k)
    indices = indices[valid]

    counts = np.zeros(4 ** k, dtype=np.float64)
    if len(indices) > 0:
        np.add.at(counts, indices, 1)
    return counts


def main():
    parser = argparse.ArgumentParser(
        description="Systematically tile DanioDecima training windows"
    )
    parser.add_argument("--output-dir", type=str, required=True)
    parser.add_argument("--h5", type=str, default=H5_PATH)
    parser.add_argument("--split", type=str, default="train")
    parser.add_argument("--n-subsample", type=int, default=20000,
                        help="Number of tiles to subsample for Polygraph reference")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.RandomState(args.seed)

    print(f"Loading DanioDecima data from {args.h5}")
    with h5py.File(args.h5, "r") as f:
        genes = f["genes"][:]
        padded_seq_len = int(f["padded_seq_len"][()])
        seq_len = int(f["seq_len"][()])
        pad = (padded_seq_len - seq_len) // 2

        splits = [g[1].decode() for g in genes]
        if args.split == "all":
            indices = list(range(len(genes)))
        else:
            indices = [i for i, s in enumerate(splits) if s == args.split]

        n_tiles_per_gene = seq_len // TILE_LEN  # 2621
        n_total_tiles = len(indices) * n_tiles_per_gene
        print(f"Genes: {len(indices)} ({args.split} split)")
        print(f"Tiles per gene: {n_tiles_per_gene} (non-overlapping {TILE_LEN}bp)")
        print(f"Total tiles: {n_total_tiles:,}")

        # --- Phase 1: Aggregate k-mer distribution across ALL tiles ---
        print(f"\nPhase 1: Computing aggregate {K}-mer distribution across all {n_total_tiles:,} tiles...")

        aggregate_kmer = np.zeros(N_KMERS, dtype=np.float64)
        tile_gc_sum = 0.0
        tile_gc_sq_sum = 0.0
        n_valid_tiles = 0
        n_tiles_with_n = 0

        # For subsample: collect (gene_idx, tile_idx) pairs for valid tiles
        # We'll reservoir-sample to get exactly n_subsample
        reservoir = []  # list of (gene_idx, tile_start_in_padded, gene_name)
        reservoir_size = args.n_subsample

        for gene_count, gene_idx in enumerate(indices):
            if gene_count % 2000 == 0:
                print(f"  Gene {gene_count}/{len(indices)}... "
                      f"(valid tiles: {n_valid_tiles:,}, skipped N: {n_tiles_with_n:,})")

            # Load full sequence for this gene
            seq_ints = f["sequences"][gene_idx, :]

            for tile_idx in range(n_tiles_per_gene):
                tile_start = pad + tile_idx * TILE_LEN
                tile_seq = seq_ints[tile_start : tile_start + TILE_LEN]

                # Skip tiles with N
                if 4 in tile_seq:
                    n_tiles_with_n += 1
                    continue

                # K-mer counts for this tile
                tile_kmer = sequence_to_kmer_counts(tile_seq, k=K)
                aggregate_kmer += tile_kmer

                # GC content
                gc = (np.sum(tile_seq == 2) + np.sum(tile_seq == 1)) / TILE_LEN  # G=2, C=1
                tile_gc_sum += gc
                tile_gc_sq_sum += gc * gc
                n_valid_tiles += 1

                # Reservoir sampling for subsample
                gene_name = genes[gene_idx][0].decode()
                if len(reservoir) < reservoir_size:
                    reservoir.append((gene_idx, tile_start, gene_name, tile_idx * TILE_LEN))
                else:
                    j = rng.randint(0, n_valid_tiles)
                    if j < reservoir_size:
                        reservoir[j] = (gene_idx, tile_start, gene_name, tile_idx * TILE_LEN)

        print(f"\nPhase 1 complete:")
        print(f"  Valid tiles: {n_valid_tiles:,} / {n_total_tiles:,}")
        print(f"  Tiles with N: {n_tiles_with_n:,}")

        # Normalize aggregate to frequency
        total_kmers = aggregate_kmer.sum()
        aggregate_kmer_freq = aggregate_kmer / total_kmers if total_kmers > 0 else aggregate_kmer

        gc_mean = tile_gc_sum / n_valid_tiles
        gc_std = np.sqrt(tile_gc_sq_sum / n_valid_tiles - gc_mean ** 2)
        print(f"  GC content: {gc_mean:.4f} +/- {gc_std:.4f}")
        print(f"  Total k-mers counted: {total_kmers:,.0f}")

        # --- Save aggregate k-mer distribution ---
        agg_path = output_dir / "decima_systematic_aggregate_kmer.npz"
        np.savez(
            agg_path,
            kmer_freq=aggregate_kmer_freq,
            kmer_counts=aggregate_kmer,
            n_tiles=n_valid_tiles,
            n_tiles_with_n=n_tiles_with_n,
            gc_mean=gc_mean,
            gc_std=gc_std,
            k=K,
            tile_len=TILE_LEN,
        )
        print(f"\nSaved aggregate k-mer distribution: {agg_path}")

        # --- Phase 2: Extract subsample sequences ---
        print(f"\nPhase 2: Extracting {len(reservoir)} subsample sequences...")

        subsample_seqs = []
        subsample_meta = []
        for gene_idx, tile_start, gene_name, pos_in_window in reservoir:
            tile_seq = f["sequences"][gene_idx, tile_start : tile_start + TILE_LEN]
            if 4 in tile_seq:
                continue
            seq_str = "".join(INT_TO_BASE[b] for b in tile_seq)
            gc = (seq_str.count("G") + seq_str.count("C")) / TILE_LEN
            subsample_seqs.append(seq_str)
            subsample_meta.append({
                "gene_name": gene_name,
                "position_in_window": pos_in_window,
                "gc_content": gc,
            })

    print(f"Subsample: {len(subsample_seqs)} sequences")

    sub_gc = np.array([m["gc_content"] for m in subsample_meta])
    print(f"Subsample GC: {sub_gc.mean():.4f} +/- {sub_gc.std():.4f}")

    # Save subsample as Polygraph-format TSV
    suffix = f"systematic_{args.split}_{len(subsample_seqs) // 1000}k"

    tsv_path = output_dir / f"decima_{suffix}_reference.tsv"
    with open(tsv_path, "w") as fout:
        for seq in subsample_seqs:
            fout.write(f"{seq}\treference\n")
    print(f"\nSaved TSV: {tsv_path}")

    fasta_path = output_dir / f"decima_{suffix}_reference.fa"
    with open(fasta_path, "w") as fout:
        for i, (seq, meta) in enumerate(zip(subsample_seqs, subsample_meta)):
            fout.write(f">{meta['gene_name']}_pos{meta['position_in_window']}\n{seq}\n")
    print(f"Saved FASTA: {fasta_path}")

    meta_df = pd.DataFrame(subsample_meta)
    meta_path = output_dir / f"decima_{suffix}_reference_metadata.csv"
    meta_df.to_csv(meta_path, index=False)
    print(f"Saved metadata: {meta_path}")

    # --- Summary ---
    print(f"\n{'='*60}")
    print(f"SUMMARY")
    print(f"{'='*60}")
    print(f"Aggregate distribution: {n_valid_tiles:,} tiles, {total_kmers:,.0f} k-mers")
    print(f"Aggregate GC: {gc_mean:.4f} +/- {gc_std:.4f}")
    print(f"Subsample: {len(subsample_seqs)} tiles (reservoir-sampled)")
    print(f"Subsample GC: {sub_gc.mean():.4f} +/- {sub_gc.std():.4f}")
    print(f"\nFiles:")
    print(f"  Aggregate: {agg_path}")
    print(f"  Subsample TSV: {tsv_path}")
    print(f"  Subsample FASTA: {fasta_path}")
    print(f"  Subsample metadata: {meta_path}")


if __name__ == "__main__":
    main()
