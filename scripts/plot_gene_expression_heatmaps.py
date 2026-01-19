#!/usr/bin/env python3
"""
Plot gene expression heatmaps across celltype-timepoint combinations.

Usage:
    python scripts/plot_gene_expression_heatmaps.py \
        --genes meox1 myf5 pax6a \
        --output results/all_promoters_analysis/gene_heatmaps

Author: Claude Code & Computational Biology Team
Date: 2025-12-15
"""

import argparse
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path


def load_data(results_dir):
    """Load prediction matrix and metadata."""
    # Load predictions
    matrix_file = Path(results_dir) / "promoter_activity_matrix.csv"
    predictions = pd.read_csv(matrix_file, index_col=0)

    # Load gene metadata
    gene_metadata = pd.read_csv(Path(results_dir) / "gene_metadata.csv", index_col=0)

    # Load task mapping
    with open("data/task_to_celltype_mapping.json") as f:
        task_mapping = json.load(f)

    return predictions, gene_metadata, task_mapping


def find_gene_id(gene_name, gene_metadata):
    """Find ENSEMBL ID for gene name (case-insensitive)."""
    matches = gene_metadata[
        gene_metadata['gene_name'].str.lower() == gene_name.lower()
    ]

    if len(matches) == 0:
        return None
    elif len(matches) == 1:
        return matches.index[0]
    else:
        # Multiple matches - return first
        print(f"Warning: Multiple matches for {gene_name}, using first")
        return matches.index[0]


def create_heatmap_data(gene_id, predictions, task_mapping):
    """
    Reshape predictions into celltype × timepoint matrix.

    Returns:
        DataFrame with celltypes as rows, timepoints as columns
    """
    # Get predictions for this gene
    gene_predictions = predictions.loc[gene_id]

    # Extract celltype-timepoint for each task
    data = []
    for task_idx_str, value in gene_predictions.items():
        task_idx = int(task_idx_str.replace('task_', ''))

        if str(task_idx) in task_mapping:
            info = task_mapping[str(task_idx)]
            data.append({
                'celltype': info['celltype'],
                'timepoint': info['timepoint'],
                'value': value
            })

    df = pd.DataFrame(data)

    # Pivot to create celltype × timepoint matrix
    heatmap_data = df.pivot(index='celltype', columns='timepoint', values='value')

    # Sort timepoints chronologically
    timepoint_order = ['10hpf', '12hpf', '14hpf', '16hpf', '19hpf',
                       '24hpf', '2dpf', '3dpf', '5dpf', '10dpf']
    heatmap_data = heatmap_data[
        [tp for tp in timepoint_order if tp in heatmap_data.columns]
    ]

    return heatmap_data


def plot_gene_heatmap(gene_name, gene_id, heatmap_data, output_file):
    """Create and save heatmap visualization."""
    fig, ax = plt.subplots(figsize=(12, 10))

    # Create heatmap
    sns.heatmap(
        heatmap_data,
        cmap='magma',
        ax=ax,
        cbar_kws={'label': 'Predicted Activity'},
        xticklabels=True,
        yticklabels=True,
        linewidths=0.5,
        linecolor='gray'
    )

    # Format
    ax.set_xlabel('Developmental Stage', fontsize=12)
    ax.set_ylabel('Cell Type', fontsize=12)
    ax.set_title(f'{gene_name} Promoter Activity\n({gene_id})',
                 fontsize=14, fontweight='bold')

    plt.xticks(rotation=45, ha='right')
    plt.yticks(rotation=0)
    plt.tight_layout()

    # Save
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"✓ Saved: {output_file}")


def main():
    parser = argparse.ArgumentParser(
        description="Plot gene expression heatmaps"
    )
    parser.add_argument(
        '--genes',
        nargs='+',
        required=True,
        help='Gene names to plot (e.g., meox1 myf5 pax6a)'
    )
    parser.add_argument(
        '--input',
        default='results/all_promoters_analysis',
        help='Directory containing prediction matrix'
    )
    parser.add_argument(
        '--output',
        default='results/all_promoters_analysis/gene_heatmaps',
        help='Output directory for plots'
    )

    args = parser.parse_args()

    # Create output directory
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print(" " * 20 + "GENE EXPRESSION HEATMAPS")
    print("=" * 80)
    print(f"\nGenes to plot: {', '.join(args.genes)}")
    print(f"Output directory: {output_dir}\n")

    # Load data
    print("Loading data...")
    predictions, gene_metadata, task_mapping = load_data(args.input)
    print(f"  Loaded predictions: {predictions.shape}")
    print(f"  Loaded gene metadata: {gene_metadata.shape}")
    print(f"  Loaded task mapping: {len(task_mapping)} tasks\n")

    # Process each gene
    for gene_name in args.genes:
        print(f"Processing {gene_name}...")

        # Find gene ID
        gene_id = find_gene_id(gene_name, gene_metadata)

        if gene_id is None:
            print(f"  ❌ Gene '{gene_name}' not found in dataset")
            continue

        if gene_id not in predictions.index:
            print(f"  ❌ Gene ID '{gene_id}' not in predictions")
            continue

        print(f"  Found: {gene_id}")

        # Create heatmap data
        heatmap_data = create_heatmap_data(gene_id, predictions, task_mapping)
        print(f"  Heatmap shape: {heatmap_data.shape} "
              f"({heatmap_data.shape[0]} celltypes × {heatmap_data.shape[1]} timepoints)")

        # Plot
        output_file = output_dir / f"{gene_name}_expression_heatmap.png"
        plot_gene_heatmap(gene_name, gene_id, heatmap_data, output_file)

    print("\n" + "=" * 80)
    print(" " * 30 + "COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()
