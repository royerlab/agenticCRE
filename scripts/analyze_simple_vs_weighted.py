#!/usr/bin/env python3
"""
Analyze simple vs weighted (power=2) approach results.

This script:
1. Loads trajectory data for all celltypes (simple and weighted)
2. Compares final target activities
3. Identifies best-performing celltypes for weighted approach
4. Creates trajectory comparison plots
"""

import sys
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

# Configuration
RESULTS_DIR = repo_root / "results" / "directed_evo_celltypes_16hpf" / "designs"
OUTPUT_DIR = repo_root / "reports" / "simple_vs_weighted_power2"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# All 25 celltypes at 16hpf
CELLTYPES_16HPF = [
    "adaxial cell",
    "brain",
    "common myeloid progenitor",
    "ectodermal cell",
    "floor plate",
    "hatching gland cell",
    "head mesenchyme",
    "heart",
    "hematopoietic system",
    "lateral mesoderm",
    "lens placode",
    "midbrain hindbrain boundary",
    "myotome",
    "neural crest",
    "neural tube",
    "notochord",
    "optic vesicle",
    "otic placode",
    "paraxial mesoderm",
    "periderm",
    "pronephros",
    "somite",
    "spinal cord neural tube",
    "telencephalon",
    "trigeminal placode",
]


def load_final_activities(celltype: str, approach: str) -> dict:
    """Load final target activity for a celltype/approach."""
    celltype_safe = celltype.replace(" ", "_").replace("/", "_")

    # Check if results exist
    design_dir = RESULTS_DIR / f"{celltype_safe}_{approach}"
    traj_file = design_dir / "celltype_trajectories_per_round.csv"

    if not traj_file.exists():
        return None

    # Load trajectories
    df = pd.read_csv(traj_file)

    # Get final round activity for target celltype
    final_round = df.iloc[-1]
    target_activity = final_round[celltype]

    # Get mean off-target activity (all celltypes except target)
    off_target_cols = [ct for ct in CELLTYPES_16HPF if ct != celltype]
    off_target_mean = final_round[off_target_cols].mean()

    return {
        'celltype': celltype,
        'approach': approach,
        'target_activity': target_activity,
        'offtarget_mean': off_target_mean,
        'specificity': target_activity - off_target_mean,
        'n_rounds': len(df)
    }


def load_trajectory(celltype: str, approach: str) -> pd.DataFrame:
    """Load full trajectory for a celltype/approach."""
    celltype_safe = celltype.replace(" ", "_").replace("/", "_")
    design_dir = RESULTS_DIR / f"{celltype_safe}_{approach}"
    traj_file = design_dir / "celltype_trajectories_per_round.csv"

    if not traj_file.exists():
        return None

    return pd.read_csv(traj_file)


def compare_all_celltypes():
    """Compare final performance for all celltypes."""
    print("=" * 80)
    print("COMPARING SIMPLE VS WEIGHTED (POWER=2) APPROACHES")
    print("=" * 80)
    print()

    results = []

    for celltype in CELLTYPES_16HPF:
        print(f"Processing: {celltype}...")

        # Load simple approach
        simple_data = load_final_activities(celltype, "simple")
        if simple_data is None:
            print(f"  ✗ Simple data not found")
            continue

        # Load weighted approach
        weighted_data = load_final_activities(celltype, "weighted")
        if weighted_data is None:
            print(f"  ✗ Weighted data not found")
            continue

        # Compute improvement
        improvement = weighted_data['target_activity'] - simple_data['target_activity']
        improvement_pct = (improvement / simple_data['target_activity']) * 100

        results.append({
            'celltype': celltype,
            'simple_target': simple_data['target_activity'],
            'weighted_target': weighted_data['target_activity'],
            'simple_offtarget': simple_data['offtarget_mean'],
            'weighted_offtarget': weighted_data['offtarget_mean'],
            'simple_specificity': simple_data['specificity'],
            'weighted_specificity': weighted_data['specificity'],
            'improvement': improvement,
            'improvement_pct': improvement_pct,
            'simple_rounds': simple_data['n_rounds'],
            'weighted_rounds': weighted_data['n_rounds']
        })

        print(f"  Simple:   {simple_data['target_activity']:.4f}")
        print(f"  Weighted: {weighted_data['target_activity']:.4f}")
        print(f"  Change:   {improvement:+.4f} ({improvement_pct:+.2f}%)")
        print()

    # Create DataFrame
    df = pd.DataFrame(results)

    # Sort by improvement
    df_sorted = df.sort_values('improvement_pct', ascending=False)

    print("=" * 80)
    print("SUMMARY STATISTICS")
    print("=" * 80)
    print()
    print(f"Total celltypes analyzed: {len(df)}")
    print(f"Improved (weighted > simple): {(df['improvement_pct'] > 0).sum()}")
    print(f"Degraded (weighted < simple): {(df['improvement_pct'] < 0).sum()}")
    print()
    print(f"Mean improvement: {df['improvement_pct'].mean():.2f}%")
    print(f"Median improvement: {df['improvement_pct'].median():.2f}%")
    print(f"Std improvement: {df['improvement_pct'].std():.2f}%")
    print()
    print(f"Best improvement: {df_sorted.iloc[0]['celltype']} ({df_sorted.iloc[0]['improvement_pct']:+.2f}%)")
    print(f"Worst degradation: {df_sorted.iloc[-1]['celltype']} ({df_sorted.iloc[-1]['improvement_pct']:+.2f}%)")
    print()

    # Save results
    output_file = OUTPUT_DIR / "comparison_summary.csv"
    df_sorted.to_csv(output_file, index=False)
    print(f"✓ Saved summary: {output_file}")
    print()

    return df_sorted


