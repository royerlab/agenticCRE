#!/usr/bin/env python3
"""
Consolidate gene expression matrix by developmental lineages.

This script consolidates 304 celltype-timepoint tasks into ~55-60 biologically
meaningful consolidated celltypes based on developmental lineage mapping.

Input:
    - promoter_activity_matrix.csv: 25,048 genes × 304 tasks
    - celltype_consolidation_mapping_for_review.csv: Consolidation mapping
    - task_to_celltype_mapping.json: Task metadata

Output:
    - consolidated_promoter_activity_matrix.csv: 25,048 genes × ~60 celltypes
    - consolidation_metadata.csv: Metadata about consolidation
    - task_to_consolidated_celltype_mapping.json: Task mapping
    - CONSOLIDATION_REPORT.md: Summary report

Usage:
    python scripts/consolidate_gene_expression_by_lineage.py
    python scripts/consolidate_gene_expression_by_lineage.py --input results/all_promoters_analysis
"""

import json
import pandas as pd
import numpy as np
from pathlib import Path
from collections import defaultdict
import argparse
import sys


def load_consolidation_mapping(csv_path):
    """
    Load consolidation mapping from CSV.

    Args:
        csv_path: Path to celltype_consolidation_mapping_for_review.csv

    Returns:
        consolidated_map: dict {original_celltype → consolidated_name}
        keep_separate_set: set of celltypes to keep as-is
    """
    print(f"  Loading consolidation mapping from: {csv_path}")

    df = pd.read_csv(csv_path)

    consolidated_map = {}
    keep_separate_set = set()

    for _, row in df.iterrows():
        consolidated_name = row['Consolidated_Name']
        original_celltype = row['Original_Celltype']

        if consolidated_name == 'KEEP_SEPARATE':
            keep_separate_set.add(original_celltype)
        else:
            consolidated_map[original_celltype] = consolidated_name

    print(f"  Found {len(consolidated_map)} celltypes to consolidate")
    print(f"  Found {len(keep_separate_set)} celltypes to keep separate")
    print(f"  Total celltypes: {len(consolidated_map) + len(keep_separate_set)}")

    return consolidated_map, keep_separate_set


def create_task_consolidation_map(task_mapping, consolidated_map, keep_separate_set):
    """
    Create mapping from task index to consolidated celltype name.

    Args:
        task_mapping: dict from task_to_celltype_mapping.json
        consolidated_map: dict {original_celltype → consolidated_name}
        keep_separate_set: set of celltypes to keep as-is

    Returns:
        task_to_consolidated: dict {task_idx: consolidated_name}
        task_to_consolidated_full: dict with full metadata
    """
    print(f"  Creating task-to-consolidated mapping for {len(task_mapping)} tasks")

    task_to_consolidated = {}
    task_to_consolidated_full = {}

    unmapped_celltypes = set()

    for task_idx_str, info in task_mapping.items():
        task_idx = int(task_idx_str)
        original_celltype = info['celltype']
        timepoint = info['timepoint']

        # Determine consolidated name
        if original_celltype in consolidated_map:
            consolidated_name = consolidated_map[original_celltype]
            was_consolidated = True
        elif original_celltype in keep_separate_set:
            consolidated_name = original_celltype
            was_consolidated = False
        else:
            # Unmapped - keep as-is but track
            consolidated_name = original_celltype
            was_consolidated = False
            unmapped_celltypes.add(original_celltype)

        task_to_consolidated[task_idx] = consolidated_name
        task_to_consolidated_full[task_idx_str] = {
            'original_celltype': original_celltype,
            'timepoint': timepoint,
            'consolidated_name': consolidated_name,
            'was_consolidated': was_consolidated,
            'n_cells': info.get('n_cells', None)
        }

    if unmapped_celltypes:
        print(f"  WARNING: {len(unmapped_celltypes)} celltypes not in mapping:")
        for ct in sorted(unmapped_celltypes):
            print(f"    - {ct}")

    # Count tasks per consolidated celltype
    consolidated_counts = defaultdict(int)
    for consolidated_name in task_to_consolidated.values():
        consolidated_counts[consolidated_name] += 1

    print(f"  Created {len(consolidated_counts)} unique consolidated celltypes")
    print(f"  Tasks per celltype: min={min(consolidated_counts.values())}, "
          f"max={max(consolidated_counts.values())}, "
          f"mean={np.mean(list(consolidated_counts.values())):.1f}")

    return task_to_consolidated, task_to_consolidated_full


