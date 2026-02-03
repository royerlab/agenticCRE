#!/usr/bin/env python3
"""
Compare Simple vs Similarity-Weighted Eye Enhancer Designs

This script creates comprehensive comparisons between:
- V1: Simple loss function (target - mean background)
- V2: Similarity-weighted loss (penalizes dissimilar tissues more)

Outputs:
- Side-by-side heatmaps across all cell types/timepoints
- Amplitude and contrast metrics
- Scatter plots comparing predictions
- Summary statistics
"""

import sys
from pathlib import Path

# Add src to path
repo_root = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE")
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import seaborn as sns
from scipy import stats
import json

print("=" * 70)
print("SIMPLE vs SIMILARITY-WEIGHTED EYE ENHANCER COMPARISON")
print("=" * 70)
print()

# Configuration
CHECKPOINT_DIR = "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
V1_DIR = repo_root / "results" / "eye_enhancer_24hpf"
V2_DIR = repo_root / "results" / "eye_enhancer_24hpf_agentV2"
OUTPUT_DIR = V2_DIR / "comparison"
OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

# EBFP cargo sequence
EBFP_seq = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

# ============================================================================
# Load sequences and results
# ============================================================================

print("Loading designed sequences...")

# V1 sequence
with open(V1_DIR / "designed_sequence.txt", "r") as f:
    v1_sequence = f.read().strip()
with open(V1_DIR / "design_result.json", "r") as f:
    v1_results = json.load(f)

# V2 sequence
with open(V2_DIR / "optimized_sequence.txt", "r") as f:
    v2_sequence = f.read().strip()
with open(V2_DIR / "design_result.json", "r") as f:
    v2_results = json.load(f)

print(f"V1 (Simple):     {v1_sequence[:40]}... ({len(v1_sequence)} bp)")
print(f"V2 (Weighted):   {v2_sequence[:40]}... ({len(v2_sequence)} bp)")
print()

# ============================================================================
# Initialize model and predict
# ============================================================================

print("Initializing Decima model...")
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
tools = ZebrafishDecimaTools(checkpoint_dir=CHECKPOINT_DIR)

print("\nPredicting activity for V1 (simple) sequence...")
v1_predictions = tools.predict_activity(
    element_sequence=v1_sequence,
    cargo_seq=EBFP_seq,
    return_numpy=True
)

print("Predicting activity for V2 (weighted) sequence...")
v2_predictions = tools.predict_activity(
    element_sequence=v2_sequence,
    cargo_seq=EBFP_seq,
    return_numpy=True
)

print(f"\nV1 predictions: shape={v1_predictions.shape}, mean={v1_predictions.mean():.4f}")
print(f"V2 predictions: shape={v2_predictions.shape}, mean={v2_predictions.mean():.4f}")

# ============================================================================
# Create DataFrames with task metadata
# ============================================================================

task_df = tools.task_df.copy()
task_df['v1_prediction'] = v1_predictions
task_df['v2_prediction'] = v2_predictions
task_df['celltype'] = task_df['zebrafish_anatomy_ontology_class_fine']

# Define timepoint order
timepoint_order = ['10hpf', '12hpf', '14hpf', '16hpf', '19hpf', '24hpf', '2dpf', '3dpf', '5dpf', '10dpf']

# Create pivot tables
pivot_v1 = task_df.pivot_table(
    values='v1_prediction', index='celltype', columns='timepoint', aggfunc='mean'
)
pivot_v2 = task_df.pivot_table(
    values='v2_prediction', index='celltype', columns='timepoint', aggfunc='mean'
)

# Reorder columns
pivot_v1 = pivot_v1[[col for col in timepoint_order if col in pivot_v1.columns]]
pivot_v2 = pivot_v2[[col for col in timepoint_order if col in pivot_v2.columns]]

# Save pivot tables
pivot_v1.to_csv(OUTPUT_DIR / "v1_predictions_pivot.csv")
pivot_v2.to_csv(OUTPUT_DIR / "v2_predictions_pivot.csv")

print(f"\nPivot tables: {pivot_v1.shape[0]} cell types x {pivot_v1.shape[1]} timepoints")

# ============================================================================
# Load similarity weights
# ============================================================================

