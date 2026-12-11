#!/usr/bin/env python3
"""
Genome-Wide Promoter Activity Prediction

This script performs genome-wide promoter activity prediction using DanioDecima model.
It parses GTF annotations, extracts promoter sequences, and predicts activity across
all 304 celltype-timepoint tasks for all zebrafish genes.

Pipeline:
    1. Parse GTF and extract canonical TSS per gene
    2. Quality control and filtering
    3. Extract 200bp promoter sequences
    4. Batch prediction with checkpointing
    5. Save activity matrix and metadata

Usage:
    python scripts/genome-wide/run_genome_wide_prediction.py \
        --gtf /path/to/Danio_rerio.GRCz11.110.gtf \
        --checkpoint /path/to/decima/checkpoint \
        --output results/genome_wide_promoters \
        --batch-size 512

Options:
    --gtf: Path to zebrafish GTF annotation file (required)
    --checkpoint: DanioDecima checkpoint directory (required)
    --genome: Genome assembly name (default: GRCz11)
    --output: Output directory (default: results/genome_wide_promoters)
    --batch-size: Genes per batch (default: 512)
    --promoter-length: Length of promoter region in bp (default: 200)
    --resume: Resume from existing batches (flag)
    --device: Device to use: cuda or cpu (default: cuda)

Outputs:
    - gene_metadata.csv: Gene annotations with TSS coordinates
    - promoter_sequences.fa: Extracted 200bp promoter sequences
    - promoter_activity_matrix.csv: Gene × task activity predictions (24K × 304)
    - batches/: Intermediate batch results for resumption

Example:
    # Run full genome-wide prediction
    python scripts/genome-wide/run_genome_wide_prediction.py \\
        --gtf /data/Danio_rerio.GRCz11.110.gtf \\
        --checkpoint /path/to/checkpoint \\
        --output results/genome_wide_promoters

    # Resume from previous run
    python scripts/genome-wide/run_genome_wide_prediction.py \\
        --gtf /data/Danio_rerio.GRCz11.110.gtf \\
        --checkpoint /path/to/checkpoint \\
        --output results/genome_wide_promoters \\
        --resume

Author: Claude Code & Computational Biology Team
Date: 2025-12-10
"""

import argparse
import sys
from pathlib import Path
from datetime import datetime

# Add src to path
repo_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo_root / "src"))

from agenticcre.analysis.genome_wide_predictor import (
    load_gtf,
    extract_canonical_tss,
    qc_gene_annotations,
    extract_promoter_sequences,
    GenomeWidePredictor
)


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Genome-wide promoter activity prediction using DanioDecima",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    # Required arguments
    parser.add_argument(
        '--gtf',
        required=True,
        help='Path to zebrafish GTF annotation file (e.g., Danio_rerio.GRCz11.110.gtf)'
    )
    parser.add_argument(
        '--checkpoint',
        required=True,
        help='DanioDecima checkpoint directory'
    )

    # Optional arguments
    parser.add_argument(
        '--genome',
        default='GRCz11',
        help='Genome assembly name (default: GRCz11)'
    )
    parser.add_argument(
        '--output',
        default='results/genome_wide_promoters',
        help='Output directory (default: results/genome_wide_promoters)'
    )
    parser.add_argument(
        '--batch-size',
        type=int,
        default=512,
        help='Number of genes per batch (default: 512)'
    )
    parser.add_argument(
        '--promoter-length',
        type=int,
        default=200,
        help='Length of promoter region in bp (default: 200)'
    )
    parser.add_argument(
        '--resume',
        action='store_true',
        help='Resume from existing batches'
    )
    parser.add_argument(
        '--device',
        default='cuda',
        choices=['cuda', 'cpu'],
        help='Device to use for predictions (default: cuda)'
    )

    return parser.parse_args()