def aggregate_by_consolidated_celltype(predictions, task_to_consolidated, method='mean'):
    """
    Aggregate 304 tasks into consolidated celltypes using specified method.

    Args:
        predictions: DataFrame (25,048 genes × 304 tasks)
        task_to_consolidated: dict {task_idx: consolidated_name}
        method: 'mean', 'median', or 'max' aggregation method

    Returns:
        DataFrame (25,048 genes × ~55-60 consolidated celltypes)
    """
    print(f"  Aggregating {len(predictions.columns)} tasks into consolidated celltypes")
    print(f"  Original matrix: {predictions.shape[0]} genes × {predictions.shape[1]} tasks")
    print(f"  Aggregation method: {method}")

    # Group tasks by consolidated celltype
    consolidated_groups = defaultdict(list)
    for task_idx, consolidated_name in task_to_consolidated.items():
        task_col = f"task_{task_idx}"
        if task_col in predictions.columns:
            consolidated_groups[consolidated_name].append(task_col)

    # Aggregate within each group using specified method
    consolidated_data = {}
    for consolidated_name, task_cols in sorted(consolidated_groups.items()):
        # Apply aggregation method
        if method == 'mean':
            consolidated_data[consolidated_name] = predictions[task_cols].mean(axis=1)
        elif method == 'median':
            consolidated_data[consolidated_name] = predictions[task_cols].median(axis=1)
        elif method == 'max':
            consolidated_data[consolidated_name] = predictions[task_cols].max(axis=1)
        else:
            raise ValueError(f"Unknown aggregation method: {method}")

        if len(task_cols) == 1:
            print(f"    {consolidated_name}: 1 task (no aggregation)")
        else:
            print(f"    {consolidated_name}: {len(task_cols)} tasks aggregated")

    consolidated_matrix = pd.DataFrame(consolidated_data)

    print(f"  Consolidated matrix: {consolidated_matrix.shape[0]} genes × {consolidated_matrix.shape[1]} celltypes")
    print(f"  Reduction: {predictions.shape[1]} → {consolidated_matrix.shape[1]} "
          f"({100 * (1 - consolidated_matrix.shape[1]/predictions.shape[1]):.1f}% fewer features)")

    return consolidated_matrix


def create_metadata(task_to_consolidated, task_mapping, consolidated_map):
    """
    Create metadata about consolidation.

    Args:
        task_to_consolidated: dict {task_idx: consolidated_name}
        task_mapping: dict from task_to_celltype_mapping.json
        consolidated_map: dict {original_celltype → consolidated_name}

    Returns:
        DataFrame with consolidation metadata
    """
    print(f"  Creating consolidation metadata")

    # Group by consolidated celltype
    consolidated_info = defaultdict(lambda: {
        'n_tasks_merged': 0,
        'original_celltypes': set(),
        'timepoints_covered': set(),
        'task_indices': []
    })

    for task_idx, consolidated_name in task_to_consolidated.items():
        task_idx_str = str(task_idx)
        if task_idx_str in task_mapping:
            info = task_mapping[task_idx_str]
            consolidated_info[consolidated_name]['n_tasks_merged'] += 1
            consolidated_info[consolidated_name]['original_celltypes'].add(info['celltype'])
            consolidated_info[consolidated_name]['timepoints_covered'].add(info['timepoint'])
            consolidated_info[consolidated_name]['task_indices'].append(task_idx)

    # Create metadata dataframe
    metadata_rows = []
    for consolidated_name in sorted(consolidated_info.keys()):
        info = consolidated_info[consolidated_name]
        metadata_rows.append({
            'consolidated_name': consolidated_name,
            'n_tasks_merged': info['n_tasks_merged'],
            'n_original_celltypes': len(info['original_celltypes']),
            'original_celltypes': ', '.join(sorted(info['original_celltypes'])),
            'timepoints_covered': ', '.join(sorted(info['timepoints_covered'])),
            'task_indices': ', '.join(map(str, sorted(info['task_indices'])))
        })

    metadata_df = pd.DataFrame(metadata_rows)

    print(f"  Created metadata for {len(metadata_df)} consolidated celltypes")

    return metadata_df


