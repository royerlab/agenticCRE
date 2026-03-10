#!/usr/bin/env python3
"""
Compute quantitative specificity metrics comparing simple vs similarity-weighted approaches.

Metrics:
1. Selectivity Index (SI): target / mean(off-targets)
2. Fold-Change Selectivity (FCS): target_FC / mean(offtarget_FC)
3. Similarity-Weighted Specificity Score (SWSS): Uses dissimilarity weights
4. Correlation: Similarity vs Activity
5. Dissimilar Off-Target Suppression: brain activity ratio

Output:
- Metrics summary table
- Comparison figure
- Text report
"""

import sys
from pathlib import Path

repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.stats import pearsonr

print("=" * 70)
print("COMPUTING SPECIFICITY METRICS")
print("=" * 70)
print()

# ============================================================================
# Configuration
# ============================================================================

# File paths
simple_csv = repo_root / "reports" / "muscle_promoters_decima_zf" / "celltype_activities_16hpf.csv"
similarity_csv_final = repo_root / "reports" / "muscle_promoters_similarity_weighted" / "celltype_trajectories_per_round.csv"
similarity_matrix_path = repo_root / "data" / "similarities" / "expression_pearson.csv"

output_dir = repo_root / "reports" / "figures"
output_dir.mkdir(exist_ok=True, parents=True)

output_fig = output_dir / "specificity_metrics_comparison.png"
output_txt = repo_root / "reports" / "specificity_metrics_summary.txt"

print("Configuration:")
print(f"  Simple approach: {simple_csv}")
print(f"  Similarity-weighted: {similarity_csv_final}")
print(f"  Similarity matrix: {similarity_matrix_path}")
print(f"  Output figure: {output_fig}")
print(f"  Output report: {output_txt}")
print()

# ============================================================================
# Load Data
# ============================================================================

print("Loading data...")

# Simple approach
df_simple = pd.read_csv(simple_csv)
print(f"✓ Simple approach: {len(df_simple)} celltypes")

# Similarity-weighted (use final round)
df_sim_traj = pd.read_csv(similarity_csv_final)
# Extract final round (last row)
df_sim_final = df_sim_traj.iloc[-1].to_dict()
print(f"✓ Similarity-weighted: {len(df_sim_traj.columns)-1} celltypes, final round: {df_sim_final['round']}")

# Similarity matrix
df_similarity = pd.read_csv(similarity_matrix_path, index_col=0)
print(f"✓ Similarity matrix: {df_similarity.shape}")

print()

# ============================================================================
# Prepare Data Structures
# ============================================================================

print("Preparing data...")

# Target celltype
TARGET = "myotome"

# Common celltypes between both approaches
common_celltypes = []
for col in df_sim_traj.columns:
    if col != 'round':
        # Convert underscore back to space for matching
        ct_name = col.replace('_', ' ')
        if ct_name in df_simple['zebrafish_anatomy_ontology_class_fine'].values:
            common_celltypes.append(ct_name)

print(f"✓ Found {len(common_celltypes)} common celltypes")

# Extract activities for both approaches
simple_activities = {}
similarity_activities = {}

for ct in common_celltypes:
    # Simple approach
    row = df_simple[df_simple['zebrafish_anatomy_ontology_class_fine'] == ct]
    if len(row) > 0:
        simple_activities[ct] = {
            'start': float(row['start_activity'].values[0]),
            'final': float(row['final_activity'].values[0]),
            'fold_change': float(row['fold_change'].values[0])
        }

    # Similarity-weighted approach
    col_name = ct.replace(' ', '_')
    if col_name in df_sim_traj.columns:
        similarity_activities[ct] = {
            'start': float(df_sim_traj[col_name].iloc[0]),
            'final': float(df_sim_traj[col_name].iloc[-1]),
            'fold_change': float(df_sim_traj[col_name].iloc[-1]) / float(df_sim_traj[col_name].iloc[0])
        }

print(f"✓ Extracted activities for {len(simple_activities)} celltypes")
print()

# ============================================================================
# Metric 1: Selectivity Index (SI)
# ============================================================================

print("Computing Metric 1: Selectivity Index...")

