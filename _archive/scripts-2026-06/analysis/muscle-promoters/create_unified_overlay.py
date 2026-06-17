#!/usr/bin/env python3
"""
Create unified overlay plot showing target vs all selected cell types.

Combines all 6 comparisons into one plot with color-coded groups:
- High activity (top 3): Red/orange shades
- Low activity (bottom 3): Blue/teal shades
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from pathlib import Path

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.dpi'] = 300
plt.rcParams['font.size'] = 10

print("Creating unified trajectory overlay plot...")
print()

# ============================================================================
# Load data
# ============================================================================

data_dir = Path(__file__).parent
trajectory_df = pd.read_csv(data_dir / "celltype_trajectories_per_round.csv")

rounds = trajectory_df['round'].values
target_trajectory = trajectory_df['myotome'].values

# Define cell type groups
high_activity = ['adaxial cell', 'paraxial mesoderm', 'somite']
low_activity = ['head mesenchyme', 'lateral mesoderm', 'pronephros']

# Color schemes
high_colors = ['#E74C3C', '#E67E22', '#F39C12']  # Reds/oranges
low_colors = ['#3498DB', '#2ECC71', '#1ABC9C']   # Blues/teals
target_color = '#8E44AD'  # Purple for target

# ============================================================================
# Create unified overlay plot
# ============================================================================

fig, ax = plt.subplots(figsize=(14, 8))

# Plot low activity cell types (bottom layer)
for idx, celltype in enumerate(low_activity):
    other_trajectory = trajectory_df[celltype].values
    color = low_colors[idx]

    # Fill gap
    ax.fill_between(rounds, target_trajectory, other_trajectory,
                     alpha=0.15, color=color, zorder=2)

    # Line
    ax.plot(rounds, other_trajectory, 's--', color=color, linewidth=2,
            markersize=4, alpha=0.8, label=celltype.title(), zorder=3)

# Plot high activity cell types (middle layer)
for idx, celltype in enumerate(high_activity):
    other_trajectory = trajectory_df[celltype].values
    color = high_colors[idx]

    # Fill gap
    ax.fill_between(rounds, target_trajectory, other_trajectory,
                     alpha=0.15, color=color, zorder=4)

    # Line
    ax.plot(rounds, other_trajectory, 'o-', color=color, linewidth=2.5,
            markersize=4, alpha=0.8, label=celltype.title(), zorder=5)

# Plot target (top layer, most prominent)
ax.plot(rounds, target_trajectory, 'D-', color=target_color, linewidth=4,
        markersize=6, alpha=0.95, label='Target (Myotome)', zorder=10,
        markeredgewidth=1.5, markeredgecolor='black')

ax.set_xlabel('Optimization Round', fontsize=13, fontweight='bold')
ax.set_ylabel('Predicted Activity', fontsize=13, fontweight='bold')
ax.set_title('Activity Trajectories: Target vs Selected Cell Types\n' +
             'High Activity (solid) vs Low Activity (dashed)',
             fontsize=15, fontweight='bold', pad=20)

# Create custom legend with grouping
from matplotlib.patches import Patch
from matplotlib.lines import Line2D

legend_elements = [
    Line2D([0], [0], marker='D', color=target_color, linewidth=4, markersize=8,
           markeredgewidth=1.5, markeredgecolor='black', label='Target (Myotome)'),
    Patch(facecolor='white', edgecolor='black', label=''),  # Spacer
    Patch(facecolor='#E74C3C', alpha=0.3, label='High Activity Group:'),
    Line2D([0], [0], marker='o', color=high_colors[0], linewidth=2.5, markersize=6,
           label='  Adaxial Cell'),
    Line2D([0], [0], marker='o', color=high_colors[1], linewidth=2.5, markersize=6,
           label='  Paraxial Mesoderm'),
    Line2D([0], [0], marker='o', color=high_colors[2], linewidth=2.5, markersize=6,
           label='  Somite'),
    Patch(facecolor='white', edgecolor='black', label=''),  # Spacer
    Patch(facecolor='#3498DB', alpha=0.3, label='Low Activity Group:'),
    Line2D([0], [0], marker='s', color=low_colors[0], linewidth=2, markersize=6,
           linestyle='--', label='  Head Mesenchyme'),
    Line2D([0], [0], marker='s', color=low_colors[1], linewidth=2, markersize=6,
           linestyle='--', label='  Lateral Mesoderm'),
    Line2D([0], [0], marker='s', color=low_colors[2], linewidth=2, markersize=6,
           linestyle='--', label='  Pronephros'),
]

ax.legend(handles=legend_elements, loc='upper left', fontsize=10, framealpha=0.95,
          shadow=True, ncol=1, columnspacing=0.5)

ax.grid(True, alpha=0.3)

# Add statistics box
final_target = target_trajectory[-1]
high_avg = np.mean([trajectory_df[ct].iloc[-1] for ct in high_activity])
low_avg = np.mean([trajectory_df[ct].iloc[-1] for ct in low_activity])

textstr = (f'Final Activities:\n'
           f'  Target: {final_target:.2f}\n'
           f'  High group avg: {high_avg:.2f}\n'
           f'  Low group avg: {low_avg:.2f}\n'
           f'  Gap (high): {final_target - high_avg:.2f}\n'
           f'  Gap (low): {final_target - low_avg:.2f}')

props = dict(boxstyle='round,pad=0.8', facecolor='wheat', alpha=0.7,
             edgecolor='black', linewidth=1.5)
ax.text(0.98, 0.05, textstr, transform=ax.transAxes, fontsize=9,
        verticalalignment='bottom', horizontalalignment='right', bbox=props,
        family='monospace')

plt.tight_layout()
output_path = data_dir / "trajectory_overlay_comparison.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path}")
print()

print("=" * 70)
print("UNIFIED OVERLAY PLOT CREATED")
print("=" * 70)
print()
print("Summary:")
print(f"  Target (myotome): {final_target:.2f}")
print(f"  High activity group average: {high_avg:.2f} (gap: {final_target - high_avg:.2f})")
print(f"  Low activity group average: {low_avg:.2f} (gap: {final_target - low_avg:.2f})")
print()
print("Interpretation:")
print("  - Solid lines (high activity) = Muscle-related cell types")
print("  - Dashed lines (low activity) = Non-muscle cell types")
print("  - Target shows excellent specificity against low activity group")
print("  - Modest gap with muscle-related cells (biologically expected)")
print()
