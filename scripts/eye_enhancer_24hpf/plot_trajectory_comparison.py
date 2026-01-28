#!/usr/bin/env python3
"""
Create optimization trajectory comparison plots for eye enhancer design.

Compares V1 (simple) vs V2 (similarity-weighted) optimization trajectories:
  - V1: Simple loss (specificity = target - mean background)
  - V2: Similarity-weighted loss (penalizes dissimilar tissues more)

Note: The two approaches use different loss functions, so raw scores are not
directly comparable. This script provides:
  1. Individual trajectory plots (each approach on its own scale)
  2. Normalized trajectory plots (0-1 scale for shape comparison)
  3. Per-iteration improvement analysis

Input:
  - V1: results/eye_enhancer_24hpf/optimization_history.csv
  - V2: results/eye_enhancer_24hpf_agentV2/optimization_history.csv

Output:
  - results/eye_enhancer_24hpf_agentV2/comparison/trajectory_v1_simple.png
  - results/eye_enhancer_24hpf_agentV2/comparison/trajectory_v2_weighted.png
  - results/eye_enhancer_24hpf_agentV2/comparison/trajectory_normalized_comparison.png
  - results/eye_enhancer_24hpf_agentV2/comparison/trajectory_dual_axis.png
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
print("EYE ENHANCER OPTIMIZATION TRAJECTORY COMPARISON")
print("=" * 70)
print()

# ============================================================================
# Configuration
# ============================================================================

# File paths - Eye Enhancer specific
v1_csv = repo_root / "results" / "eye_enhancer_24hpf" / "optimization_history.csv"
v2_csv = repo_root / "results" / "eye_enhancer_24hpf_agentV2" / "optimization_history.csv"

output_dir = repo_root / "results" / "eye_enhancer_24hpf_agentV2" / "comparison"
output_dir.mkdir(exist_ok=True, parents=True)

# Plot styling
plt.style.use('seaborn-v0_8-whitegrid')
sns.set_palette("husl")

print("Configuration:")
print(f"  V1 (simple) data: {v1_csv}")
print(f"  V2 (weighted) data: {v2_csv}")
print(f"  Output directory: {output_dir}")
print()

# ============================================================================
# Load Data
# ============================================================================

print("Loading trajectory data...")

# Load V1 (simple approach) - columns: round, position, base, specificity, target_mean, background_mean, ...
df_v1 = pd.read_csv(v1_csv)
print(f"✓ Loaded V1 (simple): {len(df_v1)} iterations")
print(f"  Columns: {list(df_v1.columns)[:6]}...")

# Load V2 (similarity-weighted) - columns: iteration, score, improved
df_v2 = pd.read_csv(v2_csv)
print(f"✓ Loaded V2 (weighted): {len(df_v2)} iterations")
print(f"  Columns: {list(df_v2.columns)}")
print()

# Standardize column names for comparison
# V1: 'round' -> 'iteration', 'specificity' -> 'score'
# V2: already has 'iteration', 'score'

# ============================================================================
# Plot 1: V1 Simple Approach Trajectory
# ============================================================================

print("Creating Plot 1: V1 Simple Approach Trajectory...")

fig, ax = plt.subplots(figsize=(12, 6))

# Plot specificity (primary)
ax.plot(df_v1['round'], df_v1['specificity'],
        color='#2E86AB', linewidth=2.5, marker='o', markersize=4,
        label='Specificity (target - bg)')

# Plot target and background on secondary axis
ax2 = ax.twinx()
ax2.plot(df_v1['round'], df_v1['target_mean'],
         color='#28A745', linewidth=1.5, linestyle='--', alpha=0.7,
         label='Target (optic cup)')
ax2.plot(df_v1['round'], df_v1['background_mean'],
         color='#DC3545', linewidth=1.5, linestyle='--', alpha=0.7,
         label='Background (mean)')

ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax.set_ylabel('Specificity Score', fontsize=12, fontweight='bold', color='#2E86AB')
ax2.set_ylabel('Predicted Activity', fontsize=12, fontweight='bold', color='gray')

ax.set_title('V1 Simple Approach: Eye Enhancer Optimization\n(Equal Off-Target Penalization)',
             fontsize=14, fontweight='bold', pad=15)

# Combine legends
lines1, labels1 = ax.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax.legend(lines1 + lines2, labels1 + labels2, loc='lower right', frameon=True, fontsize=10)

ax.grid(True, alpha=0.3, linestyle='--')
ax.set_xlim(0, df_v1['round'].max())

plt.tight_layout()
output_v1 = output_dir / "trajectory_v1_simple.png"
plt.savefig(output_v1, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_v1}")
plt.close()

# ============================================================================
# Plot 2: V2 Similarity-Weighted Trajectory
# ============================================================================

print("Creating Plot 2: V2 Similarity-Weighted Trajectory...")

fig, ax = plt.subplots(figsize=(12, 6))

# Plot similarity-weighted score
ax.plot(df_v2['iteration'], df_v2['score'],
        color='#E85D04', linewidth=2.5, marker='s', markersize=4,
        label='Similarity-Weighted Score')

ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax.set_ylabel('Similarity-Weighted Score', fontsize=12, fontweight='bold', color='#E85D04')

ax.set_title('V2 Similarity-Weighted Approach: Eye Enhancer Optimization\n(Dissimilarity-Based Penalization)',
             fontsize=14, fontweight='bold', pad=15)

ax.legend(loc='lower right', frameon=True, fontsize=10)
ax.grid(True, alpha=0.3, linestyle='--')
ax.set_xlim(0, df_v2['iteration'].max())

plt.tight_layout()
output_v2 = output_dir / "trajectory_v2_weighted.png"
plt.savefig(output_v2, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_v2}")
plt.close()

# ============================================================================
# Plot 3: Dual-Axis Comparison (Both on Same Plot)
# ============================================================================

print("Creating Plot 3: Dual-Axis Comparison...")

fig, ax1 = plt.subplots(figsize=(14, 7))

# V1 specificity on left axis
color1 = '#2E86AB'
ax1.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax1.set_ylabel('V1: Specificity Score', fontsize=12, fontweight='bold', color=color1)
line1 = ax1.plot(df_v1['round'], df_v1['specificity'],
                  color=color1, linewidth=2.5, marker='o', markersize=4,
                  label='V1: Simple (Specificity)')
ax1.tick_params(axis='y', labelcolor=color1)

# V2 similarity-weighted score on right axis
ax2 = ax1.twinx()
color2 = '#E85D04'
ax2.set_ylabel('V2: Similarity-Weighted Score', fontsize=12, fontweight='bold', color=color2)
line2 = ax2.plot(df_v2['iteration'], df_v2['score'],
                  color=color2, linewidth=2.5, marker='s', markersize=4,
                  label='V2: Weighted (Sim-Weighted)')
ax2.tick_params(axis='y', labelcolor=color2)

ax1.set_title('Eye Enhancer Optimization: V1 vs V2 Trajectories\n(Different Loss Functions - Separate Scales)',
              fontsize=14, fontweight='bold', pad=15)

# Combine legends
lines = line1 + line2
labels = [l.get_label() for l in lines]
ax1.legend(lines, labels, loc='lower right', frameon=True, fontsize=11)

ax1.grid(True, alpha=0.3, linestyle='--')
ax1.set_xlim(0, max(df_v1['round'].max(), df_v2['iteration'].max()))

plt.tight_layout()
output_dual = output_dir / "trajectory_dual_axis.png"
plt.savefig(output_dual, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_dual}")
plt.close()

# ============================================================================
# Plot 4: Normalized Comparison (0-1 Scale)
# ============================================================================

print("Creating Plot 4: Normalized Comparison...")

# Normalize both trajectories to 0-1 range for shape comparison
v1_scores = df_v1['specificity'].values
v2_scores = df_v2['score'].values

v1_norm = (v1_scores - v1_scores.min()) / (v1_scores.max() - v1_scores.min())
v2_norm = (v2_scores - v2_scores.min()) / (v2_scores.max() - v2_scores.min())

fig, ax = plt.subplots(figsize=(12, 7))

ax.plot(df_v1['round'], v1_norm,
        color='#2E86AB', linewidth=2.5, marker='o', markersize=4,
        label=f'V1: Simple (final specificity = {v1_scores[-1]:.3f})')
ax.plot(df_v2['iteration'], v2_norm,
        color='#E85D04', linewidth=2.5, marker='s', markersize=4,
        label=f'V2: Weighted (final score = {v2_scores[-1]:.3f})')

ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax.set_ylabel('Normalized Score (0-1)', fontsize=12, fontweight='bold')
ax.set_title('Eye Enhancer Optimization: Normalized Trajectory Comparison\n(Comparing Convergence Shape)',
             fontsize=14, fontweight='bold', pad=15)

ax.legend(loc='lower right', frameon=True, fontsize=11)
ax.grid(True, alpha=0.3, linestyle='--')
ax.set_xlim(0, max(df_v1['round'].max(), df_v2['iteration'].max()))
ax.set_ylim(-0.05, 1.05)

# Add annotations for key points
ax.axhline(y=0.9, color='gray', linestyle=':', alpha=0.5)
ax.text(2, 0.92, '90% of max', fontsize=9, color='gray')

plt.tight_layout()
output_norm = output_dir / "trajectory_normalized_comparison.png"
plt.savefig(output_norm, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_norm}")
plt.close()

# ============================================================================
# Plot 5: Per-Iteration Improvement Rate
# ============================================================================

print("Creating Plot 5: Per-Iteration Improvement Rate...")

# Calculate improvement per iteration
v1_improvements = np.diff(df_v1['specificity'].values)
v2_improvements = np.diff(df_v2['score'].values)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 6))

# V1 improvement rate
ax1.bar(range(1, len(v1_improvements) + 1), v1_improvements,
        color='#2E86AB', alpha=0.7, label='Per-round improvement')
ax1.axhline(y=0, color='black', linewidth=0.5)
ax1.set_xlabel('Round', fontsize=11, fontweight='bold')
ax1.set_ylabel('Improvement (Δ Specificity)', fontsize=11, fontweight='bold')
ax1.set_title('V1 Simple: Per-Round Improvement', fontsize=12, fontweight='bold')
ax1.grid(True, alpha=0.3, axis='y')

# Annotate mean improvement
mean_v1 = np.mean(v1_improvements)
ax1.axhline(y=mean_v1, color='red', linestyle='--', alpha=0.7)
ax1.text(len(v1_improvements) * 0.8, mean_v1 * 1.1, f'Mean: {mean_v1:.4f}', color='red', fontsize=10)

# V2 improvement rate
ax2.bar(range(1, len(v2_improvements) + 1), v2_improvements,
        color='#E85D04', alpha=0.7, label='Per-round improvement')
ax2.axhline(y=0, color='black', linewidth=0.5)
ax2.set_xlabel('Round', fontsize=11, fontweight='bold')
ax2.set_ylabel('Improvement (Δ Score)', fontsize=11, fontweight='bold')
ax2.set_title('V2 Weighted: Per-Round Improvement', fontsize=12, fontweight='bold')
ax2.grid(True, alpha=0.3, axis='y')

# Annotate mean improvement
mean_v2 = np.mean(v2_improvements)
ax2.axhline(y=mean_v2, color='red', linestyle='--', alpha=0.7)
ax2.text(len(v2_improvements) * 0.8, mean_v2 * 1.1, f'Mean: {mean_v2:.4f}', color='red', fontsize=10)

fig.suptitle('Per-Iteration Improvement Analysis', fontsize=14, fontweight='bold', y=1.02)
plt.tight_layout()
output_improve = output_dir / "trajectory_improvement_rate.png"
plt.savefig(output_improve, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_improve}")
plt.close()

print()

# ============================================================================
# Summary Statistics
# ============================================================================

print("=" * 70)
print("TRAJECTORY SUMMARY STATISTICS")
print("=" * 70)
print()

print("V1 (Simple Approach):")
print("-" * 40)
print(f"  Iterations: {len(df_v1)}")
print(f"  Initial specificity: {df_v1['specificity'].iloc[0]:.4f}")
print(f"  Final specificity: {df_v1['specificity'].iloc[-1]:.4f}")
print(f"  Total improvement: {df_v1['specificity'].iloc[-1] - df_v1['specificity'].iloc[0]:.4f}")
print(f"  Mean improvement/round: {np.mean(v1_improvements):.4f}")
print(f"  Initial target activity: {df_v1['target_mean'].iloc[0]:.4f}")
print(f"  Final target activity: {df_v1['target_mean'].iloc[-1]:.4f}")
print()

print("V2 (Similarity-Weighted Approach):")
print("-" * 40)
print(f"  Iterations: {len(df_v2)}")
print(f"  Initial score: {df_v2['score'].iloc[0]:.4f}")
print(f"  Final score: {df_v2['score'].iloc[-1]:.4f}")
print(f"  Total improvement: {df_v2['score'].iloc[-1] - df_v2['score'].iloc[0]:.4f}")
print(f"  Mean improvement/round: {np.mean(v2_improvements):.4f}")
print()

print("=" * 70)
print("KEY OBSERVATIONS")
print("=" * 70)
print()

# Check convergence patterns
v1_plateau = np.where(v1_improvements < 0.01)[0]
v2_plateau = np.where(v2_improvements < 0.01)[0]

print("Convergence Analysis:")
print(f"  V1: First plateau (Δ < 0.01) at round {v1_plateau[0]+1 if len(v1_plateau) > 0 else 'Never'}")
print(f"  V2: First plateau (Δ < 0.01) at round {v2_plateau[0]+1 if len(v2_plateau) > 0 else 'Never'}")
print()

# 90% of max reached
v1_90 = np.where(v1_norm >= 0.9)[0]
v2_90 = np.where(v2_norm >= 0.9)[0]
print("90% of Maximum Reached:")
print(f"  V1: Round {df_v1['round'].iloc[v1_90[0]] if len(v1_90) > 0 else 'Never'}")
print(f"  V2: Round {df_v2['iteration'].iloc[v2_90[0]] if len(v2_90) > 0 else 'Never'}")
print()

print("✓ Trajectory comparison complete!")
print(f"✓ Generated 5 figures in {output_dir}")
print()
