#!/usr/bin/env python3
"""
Build reference sequence set for Polygraph OOD analysis.

Extracts DNA sequences from zebrahub ATAC peaks and saves them in
Polygraph-compatible format (TSV: sequence\tgroup).

Strategy:
- Sample diverse peaks from the 640K zebrahub ATAC peak set
- Extract central 200bp from each peak (matching ISM-designed sequence length)
- Filter for valid sequences (no Ns, correct length)
- Output: TSV file + FASTA file for downstream use

Usage:
    python build_reference_set.py --n-samples 5000 --output-dir data/references/
    python build_reference_set.py --n-samples 10000 --seq-length 200
"""

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd


# =============================================================================
# Constants
# =============================================================================

GENOME_FASTA = "/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/fasta/genome.fa"
ATAC_PEAKS_CSV = "/hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/data/annotated_data/objects_v2/all_peaks_annotated.csv"

# Default output directory (relative to repo root)
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "references"


def parse_peak_id(peak_id: str):
    """Parse peak ID format 'chr-start-end' into (chrom, start, end)."""
    parts = peak_id.split("-")
    if len(parts) != 3:
        return None
    try:
        chrom = parts[0]
        start = int(parts[1])
        end = int(parts[2])
        return chrom, start, end
    except ValueError:
        return None


def load_genome(fasta_path: str):
    """Load genome using pysam for fast random access."""
    import pysam
    return pysam.FastaFile(fasta_path)


def extract_central_sequence(genome, chrom: str, start: int, end: int, seq_length: int = 200) -> str:
    """Extract central seq_length bp from a peak region."""
    center = (start + end) // 2
    extract_start = center - seq_length // 2
    extract_end = extract_start + seq_length

    if extract_start < 0:
        return ""

    try:
        seq = genome.fetch(chrom, extract_start, extract_end).upper()
        if len(seq) != seq_length:
            return ""
        if "N" in seq:
            return ""
        # Verify only valid bases
        valid = set("ACGT")
        if not all(c in valid for c in seq):
            return ""
        return seq
    except (ValueError, KeyError):
        return ""


def sample_diverse_peaks(peaks_df: pd.DataFrame, n_samples: int, seed: int = 42) -> pd.DataFrame:
    """
    Sample diverse peaks across chromosomes and accessibility levels.

    Stratified sampling: proportional to chromosome representation,
    with bias toward peaks that have clear cell-type specificity.
    """
    rng = np.random.RandomState(seed)

    # Parse coordinates
    coords = peaks_df["Unnamed: 0"].apply(parse_peak_id)
    valid_mask = coords.notna()
    peaks_df = peaks_df[valid_mask].copy()
    coords = coords[valid_mask]

    peaks_df["chrom"] = coords.apply(lambda x: x[0])
    peaks_df["start"] = coords.apply(lambda x: x[1])
    peaks_df["end"] = coords.apply(lambda x: x[2])
    peaks_df["peak_width"] = peaks_df["end"] - peaks_df["start"]

    # Filter: peaks must be at least 200bp wide
    peaks_df = peaks_df[peaks_df["peak_width"] >= 200].copy()

    # Filter: only standard chromosomes (1-25)
    valid_chroms = set(str(i) for i in range(1, 26))
    peaks_df = peaks_df[peaks_df["chrom"].isin(valid_chroms)].copy()

    print(f"Peaks after filtering: {len(peaks_df):,}")

    # Stratified sample by chromosome
    if n_samples >= len(peaks_df):
        print(f"Requested {n_samples} but only {len(peaks_df)} available, using all")
        return peaks_df

    # Proportional allocation per chromosome
    chrom_counts = peaks_df["chrom"].value_counts()
    chrom_fracs = chrom_counts / chrom_counts.sum()

    sampled = []
    remaining = n_samples
    for chrom in sorted(chrom_fracs.index, key=lambda x: int(x)):
        n_chrom = max(1, int(n_samples * chrom_fracs[chrom]))
        n_chrom = min(n_chrom, remaining, chrom_counts[chrom])
        chrom_peaks = peaks_df[peaks_df["chrom"] == chrom]
        sampled.append(chrom_peaks.sample(n=n_chrom, random_state=rng))
        remaining -= n_chrom
        if remaining <= 0:
            break

    # If we still need more, sample from remaining
    result = pd.concat(sampled)
    if len(result) < n_samples:
        remaining_peaks = peaks_df.drop(result.index)
        extra = remaining_peaks.sample(
            n=min(n_samples - len(result), len(remaining_peaks)),
            random_state=rng,
        )
        result = pd.concat([result, extra])

    return result