def compute_selectivity_index(activities, target_ct):
    """SI = target_activity / mean(offtarget_activities)"""
    target_final = activities[target_ct]['final']
    offtarget_finals = [activities[ct]['final'] for ct in activities if ct != target_ct]
    mean_offtarget = np.mean(offtarget_finals)
    return target_final / mean_offtarget if mean_offtarget > 0 else np.inf

SI_simple = compute_selectivity_index(simple_activities, TARGET)
SI_similarity = compute_selectivity_index(similarity_activities, TARGET)

print(f"  Simple approach:        SI = {SI_simple:.2f}")
print(f"  Similarity-weighted:    SI = {SI_similarity:.2f}")
print(f"  Improvement:            {((SI_similarity - SI_simple) / SI_simple * 100):+.1f}%")
print()

# ============================================================================
# Metric 2: Fold-Change Selectivity (FCS)
# ============================================================================

print("Computing Metric 2: Fold-Change Selectivity...")

def compute_fcs(activities, target_ct):
    """FCS = target_fold_change / mean(offtarget_fold_changes)"""
    target_fc = activities[target_ct]['fold_change']
    offtarget_fcs = [activities[ct]['fold_change'] for ct in activities if ct != target_ct]
    mean_offtarget_fc = np.mean(offtarget_fcs)
    return target_fc / mean_offtarget_fc if mean_offtarget_fc > 0 else np.inf

FCS_simple = compute_fcs(simple_activities, TARGET)
FCS_similarity = compute_fcs(similarity_activities, TARGET)

print(f"  Simple approach:        FCS = {FCS_simple:.2f}")
print(f"  Similarity-weighted:    FCS = {FCS_similarity:.2f}")
print(f"  Improvement:            {((FCS_similarity - FCS_simple) / FCS_simple * 100):+.1f}%")
print()

# ============================================================================
# Metric 3: Similarity-Weighted Specificity Score (SWSS)
# ============================================================================

print("Computing Metric 3: Similarity-Weighted Specificity Score...")

def compute_swss(activities, target_ct, similarity_matrix, power=2.0):
    """
    SWSS = target_activity - weighted_mean(offtarget_activities)
    where weights = (1 - similarity)^power
    """
    target_final = activities[target_ct]['final']

    # Compute weighted off-target activity
    weighted_activities = []
    weights = []

    for ct in activities:
        if ct == target_ct:
            continue

        # Get similarity to target
        if target_ct in similarity_matrix.index and ct in similarity_matrix.columns:
            sim = similarity_matrix.loc[target_ct, ct]
        elif ct in similarity_matrix.index and target_ct in similarity_matrix.columns:
            sim = similarity_matrix.loc[ct, target_ct]
        else:
            sim = 0.5  # Default similarity

        # Compute dissimilarity weight
        dissimilarity = 1.0 - sim
        weight = dissimilarity ** power

        weights.append(weight)
        weighted_activities.append(activities[ct]['final'] * weight)

    if sum(weights) > 0:
        weighted_mean_offtarget = sum(weighted_activities) / sum(weights)
    else:
        weighted_mean_offtarget = np.mean([activities[ct]['final'] for ct in activities if ct != target_ct])

    swss = target_final - weighted_mean_offtarget
    return swss

SWSS_simple = compute_swss(simple_activities, TARGET, df_similarity)
SWSS_similarity = compute_swss(similarity_activities, TARGET, df_similarity)

print(f"  Simple approach:        SWSS = {SWSS_simple:.4f}")
print(f"  Similarity-weighted:    SWSS = {SWSS_similarity:.4f}")
print(f"  Improvement:            {((SWSS_similarity - SWSS_simple) / abs(SWSS_simple) * 100):+.1f}%")
print()

# ============================================================================
# Metric 4: Correlation (Similarity vs Activity)
# ============================================================================

print("Computing Metric 4: Correlation between Similarity and Activity...")

def compute_similarity_activity_correlation(activities, target_ct, similarity_matrix):
    """Compute Pearson correlation between similarity to target and final activity"""
    similarities = []
    final_activities = []

    for ct in activities:
        if ct == target_ct:
            continue

        # Get similarity to target
        if target_ct in similarity_matrix.index and ct in similarity_matrix.columns:
            sim = similarity_matrix.loc[target_ct, ct]
        elif ct in similarity_matrix.index and target_ct in similarity_matrix.columns:
            sim = similarity_matrix.loc[ct, target_ct]
        else:
            continue  # Skip if no similarity data

        similarities.append(sim)
        final_activities.append(activities[ct]['final'])

    if len(similarities) > 2:
        r, p = pearsonr(similarities, final_activities)
        return r, p
    else:
        return 0.0, 1.0

