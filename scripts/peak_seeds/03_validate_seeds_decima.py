#!/usr/bin/env python3
"""Validate peak seeds with DanioDecima predictions.

Runs each peak seed through decima_predict() and computes expression-space
log-gap scores. Compares ATAC log-gap rank with Decima log-gap rank via
Spearman correlation.

Usage:
    # All tissue types (requires GPU)
    python scripts/peak_seeds/03_validate_seeds_decima.py

    # Single tissue
    python scripts/peak_seeds/03_validate_seeds_decima.py --tissue muscle

    # With SLURM (submit via submit_validation.sh)
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy import stats


def load_config(config_path: str = None) -> dict:
    """Load cell type mapping config."""
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_atac_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def validate_tissue(
    tissue_name: str,
    tissue_config: dict,
    input_dir: Path,
    output_dir: Path,
    cargo_seq: str = None,
) -> pd.DataFrame:
    """Run DanioDecima predictions for all seeds of one tissue type."""
    # Import here so non-GPU environments can still parse the script
    from agenticcre.sdk.tools.decima_tools import (
        decima_predict,
        decima_filter_tasks,
        reset_tools_instance,
    )

    celltype = tissue_config["decima_celltype"]
    timepoint = tissue_config["decima_timepoint"]
    label = tissue_config["tissue_label"]

    print(f"\n{'='*60}")
    print(f"Validating {tissue_name} ({label})")
    print(f"  DanioDecima target: '{celltype}' @ {timepoint}")

    # Load seeds
    seeds_path = input_dir / tissue_name / "peak_seeds.json"
    if not seeds_path.exists():
        print(f"  WARNING: {seeds_path} not found. Run 02_extract_peak_sequences.py first.")
        return None

    with open(seeds_path) as f:
        seeds_data = json.load(f)

    seeds = seeds_data["seeds"]
    print(f"  Loaded {len(seeds)} peak seeds")

    # Get target/background task indices
    task_info = decima_filter_tasks(target_celltype=celltype, timepoint=timepoint)
    target_idx = task_info["target_indices"]
    background_idx = task_info["background_indices"]
    print(f"  Target tasks: {task_info['target_count']}, Background tasks: {task_info['background_count']}")

    epsilon = 0.01
    results = []

    for i, seed in enumerate(seeds):
        seq = seed["sequence"]
        peak_id = seed["peak_id"]

        t0 = time.time()
        predict_kwargs = {"sequence": seq, "return_full": True}
        if cargo_seq is not None:
            predict_kwargs["cargo_seq"] = cargo_seq
        pred = decima_predict(**predict_kwargs)
        elapsed = time.time() - t0

        # Extract target and background predictions
        preds_all = np.array(pred["predictions"])
        target_mean = float(np.mean(preds_all[target_idx]))
        background_mean = float(np.mean(preds_all[background_idx]))

        # Decima log-gap
        decima_log_gap = np.log(target_mean + epsilon) - np.log(background_mean + epsilon)

        results.append({
            "peak_id": peak_id,
            "chrom": seed["chrom"],
            "start": seed["start"],
            "end": seed["end"],
            "atac_log_gap": seed["log_gap_score"],
            "decima_target_mean": target_mean,
            "decima_background_mean": background_mean,
            "decima_log_gap": float(decima_log_gap),
            "decima_overall_mean": float(pred["mean"]),
            "nearest_gene": seed.get("nearest_gene", ""),
            "cluster_id": seed.get("cluster_id", -1),
            "peak_type": seed.get("peak_type", ""),
        })

        if (i + 1) % 10 == 0 or i == 0:
            print(f"  [{i+1}/{len(seeds)}] {peak_id}: "
                  f"ATAC={seed['log_gap_score']:.3f}, "
                  f"Decima={decima_log_gap:.3f} "
                  f"({elapsed:.1f}s)")

    # Convert to DataFrame
    df = pd.DataFrame(results)

    # Compute ranks
    df["rank_atac"] = df["atac_log_gap"].rank(ascending=False).astype(int)
    df["rank_decima"] = df["decima_log_gap"].rank(ascending=False).astype(int)

    # Spearman correlation
    rho, p_val = stats.spearmanr(df["atac_log_gap"], df["decima_log_gap"])
    print(f"\n  Spearman rho = {rho:.3f} (p = {p_val:.2e})")
    print(f"  Top ATAC peak Decima log-gap: {df.loc[df['rank_atac'] == 1, 'decima_log_gap'].values[0]:.3f}")
    print(f"  Top Decima peak ATAC log-gap: {df.loc[df['rank_decima'] == 1, 'atac_log_gap'].values[0]:.3f}")

    # Save
    out_dir = output_dir / tissue_name
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "decima_validation.csv"
    df.to_csv(csv_path, index=False)
    print(f"  Saved validation results to {csv_path}")

    # Save correlation stats
    stats_path = out_dir / "validation_stats.json"
    stats_data = {
        "tissue": tissue_name,
        "celltype": celltype,
        "timepoint": timepoint,
        "n_seeds": len(seeds),
        "spearman_rho": float(rho),
        "spearman_pvalue": float(p_val),
        "atac_log_gap_range": [float(df["atac_log_gap"].min()), float(df["atac_log_gap"].max())],
        "decima_log_gap_range": [float(df["decima_log_gap"].min()), float(df["decima_log_gap"].max())],
        "decima_log_gap_mean": float(df["decima_log_gap"].mean()),
        "decima_log_gap_std": float(df["decima_log_gap"].std()),
    }
    with open(stats_path, "w") as f:
        json.dump(stats_data, f, indent=2)

    # Reset model instance for next tissue type (may have different TSS)
    reset_tools_instance()

    return df


def main():
    parser = argparse.ArgumentParser(description="Validate peak seeds with DanioDecima")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, default=None, help="Single tissue to process")
    parser.add_argument("--input-dir", type=str, default=None)
    parser.add_argument("--output-dir", type=str, default=None)
    parser.add_argument("--cargo-seq", type=str, default=None,
                        help="Override cargo sequence (default: EBFP from decima_tools)")
    args = parser.parse_args()

    config = load_config(args.config)

    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent

    input_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peak-seeds"
    output_dir = Path(args.output_dir) if args.output_dir else input_dir

    tissues = config["tissue_types"]
    if args.tissue:
        if args.tissue not in tissues:
            print(f"Unknown tissue '{args.tissue}'. Available: {list(tissues.keys())}")
            sys.exit(1)
        tissues = {args.tissue: tissues[args.tissue]}

    all_results = []
    total_start = time.time()

    for tissue_name, tissue_config in tissues.items():
        df = validate_tissue(tissue_name, tissue_config, input_dir, output_dir, args.cargo_seq)
        if df is not None:
            df["tissue"] = tissue_name
            all_results.append(df)

    # Aggregate results
    if all_results:
        combined = pd.concat(all_results, ignore_index=True)
        combined_path = output_dir / "all_decima_validation.csv"
        combined.to_csv(combined_path, index=False)

        elapsed = time.time() - total_start
        print(f"\n{'='*60}")
        print(f"Total: {len(combined)} seeds validated in {elapsed:.0f}s")
        print(f"Saved combined results to {combined_path}")

        # Per-tissue summary
        print(f"\nPer-tissue Spearman correlations:")
        for tissue_name in combined["tissue"].unique():
            sub = combined[combined["tissue"] == tissue_name]
            rho, p = stats.spearmanr(sub["atac_log_gap"], sub["decima_log_gap"])
            print(f"  {tissue_name}: rho={rho:.3f} (n={len(sub)})")


if __name__ == "__main__":
    main()
