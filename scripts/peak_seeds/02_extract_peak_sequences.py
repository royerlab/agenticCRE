#!/usr/bin/env python3
"""Extract 200bp seed sequences from genome FASTA at peak midpoints.

For each top-ranked peak, extracts center ± 100bp from the GRCz11 genome.
Outputs FASTA (for tools) and JSON (with metadata) per cell type.

Usage:
    # All tissue types (after running 01_compute_peak_specificity.py)
    python scripts/peak_seeds/02_extract_peak_sequences.py

    # Single tissue
    python scripts/peak_seeds/02_extract_peak_sequences.py --tissue muscle
"""

import argparse
import json
import os
import sys
from pathlib import Path

import pandas as pd
import yaml

try:
    import pyfaidx
except ImportError:
    print("ERROR: pyfaidx required. Install with: pip install pyfaidx")
    sys.exit(1)


ELEMENT_LENGTH = 200  # bp


def load_config(config_path: str = None) -> dict:
    """Load cell type mapping config."""
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_atac_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def extract_sequence(fasta: pyfaidx.Fasta, chrom: str, start: int, end: int) -> str:
    """Extract sequence from genome FASTA, handling edge cases."""
    # Normalize chromosome name
    chrom_str = str(chrom)
    if chrom_str not in fasta:
        # Try with 'chr' prefix
        if f"chr{chrom_str}" in fasta:
            chrom_str = f"chr{chrom_str}"
        else:
            return None

    chrom_len = len(fasta[chrom_str])

    # Clamp to chromosome bounds
    start = max(0, start)
    end = min(chrom_len, end)

    if end - start < ELEMENT_LENGTH:
        # Shift window to maintain 200bp
        if start == 0:
            end = min(ELEMENT_LENGTH, chrom_len)
        elif end == chrom_len:
            start = max(0, chrom_len - ELEMENT_LENGTH)

    seq = str(fasta[chrom_str][start:end]).upper()
    return seq


