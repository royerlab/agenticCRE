#!/usr/bin/env python3
"""
collect_phase1.py — Aggregate Phase 1 screening results into a single TSV.

Reads summary.json from each seed directory and produces phase1_results.tsv
sorted by log_specificity (descending).

Usage:
    python collect_phase1.py --phase1-dir auto_design/v9/phase1 --output auto_design/v9/phase1_results.tsv
"""

import argparse
import csv
import json
import sys
from pathlib import Path


def collect(phase1_dir: Path, output_path: Path):
    """Collect all summary.json files into a single TSV."""
    summaries = []

    for summary_file in sorted(phase1_dir.glob("*/summary.json")):
        try:
            with open(summary_file) as f:
                s = json.load(f)
            summaries.append(s)
        except (json.JSONDecodeError, KeyError) as e:
            print(f"WARNING: Skipping {summary_file}: {e}", file=sys.stderr)

    if not summaries:
        print("ERROR: No summary.json files found", file=sys.stderr)
        sys.exit(1)

    # Sort by log_specificity descending
    summaries.sort(key=lambda s: s.get("log_specificity", -999), reverse=True)

    # Write TSV
    columns = [
        "seed_id", "source", "gene", "optimizer", "objective", "epsilon",
        "n_steps", "n_rounds", "log_specificity", "T", "B",
        "best_round", "elapsed_seconds", "trajectory_csv",
    ]

    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns, delimiter="\t",
                                extrasaction="ignore")
        writer.writeheader()
        writer.writerows(summaries)

    print(f"Collected {len(summaries)} results → {output_path}")
    print()
    print(f"{'Rank':<5} {'Seed ID':<20} {'Source':<12} {'log_spec':>10} {'T':>8} {'B':>8} {'Rounds':>7}")
    print("─" * 75)
    for i, s in enumerate(summaries[:10], 1):
        print(f"{i:<5} {s['seed_id']:<20} {s['source']:<12} "
              f"{s['log_specificity']:>10.4f} {s['T']:>8.4f} {s['B']:>8.4f} "
              f"{s['n_rounds']:>7}")

    if len(summaries) > 10:
        print(f"  ... and {len(summaries) - 10} more")

    # Summary stats
    specs = [s["log_specificity"] for s in summaries]
    viable = [s for s in summaries if s["T"] > 0.5]
    print()
    print(f"Summary: {len(summaries)} seeds screened")
    print(f"  Best log_spec: {max(specs):.4f} ({summaries[0]['seed_id']})")
    print(f"  Viable basins (T > 0.5): {len(viable)}")
    print(f"  Structural failures (T < 0.1): {sum(1 for s in summaries if s['T'] < 0.1)}")


def main():
    parser = argparse.ArgumentParser(description="Collect Phase 1 results")
    parser.add_argument("--phase1-dir", required=True, help="Phase 1 output directory")
    parser.add_argument("--output", required=True, help="Output TSV path")
    args = parser.parse_args()
    collect(Path(args.phase1_dir), Path(args.output))


if __name__ == "__main__":
    main()
