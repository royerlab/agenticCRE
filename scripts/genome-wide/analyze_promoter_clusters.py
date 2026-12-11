#!/usr/bin/env python3
"""
Promoter Clustering Analysis

This script performs clustering analysis on genome-wide promoter activity predictions.
It compares multiple clustering methods (hierarchical, k-means, DBSCAN) and generates
comprehensive visualizations.

Pipeline:
    1. Load activity matrix and gene metadata
    2. Initialize clustering analyzer with normalization
    3. Compare multiple clustering methods
    4. Compute clustering quality metrics
    5. Save cluster assignments
    6. Generate visualizations

Usage:
    python scripts/genome-wide/analyze_promoter_clusters.py \
        --activity-matrix results/genome_wide_promoters/promoter_activity_matrix.csv \
        --gene-metadata results/genome_wide_promoters/gene_metadata.csv \
        --output results/genome_wide_promoters/cluster_analysis

Options:
    --activity-matrix: Path to activity matrix CSV (required)
    --gene-metadata: Path to gene metadata CSV (required)
    --output: Output directory (default: results/genome_wide_promoters/cluster_analysis)
    --k-min: Minimum number of clusters to test (default: 5)
    --k-max: Maximum number of clusters to test (default: 50)
    --no-normalize: Disable z-score normalization (flag)
    --heatmap-genes: Number of genes to sample for heatmap (default: 1000)

Outputs:
    - hierarchical_clusters.csv: Cluster assignments (hierarchical)
    - kmeans_clusters.csv: Cluster assignments (k-means)
    - dbscan_clusters.csv: Cluster assignments (DBSCAN)
    - cluster_comparison.json: Method comparison metrics
    - figures/: Visualization suite for each method

Example:
    python scripts/genome-wide/analyze_promoter_clusters.py \\
        --activity-matrix results/genome_wide_promoters/promoter_activity_matrix.csv \\
        --gene-metadata results/genome_wide_promoters/gene_metadata.csv \\
        --output results/genome_wide_promoters/cluster_analysis \\
        --k-min 10 \\
        --k-max 40

Author: Claude Code & Computational Biology Team
Date: 2025-12-10
"""

import argparse
import json
import sys
from pathlib import Path
from datetime import datetime
import pandas as pd
import warnings

# Suppress sklearn warnings for cleaner output
warnings.filterwarnings('ignore', category=UserWarning)
warnings.filterwarnings('ignore', category=FutureWarning)

# Add src to path
repo_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo_root / "src"))

from agenticcre.analysis.clustering_analyzer import PromoterClusterAnalyzer


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Clustering analysis of genome-wide promoter activity",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    # Required arguments
    parser.add_argument(
        '--activity-matrix',
        required=True,
        help='Path to activity matrix CSV (genes × tasks)'
    )
    parser.add_argument(
        '--gene-metadata',
        required=True,
        help='Path to gene metadata CSV'
    )

    # Optional arguments
    parser.add_argument(
        '--output',
        default='results/genome_wide_promoters/cluster_analysis',
        help='Output directory (default: results/genome_wide_promoters/cluster_analysis)'
    )
    parser.add_argument(
        '--k-min',
        type=int,
        default=5,
        help='Minimum number of clusters to test (default: 5)'
    )
    parser.add_argument(
        '--k-max',
        type=int,
        default=50,
        help='Maximum number of clusters to test (default: 50)'
    )
    parser.add_argument(
        '--no-normalize',
        action='store_true',
        help='Disable z-score normalization'
    )
    parser.add_argument(
        '--heatmap-genes',
        type=int,
        default=1000,
        help='Number of genes to sample for heatmap (default: 1000)'
    )

    return parser.parse_args()


