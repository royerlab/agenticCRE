#!/usr/bin/env python3
"""
Visualize ISM (In-silico Mutagenesis) Optimization Progress.

Generates plots showing how specificity and activity metrics evolved
over optimization rounds during the AgenticCRE design session.

Outputs:
    results/agent-test-V6/
    ├── ism_specificity_progression.png  # Specificity over rounds
    ├── ism_activity_metrics.png         # Target vs background activity
    └── ism_combined_summary.png         # Multi-panel summary

Usage:
    python scripts/agent-test-V6/visualize_ism_progress.py

    # Or with explicit paths:
    python scripts/agent-test-V6/visualize_ism_progress.py \
        --csv results/agent-test-V6/optimization_history_*.csv \
        --output-dir results/agent-test-V6/
"""

import argparse
import glob
import sys
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.dpi'] = 300
plt.rcParams['font.size'] = 10


def find_latest_csv(results_dir: Path) -> Path:
    """Find the most recent optimization_history_*.csv file."""
    pattern = str(results_dir / "optimization_history_*.csv")
    csv_files = glob.glob(pattern)

    if not csv_files:
        raise FileNotFoundError(
            f"No optimization_history_*.csv files found in {results_dir}"
        )

    # Sort by modification time, get most recent
    csv_files.sort(key=lambda x: Path(x).stat().st_mtime, reverse=True)
    return Path(csv_files[0])


def load_optimization_data(csv_path: Path) -> pd.DataFrame:
    """Load and validate optimization history data."""
    print(f"Loading: {csv_path}")
    df = pd.read_csv(csv_path)

    # Handle different column naming conventions
    # 'iteration' -> 'round', 'score' -> 'specificity'
    if 'iteration' in df.columns and 'round' not in df.columns:
        df = df.rename(columns={'iteration': 'round'})
    if 'score' in df.columns and 'specificity' not in df.columns:
        df = df.rename(columns={'score': 'specificity'})

    # Check required columns
    required_cols = ['round', 'specificity']
    optional_cols = ['target_mean', 'background_mean', 'sequence']

    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Required column '{col}' not found in CSV. Available: {list(df.columns)}")

    # Report what we found
    print(f"  Loaded {len(df)} optimization rounds")
    print(f"  Columns: {list(df.columns)}")
    print(f"  Specificity range: {df['specificity'].min():.4f} -> {df['specificity'].max():.4f}")

    if 'target_mean' in df.columns:
        print(f"  Target mean range: {df['target_mean'].min():.4f} -> {df['target_mean'].max():.4f}")
    if 'background_mean' in df.columns:
        print(f"  Background mean range: {df['background_mean'].min():.4f} -> {df['background_mean'].max():.4f}")

    return df


def plot_specificity_progression(df: pd.DataFrame, output_path: Path):
    """Plot 1: Specificity progression over optimization rounds."""
    print(f"\nGenerating: {output_path.name}")

    fig, ax = plt.subplots(figsize=(10, 6))

    ax.plot(df['round'], df['specificity'], 'o-', color='#2E86AB',
            linewidth=2, markersize=4, alpha=0.8)

    ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
    ax.set_ylabel('Specificity (Target - Background)', fontsize=12, fontweight='bold')
    ax.set_title('ISM Optimization: Specificity Progression', fontsize=14, fontweight='bold', pad=20)
    ax.grid(True, alpha=0.3)

    # Add annotations for start and end
    start_val = df.iloc[0]['specificity']
    end_val = df.iloc[-1]['specificity']

    if start_val > 0:
        improvement = end_val / start_val
        improvement_text = f'{improvement:.1f}x'
    else:
        improvement = end_val - start_val
        improvement_text = f'+{improvement:.4f}'

    ax.annotate(f'Start: {start_val:.4f}',
                xy=(df.iloc[0]['round'], start_val),
                xytext=(10, -30), textcoords='offset points',
                fontsize=9, ha='left',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='yellow', alpha=0.3),
                arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0', color='black'))

    ax.annotate(f'End: {end_val:.4f}\n({improvement_text} improvement)',
                xy=(df.iloc[-1]['round'], end_val),
                xytext=(-10, 10), textcoords='offset points',
                fontsize=9, ha='right',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='lightgreen', alpha=0.3),
                arrowprops=dict(arrowstyle='->', connectionstyle='arc3,rad=0', color='black'))

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {output_path}")