def validate_consolidation(original_matrix, consolidated_matrix, gene_metadata):
    """
    Validate consolidation and compute statistics.

    Args:
        original_matrix: DataFrame (genes × 304 tasks)
        consolidated_matrix: DataFrame (genes × ~60 celltypes)
        gene_metadata: DataFrame with gene information

    Returns:
        dict with validation results
    """
    print(f"  Validating consolidation")

    validation = {}

    # Dimension check
    validation['original_shape'] = original_matrix.shape
    validation['consolidated_shape'] = consolidated_matrix.shape
    validation['reduction_pct'] = 100 * (1 - consolidated_matrix.shape[1] / original_matrix.shape[1])

    # Value range check
    validation['original_min'] = float(original_matrix.min().min())
    validation['original_max'] = float(original_matrix.max().max())
    validation['original_mean'] = float(original_matrix.mean().mean())

    validation['consolidated_min'] = float(consolidated_matrix.min().min())
    validation['consolidated_max'] = float(consolidated_matrix.max().max())
    validation['consolidated_mean'] = float(consolidated_matrix.mean().mean())

    # Check for NaN/inf
    validation['has_nan'] = consolidated_matrix.isna().any().any()
    validation['has_inf'] = np.isinf(consolidated_matrix).any().any()

    # Marker gene validation
    marker_genes = {'meox1': 'ENSDARG00000039904',
                   'myf5': 'ENSDARG00000011222',
                   'pax6a': 'ENSDARG00000070862'}

    validation['marker_genes'] = {}
    for gene_name, gene_id in marker_genes.items():
        if gene_id in consolidated_matrix.index:
            top_celltype = consolidated_matrix.loc[gene_id].idxmax()
            max_value = consolidated_matrix.loc[gene_id].max()
            validation['marker_genes'][gene_name] = {
                'gene_id': gene_id,
                'top_celltype': top_celltype,
                'max_value': float(max_value)
            }

    print(f"    Original: {validation['original_shape']}")
    print(f"    Consolidated: {validation['consolidated_shape']}")
    print(f"    Reduction: {validation['reduction_pct']:.1f}%")
    print(f"    Value range: [{validation['consolidated_min']:.4f}, {validation['consolidated_max']:.4f}]")
    print(f"    NaN: {validation['has_nan']}, Inf: {validation['has_inf']}")
    print(f"    Marker genes validated: {len(validation['marker_genes'])}")

    return validation


