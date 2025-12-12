#!/usr/bin/env python3
"""
Consolidate results from all 50 designs into master dataframes.

This script reads individual design outputs and creates three master files:
1. all_celltypes_simple_results.csv - Final results for simple approach
2. all_celltypes_weighted_results.csv - Final results for weighted approach
3. all_celltypes_trajectories.parquet - All trajectories (2,550 rows)

Usage:
    python scripts/consolidate_results.py
    python scripts/consolidate_results.py --check-only  # Verify all designs complete
"""

import sys
import argparse
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import json
import numpy as np
import pandas as pd
from typing import Dict, List

# Configuration
OUTPUT_BASE = repo_root / "results" / "directed_evo_celltypes_16hpf"
DESIGNS_DIR = OUTPUT_BASE / "designs"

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
TIMEPOINT = "16hpf"


def sanitize_celltype(celltype: str) -> str:
    """Convert celltype to filesystem-safe name."""
    return celltype.replace(" ", "_").replace("/", "_")


def check_design_complete(celltype: str, approach: str) -> bool:
    """Check if design has all required output files."""
    celltype_safe = sanitize_celltype(celltype)
    design_dir = DESIGNS_DIR / f"{celltype_safe}_{approach}"

    if not design_dir.exists():
        return False

    required_files = [
        "optimized_sequence.txt",
        "celltype_trajectories_per_round.csv",
        "optimization_history.csv"
    ]

    return all((design_dir / f).exists() for f in required_files)


def load_task_mapping() -> Dict[str, int]:
    """Load celltype_timepoint to task index mapping."""
    mapping_file = repo_root / "data" / "celltype_to_task_mapping.json"

    with open(mapping_file, 'r') as f:
        data = json.load(f)

    # Extract celltype_timepoint -> task mapping
    ct_tp_to_task = data.get("celltype_timepoint_to_task", {})

    return ct_tp_to_task


def extract_final_results(celltype: str, approach: str, ct_tp_to_task: Dict) -> Dict:
    """Extract final results for one design."""
    celltype_safe = sanitize_celltype(celltype)
    design_dir = DESIGNS_DIR / f"{celltype_safe}_{approach}"

    # Load files
    sequence_file = design_dir / "optimized_sequence.txt"
    history_file = design_dir / "optimization_history.csv"
    trajectories_file = design_dir / "celltype_trajectories_per_round.csv"

    # Read sequence
    with open(sequence_file, 'r') as f:
        final_sequence = f.read().strip()

    # Read history
    history_df = pd.read_csv(history_file)

    # Read trajectories
    traj_df = pd.read_csv(trajectories_file)

    # Get task index for this celltype
    ct_tp_key = f"{celltype}_{TIMEPOINT}"
    task_indices = ct_tp_to_task.get(ct_tp_key, [])
    task_idx = task_indices[0] if task_indices else None

    # Extract initial and final activities for target
    target_initial = traj_df.iloc[0][celltype] if celltype in traj_df.columns else np.nan
    target_final = traj_df.iloc[-1][celltype] if celltype in traj_df.columns else np.nan
    target_fold_change = target_final / target_initial if target_initial > 0 else np.nan

    # Extract final activities for all celltypes
    final_activities = {}
    for ct in CELLTYPES:
        if ct in traj_df.columns:
            final_activities[f"activity_{sanitize_celltype(ct)}_final"] = traj_df.iloc[-1][ct]
        else:
            final_activities[f"activity_{sanitize_celltype(ct)}_final"] = np.nan

    # Compute runtime from history
    iterations = len(history_df)
    # Note: actual runtime would need to be extracted from logs if needed

    # Build result dictionary
    result = {
        "target_celltype": celltype,
        "timepoint": TIMEPOINT,
        "task_idx": task_idx,
        "final_sequence": final_sequence,
        "target_initial": target_initial,
        "target_final": target_final,
        "target_fold_change": target_fold_change,
        "iterations": iterations,
        **final_activities
    }

    return result


def consolidate_final_results(approach: str, ct_tp_to_task: Dict) -> pd.DataFrame:
    """Consolidate final results for one approach."""
    print(f"\nConsolidating {approach} approach results...")

    results = []
    for celltype in CELLTYPES:
        if not check_design_complete(celltype, approach):
            print(f"  ⚠ Skipping {celltype} ({approach}) - incomplete")
            continue

        try:
            result = extract_final_results(celltype, approach, ct_tp_to_task)
            results.append(result)
            print(f"  ✓ {celltype}")
        except Exception as e:
            print(f"  ✗ Error loading {celltype}: {e}")

    df = pd.DataFrame(results)
    print(f"  Total: {len(df)}/25 celltypes")

    return df