def plot_activity_metrics(df: pd.DataFrame, output_path: Path):
    """Plot 2: Target and background activity over rounds."""
    print(f"\nGenerating: {output_path.name}")

    # Check if we have activity columns
    has_target = 'target_mean' in df.columns
    has_background = 'background_mean' in df.columns

    if not has_target and not has_background:
        print("  Skipping: no target_mean or background_mean columns in data")
        return

    fig, ax = plt.subplots(figsize=(10, 6))

    if has_target:
        ax.plot(df['round'], df['target_mean'], 'o-', color='#A23B72', linewidth=2,
                markersize=4, alpha=0.8, label='Target Mean')

    if has_background:
        ax.plot(df['round'], df['background_mean'], 's-', color='#F18F01', linewidth=2,
                markersize=4, alpha=0.8, label='Background Mean')

    ax.set_xlabel('Optimization Round', fontsize=12, fontweight='bold')
    ax.set_ylabel('Predicted Activity', fontsize=12, fontweight='bold')
    ax.set_title('ISM Optimization: Activity Metrics', fontsize=14, fontweight='bold', pad=20)
    ax.legend(loc='upper left', fontsize=11, framealpha=0.9)
    ax.grid(True, alpha=0.3)

    # Add fold-change annotations
    annotations = []
    if has_target and df.iloc[0]['target_mean'] != 0:
        target_fc = df.iloc[-1]['target_mean'] / df.iloc[0]['target_mean']
        annotations.append(f'Target: {target_fc:.1f}x')

    if has_background and df.iloc[0]['background_mean'] != 0:
        bg_fc = df.iloc[-1]['background_mean'] / df.iloc[0]['background_mean']
        annotations.append(f'Background: {bg_fc:.1f}x')

    if annotations:
        textstr = '\n'.join(annotations)
        props = dict(boxstyle='round', facecolor='wheat', alpha=0.5)
        ax.text(0.98, 0.02, textstr, transform=ax.transAxes, fontsize=10,
                verticalalignment='bottom', horizontalalignment='right', bbox=props)

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {output_path}")


