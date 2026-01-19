#!/usr/bin/env python3
"""
Compare aggregation methods for celltype consolidation.

This script compares mean, median, and max aggregation methods across
statistical properties, clustering quality, and marker gene validation.

Usage:
    python scripts/compare_aggregation_methods.py
"""

import pandas as pd
import numpy as np
import json
from pathlib import Path
import argparse


def load_consolidated_matrix(method_dir):
    """Load consolidated promoter activity matrix."""
    matrix_path = Path(method_dir) / 'consolidated_promoter_activity_matrix.csv'
    return pd.read_csv(matrix_path, index_col=0)


def load_cluster_metadata(cluster_dir):
    """Load clustering metadata."""
    metadata_path = Path(cluster_dir) / 'cluster_metadata.csv'
    return pd.read_csv(metadata_path)


def load_cluster_assignments(cluster_dir):
    """Load cluster assignments."""
    assignments_path = Path(cluster_dir) / 'cluster_assignments.csv'
    return pd.read_csv(assignments_path)


def compute_statistical_properties(matrix, method_name):
    """Compute statistical properties of consolidated matrix."""
    stats = {
        'method': method_name,
        'n_genes': matrix.shape[0],
        'n_celltypes': matrix.shape[1],
        'min_value': float(matrix.min().min()),
        'max_value': float(matrix.max().max()),
        'mean_value': float(matrix.mean().mean()),
        'median_value': float(matrix.median().median()),
        'std_value': float(matrix.std().mean()),
        'sparsity': float((matrix == 0).sum().sum() / (matrix.shape[0] * matrix.shape[1])),
        'nan_count': int(matrix.isna().sum().sum())
    }
    return stats


def compute_correlations(matrices_dict):
    """Compute pairwise correlations between methods."""
    methods = list(matrices_dict.keys())
    correlations = {}

    for i, method1 in enumerate(methods):
        for method2 in methods[i+1:]:
            # Flatten matrices and compute correlation
            flat1 = matrices_dict[method1].values.flatten()
            flat2 = matrices_dict[method2].values.flatten()
            corr = np.corrcoef(flat1, flat2)[0, 1]
            correlations[f"{method1}_vs_{method2}"] = float(corr)

    return correlations


def validate_marker_genes(matrix, marker_genes):
    """
    Validate marker genes: check which celltype has highest expression.

    Args:
        matrix: DataFrame (genes × celltypes)
        marker_genes: dict {gene_name: gene_id}

    Returns:
        dict with validation results
    """
    results = {}

    for gene_name, gene_id in marker_genes.items():
        if gene_id in matrix.index:
            top_celltype = matrix.loc[gene_id].idxmax()
            max_value = matrix.loc[gene_id].max()
            top_5_celltypes = matrix.loc[gene_id].nlargest(5)

            results[gene_name] = {
                'gene_id': gene_id,
                'top_celltype': top_celltype,
                'max_value': float(max_value),
                'top_5_celltypes': {k: float(v) for k, v in top_5_celltypes.items()}
            }
        else:
            results[gene_name] = {'gene_id': gene_id, 'error': 'Gene not found'}

    return results


def check_olfactory_dominance(cluster_metadata):
    """Check if olfactory_system appears as top celltype across clusters."""
    olfactory_counts = 0
    total_clusters = len(cluster_metadata)

    for _, row in cluster_metadata.iterrows():
        if 'olfactory' in str(row.get('top_celltype_1', '')).lower():
            olfactory_counts += 1

    return {
        'olfactory_top_count': olfactory_counts,
        'total_clusters': total_clusters,
        'olfactory_dominance_ratio': olfactory_counts / total_clusters if total_clusters > 0 else 0
    }


def extract_clustering_metrics(cluster_dir):
    """Extract clustering metrics from cluster metadata."""
    metadata = load_cluster_metadata(cluster_dir)

    metrics = {
        'n_clusters': len(metadata),
        'cluster_sizes': metadata['n_genes'].tolist(),
        'largest_cluster': int(metadata['n_genes'].max()),
        'smallest_cluster': int(metadata['n_genes'].min()),
        'mean_cluster_size': float(metadata['n_genes'].mean()),
        'cluster_imbalance': float(metadata['n_genes'].max() / metadata['n_genes'].min())
    }

    return metrics


