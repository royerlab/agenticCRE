#!/usr/bin/env python3
"""
Visualize myf5 expression to illustrate olfactory dominance bias.

Creates:
1. Bar chart: myf5 expression across consolidated celltypes
2. Heatmap: myf5 expression across celltype × timepoint matrix
3. Comparison bar chart: olfactory vs myotome across timepoints
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import json
from pathlib import Path


def load_myf5_consolidated():
    """Load myf5 expression from consolidated matrix."""
    matrix = pd.read_csv('results/all_promoters_analysis/consolidated/consolidated_promoter_activity_matrix.csv',
                         index_col=0)
    myf5_id = 'ENSDARG00000011222'

    if myf5_id in matrix.index:
        return matrix.loc[myf5_id].sort_values(ascending=False)
    return None


def load_myf5_raw_tasks():
    """Load myf5 expression from raw 304-task matrix."""
    matrix = pd.read_csv('results/all_promoters_analysis/promoter_activity_matrix.csv',
                         index_col=0)
    myf5_id = 'ENSDARG00000011222'

    with open('data/task_to_celltype_mapping.json') as f:
        task_mapping = json.load(f)

    if myf5_id in matrix.index:
        myf5_data = []
        for task_idx, info in task_mapping.items():
            task_col = f"task_{task_idx}"
            if task_col in matrix.columns:
                myf5_data.append({
                    'task_idx': int(task_idx),
                    'celltype': info['celltype'],
                    'timepoint': info['timepoint'],
                    'celltype_timepoint': info['celltype_timepoint'],
                    'expression': matrix.loc[myf5_id, task_col]
                })

        return pd.DataFrame(myf5_data), task_mapping

    return None, None


def create_celltype_timepoint_matrix(myf5_df):
    """Create celltype × timepoint matrix for heatmap."""
    # Define timepoint order
    timepoint_order = ['10hpf', '12hpf', '14hpf', '16hpf', '19hpf', '24hpf', '2dpf', '3dpf', '5dpf', '10dpf']

    # Pivot to create matrix
    matrix = myf5_df.pivot_table(
        index='celltype',
        columns='timepoint',
        values='expression',
        aggfunc='mean'  # Average if multiple entries
    )

    # Reorder columns by developmental time
    available_timepoints = [tp for tp in timepoint_order if tp in matrix.columns]
    matrix = matrix[available_timepoints]

    # Sort rows by mean expression (descending)
    matrix['mean_expression'] = matrix.mean(axis=1)
    matrix = matrix.sort_values('mean_expression', ascending=False)
    matrix = matrix.drop('mean_expression', axis=1)

    return matrix


def plot_consolidated_barplot(myf5_consolidated, output_dir):
    """Create bar chart of myf5 across consolidated celltypes."""

    fig, ax = plt.subplots(figsize=(14, 8))

    # Get top 30 celltypes
    top_celltypes = myf5_consolidated.head(30)

    # Color code: olfactory (red), myotome/muscle (green), other (gray)
    colors = []
    for celltype in top_celltypes.index:
        if 'olfactory' in celltype.lower():
            colors.append('#d62728')  # Red
        elif any(x in celltype.lower() for x in ['myotome', 'muscle']):
            colors.append('#2ca02c')  # Green
        else:
            colors.append('#7f7f7f')  # Gray

    # Create bar plot
    bars = ax.barh(range(len(top_celltypes)), top_celltypes.values, color=colors)
    ax.set_yticks(range(len(top_celltypes)))
    ax.set_yticklabels(top_celltypes.index, fontsize=9)
    ax.set_xlabel('Predicted Promoter Activity (Consolidated)', fontsize=12, fontweight='bold')
    ax.set_ylabel('Celltype', fontsize=12, fontweight='bold')
    ax.set_title('myf5 Expression Across Celltypes (Top 30)\nShowing Olfactory Dominance Issue',
                 fontsize=14, fontweight='bold', pad=20)

    # Add legend
    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor='#d62728', label='Olfactory system'),
        Patch(facecolor='#2ca02c', label='Myotome/Muscle'),
        Patch(facecolor='#7f7f7f', label='Other celltypes')
    ]
    ax.legend(handles=legend_elements, loc='lower right', fontsize=10)

    # Add annotations for key celltypes
    for i, (celltype, value) in enumerate(top_celltypes.items()):
        if 'olfactory' in celltype.lower() and i == 0:
            ax.text(value + 0.001, i, f'  HIGHEST\n  (Expected: myotome)',
                   va='center', fontsize=8, color='red', fontweight='bold')
        elif 'myotome' in celltype.lower():
            myotome_rank = list(myf5_consolidated.index).index(celltype) + 1
            ax.text(value + 0.001, i, f'  Rank #{myotome_rank}',
                   va='center', fontsize=8, color='green', fontweight='bold')

    # Add grid
    ax.grid(axis='x', alpha=0.3, linestyle='--')
    ax.set_axisbelow(True)

    # Invert y-axis so highest is at top
    ax.invert_yaxis()

    plt.tight_layout()
    output_path = Path(output_dir) / 'myf5_consolidated_barplot.png'
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"  Saved: {output_path}")
    plt.close()


def plot_celltype_timepoint_heatmap(matrix, output_dir):
    """Create heatmap of myf5 across celltype × timepoint."""

    # Limit to top 40 celltypes by mean expression
    if len(matrix) > 40:
        matrix = matrix.head(40)

    fig, ax = plt.subplots(figsize=(12, 16))

    # Create heatmap
    sns.heatmap(
        matrix,
        cmap='YlOrRd',
        cbar_kws={'label': 'Predicted Activity'},
        linewidths=0.5,
        linecolor='white',
        ax=ax,
        vmin=0,
        vmax=matrix.max().max()
    )

    ax.set_xlabel('Developmental Timepoint', fontsize=12, fontweight='bold')
    ax.set_ylabel('Celltype', fontsize=12, fontweight='bold')
    ax.set_title('myf5 Expression Across Development\nCelltype × Timepoint Heatmap (Top 40 by mean)',
                 fontsize=14, fontweight='bold', pad=20)

    # Rotate x-axis labels
    ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha='right')

    # Highlight key rows
    for i, celltype in enumerate(matrix.index):
        if 'olfactory' in celltype.lower():
            ax.get_yticklabels()[i].set_color('red')
            ax.get_yticklabels()[i].set_weight('bold')
        elif 'myotome' in celltype.lower():
            ax.get_yticklabels()[i].set_color('green')
            ax.get_yticklabels()[i].set_weight('bold')

    plt.tight_layout()
    output_path = Path(output_dir) / 'myf5_celltype_timepoint_heatmap.png'
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"  Saved: {output_path}")
    plt.close()


def plot_olfactory_vs_myotome_comparison(myf5_df, output_dir):
    """Create comparison plot: olfactory vs myotome across timepoints."""

    # Filter for olfactory and myotome
    olfactory_data = myf5_df[myf5_df['celltype'].str.contains('olfactory', case=False)]
    myotome_data = myf5_df[myf5_df['celltype'].str.contains('myotome', case=False)]

    # Define timepoint order
    timepoint_order = ['10hpf', '12hpf', '14hpf', '16hpf', '19hpf', '24hpf', '2dpf', '3dpf', '5dpf', '10dpf']

    # Get available timepoints
    olf_timepoints = olfactory_data.groupby('timepoint')['expression'].mean()
    myo_timepoints = myotome_data.groupby('timepoint')['expression'].mean()

    # Create plot
    fig, ax = plt.subplots(figsize=(12, 6))

    x_positions = range(len(timepoint_order))
    olf_values = [olf_timepoints.get(tp, 0) for tp in timepoint_order]
    myo_values = [myo_timepoints.get(tp, 0) for tp in timepoint_order]

    width = 0.35
    ax.bar([x - width/2 for x in x_positions], olf_values, width,
           label='Olfactory system', color='#d62728', alpha=0.8)
    ax.bar([x + width/2 for x in x_positions], myo_values, width,
           label='Myotome', color='#2ca02c', alpha=0.8)

    ax.set_xlabel('Developmental Timepoint', fontsize=12, fontweight='bold')
    ax.set_ylabel('Predicted Promoter Activity', fontsize=12, fontweight='bold')
    ax.set_title('myf5 Expression: Olfactory vs Myotome Across Development\nMuscle marker shows HIGHER activity in nose than muscle',
                 fontsize=14, fontweight='bold', pad=20)
    ax.set_xticks(x_positions)
    ax.set_xticklabels(timepoint_order, rotation=45, ha='right')
    ax.legend(fontsize=11, loc='upper left')
    ax.grid(axis='y', alpha=0.3, linestyle='--')
    ax.set_axisbelow(True)

    # Add ratio annotation
    olf_mean = np.mean([v for v in olf_values if v > 0])
    myo_mean = np.mean([v for v in myo_values if v > 0])
    ratio = olf_mean / myo_mean if myo_mean > 0 else 0

    ax.text(0.98, 0.95, f'Mean ratio (Olfactory/Myotome): {ratio:.2f}x',
           transform=ax.transAxes, ha='right', va='top',
           bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8),
           fontsize=11, fontweight='bold')

    plt.tight_layout()
    output_path = Path(output_dir) / 'myf5_olfactory_vs_myotome_comparison.png'
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"  Saved: {output_path}")
    plt.close()


def plot_specific_celltypes_timeseries(myf5_df, output_dir):
    """Create line plot showing specific celltypes over time."""

    # Select key celltypes
    key_celltypes = [
        'olfactory pit',
        'olfactory bulb',
        'myotome',
        'pectoral fin musculature',
        'adaxial cell',
        'muscle pioneer'
    ]

    timepoint_order = ['10hpf', '12hpf', '14hpf', '16hpf', '19hpf', '24hpf', '2dpf', '3dpf', '5dpf', '10dpf']

    fig, ax = plt.subplots(figsize=(12, 7))

    colors = {
        'olfactory pit': '#d62728',
        'olfactory bulb': '#ff7f0e',
        'myotome': '#2ca02c',
        'pectoral fin musculature': '#17becf',
        'adaxial cell': '#9467bd',
        'muscle pioneer': '#8c564b'
    }

    for celltype in key_celltypes:
        celltype_data = myf5_df[myf5_df['celltype'] == celltype]
        if len(celltype_data) > 0:
            # Group by timepoint
            timeseries = celltype_data.groupby('timepoint')['expression'].mean()

            # Reindex to include all timepoints
            timeseries = timeseries.reindex(timepoint_order, fill_value=np.nan)

            # Plot with markers
            ax.plot(timepoint_order, timeseries.values,
                   marker='o', linewidth=2, markersize=8,
                   label=celltype, color=colors.get(celltype, 'gray'),
                   alpha=0.8)

    ax.set_xlabel('Developmental Timepoint', fontsize=12, fontweight='bold')
    ax.set_ylabel('Predicted Promoter Activity', fontsize=12, fontweight='bold')
    ax.set_title('myf5 Expression Dynamics Across Development\nKey Muscle and Olfactory Celltypes',
                 fontsize=14, fontweight='bold', pad=20)
    ax.legend(fontsize=10, loc='upper left', framealpha=0.9)
    ax.grid(alpha=0.3, linestyle='--')
    ax.set_axisbelow(True)

    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()

    output_path = Path(output_dir) / 'myf5_timeseries_key_celltypes.png'
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"  Saved: {output_path}")
    plt.close()


def main():
    """Main visualization pipeline."""

    print("=" * 80)
    print("VISUALIZING MYF5 OLFACTORY DOMINANCE BIAS")
    print("=" * 80)
    print()

    # Create output directory
    output_dir = Path('results/all_promoters_analysis/olfactory_dominance_figures')
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {output_dir}")
    print()

    # Load data
    print("[1/5] Loading consolidated myf5 expression...")
    myf5_consolidated = load_myf5_consolidated()
    if myf5_consolidated is None:
        print("ERROR: myf5 not found in consolidated matrix")
        return
    print(f"  Loaded {len(myf5_consolidated)} consolidated celltypes")
    print()

    print("[2/5] Loading raw 304-task myf5 expression...")
    myf5_df, task_mapping = load_myf5_raw_tasks()
    if myf5_df is None:
        print("ERROR: myf5 not found in raw matrix")
        return
    print(f"  Loaded {len(myf5_df)} task predictions")
    print()

    # Create visualizations
    print("[3/5] Creating consolidated celltypes bar plot...")
    plot_consolidated_barplot(myf5_consolidated, output_dir)
    print()

    print("[4/5] Creating celltype × timepoint heatmap...")
    matrix = create_celltype_timepoint_matrix(myf5_df)
    plot_celltype_timepoint_heatmap(matrix, output_dir)
    print()

    print("[5/5] Creating comparison plots...")
    plot_olfactory_vs_myotome_comparison(myf5_df, output_dir)
    plot_specific_celltypes_timeseries(myf5_df, output_dir)
    print()

    # Summary statistics
    print("=" * 80)
    print("SUMMARY STATISTICS")
    print("=" * 80)

    print("\nTop 5 celltypes (consolidated):")
    for i, (celltype, value) in enumerate(myf5_consolidated.head(5).items(), 1):
        print(f"  {i}. {celltype:40} {value:.6f}")

    print(f"\nmyotome rank: #{list(myf5_consolidated.index).index('myotome') + 1} / {len(myf5_consolidated)}")
    print(f"myotome value: {myf5_consolidated['myotome']:.6f}")

    olf_mean = myf5_consolidated['olfactory_system']
    myo_mean = myf5_consolidated['myotome']
    print(f"\nOlfactory/Myotome ratio: {olf_mean / myo_mean:.2f}x")

    print("\n" + "=" * 80)
    print("✓ VISUALIZATION COMPLETE!")
    print("=" * 80)
    print(f"\nFigures saved to: {output_dir}")
    print("\nGenerated files:")
    print("  - myf5_consolidated_barplot.png")
    print("  - myf5_celltype_timepoint_heatmap.png")
    print("  - myf5_olfactory_vs_myotome_comparison.png")
    print("  - myf5_timeseries_key_celltypes.png")
    print()


if __name__ == '__main__':
    main()