try:
    with open(V2_DIR / "similarity_weights_analysis.json") as f:
        weights_info = json.load(f)
    print(f"\nSimilarity weights loaded")
except:
    weights_info = None

# ============================================================================
# Calculate comprehensive metrics
# ============================================================================

print("\n" + "=" * 70)
print("AMPLITUDE AND CONTRAST METRICS")
print("=" * 70)

# Eye-related cell types
eye_keywords = ['optic', 'eye', 'lens', 'retina']
eye_celltypes = [ct for ct in pivot_v1.index if any(kw in ct.lower() for kw in eye_keywords)]

metrics = {}

for version, pivot, results in [('V1 (Simple)', pivot_v1, v1_results), ('V2 (Weighted)', pivot_v2, v2_results)]:
    print(f"\n{version}:")

    # Global metrics
    global_mean = pivot.values.mean()
    global_std = pivot.values.std()
    global_max = pivot.values.max()
    global_min = pivot.values.min()

    # 24hpf metrics (target timepoint)
    if '24hpf' in pivot.columns:
        activity_24hpf = pivot['24hpf'].dropna()
        target_24hpf = activity_24hpf.get('optic cup', np.nan)
        background_24hpf = activity_24hpf.drop('optic cup', errors='ignore').mean()
        specificity_24hpf = target_24hpf - background_24hpf if not np.isnan(target_24hpf) else np.nan

        # Contrast ratio (target / background)
        contrast_ratio = target_24hpf / background_24hpf if background_24hpf > 0 else np.nan

        # Dynamic range at 24hpf
        dynamic_range_24hpf = activity_24hpf.max() - activity_24hpf.min()

    # Eye vs non-eye comparison
    eye_activity = pivot.loc[pivot.index.isin(eye_celltypes)].mean().mean()
    non_eye_activity = pivot.loc[~pivot.index.isin(eye_celltypes)].mean().mean()
    eye_specificity = eye_activity - non_eye_activity

    # Store metrics (convert to Python float to ensure JSON serialization)
    key = 'v1' if 'Simple' in version else 'v2'
    metrics[key] = {
        'global_mean': float(global_mean),
        'global_std': float(global_std),
        'global_max': float(global_max),
        'global_min': float(global_min),
        'target_24hpf': float(target_24hpf),
        'background_24hpf': float(background_24hpf),
        'specificity_24hpf': float(specificity_24hpf),
        'contrast_ratio': float(contrast_ratio),
        'dynamic_range_24hpf': float(dynamic_range_24hpf),
        'eye_activity': float(eye_activity),
        'non_eye_activity': float(non_eye_activity),
        'eye_specificity': float(eye_specificity)
    }

    print(f"  Global: mean={global_mean:.4f}, std={global_std:.4f}, range=[{global_min:.4f}, {global_max:.4f}]")
    print(f"  Target (optic cup @ 24hpf): {target_24hpf:.4f}")
    print(f"  Background (@ 24hpf): {background_24hpf:.4f}")
    print(f"  Specificity (target - bg): {specificity_24hpf:.4f}")
    print(f"  Contrast ratio (target/bg): {contrast_ratio:.2f}x")
    print(f"  Dynamic range (@ 24hpf): {dynamic_range_24hpf:.4f}")
    print(f"  Eye vs non-eye: {eye_activity:.4f} vs {non_eye_activity:.4f} (diff: {eye_specificity:.4f})")

# Save metrics
metrics_file = OUTPUT_DIR / "comparison_metrics.json"
with open(metrics_file, 'w') as f:
    json.dump(metrics, f, indent=2)
print(f"\nMetrics saved to: {metrics_file}")

# ============================================================================
# PLOT 1: Side-by-side heatmaps (all cell types)
# ============================================================================

print("\nCreating visualizations...")

# Sort by V1 mean activity for consistent ordering
mean_activity = pivot_v1.mean(axis=1).sort_values(ascending=False)
sorted_celltypes = mean_activity.index.tolist()

pivot_v1_sorted = pivot_v1.loc[sorted_celltypes]
pivot_v2_sorted = pivot_v2.loc[sorted_celltypes]

# Determine common color scale
vmin = min(pivot_v1.values.min(), pivot_v2.values.min())
vmax = max(pivot_v1.values.max(), pivot_v2.values.max())

fig, axes = plt.subplots(1, 2, figsize=(20, 24))