def plot_improvement_distribution(df: pd.DataFrame):
    """Plot distribution of improvements."""
    fig, ax = plt.subplots(figsize=(12, 6))

    # Create bar plot
    colors = ['green' if x > 0 else 'red' for x in df['improvement_pct']]
    ax.barh(range(len(df)), df['improvement_pct'], color=colors, alpha=0.7)

    # Formatting
    ax.set_yticks(range(len(df)))
    ax.set_yticklabels(df['celltype'], fontsize=9)
    ax.set_xlabel('Improvement (%)', fontsize=12)
    ax.set_title('Weighted vs Simple: Target Activity Improvement (Power=2)', fontsize=14, fontweight='bold')
    ax.axvline(x=0, color='black', linestyle='--', linewidth=1)
    ax.grid(axis='x', alpha=0.3)

    plt.tight_layout()
    output_file = OUTPUT_DIR / "improvement_distribution.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"✓ Saved plot: {output_file}")
    plt.close()


def plot_trajectory_comparison(celltype: str, df_comparison: pd.DataFrame):
    """Plot trajectory comparison for a specific celltype with matched y-axes."""
    # Load trajectories
    simple_traj = load_trajectory(celltype, "simple")
    weighted_traj = load_trajectory(celltype, "weighted")

    if simple_traj is None or weighted_traj is None:
        print(f"  ✗ Cannot load trajectories for {celltype}")
        return

    # Get improvement info
    celltype_info = df_comparison[df_comparison['celltype'] == celltype].iloc[0]
    improvement_pct = celltype_info['improvement_pct']

    # Compute off-target means
    off_target_cols = [ct for ct in CELLTYPES_16HPF if ct != celltype]
    simple_offtarget = simple_traj[off_target_cols].mean(axis=1)
    weighted_offtarget = weighted_traj[off_target_cols].mean(axis=1)

    # Compute specificity (target - off-target)
    simple_specificity = simple_traj[celltype] - simple_offtarget
    weighted_specificity = weighted_traj[celltype] - weighted_offtarget

    # Get initial values (round 0)
    simple_target_init = simple_traj[celltype].iloc[0]
    weighted_target_init = weighted_traj[celltype].iloc[0]
    simple_offtarget_init = simple_offtarget.iloc[0]
    weighted_offtarget_init = weighted_offtarget.iloc[0]

    # Calculate percentage changes
    simple_target_pct = ((simple_traj[celltype].iloc[-1] - simple_target_init) / simple_target_init) * 100
    weighted_target_pct = ((weighted_traj[celltype].iloc[-1] - weighted_target_init) / weighted_target_init) * 100
    simple_offtarget_pct = ((simple_offtarget.iloc[-1] - simple_offtarget_init) / simple_offtarget_init) * 100
    weighted_offtarget_pct = ((weighted_offtarget.iloc[-1] - weighted_offtarget_init) / weighted_offtarget_init) * 100
    simple_spec_pct = ((simple_specificity.iloc[-1] - simple_specificity.iloc[0]) / abs(simple_specificity.iloc[0])) * 100
    weighted_spec_pct = ((weighted_specificity.iloc[-1] - weighted_specificity.iloc[0]) / abs(weighted_specificity.iloc[0])) * 100

    # Create figure with 3 subplots
    fig, axes = plt.subplots(1, 3, figsize=(20, 5))

    # Determine global y-axis limits for target and off-target (same scale)
    all_values = np.concatenate([
        simple_traj[celltype].values,
        weighted_traj[celltype].values,
        simple_offtarget.values,
        weighted_offtarget.values
    ])
    y_min = all_values.min() * 0.95  # Add 5% padding
    y_max = all_values.max() * 1.05

    # Plot 1: Target celltype trajectory
    ax = axes[0]
    ax.plot(simple_traj['round'], simple_traj[celltype],
            label='Simple', color='blue', linewidth=2, marker='o', markersize=3, alpha=0.7)
    ax.plot(weighted_traj['round'], weighted_traj[celltype],
            label='Weighted (power=2)', color='red', linewidth=2, marker='s', markersize=3, alpha=0.7)

    # Add reference lines for initial values
    ax.axhline(y=simple_target_init, color='blue', linestyle=':', linewidth=1, alpha=0.5)
    ax.axhline(y=weighted_target_init, color='red', linestyle=':', linewidth=1, alpha=0.5)

    ax.set_xlabel('Optimization Round', fontsize=11)
    ax.set_ylabel('Predicted Activity', fontsize=11)
    ax.set_title(f'{celltype.title()} - Target Activity\n'
                 f'Simple: {simple_target_pct:+.1f}% | Weighted: {weighted_target_pct:+.1f}%',
                 fontsize=11, fontweight='bold')
    ax.legend(fontsize=10, loc='best')
    ax.grid(alpha=0.3)
    ax.set_ylim(y_min, y_max)

    # Plot 2: Off-target mean trajectory (SAME Y-AXIS)
    ax = axes[1]
    ax.plot(simple_traj['round'], simple_offtarget,
            label='Simple', color='blue', linewidth=2, marker='o', markersize=3, alpha=0.7)
    ax.plot(weighted_traj['round'], weighted_offtarget,
            label='Weighted (power=2)', color='red', linewidth=2, marker='s', markersize=3, alpha=0.7)

    # Add reference lines for initial values
    ax.axhline(y=simple_offtarget_init, color='blue', linestyle=':', linewidth=1, alpha=0.5)
    ax.axhline(y=weighted_offtarget_init, color='red', linestyle=':', linewidth=1, alpha=0.5)

    ax.set_xlabel('Optimization Round', fontsize=11)
    ax.set_ylabel('Mean Off-Target Activity', fontsize=11)
    ax.set_title(f'{celltype.title()} - Off-Target Mean\n'
                 f'Simple: {simple_offtarget_pct:+.1f}% | Weighted: {weighted_offtarget_pct:+.1f}%',
                 fontsize=11, fontweight='bold')
    ax.legend(fontsize=10, loc='best')
    ax.grid(alpha=0.3)
    ax.set_ylim(y_min, y_max)

    # Plot 3: Specificity trajectory (target - off-target)
    ax = axes[2]
    ax.plot(simple_traj['round'], simple_specificity,
            label='Simple', color='blue', linewidth=2, marker='o', markersize=3, alpha=0.7)
    ax.plot(weighted_traj['round'], weighted_specificity,
            label='Weighted (power=2)', color='red', linewidth=2, marker='s', markersize=3, alpha=0.7)

    # Add zero reference line
    ax.axhline(y=0, color='black', linestyle='--', linewidth=1, alpha=0.5, label='Zero specificity')

    # Add reference lines for initial values
    ax.axhline(y=simple_specificity.iloc[0], color='blue', linestyle=':', linewidth=1, alpha=0.5)
    ax.axhline(y=weighted_specificity.iloc[0], color='red', linestyle=':', linewidth=1, alpha=0.5)

    ax.set_xlabel('Optimization Round', fontsize=11)
    ax.set_ylabel('Specificity (Target - Off-Target)', fontsize=11)
    ax.set_title(f'{celltype.title()} - Specificity\n'
                 f'Simple: {simple_spec_pct:+.1f}% | Weighted: {weighted_spec_pct:+.1f}%',
                 fontsize=11, fontweight='bold')
    ax.legend(fontsize=10, loc='best')
    ax.grid(alpha=0.3)

    plt.tight_layout()

    # Save
    celltype_safe = celltype.replace(" ", "_").replace("/", "_")
    output_file = OUTPUT_DIR / f"trajectory_{celltype_safe}.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"  ✓ Saved: {output_file}")
    plt.close()


