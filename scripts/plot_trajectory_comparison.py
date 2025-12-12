#!/usr/bin/env python3
"""
Create activity trajectory comparison plots.

Generates line plots showing how predicted activity for each celltype changes
over optimization iterations, comparing:
  - Simple approach (equal off-target penalization)
  - Similarity-weighted approach (dissimilarity-based penalization)

Input:
  - Simple approach: reports/muscle_promoters_decima_zf/celltype_trajectories_per_round.csv
  - Similarity-weighted: reports/muscle_promoters_similarity_weighted/celltype_trajectories_per_round.csv

Output:
  - reports/figures/trajectories_simple_approach.png
  - reports/figures/trajectories_similarity_weighted.png
  - reports/figures/trajectories_comparison_sidebyside.png
"""

import sys
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

print("=" * 70)
print("CREATING ACTIVITY TRAJECTORY COMPARISON PLOTS")
print("=" * 70)
print()

# ============================================================================
# Configuration
# ============================================================================

# File paths
simple_csv = repo_root / "reports" / "muscle_promoters_decima_zf" / "celltype_trajectories_per_round.csv"
similarity_csv = repo_root / "reports" / "muscle_promoters_similarity_weighted" / "celltype_trajectories_per_round.csv"

output_dir = repo_root / "reports" / "figures"
output_dir.mkdir(exist_ok=True, parents=True)

output_simple = output_dir / "trajectories_simple_approach.png"
output_similarity = output_dir / "trajectories_similarity_weighted.png"
output_sidebyside = output_dir / "trajectories_comparison_sidebyside.png"

# Celltypes to plot
CELLTYPES = {
    "myotome": {"color": "#8B0A50", "linewidth": 3, "label": "Target (Myotome)", "linestyle": "-"},
    "adaxial_cell": {"color": "#2ECC71", "linewidth": 2, "label": "Adaxial Cell", "linestyle": "--"},
    "paraxial_mesoderm": {"color": "#E67E22", "linewidth": 2, "label": "Paraxial Mesoderm", "linestyle": "--"},
    "somite": {"color": "#E91E63", "linewidth": 2, "label": "Somite", "linestyle": "--"},
    "brain": {"color": "#3498DB", "linewidth": 2, "label": "Brain", "linestyle": "-"},
    "heart": {"color": "#E74C3C", "linewidth": 2, "label": "Heart", "linestyle": "-"},
    "head_mesenchyme": {"color": "#95A5A6", "linewidth": 1.5, "label": "Head Mesenchyme", "linestyle": "-"},
    "lateral_mesoderm": {"color": "#F39C12", "linewidth": 1.5, "label": "Lateral Mesoderm", "linestyle": "-"},
    "pronephros": {"color": "#7F8C8D", "linewidth": 1.5, "label": "Pronephros", "linestyle": "-"},
}

# Plot styling
plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")

print("Configuration:")
print(f"  Simple approach data: {simple_csv}")
print(f"  Similarity-weighted data: {similarity_csv}")
print(f"  Output directory: {output_dir}")
print()

# ============================================================================
# Load Data
# ============================================================================

print("Loading trajectory data...")

df_simple = pd.read_csv(simple_csv)
print(f"✓ Loaded simple approach: {len(df_simple)} rounds, {len(df_simple.columns)-1} celltypes")

df_similarity = pd.read_csv(similarity_csv)
print(f"✓ Loaded similarity-weighted: {len(df_similarity)} rounds, {len(df_similarity.columns)-1} celltypes")
print()

# ============================================================================
# Helper Function: Plot Trajectories
# ============================================================================

