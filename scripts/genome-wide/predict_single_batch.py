#!/usr/bin/env python3
"""
Single-Batch Prediction Script for SLURM Array Jobs

This script is called by each SLURM array task to predict activity
for a single batch of genes (512 genes).

Usage:
    python scripts/genome-wide/predict_single_batch.py \
        --checkpoint /path/to/checkpoint \
        --output results/all_promoters_analysis \
        --batch-idx 0 \
        --batch-size 512

Author: Claude Code & Computational Biology Team
Date: 2025-12-12
"""

import argparse
import sys
from pathlib import Path
from datetime import datetime

# Add src to path
repo_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo_root / "src"))

from agenticcre.analysis.genome_wide_predictor import (
    GenomeWidePredictor,
    load_gene_data
)


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Predict activity for a single batch of genes"
    )

    parser.add_argument(
        '--checkpoint',
        required=True,
        help='Path to DanioDecima checkpoint directory'
    )
    parser.add_argument(
        '--output',
        required=True,
        help='Output directory (contains gene_metadata.csv and promoter_sequences.fa)'
    )
    parser.add_argument(
        '--batch-idx',
        type=int,
        required=True,
        help='Batch index (0-48 for 49 total batches)'
    )
    parser.add_argument(
        '--batch-size',
        type=int,
        default=512,
        help='Number of genes per batch (default: 512)'
    )

    return parser.parse_args()


def main():
    """Main execution function."""
    args = parse_args()

    print("=" * 80)
    print(f" BATCH {args.batch_idx} PREDICTION")
    print("=" * 80)
    print(f"\nStarted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # Load gene data
    print("\n" + "=" * 80)
    print("LOADING DATA")
    print("=" * 80)

    try:
        gene_metadata, promoter_sequences = load_gene_data(args.output)
        print(f"\n✓ Data loaded successfully")
        print(f"  Total genes: {len(gene_metadata):,}")
        print(f"  Total sequences: {len(promoter_sequences):,}")
    except Exception as e:
        print(f"\n❌ Error loading data: {e}")
        sys.exit(1)

    # Initialize predictor
    print("\n" + "=" * 80)
    print("INITIALIZING PREDICTOR")
    print("=" * 80)

    try:
        predictor = GenomeWidePredictor(
            checkpoint_dir=args.checkpoint,
            gene_metadata=gene_metadata,
            promoter_sequences=promoter_sequences,
            output_dir=args.output,
            batch_size=args.batch_size
        )
        print(f"\n✓ Predictor initialized")
    except Exception as e:
        print(f"\n❌ Error initializing predictor: {e}")
        sys.exit(1)

    # Check if batch already complete
    if predictor.batch_exists(args.batch_idx):
        print(f"\n" + "=" * 80)
        print(f"BATCH {args.batch_idx} ALREADY COMPLETE")
        print("=" * 80)
        print(f"\n✓ Checkpoint found - skipping...")
        print(f"\nCompleted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        sys.exit(0)

    # Run prediction for this batch
    print("\n" + "=" * 80)
    print(f"PROCESSING BATCH {args.batch_idx}")
    print("=" * 80)

    try:
        predictions, gene_ids = predictor.predict_single_batch(args.batch_idx)

        # Save checkpoint
        print("\nSaving checkpoint...")
        predictor.save_batch(args.batch_idx, predictions, gene_ids)

        print(f"\n" + "=" * 80)
        print(f"BATCH {args.batch_idx} COMPLETE")
        print("=" * 80)
        print(f"\n✓ Predictions shape: {predictions.shape}")
        print(f"✓ Genes processed: {len(gene_ids)}")
        print(f"\nCompleted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)

    except Exception as e:
        print(f"\n" + "=" * 80)
        print(f"ERROR IN BATCH {args.batch_idx}")
        print("=" * 80)
        print(f"\n❌ {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
