#!/usr/bin/env python3
"""
Visualize per-round activity trajectories for selected cell types.

Creates Panel D-style plots showing how each cell type's activity evolves
over optimization rounds, with emphasis on the specificity gap.
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from pathlib import Path

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.dpi'] = 300
plt.rcParams['font.size'] = 9

print("=" * 70)
print("VISUALIZING PER-ROUND TRAJECTORIES")
print("=" * 70)
print()

# ============================================================================
# Load data
# ============================================================================

data_dir = Path(__file__).parent
trajectory_df = pd.read_csv(data_dir / "celltype_trajectories_per_round.csv")

print(f"Loaded trajectories: {len(trajectory_df)} rounds")
print(f"Cell types: {list(trajectory_df.columns[1:])}")
print()

# Define color scheme
TARGET_COLOR = '#A23B72'  # Target (myotome) - purple
OTHER_COLOR = '#F18F01'   # Other cell types - orange
GAP_COLOR = '#2E86AB'     # Specificity gap - blue

# Get target trajectory
target_col = 'myotome'
target_trajectory = trajectory_df[target_col].values
rounds = trajectory_df['round'].values

# Non-target cell types
other_celltypes = [col for col in trajectory_df.columns if col not in ['round', target_col]]

# ============================================================================
# Plot 1: Individual trajectory plots (Panel D-style)
# ============================================================================

print("Creating individual trajectory plots (Panel D-style)...")

for celltype in other_celltypes:
    fig, ax = plt.subplots(figsize=(10, 6))

    other_trajectory = trajectory_df[celltype].values

    # Plot both trajectories
    ax.plot(rounds, target_trajectory, 'o-', color=TARGET_COLOR, linewidth=3,
            markersize=5, alpha=0.8, label=f'Target (Myotome)', zorder=3)
    ax.plot(rounds, other_trajectory, 's-', color=OTHER_COLOR, linewidth=3,
            markersize=5, alpha=0.8, label=celltype.title(), zorder=3)

    # Fill specificity gap
    ax.fill_between(rounds, target_trajectory, other_trajectory,
                     alpha=0.3, color=GAP_COLOR, label='Specificity Gap', zorder=2)

    ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
    ax.set_ylabel('Predicted Activity', fontsize=12, fontweight='bold')
    ax.set_title(f'Activity Trajectory: Target vs {celltype.title()}',
                 fontsize=14, fontweight='bold', pad=15)
    ax.legend(loc='upper left', fontsize=11, framealpha=0.95, shadow=True)
    ax.grid(True, alpha=0.3)

    # Add statistics box
    start_gap = target_trajectory[0] - other_trajectory[0]
    final_gap = target_trajectory[-1] - other_trajectory[-1]
    gap_improvement = final_gap / (start_gap + 1e-8) if abs(start_gap) > 1e-8 else float('inf')

    textstr = (f'Specificity Gap:\n'
               f'  Start: {start_gap:+.3f}\n'
               f'  Final: {final_gap:+.3f}\n'
               f'  Improvement: {gap_improvement:.1f}x')
    props = dict(boxstyle='round,pad=0.8', facecolor='wheat', alpha=0.6, edgecolor='black', linewidth=1.5)
    ax.text(0.98, 0.05, textstr, transform=ax.transAxes, fontsize=10,
            verticalalignment='bottom', horizontalalignment='right', bbox=props)

    plt.tight_layout()
    safe_name = celltype.replace(' ', '_').replace('/', '_')
    output_path = data_dir / f"trajectory_target_vs_{safe_name}.png"
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"  ✓ Saved: {output_path.name}")
    plt.close()

print()

# ============================================================================
# Plot 2: Combined multi-panel figure (all trajectories)
# ============================================================================

print("Creating combined multi-panel figure...")

n_celltypes = len(other_celltypes)
n_cols = 3
n_rows = int(np.ceil(n_celltypes / n_cols))

fig, axes = plt.subplots(n_rows, n_cols, figsize=(15, 4 * n_rows))
axes = axes.flatten() if n_celltypes > 1 else [axes]

for idx, celltype in enumerate(other_celltypes):
    ax = axes[idx]
    other_trajectory = trajectory_df[celltype].values

    # Plot
    ax.plot(rounds, target_trajectory, 'o-', color=TARGET_COLOR, linewidth=2,
            markersize=3, alpha=0.8, label='Target', zorder=3)
    ax.plot(rounds, other_trajectory, 's-', color=OTHER_COLOR, linewidth=2,
            markersize=3, alpha=0.8, label=celltype.title(), zorder=3)
    ax.fill_between(rounds, target_trajectory, other_trajectory,
                     alpha=0.3, color=GAP_COLOR, zorder=2)

    ax.set_xlabel('Round', fontsize=10)
    ax.set_ylabel('Activity', fontsize=10)
    ax.set_title(f'Target vs {celltype.title()}', fontsize=11, fontweight='bold')
    ax.legend(loc='upper left', fontsize=8, framealpha=0.9)
    ax.grid(True, alpha=0.3)

    # Add gap value
    final_gap = target_trajectory[-1] - other_trajectory[-1]
    ax.text(0.98, 0.05, f'Gap: {final_gap:.2f}', transform=ax.transAxes,
            fontsize=8, verticalalignment='bottom', horizontalalignment='right',
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

# Hide unused subplots
for idx in range(n_celltypes, len(axes)):
    axes[idx].axis('off')

fig.suptitle('Per-Cell-Type Activity Trajectories: Target vs Selected Cell Types',
             fontsize=16, fontweight='bold', y=0.995)

plt.tight_layout()
output_path = data_dir / "combined_trajectories_panel.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path.name}")
plt.close()

print()

# ============================================================================
# Plot 3: All cell types on one plot (for comparison)
# ============================================================================

print("Creating comparison plot with all cell types...")

fig, ax = plt.subplots(figsize=(12, 7))

# Plot target with emphasis
ax.plot(rounds, target_trajectory, 'o-', color=TARGET_COLOR, linewidth=4,
        markersize=6, alpha=0.9, label='Target (Myotome)', zorder=10)

# Plot other cell types
colors = plt.cm.Set2(np.linspace(0, 1, len(other_celltypes)))
for idx, celltype in enumerate(other_celltypes):
    other_trajectory = trajectory_df[celltype].values
    ax.plot(rounds, other_trajectory, 's--', color=colors[idx], linewidth=2,
            markersize=4, alpha=0.7, label=celltype.title(), zorder=5)

ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax.set_ylabel('Predicted Activity', fontsize=12, fontweight='bold')
ax.set_title('Activity Trajectories: All Selected Cell Types', fontsize=14,
             fontweight='bold', pad=15)
ax.legend(loc='upper left', fontsize=10, framealpha=0.95, shadow=True, ncol=2)
ax.grid(True, alpha=0.3)

plt.tight_layout()
output_path = data_dir / "all_trajectories_comparison.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path.name}")
plt.close()

print()

# ============================================================================
# Plot 4: Specificity gap evolution (all cell types)
# ============================================================================

print("Creating specificity gap evolution plot...")

fig, ax = plt.subplots(figsize=(12, 7))

# Calculate gaps for each cell type
for idx, celltype in enumerate(other_celltypes):
    other_trajectory = trajectory_df[celltype].values
    gap = target_trajectory - other_trajectory

    # Color by category
    if celltype in ['adaxial cell', 'paraxial mesoderm', 'somite']:
        color = '#FF6B6B'  # Red for high activity
        linestyle = '-'
        linewidth = 2.5
        alpha = 0.8
        label = f'{celltype.title()} (High activity)'
    else:
        color = '#4ECDC4'  # Teal for low activity
        linestyle = '--'
        linewidth = 2
        alpha = 0.7
        label = f'{celltype.title()} (Low activity)'

    ax.plot(rounds, gap, linestyle=linestyle, color=color, linewidth=linewidth,
            alpha=alpha, label=label, marker='o', markersize=3)

ax.axhline(y=0, color='gray', linestyle='-', linewidth=1, alpha=0.5)
ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax.set_ylabel('Specificity Gap (Target - Other)', fontsize=12, fontweight='bold')
ax.set_title('Evolution of Specificity Gaps Across Optimization', fontsize=14,
             fontweight='bold', pad=15)
ax.legend(loc='upper left', fontsize=9, framealpha=0.95, shadow=True)
ax.grid(True, alpha=0.3)

plt.tight_layout()
output_path = data_dir / "specificity_gaps_evolution.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path.name}")
plt.close()

print()

# ============================================================================
# Summary
# ============================================================================

print("=" * 70)
print("VISUALIZATION COMPLETE")
print("=" * 70)
print()
print("Generated files:")
print("  Individual trajectory plots (Panel D-style):")
for celltype in other_celltypes:
    safe_name = celltype.replace(' ', '_').replace('/', '_')
    print(f"    - trajectory_target_vs_{safe_name}.png")
print()
print("  Combined figures:")
print("    - combined_trajectories_panel.png")
print("    - all_trajectories_comparison.png")
print("    - specificity_gaps_evolution.png")
print()
