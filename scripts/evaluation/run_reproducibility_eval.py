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
    """Extract fields from a YAML block in the agent's response.

    Tolerant of variations:
    - ```yaml, ```yml, ~~~yaml, or no language tag
    - Missing closing fence (truncated output)
    - Prose before/after the block
    - Indented blocks
    """
    if not text:
        return {}

    # Step 1: Try fenced YAML blocks (closing fence present)
    patterns_closed = [
        r"```(?:yaml|yml)\s*\n(.*?)\n```",  # standard fenced YAML
        r"~~~(?:yaml|yml)\s*\n(.*?)\n~~~",   # tilde fence
        r"```\s*\n(oracle:.*?)\n```",         # unmarked fence with YAML content
    ]
    for pattern in patterns_closed:
        for match in re.finditer(pattern, text, re.DOTALL | re.IGNORECASE):
            yaml_block = match.group(1).strip()
            data = _try_parse_yaml(yaml_block)
            if data:
                return data

    # Step 2: Truncated — fenced YAML with NO closing fence
    # Pattern: ```yaml (or ```yml) followed by content, possibly to end of text
    patterns_open = [
        r"```(?:yaml|yml)\s*\n(.*)",   # truncated
        r"~~~(?:yaml|yml)\s*\n(.*)",
    ]
    for pattern in patterns_open:
        match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        if match:
            yaml_block = match.group(1).strip()
            # Try parsing as-is, then progressively trim trailing lines that
            # might be incomplete
            data = _try_parse_yaml(yaml_block)
            if data:
                return data
            # Try trimming the last incomplete line
            lines = yaml_block.split("\n")
            while lines:
                lines.pop()
                if not lines:
                    break
                data = _try_parse_yaml("\n".join(lines))
                if data:
                    return data

    # Step 3: No fence at all — find "oracle:" line and parse from there
    if "oracle:" in text:
        lines = text.split("\n")
        start_idx = next((i for i, l in enumerate(lines)
                          if l.strip().startswith("oracle:")), -1)
        if start_idx >= 0:
            # Take from oracle: until end, then progressively trim
            candidate = "\n".join(lines[start_idx:])
            data = _try_parse_yaml(candidate)
            if data:
                return data
            sub_lines = candidate.split("\n")
            while sub_lines:
                sub_lines.pop()
                if not sub_lines:
                    break
                data = _try_parse_yaml("\n".join(sub_lines))
                if data:
                    return data

    return {}


def _try_parse_yaml(block: str) -> Dict[str, Any]:
    """Try to parse a YAML string; return dict if valid and has 'oracle' field."""
    if not block:
        return {}
    try:
        data = yaml.safe_load(block)
        if isinstance(data, dict) and "oracle" in data:
            return data
    except yaml.YAMLError:
        pass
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

            # Use a unique scratch dir per run for run_single_target's internal writes
            # (it saves to {output_dir}/target_{id}/plan_result.json)
            scratch_dir = run_dir / "_scratch"
            scratch_dir.mkdir(exist_ok=True)

            result = await run_single_target(
                target=target,
                output_dir=scratch_dir,
                model=args.model,
                max_turns=args.max_turns,
                verbose=False,
                no_clarify=True,  # always strict mode for reproducibility
            )

            # Save result directly to run_dir (don't rely on rename logic)
            run_result_path = run_dir / "plan_result.json"
            with open(run_result_path, "w") as f:
                json.dump(result, f, indent=2, default=str)

            # Move logs from scratch_dir/target_{id}/logs/ to run_dir/logs/
            scratch_logs = scratch_dir / f"target_{target_id}" / "logs"
            if scratch_logs.exists():
                dst_logs = run_dir / "logs"
                if dst_logs.exists():
                    import shutil
                    shutil.rmtree(dst_logs)
                scratch_logs.rename(dst_logs)

            # Clean up scratch dir
            import shutil
            if scratch_dir.exists():
                shutil.rmtree(scratch_dir)

            # Extract YAML decisions (now tolerant of agent prose around the block)
            decisions = extract_yaml_fields(result.get("final_text", ""))
            target_results.append({
                "run_idx": run_idx,
                "status": result["status"],
                "elapsed_sec": result.get("elapsed_sec", 0),
                "decisions": decisions,
                "final_text_len": len(result.get("final_text", "")),
                "yaml_parsed": bool(decisions),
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