def consolidate_trajectories() -> pd.DataFrame:
    """Consolidate all trajectories into single dataframe."""
    print("\nConsolidating trajectories...")

    all_trajectories = []

    for celltype in CELLTYPES:
        for approach in APPROACHES:
            if not check_design_complete(celltype, approach):
                print(f"  ⚠ Skipping {celltype} ({approach}) - incomplete")
                continue

            try:
                celltype_safe = sanitize_celltype(celltype)
                design_dir = DESIGNS_DIR / f"{celltype_safe}_{approach}"
                traj_file = design_dir / "celltype_trajectories_per_round.csv"

                # Read trajectories
                traj_df = pd.read_csv(traj_file)

                # Add metadata columns
                traj_df.insert(0, "target_celltype", celltype)
                traj_df.insert(1, "approach", approach)

                all_trajectories.append(traj_df)
                print(f"  ✓ {celltype} ({approach}): {len(traj_df)} rounds")

            except Exception as e:
                print(f"  ✗ Error loading {celltype} ({approach}): {e}")

    # Concatenate all
    if all_trajectories:
        df = pd.concat(all_trajectories, ignore_index=True)
        print(f"  Total: {len(df)} rows")
        return df
    else:
        print("  No trajectories found!")
        return pd.DataFrame()


def check_completeness() -> Dict[str, int]:
    """Check which designs are complete."""
    print("=" * 80)
    print("CHECKING DESIGN COMPLETENESS")
    print("=" * 80)
    print()

    stats = {
        "total": len(CELLTYPES) * len(APPROACHES),
        "complete": 0,
        "incomplete": 0
    }

    incomplete_designs = []

    for celltype in CELLTYPES:
        for approach in APPROACHES:
            if check_design_complete(celltype, approach):
                stats["complete"] += 1
            else:
                stats["incomplete"] += 1
                incomplete_designs.append((celltype, approach))

    print(f"Complete:   {stats['complete']}/{stats['total']} ({100*stats['complete']/stats['total']:.1f}%)")
    print(f"Incomplete: {stats['incomplete']}/{stats['total']}")
    print()

    if incomplete_designs:
        print("Incomplete designs:")
        for celltype, approach in incomplete_designs[:20]:
            print(f"  - {celltype} ({approach})")
        if len(incomplete_designs) > 20:
            print(f"  ... and {len(incomplete_designs) - 20} more")
        print()

    return stats


def main():
    parser = argparse.ArgumentParser(description="Consolidate design results")
    parser.add_argument("--check-only", action="store_true",
                       help="Only check completeness, don't consolidate")
    args = parser.parse_args()

    print("=" * 80)
    print("CONSOLIDATE DESIGN RESULTS")
    print("=" * 80)
    print()
    print(f"Designs directory: {DESIGNS_DIR}")
    print(f"Output directory:  {OUTPUT_BASE}")
    print()

    # Check completeness
    stats = check_completeness()

    if args.check_only:
        print("Check complete (use without --check-only to consolidate)")
        return

    if stats["complete"] == 0:
        print("ERROR: No complete designs found. Cannot consolidate.")
        sys.exit(1)

    # Load task mapping
    print("Loading task mappings...")
    try:
        ct_tp_to_task = load_task_mapping()
        print(f"  ✓ Loaded mappings for {len(ct_tp_to_task)} celltype-timepoint combinations")
    except Exception as e:
        print(f"  ✗ Error loading task mappings: {e}")
        sys.exit(1)

    # Consolidate final results for each approach
    simple_results = consolidate_final_results("simple", ct_tp_to_task)
    weighted_results = consolidate_final_results("weighted", ct_tp_to_task)

    # Consolidate trajectories
    all_trajectories = consolidate_trajectories()

    # Save outputs
    print("\nSaving consolidated results...")

    # Save simple results
    simple_file = OUTPUT_BASE / "all_celltypes_simple_results.csv"
    simple_results.to_csv(simple_file, index=False)
    print(f"  ✓ {simple_file}")
    print(f"    {len(simple_results)} rows × {len(simple_results.columns)} columns")

    # Save weighted results
    weighted_file = OUTPUT_BASE / "all_celltypes_weighted_results.csv"
    weighted_results.to_csv(weighted_file, index=False)
    print(f"  ✓ {weighted_file}")
    print(f"    {len(weighted_results)} rows × {len(weighted_results.columns)} columns")

    # Save trajectories (use CSV for compatibility)
    trajectories_file = OUTPUT_BASE / "all_celltypes_trajectories.csv"
    all_trajectories.to_csv(trajectories_file, index=False)
    print(f"  ✓ {trajectories_file}")
    print(f"    {len(all_trajectories)} rows × {len(all_trajectories.columns)} columns")

    print()
    print("=" * 80)
    print("CONSOLIDATION COMPLETE")
    print("=" * 80)
    print()
    print("Next steps:")
    print("  1. Generate trajectory plots: python scripts/plot_all_trajectories.py")
    print("  2. Compute metrics: python scripts/compute_all_metrics.py")
    print("  3. Run analysis: python scripts/analyze_approach_comparison.py")
    print()


if __name__ == "__main__":
    main()