def main():
    """Main execution function."""
    # Parse arguments
    args = parse_args()

    # Print header
    print("=" * 80)
    print(" " * 20 + "GENOME-WIDE PROMOTER ACTIVITY PREDICTION")
    print("=" * 80)
    print(f"\nStarted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"\nConfiguration:")
    print(f"  GTF file: {args.gtf}")
    print(f"  Checkpoint: {args.checkpoint}")
    print(f"  Genome: {args.genome}")
    print(f"  Output: {args.output}")
    print(f"  Batch size: {args.batch_size}")
    print(f"  Promoter length: {args.promoter_length}bp")
    print(f"  Resume mode: {args.resume}")
    print(f"  Device: {args.device}")

    # Create output directory
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # =========================================================================
    # STEP 1: Parse GTF and extract canonical TSS
    # =========================================================================
    print("\n" + "=" * 80)
    print("STEP 1: PARSING GTF AND EXTRACTING CANONICAL TSS")
    print("=" * 80)

    try:
        gtf = load_gtf(args.gtf, gene_biotype='protein_coding')
        gene_metadata = extract_canonical_tss(gtf, promoter_length=args.promoter_length)

        print(f"\nExtracted TSS for {len(gene_metadata):,} genes")

    except Exception as e:
        print(f"\n❌ Error in GTF parsing: {e}")
        sys.exit(1)

    # =========================================================================
    # STEP 2: Quality control and filtering
    # =========================================================================
    print("\n" + "=" * 80)
    print("STEP 2: QUALITY CONTROL AND FILTERING")
    print("=" * 80)

    try:
        gene_metadata_qc = qc_gene_annotations(
            gene_metadata,
            min_distance_from_start=args.promoter_length
        )

        # Save gene metadata
        gene_metadata_file = output_dir / "gene_metadata.csv"
        gene_metadata_qc.to_csv(gene_metadata_file, index=False)
        print(f"\n✓ Saved gene metadata: {gene_metadata_file}")
        print(f"  Total genes after QC: {len(gene_metadata_qc):,}")

    except Exception as e:
        print(f"\n❌ Error in QC: {e}")
        sys.exit(1)

    # =========================================================================
    # STEP 3: Extract promoter sequences
    # =========================================================================
    print("\n" + "=" * 80)
    print("STEP 3: EXTRACTING PROMOTER SEQUENCES")
    print("=" * 80)

    try:
        promoter_fasta = output_dir / "promoter_sequences.fa"
        promoter_sequences = extract_promoter_sequences(
            gene_metadata_qc,
            genome=args.genome,
            promoter_length=args.promoter_length,
            output_fasta=promoter_fasta
        )

        print(f"\n✓ Extracted {len(promoter_sequences):,} promoter sequences")
        print(f"✓ Saved FASTA: {promoter_fasta}")

    except Exception as e:
        print(f"\n❌ Error extracting sequences: {e}")
        sys.exit(1)

    # =========================================================================
    # STEP 4: Run genome-wide predictions
    # =========================================================================
    print("\n" + "=" * 80)
    print("STEP 4: RUNNING GENOME-WIDE PREDICTIONS")
    print("=" * 80)

    try:
        predictor = GenomeWidePredictor(
            checkpoint_dir=args.checkpoint,
            gene_metadata=gene_metadata_qc,
            promoter_sequences=promoter_sequences,
            batch_size=args.batch_size,
            output_dir=args.output,
            device=args.device
        )

        activity_matrix = predictor.run_genome_wide(resume=args.resume)

        print(f"\n✓ Prediction complete!")
        print(f"✓ Activity matrix shape: {activity_matrix.shape}")

    except Exception as e:
        print(f"\n❌ Error in predictions: {e}")
        sys.exit(1)

    # =========================================================================
    # FINAL SUMMARY
    # =========================================================================
    print("\n" + "=" * 80)
    print(" " * 25 + "PIPELINE COMPLETE")
    print("=" * 80)

    print(f"\nCompleted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"\nOutput files:")
    print(f"  ✓ Gene metadata: {output_dir / 'gene_metadata.csv'}")
    print(f"  ✓ Promoter sequences: {output_dir / 'promoter_sequences.fa'}")
    print(f"  ✓ Activity matrix: {output_dir / 'promoter_activity_matrix.csv'}")
    print(f"  ✓ Batch checkpoints: {output_dir / 'batches/'}")

    print(f"\nNext steps:")
    print(f"  Run clustering analysis:")
    print(f"    python scripts/genome-wide/analyze_promoter_clusters.py \\")
    print(f"      --activity-matrix {output_dir / 'promoter_activity_matrix.csv'} \\")
    print(f"      --gene-metadata {output_dir / 'gene_metadata.csv'} \\")
    print(f"      --output {output_dir / 'cluster_analysis'}")

    print("\n" + "=" * 80)


if __name__ == "__main__":
    main()
