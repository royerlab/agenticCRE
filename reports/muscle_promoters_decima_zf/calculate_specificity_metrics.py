#!/usr/bin/env python3
"""
Calculate comprehensive specificity metrics for muscle enhancer optimization.

Quantifies both dynamic range and signal-to-noise (contrast) across optimization.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from scipy.stats import entropy

print("=" * 70)
print("CALCULATING SPECIFICITY METRICS")
print("=" * 70)
print()

# ============================================================================
# Load data
# ============================================================================

data_dir = Path(__file__).parent

# Per-round trajectories for selected cell types
trajectory_df = pd.read_csv(data_dir / "celltype_trajectories_per_round.csv")

# All cell types (16hpf)
celltype_df = pd.read_csv(data_dir / "celltype_activities_16hpf.csv")

print(f"Loaded trajectory data: {len(trajectory_df)} rounds")
print(f"Loaded cell type data: {len(celltype_df)} cell types at 16hpf")
print()

# ============================================================================
# Define helper functions for metrics
# ============================================================================

def calculate_gini_coefficient(activities):
    """
    Calculate Gini coefficient - measure of inequality.
    1 = perfect inequality (one value dominates)
    0 = perfect equality (all values same)
    """
    activities = np.array(activities)
    activities = activities[activities > 0]  # Remove zeros
    if len(activities) == 0:
        return 0

    activities = np.sort(activities)
    n = len(activities)
    index = np.arange(1, n + 1)
    return (2 * np.sum(index * activities)) / (n * np.sum(activities)) - (n + 1) / n

def calculate_shannon_entropy(activities):
    """
    Calculate Shannon entropy - measure of uncertainty.
    Lower entropy = more specific (activity concentrated in fewer cell types)
    """
    activities = np.array(activities)
    activities = activities[activities > 0]
    if len(activities) == 0 or np.sum(activities) == 0:
        return 0

    # Normalize to probabilities
    probs = activities / np.sum(activities)
    return entropy(probs)

def calculate_metrics_for_round(round_data, all_celltype_data=None):
    """Calculate all specificity metrics for a single round."""
    target_col = 'myotome'

    # Get target and background values
    target_val = round_data[target_col]
    background_cols = [col for col in round_data.index if col not in ['round', target_col]]
    background_vals = round_data[background_cols].values

    # If we have all cell type data, use that for more comprehensive metrics
    if all_celltype_data is not None:
        all_activities = all_celltype_data.values
        all_non_target = all_activities[all_celltype_data.index != target_col]
    else:
        all_activities = np.concatenate([[target_val], background_vals])
        all_non_target = background_vals

    # Calculate statistics
    bg_mean = np.mean(background_vals)
    bg_std = np.std(background_vals)
    bg_max = np.max(background_vals)

    metrics = {}

    # ========== DYNAMIC RANGE METRICS ==========
    metrics['fold_enrichment'] = target_val / (bg_mean + 1e-10)
    metrics['log2_fold_change'] = np.log2(target_val / (bg_mean + 1e-10))
    metrics['activity_span'] = np.max(all_activities) - np.min(all_activities)
    metrics['dynamic_range_db'] = 20 * np.log10(target_val / (bg_mean + 1e-10))

    # ========== SIGNAL-TO-NOISE METRICS ==========
    metrics['snr_classic'] = target_val / (bg_std + 1e-10)
    metrics['contrast_to_noise'] = (target_val - bg_mean) / (bg_std + 1e-10)
    metrics['z_score'] = (target_val - bg_mean) / (bg_std + 1e-10)
    metrics['cv_background'] = bg_std / (bg_mean + 1e-10)  # Lower = better

    # ========== SELECTIVITY METRICS ==========
    metrics['specificity_index'] = target_val / (target_val + np.sum(background_vals) + 1e-10)

    # Top 3 non-target
    top3_sum = np.sum(np.sort(background_vals)[-3:])
    metrics['selectivity_top3'] = target_val / (top3_sum + 1e-10)

    # Target vs max background
    metrics['separation_from_max_bg'] = target_val - bg_max

    # Gini coefficient (higher = more specific)
    metrics['gini_coefficient'] = calculate_gini_coefficient(all_activities)

    # Shannon entropy (lower = more specific)
    metrics['shannon_entropy'] = calculate_shannon_entropy(all_activities)
    metrics['normalized_entropy'] = metrics['shannon_entropy'] / np.log(len(all_activities))

    return metrics

# ============================================================================
# Calculate metrics for each round
# ============================================================================

print("Calculating metrics for all optimization rounds...")
print()

results = []

for idx, row in trajectory_df.iterrows():
    round_num = row['round']

    metrics = calculate_metrics_for_round(row)
    metrics['round'] = round_num

    results.append(metrics)

# Create DataFrame
metrics_df = pd.DataFrame(results)

# Reorder columns
col_order = ['round',
             # Dynamic range
             'fold_enrichment', 'log2_fold_change', 'activity_span', 'dynamic_range_db',
             # SNR
             'snr_classic', 'contrast_to_noise', 'z_score', 'cv_background',
             # Selectivity
             'specificity_index', 'selectivity_top3', 'separation_from_max_bg',
             'gini_coefficient', 'shannon_entropy', 'normalized_entropy']
metrics_df = metrics_df[col_order]

# Save to CSV
output_csv = data_dir / "specificity_metrics_per_round.csv"
metrics_df.to_csv(output_csv, index=False)
print(f"✓ Saved metrics: {output_csv}")
print()

# ============================================================================
# Summary statistics
# ============================================================================

print("=" * 70)
print("SPECIFICITY METRICS SUMMARY")
print("=" * 70)
print()

start_metrics = metrics_df.iloc[0]
final_metrics = metrics_df.iloc[-1]

def print_metric_comparison(metric_name, description, unit='', lower_better=False):
    """Print start vs final comparison for a metric."""
    start_val = start_metrics[metric_name]
    final_val = final_metrics[metric_name]

    if lower_better:
        improvement = start_val / (final_val + 1e-10)
        direction = "↓"
    else:
        improvement = final_val / (start_val + 1e-10)
        direction = "↑"

    print(f"{description}")
    print(f"  Start:  {start_val:8.3f} {unit}")
    print(f"  Final:  {final_val:8.3f} {unit}")
    print(f"  Change: {improvement:8.1f}x {direction}")
    print()

print("DYNAMIC RANGE METRICS")
print("-" * 70)
print_metric_comparison('fold_enrichment', 'Fold Enrichment (target/background)', 'fold')
print_metric_comparison('log2_fold_change', 'Log2 Fold Change', 'log2')
print_metric_comparison('activity_span', 'Activity Span (max - min)', 'units')
print_metric_comparison('dynamic_range_db', 'Dynamic Range', 'dB')

print("SIGNAL-TO-NOISE (CONTRAST) METRICS")
print("-" * 70)
print_metric_comparison('snr_classic', 'Signal-to-Noise Ratio', '')
print_metric_comparison('contrast_to_noise', 'Contrast-to-Noise Ratio', '')
print_metric_comparison('z_score', 'Z-Score (std. deviations)', 'σ')
print_metric_comparison('cv_background', 'Background CV (lower=better)', '', lower_better=True)

print("SELECTIVITY METRICS")
print("-" * 70)
print_metric_comparison('specificity_index', 'Specificity Index (0-1)', '')
print_metric_comparison('selectivity_top3', 'Selectivity vs Top 3', 'fold')
print_metric_comparison('separation_from_max_bg', 'Separation from Max Background', 'units')
print_metric_comparison('gini_coefficient', 'Gini Coefficient (0-1, higher=better)', '')
print_metric_comparison('shannon_entropy', 'Shannon Entropy (lower=better)', 'nats', lower_better=True)
print_metric_comparison('normalized_entropy', 'Normalized Entropy (lower=better)', '', lower_better=True)

# ============================================================================
# Key insights
# ============================================================================

print("=" * 70)
print("KEY INSIGHTS")
print("=" * 70)
print()

print("Most improved metrics:")
improvements = {}
for col in metrics_df.columns:
    if col == 'round':
        continue

    start_val = start_metrics[col]
    final_val = final_metrics[col]

    # Handle metrics where lower is better
    if col in ['cv_background', 'shannon_entropy', 'normalized_entropy']:
        improvement = start_val / (final_val + 1e-10)
    else:
        improvement = final_val / (start_val + 1e-10)

    improvements[col] = improvement

# Sort by improvement
top_metrics = sorted(improvements.items(), key=lambda x: x[1], reverse=True)[:5]

for idx, (metric, improvement) in enumerate(top_metrics, 1):
    print(f"{idx}. {metric:30s}: {improvement:.1f}x improvement")

print()
print("=" * 70)
print("CALCULATION COMPLETE")
print("=" * 70)
print()
print(f"Generated: {output_csv.name}")
print()
print("Run visualize_specificity_metrics.py to create plots")
