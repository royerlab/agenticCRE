#!/usr/bin/env python3
"""
Visualize specificity metrics across optimization.

Creates comprehensive plots showing dynamic range and signal-to-noise evolution.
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
print("VISUALIZING SPECIFICITY METRICS")
print("=" * 70)
print()

# ============================================================================
# Load data
# ============================================================================

data_dir = Path(__file__).parent
metrics_df = pd.read_csv(data_dir / "specificity_metrics_per_round.csv")

print(f"Loaded metrics: {len(metrics_df)} rounds, {len(metrics_df.columns)-1} metrics")
print()

rounds = metrics_df['round'].values

# ============================================================================
# Plot 1: Summary table (start vs final)
# ============================================================================

print("Creating summary table visualization...")

fig, ax = plt.subplots(figsize=(14, 10))
ax.axis('tight')
ax.axis('off')

# Prepare data
start_row = metrics_df.iloc[0]
final_row = metrics_df.iloc[-1]

table_data = []
table_data.append(['METRIC', 'START', 'FINAL', 'IMPROVEMENT', 'CATEGORY'])
table_data.append(['─' * 40, '─' * 10, '─' * 10, '─' * 12, '─' * 15])

# Dynamic range metrics
dr_metrics = [
    ('fold_enrichment', 'Fold Enrichment', False),
    ('log2_fold_change', 'Log2 Fold Change', False),
    ('activity_span', 'Activity Span', False),
    ('dynamic_range_db', 'Dynamic Range (dB)', False),
]

for metric, name, lower_better in dr_metrics:
    start_val = start_row[metric]
    final_val = final_row[metric]
    improvement = final_val / start_val if not lower_better else start_val / final_val
    table_data.append([
        name,
        f'{start_val:.2f}',
        f'{final_val:.2f}',
        f'{improvement:.1f}x',
        'Dynamic Range'
    ])

table_data.append(['', '', '', '', ''])

# SNR metrics
snr_metrics = [
    ('snr_classic', 'SNR (target/bg_std)', False),
    ('contrast_to_noise', 'CNR ((t-bg)/bg_std)', False),
    ('z_score', 'Z-Score', False),
    ('cv_background', 'Background CV', True),
]

for metric, name, lower_better in snr_metrics:
    start_val = start_row[metric]
    final_val = final_row[metric]
    improvement = final_val / start_val if not lower_better else start_val / final_val
    direction = '↓' if lower_better else '↑'
    table_data.append([
        name,
        f'{start_val:.2f}',
        f'{final_val:.2f}',
        f'{improvement:.1f}x {direction}',
        'Signal-to-Noise'
    ])

table_data.append(['', '', '', '', ''])

# Selectivity metrics
sel_metrics = [
    ('specificity_index', 'Specificity Index', False),
    ('selectivity_top3', 'Selectivity vs Top3', False),
    ('gini_coefficient', 'Gini Coefficient', False),
    ('shannon_entropy', 'Shannon Entropy', True),
]

for metric, name, lower_better in sel_metrics:
    start_val = start_row[metric]
    final_val = final_row[metric]
    improvement = final_val / start_val if not lower_better else start_val / final_val
    direction = '↓' if lower_better else '↑'
    table_data.append([
        name,
        f'{start_val:.3f}',
        f'{final_val:.3f}',
        f'{improvement:.1f}x {direction}',
        'Selectivity'
    ])

table = ax.table(cellText=table_data, cellLoc='left', loc='center',
                 colWidths=[0.35, 0.12, 0.12, 0.15, 0.18])

table.auto_set_font_size(False)
table.set_fontsize(9)
table.scale(1, 2.2)

# Style header row
for i in range(5):
    table[(0, i)].set_facecolor('#4A90E2')
    table[(0, i)].set_text_props(weight='bold', color='white')

# Color by category
category_colors = {
    'Dynamic Range': '#FFE5B4',
    'Signal-to-Noise': '#B4E5FF',
    'Selectivity': '#C5FFB4'
}

for i, row in enumerate(table_data[2:], start=2):
    if len(row[4]) > 0 and row[4] in category_colors:
        for j in range(5):
            table[(i, j)].set_facecolor(category_colors[row[4]])

plt.title('Specificity Metrics Summary: Start vs Final', fontsize=16, fontweight='bold', pad=20)
plt.tight_layout()
output_path = data_dir / "specificity_metrics_summary_table.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path.name}")
plt.close()

# ============================================================================
# Plot 2: Multi-panel time series (key metrics)
# ============================================================================

print("Creating multi-panel time series...")

fig = plt.figure(figsize=(16, 12))
gs = fig.add_gridspec(4, 3, hspace=0.4, wspace=0.35)

# Panel A: Fold enrichment
ax1 = fig.add_subplot(gs[0, 0])
ax1.plot(rounds, metrics_df['fold_enrichment'], 'o-', color='#E74C3C', linewidth=2, markersize=3)
ax1.set_ylabel('Fold Enrichment', fontweight='bold')
ax1.set_title('A. Fold Enrichment', fontsize=11, fontweight='bold', loc='left')
ax1.grid(True, alpha=0.3)

# Panel B: Log2 fold change
ax2 = fig.add_subplot(gs[0, 1])
ax2.plot(rounds, metrics_df['log2_fold_change'], 'o-', color='#E67E22', linewidth=2, markersize=3)
ax2.set_ylabel('Log2 FC', fontweight='bold')
ax2.set_title('B. Log2 Fold Change', fontsize=11, fontweight='bold', loc='left')
ax2.grid(True, alpha=0.3)

# Panel C: Dynamic range (dB)
ax3 = fig.add_subplot(gs[0, 2])
ax3.plot(rounds, metrics_df['dynamic_range_db'], 'o-', color='#F39C12', linewidth=2, markersize=3)
ax3.set_ylabel('Dynamic Range (dB)', fontweight='bold')
ax3.set_title('C. Dynamic Range (dB)', fontsize=11, fontweight='bold', loc='left')
ax3.grid(True, alpha=0.3)

# Panel D: SNR
ax4 = fig.add_subplot(gs[1, 0])
ax4.plot(rounds, metrics_df['snr_classic'], 'o-', color='#3498DB', linewidth=2, markersize=3)
ax4.set_ylabel('SNR', fontweight='bold')
ax4.set_title('D. Signal-to-Noise Ratio', fontsize=11, fontweight='bold', loc='left')
ax4.grid(True, alpha=0.3)

# Panel E: Contrast-to-noise
ax5 = fig.add_subplot(gs[1, 1])
ax5.plot(rounds, metrics_df['contrast_to_noise'], 'o-', color='#5DADE2', linewidth=2, markersize=3)
ax5.set_ylabel('CNR', fontweight='bold')
ax5.set_title('E. Contrast-to-Noise Ratio', fontsize=11, fontweight='bold', loc='left')
ax5.grid(True, alpha=0.3)

# Panel F: Z-score
ax6 = fig.add_subplot(gs[1, 2])
ax6.plot(rounds, metrics_df['z_score'], 'o-', color='#85C1E9', linewidth=2, markersize=3)
ax6.set_ylabel('Z-Score (σ)', fontweight='bold')
ax6.set_title('F. Z-Score', fontsize=11, fontweight='bold', loc='left')
ax6.grid(True, alpha=0.3)

# Panel G: Specificity index
ax7 = fig.add_subplot(gs[2, 0])
ax7.plot(rounds, metrics_df['specificity_index'], 'o-', color='#2ECC71', linewidth=2, markersize=3)
ax7.set_ylabel('Specificity Index', fontweight='bold')
ax7.set_title('G. Specificity Index', fontsize=11, fontweight='bold', loc='left')
ax7.grid(True, alpha=0.3)

# Panel H: Gini coefficient
ax8 = fig.add_subplot(gs[2, 1])
ax8.plot(rounds, metrics_df['gini_coefficient'], 'o-', color='#52D681', linewidth=2, markersize=3)
ax8.set_ylabel('Gini Coefficient', fontweight='bold')
ax8.set_title('H. Gini Coefficient', fontsize=11, fontweight='bold', loc='left')
ax8.grid(True, alpha=0.3)

# Panel I: Shannon entropy (inverted for better viz - lower is better)
ax9 = fig.add_subplot(gs[2, 2])
ax9.plot(rounds, metrics_df['shannon_entropy'], 'o-', color='#7DDA99', linewidth=2, markersize=3)
ax9.set_ylabel('Shannon Entropy', fontweight='bold')
ax9.set_title('I. Shannon Entropy (↓better)', fontsize=11, fontweight='bold', loc='left')
ax9.grid(True, alpha=0.3)
ax9.invert_yaxis()

# Panel J: Background CV (inverted)
ax10 = fig.add_subplot(gs[3, 0])
ax10.plot(rounds, metrics_df['cv_background'], 'o-', color='#AED6F1', linewidth=2, markersize=3)
ax10.set_xlabel('Round', fontweight='bold')
ax10.set_ylabel('Background CV', fontweight='bold')
ax10.set_title('J. Background CV (↓better)', fontsize=11, fontweight='bold', loc='left')
ax10.grid(True, alpha=0.3)
ax10.invert_yaxis()

# Panel K: Activity span
ax11 = fig.add_subplot(gs[3, 1])
ax11.plot(rounds, metrics_df['activity_span'], 'o-', color='#F8B739', linewidth=2, markersize=3)
ax11.set_xlabel('Round', fontweight='bold')
ax11.set_ylabel('Activity Span', fontweight='bold')
ax11.set_title('K. Activity Span', fontsize=11, fontweight='bold', loc='left')
ax11.grid(True, alpha=0.3)

# Panel L: Selectivity vs top 3
ax12 = fig.add_subplot(gs[3, 2])
ax12.plot(rounds, metrics_df['selectivity_top3'], 'o-', color='#7FB77E', linewidth=2, markersize=3)
ax12.set_xlabel('Round', fontweight='bold')
ax12.set_ylabel('Selectivity vs Top3', fontweight='bold')
ax12.set_title('L. Selectivity vs Top 3', fontsize=11, fontweight='bold', loc='left')
ax12.grid(True, alpha=0.3)

fig.suptitle('Specificity Metrics Evolution Across Optimization', fontsize=16, fontweight='bold', y=0.995)

output_path = data_dir / "specificity_metrics_timeseries.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path.name}")
plt.close()

# ============================================================================
# Plot 3: Combined dynamic range + SNR trajectories (emphasis)
# ============================================================================

print("Creating combined DR + SNR plot...")

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10), sharex=True)

# Top panel: Dynamic range metrics
ax1_twin = ax1.twinx()

l1 = ax1.plot(rounds, metrics_df['fold_enrichment'], 'o-', color='#E74C3C',
              linewidth=3, markersize=5, alpha=0.8, label='Fold Enrichment')
l2 = ax1_twin.plot(rounds, metrics_df['dynamic_range_db'], 's-', color='#F39C12',
                   linewidth=3, markersize=5, alpha=0.8, label='Dynamic Range (dB)')

ax1.set_ylabel('Fold Enrichment', fontsize=12, fontweight='bold', color='#E74C3C')
ax1_twin.set_ylabel('Dynamic Range (dB)', fontsize=12, fontweight='bold', color='#F39C12')
ax1.set_title('Dynamic Range Evolution', fontsize=14, fontweight='bold', pad=15)
ax1.tick_params(axis='y', labelcolor='#E74C3C')
ax1_twin.tick_params(axis='y', labelcolor='#F39C12')
ax1.grid(True, alpha=0.3)

# Combined legend
lines1, labels1 = ax1.get_legend_handles_labels()
lines2, labels2 = ax1_twin.get_legend_handles_labels()
ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left', fontsize=11)

# Bottom panel: SNR metrics
ax2_twin = ax2.twinx()

l3 = ax2.plot(rounds, metrics_df['snr_classic'], 'o-', color='#3498DB',
              linewidth=3, markersize=5, alpha=0.8, label='SNR (Classic)')
l4 = ax2_twin.plot(rounds, metrics_df['contrast_to_noise'], 's-', color='#5DADE2',
                   linewidth=3, markersize=5, alpha=0.8, label='CNR')

ax2.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
ax2.set_ylabel('SNR', fontsize=12, fontweight='bold', color='#3498DB')
ax2_twin.set_ylabel('Contrast-to-Noise Ratio', fontsize=12, fontweight='bold', color='#5DADE2')
ax2.set_title('Signal-to-Noise Evolution', fontsize=14, fontweight='bold', pad=15)
ax2.tick_params(axis='y', labelcolor='#3498DB')
ax2_twin.tick_params(axis='y', labelcolor='#5DADE2')
ax2.grid(True, alpha=0.3)

# Combined legend
lines3, labels3 = ax2.get_legend_handles_labels()
lines4, labels4 = ax2_twin.get_legend_handles_labels()
ax2.legend(lines3 + lines4, labels3 + labels4, loc='upper left', fontsize=11)

plt.tight_layout()
output_path = data_dir / "specificity_dr_snr_combined.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path.name}")
plt.close()

# ============================================================================
# Plot 4: Radar plot (start vs final)
# ============================================================================

print("Creating radar plot...")

# Select key metrics for radar plot
radar_metrics = [
    'fold_enrichment',
    'snr_classic',
    'specificity_index',
    'gini_coefficient',
    'z_score',
    'selectivity_top3'
]

radar_labels = [
    'Fold\nEnrichment',
    'SNR',
    'Specificity\nIndex',
    'Gini\nCoefficient',
    'Z-Score',
    'Selectivity\nvs Top3'
]

# Normalize values to 0-1 scale for radar plot
start_vals = []
final_vals = []

for metric in radar_metrics:
    start_val = metrics_df.iloc[0][metric]
    final_val = metrics_df.iloc[-1][metric]
    max_val = max(metrics_df[metric].max(), 1e-10)

    start_vals.append(start_val / max_val)
    final_vals.append(final_val / max_val)

# Create radar plot
angles = np.linspace(0, 2 * np.pi, len(radar_metrics), endpoint=False).tolist()
start_vals += start_vals[:1]  # Complete the circle
final_vals += final_vals[:1]
angles += angles[:1]

fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(projection='polar'))

ax.plot(angles, start_vals, 'o-', linewidth=2, label='Start', color='#95A5A6', markersize=6)
ax.fill(angles, start_vals, alpha=0.15, color='#95A5A6')
ax.plot(angles, final_vals, 'o-', linewidth=3, label='Final', color='#2ECC71', markersize=8)
ax.fill(angles, final_vals, alpha=0.25, color='#2ECC71')

ax.set_xticks(angles[:-1])
ax.set_xticklabels(radar_labels, fontsize=10)
ax.set_ylim(0, 1)
ax.set_yticks([0.2, 0.4, 0.6, 0.8, 1.0])
ax.set_yticklabels(['20%', '40%', '60%', '80%', '100%'], fontsize=8)
ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.1), fontsize=12)
ax.set_title('Specificity Metrics: Start vs Final\n(Normalized to Max)', fontsize=14,
             fontweight='bold', pad=30)
ax.grid(True)

plt.tight_layout()
output_path = data_dir / "specificity_radar_plot.png"
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"✓ Saved: {output_path.name}")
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
print("  1. specificity_metrics_summary_table.png  - Start vs final comparison")
print("  2. specificity_metrics_timeseries.png     - 12-panel time series")
print("  3. specificity_dr_snr_combined.png        - Combined DR + SNR")
print("  4. specificity_radar_plot.png             - Radar plot comparison")
print()
