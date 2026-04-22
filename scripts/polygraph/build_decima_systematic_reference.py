#!/usr/bin/env python3
"""
Systematically tile DanioDecima training windows into non-overlapping 200-mers.

Computes:
1. Aggregate k-mer frequency distribution across ALL ~48M tiles (the true
   training distribution) — saved as a single vector for comparison.
2. A stratified subsample of ~20K tiles for Polygraph compatibility
   (uniformly sampled across genes and positions via reservoir sampling).
3. Per-tile metadata: gene, position, GC content.

Optimized: computes k-mers per entire 524kb window (vectorized), not per tile.

Usage:
    python build_decima_systematic_reference.py --output-dir data/references/
    python build_decima_systematic_reference.py --n-subsample 20000 --output-dir data/references/
"""

import argparse
import sys
import time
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


def whole_sequence_kmer_counts(seq_ints: np.ndarray, k: int = 6) -> np.ndarray:
    """
    Count all k-mers in a full sequence using vectorized rolling hash.
    Marks k-mers containing N (value 4) as invalid.
    Returns count vector of length 4^k.
    """
    n = len(seq_ints)
    n_kmers = 4 ** k
    counts = np.zeros(n_kmers, dtype=np.float64)

    if n < k:
        return counts

    # Rolling hash via convolution with powers of 4
    powers = (4 ** np.arange(k - 1, -1, -1)).astype(np.int64)

    # Sliding window view — zero-copy
    windows = np.lib.stride_tricks.sliding_window_view(seq_ints.astype(np.int64), k)
    indices = windows @ powers  # shape: (n - k + 1,)

    # Mask positions where any base in the k-mer is N (4)
    has_n = np.lib.stride_tricks.sliding_window_view((seq_ints == 4).astype(np.int8), k)
    valid_mask = has_n.sum(axis=1) == 0

    valid_indices = indices[valid_mask]
    # Extra safety: filter any out-of-range indices
    valid_indices = valid_indices[(valid_indices >= 0) & (valid_indices < n_kmers)]

    np.add.at(counts, valid_indices, 1)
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

    print(f"Loading DanioDecima data from {args.h5}", flush=True)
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
        print(f"Genes: {len(indices)} ({args.split} split)", flush=True)
        print(f"Tiles per gene: {n_tiles_per_gene} (non-overlapping {TILE_LEN}bp)", flush=True)
        print(f"Total tiles: {n_total_tiles:,}", flush=True)

        # =====================================================================
        # Phase 1: Aggregate k-mer distribution
        # Strategy: compute k-mers for entire 524kb window at once (fast),
        # then do per-tile N detection and GC only for bookkeeping.
        # =====================================================================
        print(f"\nPhase 1: Aggregate {K}-mer distribution...", flush=True)

        aggregate_kmer = np.zeros(N_KMERS, dtype=np.float64)
        tile_gc_sum = 0.0
        tile_gc_sq_sum = 0.0
        n_valid_tiles = 0
        n_tiles_with_n = 0

        # Reservoir for subsample
        reservoir = []  # (gene_idx, tile_offset_in_window, gene_name)
        reservoir_size = args.n_subsample
        total_valid_seen = 0

        t0 = time.time()

        for gene_count, gene_idx in enumerate(indices):
            if gene_count % 500 == 0:
                elapsed = time.time() - t0
                rate = gene_count / elapsed if elapsed > 0 else 0
                eta = (len(indices) - gene_count) / rate if rate > 0 else 0
                print(f"  Gene {gene_count}/{len(indices)} "
                      f"(valid: {n_valid_tiles:,}, N: {n_tiles_with_n:,}, "
                      f"{rate:.1f} genes/s, ETA: {eta/60:.1f}min)", flush=True)

            # Load full sequence
            full_seq = f["sequences"][gene_idx, :]
            unpadded = full_seq[pad : pad + seq_len]
            gene_name = genes[gene_idx][0].decode()

            # K-mer counts for the entire window (vectorized, ~0.1s per gene)
            gene_kmer = whole_sequence_kmer_counts(unpadded, k=K)
            aggregate_kmer += gene_kmer

            # Per-tile: detect N, compute GC, reservoir sample
            # Reshape into tiles for vectorized operations
            n_usable = n_tiles_per_gene * TILE_LEN
            tiled = unpadded[:n_usable].reshape(n_tiles_per_gene, TILE_LEN)

            # N detection per tile (vectorized)
            has_n_per_tile = np.any(tiled == 4, axis=1)
            n_n_this_gene = int(has_n_per_tile.sum())
            n_tiles_with_n += n_n_this_gene
            valid_mask = ~has_n_per_tile
            n_valid_this_gene = int(valid_mask.sum())
            n_valid_tiles += n_valid_this_gene

            # GC per tile (vectorized)
            if n_valid_this_gene > 0:
                valid_tiles = tiled[valid_mask]
                gc_per_tile = (np.sum(valid_tiles == 1, axis=1) + np.sum(valid_tiles == 2, axis=1)) / TILE_LEN
                tile_gc_sum += gc_per_tile.sum()
                tile_gc_sq_sum += (gc_per_tile ** 2).sum()

                # Reservoir sampling
                valid_indices_in_gene = np.where(valid_mask)[0]
                for local_idx in valid_indices_in_gene:
                    total_valid_seen += 1
                    tile_offset = int(local_idx) * TILE_LEN
                    if len(reservoir) < reservoir_size:
                        reservoir.append((gene_idx, tile_offset, gene_name))
                    else:
                        j = rng.randint(0, total_valid_seen)
                        if j < reservoir_size:
                            reservoir[j] = (gene_idx, tile_offset, gene_name)

        elapsed = time.time() - t0
        print(f"\nPhase 1 complete ({elapsed:.1f}s):", flush=True)
        print(f"  Valid tiles: {n_valid_tiles:,} / {n_total_tiles:,}", flush=True)
        print(f"  Tiles with N: {n_tiles_with_n:,}", flush=True)

        # Normalize
        total_kmers = aggregate_kmer.sum()
        aggregate_kmer_freq = aggregate_kmer / total_kmers if total_kmers > 0 else aggregate_kmer

        gc_mean = tile_gc_sum / n_valid_tiles if n_valid_tiles > 0 else 0
        gc_var = tile_gc_sq_sum / n_valid_tiles - gc_mean ** 2 if n_valid_tiles > 0 else 0
        gc_std = np.sqrt(max(gc_var, 0))
        print(f"  GC content: {gc_mean:.4f} +/- {gc_std:.4f}", flush=True)
        print(f"  Total k-mers counted: {total_kmers:,.0f}", flush=True)

        # Save aggregate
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
        print(f"\nSaved aggregate: {agg_path}", flush=True)

        # =====================================================================
        # Phase 2: Extract subsample sequences
        # =====================================================================
        print(f"\nPhase 2: Extracting {len(reservoir)} subsample sequences...", flush=True)

        subsample_seqs = []
        subsample_meta = []
        for gene_idx, tile_offset, gene_name in reservoir:
            tile_start = pad + tile_offset
            tile_seq = f["sequences"][gene_idx, tile_start : tile_start + TILE_LEN]
            if 4 in tile_seq:
                continue
            seq_str = "".join(INT_TO_BASE[b] for b in tile_seq)
            gc = (seq_str.count("G") + seq_str.count("C")) / TILE_LEN
            subsample_seqs.append(seq_str)
            subsample_meta.append({
                "gene_name": gene_name,
                "position_in_window": tile_offset,
                "gc_content": gc,
            })

    print(f"Subsample: {len(subsample_seqs)} sequences", flush=True)

    sub_gc = np.array([m["gc_content"] for m in subsample_meta])
    print(f"Subsample GC: {sub_gc.mean():.4f} +/- {sub_gc.std():.4f}", flush=True)

    # Save
    suffix = f"systematic_{args.split}_{len(subsample_seqs) // 1000}k"

    tsv_path = output_dir / f"decima_{suffix}_reference.tsv"
    with open(tsv_path, "w") as fout:
        for seq in subsample_seqs:
            fout.write(f"{seq}\treference\n")
    print(f"\nSaved TSV: {tsv_path}", flush=True)

    fasta_path = output_dir / f"decima_{suffix}_reference.fa"
    with open(fasta_path, "w") as fout:
        for i, (seq, meta) in enumerate(zip(subsample_seqs, subsample_meta)):
            fout.write(f">{meta['gene_name']}_pos{meta['position_in_window']}\n{seq}\n")
    print(f"Saved FASTA: {fasta_path}", flush=True)

    meta_df = pd.DataFrame(subsample_meta)
    meta_path = output_dir / f"decima_{suffix}_reference_metadata.csv"
    meta_df.to_csv(meta_path, index=False)
    print(f"Saved metadata: {meta_path}", flush=True)

    print(f"\n{'='*60}", flush=True)
    print(f"SUMMARY", flush=True)
    print(f"{'='*60}", flush=True)
    print(f"Aggregate: {n_valid_tiles:,} tiles, {total_kmers:,.0f} k-mers, GC={gc_mean:.4f}+/-{gc_std:.4f}")
    print(f"Subsample: {len(subsample_seqs)} tiles, GC={sub_gc.mean():.4f}+/-{sub_gc.std():.4f}")
    print(f"Time: {elapsed:.1f}s ({elapsed/60:.1f}min)")


if __name__ == "__main__":
    main()