def generate_report(validation, metadata, output_dir):
    """
    Generate consolidation summary report.

    Args:
        validation: dict with validation results
        metadata: DataFrame with consolidation metadata
        output_dir: Path to output directory
    """
    print(f"  Generating consolidation report")

    report_path = Path(output_dir) / 'CONSOLIDATION_REPORT.md'

    with open(report_path, 'w') as f:
        f.write("# Celltype Consolidation Report\n")
        f.write("## Developmental Lineage-Based Consolidation\n\n")
        f.write(f"**Generated:** {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write("---\n\n")

        # Summary statistics
        f.write("## Summary Statistics\n\n")
        f.write(f"- **Original tasks:** {validation['original_shape'][1]}\n")
        f.write(f"- **Consolidated celltypes:** {validation['consolidated_shape'][1]}\n")
        f.write(f"- **Reduction:** {validation['reduction_pct']:.1f}% fewer features\n")
        f.write(f"- **Genes:** {validation['consolidated_shape'][0]:,}\n\n")

        # Value ranges
        f.write("## Value Range Validation\n\n")
        f.write("| Metric | Original | Consolidated |\n")
        f.write("|--------|----------|-------------|\n")
        f.write(f"| Min | {validation['original_min']:.6f} | {validation['consolidated_min']:.6f} |\n")
        f.write(f"| Max | {validation['original_max']:.6f} | {validation['consolidated_max']:.6f} |\n")
        f.write(f"| Mean | {validation['original_mean']:.6f} | {validation['consolidated_mean']:.6f} |\n\n")

        # Quality checks
        f.write("## Quality Checks\n\n")
        f.write(f"- **NaN values:** {'❌ FOUND' if validation['has_nan'] else '✓ None'}\n")
        f.write(f"- **Infinite values:** {'❌ FOUND' if validation['has_inf'] else '✓ None'}\n\n")

        # Marker genes
        if validation['marker_genes']:
            f.write("## Marker Gene Validation\n\n")
            f.write("| Gene | Gene ID | Top Celltype | Max Value |\n")
            f.write("|------|---------|--------------|----------|\n")
            for gene_name, info in validation['marker_genes'].items():
                f.write(f"| {gene_name} | {info['gene_id']} | {info['top_celltype']} | {info['max_value']:.6f} |\n")
            f.write("\n")

        # Consolidation breakdown
        f.write("## Consolidation Breakdown\n\n")
        f.write(f"Total consolidated celltypes: {len(metadata)}\n\n")

        # Summary by number of tasks merged
        tasks_merged_counts = metadata['n_tasks_merged'].value_counts().sort_index()
        f.write("### Distribution by Tasks Merged\n\n")
        f.write("| Tasks Merged | Count |\n")
        f.write("|--------------|-------|\n")
        for n_tasks, count in tasks_merged_counts.items():
            f.write(f"| {n_tasks} | {count} |\n")
        f.write("\n")

        # Top consolidated groups
        top_consolidated = metadata.nlargest(10, 'n_tasks_merged')
        f.write("### Top 10 Consolidated Groups (by tasks merged)\n\n")
        f.write("| Consolidated Name | Tasks | Original Celltypes | Timepoints |\n")
        f.write("|-------------------|-------|-------------------|------------|\n")
        for _, row in top_consolidated.iterrows():
            f.write(f"| {row['consolidated_name']} | {row['n_tasks_merged']} | "
                   f"{row['n_original_celltypes']} | {row['timepoints_covered']} |\n")
        f.write("\n")

        # Single-task celltypes (kept separate)
        single_task = metadata[metadata['n_tasks_merged'] == 1]
        f.write(f"### Single-Task Celltypes (Kept Separate)\n\n")
        f.write(f"Total: {len(single_task)} celltypes\n\n")
        if len(single_task) <= 20:
            for _, row in single_task.iterrows():
                f.write(f"- {row['consolidated_name']} @ {row['timepoints_covered']}\n")
        else:
            for _, row in single_task.head(20).iterrows():
                f.write(f"- {row['consolidated_name']} @ {row['timepoints_covered']}\n")
            f.write(f"\n... and {len(single_task) - 20} more\n")
        f.write("\n")

        # Success criteria
        f.write("## Success Criteria\n\n")
        success_checks = [
            (validation['consolidated_shape'][1] >= 50 and validation['consolidated_shape'][1] <= 70,
             f"Output has ~55-60 celltypes ({validation['consolidated_shape'][1]})"),
            (not validation['has_nan'], "No NaN values"),
            (not validation['has_inf'], "No infinite values"),
            (validation['consolidated_min'] >= 0.0, "Min value >= 0.0"),
            (validation['consolidated_max'] <= 0.2, "Max value <= 0.2"),
            (len(validation['marker_genes']) > 0, "Marker genes validated"),
        ]

        for passed, criterion in success_checks:
            status = "✓" if passed else "❌"
            f.write(f"- {status} {criterion}\n")
        f.write("\n")

        f.write("---\n\n")
        f.write("## Next Steps\n\n")
        f.write("1. Run clustering analysis on consolidated data\n")
        f.write("2. Compare to original clustering (119 celltypes, 304 tasks)\n")
        f.write("3. Validate with collaborator\n")
        f.write("4. Use consolidated data for downstream analyses\n")

    print(f"  Report saved to: {report_path}")


def main():
    """Main consolidation pipeline."""

    # Parse arguments
    parser = argparse.ArgumentParser(
        description='Consolidate gene expression matrix by developmental lineages'
    )
    parser.add_argument(
        '--input',
        default='results/all_promoters_analysis',
        help='Input directory with promoter_activity_matrix.csv'
    )
    parser.add_argument(
        '--output',
        default='results/all_promoters_analysis/consolidated',
        help='Output directory for consolidated results'
    )
    parser.add_argument(
        '--consolidation-csv',
        default='results/all_promoters_analysis/celltype_consolidation_mapping_for_review.csv',
        help='Path to consolidation mapping CSV'
    )
    parser.add_argument(
        '--method',
        default='mean',
        choices=['mean', 'median', 'max'],
        help='Aggregation method: mean (default), median (outlier-robust), max (peak expression)'
    )
    args = parser.parse_args()

    print("=" * 80)
    print("CELLTYPE CONSOLIDATION PIPELINE")
    print("=" * 80)
    print()

    # Create output directory
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {output_dir}\n")

    # Step 1: Load consolidation mapping
    print("[Step 1/8] Loading consolidation mapping")
    consolidated_map, keep_separate_set = load_consolidation_mapping(args.consolidation_csv)
    print()

    # Step 2: Load task metadata
    print("[Step 2/8] Loading task metadata")
    task_mapping_path = 'data/task_to_celltype_mapping.json'
    print(f"  Loading from: {task_mapping_path}")
    with open(task_mapping_path) as f:
        task_mapping = json.load(f)
    print(f"  Loaded {len(task_mapping)} tasks")
    print()

    # Step 3: Create task-to-consolidated mapping
    print("[Step 3/8] Creating task consolidation map")
    task_to_consolidated, task_to_consolidated_full = create_task_consolidation_map(
        task_mapping, consolidated_map, keep_separate_set
    )
    print()

    # Step 4: Load predictions
    print("[Step 4/8] Loading promoter activity matrix")
    matrix_path = f"{args.input}/promoter_activity_matrix.csv"
    print(f"  Loading from: {matrix_path}")
    print(f"  (This may take 10-15 seconds for 297 MB file)")
    predictions = pd.read_csv(matrix_path, index_col=0)
    print(f"  Loaded matrix: {predictions.shape[0]:,} genes × {predictions.shape[1]} tasks")
    print()

    # Step 5: Aggregate by consolidated celltype
    print(f"[Step 5/8] Aggregating by consolidated celltype (method: {args.method})")
    consolidated_matrix = aggregate_by_consolidated_celltype(predictions, task_to_consolidated, method=args.method)
    print()

    # Step 6: Save consolidated matrix
    print("[Step 6/8] Saving consolidated matrix")
    output_matrix_path = output_dir / 'consolidated_promoter_activity_matrix.csv'
    print(f"  Saving to: {output_matrix_path}")
    consolidated_matrix.to_csv(output_matrix_path)
    print(f"  Saved: {consolidated_matrix.shape[0]:,} genes × {consolidated_matrix.shape[1]} celltypes")
    print()

    # Step 7: Create and save metadata
    print("[Step 7/8] Creating consolidation metadata")
    metadata = create_metadata(task_to_consolidated, task_mapping, consolidated_map)
    metadata_path = output_dir / 'consolidation_metadata.csv'
    metadata.to_csv(metadata_path, index=False)
    print(f"  Metadata saved to: {metadata_path}")

    # Save task mapping
    task_mapping_output = output_dir / 'task_to_consolidated_celltype_mapping.json'
    with open(task_mapping_output, 'w') as f:
        json.dump(task_to_consolidated_full, f, indent=2)
    print(f"  Task mapping saved to: {task_mapping_output}")
    print()

    # Step 8: Validate and generate report
    print("[Step 8/8] Validating and generating report")
    gene_metadata_path = f"{args.input}/gene_metadata.csv"
    gene_metadata = pd.read_csv(gene_metadata_path, index_col=0)

    validation_results = validate_consolidation(predictions, consolidated_matrix, gene_metadata)
    generate_report(validation_results, metadata, output_dir)
    print()

    # Final summary
    print("=" * 80)
    print("✓ CONSOLIDATION COMPLETE!")
    print("=" * 80)
    print()
    print(f"Original:     {predictions.shape[0]:,} genes × {predictions.shape[1]} tasks")
    print(f"Consolidated: {consolidated_matrix.shape[0]:,} genes × {consolidated_matrix.shape[1]} celltypes")
    print(f"Reduction:    {100 * (1 - consolidated_matrix.shape[1]/predictions.shape[1]):.1f}% fewer features")
    print()
    print("Output files:")
    print(f"  - {output_matrix_path}")
    print(f"  - {metadata_path}")
    print(f"  - {task_mapping_output}")
    print(f"  - {output_dir / 'CONSOLIDATION_REPORT.md'}")
    print()
    print("Next steps:")
    print("  1. Review CONSOLIDATION_REPORT.md")
    print("  2. Run clustering analysis:")
    print(f"     python scripts/cluster_gene_expression.py \\")
    print(f"       --input {args.output} \\")
    print(f"       --output {args.output}/../cluster-consolidated \\")
    print(f"       --find_optimal_k --normalization zscore")
    print()


if __name__ == '__main__':
    main()
