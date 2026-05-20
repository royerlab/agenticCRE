#!/usr/bin/env python3
"""
Build reference set by sampling 200-mers from full DanioDecima training windows.

Unlike build_decima_reference.py (which only extracts the 200bp at the TSS offset),
this script samples 200bp subsequences from random positions across the entire
524kb training windows. This captures the full distribution of DNA the model saw
during training — intergenic, intronic, coding, UTR, and regulatory sequences.

Usage:
    python build_decima_fullwindow_reference.py --n-samples 20000 --output-dir data/references/
    python build_decima_fullwindow_reference.py --n-samples 50000 --output-dir data/references/
"""

import argparse
from collections import Counter
from pathlib import Path

import h5py
import numpy as np


H5_PATH = "/hpc/projects/data.science/yangjoon.kim/zebrafish-seq2func-data/celltypes_chrom_split_v1/data.h5"
INT_TO_BASE = {0: "A", 1: "C", 2: "G", 3: "T"}
SEQ_LENGTH = 200


def main():
    parser = argparse.ArgumentParser(
        description="Sample 200-mers from full DanioDecima training windows"
    )
    parser.add_argument("--n-samples", type=int, default=20000,
                        help="Number of 200bp subsequences to sample")
    parser.add_argument("--output-dir", type=str, required=True)
    parser.add_argument("--h5", type=str, default=H5_PATH)
    parser.add_argument("--split", type=str, default="train",
                        choices=["train", "val", "test", "all"])
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--seq-length", type=int, default=SEQ_LENGTH)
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

        # Valid range for sampling: pad to pad + seq_len - seq_length
        sample_start = pad
        sample_end = pad + seq_len - args.seq_length

        # Select split
        splits = [g[1].decode() for g in genes]
        split_counts = Counter(splits)
        print(f"Total genes: {len(genes)}")
        print(f"Split distribution: {dict(split_counts)}")

        if args.split == "all":
            indices = list(range(len(genes)))
        else:
            indices = [i for i, s in enumerate(splits) if s == args.split]
        print(f"Selected split '{args.split}': {len(indices)} genes")
        print(f"Window size: {seq_len}bp, sampling {args.seq_length}bp subsequences")
        print(f"Valid positions per window: {sample_end - sample_start}")
        print(f"Total possible 200-mers: {len(indices) * (sample_end - sample_start):,}")
        print(f"Sampling: {args.n_samples}")

        # Randomly pick (gene_index, position) pairs
        gene_choices = rng.choice(indices, size=args.n_samples, replace=True)
        pos_choices = rng.randint(sample_start, sample_end, size=args.n_samples)

        sequences = []
        metadata = []
        skipped = 0

        for i, (gene_idx, pos) in enumerate(zip(gene_choices, pos_choices)):
            if i % 5000 == 0 and i > 0:
                print(f"  Extracted {i}/{args.n_samples}...")

            seq_ints = f["sequences"][int(gene_idx), int(pos) : int(pos) + args.seq_length]

            if 4 in seq_ints:  # N base
                skipped += 1
                continue

            seq_str = "".join(INT_TO_BASE[b] for b in seq_ints)
            sequences.append(seq_str)

            gene_name = genes[gene_idx][0].decode()
            offset_in_window = int(pos) - pad
            metadata.append({
                "gene_name": gene_name,
                "position_in_window": offset_in_window,
                "is_tss_region": abs(offset_in_window - 163840) < 1000,
            })

    print(f"Valid sequences: {len(sequences)} (skipped {skipped} with N bases)")

    # GC stats
    gc_values = [(s.count("G") + s.count("C")) / len(s) for s in sequences]
    gc_arr = np.array(gc_values)
    print(f"GC content: {gc_arr.mean():.3f} +/- {gc_arr.std():.3f}")

    # How many from TSS region?
    n_tss = sum(1 for m in metadata if m["is_tss_region"])
    print(f"From TSS region (+/- 1kb): {n_tss}/{len(sequences)} ({100*n_tss/len(sequences):.1f}%)")

    # Save
    suffix = f"fullwindow_{args.split}_{args.n_samples // 1000}k"

    tsv_path = output_dir / f"decima_{suffix}_reference.tsv"
    with open(tsv_path, "w") as f_out:
        for seq in sequences:
            f_out.write(f"{seq}\treference\n")
    print(f"\nSaved TSV: {tsv_path}")

    fasta_path = output_dir / f"decima_{suffix}_reference.fa"
    with open(fasta_path, "w") as f_out:
        for i, (seq, meta) in enumerate(zip(sequences, metadata)):
            f_out.write(f">{meta['gene_name']}_pos{meta['position_in_window']}\n{seq}\n")
    print(f"Saved FASTA: {fasta_path}")

    import pandas as pd
    meta_df = pd.DataFrame(metadata)
    meta_df["gc_content"] = gc_values
    meta_path = output_dir / f"decima_{suffix}_reference_metadata.csv"
    meta_df.to_csv(meta_path, index=False)
    print(f"Saved metadata: {meta_path}")

    print(f"\n=== Summary ===")
    print(f"Reference set: DanioDecima {args.split} full-window {args.seq_length}bp samples")
    print(f"N sequences: {len(sequences)}")
    print(f"Sampled from: {len(set(gene_choices))} unique genes")
    print(f"Position range: 0 - {seq_len}bp")
    print(f"GC content: {gc_arr.mean():.3f} +/- {gc_arr.std():.3f}")


if __name__ == "__main__":
    main()