sns.heatmap(pivot_v1_sorted, cmap='viridis', vmin=vmin, vmax=vmax,
            xticklabels=True, yticklabels=True, ax=axes[0],
            cbar_kws={'label': 'Predicted Activity'})
axes[0].set_title('V1: Simple Loss\n(target - mean background)', fontsize=14)
axes[0].set_xlabel('Timepoint')
axes[0].set_ylabel('Cell Type')

sns.heatmap(pivot_v2_sorted, cmap='viridis', vmin=vmin, vmax=vmax,
            xticklabels=True, yticklabels=True, ax=axes[1],
            cbar_kws={'label': 'Predicted Activity'})
axes[1].set_title('V2: Similarity-Weighted Loss\n(penalize dissimilar tissues more)', fontsize=14)
axes[1].set_xlabel('Timepoint')
axes[1].set_ylabel('')

plt.suptitle('Eye-Specific Enhancer: Simple vs Similarity-Weighted Comparison\n(Target: optic cup @ 24hpf)', fontsize=16, y=1.01)
plt.tight_layout()

heatmap_file = OUTPUT_DIR / "heatmap_sidebyside_all.png"
plt.savefig(heatmap_file, dpi=150, bbox_inches='tight')
print(f"Side-by-side heatmap saved: {heatmap_file}")
plt.close()

# ============================================================================
# PLOT 2: Side-by-side heatmaps (top 30 cell types)
# ============================================================================

top_n = 30
top_celltypes = mean_activity.head(top_n).index.tolist()

pivot_v1_top = pivot_v1.loc[top_celltypes]
pivot_v2_top = pivot_v2.loc[top_celltypes]

fig, axes = plt.subplots(1, 2, figsize=(18, 12))

sns.heatmap(pivot_v1_top, cmap='viridis', vmin=vmin, vmax=vmax,
            annot=True, fmt='.2f', xticklabels=True, yticklabels=True, ax=axes[0],
            cbar_kws={'label': 'Predicted Activity'})
axes[0].set_title('V1: Simple Loss', fontsize=14)
axes[0].set_xlabel('Timepoint')
axes[0].set_ylabel('Cell Type')

# Highlight eye-related
for i, ct in enumerate(pivot_v1_top.index):
    if any(kw in ct.lower() for kw in eye_keywords):
        axes[0].get_yticklabels()[i].set_color('green')
        axes[0].get_yticklabels()[i].set_fontweight('bold')

sns.heatmap(pivot_v2_top, cmap='viridis', vmin=vmin, vmax=vmax,
            annot=True, fmt='.2f', xticklabels=True, yticklabels=True, ax=axes[1],
            cbar_kws={'label': 'Predicted Activity'})
axes[1].set_title('V2: Similarity-Weighted Loss', fontsize=14)
axes[1].set_xlabel('Timepoint')
axes[1].set_ylabel('')

# Highlight eye-related
for i, ct in enumerate(pivot_v2_top.index):
    if any(kw in ct.lower() for kw in eye_keywords):
        axes[1].get_yticklabels()[i].set_color('green')
        axes[1].get_yticklabels()[i].set_fontweight('bold')

plt.suptitle(f'Top {top_n} Most Active Cell Types (Green = eye-related)', fontsize=16, y=1.01)
plt.tight_layout()

heatmap_top_file = OUTPUT_DIR / "heatmap_sidebyside_top30.png"
plt.savefig(heatmap_top_file, dpi=150, bbox_inches='tight')
print(f"Top 30 heatmap saved: {heatmap_top_file}")
plt.close()

# ============================================================================
# PLOT 3: Scatter plot - V1 vs V2 predictions
# ============================================================================

fig, ax = plt.subplots(figsize=(10, 10))

# All predictions
ax.scatter(v1_predictions, v2_predictions, alpha=0.5, s=50, c='#3498db', label='All tasks')

# Highlight eye-related
eye_indices = task_df[task_df['celltype'].str.lower().str.contains('|'.join(eye_keywords), na=False)].index.tolist()
eye_v1 = v1_predictions[eye_indices]
eye_v2 = v2_predictions[eye_indices]
ax.scatter(eye_v1, eye_v2, alpha=0.8, s=100, c='#2ecc71', marker='*', label='Eye-related')

