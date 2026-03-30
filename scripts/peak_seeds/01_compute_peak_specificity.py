#!/usr/bin/env python3
"""Compute per-peak accessibility specificity scores for target cell types.

For each peak × target cell type, computes log-gap in accessibility space:
    score(peak, target) = log(acc_target + ε) - log(mean(acc_others) + ε)

Reads the zebrahub all_peaks_annotated.csv and outputs ranked peaks per cell type.

Usage:
    # All 5 tissue types
    python scripts/peak_seeds/01_compute_peak_specificity.py

    # Single tissue type
    python scripts/peak_seeds/01_compute_peak_specificity.py --tissue muscle

    # Custom top-N
    python scripts/peak_seeds/01_compute_peak_specificity.py --top-n 100
"""

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml


def load_config(config_path: str = None) -> dict:
    """Load cell type mapping config."""
    if config_path is None:
        # Try relative to script location, then repo root
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_atac_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def load_peaks(config: dict) -> pd.DataFrame:
    """Load all_peaks_annotated.csv from zebrahub."""
    base = config["zebrahub_data"]["base_path"]
    peaks_path = os.path.join(base, config["zebrahub_data"]["peaks_annotated"])
    print(f"Loading peaks from {peaks_path}...")
    df = pd.read_csv(peaks_path, index_col=0)
    print(f"  Loaded {len(df):,} peaks, {len(df.columns)} columns")
    return df


def get_accessibility_columns(df: pd.DataFrame) -> list:
    """Get all accessibility_<celltype> columns (excluding timepoint-aggregate ones)."""
    timepoint_suffixes = ["0somites", "5somites", "10somites", "15somites", "20somites", "30somites"]
    acc_cols = [c for c in df.columns if c.startswith("accessibility_")]
    # Exclude timepoint-aggregate columns
    celltype_cols = [c for c in acc_cols if not any(c.endswith(f"_{tp}") for tp in timepoint_suffixes)]
    return celltype_cols


def compute_specificity(
    df: pd.DataFrame,
    target_col: str,
    all_celltype_cols: list,
    epsilon: float = 0.01,
    alt_col: str = None,
) -> pd.Series:
    """Compute log-gap specificity score for a target cell type.

    If alt_col is provided, target accessibility = max(target_col, alt_col).
    Background = mean of all other cell type columns.
    """
    # Target accessibility
    if alt_col and alt_col in df.columns:
        target_acc = df[[target_col, alt_col]].max(axis=1)
    else:
        target_acc = df[target_col]

    # Background: mean of all other cell type columns
    other_cols = [c for c in all_celltype_cols if c != target_col and c != alt_col]
    background_acc = df[other_cols].mean(axis=1)

    # Log-gap
    log_gap = np.log(target_acc + epsilon) - np.log(background_acc + epsilon)
    return log_gap


def filter_and_rank_peaks(
    df: pd.DataFrame,
    log_gap_scores: pd.Series,
    exclude_types: list,
    top_n: int,
    dedup_distance: int,
) -> pd.DataFrame:
    """Filter by peak type, rank by log-gap, and deduplicate nearby peaks."""
    # Add scores
    result = df.copy()
    result["log_gap_score"] = log_gap_scores

    # Filter peak types
    if "peak_type" in result.columns:
        mask = ~result["peak_type"].isin(exclude_types)
        result = result[mask]
        print(f"  After filtering {exclude_types}: {len(result):,} peaks")

    # Sort by log-gap descending
    result = result.sort_values("log_gap_score", ascending=False)

    # Deduplicate: if multiple peaks overlap within dedup_distance, keep highest
    if dedup_distance > 0 and len(result) > 0:
        keep_idx = []
        used_ranges = []  # list of (chrom, start, end) of kept peaks
        for idx, row in result.iterrows():
            chrom = str(row.get("chrom", ""))
            start = int(row.get("start", 0))
            end = int(row.get("end", 0))
            mid = (start + end) // 2

            overlaps = False
            for used_chrom, used_start, used_end in used_ranges:
                if chrom == used_chrom:
                    used_mid = (used_start + used_end) // 2
                    if abs(mid - used_mid) < dedup_distance:
                        overlaps = True
                        break

            if not overlaps:
                keep_idx.append(idx)
                used_ranges.append((chrom, start, end))

            if len(keep_idx) >= top_n:
                break

        result = result.loc[keep_idx]
        print(f"  After dedup (within {dedup_distance}bp): {len(result)} peaks")

    return result.head(top_n)