def plot_trajectories(df, title, output_path, celltypes_config):
    """
    Plot activity trajectories for multiple celltypes.

    Args:
        df: DataFrame with columns [round, celltype1, celltype2, ...]
        title: Plot title
        output_path: Path to save figure
        celltypes_config: Dictionary with celltype plotting parameters
    """
    fig, ax = plt.subplots(figsize=(12, 7))

    # Plot each celltype
    for celltype, config in celltypes_config.items():
        if celltype in df.columns:
            ax.plot(
                df['round'],
                df[celltype],
                color=config['color'],
                linewidth=config['linewidth'],
                linestyle=config['linestyle'],
                label=config['label'],
                marker='o' if celltype == 'myotome' else None,
                markersize=4 if celltype == 'myotome' else 0,
                alpha=0.9
            )

    # Styling
    ax.set_xlabel('Optimization Round', fontsize=14, fontweight='bold')
    ax.set_ylabel('Predicted Activity', fontsize=14, fontweight='bold')
    ax.set_title(title, fontsize=16, fontweight='bold', pad=20)

    # Grid
    ax.grid(True, alpha=0.3, linestyle='--', linewidth=0.5)

    # Legend
    ax.legend(
        loc='upper left',
        frameon=True,
        framealpha=0.95,
        fontsize=11,
        ncol=1
    )

    # Axis limits
    ax.set_xlim(0, df['round'].max())
    ax.set_ylim(0, None)

    # Tight layout
    plt.tight_layout()

    # Save
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"✓ Saved: {output_path}")

    plt.close()

# ============================================================================
# Plot 1: Simple Approach
# ============================================================================

print("Creating Plot 1: Simple Approach...")

plot_trajectories(
    df=df_simple,
    title="Activity Trajectories: Simple Approach (Equal Off-Target Penalization)",
    output_path=output_simple,
    celltypes_config=CELLTYPES
)

# ============================================================================
# Plot 2: Similarity-Weighted Approach
# ============================================================================

print("Creating Plot 2: Similarity-Weighted Approach...")

plot_trajectories(
    df=df_similarity,
    title="Activity Trajectories: Similarity-Weighted (Dissimilarity Penalization)",
    output_path=output_similarity,
    celltypes_config=CELLTYPES
)

# ============================================================================
# Plot 3: Side-by-Side Comparison
# ============================================================================

print("Creating Plot 3: Side-by-Side Comparison...")

# Determine shared y-axis limit
y_max_simple = max([df_simple[ct].max() for ct in CELLTYPES.keys() if ct in df_simple.columns])
y_max_similarity = max([df_similarity[ct].max() for ct in CELLTYPES.keys() if ct in df_similarity.columns])
y_max_global = max(y_max_simple, y_max_similarity) * 1.05

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(20, 7))

# Left panel: Simple approach
for celltype, config in CELLTYPES.items():
    if celltype in df_simple.columns:
        ax1.plot(
            df_simple['round'],
            df_simple[celltype],
            color=config['color'],
            linewidth=config['linewidth'],
            linestyle=config['linestyle'],
            label=config['label'],
            marker='o' if celltype == 'myotome' else None,
            markersize=4 if celltype == 'myotome' else 0,
            alpha=0.9
        )

ax1.set_xlabel('Optimization Round', fontsize=14, fontweight='bold')
ax1.set_ylabel('Predicted Activity', fontsize=14, fontweight='bold')
ax1.set_title('Simple Approach: Equal Off-Target Penalization', fontsize=15, fontweight='bold', pad=15)
ax1.grid(True, alpha=0.3, linestyle='--', linewidth=0.5)
ax1.set_xlim(0, df_simple['round'].max())
ax1.set_ylim(0, y_max_global)
ax1.legend(loc='upper left', frameon=True, framealpha=0.95, fontsize=10, ncol=1)

# Right panel: Similarity-weighted approach
for celltype, config in CELLTYPES.items():
    if celltype in df_similarity.columns:
        ax2.plot(
            df_similarity['round'],
            df_similarity[celltype],
            color=config['color'],
            linewidth=config['linewidth'],
            linestyle=config['linestyle'],
            label=config['label'],
            marker='o' if celltype == 'myotome' else None,
            markersize=4 if celltype == 'myotome' else 0,
            alpha=0.9
        )

ax2.set_xlabel('Optimization Round', fontsize=14, fontweight='bold')
ax2.set_ylabel('Predicted Activity', fontsize=14, fontweight='bold')
ax2.set_title('Similarity-Weighted: Dissimilarity Penalization', fontsize=15, fontweight='bold', pad=15)
ax2.grid(True, alpha=0.3, linestyle='--', linewidth=0.5)
ax2.set_xlim(0, df_similarity['round'].max())
ax2.set_ylim(0, y_max_global)
ax2.legend(loc='upper left', frameon=True, framealpha=0.95, fontsize=10, ncol=1)

