#!/usr/bin/env python3
"""
Analyze the full expression profile of the optimized muscle promoter.

This script:
1. Loads the successful 200bp muscle enhancer sequence
2. Predicts activity across all 304 zebrafish celltype×timepoint tasks
3. Creates comprehensive visualizations showing expression profile
"""

import sys
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# ============================================================================
# Configuration
# ============================================================================

# Checkpoint (same as used in optimization)
CHECKPOINT_DIR = "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Genomic location (same as optimization)
CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840
WINDOW_SIZE = 524288

# Optimized sequence (from zebrafish_muscle_enhancer_results.txt)
OPTIMIZED_SEQUENCE = "TGACCGATCTCCCTTAGGGCTATGGTTAGCTATAAATAACCCTTGGGCCTCACGCGGGCAACAGCTGTTCATATATAACACGCGCTTACTGGCCTTTGTACTTCTTTGTTGCGTCGATGAGCTCAGTAGGAAAGCAAACAGAGGCCCTAGCCACGTGTAGCAAGAAGACTAGCGAACCCCACGAAAACTTACACCATGAC"

# EBFP cargo (same as optimization)
EBFP_seq = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

# Output directory
OUTPUT_DIR = repo_root / "reports" / "muscle_promoters_decima_zf"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Task mapping
TASK_MAPPING_FILE = repo_root / "data" / "task_to_celltype_mapping.json"

# Key celltypes to highlight
MUSCLE_CELLTYPES = ["myotome", "adaxial cell", "somite", "paraxial mesoderm"]
OFF_TARGET_CELLTYPES = ["brain", "heart", "neural tube", "neural crest", "notochord"]

# ============================================================================
# Main Analysis
# ============================================================================

def main():
    print("=" * 80)
    print("MUSCLE PROMOTER EXPRESSION PROFILE ANALYSIS")
    print("=" * 80)
    print()

    # Load task mapping
    print("Loading task-to-celltype mapping...")
    with open(TASK_MAPPING_FILE, 'r') as f:
        task_to_celltype = json.load(f)
    print(f"  ✓ Loaded {len(task_to_celltype)} task mappings")
    print()

    # Initialize Decima tools
    print("Initializing Decima model...")
    print("  (This may take 60-90 seconds)")
    print()
    tools = ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT_DIR,
        genome='GRCz11',
        tss_location=(CHROMOSOME, TSS_START),
        window_size=WINDOW_SIZE,
        tss_offset=TSS_OFFSET,
        device='cuda'
    )
    print("  ✓ Model initialized")
    print()

    # Predict activity
    print("Predicting activity across all 304 tasks...")
    print(f"  Sequence: {OPTIMIZED_SEQUENCE[:50]}...{OPTIMIZED_SEQUENCE[-20:]}")
    print(f"  Length: {len(OPTIMIZED_SEQUENCE)} bp")
    print()

    predictions = tools.predict_activity(
        OPTIMIZED_SEQUENCE,
        cargo_seq=EBFP_seq
    )

    print(f"  ✓ Predictions shape: {predictions.shape}")
    print(f"  ✓ Predictions range: [{predictions.min():.4f}, {predictions.max():.4f}]")
    print()

    # Create results DataFrame
    print("Creating results DataFrame...")
    results = []
    for task_idx in range(len(predictions)):
        task_info = task_to_celltype.get(str(task_idx), {})
        results.append({
            'task_id': task_idx,
            'celltype': task_info.get('celltype', 'unknown'),
            'timepoint': task_info.get('timepoint', 'unknown'),
            'n_cells': task_info.get('n_cells', 0),
            'predicted_activity': predictions[task_idx]
        })

    df = pd.DataFrame(results)
    print(f"  ✓ Created DataFrame with {len(df)} rows")
    print()

    # Save full results
    output_csv = OUTPUT_DIR / "full_expression_profile.csv"
    df.to_csv(output_csv, index=False)
    print(f"  ✓ Saved: {output_csv}")
    print()

    # Print summary statistics
    print("=" * 80)
    print("SUMMARY STATISTICS")
    print("=" * 80)
    print()

    # Overall stats
    print(f"Total tasks: {len(df)}")
    print(f"Mean activity: {df['predicted_activity'].mean():.4f}")
    print(f"Std activity: {df['predicted_activity'].std():.4f}")
    print(f"Max activity: {df['predicted_activity'].max():.4f}")
    print()

    # Top 10 celltypes across all timepoints
    print("Top 10 celltype×timepoint activities:")
    top10 = df.nlargest(10, 'predicted_activity')
    for i, row in top10.iterrows():
        muscle_flag = " 🔥" if row['celltype'] in MUSCLE_CELLTYPES else ""
        print(f"  {i+1:2d}. {row['celltype']:30s} @ {row['timepoint']:6s}: {row['predicted_activity']:.4f}{muscle_flag}")
    print()

    # Stats at 16hpf
    df_16hpf = df[df['timepoint'] == '16hpf']
    print(f"Activities at 16hpf ({len(df_16hpf)} celltypes):")
    print(f"  Mean: {df_16hpf['predicted_activity'].mean():.4f}")
    print(f"  Std:  {df_16hpf['predicted_activity'].std():.4f}")
    print()

    # Muscle tissue activities at 16hpf
    print("Muscle tissues at 16hpf:")
    for celltype in MUSCLE_CELLTYPES:
        activity = df_16hpf[df_16hpf['celltype'] == celltype]['predicted_activity']
        if len(activity) > 0:
            print(f"  {celltype:25s}: {activity.iloc[0]:.4f}")
    print()

    # Off-target activities at 16hpf
    print("Off-target tissues at 16hpf:")
    for celltype in OFF_TARGET_CELLTYPES:
        activity = df_16hpf[df_16hpf['celltype'] == celltype]['predicted_activity']
        if len(activity) > 0:
            print(f"  {celltype:25s}: {activity.iloc[0]:.4f}")
    print()

    # Create visualizations
    print("=" * 80)
    print("CREATING VISUALIZATIONS")
    print("=" * 80)
    print()

    create_barplot_16hpf(df, OUTPUT_DIR)
    create_timecourse_plot(df, OUTPUT_DIR)
    create_heatmap(df, OUTPUT_DIR)

    print()
    print("=" * 80)
    print("ANALYSIS COMPLETE")
    print("=" * 80)
    print()
    print(f"Output directory: {OUTPUT_DIR}")
    print()