def plot_top_performers(df: pd.DataFrame, n_top: int = 5):
    """Create multi-panel plot for top performers."""
    # Get top N improvers
    top_celltypes = df.nlargest(n_top, 'improvement_pct')['celltype'].tolist()

    print(f"\nCreating trajectory plots for top {n_top} performers...")
    print(f"Top performers: {', '.join(top_celltypes)}")
    print()

    for celltype in top_celltypes:
        print(f"  Plotting: {celltype}...")
        plot_trajectory_comparison(celltype, df)

    print()


def plot_worst_performers(df: pd.DataFrame, n_worst: int = 5):
    """Create multi-panel plot for worst performers."""
    # Get worst N
    worst_celltypes = df.nsmallest(n_worst, 'improvement_pct')['celltype'].tolist()

    print(f"\nCreating trajectory plots for worst {n_worst} performers...")
    print(f"Worst performers: {', '.join(worst_celltypes)}")
    print()

    for celltype in worst_celltypes:
        print(f"  Plotting: {celltype}...")
        plot_trajectory_comparison(celltype, df)

    print()


def plot_scatter_comparison(df: pd.DataFrame):
    """Create scatter plot comparing simple vs weighted final activities."""
    fig, ax = plt.subplots(figsize=(10, 10))

    # Scatter plot
    colors = ['green' if x > 0 else 'red' for x in df['improvement_pct']]
    ax.scatter(df['simple_target'], df['weighted_target'],
               c=colors, s=100, alpha=0.6, edgecolors='black', linewidth=1)

    # Diagonal line (y=x)
    min_val = min(df['simple_target'].min(), df['weighted_target'].min())
    max_val = max(df['simple_target'].max(), df['weighted_target'].max())
    ax.plot([min_val, max_val], [min_val, max_val],
            'k--', linewidth=1, alpha=0.5, label='Equal performance')

    # Formatting
    ax.set_xlabel('Simple Approach - Final Target Activity', fontsize=12)
    ax.set_ylabel('Weighted Approach - Final Target Activity', fontsize=12)
    ax.set_title('Simple vs Weighted (Power=2): Final Target Activity',
                 fontsize=14, fontweight='bold')
    ax.legend(fontsize=11)
    ax.grid(alpha=0.3)

    # Add text annotations for top/bottom performers
    for idx in [0, len(df)-1]:  # Best and worst
        row = df.iloc[idx]
        ax.annotate(row['celltype'],
                    xy=(row['simple_target'], row['weighted_target']),
                    xytext=(10, 10), textcoords='offset points',
                    fontsize=9, alpha=0.7,
                    bbox=dict(boxstyle='round,pad=0.3', facecolor='yellow', alpha=0.3))

    plt.tight_layout()
    output_file = OUTPUT_DIR / "scatter_comparison.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"✓ Saved scatter plot: {output_file}")
    plt.close()


