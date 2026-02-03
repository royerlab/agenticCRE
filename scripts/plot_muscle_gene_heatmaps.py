#!/usr/bin/env python3
"""
Generate heatmaps for muscle/cardiac genes from cluster 11.

Creates heatmaps showing predicted activity across celltypes (rows) and timepoints (columns).
Rows are clustered using hierarchical clustering (ward linkage + euclidean distance).

Usage:
    python scripts/plot_muscle_gene_heatmaps.py
"""

import os
import gzip
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.cluster.hierarchy import linkage, dendrogram
from scipy.spatial.distance import pdist

# Configuration
ACTIVITY_MATRIX = 'results/all_promoters_2kb_analysis/promoter_activity_matrix.csv'
TASK_MAPPING = 'data/task_to_celltype_mapping.json'
GTF_FILE = '/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/genes/genes.gtf.gz'
OUTPUT_DIR = 'results/all_promoters_analysis_comp/muscle_gene_heatmaps'

# Genes of interest (muscle/cardiac from cluster 11)
GENES_OF_INTEREST = [
    'myl4',      # Myosin light chain 4 (atrial)
    'desma',     # Desmin
    'RYR2',      # Ryanodine receptor 2
    'tnnc1b',    # Troponin C
    'mkxa',      # Mohawk homeobox (tendon)
    'msc',       # Musculin (MyoR)
    'prrx1a',    # Paired related homeobox
    'foxc1a',    # Forkhead box C1
    'ldb1a',     # LIM domain binding 1a
    'ldb1b',     # LIM domain binding 1b
]

# Timepoint order for columns
TIMEPOINT_ORDER = ['10hpf', '12hpf', '14hpf', '16hpf', '19hpf', '24hpf', '2dpf', '3dpf', '5dpf', '10dpf']


def load_gene_symbol_to_id_mapping(gtf_path: str) -> dict:
    """Load gene symbol to Ensembl gene ID mapping from GTF file."""
    print(f"Loading gene mapping from {gtf_path}...")

    symbol_to_id = {}

    with gzip.open(gtf_path, 'rt') as f:
        for line in f:
            if line.startswith('#'):
                continue

            fields = line.strip().split('\t')
            if len(fields) < 9:
                continue

            if fields[2] != 'gene':
                continue

            # Parse attributes
            attrs = fields[8]
            gene_id = None
            gene_name = None

            for attr in attrs.split(';'):
                attr = attr.strip()
                if attr.startswith('gene_id'):
                    gene_id = attr.split('"')[1]
                elif attr.startswith('gene_name'):
                    gene_name = attr.split('"')[1]

            if gene_id and gene_name:
                # Store both original case and lowercase for matching
                symbol_to_id[gene_name] = gene_id
                symbol_to_id[gene_name.lower()] = gene_id

    print(f"  Loaded {len(symbol_to_id) // 2} gene mappings")
    return symbol_to_id


def load_task_mapping(mapping_path: str) -> pd.DataFrame:
    """Load task to celltype/timepoint mapping."""
    print(f"Loading task mapping from {mapping_path}...")

    with open(mapping_path) as f:
        mapping = json.load(f)

    # Convert to dataframe
    rows = []
    for task_idx, info in mapping.items():
        rows.append({
            'task_idx': int(task_idx),
            'task_name': f'task_{int(task_idx):03d}',
            'celltype': info['celltype'],
            'timepoint': info['timepoint'],
        })

    df = pd.DataFrame(rows)
    print(f"  Loaded {len(df)} tasks")
    return df


def load_activity_matrix(filepath: str) -> pd.DataFrame:
    """Load activity matrix from CSV."""
    print(f"Loading activity matrix from {filepath}...")
    df = pd.read_csv(filepath, index_col=0)
    print(f"  Shape: {df.shape}")
    return df


def extract_gene_data(activity_df: pd.DataFrame, gene_id: str,
                      task_mapping: pd.DataFrame) -> pd.DataFrame:
    """Extract and reshape data for a single gene into celltype x timepoint matrix."""

    if gene_id not in activity_df.index:
        return None

    # Get the activity values for this gene
    gene_activities = activity_df.loc[gene_id]

    # Create a dataframe with celltype, timepoint, and activity
    data = []
    for _, row in task_mapping.iterrows():
        task_name = row['task_name']
        if task_name in gene_activities.index:
            data.append({
                'celltype': row['celltype'],
                'timepoint': row['timepoint'],
                'activity': gene_activities[task_name]
            })

    if not data:
        return None

    df = pd.DataFrame(data)

    # Pivot to create celltype x timepoint matrix
    # Average if there are duplicates (shouldn't happen)
    pivot_df = df.pivot_table(
        index='celltype',
        columns='timepoint',
        values='activity',
        aggfunc='mean'
    )

    # Reorder columns by timepoint
    cols_present = [t for t in TIMEPOINT_ORDER if t in pivot_df.columns]
    pivot_df = pivot_df[cols_present]

    return pivot_df