def main():
    """Main execution function."""
    # Parse arguments
    args = parse_args()

    # Print header
    print("=" * 80)
    print(" " * 25 + "PROMOTER CLUSTERING ANALYSIS")
    print("=" * 80)
    print(f"\nStarted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"\nConfiguration:")
    print(f"  Activity matrix: {args.activity_matrix}")
    print(f"  Gene metadata: {args.gene_metadata}")
    print(f"  Output: {args.output}")
    print(f"  K range: {args.k_min} to {args.k_max}")
    print(f"  Normalization: {not args.no_normalize}")
    print(f"  Heatmap genes: {args.heatmap_genes}")

    # Create output directory
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # =========================================================================
    # STEP 1: Load data
    # =========================================================================
    print("\n" + "=" * 80)
    print("STEP 1: LOADING DATA")
    print("=" * 80)

    try:
        print(f"\nLoading activity matrix...")
        activity_matrix = pd.read_csv(args.activity_matrix, index_col=0)
        print(f"  Shape: {activity_matrix.shape}")
        print(f"  Genes: {activity_matrix.shape[0]:,}")
        print(f"  Tasks: {activity_matrix.shape[1]}")

        print(f"\nLoading gene metadata...")
        gene_metadata = pd.read_csv(args.gene_metadata)
        print(f"  Genes: {len(gene_metadata):,}")

        # Validate
        if len(gene_metadata) != activity_matrix.shape[0]:
            print(f"  Warning: Metadata ({len(gene_metadata)}) and matrix "
                  f"({activity_matrix.shape[0]}) gene counts don't match")

    except Exception as e:
        print(f"\n❌ Error loading data: {e}")
        sys.exit(1)

    # =========================================================================
    # STEP 2: Initialize analyzer
    # =========================================================================
    print("\n" + "=" * 80)
    print("STEP 2: INITIALIZING ANALYZER")
    print("=" * 80)

    try:
        analyzer = PromoterClusterAnalyzer(
            activity_matrix=activity_matrix,
            gene_metadata=gene_metadata,
            normalize=not args.no_normalize
        )

        print(f"\n✓ Analyzer initialized successfully")

    except Exception as e:
        print(f"\n❌ Error initializing analyzer: {e}")
        sys.exit(1)

    # =========================================================================
    # STEP 3: Compare clustering methods
    # =========================================================================
    print("\n" + "=" * 80)
    print("STEP 3: COMPARING CLUSTERING METHODS")
    print("=" * 80)

    try:
        # Override k_range for all methods
        analyzer.hierarchical_clustering.__func__.__defaults__ = (
            'ward', 'euclidean', (args.k_min, args.k_max)
        )
        analyzer.kmeans_clustering.__func__.__defaults__ = (
            (args.k_min, args.k_max), 10, 42
        )

        comparison = analyzer.compare_methods()

        print(f"\n✓ Method comparison complete")

    except Exception as e:
        print(f"\n❌ Error in clustering: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

    # =========================================================================
    # STEP 4: Save cluster assignments
    # =========================================================================
    print("\n" + "=" * 80)
    print("STEP 4: SAVING CLUSTER ASSIGNMENTS")
    print("=" * 80)

    try:
        for method in ['hierarchical', 'kmeans', 'dbscan']:
            if method not in analyzer.results:
                print(f"  Skipping {method} (not available)")
                continue

            result = analyzer.results[method]
            labels = result['labels']

            # Create assignment DataFrame
            labels_df = pd.DataFrame({
                'gene_id': activity_matrix.index,
                'cluster': labels
            })

            # Add gene names if available
            if 'gene_name' in gene_metadata.columns:
                labels_df = labels_df.merge(
                    gene_metadata[['gene_id', 'gene_name']],
                    on='gene_id',
                    how='left'
                )

            # Save
            output_file = output_dir / f"{method}_clusters.csv"
            labels_df.to_csv(output_file, index=False)
            print(f"  ✓ Saved {method}: {output_file}")

        print(f"\n✓ All cluster assignments saved")

    except Exception as e:
        print(f"\n❌ Error saving assignments: {e}")
        sys.exit(1)

    # =========================================================================
    # STEP 5: Save comparison metrics
    # =========================================================================
    print("\n" + "=" * 80)
    print("STEP 5: SAVING COMPARISON METRICS")
    print("=" * 80)

    try:
        # Convert comparison DataFrame to dict
        comparison_dict = {
            'comparison_table': comparison.to_dict(orient='records'),
            'methods': {}
        }

        # Add detailed results for each method
        for method_name, result in analyzer.results.items():
            method_dict = {
                'optimal_k': int(result.get('optimal_k', result.get('n_clusters', 0))),
                'silhouette_score': float(result['silhouette_optimal'])
            }

            if 'cluster_sizes' in result:
                method_dict['cluster_sizes'] = {
                    int(k): int(v) for k, v in result['cluster_sizes'].items()
                }

            if method_name == 'hierarchical':
                method_dict['linkage_method'] = result['linkage_method']
                method_dict['distance_metric'] = result['distance_metric']
            elif method_name == 'dbscan':
                method_dict['optimal_eps'] = float(result['optimal_eps'])
                method_dict['n_noise'] = int(result['n_noise'])

            comparison_dict['methods'][method_name] = method_dict

        # Save as JSON
        comparison_file = output_dir / "cluster_comparison.json"
        with open(comparison_file, 'w') as f:
            json.dump(comparison_dict, f, indent=2)

        print(f"  ✓ Saved comparison: {comparison_file}")

    except Exception as e:
        print(f"\n❌ Error saving comparison: {e}")
        sys.exit(1)

    # =========================================================================
    # STEP 6: Generate visualizations
    # =========================================================================
    print("\n" + "=" * 80)
    print("STEP 6: GENERATING VISUALIZATIONS")
    print("=" * 80)

    figures_dir = output_dir / "figures"
    figures_dir.mkdir(exist_ok=True)

    for method in ['hierarchical', 'kmeans', 'dbscan']:
        if method not in analyzer.results:
            print(f"\n  Skipping {method} visualizations (not available)")
            continue

        try:
            print(f"\n  Generating {method} visualizations...")
            analyzer.visualize_clusters(
                method=method,
                output_dir=str(figures_dir),
                n_genes_heatmap=args.heatmap_genes
            )
            print(f"  ✓ {method} visualizations complete")

        except Exception as e:
            print(f"  ⚠ Warning: Error visualizing {method}: {e}")
            continue

    print(f"\n✓ All visualizations saved to {figures_dir}")

    # =========================================================================
    # FINAL SUMMARY
    # =========================================================================
    print("\n" + "=" * 80)
    print(" " * 25 + "ANALYSIS COMPLETE")
    print("=" * 80)

    print(f"\nCompleted: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"\nOutput files:")
    print(f"  ✓ Cluster assignments: {output_dir}/*_clusters.csv")
    print(f"  ✓ Comparison metrics: {output_dir}/cluster_comparison.json")
    print(f"  ✓ Visualizations: {figures_dir}/")

    print(f"\nBest method (by average rank): {comparison.loc[comparison['avg_rank'].idxmin(), 'method']}")
    print(f"\nCluster statistics:")
    for _, row in comparison.iterrows():
        print(f"  {row['method']}: K={int(row['optimal_k'])}, "
              f"Silhouette={row['silhouette_score']:.4f}")

    print("\n" + "=" * 80)


if __name__ == "__main__":
    main()