def analyze_baseline_predictions():
    """Analyze initial (round 0) predictions across all celltypes."""
    print("=" * 80)
    print("BASELINE PREDICTION ANALYSIS")
    print("=" * 80)
    print()

    # Collect baseline predictions for simple approach (both should be similar at round 0)
    baseline_data = []

    for celltype in CELLTYPES_16HPF:
        # Load simple trajectory
        simple_traj = load_trajectory(celltype, "simple")
        if simple_traj is None:
            continue

        # Get round 0 predictions for all celltypes
        round0 = simple_traj.iloc[0]

        # Store target and off-target predictions
        off_target_cols = [ct for ct in CELLTYPES_16HPF if ct != celltype]
        target_baseline = round0[celltype]
        offtarget_baseline = round0[off_target_cols].mean()

        baseline_data.append({
            'celltype': celltype,
            'target_baseline': target_baseline,
            'offtarget_baseline': offtarget_baseline,
            'baseline_specificity': target_baseline - offtarget_baseline,
            'target_rank': (round0[CELLTYPES_16HPF] > target_baseline).sum() + 1
        })

    df_baseline = pd.DataFrame(baseline_data)
    df_baseline_sorted = df_baseline.sort_values('target_baseline', ascending=False)

    print(f"Analyzed baseline predictions for {len(df_baseline)} celltypes")
    print()
    print("Celltypes with HIGHEST baseline target activity:")
    for i in range(min(5, len(df_baseline_sorted))):
        row = df_baseline_sorted.iloc[i]
        print(f"  {i+1}. {row['celltype']}: {row['target_baseline']:.4f} (rank #{int(row['target_rank'])}/25)")
    print()

    print("Celltypes with LOWEST baseline target activity:")
    for i in range(min(5, len(df_baseline_sorted))):
        row = df_baseline_sorted.iloc[-(i+1)]
        print(f"  {i+1}. {row['celltype']}: {row['target_baseline']:.4f} (rank #{int(row['target_rank'])}/25)")
    print()

    print("Baseline specificity (target - off-target):")
    df_spec = df_baseline.sort_values('baseline_specificity', ascending=False)
    print(f"  Best:  {df_spec.iloc[0]['celltype']}: {df_spec.iloc[0]['baseline_specificity']:+.4f}")
    print(f"  Worst: {df_spec.iloc[-1]['celltype']}: {df_spec.iloc[-1]['baseline_specificity']:+.4f}")
    print(f"  Mean:  {df_baseline['baseline_specificity'].mean():+.4f}")
    print()

    # Save baseline analysis
    output_file = OUTPUT_DIR / "baseline_analysis.csv"
    df_baseline_sorted.to_csv(output_file, index=False)
    print(f"✓ Saved baseline analysis: {output_file}")
    print()

    # Create heatmap of baseline predictions
    print("Creating baseline activity heatmap...")
    create_baseline_heatmap()
    print()

    return df_baseline_sorted