def create_barplot_16hpf(df, output_dir):
    """Create bar plot of activities at 16hpf."""
    print("Creating bar plot for 16hpf activities...")

    # Filter for 16hpf
    df_16hpf = df[df['timepoint'] == '16hpf'].copy()
    df_16hpf = df_16hpf.sort_values('predicted_activity', ascending=True)

    # Create color mapping
    colors = []
    for celltype in df_16hpf['celltype']:
        if celltype in MUSCLE_CELLTYPES:
            colors.append('red')
        elif celltype in OFF_TARGET_CELLTYPES:
            colors.append('blue')
        else:
            colors.append('gray')

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 12))

    y_pos = np.arange(len(df_16hpf))
    ax.barh(y_pos, df_16hpf['predicted_activity'], color=colors, alpha=0.7)

    ax.set_yticks(y_pos)
    ax.set_yticklabels(df_16hpf['celltype'], fontsize=9)
    ax.set_xlabel('Predicted Activity', fontsize=12, fontweight='bold')
    ax.set_title('Optimized Muscle Promoter: Expression Profile at 16hpf',
                 fontsize=14, fontweight='bold')
    ax.grid(axis='x', alpha=0.3)

    # Add legend
    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor='red', alpha=0.7, label='Muscle tissues'),
        Patch(facecolor='blue', alpha=0.7, label='Off-targets'),
        Patch(facecolor='gray', alpha=0.7, label='Other celltypes')
    ]
    ax.legend(handles=legend_elements, loc='lower right', fontsize=10)

    plt.tight_layout()
    output_file = output_dir / "expression_barplot_16hpf.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"  ✓ Saved: {output_file}")
    plt.close()


