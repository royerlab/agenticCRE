#!/usr/bin/env python3
"""
Build a combined reference set with group labels for Polygraph analysis.

Combines two sources:
- "regulatory": scATAC-seq peaks (biologically defined regulatory elements)
- "genomic": systematic 200bp tiles from DanioDecima training windows
  (the full training distribution)

This enables Polygraph to answer: "is a designed sequence closer to known
regulatory elements or to generic genomic DNA?"

Usage:
    python build_combined_reference.py --output-dir data/references/
"""

import argparse
from pathlib import Path

import pandas as pd


DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "references"


def main():
    parser = argparse.ArgumentParser(description="Build combined reference with group labels")
    parser.add_argument("--output-dir", type=str, default=str(DEFAULT_DATA_DIR))
    parser.add_argument("--atac-tsv", type=str, default=None,
                        help="ATAC reference TSV (default: auto-detect)")
    parser.add_argument("--genomic-tsv", type=str, default=None,
                        help="Genomic reference TSV (default: auto-detect)")
    parser.add_argument("--max-genomic", type=int, default=20000,
                        help="Max genomic sequences to include")
    args = parser.parse_args()

    data_dir = Path(args.output_dir)

    # Load ATAC peaks
    atac_path = Path(args.atac_tsv) if args.atac_tsv else data_dir / "zebrafish_atac_reference.tsv"
    print(f"Loading ATAC peaks: {atac_path}")
    atac_df = pd.read_csv(atac_path, sep="\t", header=None, names=["Sequence", "Group"])
    atac_df["Group"] = "regulatory"
    print(f"  {len(atac_df)} regulatory sequences")

    # Load genomic tiles (prefer systematic, fall back to fullwindow)
    if args.genomic_tsv:
        genomic_path = Path(args.genomic_tsv)
    else:
        # Try systematic first
        candidates = sorted(data_dir.glob("decima_systematic_*_reference.tsv"))
        if candidates:
            genomic_path = candidates[0]
        else:
            candidates = sorted(data_dir.glob("decima_fullwindow_*_reference.tsv"))
            if candidates:
                genomic_path = candidates[0]
            else:
                print("Error: no genomic reference found. Run build_decima_systematic_reference.py first.")
                return

    print(f"Loading genomic tiles: {genomic_path}")
    genomic_df = pd.read_csv(genomic_path, sep="\t", header=None, names=["Sequence", "Group"])
    genomic_df["Group"] = "genomic"

    if len(genomic_df) > args.max_genomic:
        genomic_df = genomic_df.sample(n=args.max_genomic, random_state=42).reset_index(drop=True)
    print(f"  {len(genomic_df)} genomic sequences")

    # Combine
    combined = pd.concat([atac_df, genomic_df], ignore_index=True)
    print(f"\nCombined: {len(combined)} sequences")
    print(f"  regulatory: {(combined['Group'] == 'regulatory').sum()}")
    print(f"  genomic: {(combined['Group'] == 'genomic').sum()}")

    # GC stats per group
    for group in ["regulatory", "genomic"]:
        seqs = combined.loc[combined["Group"] == group, "Sequence"]
        gc = seqs.apply(lambda s: (s.count("G") + s.count("C")) / len(s))
        print(f"  {group} GC: {gc.mean():.4f} +/- {gc.std():.4f}")

    # Save combined TSV (Polygraph format: seq\tgroup)
    out_path = data_dir / "combined_regulatory_genomic_reference.tsv"
    combined.to_csv(out_path, sep="\t", header=False, index=False)
    print(f"\nSaved: {out_path}")

    # Save FASTA with group in header
    fasta_path = data_dir / "combined_regulatory_genomic_reference.fa"
    with open(fasta_path, "w") as f:
        for i, row in combined.iterrows():
            f.write(f">{row['Group']}_{i}\n{row['Sequence']}\n")
    print(f"Saved: {fasta_path}")


if __name__ == "__main__":
    main()