corr_simple, p_simple = compute_similarity_activity_correlation(simple_activities, TARGET, df_similarity)
corr_similarity, p_similarity = compute_similarity_activity_correlation(similarity_activities, TARGET, df_similarity)

print(f"  Simple approach:        r = {corr_simple:.3f} (p = {p_simple:.3e})")
print(f"  Similarity-weighted:    r = {corr_similarity:.3f} (p = {p_similarity:.3e})")
print(f"  Expected: Similarity-weighted should have POSITIVE correlation")
print(f"  Result: {'✓ CORRECT' if corr_similarity > corr_simple else '✗ UNEXPECTED'}")
print()

# ============================================================================
# Metric 5: Dissimilar Off-Target Suppression
# ============================================================================

print("Computing Metric 5: Dissimilar Off-Target Suppression (Brain)...")

if 'brain' in simple_activities and 'brain' in similarity_activities:
    brain_simple = simple_activities['brain']['final']
    brain_similarity = similarity_activities['brain']['final']
    brain_ratio = brain_similarity / brain_simple if brain_simple > 0 else np.inf

    print(f"  Brain activity (simple):            {brain_simple:.4f}")
    print(f"  Brain activity (similarity-weighted): {brain_similarity:.4f}")
    print(f"  Ratio (sim-weighted / simple):      {brain_ratio:.3f}")
    print(f"  Expected: Ratio < 1.0 (better suppression)")
    print(f"  Result: {'✓ BETTER' if brain_ratio < 1.0 else '✗ WORSE'}")
else:
    brain_ratio = np.nan
    print("  Brain data not available in both approaches")

print()

# ============================================================================
# Create Summary Figure
# ============================================================================

print("Creating comparison figure...")

fig, axes = plt.subplots(2, 3, figsize=(18, 12))
fig.suptitle('Specificity Metrics Comparison: Simple vs Similarity-Weighted',
             fontsize=18, fontweight='bold', y=0.98)

# Metric 1: Selectivity Index
ax = axes[0, 0]
metrics = ['Simple', 'Similarity-\nWeighted']
values = [SI_simple, SI_similarity]
bars = ax.bar(metrics, values, color=['#3498DB', '#E74C3C'], alpha=0.7, edgecolor='black')
ax.set_ylabel('Selectivity Index', fontsize=12, fontweight='bold')
ax.set_title('Selectivity Index (SI)\nTarget / Mean(Off-Targets)', fontsize=13, fontweight='bold')
ax.grid(axis='y', alpha=0.3)
for bar, val in zip(bars, values):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
            f'{val:.2f}', ha='center', fontsize=11, fontweight='bold')

# Metric 2: Fold-Change Selectivity
ax = axes[0, 1]
values = [FCS_simple, FCS_similarity]
bars = ax.bar(metrics, values, color=['#3498DB', '#E74C3C'], alpha=0.7, edgecolor='black')
ax.set_ylabel('Fold-Change Selectivity', fontsize=12, fontweight='bold')
ax.set_title('Fold-Change Selectivity (FCS)\nTarget FC / Mean(Off-Target FC)', fontsize=13, fontweight='bold')
ax.grid(axis='y', alpha=0.3)
for bar, val in zip(bars, values):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.05,
            f'{val:.2f}', ha='center', fontsize=11, fontweight='bold')

# Metric 3: SWSS
ax = axes[0, 2]
values = [SWSS_simple, SWSS_similarity]
bars = ax.bar(metrics, values, color=['#3498DB', '#E74C3C'], alpha=0.7, edgecolor='black')
ax.set_ylabel('SWSS', fontsize=12, fontweight='bold')
ax.set_title('Similarity-Weighted\nSpecificity Score (SWSS)', fontsize=13, fontweight='bold')
ax.grid(axis='y', alpha=0.3)
for bar, val in zip(bars, values):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.05,
            f'{val:.2f}', ha='center', fontsize=11, fontweight='bold')