# Highlight target (optic cup @ 24hpf)
target_idx = task_df[(task_df['celltype'] == 'optic cup') & (task_df['timepoint'] == '24hpf')].index
if len(target_idx) > 0:
    target_idx = target_idx[0]
    ax.scatter(v1_predictions[target_idx], v2_predictions[target_idx],
               s=300, c='red', marker='X', edgecolors='black', linewidths=2,
               label=f'Target (optic cup @ 24hpf)', zorder=10)

# Identity line
lim_min = min(v1_predictions.min(), v2_predictions.min())
lim_max = max(v1_predictions.max(), v2_predictions.max())
ax.plot([lim_min, lim_max], [lim_min, lim_max], 'k--', alpha=0.5, label='y=x')

# Correlation
r, p = stats.pearsonr(v1_predictions, v2_predictions)
ax.text(0.05, 0.95, f'Pearson r = {r:.4f}\np < {p:.2e}', transform=ax.transAxes, fontsize=12,
        verticalalignment='top', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

ax.set_xlabel('V1 (Simple Loss) Predicted Activity', fontsize=12)
ax.set_ylabel('V2 (Similarity-Weighted) Predicted Activity', fontsize=12)
ax.set_title('Prediction Correlation: V1 vs V2 Eye Enhancers', fontsize=14)
ax.legend(loc='lower right')
ax.set_aspect('equal')

plt.tight_layout()
scatter_file = OUTPUT_DIR / "scatter_v1_vs_v2.png"
plt.savefig(scatter_file, dpi=150, bbox_inches='tight')
print(f"Scatter plot saved: {scatter_file}")
plt.close()

# ============================================================================
# PLOT 4: Difference heatmap (V2 - V1)
# ============================================================================

pivot_diff = pivot_v2_sorted - pivot_v1_sorted

fig, ax = plt.subplots(figsize=(14, 20))

# Use diverging colormap centered at 0
diff_max = max(abs(pivot_diff.values.min()), abs(pivot_diff.values.max()))
sns.heatmap(pivot_diff, cmap='RdBu_r', center=0, vmin=-diff_max, vmax=diff_max,
            xticklabels=True, yticklabels=True, ax=ax,
            cbar_kws={'label': 'Activity Difference (V2 - V1)'})
ax.set_title('Difference in Predicted Activity (V2 - V1)\nBlue = V1 higher, Red = V2 higher', fontsize=14)
ax.set_xlabel('Timepoint')
ax.set_ylabel('Cell Type')

plt.tight_layout()
diff_file = OUTPUT_DIR / "heatmap_difference_v2_minus_v1.png"
plt.savefig(diff_file, dpi=150, bbox_inches='tight')
print(f"Difference heatmap saved: {diff_file}")
plt.close()

# ============================================================================
# PLOT 5: Bar plot comparison at 24hpf
# ============================================================================

if '24hpf' in pivot_v1.columns:
    # Get 24hpf data
    v1_24hpf = pivot_v1['24hpf'].dropna().sort_values(ascending=True)
    v2_24hpf = pivot_v2['24hpf'].loc[v1_24hpf.index]  # Same order

    fig, axes = plt.subplots(1, 2, figsize=(16, 12), sharey=True)

    # V1 bar plot
    colors_v1 = ['#2ecc71' if any(kw in ct.lower() for kw in eye_keywords) else '#3498db'
                 for ct in v1_24hpf.index]
    axes[0].barh(range(len(v1_24hpf)), v1_24hpf.values, color=colors_v1)
    axes[0].set_yticks(range(len(v1_24hpf)))
    axes[0].set_yticklabels(v1_24hpf.index, fontsize=7)
    axes[0].set_xlabel('Predicted Activity', fontsize=12)
    axes[0].set_title('V1: Simple Loss @ 24hpf', fontsize=14)
    if 'optic cup' in v1_24hpf.index:
        axes[0].axvline(x=v1_24hpf['optic cup'], color='red', linestyle='--', linewidth=2)

    # V2 bar plot
    colors_v2 = ['#2ecc71' if any(kw in ct.lower() for kw in eye_keywords) else '#3498db'
                 for ct in v2_24hpf.index]
    axes[1].barh(range(len(v2_24hpf)), v2_24hpf.values, color=colors_v2)
    axes[1].set_xlabel('Predicted Activity', fontsize=12)
    axes[1].set_title('V2: Similarity-Weighted @ 24hpf', fontsize=14)
    if 'optic cup' in v2_24hpf.index:
        axes[1].axvline(x=v2_24hpf['optic cup'], color='red', linestyle='--', linewidth=2)

    plt.suptitle('Cell Type Activity at 24hpf (Green = eye-related, Red line = optic cup)', fontsize=14)
    plt.tight_layout()

    barplot_file = OUTPUT_DIR / "barplot_24hpf_comparison.png"
    plt.savefig(barplot_file, dpi=150, bbox_inches='tight')
    print(f"Bar plot comparison saved: {barplot_file}")
    plt.close()

# ============================================================================
# PLOT 6: Summary metrics comparison
# ============================================================================

fig, axes = plt.subplots(2, 3, figsize=(15, 10))

# Metric names and values
metric_pairs = [
    ('Specificity\n(target - bg)', 'specificity_24hpf'),
    ('Contrast Ratio\n(target / bg)', 'contrast_ratio'),
    ('Target Activity\n(optic cup)', 'target_24hpf'),
    ('Background Activity\n(mean @ 24hpf)', 'background_24hpf'),
    ('Dynamic Range\n(max - min @ 24hpf)', 'dynamic_range_24hpf'),
    ('Eye Specificity\n(eye - non-eye)', 'eye_specificity')
]

for ax, (label, key) in zip(axes.flat, metric_pairs):
    v1_val = metrics['v1'][key]
    v2_val = metrics['v2'][key]

    bars = ax.bar(['V1\n(Simple)', 'V2\n(Weighted)'], [v1_val, v2_val],
                  color=['#3498db', '#e74c3c'], edgecolor='black', linewidth=1.5)

    # Add value labels
    for bar, val in zip(bars, [v1_val, v2_val]):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01*max(v1_val, v2_val),
                f'{val:.3f}', ha='center', va='bottom', fontsize=10)

    ax.set_title(label, fontsize=11)
    ax.set_ylabel('Value')

    # Add percentage change
    if v1_val != 0:
        pct_change = (v2_val - v1_val) / v1_val * 100
        ax.text(0.5, 0.02, f'Δ: {pct_change:+.1f}%', transform=ax.transAxes,
                ha='center', fontsize=9, color='gray')