def main():
    parser = argparse.ArgumentParser(description="Build reference sequence set for Polygraph")
    parser.add_argument("--n-samples", type=int, default=5000, help="Number of reference sequences")
    parser.add_argument("--seq-length", type=int, default=200, help="Sequence length (default: 200bp)")
    parser.add_argument("--output-dir", type=str, default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--genome", type=str, default=GENOME_FASTA)
    parser.add_argument("--peaks", type=str, default=ATAC_PEAKS_CSV)
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # --- Step 1: Load and sample peaks ---
    print(f"Loading ATAC peaks from {args.peaks}...")
    peaks = pd.read_csv(args.peaks)
    print(f"Total peaks: {len(peaks):,}")

    print(f"\nSampling {args.n_samples} diverse peaks...")
    sampled = sample_diverse_peaks(peaks, args.n_samples, seed=args.seed)
    print(f"Sampled: {len(sampled):,} peaks across {sampled['chrom'].nunique()} chromosomes")

    # --- Step 2: Extract sequences ---
    print(f"\nLoading genome from {args.genome}...")
    genome = load_genome(args.genome)

    print(f"Extracting central {args.seq_length}bp from each peak...")
    sequences = []
    metadata = []
    for _, row in sampled.iterrows():
        seq = extract_central_sequence(
            genome, row["chrom"], row["start"], row["end"], args.seq_length
        )
        if seq:
            sequences.append(seq)
            metadata.append({
                "peak_id": row["Unnamed: 0"],
                "chrom": row["chrom"],
                "start": row["start"],
                "end": row["end"],
                "peak_width": row["peak_width"],
                "total_counts": row["total_counts"],
            })

    genome.close()
    print(f"Valid sequences extracted: {len(sequences):,} / {len(sampled):,}")

    # --- Step 3: Save outputs ---

    # Polygraph-format TSV (sequence\tgroup, no header)
    tsv_path = output_dir / "zebrafish_atac_reference.tsv"
    with open(tsv_path, "w") as f:
        for seq in sequences:
            f.write(f"{seq}\treference\n")
    print(f"\nSaved Polygraph TSV: {tsv_path}")

    # FASTA format
    fasta_path = output_dir / "zebrafish_atac_reference.fa"
    with open(fasta_path, "w") as f:
        for i, (seq, meta) in enumerate(zip(sequences, metadata)):
            f.write(f">peak_{i}_{meta['peak_id']}_{meta['chrom']}:{meta['start']}-{meta['end']}\n")
            f.write(f"{seq}\n")
    print(f"Saved FASTA: {fasta_path}")

    # Metadata CSV
    meta_df = pd.DataFrame(metadata)
    meta_df["sequence_idx"] = range(len(meta_df))
    meta_path = output_dir / "zebrafish_atac_reference_metadata.csv"
    meta_df.to_csv(meta_path, index=False)
    print(f"Saved metadata: {meta_path}")

    # Summary statistics
    seq_array = np.array([list(s) for s in sequences])
    gc_content = np.mean((seq_array == "G") | (seq_array == "C"), axis=1)
    print(f"\n=== Reference Set Summary ===")
    print(f"N sequences: {len(sequences)}")
    print(f"Sequence length: {args.seq_length}bp")
    print(f"Chromosomes: {meta_df['chrom'].nunique()}")
    print(f"GC content: {gc_content.mean():.3f} +/- {gc_content.std():.3f}")
    print(f"Peak width range: {meta_df['peak_width'].min()}-{meta_df['peak_width'].max()}bp")
    print(f"Peak width median: {meta_df['peak_width'].median():.0f}bp")


if __name__ == "__main__":
    main()