# Metric 4: Correlation
ax = axes[1, 0]
values = [corr_simple, corr_similarity]
colors = ['#3498DB' if v < 0.5 else '#2ECC71' for v in values]
bars = ax.bar(metrics, values, color=colors, alpha=0.7, edgecolor='black')
ax.set_ylabel('Pearson r', fontsize=12, fontweight='bold')
ax.set_title('Similarity-Activity Correlation\n(Positive = Similar Tissues Have Higher Activity)', fontsize=13, fontweight='bold')
ax.grid(axis='y', alpha=0.3)
ax.axhline(y=0, color='black', linestyle='--', linewidth=1)
for bar, val in zip(bars, values):
    y_pos = val + 0.02 if val > 0 else val - 0.02
    ax.text(bar.get_x() + bar.get_width()/2, y_pos,
            f'{val:.3f}', ha='center', fontsize=11, fontweight='bold')

# Metric 5: Brain Suppression
ax = axes[1, 1]
if not np.isnan(brain_ratio):
    values = [1.0, brain_ratio]
    colors = ['#95A5A6', '#2ECC71' if brain_ratio < 1.0 else '#E74C3C']
    bars = ax.bar(metrics, values, color=colors, alpha=0.7, edgecolor='black')
    ax.set_ylabel('Brain Activity Ratio', fontsize=12, fontweight='bold')
    ax.set_title('Brain Suppression\n(< 1.0 = Better)', fontsize=13, fontweight='bold')
    ax.grid(axis='y', alpha=0.3)
    ax.axhline(y=1.0, color='black', linestyle='--', linewidth=1.5)
    for bar, val in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width()/2, val + 0.02,
                f'{val:.3f}', ha='center', fontsize=11, fontweight='bold')
else:
    ax.text(0.5, 0.5, 'Data Not Available', ha='center', va='center',
            transform=ax.transAxes, fontsize=14)
    ax.set_title('Brain Suppression', fontsize=13, fontweight='bold')

# Summary table
ax = axes[1, 2]
ax.axis('off')

summary_data = [
    ['Metric', 'Simple', 'Sim-Weighted', 'Better?'],
    ['─' * 40] * 4,
    ['SI', f'{SI_simple:.2f}', f'{SI_similarity:.2f}', '✓' if SI_similarity > SI_simple else '✗'],
    ['FCS', f'{FCS_simple:.2f}', f'{FCS_similarity:.2f}', '✓' if FCS_similarity > FCS_simple else '✗'],
    ['SWSS', f'{SWSS_simple:.2f}', f'{SWSS_similarity:.2f}', '✓' if SWSS_similarity > SWSS_simple else '✗'],
    ['Corr (r)', f'{corr_simple:.3f}', f'{corr_similarity:.3f}', '✓' if corr_similarity > 0.5 else '?'],
    ['Brain Ratio', '1.000', f'{brain_ratio:.3f}' if not np.isnan(brain_ratio) else 'N/A',
     '✓' if not np.isnan(brain_ratio) and brain_ratio < 1.0 else '?'],
]

table = ax.table(cellText=summary_data, loc='center', cellLoc='center',
                colWidths=[0.3, 0.2, 0.25, 0.15])
table.auto_set_font_size(False)
table.set_fontsize(10)
table.scale(1, 2.5)

# Style header
for i in range(4):
    table[(0, i)].set_facecolor('#34495E')
    table[(0, i)].set_text_props(weight='bold', color='white')

ax.set_title('Summary', fontsize=13, fontweight='bold')

plt.tight_layout()
plt.savefig(output_fig, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_fig}")
print()

# ============================================================================
# Save Text Report
# ============================================================================

print("Saving text report...")