plt.suptitle('Summary Metrics Comparison: V1 (Simple) vs V2 (Similarity-Weighted)', fontsize=14, y=1.02)
plt.tight_layout()

summary_file = OUTPUT_DIR / "summary_metrics_comparison.png"
plt.savefig(summary_file, dpi=150, bbox_inches='tight')
print(f"Summary metrics saved: {summary_file}")
plt.close()

# ============================================================================
# PLOT 7: Optimization trajectory comparison
# ============================================================================

# Load optimization histories
v1_history = pd.read_csv(V1_DIR / "optimization_history.csv")
v2_history = pd.read_csv(V2_DIR / "optimization_history.csv")

fig, ax = plt.subplots(figsize=(12, 6))

ax.plot(v1_history['iteration'], v1_history['score'], 'b-', linewidth=2, marker='o',
        markersize=4, label='V1: Simple Loss')
ax.plot(v2_history['iteration'], v2_history['score'], 'r-', linewidth=2, marker='s',
        markersize=4, label='V2: Similarity-Weighted')

ax.set_xlabel('Iteration', fontsize=12)
ax.set_ylabel('Optimization Score', fontsize=12)
ax.set_title('Optimization Trajectory Comparison', fontsize=14)
ax.legend(fontsize=11)
ax.grid(True, alpha=0.3)

# Add final scores
ax.axhline(y=v1_history['score'].iloc[-1], color='blue', linestyle='--', alpha=0.5)
ax.axhline(y=v2_history['score'].iloc[-1], color='red', linestyle='--', alpha=0.5)

plt.tight_layout()
trajectory_file = OUTPUT_DIR / "optimization_trajectory_comparison.png"
plt.savefig(trajectory_file, dpi=150, bbox_inches='tight')
print(f"Trajectory comparison saved: {trajectory_file}")
plt.close()

# ============================================================================
# Generate summary report
# ============================================================================

