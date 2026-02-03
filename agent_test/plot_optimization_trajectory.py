"""
Plot optimization trajectory for AgenticCRE sequence design.

This script runs a quick optimization and plots:
1. Specificity score over rounds
2. Target mean vs Background mean over rounds

Usage:
    python plot_optimization_trajectory.py
"""
import os
import sys
from datetime import datetime
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

# =============================================================================
# CACHE DIRECTORY FIX
# =============================================================================
CACHE_BASE = "/hpc/mydata/yang-joon.kim/cache/genomepy"
os.makedirs(CACHE_BASE, exist_ok=True)

run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
cache_dir = os.path.join(CACHE_BASE, f"run_{run_id}")
os.makedirs(cache_dir, exist_ok=True)

os.environ["XDG_CACHE_HOME"] = cache_dir
print(f"Using cache directory: {cache_dir}")

# Set checkpoint dir
if "DECIMA_CHECKPOINT_DIR" not in os.environ:
    os.environ["DECIMA_CHECKPOINT_DIR"] = "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# =============================================================================
# RUN OPTIMIZATION
# =============================================================================
from agenticcre.sdk.tools.decima_tools import decima_optimize

print("=" * 70)
print("RUNNING OPTIMIZATION FOR TRAJECTORY PLOT")
print("=" * 70)

# Run optimization with moderate iterations
result = decima_optimize(
    target_celltype="myotome",
    timepoint="16hpf",
    element_length=200,
    max_iterations=30,  # Fewer iterations for quick test
    verbose=True
)

print(f"\nOptimization complete!")
print(f"Final specificity: {result['best_score']:.4f}")
print(f"Iterations: {result['num_iterations']}")

# =============================================================================
# PLOT TRAJECTORY
# =============================================================================
if result.get('history') is None:
    print("ERROR: No history returned from optimization")
    sys.exit(1)

history = pd.DataFrame(result['history'])
print(f"\nHistory shape: {history.shape}")
print(f"Columns: {history.columns.tolist()}")

# Create figure with 2 subplots
fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Plot 1: Specificity over rounds
ax1 = axes[0]
ax1.plot(history['round'], history['specificity'], 'b-o', linewidth=2, markersize=4, label='Specificity')
ax1.axhline(y=result['start_score'], color='gray', linestyle='--', label=f'Start score ({result["start_score"]:.4f})')
ax1.set_xlabel('Optimization Round', fontsize=12)
ax1.set_ylabel('Specificity Score (target - background)', fontsize=12)
ax1.set_title('Specificity Score Over Optimization', fontsize=14)
ax1.legend()
ax1.grid(True, alpha=0.3)

# Plot 2: Target vs Background mean
ax2 = axes[1]
ax2.plot(history['round'], history['target_mean'], 'g-o', linewidth=2, markersize=4, label='Target (myotome)')
ax2.plot(history['round'], history['background_mean'], 'r-o', linewidth=2, markersize=4, label='Background (other cell types)')
ax2.fill_between(history['round'], history['background_mean'], history['target_mean'],
                  alpha=0.3, color='green', label='Specificity gap')
ax2.set_xlabel('Optimization Round', fontsize=12)
ax2.set_ylabel('Mean Predicted Activity', fontsize=12)
ax2.set_title('Target vs Background Activity Over Optimization', fontsize=14)
ax2.legend()
ax2.grid(True, alpha=0.3)

plt.tight_layout()

# Save figure
output_dir = os.path.join(os.path.dirname(__file__), 'figures')
os.makedirs(output_dir, exist_ok=True)
output_path = os.path.join(output_dir, f'optimization_trajectory_{run_id}.png')
plt.savefig(output_path, dpi=150, bbox_inches='tight')
print(f"\nFigure saved to: {output_path}")

# Also save as PDF
pdf_path = output_path.replace('.png', '.pdf')
plt.savefig(pdf_path, bbox_inches='tight')
print(f"PDF saved to: {pdf_path}")

# Save history to CSV
csv_path = os.path.join(output_dir, f'optimization_history_{run_id}.csv')
history.to_csv(csv_path, index=False)
print(f"History CSV saved to: {csv_path}")

plt.show()

print("\n" + "=" * 70)
print("SUMMARY")
print("=" * 70)
print(f"Target cell type: myotome")
print(f"Timepoint: 16hpf")
print(f"Sequence length: 200 bp")
print(f"Start specificity: {result['start_score']:.4f}")
print(f"Final specificity: {result['best_score']:.4f}")
print(f"Improvement: {result['improvement']:.4f} ({result['improvement']/result['start_score']*100:.1f}%)")
print(f"Iterations: {result['num_iterations']}")
print(f"Converged early: {result['converged']}")
