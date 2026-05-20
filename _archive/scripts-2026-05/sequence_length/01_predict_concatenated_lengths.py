#!/usr/bin/env python3
"""
Predict Decima activity for concatenated top-performing 200bp MHB enhancers.

Question: Does concatenating multiple optimized 200bp sequences yield higher
cell-type specificity, or does it plateau / increase off-target activity?

Conditions (~21 predictions):
  - Individual baselines (5): Each top-5 sequence alone (200bp)
  - Top-N concatenated (4): rank-ordered → 400bp, 600bp, 800bp, 1000bp
  - Reverse-order (4): same groups reversed (tests order sensitivity)
  - Random controls (4): random DNA at 400/600/800/1000bp
  - Padding controls (4): top-1 + random padding to each length

Uses ZebrafishDecimaTools.predict_activity() for forward passes only (no ISM).
Expected runtime: ~2-5 min total on a single GPU.
"""

import sys
import json
import argparse
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime

# Add src to path
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# =============================================================================
# Configuration
# =============================================================================

CHECKPOINT_DIR = (
    "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/"
    "decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
)

TARGET_CELLTYPE = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"

# EBFP cargo sequence
EBFP_SEQ = (
    "ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGC"
    "CACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACC"
    "ACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTAC"
    "CCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTC"
    "TTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAG"
    "CTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAAC"
    "GTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCA"
    "GCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACT"
    "ACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGA"
    "CCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG"
)

# Lengths to test
LENGTHS = [400, 600, 800, 1000]


def load_top_sequences(summary_csv: str, n_top: int = 5) -> pd.DataFrame:
    """Load and rank sequences from seed exploration summary."""
    df = pd.read_csv(summary_csv)
    df_sorted = df.sort_values("final_specificity", ascending=False).head(n_top)
    df_sorted = df_sorted.reset_index(drop=True)
    df_sorted["rank"] = range(1, len(df_sorted) + 1)
    print(f"Top-{n_top} sequences by specificity:")
    for _, row in df_sorted.iterrows():
        print(f"  #{row['rank']}: {row['condition']} "
              f"(specificity={row['final_specificity']:.4f})")
    return df_sorted


def generate_random_dna(length: int, seed: int = 12345) -> str:
    """Generate random DNA sequence of given length."""
    rng = np.random.RandomState(seed)
    return "".join(rng.choice(list("ACGT"), length))


def build_conditions(top_seqs: pd.DataFrame) -> list[dict]:
    """Build all experimental conditions.

    Returns list of dicts with keys: name, category, length, sequence, description
    """
    sequences = top_seqs["final_sequence"].tolist()
    conditions = []

    # --- Individual baselines (5) ---
    for i, row in top_seqs.iterrows():
        conditions.append({
            "name": f"individual_rank{row['rank']}",
            "category": "individual",
            "length": 200,
            "sequence": row["final_sequence"],
            "description": f"Rank {row['rank']}: {row['condition']} "
                           f"(specificity={row['final_specificity']:.4f})",
        })

    # --- Top-N concatenated, forward order (4) ---
    for n_concat in range(2, 6):  # 2,3,4,5
        concat_seq = "".join(sequences[:n_concat])
        length = 200 * n_concat
        conditions.append({
            "name": f"concat_top{n_concat}_forward",
            "category": "concatenated_forward",
            "length": length,
            "sequence": concat_seq,
            "description": f"Top-{n_concat} concatenated, rank order ({length}bp)",
        })

    # --- Top-N concatenated, reverse order (4) ---
    for n_concat in range(2, 6):
        concat_seq = "".join(reversed(sequences[:n_concat]))
        length = 200 * n_concat
        conditions.append({
            "name": f"concat_top{n_concat}_reverse",
            "category": "concatenated_reverse",
            "length": length,
            "sequence": concat_seq,
            "description": f"Top-{n_concat} concatenated, reverse order ({length}bp)",
        })

    # --- Random controls (4) ---
    for length in LENGTHS:
        conditions.append({
            "name": f"random_{length}bp",
            "category": "random_control",
            "length": length,
            "sequence": generate_random_dna(length, seed=length),
            "description": f"Random DNA control ({length}bp)",
        })

    # --- Padding controls (4): top-1 + random padding ---
    top1_seq = sequences[0]
    for length in LENGTHS:
        pad_length = length - 200
        padded_seq = top1_seq + generate_random_dna(pad_length, seed=length + 99)
        conditions.append({
            "name": f"padded_top1_{length}bp",
            "category": "padding_control",
            "length": length,
            "sequence": padded_seq,
            "description": f"Top-1 ({top1_seq[:20]}...) + {pad_length}bp random padding",
        })

    return conditions