# Overall title
fig.suptitle('Activity Trajectory Comparison: Muscle Enhancer Design',
             fontsize=18, fontweight='bold', y=1.02)

plt.tight_layout()
plt.savefig(output_sidebyside, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_sidebyside}")
plt.close()

print()

# ============================================================================
# Summary Statistics
# ============================================================================

print("=" * 70)
print("SUMMARY STATISTICS")
print("=" * 70)
print()

def print_summary(df, approach_name):
    """Print summary statistics for an approach."""
    print(f"{approach_name}:")
    print("-" * 70)

    # Target celltype
    target_start = df['myotome'].iloc[0]
    target_final = df['myotome'].iloc[-1]
    target_fold = target_final / target_start if target_start > 0 else np.inf

    print(f"  Target (myotome):")
    print(f"    Round 0:  {target_start:.4f}")
    print(f"    Round {len(df)-1}: {target_final:.4f}")
    print(f"    Fold change: {target_fold:.2f}x")
    print()

    # Similar celltypes (somite, adaxial)
    similar_celltypes = ['somite', 'adaxial_cell']
    print(f"  Similar celltypes (muscle lineage):")
    for ct in similar_celltypes:
        if ct in df.columns:
            start = df[ct].iloc[0]
            final = df[ct].iloc[-1]
            fold = final / start if start > 0 else np.inf
            print(f"    {ct.replace('_', ' '):20s}: {start:.4f} → {final:.4f} ({fold:.2f}x)")
    print()

    # Dissimilar celltypes (brain)
    print(f"  Dissimilar celltypes:")
    dissimilar_celltypes = ['brain', 'heart']
    for ct in dissimilar_celltypes:
        if ct in df.columns:
            start = df[ct].iloc[0]
            final = df[ct].iloc[-1]
            fold = final / start if start > 0 else np.inf
            print(f"    {ct.replace('_', ' '):20s}: {start:.4f} → {final:.4f} ({fold:.2f}x)")
    print()

print_summary(df_simple, "SIMPLE APPROACH (Equal Penalization)")
print()
print_summary(df_similarity, "SIMILARITY-WEIGHTED APPROACH (Dissimilarity Penalization)")

print()
print("=" * 70)
print("KEY INSIGHTS")
print("=" * 70)
print()

# Calculate specificity improvement
simple_target_final = df_simple['myotome'].iloc[-1]
simple_brain_final = df_simple['brain'].iloc[-1] if 'brain' in df_simple.columns else 0
simple_somite_final = df_simple['somite'].iloc[-1] if 'somite' in df_simple.columns else 0

similarity_target_final = df_similarity['myotome'].iloc[-1]
similarity_brain_final = df_similarity['brain'].iloc[-1] if 'brain' in df_similarity.columns else 0
similarity_somite_final = df_similarity['somite'].iloc[-1] if 'somite' in df_similarity.columns else 0

print("Target activity (myotome):")
print(f"  Simple:              {simple_target_final:.4f}")
print(f"  Similarity-weighted: {similarity_target_final:.4f}")
print(f"  Difference:          {similarity_target_final - simple_target_final:+.4f}")
print()

print("Brain activity (dissimilar off-target):")
print(f"  Simple:              {simple_brain_final:.4f}")
print(f"  Similarity-weighted: {similarity_brain_final:.4f}")
print(f"  Difference:          {similarity_brain_final - simple_brain_final:+.4f}")
print(f"  {'✓ REDUCED' if similarity_brain_final < simple_brain_final else '✗ INCREASED'}")
print()

print("Somite activity (similar off-target, muscle lineage):")
print(f"  Simple:              {simple_somite_final:.4f}")
print(f"  Similarity-weighted: {similarity_somite_final:.4f}")
print(f"  Difference:          {similarity_somite_final - simple_somite_final:+.4f}")
print(f"  {'✓ ACCEPTABLE (similar tissue)' if similarity_somite_final >= simple_somite_final else '✗ REDUCED'}")
print()

print("✓ Plot generation complete!")
print(f"✓ Saved {len([output_simple, output_similarity, output_sidebyside])} figures to {output_dir}")
print()
