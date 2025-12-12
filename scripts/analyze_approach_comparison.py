#!/usr/bin/env python3
"""
Systematic analysis and visualization of approach comparison.

Creates comprehensive visualizations comparing simple vs similarity-weighted approaches:
1. Metrics heatmap (25 celltypes × 5 metrics)
2. FCS improvement bar chart (ranked)
3. Similarity diversity vs improvement scatter plot
4. Improvement by lineage box plot
5. Top celltypes summary table

Usage:
    python scripts/analyze_approach_comparison.py
"""

import sys
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List

# Configuration
OUTPUT_BASE = repo_root / "results" / "directed_evo_celltypes_16hpf"
FIGURES_DIR = OUTPUT_BASE / "figures"
SIMILARITY_MATRIX_FILE = repo_root / "data" / "similarities" / "expression_pearson.csv"

# Lineage assignments (approximate)
LINEAGE_MAPPING = {
    # Mesoderm
    "myotome": "Mesoderm",
    "somite": "Mesoderm",
    "adaxial cell": "Mesoderm",
    "paraxial mesoderm": "Mesoderm",
    "lateral mesoderm": "Mesoderm",
    "heart": "Mesoderm",
    "head mesenchyme": "Mesoderm",
    "pronephros": "Mesoderm",
    "hematopoietic system": "Mesoderm",
    "common myeloid progenitor": "Mesoderm",

    # Ectoderm / Neural
    "brain": "Neural/Ectoderm",
    "neural crest": "Neural/Ectoderm",
    "neural tube": "Neural/Ectoderm",
    "spinal cord neural tube": "Neural/Ectoderm",
    "telencephalon": "Neural/Ectoderm",
    "midbrain hindbrain boundary": "Neural/Ectoderm",
    "floor plate": "Neural/Ectoderm",
    "optic vesicle": "Neural/Ectoderm",
    "lens placode": "Neural/Ectoderm",
    "otic placode": "Neural/Ectoderm",
    "trigeminal placode": "Neural/Ectoderm",

    # Ectoderm / Epidermis
    "ectodermal cell": "Ectoderm",
    "periderm": "Ectoderm",
    "hatching gland cell": "Ectoderm",

    # Endoderm / Other
    "notochord": "Other",
}


def load_data():
    """Load metrics and results."""
    metrics_file = OUTPUT_BASE / "all_celltypes_metrics.csv"
    simple_file = OUTPUT_BASE / "all_celltypes_simple_results.csv"
    weighted_file = OUTPUT_BASE / "all_celltypes_weighted_results.csv"

    metrics_df = pd.read_csv(metrics_file)
    simple_df = pd.read_csv(simple_file)
    weighted_df = pd.read_csv(weighted_file)

    # Load similarity matrix
    try:
        sim_matrix = pd.read_csv(SIMILARITY_MATRIX_FILE, index_col=0)
    except:
        sim_matrix = None

    return metrics_df, simple_df, weighted_df, sim_matrix


def plot_metrics_heatmap(metrics_df: pd.DataFrame):
    """Plot 1: Heatmap showing which approach wins for each metric."""
    print("  Generating metrics heatmap...")

    # Select improvement columns
    improvement_cols = [
        'SI_improvement_pct',
        'FCS_improvement_pct',
        'SWSS_improvement_pct',
        'corr_weighted',  # Use weighted correlation
        'dissimilar_ratio'
    ]

    # Create matrix for heatmap (celltypes × metrics)
    heatmap_data = metrics_df[['target_celltype'] + improvement_cols].copy()

    # For dissimilar ratio, invert so < 1.0 is positive
    heatmap_data['dissimilar_ratio'] = (1.0 - heatmap_data['dissimilar_ratio']) * 100

    # Rename columns for display
    heatmap_data.columns = [
        'Celltype',
        'SI Improvement (%)',
        'FCS Improvement (%)',
        'SWSS Improvement (%)',
        'Correlation (r)',
        'Brain Suppression (%)'
    ]

    # Set celltype as index
    heatmap_data = heatmap_data.set_index('Celltype')

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 14))

    # Plot heatmap
    sns.heatmap(
        heatmap_data,
        cmap='RdYlGn',
        center=0,
        cbar_kws={'label': 'Improvement (Weighted vs Simple)'},
        fmt='.1f',
        linewidths=0.5,
        ax=ax,
        vmin=-20,
        vmax=20
    )

    ax.set_title('Specificity Metrics: Similarity-Weighted vs Simple Approach', fontsize=14, fontweight='bold', pad=20)
    ax.set_xlabel('Metric', fontsize=12)
    ax.set_ylabel('Target Celltype', fontsize=12)

    plt.tight_layout()

    output_file = FIGURES_DIR / "metrics_heatmap.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"    ✓ {output_file.name}")


