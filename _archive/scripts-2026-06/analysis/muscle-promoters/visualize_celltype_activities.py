#!/usr/bin/env python3
"""
Visualize per-cell-type activities and leakiness assessment.

Creates comprehensive plots showing:
1. Enhanced specificity gap visualization (emphasized)
2. Per-cell-type activity comparisons
3. Leakiness assessment
4. Muscle-related vs other cell types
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
print("VISUALIZING PER-CELL-TYPE ACTIVITIES")
print("=" * 70)
print()

# ============================================================================
# Load data
# ============================================================================

data_dir = Path(__file__).parent

# Load optimization history (for specificity over rounds)
opt_history = pd.read_csv(data_dir / "zebrafish_muscle_enhancer_opt_history.csv")

# Load per-cell-type activities (16hpf only for cleaner viz)
celltype_data = pd.read_csv(data_dir / "celltype_activities_16hpf.csv")

print(f"Loaded optimization history: {len(opt_history)} rounds")
print(f"Loaded cell type data: {len(celltype_data)} cell types at 16hpf")
print()

# ============================================================================
# Plot 1: ENHANCED Specificity Gap Visualization (Main Result)
# ============================================================================

print("Creating Plot 1: Enhanced specificity gap visualization...")

fig = plt.figure(figsize=(14, 10))
gs = fig.add_gridspec(3, 2, hspace=0.35, wspace=0.3)

# Panel A: LARGE specificity gap plot (emphasized)
ax_main = fig.add_subplot(gs[0:2, :])  # Takes 2/3 of the figure
ax_main.plot(opt_history['round'], opt_history['target_mean'], 'o-',
             color='#A23B72', linewidth=3, markersize=5, alpha=0.8,
             label='Target (Myotome)', zorder=3)
ax_main.plot(opt_history['round'], opt_history['background_mean'], 's-',
             color='#F18F01', linewidth=3, markersize=5, alpha=0.8,
             label='Background (Other celltypes)', zorder=3)
ax_main.fill_between(opt_history['round'], opt_history['target_mean'],
                      opt_history['background_mean'], alpha=0.3, color='#2E86AB',
                      label='Specificity Gap', zorder=2)

ax_main.set_xlabel('Optimization Round', fontsize=14, fontweight='bold')
ax_main.set_ylabel('Predicted Activity', fontsize=14, fontweight='bold')
ax_main.set_title('Enhanced Muscle Specificity Through Optimization', fontsize=16,
                   fontweight='bold', pad=15)
ax_main.legend(loc='upper left', fontsize=12, framealpha=0.95, shadow=True)
ax_main.grid(True, alpha=0.3)

# Add improvement annotations
start_spec = opt_history.iloc[0]['specificity']
final_spec = opt_history.iloc[-1]['specificity']
improvement = final_spec / start_spec

textstr = (f'Specificity Improvement: {improvement:.0f}x\n'
           f'Start: {start_spec:.3f} → Final: {final_spec:.3f}')
props = dict(boxstyle='round,pad=0.8', facecolor='#90EE90', alpha=0.7, edgecolor='black', linewidth=2)
ax_main.text(0.98, 0.05, textstr, transform=ax_main.transAxes, fontsize=11,
             verticalalignment='bottom', horizontalalignment='right', bbox=props,
             fontweight='bold')

# Panel B: Specificity score over rounds
ax_spec = fig.add_subplot(gs[2, 0])
ax_spec.plot(opt_history['round'], opt_history['specificity'], 'o-',
             color='#2E86AB', linewidth=2, markersize=4, alpha=0.8)
ax_spec.set_xlabel('Round', fontsize=11)
ax_spec.set_ylabel('Specificity (Target - Background)', fontsize=11)
ax_spec.set_title('Specificity Score', fontsize=12, fontweight='bold', loc='left')
ax_spec.grid(True, alpha=0.3)

# Panel C: Fold changes
ax_fc = fig.add_subplot(gs[2, 1])
target_fc = opt_history.iloc[-1]['target_mean'] / opt_history.iloc[0]['target_mean']
bg_fc = opt_history.iloc[-1]['background_mean'] / opt_history.iloc[0]['background_mean']
bars = ax_fc.bar(['Target\n(Myotome)', 'Background\n(Others)'], [target_fc, bg_fc],
                 color=['#A23B72', '#F18F01'], alpha=0.7, edgecolor='black', linewidth=1.5)
ax_fc.set_ylabel('Fold Change in Activity', fontsize=11)
ax_fc.set_title('Activity Increase', fontsize=12, fontweight='bold', loc='left')
ax_fc.axhline(y=1, color='gray', linestyle='--', linewidth=1, alpha=0.5)
ax_fc.grid(True, alpha=0.3, axis='y')

# Add value labels on bars
for bar, val in zip(bars, [target_fc, bg_fc]):
    height = bar.get_height()
    ax_fc.text(bar.get_x() + bar.get_width()/2., height,
               f'{val:.1f}x', ha='center', va='bottom', fontsize=10, fontweight='bold')

fig.suptitle('Muscle Enhancer Optimization: Specificity Analysis', fontsize=18,
             fontweight='bold', y=0.995)

output_path = data_dir / "enhanced_specificity_visualization.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path}")
plt.close()

# ============================================================================
# Plot 2: Per-cell-type activity profiles
# ============================================================================

print("Creating Plot 2: Per-cell-type activity profiles...")

# Aggregate by cell type (average across tasks for each cell type)
celltype_summary = celltype_data.groupby('zebrafish_anatomy_ontology_class_fine').agg({
    'start_activity': 'mean',
    'final_activity': 'mean',
    'activity_change': 'mean',
    'fold_change': 'mean',
    'is_target': 'first'
}).reset_index()

# Sort by final activity
celltype_summary = celltype_summary.sort_values('final_activity', ascending=True)

# Take top 30 for visualization
n_show = min(30, len(celltype_summary))
top_celltypes = celltype_summary.tail(n_show)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 10))

# Left panel: Final activity by cell type
colors = ['#A23B72' if is_target else '#708090' for is_target in top_celltypes['is_target']]
bars1 = ax1.barh(range(n_show), top_celltypes['final_activity'], color=colors,
                 alpha=0.7, edgecolor='black', linewidth=0.5)
ax1.set_yticks(range(n_show))
ax1.set_yticklabels(top_celltypes['zebrafish_anatomy_ontology_class_fine'], fontsize=8)
ax1.set_xlabel('Final Activity (Optimized Enhancer)', fontsize=12, fontweight='bold')
ax1.set_title(f'Top {n_show} Cell Types by Final Activity at 16hpf', fontsize=13, fontweight='bold')
ax1.grid(True, alpha=0.3, axis='x')

# Add legend
from matplotlib.patches import Patch
legend_elements = [
    Patch(facecolor='#A23B72', alpha=0.7, label='Target (Myotome)'),
    Patch(facecolor='#708090', alpha=0.7, label='Non-target')
]
ax1.legend(handles=legend_elements, loc='lower right', fontsize=10)

# Right panel: Fold change by cell type
# Re-sort by fold change for this panel
celltype_sorted_fc = celltype_summary.sort_values('fold_change', ascending=True).tail(n_show)
colors2 = ['#A23B72' if is_target else '#708090' for is_target in celltype_sorted_fc['is_target']]
bars2 = ax2.barh(range(n_show), celltype_sorted_fc['fold_change'], color=colors2,
                 alpha=0.7, edgecolor='black', linewidth=0.5)
ax2.set_yticks(range(n_show))
ax2.set_yticklabels(celltype_sorted_fc['zebrafish_anatomy_ontology_class_fine'], fontsize=8)
ax2.set_xlabel('Fold Change (Final / Start)', fontsize=12, fontweight='bold')
ax2.set_title(f'Top {n_show} Cell Types by Fold Change', fontsize=13, fontweight='bold')
ax2.axvline(x=1, color='gray', linestyle='--', linewidth=1, alpha=0.5)
ax2.grid(True, alpha=0.3, axis='x')
ax2.legend(handles=legend_elements, loc='lower right', fontsize=10)

plt.tight_layout()
output_path = data_dir / "celltype_activity_profiles.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path}")
plt.close()

# ============================================================================
# Plot 3: Leakiness Assessment
# ============================================================================

print("Creating Plot 3: Leakiness assessment...")

# Get non-target cell types only
non_target = celltype_summary[~celltype_summary['is_target']].copy()
non_target = non_target.sort_values('final_activity', ascending=False)

# Top 20 leaky cell types
n_leaky = min(20, len(non_target))
top_leaky = non_target.head(n_leaky)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 8))

# Left panel: Absolute leakiness (final activity in off-target)
bars = ax1.barh(range(n_leaky), top_leaky['final_activity'], color='#F18F01',
                alpha=0.7, edgecolor='black', linewidth=0.8)
ax1.set_yticks(range(n_leaky))
ax1.set_yticklabels(top_leaky['zebrafish_anatomy_ontology_class_fine'], fontsize=9)
ax1.set_xlabel('Activity Level', fontsize=12, fontweight='bold')
ax1.set_title(f'Top {n_leaky} "Leaky" Cell Types (Off-Target Expression)', fontsize=13, fontweight='bold')
ax1.grid(True, alpha=0.3, axis='x')

# Add target activity reference line
target_activity = celltype_summary[celltype_summary['is_target']]['final_activity'].values[0]
ax1.axvline(x=target_activity, color='#A23B72', linestyle='--', linewidth=2,
            alpha=0.7, label=f'Target (Myotome): {target_activity:.2f}')
ax1.legend(fontsize=10)

# Right panel: Leakiness ratio (relative to target)
leakiness_ratio = (top_leaky['final_activity'] / target_activity) * 100
colors_grad = plt.cm.YlOrRd(leakiness_ratio / 100)
bars2 = ax2.barh(range(n_leaky), leakiness_ratio, color=colors_grad,
                 alpha=0.8, edgecolor='black', linewidth=0.8)
ax2.set_yticks(range(n_leaky))
ax2.set_yticklabels(top_leaky['zebrafish_anatomy_ontology_class_fine'], fontsize=9)
ax2.set_xlabel('Expression Relative to Target (%)', fontsize=12, fontweight='bold')
ax2.set_title('Leakiness Relative to Target', fontsize=13, fontweight='bold')
ax2.grid(True, alpha=0.3, axis='x')
ax2.axvline(x=100, color='#A23B72', linestyle='--', linewidth=2, alpha=0.7,
            label='100% (Target level)')
ax2.legend(fontsize=10)

plt.tight_layout()
output_path = data_dir / "leakiness_assessment.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path}")
plt.close()

# ============================================================================
# Plot 4: Start vs Final comparison for top cell types
# ============================================================================

print("Creating Plot 4: Start vs final comparison...")

# Top 15 by final activity
n_compare = min(15, len(celltype_summary))
top_compare = celltype_summary.nlargest(n_compare, 'final_activity')

fig, ax = plt.subplots(figsize=(12, 8))

y_pos = np.arange(n_compare)
width = 0.35

bars1 = ax.barh(y_pos - width/2, top_compare['start_activity'], width,
                label='Start (Baseline)', color='#B0B0B0', alpha=0.7,
                edgecolor='black', linewidth=0.5)
bars2 = ax.barh(y_pos + width/2, top_compare['final_activity'], width,
                label='Final (Optimized)', color='#4CAF50', alpha=0.7,
                edgecolor='black', linewidth=0.5)

# Highlight target
target_idx = top_compare[top_compare['is_target']].index
if len(target_idx) > 0:
    target_pos = list(top_compare.index).index(target_idx[0])
    ax.barh(target_pos - width/2, top_compare.iloc[target_pos]['start_activity'], width,
            color='#FFA07A', alpha=0.8, edgecolor='red', linewidth=2)
    ax.barh(target_pos + width/2, top_compare.iloc[target_pos]['final_activity'], width,
            color='#A23B72', alpha=0.8, edgecolor='red', linewidth=2)

ax.set_yticks(y_pos)
ax.set_yticklabels(top_compare['zebrafish_anatomy_ontology_class_fine'], fontsize=10)
ax.set_xlabel('Activity', fontsize=12, fontweight='bold')
ax.set_title(f'Start vs Final Activity: Top {n_compare} Cell Types', fontsize=14, fontweight='bold')
ax.legend(fontsize=11, loc='lower right')
ax.grid(True, alpha=0.3, axis='x')

# Add note about target
ax.text(0.02, 0.98, 'Red outline = Target cell type', transform=ax.transAxes,
        fontsize=9, verticalalignment='top', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

plt.tight_layout()
output_path = data_dir / "start_vs_final_comparison.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path}")
plt.close()

# ============================================================================
# Plot 5: Summary heatmap (start and final activities)
# ============================================================================

print("Creating Plot 5: Activity heatmap...")

# Top 25 cell types by final activity
n_heat = min(25, len(celltype_summary))
top_heat = celltype_summary.nlargest(n_heat, 'final_activity')

# Create matrix for heatmap
heatmap_data = top_heat[['start_activity', 'final_activity']].T
heatmap_data.columns = top_heat['zebrafish_anatomy_ontology_class_fine']

fig, ax = plt.subplots(figsize=(14, 4))

# Create heatmap
sns.heatmap(heatmap_data, annot=True, fmt='.3f', cmap='YlOrRd', cbar_kws={'label': 'Activity'},
            linewidths=0.5, linecolor='gray', ax=ax)

ax.set_yticklabels(['Baseline (Start)', 'Optimized (Final)'], rotation=0, fontsize=11)
ax.set_xlabel('Cell Type', fontsize=12, fontweight='bold')
ax.set_title(f'Activity Heatmap: Top {n_heat} Cell Types at 16hpf', fontsize=14, fontweight='bold')

# Highlight target column(s) with red box
target_cols = [i for i, ct in enumerate(heatmap_data.columns) if ct in top_heat[top_heat['is_target']]['zebrafish_anatomy_ontology_class_fine'].values]
for col_idx in target_cols:
    ax.add_patch(plt.Rectangle((col_idx, 0), 1, 2, fill=False, edgecolor='red', linewidth=3))

plt.tight_layout()
output_path = data_dir / "activity_heatmap.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path}")
plt.close()

# ============================================================================
# Summary
# ============================================================================

print()
print("=" * 70)
print("VISUALIZATION COMPLETE")
print("=" * 70)
print()
print("Generated files:")
print("  1. enhanced_specificity_visualization.png  - Main result with emphasized specificity gap")
print("  2. celltype_activity_profiles.png          - Per-cell-type activity and fold changes")
print("  3. leakiness_assessment.png                - Off-target expression analysis")
print("  4. start_vs_final_comparison.png           - Before/after comparison")
print("  5. activity_heatmap.png                    - Heatmap of activities")
print()