def plot_combined_summary(df: pd.DataFrame, output_path: Path, target_name: str = "Target"):
    """Plot 3: Combined multi-panel summary figure."""
    print(f"\nGenerating: {output_path.name}")

    has_target = 'target_mean' in df.columns
    has_background = 'background_mean' in df.columns

    # Determine layout based on available data
    if has_target and has_background:
        fig = plt.figure(figsize=(14, 10))
        gs = fig.add_gridspec(3, 2, hspace=0.3, wspace=0.3)
    else:
        fig = plt.figure(figsize=(12, 6))
        gs = fig.add_gridspec(1, 2, hspace=0.3, wspace=0.3)

    # Calculate improvement metrics
    start_spec = df.iloc[0]['specificity']
    end_spec = df.iloc[-1]['specificity']
    if start_spec > 0:
        spec_improvement = end_spec / start_spec
        spec_text = f'{spec_improvement:.1f}x improvement'
    else:
        spec_improvement = end_spec - start_spec
        spec_text = f'+{spec_improvement:.4f}'

    # Panel A: Specificity
    if has_target and has_background:
        ax1 = fig.add_subplot(gs[0, :])
    else:
        ax1 = fig.add_subplot(gs[0, 0])

    ax1.plot(df['round'], df['specificity'], 'o-', color='#2E86AB',
             linewidth=2, markersize=3, alpha=0.8)
    ax1.set_xlabel('Round', fontsize=11)
    ax1.set_ylabel('Specificity', fontsize=11)
    ax1.set_title('A. Specificity Progression', fontsize=12, fontweight='bold', loc='left')
    ax1.grid(True, alpha=0.3)
    ax1.text(0.98, 0.95, spec_text, transform=ax1.transAxes,
             fontsize=10, verticalalignment='top', horizontalalignment='right',
             bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.5))

    if has_target and has_background:
        # Panel B: Target mean
        target_fc = df.iloc[-1]['target_mean'] / df.iloc[0]['target_mean'] if df.iloc[0]['target_mean'] != 0 else 0

        ax2 = fig.add_subplot(gs[1, 0])
        ax2.plot(df['round'], df['target_mean'], 'o-', color='#A23B72',
                 linewidth=2, markersize=3, alpha=0.8)
        ax2.set_xlabel('Round', fontsize=11)
        ax2.set_ylabel('Target Mean', fontsize=11)
        ax2.set_title(f'B. Target Activity ({target_name})', fontsize=12, fontweight='bold', loc='left')
        ax2.grid(True, alpha=0.3)
        ax2.text(0.98, 0.95, f'{target_fc:.1f}x increase', transform=ax2.transAxes,
                 fontsize=9, verticalalignment='top', horizontalalignment='right',
                 bbox=dict(boxstyle='round', facecolor='pink', alpha=0.3))

        # Panel C: Background mean
        bg_fc = df.iloc[-1]['background_mean'] / df.iloc[0]['background_mean'] if df.iloc[0]['background_mean'] != 0 else 0

        ax3 = fig.add_subplot(gs[1, 1])
        ax3.plot(df['round'], df['background_mean'], 's-', color='#F18F01',
                 linewidth=2, markersize=3, alpha=0.8)
        ax3.set_xlabel('Round', fontsize=11)
        ax3.set_ylabel('Background Mean', fontsize=11)
        ax3.set_title('C. Background Activity', fontsize=12, fontweight='bold', loc='left')
        ax3.grid(True, alpha=0.3)
        ax3.text(0.98, 0.95, f'{bg_fc:.1f}x change', transform=ax3.transAxes,
                 fontsize=9, verticalalignment='top', horizontalalignment='right',
                 bbox=dict(boxstyle='round', facecolor='orange', alpha=0.3))

        # Panel D: Target vs Background
        ax4 = fig.add_subplot(gs[2, :])
        ax4.plot(df['round'], df['target_mean'], 'o-', color='#A23B72', linewidth=2,
                 markersize=3, alpha=0.8, label=f'Target ({target_name})')
        ax4.plot(df['round'], df['background_mean'], 's-', color='#F18F01', linewidth=2,
                 markersize=3, alpha=0.8, label='Background')
        ax4.fill_between(df['round'], df['target_mean'], df['background_mean'],
                         alpha=0.2, color='gray', label='Specificity Gap')
        ax4.set_xlabel('Round', fontsize=11)
        ax4.set_ylabel('Activity', fontsize=11)
        ax4.set_title('D. Target vs Background Activity', fontsize=12, fontweight='bold', loc='left')
        ax4.legend(loc='upper left', fontsize=10, framealpha=0.9)
        ax4.grid(True, alpha=0.3)
    else:
        # Panel B: Per-round improvement (when we don't have activity data)
        df['specificity_delta'] = df['specificity'].diff()

        ax2 = fig.add_subplot(gs[0, 1])
        ax2.bar(df['round'][1:], df['specificity_delta'][1:], color='#A23B72', alpha=0.7, width=0.8)
        ax2.set_xlabel('Round', fontsize=11)
        ax2.set_ylabel('Specificity Gain per Round', fontsize=11)
        ax2.set_title('B. Per-Round Improvement', fontsize=12, fontweight='bold', loc='left')
        ax2.grid(True, alpha=0.3, axis='y')
        ax2.axhline(y=0, color='gray', linestyle='--', linewidth=1, alpha=0.5)

    # Add overall title
    fig.suptitle('ISM Optimization Summary',
                 fontsize=16, fontweight='bold', y=0.995)

    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description='Visualize ISM optimization progress',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Auto-find CSV in default results directory:
    python visualize_ism_progress.py

    # Specify CSV file:
    python visualize_ism_progress.py --csv optimization_history_20250201.csv

    # Specify output directory:
    python visualize_ism_progress.py --output-dir ./my_plots/
        """
    )

    parser.add_argument(
        '--csv',
        type=str,
        help='Path to optimization_history_*.csv file (auto-finds if not specified)'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        help='Output directory for plots (defaults to same as CSV)'
    )
    parser.add_argument(
        '--target-name',
        type=str,
        default='Optic Cup @ 24hpf',
        help='Name of target cell type for plot labels'
    )

    args = parser.parse_args()

    # Determine paths
    script_dir = Path(__file__).parent
    repo_root = script_dir.parent.parent
    default_results_dir = repo_root / "results" / "agent-test-V6"

    if args.csv:
        csv_path = Path(args.csv)
    else:
        csv_path = find_latest_csv(default_results_dir)

    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = csv_path.parent

    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("ISM Optimization Visualization")
    print("=" * 60)

    # Load data
    df = load_optimization_data(csv_path)

    # Generate plots
    plot_specificity_progression(
        df,
        output_dir / "ism_specificity_progression.png"
    )

    plot_activity_metrics(
        df,
        output_dir / "ism_activity_metrics.png"
    )

    plot_combined_summary(
        df,
        output_dir / "ism_combined_summary.png",
        target_name=args.target_name
    )

    # Print summary
    print("\n" + "=" * 60)
    print("Visualization complete!")
    print("=" * 60)
    print(f"\nGenerated files in {output_dir}:")
    print("  1. ism_specificity_progression.png")
    print("  2. ism_activity_metrics.png")
    print("  3. ism_combined_summary.png")

    print(f"\nSummary statistics:")
    print(f"  Initial specificity: {df.iloc[0]['specificity']:.4f}")
    print(f"  Final specificity: {df.iloc[-1]['specificity']:.4f}")

    start_spec = df.iloc[0]['specificity']
    end_spec = df.iloc[-1]['specificity']
    if start_spec > 0:
        print(f"  Improvement: {end_spec / start_spec:.1f}x")
    else:
        print(f"  Improvement: +{end_spec - start_spec:.4f}")

    print(f"  Optimization rounds: {len(df)}")


if __name__ == "__main__":
    main()
