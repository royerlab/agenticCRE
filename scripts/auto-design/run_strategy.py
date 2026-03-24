#!/usr/bin/env python3
"""
run_strategy.py — Execute a single CRE design strategy config.

Usage:
    python run_strategy.py --config strategy.json --output results/run_001/ --celltype "midbrain hindbrain boundary"

The strategy config JSON is produced by the fanout LLM agent (task_mhb.txt).
Outputs a trajectory CSV at <output>/trajectory.csv for scoring.
"""

import argparse
import json
import os
import random
import string
import sys
from pathlib import Path


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--config", required=True, help="Path to strategy JSON file")
    p.add_argument("--output", required=True, help="Output directory for trajectory CSV")
    p.add_argument("--celltype", default="midbrain hindbrain boundary",
                   help="Target cell type name (Decima label)")
    p.add_argument("--timepoint", default="16hpf")
    p.add_argument("--seq-len", type=int, default=200)
    p.add_argument("--dry-run", action="store_true",
                   help="Skip actual optimization, write mock trajectory for testing")
    return p.parse_args()


def load_config(path: str) -> dict:
    with open(path) as f:
        raw = f.read().strip()
    # Strip markdown code fences if LLM wrapped the JSON
    if raw.startswith("```"):
        lines = raw.splitlines()
        raw = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])
    config = json.loads(raw)
    # Validate required fields.
    # seed_type / seed_value are optional when start_sequence is provided directly.
    always_required = ["objective", "n_steps"]
    for key in always_required:
        if key not in config:
            raise ValueError(f"Missing required field: {key}")
    if "start_sequence" not in config:
        for key in ["seed_type", "seed_value"]:
            if key not in config:
                raise ValueError(
                    f"Missing required field: {key!r} "
                    "(required when start_sequence is not provided)"
                )
    return config


def make_seed_sequence(seed_type: str, seed_value: int, seq_len: int) -> str:
    rng = random.Random(seed_value)
    if seed_type == "gc_matched":
        # ~38% GC (zebrafish genome average)
        bases = ["A", "T"] * 31 + ["G", "C"] * 19  # 38% GC
        return "".join(rng.choices(bases, k=seq_len))
    else:
        # uniform random
        return "".join(rng.choices("ACGT", k=seq_len))


def mock_trajectory(output_dir: Path, config: dict):
    """Write a fake trajectory CSV for dry-run testing."""
    import csv
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "trajectory.csv"
    n_steps = config.get("n_steps", 10)
    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "round", "position", "base", "sequence",
            "specificity", "target_mean", "background_mean",
            "time_elapsed", "converged"
        ])
        writer.writeheader()
        for i in range(n_steps):
            writer.writerow({
                "round": i,
                "position": i % 200,
                "base": "A",
                "sequence": "A" * 200,
                "specificity": 0.1 + i * 0.03,
                "target_mean": 1.0 + i * 0.01,
                "background_mean": 0.5,
                "time_elapsed": i * 2.0,
                "converged": i == n_steps - 1,
            })
    print(f"[dry-run] Mock trajectory written to {csv_path}", flush=True)
    return csv_path


def run_optimization(config: dict, celltype: str, timepoint: str,
                     seq_len: int, output_dir: Path) -> Path:
    """Run ISM optimization using agenticcre tools."""
    # Import here so the script can be tested without the full env
    from agenticcre.sdk.tools.decima_tools import get_tools_instance

    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "trajectory.csv"

    # Support direct start_sequence in config (used by run_experiment.py for
    # endogenous and warm starts).  Fall back to make_seed_sequence otherwise.
    if "start_sequence" in config:
        seed_seq = config["start_sequence"]
    else:
        seed_seq = make_seed_sequence(
            config["seed_type"],
            config["seed_value"],
            seq_len,
        )

    # Build kwargs — only pass non-null optional params
    kwargs = dict(
        start_sequence=seed_seq,
        target_celltype=celltype,
        timepoint=timepoint,
        max_iterations=config["n_steps"],
        objective_mode=config["objective"],
        output_csv=str(csv_path),
        verbose=True,
    )
    if config.get("ratio_epsilon") is not None:
        kwargs["ratio_epsilon"] = config["ratio_epsilon"]
    if config.get("min_gap_top_k") is not None:
        kwargs["min_gap_top_k"] = config["min_gap_top_k"]
    if config.get("bending_factor") is not None:
        kwargs["bending_factor"] = config["bending_factor"]

    tools = get_tools_instance()
    result = tools.optimize_sequence(**kwargs)

    best_score = result.get("best_score", float("nan"))
    print(f"[run_strategy] Final best_score: {best_score:.4f}", flush=True)
    print(f"[run_strategy] target_mean: {result.get('target_mean', 'n/a')}", flush=True)
    print(f"[run_strategy] Trajectory saved to {csv_path}", flush=True)
    return csv_path


def main():
    args = parse_args()
    config = load_config(args.config)
    output_dir = Path(args.output)

    print(f"[run_strategy] Config: {json.dumps(config, indent=2)}", flush=True)

    if args.dry_run:
        mock_trajectory(output_dir, config)
    else:
        run_optimization(config, args.celltype, args.timepoint, args.seq_len, output_dir)


if __name__ == "__main__":
    main()
