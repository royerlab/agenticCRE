#!/usr/bin/env python3
"""ISM polishing of peak seeds using DanioDecima.

Runs ISM optimization (decima_optimize) starting from peak-derived seeds
and compares with random-seed baselines.

Arms:
  A: 5 random seeds × 100 rounds (baseline)
  B: Top-5 peak seeds × 100 rounds (peak + ISM)
  C: Top-5 peak seeds × 0 rounds (unmodified peak, free baseline)

Usage:
    # Run a single condition (called by SLURM array job)
    python scripts/peak_seeds/04_run_ism_polishing.py \
        --tissue muscle --condition peak_0 --output-dir results/peak-seeds/muscle/ism_polishing/

    # List all conditions for a tissue (dry-run)
    python scripts/peak_seeds/04_run_ism_polishing.py --tissue muscle --list-conditions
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


def load_config(config_path: str = None) -> dict:
    """Load cell type mapping config."""
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_atac_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def get_conditions(tissue_name: str, input_dir: Path, n_peak_seeds: int = 5, n_random_seeds: int = 5) -> list:
    """Generate list of conditions for a tissue type.

    Returns list of dicts with keys: name, arm, seed_type, sequence, seed_idx
    """
    conditions = []

    # Load peak seeds
    seeds_path = input_dir / tissue_name / "peak_seeds.json"
    validation_path = input_dir / tissue_name / "decima_validation.csv"

    if validation_path.exists():
        # Use DanioDecima-validated ranking
        val_df = pd.read_csv(validation_path)
        val_df = val_df.sort_values("decima_log_gap", ascending=False)
        top_peak_ids = val_df.head(n_peak_seeds)["peak_id"].tolist()

        with open(seeds_path) as f:
            seeds_data = json.load(f)
        seed_lookup = {s["peak_id"]: s for s in seeds_data["seeds"]}

        for i, peak_id in enumerate(top_peak_ids):
            seed = seed_lookup.get(peak_id)
            if seed is None:
                continue
            # Arm B: peak + ISM
            conditions.append({
                "name": f"peak_ism_{i}",
                "arm": "B",
                "seed_type": "peak",
                "sequence": seed["sequence"],
                "peak_id": peak_id,
                "seed_idx": i,
                "max_iterations": 100,
            })
            # Arm C: peak only (no ISM)
            conditions.append({
                "name": f"peak_only_{i}",
                "arm": "C",
                "seed_type": "peak",
                "sequence": seed["sequence"],
                "peak_id": peak_id,
                "seed_idx": i,
                "max_iterations": 0,
            })
    elif seeds_path.exists():
        # Fallback: use ATAC ranking
        with open(seeds_path) as f:
            seeds_data = json.load(f)
        seeds = sorted(seeds_data["seeds"], key=lambda s: s["log_gap_score"], reverse=True)

        for i, seed in enumerate(seeds[:n_peak_seeds]):
            conditions.append({
                "name": f"peak_ism_{i}",
                "arm": "B",
                "seed_type": "peak",
                "sequence": seed["sequence"],
                "peak_id": seed["peak_id"],
                "seed_idx": i,
                "max_iterations": 100,
            })
            conditions.append({
                "name": f"peak_only_{i}",
                "arm": "C",
                "seed_type": "peak",
                "sequence": seed["sequence"],
                "peak_id": seed["peak_id"],
                "seed_idx": i,
                "max_iterations": 0,
            })

    # Arm A: random seeds
    random_seeds = [42, 0, 1, 123, 999][:n_random_seeds]
    for i, rseed in enumerate(random_seeds):
        conditions.append({
            "name": f"random_{rseed}",
            "arm": "A",
            "seed_type": "random",
            "sequence": None,  # will be generated
            "random_seed": rseed,
            "seed_idx": i,
            "max_iterations": 100,
        })

    return conditions


def run_condition(
    condition: dict,
    tissue_config: dict,
    output_dir: Path,
) -> dict:
    """Run a single ISM optimization condition."""
    from agenticcre.sdk.tools.decima_tools import (
        decima_optimize,
        generate_random_sequence,
    )

    celltype = tissue_config["decima_celltype"]
    timepoint = tissue_config["decima_timepoint"]
    name = condition["name"]

    print(f"\n--- Running condition: {name} (arm={condition['arm']}) ---")

    # Get starting sequence
    if condition["seed_type"] == "random":
        start_seq = generate_random_sequence(length=200, seed=condition["random_seed"])
        print(f"  Random seed {condition['random_seed']}: {start_seq[:30]}...")
    else:
        start_seq = condition["sequence"]
        print(f"  Peak seed {condition.get('peak_id', '?')}: {start_seq[:30]}...")

    max_iter = condition["max_iterations"]
    cond_dir = output_dir / name
    cond_dir.mkdir(parents=True, exist_ok=True)

    if max_iter == 0:
        # Arm C: just predict, no optimization
        from agenticcre.sdk.tools.decima_tools import decima_predict, decima_filter_tasks

        pred = decima_predict(sequence=start_seq, return_full=True)
        task_info = decima_filter_tasks(target_celltype=celltype, timepoint=timepoint)
        preds = np.array(pred["predictions"])
        target_mean = float(np.mean(preds[task_info["target_indices"]]))
        bg_mean = float(np.mean(preds[task_info["background_indices"]]))
        eps = 0.01
        log_gap = float(np.log(target_mean + eps) - np.log(bg_mean + eps))

        result = {
            "best_sequence": start_seq,
            "best_score": log_gap,
            "start_score": log_gap,
            "improvement": 0.0,
            "num_iterations": 0,
            "target_mean": target_mean,
            "background_mean": bg_mean,
            "converged": True,
        }

        # Save a single-row CSV for consistency
        csv_path = cond_dir / "optimization.csv"
        pd.DataFrame([{
            "Round": 0,
            "Position": -1,
            "Base": "N",
            "Specificity": log_gap,
            "Target_Mean": target_mean,
            "Background_Mean": bg_mean,
            "Current_Element": start_seq,
            "Time_Elapsed": 0,
            "Convergence_Status": "no_optimization",
        }]).to_csv(csv_path, index=False)
    else:
        # Arms A and B: run ISM optimization
        csv_path = cond_dir / "optimization.csv"
        result = decima_optimize(
            target_celltype=celltype,
            start_sequence=start_seq,
            timepoint=timepoint,
            element_length=200,
            max_iterations=max_iter,
            early_stopping_patience=50,
            min_improvement=0.001,
            verbose=True,
            output_csv=str(csv_path),
            objective_mode="log_gap",
        )

    # Save condition metadata
    meta = {
        "condition": name,
        "arm": condition["arm"],
        "seed_type": condition["seed_type"],
        "celltype": celltype,
        "timepoint": timepoint,
        "max_iterations": max_iter,
        "start_score": result.get("start_score", result.get("best_score")),
        "best_score": result.get("best_score"),
        "improvement": result.get("improvement", 0),
        "num_iterations": result.get("num_iterations", 0),
        "target_mean": result.get("target_mean"),
        "background_mean": result.get("background_mean"),
        "converged": result.get("converged", False),
    }
    if condition["seed_type"] == "peak":
        meta["peak_id"] = condition.get("peak_id", "")
    else:
        meta["random_seed"] = condition.get("random_seed", -1)

    meta_path = cond_dir / "condition_meta.json"
    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=2)

    print(f"  Result: start={meta['start_score']:.3f} → best={meta['best_score']:.3f} "
          f"(+{meta['improvement']:.3f}, {meta['num_iterations']} iters)")

    return meta


def main():
    parser = argparse.ArgumentParser(description="ISM polishing of peak seeds")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, required=True, help="Tissue type to process")
    parser.add_argument("--condition", type=str, default=None,
                        help="Specific condition name (for SLURM array)")
    parser.add_argument("--condition-idx", type=int, default=None,
                        help="Condition index (for SLURM array task ID)")
    parser.add_argument("--input-dir", type=str, default=None)
    parser.add_argument("--output-dir", type=str, default=None)
    parser.add_argument("--list-conditions", action="store_true",
                        help="Print conditions and exit")
    parser.add_argument("--n-peak-seeds", type=int, default=5)
    parser.add_argument("--n-random-seeds", type=int, default=5)
    args = parser.parse_args()

    config = load_config(args.config)

    if args.tissue not in config["tissue_types"]:
        print(f"Unknown tissue '{args.tissue}'. Available: {list(config['tissue_types'].keys())}")
        sys.exit(1)

    tissue_config = config["tissue_types"][args.tissue]
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent

    input_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peak-seeds"
    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = input_dir / args.tissue / "ism_polishing"

    # Get conditions
    conditions = get_conditions(args.tissue, input_dir, args.n_peak_seeds, args.n_random_seeds)

    if args.list_conditions:
        print(f"Conditions for {args.tissue} ({len(conditions)} total):")
        for i, c in enumerate(conditions):
            print(f"  [{i}] {c['name']} (arm={c['arm']}, type={c['seed_type']}, "
                  f"iters={c['max_iterations']})")
        return

    # Select condition to run
    if args.condition_idx is not None:
        if args.condition_idx >= len(conditions):
            print(f"Condition index {args.condition_idx} out of range (max: {len(conditions)-1})")
            sys.exit(1)
        conditions = [conditions[args.condition_idx]]
    elif args.condition:
        matches = [c for c in conditions if c["name"] == args.condition]
        if not matches:
            print(f"Unknown condition '{args.condition}'")
            sys.exit(1)
        conditions = matches

    # Run
    results = []
    for cond in conditions:
        meta = run_condition(cond, tissue_config, output_dir)
        results.append(meta)

    # Summary
    if len(results) > 1:
        print(f"\n{'='*60}")
        print(f"Summary ({args.tissue}):")
        for r in sorted(results, key=lambda x: x["best_score"], reverse=True):
            print(f"  {r['condition']:20s} arm={r['arm']} "
                  f"start={r['start_score']:.3f} best={r['best_score']:.3f}")


if __name__ == "__main__":
    main()