def create_timecourse_plot(df, output_dir):
    """Create line plot showing expression across timepoints."""
    print("Creating timecourse plot...")

    # Select celltypes to track
    celltypes_to_plot = MUSCLE_CELLTYPES + OFF_TARGET_CELLTYPES[:3]

    # Define correct chronological order of timepoints
    timepoint_order = ['10hpf', '12hpf', '14hpf', '16hpf', '19hpf', '24hpf',
                       '2dpf', '3dpf', '5dpf', '10dpf']

    # Filter to only timepoints present in data
    timepoints = [tp for tp in timepoint_order if tp in df['timepoint'].unique()]

    # Define unique colors for each celltype
    color_palette = [
        '#e41a1c',  # Red
        '#377eb8',  # Blue
        '#4daf4a',  # Green
        '#984ea3',  # Purple
        '#ff7f00',  # Orange
        '#a65628',  # Brown
        '#f781bf',  # Pink
    ]

    celltype_colors = {celltype: color_palette[i % len(color_palette)]
                       for i, celltype in enumerate(celltypes_to_plot)}

    # Create figure
    fig, ax = plt.subplots(figsize=(14, 8))

    # Create mapping from timepoint to position
    timepoint_to_pos = {tp: i for i, tp in enumerate(timepoint_order)}

    # Plot each celltype
    for celltype in celltypes_to_plot:
        df_ct = df[df['celltype'] == celltype].copy()

        if len(df_ct) == 0:
            continue

        # Map timepoints to positions and sort
        df_ct['timepoint_pos'] = df_ct['timepoint'].map(timepoint_to_pos)
        df_ct = df_ct.dropna(subset=['timepoint_pos'])  # Remove any unmapped timepoints
        df_ct = df_ct.sort_values('timepoint_pos')

        # Determine style based on celltype category
        if celltype in MUSCLE_CELLTYPES:
            linestyle = '-'
            linewidth = 3
            marker = 'o'
            markersize = 8
        else:
            linestyle = '--'
            linewidth = 2.5
            marker = 's'
            markersize = 7

        # Plot using numeric positions instead of timepoint strings
        ax.plot(df_ct['timepoint_pos'], df_ct['predicted_activity'],
                label=celltype, color=celltype_colors[celltype],
                linestyle=linestyle, linewidth=linewidth, marker=marker,
                markersize=markersize, alpha=0.8)

    ax.set_xlabel('Developmental Timepoint', fontsize=12, fontweight='bold')
    ax.set_ylabel('Predicted Activity', fontsize=12, fontweight='bold')
    ax.set_title('Optimized Muscle Promoter: Temporal Expression Profile',
                 fontsize=14, fontweight='bold')
    ax.legend(loc='best', fontsize=10, ncol=2)
    ax.grid(alpha=0.3)

    # Set x-axis to show timepoints in correct order
    ax.set_xticks(range(len(timepoints)))
    ax.set_xticklabels(timepoints, rotation=45, ha='right')
    ax.set_xlim(-0.5, len(timepoints) - 0.5)  # Add margins

    plt.tight_layout()
    output_file = output_dir / "expression_timecourse.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"  ✓ Saved: {output_file}")
    plt.close()


def create_heatmap(df, output_dir):
    """Create heatmap of expression across celltypes and timepoints."""
    print("Creating expression heatmap...")

    # Define correct chronological order of timepoints
    timepoint_order = ['10hpf', '12hpf', '14hpf', '16hpf', '19hpf', '24hpf',
                       '2dpf', '3dpf', '5dpf', '10dpf']

    # Pivot to create matrix
    pivot = df.pivot(index='celltype', columns='timepoint', values='predicted_activity')

    # Reorder columns to correct chronological order
    # Only include timepoints that exist in the data
    columns_ordered = [tp for tp in timepoint_order if tp in pivot.columns]
    pivot = pivot[columns_ordered]

    # Sort by mean activity
    pivot['mean_activity'] = pivot.mean(axis=1)
    pivot = pivot.sort_values('mean_activity', ascending=False)
    pivot = pivot.drop('mean_activity', axis=1)

    # Create figure
    fig, ax = plt.subplots(figsize=(12, 16))

    sns.heatmap(pivot, cmap='YlOrRd', cbar_kws={'label': 'Predicted Activity'},
                linewidths=0.5, linecolor='white', ax=ax)

    ax.set_xlabel('Developmental Timepoint', fontsize=12, fontweight='bold')
    ax.set_ylabel('Celltype', fontsize=12, fontweight='bold')
    ax.set_title('Optimized Muscle Promoter: Full Expression Profile Heatmap',
                 fontsize=14, fontweight='bold')

    plt.tight_layout()
    output_file = output_dir / "expression_heatmap.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"  ✓ Saved: {output_file}")
    plt.close()


if __name__ == "__main__":
    main()