def plot_gene_heatmap(data: pd.DataFrame, gene_symbol: str, output_path: str):
    """Create clustered heatmap for a gene."""

    # Remove rows with all NaN
    data = data.dropna(how='all')

    if data.shape[0] < 2:
        print(f"  Warning: Not enough celltypes with data for {gene_symbol}")
        return

    # Fill remaining NaN with 0 for clustering
    data_filled = data.fillna(0)

    # Calculate linkage for row clustering
    if data_filled.shape[0] > 1:
        row_linkage = linkage(pdist(data_filled.values, metric='euclidean'), method='ward')
    else:
        row_linkage = None

    # Create figure
    fig_height = max(8, data.shape[0] * 0.15)
    fig_width = max(8, data.shape[1] * 0.8 + 3)

    # Use seaborn clustermap
    g = sns.clustermap(
        data_filled,
        row_linkage=row_linkage,
        col_cluster=False,  # Don't cluster timepoints
        cmap='RdBu_r',
        center=0,
        figsize=(fig_width, fig_height),
        dendrogram_ratio=(0.1, 0.02),
        cbar_pos=(0.02, 0.8, 0.03, 0.15),
        xticklabels=True,
        yticklabels=True,
    )

    g.ax_heatmap.set_xlabel('Timepoint', fontsize=12)
    g.ax_heatmap.set_ylabel('Cell Type', fontsize=12)
    g.fig.suptitle(f'{gene_symbol} Predicted Activity\n(Celltypes clustered by Ward + Euclidean)',
                   fontsize=14, y=1.02)

    # Rotate x labels
    plt.setp(g.ax_heatmap.get_xticklabels(), rotation=45, ha='right')

    # Adjust y tick label size if many celltypes
    if data.shape[0] > 50:
        plt.setp(g.ax_heatmap.get_yticklabels(), fontsize=6)
    elif data.shape[0] > 30:
        plt.setp(g.ax_heatmap.get_yticklabels(), fontsize=8)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {output_path}")


def main():
    print("=" * 70)
    print("Muscle/Cardiac Gene Heatmap Generation")
    print("=" * 70)

    # Create output directory
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Load mappings
    symbol_to_id = load_gene_symbol_to_id_mapping(GTF_FILE)
    task_mapping = load_task_mapping(TASK_MAPPING)

    # Load activity matrix
    activity_df = load_activity_matrix(ACTIVITY_MATRIX)

    # Process each gene
    print("\nGenerating heatmaps...")

    for gene_symbol in GENES_OF_INTEREST:
        print(f"\nProcessing {gene_symbol}...")

        # Find gene ID
        gene_id = symbol_to_id.get(gene_symbol) or symbol_to_id.get(gene_symbol.lower())

        if not gene_id:
            print(f"  Warning: Could not find gene ID for {gene_symbol}")
            continue

        print(f"  Gene ID: {gene_id}")

        # Extract and reshape data
        gene_data = extract_gene_data(activity_df, gene_id, task_mapping)

        if gene_data is None or gene_data.empty:
            print(f"  Warning: No data found for {gene_symbol}")
            continue

        print(f"  Data shape: {gene_data.shape[0]} celltypes x {gene_data.shape[1]} timepoints")

        # Plot heatmap
        output_path = os.path.join(OUTPUT_DIR, f'{gene_symbol}_heatmap.png')
        plot_gene_heatmap(gene_data, gene_symbol, output_path)

    # Create combined summary figure
    print("\nCreating combined summary figure...")
    create_combined_figure(activity_df, symbol_to_id, task_mapping)

    print("\n" + "=" * 70)
    print("Done!")
    print("=" * 70)
    print(f"\nOutput directory: {OUTPUT_DIR}")


def create_combined_figure(activity_df: pd.DataFrame, symbol_to_id: dict,
                           task_mapping: pd.DataFrame):
    """Create a combined figure with all genes as small heatmaps."""

    # Subset of key genes for combined figure
    key_genes = ['myl4', 'desma', 'RYR2', 'tnnc1b', 'mkxa', 'msc']

    fig, axes = plt.subplots(2, 3, figsize=(18, 14))
    axes = axes.flatten()

    for idx, gene_symbol in enumerate(key_genes):
        ax = axes[idx]

        gene_id = symbol_to_id.get(gene_symbol) or symbol_to_id.get(gene_symbol.lower())
        if not gene_id:
            ax.text(0.5, 0.5, f'{gene_symbol}\nNot found', ha='center', va='center')
            ax.set_title(gene_symbol)
            continue

        gene_data = extract_gene_data(activity_df, gene_id, task_mapping)
        if gene_data is None or gene_data.empty:
            ax.text(0.5, 0.5, f'{gene_symbol}\nNo data', ha='center', va='center')
            ax.set_title(gene_symbol)
            continue

        # Fill NaN for clustering
        data_filled = gene_data.fillna(0)

        # Cluster rows
        if data_filled.shape[0] > 1:
            row_linkage = linkage(pdist(data_filled.values, metric='euclidean'), method='ward')
            # Get reordered indices from dendrogram
            dendro = dendrogram(row_linkage, no_plot=True)
            reordered_idx = dendro['leaves']
            data_clustered = data_filled.iloc[reordered_idx]
        else:
            data_clustered = data_filled

        # Plot heatmap
        im = ax.imshow(data_clustered.values, aspect='auto', cmap='RdBu_r',
                       vmin=data_clustered.values.min(), vmax=data_clustered.values.max())

        ax.set_title(gene_symbol, fontsize=12, fontweight='bold')
        ax.set_xlabel('Timepoint', fontsize=10)
        ax.set_ylabel('Cell Type', fontsize=10)

        # Set x ticks
        ax.set_xticks(range(len(data_clustered.columns)))
        ax.set_xticklabels(data_clustered.columns, rotation=45, ha='right', fontsize=8)

        # Remove y tick labels for clarity (too many celltypes)
        ax.set_yticks([])

        # Add colorbar
        plt.colorbar(im, ax=ax, shrink=0.6)

    plt.suptitle('Muscle/Cardiac Gene Activity Across Celltypes and Timepoints\n(Rows clustered by Ward + Euclidean)',
                 fontsize=14, y=1.02)
    plt.tight_layout()

    output_path = os.path.join(OUTPUT_DIR, 'combined_muscle_genes_summary.png')
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {output_path}")


if __name__ == '__main__':
    main()