def compute_specificity(
    predictions: np.ndarray,
    target_tasks: pd.DataFrame,
    background_tasks: pd.DataFrame,
) -> dict:
    """Compute MHB specificity metrics from full prediction vector."""
    target_idx = target_tasks.index.values
    bg_idx = background_tasks.index.values

    target_mean = float(predictions[target_idx].mean())
    bg_mean = float(predictions[bg_idx].mean())
    specificity = target_mean - bg_mean

    # Per-task target activities
    target_activities = {
        row["cell_type"] if "cell_type" in target_tasks.columns
        else row.get("zebrafish_anatomy_ontology_class_fine", f"task_{idx}"): float(predictions[idx])
        for idx, row in target_tasks.iterrows()
    }

    return {
        "specificity": specificity,
        "target_mean": target_mean,
        "background_mean": bg_mean,
        "target_activities": target_activities,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Predict Decima activity for concatenated MHB enhancers"
    )
    # Default: try worktree combined CSV first, fall back to main repo
    worktree_csv = Path(
        "/hpc/projects/data.science/yangjoon.kim/github_repos/"
        "agenticCRE-seed-exploration/results/seed-exploration-mhb-combined/"
        "figures/seed_exploration_summary.csv"
    )
    main_csv = REPO_ROOT / "results/seed-exploration-mhb/figures/seed_exploration_summary.csv"
    default_csv = str(worktree_csv if worktree_csv.exists() else main_csv)

    parser.add_argument(
        "--summary-csv",
        default=default_csv,
        help="Path to seed exploration summary CSV",
    )
    parser.add_argument(
        "--output-dir",
        default=str(REPO_ROOT / "results/sequence-length-mhb/predictions"),
        help="Output directory for predictions",
    )
    parser.add_argument(
        "--n-top", type=int, default=5, help="Number of top sequences to use"
    )
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("Sequence Length Effect on MHB Specificity")
    print("=" * 70)
    print(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    # --- Load top sequences ---
    top_seqs = load_top_sequences(args.summary_csv, args.n_top)
    print()

    # --- Build conditions ---
    conditions = build_conditions(top_seqs)
    print(f"\nTotal conditions: {len(conditions)}")
    for c in conditions:
        print(f"  {c['name']:35s} {c['length']:5d}bp  [{c['category']}]")
    print()

    # --- Initialize model ---
    print("Initializing ZebrafishDecimaTools...")
    tools = ZebrafishDecimaTools(checkpoint_dir=CHECKPOINT_DIR)
    target_tasks, bg_tasks = tools.filter_celltypes(TARGET_CELLTYPE, TIMEPOINT)
    print()

    # --- Run predictions ---
    all_predictions = {}
    metadata_rows = []

    for i, cond in enumerate(conditions):
        print(f"[{i+1}/{len(conditions)}] {cond['name']} ({cond['length']}bp)...")
        seq = cond["sequence"]

        predictions = tools.predict_activity(
            element_sequence=seq, cargo_seq=EBFP_SEQ
        )

        # Store full prediction vector
        all_predictions[cond["name"]] = predictions

        # Compute specificity
        metrics = compute_specificity(predictions, target_tasks, bg_tasks)

        row = {
            "condition": cond["name"],
            "category": cond["category"],
            "length": cond["length"],
            "specificity": metrics["specificity"],
            "target_mean": metrics["target_mean"],
            "background_mean": metrics["background_mean"],
            "description": cond["description"],
            "sequence": seq,
        }
        metadata_rows.append(row)
        print(f"  specificity={metrics['specificity']:.4f}  "
              f"target={metrics['target_mean']:.4f}  "
              f"bg={metrics['background_mean']:.4f}")

    # --- Save results ---
    print("\nSaving results...")

    # 1. Raw predictions (full 304-dim vectors)
    np.savez(
        output_dir / "raw_predictions.npz",
        **all_predictions,
    )
    print(f"  Saved raw_predictions.npz ({len(all_predictions)} conditions)")

    # 2. Condition metadata CSV
    metadata_df = pd.DataFrame(metadata_rows)
    metadata_df.to_csv(output_dir / "condition_metadata.csv", index=False)
    print(f"  Saved condition_metadata.csv")

    # 3. Summary JSON
    summary = {
        "experiment": "sequence_length_effect_on_specificity",
        "target_celltype": TARGET_CELLTYPE,
        "timepoint": TIMEPOINT,
        "n_conditions": len(conditions),
        "n_tasks": len(tools.task_df),
        "n_target_tasks": len(target_tasks),
        "n_background_tasks": len(bg_tasks),
        "timestamp": datetime.now().isoformat(),
        "top_sequences": [
            {"rank": int(row["rank"]), "condition": row["condition"],
             "original_specificity": float(row["final_specificity"])}
            for _, row in top_seqs.iterrows()
        ],
        "results_by_category": {},
    }

    for cat in metadata_df["category"].unique():
        cat_df = metadata_df[metadata_df["category"] == cat]
        summary["results_by_category"][cat] = [
            {
                "condition": row["condition"],
                "length": int(row["length"]),
                "specificity": float(row["specificity"]),
                "target_mean": float(row["target_mean"]),
                "background_mean": float(row["background_mean"]),
            }
            for _, row in cat_df.iterrows()
        ]

    with open(output_dir / "length_experiment_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(f"  Saved length_experiment_summary.json")

    # --- Print summary table ---
    print("\n" + "=" * 70)
    print("RESULTS SUMMARY")
    print("=" * 70)
    print(f"\n{'Condition':35s} {'Length':>6s} {'Specificity':>12s} "
          f"{'Target':>8s} {'Background':>10s}")
    print("-" * 75)
    for _, row in metadata_df.iterrows():
        print(f"{row['condition']:35s} {row['length']:6d} "
              f"{row['specificity']:12.4f} {row['target_mean']:8.4f} "
              f"{row['background_mean']:10.4f}")

    print(f"\nEnd time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("Done!")


if __name__ == "__main__":
    main()
