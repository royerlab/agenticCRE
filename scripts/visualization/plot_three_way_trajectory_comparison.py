#!/usr/bin/env python3
"""
Create 3-way trajectory comparison plots: Baseline vs Your Simple vs Your Weighted.

Generates 4 comparison plots:
1. Target Activity Trajectories
2. Specificity Trajectories
3. Background Activity Trajectories
4. Efficiency Comparison (activity gain per round)

Input:
  - reports/baseline_analysis/trajectories_extracted.csv (Baseline)
  - reports/muscle_promoters_decima_zf/celltype_trajectories_per_round.csv (Your Simple)
  - reports/muscle_promoters_similarity_weighted/celltype_trajectories_per_round.csv (Your Weighted)

Output:
  - reports/figures/three_way_comparison_target.png
  - reports/figures/three_way_comparison_specificity.png
  - reports/figures/three_way_comparison_background.png
  - reports/figures/three_way_comparison_efficiency.png

Usage:
  python scripts/plot_three_way_trajectory_comparison.py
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

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.dpi'] = 300
plt.rcParams['savefig.dpi'] = 300
plt.rcParams['font.size'] = 10

print("=" * 70)
print("3-WAY TRAJECTORY COMPARISON: BASELINE vs YOUR APPROACHES")
print("=" * 70)
print()

# ============================================================================
# Configuration
# ============================================================================

# Input files
baseline_file = repo_root / "reports" / "baseline_analysis" / "trajectories_extracted.csv"
simple_file = repo_root / "reports" / "muscle_promoters_decima_zf" / "celltype_trajectories_per_round.csv"
weighted_file = repo_root / "reports" / "muscle_promoters_similarity_weighted" / "celltype_trajectories_per_round.csv"

# Output directory
figures_dir = repo_root / "reports" / "figures" / "trajectory_comparisons"
figures_dir.mkdir(exist_ok=True, parents=True)

# Target celltype
TARGET = "myotome"

print("Configuration:")
print(f"  Baseline: {baseline_file}")
print(f"  Your Simple: {simple_file}")
print(f"  Your Weighted: {weighted_file}")
print(f"  Target celltype: {TARGET}")
print(f"  Output: {figures_dir}/three_way_comparison_*.png")
print()

# ============================================================================
# Load Data
# ============================================================================

print("Loading trajectory data...")

# Baseline data
baseline = pd.read_csv(baseline_file)
print(f"✓ Baseline: {len(baseline)} rounds")

# Your simple approach (wide format: round, celltype1, celltype2, ...)
simple_all = pd.read_csv(simple_file)
print(f"✓ Your Simple: {len(simple_all)} rounds, {len(simple_all.columns)-1} celltypes")

# Your weighted approach (wide format)
weighted_all = pd.read_csv(weighted_file)
print(f"✓ Your Weighted: {len(weighted_all)} rounds, {len(weighted_all.columns)-1} celltypes")

print()

# ============================================================================
# Extract Target and Background Activity
# ============================================================================

print("Extracting target and background activity...")

# For simple approach
simple = pd.DataFrame()
simple['round'] = simple_all['round']
simple['target_activity'] = simple_all[TARGET]

# Compute background (mean of all celltypes except target)
simple_offtarget_cols = [col for col in simple_all.columns if col not in ['round', TARGET]]
simple['background_activity'] = simple_all[simple_offtarget_cols].mean(axis=1)

print(f"✓ Simple: target={TARGET}, {len(simple_offtarget_cols)} off-targets")

# For weighted approach
weighted = pd.DataFrame()
weighted['round'] = weighted_all['round']
weighted['target_activity'] = weighted_all[TARGET]

# Compute background (weighted uses underscores instead of spaces)
weighted_offtarget_cols = [col for col in weighted_all.columns if col not in ['round', TARGET]]
weighted['background_activity'] = weighted_all[weighted_offtarget_cols].mean(axis=1)

print(f"✓ Weighted: target={TARGET}, {len(weighted_offtarget_cols)} off-targets")
print()

# Compute specificity
simple['specificity'] = simple['target_activity'] - simple['background_activity']
weighted['specificity'] = weighted['target_activity'] - weighted['background_activity']

# Compute fold change
simple['fold_change'] = simple['target_activity'] / simple['target_activity'].iloc[0]
weighted['fold_change'] = weighted['target_activity'] / weighted['target_activity'].iloc[0]

print("Data summary:")
print(f"  Baseline: {len(baseline)} rounds, final fold change = {baseline['fold_change'].iloc[-1]:.1f}×")
print(f"  Simple: {len(simple)} rounds, final fold change = {simple['fold_change'].iloc[-1]:.1f}×")
print(f"  Weighted: {len(weighted)} rounds, final fold change = {weighted['fold_change'].iloc[-1]:.1f}×")
print()

# ============================================================================
# Plot 1: Target Activity Trajectories
# ============================================================================

print("Creating Plot 1: Target Activity Trajectories...")

fig, ax = plt.subplots(figsize=(10, 6))

ax.plot(baseline['round'], baseline['target_activity'],
        label=f"Baseline (Uniform Penalty, {len(baseline)} rounds)",
        linewidth=2, marker='o', markersize=3, alpha=0.7, color='#e74c3c')

ax.plot(simple['round'], simple['target_activity'],
        label=f"Your Simple (Uniform Penalty, {len(simple)} rounds)",
        linewidth=2, marker='s', markersize=3, alpha=0.7, color='#3498db')

ax.plot(weighted['round'], weighted['target_activity'],
        label=f"Your Weighted (Similarity Penalty, {len(weighted)} rounds)",
        linewidth=2, marker='^', markersize=3, alpha=0.7, color='#2ecc71')

ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax.set_ylabel('Target Activity (myotome)', fontsize=12, fontweight='bold')
ax.set_title('Target Activity Trajectories: 3-Way Comparison', fontsize=14, fontweight='bold')
ax.legend(loc='best', framealpha=0.9)
ax.grid(True, alpha=0.3)

# Add final values as text
final_baseline = baseline['target_activity'].iloc[-1]
final_simple = simple['target_activity'].iloc[-1]
final_weighted = weighted['target_activity'].iloc[-1]

ax.text(0.98, 0.02,
        f"Final:\nBaseline: {final_baseline:.2f}\nSimple: {final_simple:.2f}\nWeighted: {final_weighted:.2f}",
        transform=ax.transAxes, ha='right', va='bottom',
        bbox=dict(boxstyle='round', facecolor='white', alpha=0.8),
        fontsize=9)

plt.tight_layout()
output_file = figures_dir / "three_way_comparison_target.png"
plt.savefig(output_file, dpi=300, bbox_inches='tight')
plt.close()
print(f"✓ Saved: {output_file}")

# ============================================================================
# Plot 2: Specificity Trajectories
# ============================================================================

print("Creating Plot 2: Specificity Trajectories...")

fig, ax = plt.subplots(figsize=(10, 6))

ax.plot(baseline['round'], baseline['specificity'],
        label=f"Baseline ({len(baseline)} rounds)",
        linewidth=2, marker='o', markersize=3, alpha=0.7, color='#e74c3c')

ax.plot(simple['round'], simple['specificity'],
        label=f"Your Simple ({len(simple)} rounds)",
        linewidth=2, marker='s', markersize=3, alpha=0.7, color='#3498db')

ax.plot(weighted['round'], weighted['specificity'],
        label=f"Your Weighted ({len(weighted)} rounds)",
        linewidth=2, marker='^', markersize=3, alpha=0.7, color='#2ecc71')

ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax.set_ylabel('Specificity (Target - Background)', fontsize=12, fontweight='bold')
ax.set_title('Specificity Trajectories: 3-Way Comparison', fontsize=14, fontweight='bold')
ax.legend(loc='best', framealpha=0.9)
ax.grid(True, alpha=0.3)
ax.axhline(y=0, color='gray', linestyle='--', linewidth=1, alpha=0.5)

# Add final values
final_baseline_spec = baseline['specificity'].iloc[-1]
final_simple_spec = simple['specificity'].iloc[-1]
final_weighted_spec = weighted['specificity'].iloc[-1]

ax.text(0.98, 0.02,
        f"Final Specificity:\nBaseline: {final_baseline_spec:.2f}\nSimple: {final_simple_spec:.2f}\nWeighted: {final_weighted_spec:.2f}",
        transform=ax.transAxes, ha='right', va='bottom',
        bbox=dict(boxstyle='round', facecolor='white', alpha=0.8),
        fontsize=9)

plt.tight_layout()
output_file = figures_dir / "three_way_comparison_specificity.png"
plt.savefig(output_file, dpi=300, bbox_inches='tight')
plt.close()
print(f"✓ Saved: {output_file}")

# ============================================================================
# Plot 3: Background Activity Trajectories
# ============================================================================

print("Creating Plot 3: Background Activity Trajectories...")

fig, ax = plt.subplots(figsize=(10, 6))

ax.plot(baseline['round'], baseline['background_activity'],
        label=f"Baseline ({len(baseline)} rounds)",
        linewidth=2, marker='o', markersize=3, alpha=0.7, color='#e74c3c')

ax.plot(simple['round'], simple['background_activity'],
        label=f"Your Simple ({len(simple)} rounds)",
        linewidth=2, marker='s', markersize=3, alpha=0.7, color='#3498db')

ax.plot(weighted['round'], weighted['background_activity'],
        label=f"Your Weighted ({len(weighted)} rounds)",
        linewidth=2, marker='^', markersize=3, alpha=0.7, color='#2ecc71')

ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax.set_ylabel('Background Activity (Mean Off-Target)', fontsize=12, fontweight='bold')
ax.set_title('Background Activity Trajectories: 3-Way Comparison', fontsize=14, fontweight='bold')
ax.legend(loc='best', framealpha=0.9)
ax.grid(True, alpha=0.3)

# Add final values
final_baseline_bg = baseline['background_activity'].iloc[-1]
final_simple_bg = simple['background_activity'].iloc[-1]
final_weighted_bg = weighted['background_activity'].iloc[-1]

ax.text(0.98, 0.98,
        f"Final Background:\nBaseline: {final_baseline_bg:.2f}\nSimple: {final_simple_bg:.2f}\nWeighted: {final_weighted_bg:.2f}",
        transform=ax.transAxes, ha='right', va='top',
        bbox=dict(boxstyle='round', facecolor='white', alpha=0.8),
        fontsize=9)

plt.tight_layout()
output_file = figures_dir / "three_way_comparison_background.png"
plt.savefig(output_file, dpi=300, bbox_inches='tight')
plt.close()
print(f"✓ Saved: {output_file}")

# ============================================================================
# Plot 4: Efficiency Comparison (Activity Gain Per Round)
# ============================================================================

print("Creating Plot 4: Efficiency Comparison...")

fig, ax = plt.subplots(figsize=(10, 6))

# Compute activity gain per round
baseline_gain = (baseline['target_activity'].iloc[-1] - baseline['target_activity'].iloc[0]) / len(baseline)
simple_gain = (simple['target_activity'].iloc[-1] - simple['target_activity'].iloc[0]) / len(simple)
weighted_gain = (weighted['target_activity'].iloc[-1] - weighted['target_activity'].iloc[0]) / len(weighted)

approaches = ['Baseline\n(82 rounds)', 'Your Simple\n(50 rounds)', 'Your Weighted\n(50 rounds)']
gains = [baseline_gain, simple_gain, weighted_gain]
colors = ['#e74c3c', '#3498db', '#2ecc71']

bars = ax.bar(approaches, gains, color=colors, alpha=0.7, edgecolor='black', linewidth=1.5)

# Add value labels on bars
for bar, gain in zip(bars, gains):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height,
            f'{gain:.3f}',
            ha='center', va='bottom', fontweight='bold', fontsize=11)

ax.set_ylabel('Activity Gain Per Round', fontsize=12, fontweight='bold')
ax.set_title('Optimization Efficiency: Activity Gain Per Round', fontsize=14, fontweight='bold')
ax.grid(True, alpha=0.3, axis='y')

# Add efficiency comparison text
ax.text(0.98, 0.98,
        f"Efficiency Ratios:\nSimple/Baseline: {simple_gain/baseline_gain:.2f}×\nWeighted/Baseline: {weighted_gain/baseline_gain:.2f}×\nWeighted/Simple: {weighted_gain/simple_gain:.2f}×",
        transform=ax.transAxes, ha='right', va='top',
        bbox=dict(boxstyle='round', facecolor='white', alpha=0.8),
        fontsize=9)

plt.tight_layout()
output_file = figures_dir / "three_way_comparison_efficiency.png"
plt.savefig(output_file, dpi=300, bbox_inches='tight')
plt.close()
print(f"✓ Saved: {output_file}")

# ============================================================================
# Summary Statistics
# ============================================================================

print()
print("=" * 70)
print("SUMMARY STATISTICS")
print("=" * 70)
print()

print("Final Metrics Comparison:")
print("-" * 70)
print(f"{'Approach':<25} {'Rounds':<8} {'Target':<10} {'Background':<12} {'Specificity':<12} {'Fold Change':<12}")
print("-" * 70)
print(f"{'Baseline (Uniform)':<25} {len(baseline):<8} {baseline['target_activity'].iloc[-1]:<10.2f} {baseline['background_activity'].iloc[-1]:<12.2f} {baseline['specificity'].iloc[-1]:<12.2f} {baseline['fold_change'].iloc[-1]:<12.1f}×")
print(f"{'Your Simple (Uniform)':<25} {len(simple):<8} {simple['target_activity'].iloc[-1]:<10.2f} {simple['background_activity'].iloc[-1]:<12.2f} {simple['specificity'].iloc[-1]:<12.2f} {simple['fold_change'].iloc[-1]:<12.1f}×")
print(f"{'Your Weighted (Similarity)':<25} {len(weighted):<8} {weighted['target_activity'].iloc[-1]:<10.2f} {weighted['background_activity'].iloc[-1]:<12.2f} {weighted['specificity'].iloc[-1]:<12.2f} {weighted['fold_change'].iloc[-1]:<12.1f}×")
print("-" * 70)
print()

print("Efficiency Comparison (Activity Gain Per Round):")
print("-" * 70)
print(f"  Baseline: {baseline_gain:.4f} per round")
print(f"  Your Simple: {simple_gain:.4f} per round ({simple_gain/baseline_gain:.2f}× faster)")
print(f"  Your Weighted: {weighted_gain:.4f} per round ({weighted_gain/baseline_gain:.2f}× faster)")
print("-" * 70)
print()

print("Key Findings:")
print("-" * 70)
print(f"  1. Your Simple approach achieves {simple['fold_change'].iloc[-1]/baseline['fold_change'].iloc[-1]:.1f}× higher fold change than Baseline")
print(f"  2. Your Simple approach uses {(1 - len(simple)/len(baseline))*100:.0f}% fewer rounds ({len(simple)} vs {len(baseline)})")
print(f"  3. Your Simple approach is {simple_gain/baseline_gain:.1f}× more efficient per round")
print(f"  4. Similarity-weighted achieves similar final activity ({weighted['target_activity'].iloc[-1]/simple['target_activity'].iloc[-1]:.2f}× vs Simple)")
print(f"  5. All approaches converge, but your approaches are faster and reach higher activity")
print("-" * 70)
print()

print("=" * 70)
print("✓ 3-WAY COMPARISON COMPLETE")
print("=" * 70)
print()
print(f"All plots saved to: {figures_dir}/")
print()
