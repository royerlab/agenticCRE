#!/usr/bin/env python3
"""Run a single-seed ISM condition from the parts-list sweep.

Builds the condition list for a tissue (arms A=random, B=endogenous, C=parts-list)
and runs one condition selected by --condition-idx. Intended to be driven by the
SLURM array wrapper in 04_submit_ism_sweep.sh.

Usage:
    # Dry run - enumerate conditions
    python scripts/peaks_parts_list/05_run_ism_one_seed.py --tissue muscle --list

    # Run one condition
    python scripts/peaks_parts_list/05_run_ism_one_seed.py \
        --tissue muscle --condition-idx 0

    # Ad-hoc: run an arbitrary sequence
    python scripts/peaks_parts_list/05_run_ism_one_seed.py \
        --tissue muscle --start-sequence <200bp> --max-iterations 5 --name adhoc
"""

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml


def load_config(config_path: str = None) -> dict:
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_parts_list_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def _load_parts_list_seeds(tissue_dir: Path, n: int) -> list[dict]:
    """Rank parts-list candidates: prefer Decima log-gap (if 03 was run), else V3 z-score."""
    seeds_path = tissue_dir / "seeds.json"
    if not seeds_path.exists():
        return []
    with open(seeds_path) as f:
        seeds_data = json.load(f)
    seeds = seeds_data["sequences"]

    val_path = tissue_dir / "decima_validation.csv"
    if val_path.exists():
        val = pd.read_csv(val_path).sort_values("decima_log_gap", ascending=False)
        ordered_ids = val.head(n)["peak_id"].tolist()
        lookup = {str(s["peak_id"]): s for s in seeds}
        return [lookup[pid] for pid in ordered_ids if pid in lookup]

    return sorted(seeds, key=lambda s: s.get("v3_zscore", 0), reverse=True)[:n]


def _load_endogenous_seeds(repo_root: Path, tissue_config: dict, n: int) -> list[dict]:
    """Load endogenous seeds from scripts/seed_exploration output, else from marker genes.

    First looks for a prebuilt endogenous_sequences_{celltype}.json in seed_exploration;
    falls back to warning + empty list (user must run prep step).
    """
    celltype = tissue_config["decima_celltype"]
    slug = celltype.replace(" ", "_")
    archived = repo_root / "_archive" / "scripts-2026-05" / "seed_exploration"
    candidates = [
        archived / f"endogenous_sequences_{slug}.json",
        archived / "endogenous_sequences.json",
        repo_root / "scripts" / "seed_exploration" / f"endogenous_sequences_{slug}.json",
        repo_root / "scripts" / "seed_exploration" / "endogenous_sequences.json",
    ]
    for p in candidates:
        if p.exists():
            with open(p) as f:
                data = json.load(f)
            seqs = data.get("sequences", [])
            # Filter to this celltype if the file is multi-celltype
            if seqs and "celltype" in seqs[0]:
                seqs = [s for s in seqs if s.get("celltype") == celltype]
            elif data.get("celltype") and data["celltype"] != celltype:
                continue
            return seqs[:n]
    print(f"  [endogenous] No prebuilt file for '{celltype}'. "
          f"Run _archive/scripts-2026-05/seed_exploration/01_prepare_endogenous_sequences.py "
          f"(archived; kept for the record) --celltype \"{celltype}\" first.")
    return []


def build_conditions(tissue_name: str, tissue_config: dict, config: dict,
                     input_dir: Path, repo_root: Path) -> list[dict]:
    sweep_cfg = config.get("ism_sweep", {})
    n_random = int(sweep_cfg.get("n_random_seeds", 5))
    n_endogenous = int(sweep_cfg.get("n_endogenous_seeds", 5))
    n_parts = int(sweep_cfg.get("n_parts_list_seeds", 5))
    random_seeds = sweep_cfg.get("random_seeds", [42, 0, 1, 123, 999])[:n_random]
    max_iter = int(sweep_cfg.get("max_iterations", 100))

    conditions: list[dict] = []

    for i, rseed in enumerate(random_seeds):
        conditions.append({
            "name": f"random_{rseed}",
            "arm": "A",
            "seed_type": "random",
            "random_seed": int(rseed),
            "seed_idx": i,
            "max_iterations": max_iter,
        })

    tissue_dir = input_dir / tissue_name

    endog = _load_endogenous_seeds(repo_root, tissue_config, n_endogenous)
    for i, s in enumerate(endog):
        conditions.append({
            "name": f"endogenous_{s.get('gene', i)}",
            "arm": "B",
            "seed_type": "endogenous",
            "sequence": s["sequence"],
            "gene": s.get("gene", f"gene_{i}"),
            "seed_idx": i,
            "max_iterations": max_iter,
        })

    parts = _load_parts_list_seeds(tissue_dir, n_parts)
    for i, s in enumerate(parts):
        conditions.append({
            "name": f"parts_list_{i}_{s['peak_id']}",
            "arm": "C",
            "seed_type": "parts_list",
            "sequence": s["sequence"],
            "peak_id": s["peak_id"],
            "seed_idx": i,
            "window_mode": s.get("window_mode", "unknown"),
            "v3_zscore": s.get("v3_zscore", 0.0),
            "max_iterations": max_iter,
        })

    return conditions


