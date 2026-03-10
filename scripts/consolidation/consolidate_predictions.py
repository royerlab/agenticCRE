#!/usr/bin/env python3
"""
Consolidate Batch Predictions into Final Activity Matrix

This script combines all batch NPZ files (49 batches) into a single
promoter_activity_matrix.csv file.

Usage:
    python scripts/consolidate_predictions.py \
        --output results/all_promoters_analysis \
        --n-batches 49

Author: Claude Code & Computational Biology Team
Date: 2025-12-12
"""

import argparse
import sys
from pathlib import Path
from datetime import datetime
import numpy as np
import pandas as pd


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Consolidate batch predictions into final matrix"
    )

    parser.add_argument(
        '--output',
        required=True,
        help='Output directory (contains batches/)'
    )
    parser.add_argument(
        '--n-batches',
        type=int,
        default=49,
        help='Total number of batches (default: 49)'
    )

    return parser.parse_args()


def main():
    """Main execution function."""
    args = parse_args()

    output_dir = Path(args.output)
    batches_dir = output_dir / "batches"

    print("=" * 80)
    print(" " * 20 + "CONSOLIDATING BATCH PREDICTIONS")
    print("=" * 80)
    print(f"\nStarted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"\nConfiguration:")
    print(f"  Output directory: {output_dir}")
    print(f"  Batches directory: {batches_dir}")
    print(f"  Expected batches: {args.n_batches}")

    # Check all batches exist
    print("\n" + "=" * 80)
    print("STEP 1: CHECKING BATCH FILES")
    print("=" * 80)

    missing_batches = []
    for batch_idx in range(args.n_batches):
        batch_file = batches_dir / f"batch_{batch_idx:03d}.npz"
        if not batch_file.exists():
            missing_batches.append(batch_idx)

    if missing_batches:
        print(f"\n❌ Error: {len(missing_batches)} batches missing:")
        for idx in missing_batches[:10]:  # Show first 10
            print(f"  - batch_{idx:03d}.npz")
        if len(missing_batches) > 10:
            print(f"  ... and {len(missing_batches) - 10} more")
        print("\nPlease rerun missing batches before consolidation.")
        sys.exit(1)

    print(f"\n✓ All {args.n_batches} batch files found")

    # Load and consolidate
    print("\n" + "=" * 80)
    print("STEP 2: LOADING BATCHES")
    print("=" * 80)

    all_predictions = []
    all_gene_ids = []

    for batch_idx in range(args.n_batches):
        batch_file = batches_dir / f"batch_{batch_idx:03d}.npz"

        try:
            batch_data = np.load(batch_file)
            predictions = batch_data['predictions']
            gene_ids = batch_data['gene_ids']

            all_predictions.append(predictions)
            all_gene_ids.extend(gene_ids)

            print(f"  Loaded batch_{batch_idx:03d}.npz: {predictions.shape}")

        except Exception as e:
            print(f"  ❌ Error loading batch_{batch_idx:03d}.npz: {e}")
            sys.exit(1)

    # Stack predictions
    print("\n" + "=" * 80)
    print("STEP 3: STACKING PREDICTIONS")
    print("=" * 80)

    try:
        final_predictions = np.vstack(all_predictions)
        print(f"\n✓ Final predictions shape: {final_predictions.shape}")
        print(f"  Total genes: {len(all_gene_ids):,}")
        print(f"  Total tasks: {final_predictions.shape[1]}")
    except Exception as e:
        print(f"\n❌ Error stacking predictions: {e}")
        sys.exit(1)

    # Create DataFrame
    print("\n" + "=" * 80)
    print("STEP 4: CREATING DATAFRAME")
    print("=" * 80)

    # Get task names (304 celltype-timepoint combinations)
    # For now, use generic column names
    task_names = [f"task_{i:03d}" for i in range(final_predictions.shape[1])]

    try:
        df = pd.DataFrame(
            final_predictions,
            columns=task_names,
            index=all_gene_ids
        )
        df.index.name = 'gene_id'

        print(f"\n✓ DataFrame created: {df.shape}")
    except Exception as e:
        print(f"\n❌ Error creating DataFrame: {e}")
        sys.exit(1)

    # Save to CSV
    print("\n" + "=" * 80)
    print("STEP 5: SAVING ACTIVITY MATRIX (CSV)")
    print("=" * 80)

    output_file = output_dir / "promoter_activity_matrix.csv"

    try:
        df.to_csv(output_file)
        file_size_mb = output_file.stat().st_size / 1024 / 1024

        print(f"\n✓ Saved CSV: {output_file}")
        print(f"  File size: {file_size_mb:.1f} MB")
    except Exception as e:
        print(f"\n❌ Error saving CSV: {e}")
        sys.exit(1)

    # Create and save AnnData object
    print("\n" + "=" * 80)
    print("STEP 6: CREATING ANNDATA OBJECT")
    print("=" * 80)

    try:
        import anndata as ad

        # Load gene metadata for obs annotations
        gene_metadata_file = output_dir / "gene_metadata.csv"
        if gene_metadata_file.exists():
            gene_metadata = pd.read_csv(gene_metadata_file, index_col=0)
            print(f"  Loaded gene metadata: {gene_metadata.shape}")
        else:
            # Create minimal metadata if file doesn't exist
            gene_metadata = pd.DataFrame(index=all_gene_ids)
            print(f"  Created minimal gene metadata: {gene_metadata.shape}")

        # Create AnnData object
        # X matrix: genes (obs) × tasks (vars)
        adata = ad.AnnData(
            X=final_predictions,
            obs=gene_metadata,
            var=pd.DataFrame(index=task_names)
        )

        # Add metadata
        adata.uns['description'] = 'Genome-wide promoter activity predictions'
        adata.uns['model'] = 'DanioDecima'
        adata.uns['n_genes'] = len(all_gene_ids)
        adata.uns['n_tasks'] = final_predictions.shape[1]
        adata.uns['created'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        print(f"\n✓ AnnData object created: {adata.shape}")
        print(f"  obs (genes): {list(adata.obs.columns)}")
        print(f"  var (tasks): {len(adata.var)}")

        # Save AnnData
        h5ad_file = output_dir / "promoter_activity_matrix.h5ad"
        adata.write_h5ad(h5ad_file)

        h5ad_size_mb = h5ad_file.stat().st_size / 1024 / 1024
        print(f"\n✓ Saved AnnData: {h5ad_file}")
        print(f"  File size: {h5ad_size_mb:.1f} MB")

    except ImportError:
        print(f"\n⚠ Warning: anndata package not available")
        print(f"  Skipping AnnData creation")
        print(f"  Install with: pip install anndata")
    except Exception as e:
        print(f"\n⚠ Warning: Failed to create AnnData object: {e}")
        print(f"  CSV file was saved successfully")
        import traceback
        traceback.print_exc()

    # Summary statistics
    print("\n" + "=" * 80)
    print("SUMMARY STATISTICS")
    print("=" * 80)

    print(f"\nActivity matrix:")
    print(f"  Genes: {len(df):,}")
    print(f"  Tasks: {len(df.columns)}")
    print(f"  Total predictions: {df.size:,}")

    # Check for NaN values
    n_nan = df.isna().sum().sum()
    if n_nan > 0:
        pct_nan = 100 * n_nan / df.size
        print(f"\n⚠ Warning: {n_nan:,} NaN values ({pct_nan:.2f}%)")

        # Count genes with NaN
        genes_with_nan = df.isna().any(axis=1).sum()
        print(f"  Genes with at least one NaN: {genes_with_nan:,}")
    else:
        print(f"\n✓ No NaN values (all predictions successful)")

    # Value ranges
    print(f"\nPrediction value ranges:")
    print(f"  Min: {df.min().min():.4f}")
    print(f"  Max: {df.max().max():.4f}")
    print(f"  Mean: {df.mean().mean():.4f}")
    print(f"  Median: {df.median().median():.4f}")

    # Memory usage
    memory_mb = df.memory_usage(deep=True).sum() / 1024 / 1024
    print(f"\nMemory usage: {memory_mb:.1f} MB")

    print("\n" + "=" * 80)
    print(" " * 25 + "CONSOLIDATION COMPLETE")
    print("=" * 80)
    print(f"\nCompleted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"\nOutput files created:")
    print(f"  1. CSV: {output_file}")
    print(f"  2. AnnData: {output_dir / 'promoter_activity_matrix.h5ad'}")
    print(f"\nNext steps:")
    print(f"  1. Review predictions: head {output_file}")
    print(f"  2. Load AnnData: import anndata; adata = anndata.read_h5ad('...')")
    print(f"  3. Check specific genes of interest")
    print(f"  4. Proceed with clustering analysis after validation")
    print("\n" + "=" * 80)


if __name__ == "__main__":
    main()
