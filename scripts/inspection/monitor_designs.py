#!/usr/bin/env python3
"""
Monitor progress of batch design jobs.

Usage:
    python scripts/monitor_designs.py
    python scripts/monitor_designs.py --watch  # Update every 30 seconds
"""

import sys
import argparse
import time
from pathlib import Path
from collections import defaultdict
import subprocess

# Configuration
REPO_ROOT = Path(__file__).parent.parent
OUTPUT_BASE = REPO_ROOT / "results" / "directed_evo_celltypes_16hpf"
DESIGNS_DIR = OUTPUT_BASE / "designs"
LOGS_DIR = OUTPUT_BASE / "logs"

# All celltypes at 16hpf
CELLTYPES = [
    "adaxial cell", "brain", "common myeloid progenitor", "ectodermal cell",
    "floor plate", "hatching gland cell", "head mesenchyme", "heart",
    "hematopoietic system", "lateral mesoderm", "lens placode",
    "midbrain hindbrain boundary", "myotome", "neural crest", "neural tube",
    "notochord", "optic vesicle", "otic placode", "paraxial mesoderm",
    "periderm", "pronephros", "somite", "spinal cord neural tube",
    "telencephalon", "trigeminal placode"
]

APPROACHES = ["simple", "weighted"]


def sanitize_celltype(celltype: str) -> str:
    """Convert celltype to filesystem-safe name."""
    return celltype.replace(" ", "_").replace("/", "_")


def check_design_status(celltype: str, approach: str) -> dict:
    """Check if design is complete and extract info."""
    celltype_safe = sanitize_celltype(celltype)
    design_dir = DESIGNS_DIR / f"{celltype_safe}_{approach}"

    status = {
        "celltype": celltype,
        "approach": approach,
        "dir_exists": design_dir.exists(),
        "sequence_done": False,
        "history_done": False,
        "trajectories_done": False,
        "complete": False,
        "iterations": None,
        "runtime_minutes": None
    }

    if not design_dir.exists():
        return status

    # Check for output files
    seq_file = design_dir / "optimized_sequence.txt"
    hist_file = design_dir / "optimization_history.csv"
    traj_file = design_dir / "celltype_trajectories_per_round.csv"

    status["sequence_done"] = seq_file.exists()
    status["history_done"] = hist_file.exists()
    status["trajectories_done"] = traj_file.exists()
    status["complete"] = all([
        status["sequence_done"],
        status["history_done"],
        status["trajectories_done"]
    ])

    # Extract runtime from history if available
    if hist_file.exists():
        try:
            import pandas as pd
            df = pd.read_csv(hist_file)
            status["iterations"] = len(df)
        except Exception:
            pass

    return status


def get_slurm_job_info(job_id: str = None) -> dict:
    """Get SLURM job status using sacct."""
    try:
        if job_id:
            cmd = f"sacct -j {job_id} --format=JobID,State,Elapsed,NodeList --noheader"
        else:
            # Get recent jobs with this name
            cmd = "sacct -n design_all_celltypes --format=JobID,State,Elapsed,NodeList --noheader -X | tail -1"

        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5)
        if result.returncode == 0 and result.stdout.strip():
            lines = result.stdout.strip().split('\n')
            job_info = {}
            for line in lines:
                parts = line.split()
                if len(parts) >= 3:
                    jid, state, elapsed = parts[0], parts[1], parts[2]
                    if '_' in jid:  # Array job
                        job_info[jid] = {"state": state, "elapsed": elapsed}
            return job_info
    except Exception as e:
        pass
    return {}


def print_summary():
    """Print overall progress summary."""
    print("=" * 80)
    print("BATCH DESIGN PROGRESS MONITOR")
    print("=" * 80)
    print()

    # Check all designs
    results = []
    for celltype in CELLTYPES:
        for approach in APPROACHES:
            status = check_design_status(celltype, approach)
            results.append(status)

    # Compute statistics
    total = len(results)
    completed = sum(1 for r in results if r["complete"])
    in_progress = sum(1 for r in results if r["dir_exists"] and not r["complete"])
    not_started = total - completed - in_progress

    # Print summary
    print(f"Overall Progress: {completed}/{total} designs complete")
    print(f"  ✓ Completed:    {completed:2d} ({100*completed/total:.1f}%)")
    print(f"  ⏳ In Progress:  {in_progress:2d} ({100*in_progress/total:.1f}%)")
    print(f"  ⏸ Not Started:  {not_started:2d} ({100*not_started/total:.1f}%)")
    print()

    # Progress bar
    bar_width = 50
    filled = int(bar_width * completed / total)
    bar = "█" * filled + "░" * (bar_width - filled)
    print(f"[{bar}] {completed}/{total}")
    print()

    # Breakdown by approach
    simple_complete = sum(1 for r in results if r["approach"] == "simple" and r["complete"])
    weighted_complete = sum(1 for r in results if r["approach"] == "weighted" and r["complete"])
    print("By Approach:")
    print(f"  Simple:   {simple_complete}/25 complete")
    print(f"  Weighted: {weighted_complete}/25 complete")
    print()

    # Show incomplete designs
    incomplete = [r for r in results if not r["complete"]]
    if incomplete:
        print(f"Incomplete Designs ({len(incomplete)}):")
        for r in incomplete[:10]:  # Show first 10
            status_icon = "⏳" if r["dir_exists"] else "⏸"
            print(f"  {status_icon} {r['celltype']:30s} ({r['approach']})")
        if len(incomplete) > 10:
            print(f"  ... and {len(incomplete) - 10} more")
        print()

    # Show recently completed (with iterations info)
    recent_completed = [r for r in results if r["complete"] and r["iterations"]][-5:]
    if recent_completed:
        print("Recently Completed (last 5):")
        for r in recent_completed:
            iters = r['iterations'] if r['iterations'] else '?'
            print(f"  ✓ {r['celltype']:30s} ({r['approach']}) - {iters} iterations")
        print()

    print("=" * 80)
    print(f"Last updated: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80)


def print_detailed_status():
    """Print detailed status for each design."""
    print("=" * 80)
    print("DETAILED STATUS")
    print("=" * 80)
    print()

    for celltype in CELLTYPES:
        simple_status = check_design_status(celltype, "simple")
        weighted_status = check_design_status(celltype, "weighted")

        # Status icons
        simple_icon = "✓" if simple_status["complete"] else ("⏳" if simple_status["dir_exists"] else "⏸")
        weighted_icon = "✓" if weighted_status["complete"] else ("⏳" if weighted_status["dir_exists"] else "⏸")

        print(f"{celltype:30s}  Simple: {simple_icon}  Weighted: {weighted_icon}")

    print()


def watch_progress(interval: int = 30):
    """Watch progress with regular updates."""
    try:
        while True:
            # Clear screen
            print("\033[2J\033[H", end="")

            # Print summary
            print_summary()

            print(f"\nRefreshing every {interval} seconds... (Ctrl+C to stop)")

            # Wait
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n\nMonitoring stopped.")


def main():
    parser = argparse.ArgumentParser(description="Monitor batch design progress")
    parser.add_argument("--watch", action="store_true", help="Auto-refresh every 30 seconds")
    parser.add_argument("--detailed", action="store_true", help="Show detailed status")
    parser.add_argument("--interval", type=int, default=30, help="Refresh interval for --watch (seconds)")

    args = parser.parse_args()

    if args.watch:
        watch_progress(interval=args.interval)
    elif args.detailed:
        print_detailed_status()
    else:
        print_summary()


if __name__ == "__main__":
    main()
