#!/usr/bin/env python3
"""
Parameterized ISM seed exploration for DanioCell (or Zebrahub) checkpoint.

Usage:
  python run_daniocell_seed_exploration.py \
      --seed 42 \
      --target_celltype "midbrain-hindbrain boundary" \
      --timepoint "14-21" \
      --output_dir results/seed_exploration/seed_42 \
      --rounds 100
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

# EBFP cargo (717bp)
EBFP_SEQ = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAAC'
    'GGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCT'
    'GCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAG'
    'CCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGC'
    'ACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGA'
    'ACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTT'
    'CAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACA'
    'ATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTG'
    'CTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGT'
    'CCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

# DanioCell-trained Decima checkpoint. Defaults to $DECIMA_CHECKPOINT_DIR
# (see docs/reference/DATA.md); override per-run with --checkpoint_dir.
DANIOCELL_CHECKPOINT_DIR = os.environ.get("DECIMA_CHECKPOINT_DIR")


def parse_args():
    parser = argparse.ArgumentParser(description="ISM seed exploration with Decima checkpoint")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (ignored if --start_sequence given)")
    parser.add_argument("--start_sequence", type=str, default=None, help="Explicit 200bp starting sequence")
    parser.add_argument("--label", type=str, default=None, help="Run label (e.g. gene name for endogenous)")
    parser.add_argument("--target_celltype", type=str, required=True)
    parser.add_argument("--timepoint", type=str, required=True)
    parser.add_argument("--output_dir", type=str, required=True)
    parser.add_argument("--rounds", type=int, default=100)
    parser.add_argument("--checkpoint_dir", type=str, default=DANIOCELL_CHECKPOINT_DIR)
    parser.add_argument("--objective", type=str, default="log_gap")
    parser.add_argument("--epsilon", type=float, default=0.1)
    parser.add_argument("--patience", type=int, default=50)
    parser.add_argument("--chromosome", type=str, default="4")
    parser.add_argument("--tss_start", type=int, default=29480218)
    parser.add_argument("--lambda_temporal", type=float, default=0.3,
                        help="Temporal penalty weight for temporal_log_gap objective")
    return parser.parse_args()


def main():
    args = parse_args()
    start_time = time.time()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    label = args.label or f"seed_{args.seed}"
    print("=" * 80)
    print(f"ISM SEED EXPLORATION")
    print("=" * 80)
    print(f"  Checkpoint: {args.checkpoint_dir.split('/')[-2]}")
    print(f"  Cell type: {args.target_celltype}")
    print(f"  Timepoint: {args.timepoint}")
    print(f"  Label: {label}")
    print(f"  Rounds: {args.rounds}")
    print(f"  Objective: {args.objective} (epsilon={args.epsilon})")
    print(f"  Output: {output_dir}")
    print()

    if args.start_sequence:
        start_sequence = args.start_sequence
        print(f"Start sequence (endogenous {label}): {start_sequence[:50]}...")
    else:
        import grelu.sequence.utils
        start_sequence = grelu.sequence.utils.generate_random_sequences(
            200, seed=args.seed, output_format="strings"
        )[0]
        print(f"Start sequence (random seed={args.seed}): {start_sequence[:50]}...")
    print()

    print("Loading checkpoint...")
    sys.stdout.flush()

    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    tools = ZebrafishDecimaTools(
        checkpoint_dir=args.checkpoint_dir,
        genome='GRCz11',
        tss_location=(args.chromosome, args.tss_start),
        window_size=524288,
        tss_offset=163840,
        device='cuda'
    )
    print()
    sys.stdout.flush()

    result = tools.optimize_sequence(
        start_sequence=start_sequence,
        target_celltype=args.target_celltype,
        timepoint=args.timepoint,
        cargo_seq=EBFP_SEQ,
        max_iterations=args.rounds,
        early_stopping_patience=args.patience,
        verbose=True,
        output_csv=str(output_dir / "trajectory.csv"),
        objective_mode=args.objective,
        ratio_epsilon=args.epsilon,
        lambda_offtarget=args.lambda_temporal,
    )

    with open(output_dir / "optimized_sequence.txt", 'w') as f:
        f.write(result['best_sequence'])

    elapsed = time.time() - start_time
    summary = {
        "checkpoint": args.checkpoint_dir,
        "target_celltype": args.target_celltype,
        "timepoint": args.timepoint,
        "objective_mode": args.objective,
        "ratio_epsilon": args.epsilon,
        "label": label,
        "seed": args.seed,
        "endogenous": args.start_sequence is not None,
        "start_sequence": start_sequence,
        "best_score": float(result['best_score']),
        "target_mean": float(result['target_mean']),
        "background_mean": float(result['background_mean']),
        "raw_specificity_gap": float(result['target_mean'] - result['background_mean']),
        "num_iterations": result['num_iterations'],
        "elapsed_seconds": elapsed,
        "best_sequence": result['best_sequence'],
    }

    with open(output_dir / "summary.json", 'w') as f:
        json.dump(summary, f, indent=2)

    print()
    print("=" * 80)
    print("RESULTS")
    print("=" * 80)
    print(f"  Best score ({args.objective}): {result['best_score']:.6f}")
    print(f"  Target mean: {result['target_mean']:.6f}")
    print(f"  Background mean: {result['background_mean']:.6f}")
    print(f"  Iterations: {result['num_iterations']}")
    print(f"  Elapsed: {elapsed/60:.1f} min")
    print(f"  Output: {output_dir}")
    print("=" * 80)


if __name__ == "__main__":
    main()