print("\n" + "=" * 70)
print("COMPARISON SUMMARY")
print("=" * 70)

print(f"""
┌─────────────────────────────────────────────────────────────────────┐
│                    V1 vs V2 COMPARISON SUMMARY                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  METRIC                      V1 (Simple)    V2 (Weighted)    Δ%     │
│  ──────────────────────────────────────────────────────────────────  │
│  Specificity (target-bg)     {v1_spec:>8.4f}       {v2_spec:>8.4f}      {spec_pct:>+6.1f}% │
│  Contrast ratio (target/bg)  {v1_contrast:>8.2f}x      {v2_contrast:>8.2f}x     {contrast_pct:>+6.1f}% │
│  Target activity             {v1_target:>8.4f}       {v2_target:>8.4f}      {target_pct:>+6.1f}% │
│  Background activity         {v1_bg:>8.4f}       {v2_bg:>8.4f}      {bg_pct:>+6.1f}% │
│  Dynamic range (24hpf)       {v1_dr:>8.4f}       {v2_dr:>8.4f}      {dr_pct:>+6.1f}% │
│  Eye specificity             {v1_eye:>8.4f}       {v2_eye:>8.4f}      {eye_pct:>+6.1f}% │
│                                                                      │
│  Correlation (V1 vs V2):     r = {corr:.4f}                           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
""".format(
    v1_spec=metrics['v1']['specificity_24hpf'],
    v2_spec=metrics['v2']['specificity_24hpf'],
    spec_pct=(metrics['v2']['specificity_24hpf'] - metrics['v1']['specificity_24hpf']) / metrics['v1']['specificity_24hpf'] * 100,
    v1_contrast=metrics['v1']['contrast_ratio'],
    v2_contrast=metrics['v2']['contrast_ratio'],
    contrast_pct=(metrics['v2']['contrast_ratio'] - metrics['v1']['contrast_ratio']) / metrics['v1']['contrast_ratio'] * 100,
    v1_target=metrics['v1']['target_24hpf'],
    v2_target=metrics['v2']['target_24hpf'],
    target_pct=(metrics['v2']['target_24hpf'] - metrics['v1']['target_24hpf']) / metrics['v1']['target_24hpf'] * 100,
    v1_bg=metrics['v1']['background_24hpf'],
    v2_bg=metrics['v2']['background_24hpf'],
    bg_pct=(metrics['v2']['background_24hpf'] - metrics['v1']['background_24hpf']) / metrics['v1']['background_24hpf'] * 100,
    v1_dr=metrics['v1']['dynamic_range_24hpf'],
    v2_dr=metrics['v2']['dynamic_range_24hpf'],
    dr_pct=(metrics['v2']['dynamic_range_24hpf'] - metrics['v1']['dynamic_range_24hpf']) / metrics['v1']['dynamic_range_24hpf'] * 100,
    v1_eye=metrics['v1']['eye_specificity'],
    v2_eye=metrics['v2']['eye_specificity'],
    eye_pct=(metrics['v2']['eye_specificity'] - metrics['v1']['eye_specificity']) / metrics['v1']['eye_specificity'] * 100,
    corr=r
))

print(f"""
KEY OBSERVATIONS:
----------------
1. V1 achieves {metrics['v1']['specificity_24hpf']:.2f} specificity (target - background)
2. V2 achieves {metrics['v2']['specificity_24hpf']:.2f} specificity (lower, but more biologically meaningful)
3. Both have similar contrast ratios (~{metrics['v1']['contrast_ratio']:.1f}x vs ~{metrics['v2']['contrast_ratio']:.1f}x)
4. Predictions are highly correlated (r = {r:.4f}), suggesting similar patterns
5. V2 was optimized with similarity-weighted loss that tolerates expression in
   similar tissues (lens, neural) while penalizing dissimilar tissues (muscle, gut)

OUTPUT FILES:
-------------
  - {heatmap_file.name}
  - {heatmap_top_file.name}
  - {scatter_file.name}
  - {diff_file.name}
  - {barplot_file.name}
  - {summary_file.name}
  - {trajectory_file.name}
  - comparison_metrics.json
  - v1_predictions_pivot.csv
  - v2_predictions_pivot.csv
""")

print("=" * 70)
print("COMPARISON COMPLETE!")
print("=" * 70)