def run_condition(condition: dict, tissue_config: dict, config: dict,
                  output_dir: Path) -> dict:
    from agenticcre.sdk.tools.decima_tools import (
        decima_optimize, generate_random_sequence,
    )

    celltype = tissue_config["decima_celltype"]
    timepoint = tissue_config["decima_timepoint"]
    construct_cfg = config.get("construct", {})
    sweep_cfg = config.get("ism_sweep", {})

    name = condition["name"]
    print(f"\n--- {name} (arm={condition['arm']}, type={condition['seed_type']}) ---")

    if condition["seed_type"] == "random":
        start_seq = generate_random_sequence(length=200, seed=condition["random_seed"])
    else:
        start_seq = condition["sequence"]
    print(f"  start[:30]: {start_seq[:30]}...")

    cond_dir = output_dir / name
    cond_dir.mkdir(parents=True, exist_ok=True)
    csv_path = cond_dir / "optimization.csv"

    opt_kwargs = dict(
        target_celltype=celltype,
        start_sequence=start_seq,
        timepoint=timepoint,
        element_length=200,
        max_iterations=int(condition.get("max_iterations", sweep_cfg.get("max_iterations", 100))),
        early_stopping_patience=int(sweep_cfg.get("early_stopping_patience", 50)),
        min_improvement=float(sweep_cfg.get("min_improvement", 0.001)),
        verbose=True,
        output_csv=str(csv_path),
        objective_mode=sweep_cfg.get("objective_mode", "log_gap"),
    )
    # See note in 03_validate_seeds_decima.py: cargo_seq has a non-None default
    # (EBFP), so passing fp_name alongside triggers a "both specified" check.
    # Default cargo path already yields EBFP; only pass insertion_site.
    if construct_cfg.get("insertion_site"):
        opt_kwargs["insertion_site"] = construct_cfg["insertion_site"]

    t0 = time.time()
    result = decima_optimize(**opt_kwargs)
    elapsed = time.time() - t0

    meta = {
        "condition": name,
        "arm": condition["arm"],
        "seed_type": condition["seed_type"],
        "celltype": celltype,
        "timepoint": timepoint,
        "max_iterations": opt_kwargs["max_iterations"],
        "start_score": result.get("start_score"),
        "best_score": result.get("best_score"),
        "improvement": result.get("improvement", 0.0),
        "num_iterations": result.get("num_iterations", 0),
        "target_mean": result.get("target_mean"),
        "background_mean": result.get("background_mean"),
        "converged": bool(result.get("converged", False)),
        "wallclock_sec": elapsed,
    }
    for k in ("peak_id", "gene", "random_seed", "window_mode", "v3_zscore"):
        if k in condition:
            meta[k] = condition[k]

    with open(cond_dir / "condition_meta.json", "w") as f:
        json.dump(meta, f, indent=2)
    print(f"  Done in {elapsed:.0f}s: start={meta['start_score']:.3f} → best={meta['best_score']:.3f}")

    return meta


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a single-seed ISM condition")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, required=True)
    parser.add_argument("--condition-idx", type=int, default=None)
    parser.add_argument("--list", action="store_true", help="List conditions and exit")
    parser.add_argument("--input-dir", type=str, default=None)
    parser.add_argument("--output-dir", type=str, default=None)
    parser.add_argument("--start-sequence", type=str, default=None,
                        help="Ad-hoc mode: bypass condition list and run this sequence")
    parser.add_argument("--name", type=str, default="adhoc",
                        help="Condition name when using --start-sequence")
    parser.add_argument("--max-iterations", type=int, default=None,
                        help="Override max_iterations for ad-hoc / condition run")
    args = parser.parse_args()

    config = load_config(args.config)
    if args.tissue not in config["tissue_types"]:
        print(f"Unknown tissue '{args.tissue}'. Available: {list(config['tissue_types'].keys())}")
        return 1
    tissue_config = config["tissue_types"][args.tissue]

    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent
    input_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peaks-parts-list"
    output_dir = Path(args.output_dir) if args.output_dir else input_dir / args.tissue / "ism_sweep"

    if args.start_sequence:
        condition = {
            "name": args.name,
            "arm": "X",
            "seed_type": "adhoc",
            "sequence": args.start_sequence,
            "seed_idx": 0,
            "max_iterations": args.max_iterations if args.max_iterations is not None else 100,
        }
        run_condition(condition, tissue_config, config, output_dir)
        return 0

    conditions = build_conditions(args.tissue, tissue_config, config, input_dir, repo_root)
    if args.list:
        print(f"Conditions for {args.tissue} ({len(conditions)} total):")
        for i, c in enumerate(conditions):
            extra = c.get("peak_id") or c.get("gene") or c.get("random_seed") or ""
            print(f"  [{i}] {c['name']:40s} arm={c['arm']} type={c['seed_type']:12s} {extra}")
        return 0

    if args.condition_idx is None:
        print("ERROR: --condition-idx required (or use --list / --start-sequence)")
        return 2
    if args.condition_idx >= len(conditions):
        print(f"condition-idx {args.condition_idx} out of range (max {len(conditions)-1})")
        return 2

    cond = conditions[args.condition_idx]
    if args.max_iterations is not None:
        cond["max_iterations"] = args.max_iterations
    run_condition(cond, tissue_config, config, output_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