def process_tissue(
    tissue_name: str,
    tissue_config: dict,
    genome_fasta: str,
    input_dir: Path,
    output_dir: Path,
) -> dict:
    """Extract seed sequences for one tissue type."""
    print(f"\nProcessing {tissue_name} ({tissue_config['tissue_label']})...")

    # Load top peaks
    top_peaks_path = input_dir / tissue_name / "top50_peaks.csv"
    if not top_peaks_path.exists():
        print(f"  WARNING: {top_peaks_path} not found. Run 01_compute_peak_specificity.py first.")
        return None

    df = pd.read_csv(top_peaks_path)
    print(f"  Loaded {len(df)} top peaks")

    # Open genome
    fasta = pyfaidx.Fasta(genome_fasta)

    seeds = []
    fasta_records = []
    half_len = ELEMENT_LENGTH // 2  # 100bp

    for _, row in df.iterrows():
        chrom = str(row["chrom"])
        peak_start = int(row["start"])
        peak_end = int(row["end"])
        peak_id = row.get("peak_id", f"{chrom}-{peak_start}-{peak_end}")

        # Use peak midpoint as center
        center = (peak_start + peak_end) // 2
        extract_start = center - half_len
        extract_end = center + half_len

        seq = extract_sequence(fasta, chrom, extract_start, extract_end)
        if seq is None:
            print(f"  WARNING: Could not extract sequence for {peak_id} (chrom={chrom})")
            continue

        if len(seq) != ELEMENT_LENGTH:
            print(f"  WARNING: Sequence for {peak_id} is {len(seq)}bp (expected {ELEMENT_LENGTH})")
            continue

        # Check for too many Ns
        n_count = seq.count("N")
        if n_count > ELEMENT_LENGTH * 0.1:  # >10% N
            print(f"  WARNING: Skipping {peak_id} ({n_count} Ns)")
            continue

        # Replace any remaining Ns with random bases
        if n_count > 0:
            import random
            random.seed(42)
            seq = "".join(random.choice("ACGT") if b == "N" else b for b in seq)

        seed = {
            "peak_id": str(peak_id),
            "chrom": chrom,
            "start": extract_start,
            "end": extract_end,
            "sequence": seq,
            "log_gap_score": float(row.get("log_gap_score", 0)),
            "cluster_id": int(row.get("leiden_coarse", -1)) if not pd.isna(row.get("leiden_coarse", -1)) else -1,
            "peak_type": str(row.get("peak_type", "unknown")),
            "nearest_gene": str(row.get("nearest_gene", "")) if not pd.isna(row.get("nearest_gene", "")) else "",
            "distance_to_tss": int(row.get("distance_to_tss", -1)) if not pd.isna(row.get("distance_to_tss", -1)) else -1,
            "peak_center": center,
            "peak_length": peak_end - peak_start,
        }
        seeds.append(seed)

        # FASTA record
        header = (f">{peak_id} chrom={chrom} start={extract_start} end={extract_end} "
                  f"log_gap={row.get('log_gap_score', 0):.3f} "
                  f"gene={row.get('nearest_gene', 'NA')}")
        fasta_records.append(header)
        fasta_records.append(seq)

    fasta.close()

    # Output
    out_dir = output_dir / tissue_name
    out_dir.mkdir(parents=True, exist_ok=True)

    # FASTA
    fasta_path = out_dir / "peak_seeds.fasta"
    with open(fasta_path, "w") as f:
        f.write("\n".join(fasta_records) + "\n")
    print(f"  Saved {len(seeds)} sequences to {fasta_path}")

    # JSON with metadata
    json_data = {
        "celltype": tissue_config["decima_celltype"],
        "atac_celltype": tissue_config["atac_celltype"],
        "timepoint": tissue_config["decima_timepoint"],
        "tissue_label": tissue_config["tissue_label"],
        "n_seeds": len(seeds),
        "element_length": ELEMENT_LENGTH,
        "genome_assembly": "GRCz11",
        "seeds": seeds,
    }
    json_path = out_dir / "peak_seeds.json"
    with open(json_path, "w") as f:
        json.dump(json_data, f, indent=2)
    print(f"  Saved metadata to {json_path}")

    return json_data


def main():
    parser = argparse.ArgumentParser(description="Extract peak seed sequences from genome")
    parser.add_argument("--config", type=str, default=None, help="Path to config YAML")
    parser.add_argument("--tissue", type=str, default=None, help="Single tissue to process")
    parser.add_argument("--input-dir", type=str, default=None,
                        help="Input directory with top50_peaks.csv (default: results/peak-seeds/)")
    parser.add_argument("--output-dir", type=str, default=None,
                        help="Output directory (default: same as input)")
    args = parser.parse_args()

    config = load_config(args.config)

    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent

    input_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peak-seeds"
    output_dir = Path(args.output_dir) if args.output_dir else input_dir

    genome_fasta = config["genome"]["fasta"]
    if not os.path.exists(genome_fasta):
        print(f"ERROR: Genome FASTA not found: {genome_fasta}")
        sys.exit(1)
    if not os.path.exists(genome_fasta + ".fai"):
        print(f"ERROR: Genome FASTA index not found: {genome_fasta}.fai")
        sys.exit(1)

    # Process tissues
    tissues = config["tissue_types"]
    if args.tissue:
        if args.tissue not in tissues:
            print(f"Unknown tissue '{args.tissue}'. Available: {list(tissues.keys())}")
            sys.exit(1)
        tissues = {args.tissue: tissues[args.tissue]}

    total_seeds = 0
    for tissue_name, tissue_config in tissues.items():
        result = process_tissue(tissue_name, tissue_config, genome_fasta, input_dir, output_dir)
        if result:
            total_seeds += result["n_seeds"]

    print(f"\nTotal: {total_seeds} seed sequences extracted across {len(tissues)} tissue types")


if __name__ == "__main__":
    main()