def plot_fcs_improvements_ranked(metrics_df: pd.DataFrame):
    """Plot 2: Bar chart of FCS improvements, sorted."""
    print("  Generating FCS improvements bar chart...")

    # Sort by FCS improvement
    df_sorted = metrics_df.sort_values('FCS_improvement_pct', ascending=False)

    # Create figure
    fig, ax = plt.subplots(figsize=(12, 10))

    # Color bars by improvement (green = positive, red = negative)
    colors = ['#2ECC71' if x > 0 else '#E74C3C' for x in df_sorted['FCS_improvement_pct']]

    ax.barh(
        range(len(df_sorted)),
        df_sorted['FCS_improvement_pct'],
        color=colors,
        alpha=0.8
    )

    # Set labels
    ax.set_yticks(range(len(df_sorted)))
    ax.set_yticklabels(df_sorted['target_celltype'], fontsize=10)
    ax.set_xlabel('FCS Improvement (%)', fontsize=12, fontweight='bold')
    ax.set_title(
        'Fold-Change Selectivity Improvement by Celltype\n(Similarity-Weighted vs Simple)',
        fontsize=14,
        fontweight='bold',
        pad=20
    )

    # Add zero line
    ax.axvline(0, color='black', linewidth=1, linestyle='--', alpha=0.5)

    # Grid
    ax.grid(axis='x', alpha=0.3)

    plt.tight_layout()

    output_file = FIGURES_DIR / "fcs_improvements_ranked.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"    ✓ {output_file.name}")


def compute_similarity_diversity(celltype: str, all_celltypes: List[str], sim_matrix: pd.DataFrame) -> float:
    """Compute similarity diversity (std dev of similarities)."""
    # Celltype name mappings for similarity matrix
    CELLTYPE_NAME_MAPPING = {
        "adaxial cell": "Adaxial_Cells",
        "brain": "Neural_Anterior",
        "somite": "Somites",
        "myotome": "Muscle",
        "paraxial mesoderm": "PSM",
        "lateral mesoderm": "Lateral_Mesoderm",
        "neural crest": "Neural_Crest",
        "notochord": "Notochord",
    }

    if sim_matrix is None:
        return np.nan

    target_mapped = CELLTYPE_NAME_MAPPING.get(celltype)
    if target_mapped is None or target_mapped not in sim_matrix.index:
        return np.nan

    similarities = []
    for ct in all_celltypes:
        if ct == celltype:
            continue
        ct_mapped = CELLTYPE_NAME_MAPPING.get(ct)
        if ct_mapped and ct_mapped in sim_matrix.columns:
            sim = sim_matrix.loc[target_mapped, ct_mapped]
            similarities.append(sim)

    if len(similarities) < 2:
        return np.nan

    return np.std(similarities)