def create_baseline_heatmap():
    """Create heatmap showing baseline predictions for all celltypes."""
    # Load one trajectory to get round 0 predictions
    first_celltype = None
    for ct in CELLTYPES_16HPF:
        traj = load_trajectory(ct, "simple")
        if traj is not None:
            first_celltype = ct
            break

    if first_celltype is None:
        print("  ✗ No trajectories found")
        return

    traj = load_trajectory(first_celltype, "simple")
    round0 = traj.iloc[0][CELLTYPES_16HPF]

    # Create matrix of baseline predictions (each celltype's round 0)
    baseline_matrix = []
    celltype_labels = []

    for target_ct in CELLTYPES_16HPF:
        traj = load_trajectory(target_ct, "simple")
        if traj is not None:
            round0_vals = traj.iloc[0][CELLTYPES_16HPF].values
            baseline_matrix.append(round0_vals)
            celltype_labels.append(target_ct)

    if len(baseline_matrix) == 0:
        print("  ✗ No baseline data found")
        return

    baseline_matrix = np.array(baseline_matrix)

    # Create heatmap
    fig, ax = plt.subplots(figsize=(14, 12))

    im = ax.imshow(baseline_matrix, cmap='viridis', aspect='auto')

    # Set ticks
    ax.set_xticks(range(len(CELLTYPES_16HPF)))
    ax.set_yticks(range(len(celltype_labels)))
    ax.set_xticklabels([ct.replace(' ', '\n') for ct in CELLTYPES_16HPF],
                       fontsize=7, rotation=90)
    ax.set_yticklabels(celltype_labels, fontsize=7)

    # Labels
    ax.set_xlabel('Predicted Celltype Activity', fontsize=11)
    ax.set_ylabel('Target Celltype (Design)', fontsize=11)
    ax.set_title('Baseline Predictions (Round 0) - All Celltypes\n'
                 'Rows: Which celltype we designed for | Columns: Predicted activities',
                 fontsize=12, fontweight='bold')

    # Colorbar
    cbar = plt.colorbar(im, ax=ax)
    cbar.set_label('Predicted Activity', fontsize=10)

    # Highlight diagonal (target celltype)
    for i in range(min(len(celltype_labels), len(CELLTYPES_16HPF))):
        if i < baseline_matrix.shape[0] and i < baseline_matrix.shape[1]:
            ax.add_patch(plt.Rectangle((i-0.5, i-0.5), 1, 1,
                                      fill=False, edgecolor='red', linewidth=2))

    plt.tight_layout()
    output_file = OUTPUT_DIR / "baseline_heatmap.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    print(f"  ✓ Saved baseline heatmap: {output_file}")
    plt.close()


def main():
    print("Analyzing simple vs weighted (power=2) approaches...")
    print()

    # Compare all celltypes
    df = compare_all_celltypes()

    # Analyze baseline predictions
    df_baseline = analyze_baseline_predictions()

    # Create visualizations
    print("Creating visualizations...")
    print()

    plot_improvement_distribution(df)
    plot_scatter_comparison(df)
    plot_top_performers(df, n_top=5)
    plot_worst_performers(df, n_worst=5)

    print("=" * 80)
    print("ANALYSIS COMPLETE")
    print("=" * 80)
    print()
    print(f"Output directory: {OUTPUT_DIR}")
    print()
    print("Generated files:")
    print("  - comparison_summary.csv: Full comparison data")
    print("  - baseline_analysis.csv: Baseline prediction analysis")
    print("  - baseline_heatmap.png: Heatmap of initial predictions")
    print("  - improvement_distribution.png: Bar chart of all improvements")
    print("  - scatter_comparison.png: Scatter plot comparing final activities")
    print("  - trajectory_*.png: Individual trajectory plots for top/worst performers")
    print()


if __name__ == "__main__":
    main()
