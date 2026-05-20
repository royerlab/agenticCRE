#!/usr/bin/env python3
"""
Reproducibility evaluation: run N repeats per target, measure consistency.

For each of 3 representative targets, runs the agent N times in strict mode
(no tools, YAML output) and measures agreement across runs on key decisions.

Usage:
    python run_reproducibility_eval.py \
        --targets 01,06,10 \
        --n-repeats 10 \
        --output-dir results/reproducibility/

Metrics:
    - Per-target agreement rate for oracle, objective, seed_strategy, insertion_site
    - Mode count (how many runs agreed on the most-common choice)
    - Total unique values per axis
    - pass^k: P(all N runs gave correct choice) = (correct_rate)^N
"""

import argparse
import asyncio
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import yaml

# Import from the main eval runner
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_plan_quality_eval import load_target, run_single_target


def extract_yaml_fields(text: str) -> Dict[str, Any]:
    """Extract fields from a YAML block in the agent's response."""
    # Find ```yaml ... ``` block
    match = re.search(r"```yaml\s*\n(.*?)\n```", text, re.DOTALL)
    if not match:
        return {}

    yaml_block = match.group(1)
    try:
        data = yaml.safe_load(yaml_block)
        return data if isinstance(data, dict) else {}
    except yaml.YAMLError:
        return {}


async def main_async(args):
    targets_dir = Path(args.targets_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    target_ids = args.targets.split(",")
    target_yamls = []
    for tid in target_ids:
        yaml_path = next(targets_dir.glob(f"{tid}_*.yaml"))
        target_yamls.append((tid, load_target(yaml_path)))

    print(f"Reproducibility eval: {len(target_yamls)} targets × {args.n_repeats} repeats")
    print(f"Output: {output_dir}\n")

    all_results = {}

    for target_id, target in target_yamls:
        print(f"\n{'='*60}")
        print(f"TARGET {target_id}: {target['target']['description']}")
        print(f"{'='*60}")

        target_results = []
        target_dir = output_dir / f"target_{target_id}"
        target_dir.mkdir(exist_ok=True)

        for run_idx in range(args.n_repeats):
            run_dir = target_dir / f"run_{run_idx:02d}"
            run_dir.mkdir(exist_ok=True)
            print(f"\n--- Run {run_idx + 1}/{args.n_repeats} ---")

            result = await run_single_target(
                target=target,
                output_dir=run_dir.parent,  # run_single_target appends target_XX/
                model=args.model,
                max_turns=args.max_turns,
                verbose=False,
                no_clarify=True,  # always strict mode for reproducibility
            )

            # The runner saves to {output_dir}/target_{id}/plan_result.json
            # We need to move/rename to run_{idx}
            src = target_dir / "plan_result.json"
            dst = run_dir / "plan_result.json"
            if src.exists():
                src.rename(dst)
                # Also move logs if they exist
                src_logs = target_dir / "logs"
                if src_logs.exists():
                    dst_logs = run_dir / "logs"
                    if dst_logs.exists():
                        import shutil
                        shutil.rmtree(dst_logs)
                    src_logs.rename(dst_logs)

            # Extract YAML decisions
            decisions = extract_yaml_fields(result.get("final_text", ""))
            target_results.append({
                "run_idx": run_idx,
                "status": result["status"],
                "elapsed_sec": result.get("elapsed_sec", 0),
                "decisions": decisions,
            })

            if decisions:
                print(f"  oracle={decisions.get('oracle')} "
                      f"obj={decisions.get('objective_function')} "
                      f"seed={decisions.get('seed_strategy')} "
                      f"site={decisions.get('insertion_site')}")
            else:
                print(f"  (failed to parse YAML)")

        all_results[target_id] = {
            "target_description": target['target']['description'],
            "n_runs": len(target_results),
            "runs": target_results,
        }

    # Compute agreement metrics
    print(f"\n\n{'='*60}")
    print("REPRODUCIBILITY METRICS")
    print(f"{'='*60}")

    summary = {}
    axes = ["oracle", "objective_function", "seed_strategy",
            "insertion_site", "optimizer"]

    for target_id, target_data in all_results.items():
        print(f"\nTarget {target_id}: {target_data['target_description']}")
        target_summary = {}

        for axis in axes:
            values = [
                run["decisions"].get(axis)
                for run in target_data["runs"]
                if run["decisions"]
            ]
            values = [v for v in values if v is not None]

            if not values:
                target_summary[axis] = {"agreement_rate": None, "mode": None, "n_unique": 0}
                continue

            counts = Counter(values)
            mode_value, mode_count = counts.most_common(1)[0]
            agreement_rate = mode_count / len(values)
            target_summary[axis] = {
                "agreement_rate": round(agreement_rate, 3),
                "mode": mode_value,
                "mode_count": mode_count,
                "n_runs_valid": len(values),
                "n_unique": len(counts),
                "distribution": dict(counts),
            }
            print(f"  {axis:>22}: {mode_value} "
                  f"({mode_count}/{len(values)} = {100*agreement_rate:.0f}%, "
                  f"{len(counts)} unique)")

        summary[target_id] = target_summary

    # Save
    summary_path = output_dir / "reproducibility_summary.json"
    with open(summary_path, "w") as f:
        json.dump({
            "n_repeats": args.n_repeats,
            "model": args.model,
            "all_results": all_results,
            "summary": summary,
        }, f, indent=2, default=str)
    print(f"\nSaved: {summary_path}")


def main():
    parser = argparse.ArgumentParser(description="Reproducibility eval (N repeats per target)")
    parser.add_argument("--targets", type=str, default="01,06,10")
    parser.add_argument("--n-repeats", type=int, default=10)
    parser.add_argument("--targets-dir", type=str, default="configs/eval_targets/")
    parser.add_argument("--output-dir", type=str, required=True)
    parser.add_argument("--model", type=str, default="claude-sonnet-4-5")
    parser.add_argument("--max-turns", type=int, default=5)
    args = parser.parse_args()

    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