def plot_similarity_diversity_vs_improvement(metrics_df: pd.DataFrame, sim_matrix: pd.DataFrame):
    """Plot 3: Scatter plot of similarity diversity vs FCS improvement."""
    print("  Generating similarity diversity scatter plot...")

    # Compute similarity diversity for each celltype
    all_celltypes = metrics_df['target_celltype'].tolist()
    metrics_df['similarity_diversity'] = metrics_df['target_celltype'].apply(
        lambda ct: compute_similarity_diversity(ct, all_celltypes, sim_matrix)
    )

    # Filter out NaNs
    valid_data = metrics_df.dropna(subset=['similarity_diversity', 'FCS_improvement_pct'])

    if len(valid_data) == 0:
        print("    ⚠ No valid data for similarity diversity plot")
        return

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 8))

    # Scatter plot
    ax.scatter(
        valid_data['similarity_diversity'],
        valid_data['FCS_improvement_pct'],
        s=100,
        alpha=0.6,
        c=valid_data['FCS_improvement_pct'],
        cmap='RdYlGn',
        edgecolors='black',
        linewidth=0.5
    )

    # Add celltype labels for interesting points
    for _, row in valid_data.iterrows():
        if abs(row['FCS_improvement_pct']) > 5:  # Label large improvements
            ax.annotate(
                row['target_celltype'],
                (row['similarity_diversity'], row['FCS_improvement_pct']),
                fontsize=8,
                alpha=0.7,
                xytext=(5, 5),
                textcoords='offset points'
            )

    # Add trend line
    if len(valid_data) >= 3:
        z = np.polyfit(valid_data['similarity_diversity'], valid_data['FCS_improvement_pct'], 1)
        p = np.poly1d(z)
        x_trend = np.linspace(valid_data['similarity_diversity'].min(), valid_data['similarity_diversity'].max(), 100)
        ax.plot(x_trend, p(x_trend), 'r--', alpha=0.5, linewidth=2, label=f'Trend (slope={z[0]:.1f})')

    ax.axhline(0, color='black', linewidth=1, linestyle='--', alpha=0.3)

    ax.set_xlabel('Similarity Diversity (Std Dev)', fontsize=12, fontweight='bold')
    ax.set_ylabel('FCS Improvement (%)', fontsize=12, fontweight='bold')
    ax.set_title(
        'Similarity Diversity vs FCS Improvement\nHypothesis: Higher diversity → More benefit from weighting',
        fontsize=13,
        fontweight='bold',
        pad=20
    )

    ax.legend()
    ax.grid(alpha=0.3)

    plt.tight_layout()

    output_file = FIGURES_DIR / "similarity_diversity_vs_improvement.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"    ✓ {output_file.name}")


def plot_improvement_by_lineage(metrics_df: pd.DataFrame):
    """Plot 4: Box plot of FCS improvement by lineage."""
    print("  Generating improvement by lineage box plot...")

    # Add lineage column
    metrics_df['lineage'] = metrics_df['target_celltype'].map(LINEAGE_MAPPING)

    # Filter valid data
    valid_data = metrics_df.dropna(subset=['FCS_improvement_pct', 'lineage'])

    if len(valid_data) == 0:
        print("    ⚠ No valid data for lineage plot")
        return

    # Create figure
    fig, ax = plt.subplots(figsize=(10, 6))

    # Box plot
    lineages = valid_data['lineage'].unique()
    data_by_lineage = [valid_data[valid_data['lineage'] == lin]['FCS_improvement_pct'].values
                       for lin in lineages]

    bp = ax.boxplot(
        data_by_lineage,
        labels=lineages,
        patch_artist=True,
        showmeans=True,
        meanprops=dict(marker='D', markerfacecolor='red', markersize=8)
    )

    # Color boxes
    colors = ['#3498DB', '#E74C3C', '#2ECC71', '#F39C12']
    for patch, color in zip(bp['boxes'], colors[:len(bp['boxes'])]):
        patch.set_facecolor(color)
        patch.set_alpha(0.6)

    # Add individual points
    for i, lin in enumerate(lineages):
        y = valid_data[valid_data['lineage'] == lin]['FCS_improvement_pct'].values
        x = np.random.normal(i + 1, 0.04, size=len(y))
        ax.scatter(x, y, alpha=0.4, s=30, color='black')

    ax.axhline(0, color='black', linewidth=1, linestyle='--', alpha=0.3)

    ax.set_ylabel('FCS Improvement (%)', fontsize=12, fontweight='bold')
    ax.set_xlabel('Lineage', fontsize=12, fontweight='bold')
    ax.set_title(
        'FCS Improvement by Developmental Lineage',
        fontsize=14,
        fontweight='bold',
        pad=20
    )

    ax.grid(axis='y', alpha=0.3)

    plt.tight_layout()

    output_file = FIGURES_DIR / "improvement_by_lineage.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"    ✓ {output_file.name}")


