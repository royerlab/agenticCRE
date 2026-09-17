#!/usr/bin/env python3
"""
Extract trajectory data from the baseline's evolved promoter CSV.

Parses the baseline run's directed evolution results to extract:
- Round number
- Target activity (myotome)
- Background activity (mean of off-targets)
- Specificity (target - background)

Input:
  - the baseline's evolved_promoter_HumanBorzoi_rep0_seed42_myotome_16hpf_simple.csv

Output:
  - reports/baseline_analysis/trajectories_extracted.csv

Usage:
  python scripts/extract_baseline_trajectories.py
"""

import sys
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import pandas as pd
import numpy as np

print("=" * 70)
print("EXTRACTING BASELINE TRAJECTORY DATA")
print("=" * 70)
print()

# ============================================================================
# Configuration
# ============================================================================

# Input file (the baseline's data)
baseline_file = Path("/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/design/"
                    "evolved_promoters_bg_mean_16hpf_20250611/"
                    "evolved_promoter_HumanBorzoi_rep0_seed42_myotome_16hpf_simple.csv")

# Output directory
output_dir = repo_root / "reports" / "baseline_analysis"
output_dir.mkdir(exist_ok=True, parents=True)

output_file = output_dir / "trajectories_extracted.csv"

print("Configuration:")
print(f"  Input: {baseline_file}")
print(f"  Output: {output_file}")
print()

# ============================================================================
# Load and Parse Data
# ============================================================================

print("Loading the baseline's trajectory data...")
df = pd.read_csv(baseline_file)

print(f"✓ Loaded {len(df)} rounds")
print(f"  Columns: {list(df.columns)}")
print()

# ============================================================================
# Extract Key Metrics
# ============================================================================

print("Extracting metrics...")

# Keep only relevant columns
trajectory = df[['Round', 'Specificity', 'Target_Mean', 'Background_Mean']].copy()

# Rename for consistency with your data format
trajectory.columns = ['round', 'specificity', 'target_activity', 'background_activity']

# Add derived metrics
trajectory['fold_change'] = trajectory['target_activity'] / trajectory['target_activity'].iloc[0]

print(f"✓ Extracted {len(trajectory)} rounds")
print()

# ============================================================================
# Summary Statistics
# ============================================================================

print("Summary Statistics:")
print("-" * 70)
print(f"Initial State (Round 1):")
print(f"  Target activity: {trajectory['target_activity'].iloc[0]:.4f}")
print(f"  Background activity: {trajectory['background_activity'].iloc[0]:.4f}")
print(f"  Specificity: {trajectory['specificity'].iloc[0]:.4f}")
print()
print(f"Final State (Round {len(trajectory)}):")
print(f"  Target activity: {trajectory['target_activity'].iloc[-1]:.4f}")
print(f"  Background activity: {trajectory['background_activity'].iloc[-1]:.4f}")
print(f"  Specificity: {trajectory['specificity'].iloc[-1]:.4f}")
print()
print(f"Improvement:")
print(f"  Fold change: {trajectory['fold_change'].iloc[-1]:.1f}×")
print(f"  Specificity gain: {trajectory['specificity'].iloc[-1] - trajectory['specificity'].iloc[0]:.4f}")
print("-" * 70)
print()

# ============================================================================
# Save Results
# ============================================================================

print(f"Saving to {output_file}...")
trajectory.to_csv(output_file, index=False)
print("✓ Saved trajectory data")
print()

# ============================================================================
# Preview
# ============================================================================

print("Preview (first 5 and last 5 rounds):")
print()
print("First 5 rounds:")
print(trajectory.head(5).to_string(index=False))
print()
print("Last 5 rounds:")
print(trajectory.tail(5).to_string(index=False))
print()

print("=" * 70)
print("✓ EXTRACTION COMPLETE")
print("=" * 70)
print()
print(f"Output saved to: {output_file}")
print()