with open(output_txt, 'w') as f:
    f.write("=" * 70 + "\n")
    f.write("SPECIFICITY METRICS COMPARISON\n")
    f.write("=" * 70 + "\n\n")

    f.write("Approaches:\n")
    f.write("  1. Simple: Equal off-target penalization\n")
    f.write("  2. Similarity-Weighted: Dissimilarity-based penalization\n\n")

    f.write("-" * 70 + "\n")
    f.write("METRIC 1: Selectivity Index (SI)\n")
    f.write("-" * 70 + "\n")
    f.write(f"  Simple approach:        {SI_simple:.2f}\n")
    f.write(f"  Similarity-weighted:    {SI_similarity:.2f}\n")
    f.write(f"  Improvement:            {((SI_similarity - SI_simple) / SI_simple * 100):+.1f}%\n\n")

    f.write("-" * 70 + "\n")
    f.write("METRIC 2: Fold-Change Selectivity (FCS)\n")
    f.write("-" * 70 + "\n")
    f.write(f"  Simple approach:        {FCS_simple:.2f}\n")
    f.write(f"  Similarity-weighted:    {FCS_similarity:.2f}\n")
    f.write(f"  Improvement:            {((FCS_similarity - FCS_simple) / FCS_simple * 100):+.1f}%\n\n")

    f.write("-" * 70 + "\n")
    f.write("METRIC 3: Similarity-Weighted Specificity Score (SWSS)\n")
    f.write("-" * 70 + "\n")
    f.write(f"  Simple approach:        {SWSS_simple:.4f}\n")
    f.write(f"  Similarity-weighted:    {SWSS_similarity:.4f}\n")
    f.write(f"  Improvement:            {((SWSS_similarity - SWSS_simple) / abs(SWSS_simple) * 100):+.1f}%\n\n")

    f.write("-" * 70 + "\n")
    f.write("METRIC 4: Similarity-Activity Correlation\n")
    f.write("-" * 70 + "\n")
    f.write(f"  Simple approach:        r = {corr_simple:.3f} (p = {p_simple:.3e})\n")
    f.write(f"  Similarity-weighted:    r = {corr_similarity:.3f} (p = {p_similarity:.3e})\n")
    f.write(f"  Interpretation:         {'✓ Positive correlation (similar tissues have higher activity)' if corr_similarity > 0.5 else '? Weak/negative correlation'}\n\n")

    f.write("-" * 70 + "\n")
    f.write("METRIC 5: Dissimilar Off-Target Suppression (Brain)\n")
    f.write("-" * 70 + "\n")
    if not np.isnan(brain_ratio):
        f.write(f"  Brain activity (simple):            {brain_simple:.4f}\n")
        f.write(f"  Brain activity (similarity-weighted): {brain_similarity:.4f}\n")
        f.write(f"  Ratio (sim-weighted / simple):      {brain_ratio:.3f}\n")
        f.write(f"  Interpretation:                     {'✓ Better suppression (< 1.0)' if brain_ratio < 1.0 else '✗ Worse suppression (> 1.0)'}\n\n")
    else:
        f.write("  Data not available\n\n")

    f.write("=" * 70 + "\n")
    f.write("CONCLUSION\n")
    f.write("=" * 70 + "\n\n")

    better_count = sum([
        SI_similarity > SI_simple,
        FCS_similarity > FCS_simple,
        SWSS_similarity > SWSS_simple,
        corr_similarity > 0.5,
        not np.isnan(brain_ratio) and brain_ratio < 1.0
    ])

    f.write(f"Similarity-weighted approach performs better in {better_count}/5 metrics.\n\n")

    if corr_similarity > 0.5:
        f.write("✓ KEY FINDING: Similarity-weighted approach shows POSITIVE correlation\n")
        f.write("  between celltype similarity and final activity, demonstrating that\n")
        f.write("  the approach correctly allows activity in related tissues while\n")
        f.write("  suppressing dissimilar tissues.\n")

print(f"✓ Saved: {output_txt}")
print()

print("=" * 70)
print("METRICS COMPUTATION COMPLETE")
print("=" * 70)
print()
print(f"Summary:")
print(f"  - SI improvement:   {((SI_similarity - SI_simple) / SI_simple * 100):+.1f}%")
print(f"  - FCS improvement:  {((FCS_similarity - FCS_simple) / FCS_simple * 100):+.1f}%")
print(f"  - SWSS improvement: {((SWSS_similarity - SWSS_simple) / abs(SWSS_simple) * 100):+.1f}%")
print(f"  - Correlation:      {corr_similarity:.3f} {'(✓ positive)' if corr_similarity > 0.5 else ''}")
print(f"  - Brain suppression: {brain_ratio:.3f} {'(✓ better)' if not np.isnan(brain_ratio) and brain_ratio < 1.0 else ''}")
print()
