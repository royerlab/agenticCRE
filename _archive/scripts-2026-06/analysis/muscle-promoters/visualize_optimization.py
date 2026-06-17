#!/usr/bin/env python3
"""
Visualize muscle enhancer optimization history
Generates plots showing how specificity and activity metrics evolved over optimization rounds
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

# Load data
data_path = Path(__file__).parent / "zebrafish_muscle_enhancer_opt_history.csv"
df = pd.read_csv(data_path)

output_dir = Path(__file__).parent

print(f"Loaded {len(df)} optimization rounds")
print(f"Specificity range: {df['specificity'].min():.4f} -> {df['specificity'].max():.4f}")
print(f"Target mean range: {df['target_mean'].min():.4f} -> {df['target_mean'].max():.4f}")
print(f"Background mean range: {df['background_mean'].min():.4f} -> {df['background_mean'].max():.4f}")

# ==================== Plot 1: Specificity over rounds ====================
print("\nGenerating Plot 1: Specificity progression...")
fig, ax = plt.subplots(figsize=(10, 6))

ax.plot(df['round'], df['specificity'], 'o-', color='#2E86AB', linewidth=2, markersize=4, alpha=0.8)
ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax.set_ylabel('Specificity (Target - Background)', fontsize=12, fontweight='bold')
ax.set_title('Muscle Enhancer Optimization: Specificity Progression', fontsize=14, fontweight='bold', pad=20)
ax.grid(True, alpha=0.3)

# Add annotations for start and end
start_val = df.iloc[0]['specificity']
end_val = df.iloc[-1]['specificity']
improvement = (end_val / start_val)

ax.annotate(f'Start: {start_val:.4f}',
            xy=(df.iloc[0]['round'], start_val),
            xytext=(10, -30), textcoords='offset points',
            fontsize=9, ha='left',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='yellow', alpha=0.3),
            arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0', color='black'))

ax.annotate(f'End: {end_val:.4f}\n({improvement:.1f}x improvement)',
            xy=(df.iloc[-1]['round'], end_val),
            xytext=(-10, 10), textcoords='offset points',
            fontsize=9, ha='right',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='lightgreen', alpha=0.3),
            arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0', color='black'))

plt.tight_layout()
output_path = output_dir / "specificity_progression.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"Saved: {output_path}")
plt.close()

# ==================== Plot 2: Activity metrics over rounds ====================
print("\nGenerating Plot 2: Activity metrics (target and background)...")
fig, ax = plt.subplots(figsize=(10, 6))

ax.plot(df['round'], df['target_mean'], 'o-', color='#A23B72', linewidth=2,
        markersize=4, alpha=0.8, label='Target Mean (Muscle @ 16hpf)')
ax.plot(df['round'], df['background_mean'], 's-', color='#F18F01', linewidth=2,
        markersize=4, alpha=0.8, label='Background Mean')

ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax.set_ylabel('Predicted Activity', fontsize=12, fontweight='bold')
ax.set_title('Muscle Enhancer Optimization: Activity Metrics', fontsize=14, fontweight='bold', pad=20)
ax.legend(loc='upper left', fontsize=11, framealpha=0.9)
ax.grid(True, alpha=0.3)

# Add fold-change annotations
target_fc = df.iloc[-1]['target_mean'] / df.iloc[0]['target_mean']
bg_fc = df.iloc[-1]['background_mean'] / df.iloc[0]['background_mean']

textstr = f'Target: {target_fc:.1f}x increase\nBackground: {bg_fc:.1f}x increase'
props = dict(boxstyle='round', facecolor='wheat', alpha=0.5)
ax.text(0.98, 0.02, textstr, transform=ax.transAxes, fontsize=10,
        verticalalignment='bottom', horizontalalignment='right', bbox=props)

plt.tight_layout()
output_path = output_dir / "activity_metrics.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"Saved: {output_path}")
plt.close()

# ==================== Plot 3: Combined multi-panel figure ====================
print("\nGenerating Plot 3: Combined multi-panel figure...")
fig = plt.figure(figsize=(14, 10))
gs = fig.add_gridspec(3, 2, hspace=0.3, wspace=0.3)

# Panel A: Specificity
ax1 = fig.add_subplot(gs[0, :])
ax1.plot(df['round'], df['specificity'], 'o-', color='#2E86AB', linewidth=2, markersize=3, alpha=0.8)
ax1.set_xlabel('Round', fontsize=11)
ax1.set_ylabel('Specificity', fontsize=11)
ax1.set_title('A. Specificity Progression', fontsize=12, fontweight='bold', loc='left')
ax1.grid(True, alpha=0.3)
ax1.text(0.98, 0.95, f'{improvement:.1f}x improvement', transform=ax1.transAxes,
         fontsize=10, verticalalignment='top', horizontalalignment='right',
         bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.5))

# Panel B: Target mean
ax2 = fig.add_subplot(gs[1, 0])
ax2.plot(df['round'], df['target_mean'], 'o-', color='#A23B72', linewidth=2, markersize=3, alpha=0.8)
ax2.set_xlabel('Round', fontsize=11)
ax2.set_ylabel('Target Mean', fontsize=11)
ax2.set_title('B. Target Activity (Muscle @ 16hpf)', fontsize=12, fontweight='bold', loc='left')
ax2.grid(True, alpha=0.3)
ax2.text(0.98, 0.95, f'{target_fc:.1f}x increase', transform=ax2.transAxes,
         fontsize=9, verticalalignment='top', horizontalalignment='right',
         bbox=dict(boxstyle='round', facecolor='pink', alpha=0.3))

# Panel C: Background mean
ax3 = fig.add_subplot(gs[1, 1])
ax3.plot(df['round'], df['background_mean'], 's-', color='#F18F01', linewidth=2, markersize=3, alpha=0.8)
ax3.set_xlabel('Round', fontsize=11)
ax3.set_ylabel('Background Mean', fontsize=11)
ax3.set_title('C. Background Activity', fontsize=12, fontweight='bold', loc='left')
ax3.grid(True, alpha=0.3)
ax3.text(0.98, 0.95, f'{bg_fc:.1f}x increase', transform=ax3.transAxes,
         fontsize=9, verticalalignment='top', horizontalalignment='right',
         bbox=dict(boxstyle='round', facecolor='orange', alpha=0.3))

# Panel D: Target vs Background on same plot
ax4 = fig.add_subplot(gs[2, :])
ax4.plot(df['round'], df['target_mean'], 'o-', color='#A23B72', linewidth=2,
        markersize=3, alpha=0.8, label='Target (Muscle)')
ax4.plot(df['round'], df['background_mean'], 's-', color='#F18F01', linewidth=2,
        markersize=3, alpha=0.8, label='Background')
ax4.fill_between(df['round'], df['target_mean'], df['background_mean'],
                 alpha=0.2, color='gray', label='Specificity Gap')
ax4.set_xlabel('Round', fontsize=11)
ax4.set_ylabel('Activity', fontsize=11)
ax4.set_title('D. Target vs Background Activity', fontsize=12, fontweight='bold', loc='left')
ax4.legend(loc='upper left', fontsize=10, framealpha=0.9)
ax4.grid(True, alpha=0.3)

# Add overall title
fig.suptitle('Zebrafish Muscle Enhancer Optimization (14-16 hpf)',
             fontsize=16, fontweight='bold', y=0.995)

output_path = output_dir / "combined_optimization_summary.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"Saved: {output_path}")
plt.close()

# ==================== Plot 4: Rate of improvement ====================
print("\nGenerating Plot 4: Rate of improvement...")
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

# Calculate delta specificity per round
df['specificity_delta'] = df['specificity'].diff()

# Left panel: Cumulative improvement
ax1.plot(df['round'], df['specificity'] - df['specificity'].iloc[0], 'o-',
         color='#2E86AB', linewidth=2, markersize=4, alpha=0.8)
ax1.set_xlabel('Round', fontsize=12, fontweight='bold')
ax1.set_ylabel('Cumulative Specificity Gain', fontsize=12, fontweight='bold')
ax1.set_title('Cumulative Specificity Improvement', fontsize=13, fontweight='bold')
ax1.grid(True, alpha=0.3)
ax1.axhline(y=0, color='gray', linestyle='--', linewidth=1, alpha=0.5)

# Right panel: Per-round improvement
ax2.bar(df['round'][1:], df['specificity_delta'][1:], color='#A23B72', alpha=0.7, width=0.8)
ax2.set_xlabel('Round', fontsize=12, fontweight='bold')
ax2.set_ylabel('Specificity Gain per Round', fontsize=12, fontweight='bold')
ax2.set_title('Per-Round Specificity Improvement', fontsize=13, fontweight='bold')
ax2.grid(True, alpha=0.3, axis='y')
ax2.axhline(y=0, color='gray', linestyle='--', linewidth=1, alpha=0.5)

# Highlight the largest jump
max_improvement_idx = df['specificity_delta'].idxmax()
max_improvement_round = df.loc[max_improvement_idx, 'round']
max_improvement_val = df.loc[max_improvement_idx, 'specificity_delta']
ax2.annotate(f'Max gain: {max_improvement_val:.3f}\n(Round {max_improvement_round})',
            xy=(max_improvement_round, max_improvement_val),
            xytext=(10, 10), textcoords='offset points',
            fontsize=9, ha='left',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='yellow', alpha=0.5),
            arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0', color='black'))

plt.tight_layout()
output_path = output_dir / "improvement_rate.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"Saved: {output_path}")
plt.close()

print("\n" + "="*60)
print("All visualizations generated successfully!")
print("="*60)
print(f"\nGenerated files:")
print(f"  1. specificity_progression.png")
print(f"  2. activity_metrics.png")
print(f"  3. combined_optimization_summary.png")
print(f"  4. improvement_rate.png")
print(f"\nSummary statistics:")
print(f"  Initial specificity: {df.iloc[0]['specificity']:.4f}")
print(f"  Final specificity: {df.iloc[-1]['specificity']:.4f}")
print(f"  Total improvement: {improvement:.1f}x")
print(f"  Target activity increase: {target_fc:.1f}x")
print(f"  Background activity increase: {bg_fc:.1f}x")
print(f"  Optimization rounds: {len(df)}")