def create_top_celltypes_table(metrics_df: pd.DataFrame):
    """Create summary table of top celltypes benefiting from similarity weighting."""
    print("  Creating top celltypes summary table...")

    # Sort by FCS improvement
    df_sorted = metrics_df.sort_values('FCS_improvement_pct', ascending=False)

    # Select top 10
    top_10 = df_sorted.head(10)

    # Create formatted table
    output_file = OUTPUT_BASE / "top_celltypes_for_similarity_weighting.txt"

    with open(output_file, 'w') as f:
        f.write("=" * 80 + "\n")
        f.write("TOP 10 CELLTYPES BENEFITING FROM SIMILARITY-WEIGHTED APPROACH\n")
        f.write("=" * 80 + "\n")
        f.write("\n")
        f.write("Ranked by Fold-Change Selectivity (FCS) improvement\n")
        f.write("\n")

        f.write(f"{'Rank':<6}{'Celltype':<35}{'FCS Improvement':<20}{'Winner':<10}\n")
        f.write("-" * 80 + "\n")

        for i, (_, row) in enumerate(top_10.iterrows(), 1):
            celltype = row['target_celltype']
            fcs_improvement = row['FCS_improvement_pct']
            winner = row['winner']

            f.write(f"{i:<6}{celltype:<35}{fcs_improvement:+.2f}%{'':<15}{winner:<10}\n")

        f.write("\n")
        f.write("=" * 80 + "\n")

    print(f"    ✓ {output_file.name}")


def print_summary_statistics(metrics_df: pd.DataFrame):
    """Print overall summary statistics."""
    print()
    print("=" * 80)
    print("SUMMARY STATISTICS")
    print("=" * 80)
    print()

    # Winner counts
    winners = metrics_df['winner'].value_counts()
    print("Approach Winner by Celltype:")
    for winner, count in winners.items():
        print(f"  {winner:10s}: {count:2d} ({100*count/len(metrics_df):.1f}%)")
    print()

    # FCS statistics
    print("FCS Improvement Statistics:")
    valid_fcs = metrics_df['FCS_improvement_pct'].dropna()
    if len(valid_fcs) > 0:
        print(f"  Mean:       {valid_fcs.mean():+.2f}%")
        print(f"  Median:     {valid_fcs.median():+.2f}%")
        print(f"  Std Dev:    {valid_fcs.std():.2f}%")
        print(f"  Min:        {valid_fcs.min():+.2f}% ({metrics_df.loc[valid_fcs.idxmin(), 'target_celltype']})")
        print(f"  Max:        {valid_fcs.max():+.2f}% ({metrics_df.loc[valid_fcs.idxmax(), 'target_celltype']})")
        positive = (valid_fcs > 0).sum()
        print(f"  Positive:   {positive}/{len(valid_fcs)} ({100*positive/len(valid_fcs):.1f}%)")
    print()

    print("=" * 80)
    print()


def main():
    print("=" * 80)
    print("ANALYZE APPROACH COMPARISON")
    print("=" * 80)
    print()

    # Create output directory
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    # Load data
    print("Loading data...")
    try:
        metrics_df, simple_df, weighted_df, sim_matrix = load_data()
        print(f"  ✓ Metrics: {len(metrics_df)} celltypes")
        print()
    except Exception as e:
        print(f"  ✗ Error: {e}")
        sys.exit(1)

    # Generate visualizations
    print("Generating visualizations...")

    plot_metrics_heatmap(metrics_df)
    plot_fcs_improvements_ranked(metrics_df)
    plot_similarity_diversity_vs_improvement(metrics_df, sim_matrix)
    plot_improvement_by_lineage(metrics_df)

    print()

    # Create summary table
    print("Creating summary outputs...")
    create_top_celltypes_table(metrics_df)
    print()

    # Print statistics
    print_summary_statistics(metrics_df)

    print("=" * 80)
    print("ANALYSIS COMPLETE")
    print("=" * 80)
    print()
    print(f"Outputs saved to: {OUTPUT_BASE}")
    print()


if __name__ == "__main__":
    main()