def process_tissue(
    df: pd.DataFrame,
    tissue_name: str,
    tissue_config: dict,
    peak_filter: dict,
    output_dir: Path,
) -> pd.DataFrame:
    """Process a single tissue type: compute specificity, filter, rank."""
    print(f"\nProcessing {tissue_name} ({tissue_config['tissue_label']})...")

    target_col = f"accessibility_{tissue_config['atac_celltype']}"
    alt_col = None
    if "atac_celltype_alt" in tissue_config:
        alt_col = f"accessibility_{tissue_config['atac_celltype_alt']}"

    if target_col not in df.columns:
        print(f"  WARNING: {target_col} not found in data. Skipping.")
        return None

    # Get all cell type accessibility columns
    all_acc_cols = get_accessibility_columns(df)

    # Compute specificity
    epsilon = peak_filter.get("epsilon", 0.01)
    log_gap = compute_specificity(df, target_col, all_acc_cols, epsilon, alt_col)

    # Prepare output dataframe
    out = df[["chrom", "start", "end"]].copy()
    out["peak_id"] = df.index
    out["peak_type"] = df.get("peak_type", "unknown")
    out["acc_target"] = df[target_col]
    if alt_col and alt_col in df.columns:
        out["acc_target_alt"] = df[alt_col]
    # Background mean (all non-target cell types)
    other_cols = [c for c in all_acc_cols if c != target_col and c != alt_col]
    out["acc_background"] = df[other_cols].mean(axis=1)
    out["log_gap_score"] = log_gap
    out["leiden_coarse"] = df.get("leiden_coarse", -1)
    out["nearest_gene"] = df.get("nearest_gene", "")
    out["distance_to_tss"] = df.get("distance_to_tss", -1)

    # Save full scored peaks (before filtering)
    out_dir = output_dir / tissue_name
    out_dir.mkdir(parents=True, exist_ok=True)

    full_path = out_dir / "peak_specificity_scores.csv"
    out_sorted = out.sort_values("log_gap_score", ascending=False)
    out_sorted.to_csv(full_path, index=False)
    print(f"  Saved full scores: {full_path} ({len(out_sorted):,} peaks)")

    # Filter and rank
    top_peaks = filter_and_rank_peaks(
        out,
        log_gap,
        exclude_types=peak_filter.get("exclude_types", ["promoter", "exonic"]),
        top_n=peak_filter.get("top_n", 50),
        dedup_distance=peak_filter.get("dedup_distance_bp", 500),
    )

    top_path = out_dir / "top50_peaks.csv"
    top_peaks.to_csv(top_path, index=False)
    print(f"  Saved top peaks: {top_path} ({len(top_peaks)} peaks)")

    # Summary stats
    print(f"  Top peak: {top_peaks.iloc[0]['peak_id']} "
          f"(log_gap={top_peaks.iloc[0]['log_gap_score']:.3f}, "
          f"gene={top_peaks.iloc[0]['nearest_gene']})")
    print(f"  Score range: {top_peaks['log_gap_score'].min():.3f} to "
          f"{top_peaks['log_gap_score'].max():.3f}")

    return top_peaks


def main():
    parser = argparse.ArgumentParser(description="Compute peak accessibility specificity scores")
    parser.add_argument("--config", type=str, default=None, help="Path to config YAML")
    parser.add_argument("--tissue", type=str, default=None,
                        help="Single tissue to process (default: all)")
    parser.add_argument("--top-n", type=int, default=None,
                        help="Override top-N peaks (default: from config)")
    parser.add_argument("--output-dir", type=str, default=None,
                        help="Output directory (default: results/peak-seeds/)")
    args = parser.parse_args()

    config = load_config(args.config)
    peak_filter = config["peak_filter"]
    if args.top_n is not None:
        peak_filter["top_n"] = args.top_n

    # Output directory
    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        output_dir = repo_root / "results" / "peak-seeds"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load peaks
    df = load_peaks(config)

    # Process tissue types
    tissues = config["tissue_types"]
    if args.tissue:
        if args.tissue not in tissues:
            print(f"Unknown tissue '{args.tissue}'. Available: {list(tissues.keys())}")
            sys.exit(1)
        tissues = {args.tissue: tissues[args.tissue]}

    summary = []
    for tissue_name, tissue_config in tissues.items():
        top_peaks = process_tissue(df, tissue_name, tissue_config, peak_filter, output_dir)
        if top_peaks is not None:
            summary.append({
                "tissue": tissue_name,
                "label": tissue_config["tissue_label"],
                "n_peaks": len(top_peaks),
                "top_score": top_peaks["log_gap_score"].max(),
                "median_score": top_peaks["log_gap_score"].median(),
                "min_score": top_peaks["log_gap_score"].min(),
            })

    # Save summary
    if summary:
        summary_df = pd.DataFrame(summary)
        summary_path = output_dir / "peak_seeds_summary.csv"
        summary_df.to_csv(summary_path, index=False)
        print(f"\n{'='*60}")
        print(f"Summary saved to {summary_path}")
        print(summary_df.to_string(index=False))


if __name__ == "__main__":
    main()
