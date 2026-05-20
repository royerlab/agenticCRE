#!/usr/bin/env python3
"""
Build reference sequence set from DanioDecima training data.

Extracts the 200bp region at the TSS offset (163,840bp into the 524kb window)
from all training split genes. This is the exact position where ISM places
designed regulatory elements, so this reference set represents the model's
training distribution for that position.

Usage:
    python build_decima_reference.py --output-dir data/references/
    python build_decima_reference.py --split train --output-dir data/references/
    python build_decima_reference.py --split all --output-dir data/references/
"""

import argparse
from collections import Counter
from pathlib import Path

import h5py
import numpy as np


# Constants
H5_PATH = "/hpc/projects/data.science/yangjoon.kim/zebrafish-seq2func-data/celltypes_chrom_split_v1/data.h5"
TSS_OFFSET = 163_840
SEQ_LEN = 524_288
INT_TO_BASE = {0: "A", 1: "C", 2: "G", 3: "T"}


def main():
    parser = argparse.ArgumentParser(description="Build reference set from DanioDecima training data")
    parser.add_argument("--output-dir", type=str, required=True)
    parser.add_argument("--h5", type=str, default=H5_PATH)
    parser.add_argument("--split", type=str, default="train", choices=["train", "val", "test", "all"],
                        help="Which data split to use (default: train)")
    parser.add_argument("--seq-length", type=int, default=200, help="Length of extracted sequence")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Loading DanioDecima data from {args.h5}")
    with h5py.File(args.h5, "r") as f:
        genes = f["genes"][:]
        padded_seq_len = int(f["padded_seq_len"][()])
        seq_len = int(f["seq_len"][()])
        pad = (padded_seq_len - seq_len) // 2

        # TSS position in padded coordinates
        tss_pos = pad + TSS_OFFSET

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

        # Extract 200bp at TSS
        sequences = []
        gene_names = []
        gene_splits = []
        skipped_n = 0

        for i in indices:
            seq_ints = f["sequences"][i, tss_pos : tss_pos + args.seq_length]
            if 4 in seq_ints:  # N base
                skipped_n += 1
                continue
            seq_str = "".join(INT_TO_BASE[b] for b in seq_ints)
            sequences.append(seq_str)
            gene_names.append(genes[i][0].decode())
            gene_splits.append(splits[i])

    print(f"Valid sequences: {len(sequences)} (skipped {skipped_n} with N bases)")

    # GC stats
    gc_values = [(s.count("G") + s.count("C")) / len(s) for s in sequences]
    gc_arr = np.array(gc_values)
    print(f"GC content: {gc_arr.mean():.3f} +/- {gc_arr.std():.3f}")

    # Save Polygraph-format TSV
    suffix = args.split
    tsv_path = output_dir / f"decima_{suffix}_tss_reference.tsv"
    with open(tsv_path, "w") as f:
        for seq in sequences:
            f.write(f"{seq}\treference\n")
    print(f"\nSaved TSV: {tsv_path}")

    # Save FASTA
    fasta_path = output_dir / f"decima_{suffix}_tss_reference.fa"
    with open(fasta_path, "w") as f:
        for seq, name, split in zip(sequences, gene_names, gene_splits):
            f.write(f">{name}_{split}\n{seq}\n")
    print(f"Saved FASTA: {fasta_path}")

    # Save metadata
    import pandas as pd
    meta_df = pd.DataFrame({
        "gene_name": gene_names,
        "split": gene_splits,
        "gc_content": gc_values,
    })
    meta_path = output_dir / f"decima_{suffix}_tss_reference_metadata.csv"
    meta_df.to_csv(meta_path, index=False)
    print(f"Saved metadata: {meta_path}")

    print(f"\n=== Summary ===")
    print(f"Reference set: DanioDecima {suffix} split TSS regions")
    print(f"N sequences: {len(sequences)}")
    print(f"Sequence length: {args.seq_length}bp")
    print(f"TSS offset: {TSS_OFFSET}bp into {seq_len}bp window")
    print(f"GC content: {gc_arr.mean():.3f} +/- {gc_arr.std():.3f}")


if __name__ == "__main__":
    main()