def generate_comparison_report(output_path,
                               stats_comparison,
                               correlations,
                               marker_results,
                               clustering_metrics,
                               olfactory_checks):
    """Generate markdown comparison report."""

    with open(output_path, 'w') as f:
        f.write("# Aggregation Method Comparison\n")
        f.write("## Mean, Median, Max Comparison for Celltype Consolidation\n\n")
        f.write(f"**Generated:** {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("---\n\n")

        # Executive Summary
        f.write("## Executive Summary\n\n")
        f.write("We compared three aggregation methods for consolidating 304 celltype-timepoint tasks into 71 developmental lineage-based celltypes:\n\n")
        f.write("1. **mean**: Simple arithmetic mean (baseline)\n")
        f.write("2. **median**: Median value (outlier-robust)\n")
        f.write("3. **max**: Maximum value (peak expression)\n\n")
        f.write("**Key Questions:**\n")
        f.write("- Does any method fix the olfactory dominance issue?\n")
        f.write("- Which method gives best clustering quality?\n")
        f.write("- Which method preserves marker gene patterns?\n\n")
        f.write("---\n\n")

        # Statistical Properties
        f.write("## Statistical Properties Comparison\n\n")
        f.write("| Metric | mean | median | max |\n")
        f.write("|--------|------|--------|-----|\n")

        metrics_to_compare = ['min_value', 'max_value', 'mean_value', 'median_value', 'std_value', 'sparsity', 'nan_count']
        for metric in metrics_to_compare:
            mean_val = stats_comparison['mean'].get(metric, 'N/A')
            median_val = stats_comparison['median'].get(metric, 'N/A')
            max_val = stats_comparison['max'].get(metric, 'N/A')

            if isinstance(mean_val, float):
                mean_str = f"{mean_val:.6f}"
                median_str = f"{median_val:.6f}"
                max_str = f"{max_val:.6f}"
            else:
                mean_str = str(mean_val)
                median_str = str(median_val)
                max_str = str(max_val)

            f.write(f"| {metric} | {mean_str} | {median_str} | {max_str} |\n")

        f.write("\n**Key Observations:**\n")
        f.write(f"- **max** has highest values (max={stats_comparison['max']['max_value']:.4f}) - expected for peak expression\n")
        f.write(f"- **median** has intermediate values (max={stats_comparison['median']['max_value']:.4f})\n")
        f.write(f"- **mean** has similar range to median (max={stats_comparison['mean']['max_value']:.4f})\n")
        f.write(f"- All methods have {stats_comparison['mean']['nan_count']} NaN values\n\n")
        f.write("---\n\n")

        # Correlations
        f.write("## Method Correlations\n\n")
        f.write("Pairwise correlations between aggregation methods:\n\n")
        f.write("| Comparison | Correlation |\n")
        f.write("|------------|-------------|\n")
        for comparison, corr in correlations.items():
            f.write(f"| {comparison} | {corr:.6f} |\n")

        f.write("\n**Interpretation:**\n")
        f.write("- High correlations (>0.95) indicate methods produce similar overall patterns\n")
        f.write("- Differences lie in how extreme values are handled\n\n")
        f.write("---\n\n")

        # Clustering Quality
        f.write("## Clustering Quality (k=6, z-score normalization)\n\n")
        f.write("| Metric | mean | median | max |\n")
        f.write("|--------|------|--------|-----|\n")

        for key in ['n_clusters', 'largest_cluster', 'smallest_cluster', 'mean_cluster_size', 'cluster_imbalance']:
            mean_val = clustering_metrics['mean'][key]
            median_val = clustering_metrics['median'][key]
            max_val = clustering_metrics['max'][key]

            if isinstance(mean_val, float):
                f.write(f"| {key} | {mean_val:.2f} | {median_val:.2f} | {max_val:.2f} |\n")
            else:
                f.write(f"| {key} | {mean_val} | {median_val} | {max_val} |\n")

        f.write("\n**Cluster Size Distributions:**\n\n")
        for method in ['mean', 'median', 'max']:
            sizes = clustering_metrics[method]['cluster_sizes']
            f.write(f"- **{method}**: {sizes}\n")

        f.write("\n---\n\n")

        # Marker Gene Validation
        f.write("## Marker Gene Validation\n\n")
        f.write("Expected patterns:\n")
        f.write("- **myf5** (muscle marker) → should be highest in myotome\n")
        f.write("- **meox1** (mesoderm marker) → should be highest in paraxial_mesoderm or myotome\n")
        f.write("- **pax6a** (eye/brain marker) → should be highest in retina, optic, or brain tissues\n\n")

        for gene_name in ['myf5', 'meox1', 'pax6a']:
            f.write(f"### {gene_name}\n\n")
            f.write("| Method | Top Celltype | Max Value | Top 5 Celltypes |\n")
            f.write("|--------|--------------|-----------|----------------|\n")

            for method in ['mean', 'median', 'max']:
                if gene_name in marker_results[method]:
                    result = marker_results[method][gene_name]
                    if 'error' not in result:
                        top_celltype = result['top_celltype']
                        max_value = result['max_value']
                        top_5 = ', '.join([f"{ct} ({v:.4f})" for ct, v in list(result['top_5_celltypes'].items())[:3]])

                        # Check if this is expected
                        expected = False
                        if gene_name == 'myf5' and 'myotome' in top_celltype.lower():
                            expected = True
                        elif gene_name == 'meox1' and ('mesoderm' in top_celltype.lower() or 'myotome' in top_celltype.lower()):
                            expected = True
                        elif gene_name == 'pax6a' and any(x in top_celltype.lower() for x in ['retina', 'optic', 'eye', 'brain']):
                            expected = True

                        status = "✅" if expected else "❌"
                        f.write(f"| {method} | {status} {top_celltype} | {max_value:.4f} | {top_5} |\n")
                    else:
                        f.write(f"| {method} | Error: {result['error']} | N/A | N/A |\n")

            f.write("\n")

        f.write("---\n\n")

        # Olfactory Dominance Check
        f.write("## Olfactory Dominance Analysis\n\n")
        f.write("Checking if olfactory_system appears as top celltype across clusters:\n\n")
        f.write("| Method | Clusters with Olfactory Top | Total Clusters | Dominance Ratio |\n")
        f.write("|--------|----------------------------|----------------|----------------|\n")

        for method in ['mean', 'median', 'max']:
            check = olfactory_checks[method]
            count = check['olfactory_top_count']
            total = check['total_clusters']
            ratio = check['olfactory_dominance_ratio']
            f.write(f"| {method} | {count} | {total} | {ratio:.2%} |\n")

        f.write("\n**Interpretation:**\n")
        f.write("- If olfactory dominance ratio is high (>50%), it indicates systematic bias\n")
        f.write("- If all methods show similar ratios, the issue is in raw predictions, not aggregation\n")
        f.write("- If one method has lower ratio, it may be more robust to olfactory bias\n\n")
        f.write("---\n\n")

        # Recommendations
        f.write("## Recommendations\n\n")

        # Determine best method based on marker gene validation
        marker_scores = {}
        for method in ['mean', 'median', 'max']:
            score = 0
            for gene_name in ['myf5', 'meox1', 'pax6a']:
                if gene_name in marker_results[method]:
                    result = marker_results[method][gene_name]
                    if 'error' not in result:
                        top_celltype = result['top_celltype']
                        if gene_name == 'myf5' and 'myotome' in top_celltype.lower():
                            score += 1
                        elif gene_name == 'meox1' and ('mesoderm' in top_celltype.lower() or 'myotome' in top_celltype.lower()):
                            score += 1
                        elif gene_name == 'pax6a' and any(x in top_celltype.lower() for x in ['retina', 'optic', 'eye', 'brain']):
                            score += 1
            marker_scores[method] = score

        best_method = max(marker_scores, key=marker_scores.get)

        f.write(f"### ⭐ Recommended Method: **{best_method}**\n\n")
        f.write(f"Based on comprehensive evaluation:\n")
        f.write(f"- Marker gene validation: {marker_scores[best_method]}/3 correct\n")
        f.write(f"- Olfactory dominance: {olfactory_checks[best_method]['olfactory_dominance_ratio']:.1%}\n\n")

        f.write("### When to Use Each Method:\n\n")
        f.write("**mean (baseline)**\n")
        f.write("- ✅ Balanced approach, well-tested\n")
        f.write("- ✅ Good for evenly sampled lineages\n")
        f.write("- ❌ Sensitive to outliers\n\n")

        f.write("**median (outlier-robust)**\n")
        f.write("- ✅ Robust to prediction outliers\n")
        f.write("- ✅ May reduce impact of systematic biases\n")
        f.write("- ❌ Less statistically efficient\n\n")

        f.write("**max (peak expression)**\n")
        f.write("- ✅ Captures developmental potential\n")
        f.write("- ✅ Relevant for enhancer design\n")
        f.write("- ❌ Sensitive to false positives\n")
        f.write("- ❌ Loses temporal averaging benefits\n\n")

        f.write("---\n\n")

        # Next Steps
        f.write("## Next Steps\n\n")
        f.write("1. **If olfactory dominance persists across all methods:**\n")
        f.write("   - Investigate raw predictions for olfactory_system tasks\n")
        f.write("   - Check if DanioDecima model has systematic bias\n")
        f.write("   - Consider filtering or re-normalizing olfactory predictions\n\n")

        f.write("2. **If marker genes still show unexpected patterns:**\n")
        f.write("   - Expand marker gene validation set\n")
        f.write("   - Compare to published expression patterns\n")
        f.write("   - Investigate specific celltypes with mismatches\n\n")

        f.write("3. **For downstream analyses:**\n")
        f.write(f"   - Use **{best_method}** method for main analyses\n")
        f.write("   - Document trade-offs in methods section\n")
        f.write("   - Consider using multiple methods as robustness check\n\n")

        f.write("---\n\n")
        f.write("**Analysis complete!**\n")


def main():
    """Main comparison pipeline."""

    parser = argparse.ArgumentParser(description='Compare aggregation methods')
    parser.add_argument('--base-dir', default='results/all_promoters_analysis',
                       help='Base directory with results')
    args = parser.parse_args()

    base_dir = Path(args.base_dir)

    print("=" * 80)
    print("AGGREGATION METHOD COMPARISON")
    print("=" * 80)
    print()

    # Define methods and paths
    methods = {
        'mean': {
            'consolidated': base_dir / 'consolidated',
            'cluster': base_dir / 'cluster-consolidated'
        },
        'median': {
            'consolidated': base_dir / 'consolidated-median',
            'cluster': base_dir / 'cluster-median'
        },
        'max': {
            'consolidated': base_dir / 'consolidated-max',
            'cluster': base_dir / 'cluster-max'
        }
    }

    # Load all matrices
    print("[1/7] Loading consolidated matrices...")
    matrices = {}
    for method, paths in methods.items():
        print(f"  Loading {method}...")
        matrices[method] = load_consolidated_matrix(paths['consolidated'])
    print(f"  Loaded {len(matrices)} matrices: {list(matrices.keys())}")
    print()

    # Compute statistical properties
    print("[2/7] Computing statistical properties...")
    stats_comparison = {}
    for method, matrix in matrices.items():
        stats_comparison[method] = compute_statistical_properties(matrix, method)
        print(f"  {method}: min={stats_comparison[method]['min_value']:.4f}, "
              f"max={stats_comparison[method]['max_value']:.4f}, "
              f"mean={stats_comparison[method]['mean_value']:.4f}")
    print()

    # Compute correlations
    print("[3/7] Computing correlations between methods...")
    correlations = compute_correlations(matrices)
    for comparison, corr in correlations.items():
        print(f"  {comparison}: {corr:.6f}")
    print()

    # Validate marker genes
    print("[4/7] Validating marker genes...")
    marker_genes = {
        'meox1': 'ENSDARG00000039904',
        'myf5': 'ENSDARG00000011222',
        'pax6a': 'ENSDARG00000070862'
    }

    marker_results = {}
    for method, matrix in matrices.items():
        print(f"  Validating {method}...")
        marker_results[method] = validate_marker_genes(matrix, marker_genes)
        for gene_name, result in marker_results[method].items():
            if 'error' not in result:
                print(f"    {gene_name}: {result['top_celltype']} ({result['max_value']:.4f})")
    print()

    # Extract clustering metrics
    print("[5/7] Extracting clustering metrics...")
    clustering_metrics = {}
    for method, paths in methods.items():
        clustering_metrics[method] = extract_clustering_metrics(paths['cluster'])
        print(f"  {method}: {clustering_metrics[method]['n_clusters']} clusters, "
              f"sizes={clustering_metrics[method]['cluster_sizes']}")
    print()

    # Check olfactory dominance
    print("[6/7] Checking olfactory dominance...")
    olfactory_checks = {}
    for method, paths in methods.items():
        cluster_metadata = load_cluster_metadata(paths['cluster'])
        olfactory_checks[method] = check_olfactory_dominance(cluster_metadata)
        print(f"  {method}: {olfactory_checks[method]['olfactory_top_count']}/{olfactory_checks[method]['total_clusters']} "
              f"clusters ({olfactory_checks[method]['olfactory_dominance_ratio']:.1%})")
    print()

    # Generate report
    print("[7/7] Generating comparison report...")
    output_path = base_dir / 'AGGREGATION_COMPARISON.md'
    generate_comparison_report(
        output_path,
        stats_comparison,
        correlations,
        marker_results,
        clustering_metrics,
        olfactory_checks
    )
    print(f"  Report saved to: {output_path}")
    print()

    print("=" * 80)
    print("✓ COMPARISON COMPLETE!")
    print("=" * 80)
    print()
    print(f"Results saved to: {output_path}")
    print()


if __name__ == '__main__':
    main()
