#!/usr/bin/env python3
"""
Plot optimization trajectory showing target vs background activity over rounds.

Creates publication-quality visualizations of CRE optimization progress:
- Top panel: Target activity vs Off-target/background activity
- Bottom panel: Specificity gap (target - background) over steps

Supports both CODA format (human MPRA) and Decima format (zebrafish).

Usage:
    # Plot single CSV file (saves to results/coda-design/)
    python scripts/plot_optimization_trajectory.py path/to/optimization_history.csv

    # Plot with custom output directory
    python scripts/plot_optimization_trajectory.py data.csv --output-dir my_figures/

    # Plot with specific output path
    python scripts/plot_optimization_trajectory.py data.csv --output plot.png

    # Force specific format (default: auto-detect)
    python scripts/plot_optimization_trajectory.py data.csv --format coda
    python scripts/plot_optimization_trajectory.py data.csv --format decima
"""

import sys
import argparse
from pathlib import Path
from typing import Optional, Tuple, Literal

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator


def detect_format(df: pd.DataFrame) -> Literal["coda", "decima"]:
    """
    Auto-detect CSV format based on column names.

    CODA format: step, target_activity, off_target_max, specificity_gap, score
    Decima format: round, target_mean, background_mean, specificity, loss
    """
    coda_cols = {"step", "target_activity", "off_target_max"}
    decima_cols = {"round", "target_mean", "background_mean"}

    cols = set(df.columns)

    if coda_cols.issubset(cols):
        return "coda"
    elif decima_cols.issubset(cols):
        return "decima"
    else:
        # Fallback heuristics
        if "step" in cols:
            return "coda"
        elif "round" in cols:
            return "decima"
        else:
            raise ValueError(
                f"Cannot detect CSV format. Columns: {list(df.columns)}\n"
                f"Expected CODA columns: {coda_cols}\n"
                f"Expected Decima columns: {decima_cols}"
            )


def normalize_dataframe(df: pd.DataFrame, fmt: str) -> pd.DataFrame:
    """
    Normalize column names to a standard format.

    Output columns: step, target, background, specificity, score

    Specificity is ALWAYS computed as (target - background):
    - Positive = target > background (good, specific)
    - Negative = target < background (bad, not specific)
    """
    if fmt == "coda":
        target = df["target_activity"]
        background = df["off_target_max"]
        return pd.DataFrame({
            "step": df["step"],
            "target": target,
            "background": background,
            "specificity": target - background,  # Always compute directly
            "score": df.get("score", -(target - background)),
        })
    elif fmt == "decima":
        target = df["target_mean"]
        background = df["background_mean"]
        return pd.DataFrame({
            "step": df["round"],
            "target": target,
            "background": background,
            "specificity": target - background,  # Always compute directly
            "score": df.get("loss", -(target - background)),
        })
    else:
        raise ValueError(f"Unknown format: {fmt}")


def extract_title_from_path(csv_path: Path) -> str:
    """Extract a meaningful title from the CSV file path."""
    # Try to extract celltype from parent directory or filename
    name = csv_path.parent.name

    # Common patterns: myotome_simple, HepG2, etc.
    if "_simple" in name:
        celltype = name.replace("_simple", "").replace("_", " ").title()
        return f"Optimization: {celltype} (Simple)"
    elif "_weighted" in name:
        celltype = name.replace("_weighted", "").replace("_", " ").title()
        return f"Optimization: {celltype} (Weighted)"
    elif "coda" in csv_path.name.lower():
        # CODA format: optimization_history_coda_HepG2_*.csv
        parts = csv_path.stem.split("_")
        for i, p in enumerate(parts):
            if p.lower() == "coda" and i + 1 < len(parts):
                celltype = parts[i + 1]
                return f"CODA Optimization: {celltype}"
        return "CODA Optimization"
    else:
        return f"Optimization: {name.replace('_', ' ').title()}"


def plot_trajectory(
    df: pd.DataFrame,
    title: str,
    output_path: Optional[Path] = None,
    show: bool = False,
) -> Tuple[plt.Figure, plt.Axes]:
    """
    Create optimization trajectory visualization.

    Args:
        df: Normalized dataframe with columns [step, target, background, specificity, score]
        title: Plot title
        output_path: If provided, save figure to this path
        show: If True, display the plot interactively

    Returns:
        (figure, axes) tuple
    """
    # Style configuration
    plt.style.use('seaborn-v0_8-whitegrid')

    # Create figure with 2 subplots
    fig, (ax1, ax2) = plt.subplots(
        2, 1,
        figsize=(10, 8),
        sharex=True,
        gridspec_kw={'height_ratios': [2, 1], 'hspace': 0.15},
        layout='constrained'
    )

    steps = df["step"].values
    target = df["target"].values
    background = df["background"].values
    specificity = df["specificity"].values

    # Color palette
    target_color = "#2ECC71"      # Green for target
    background_color = "#E74C3C"  # Red for background/off-target
    specificity_color = "#3498DB"  # Blue for specificity gap

    # --- Top panel: Target vs Background activity ---
    ax1.plot(
        steps, target,
        color=target_color,
        linewidth=2.5,
        marker='o',
        markersize=4,
        label='Target Activity',
        zorder=3
    )
    ax1.plot(
        steps, background,
        color=background_color,
        linewidth=2.5,
        marker='s',
        markersize=4,
        label='Off-target (max)',
        zorder=3
    )

    # Fill between to show gap
    ax1.fill_between(
        steps, target, background,
        where=(target > background),
        color=target_color,
        alpha=0.15,
        label='Positive gap'
    )
    ax1.fill_between(
        steps, target, background,
        where=(target <= background),
        color=background_color,
        alpha=0.15,
        label='Negative gap'
    )

    ax1.set_ylabel("Predicted Activity", fontsize=12)
    ax1.legend(loc='upper left', fontsize=10, framealpha=0.95)
    ax1.set_title(title, fontsize=14, fontweight='bold', pad=10)
    ax1.grid(True, alpha=0.3)

    # Set y-axis to start at 0 if all values positive
    if target.min() >= 0 and background.min() >= 0:
        ax1.set_ylim(bottom=0)

    # --- Bottom panel: Specificity gap ---
    ax2.plot(
        steps, specificity,
        color=specificity_color,
        linewidth=2.5,
        marker='D',
        markersize=4,
        label='Specificity Gap',
        zorder=3
    )

    # Add zero line
    ax2.axhline(y=0, color='gray', linestyle='--', linewidth=1, alpha=0.7)

    # Fill positive/negative regions
    ax2.fill_between(
        steps, specificity, 0,
        where=(specificity > 0),
        color=target_color,
        alpha=0.2
    )
    ax2.fill_between(
        steps, specificity, 0,
        where=(specificity <= 0),
        color=background_color,
        alpha=0.2
    )

    ax2.set_xlabel("Optimization Step", fontsize=12)
    ax2.set_ylabel("Specificity Gap\n(Target - Background)", fontsize=11)
    ax2.legend(loc='upper left', fontsize=10, framealpha=0.95)
    ax2.grid(True, alpha=0.3)

    # Integer x-axis ticks
    ax2.xaxis.set_major_locator(MaxNLocator(integer=True))

    # Add summary stats annotation
    final_target = target[-1]
    final_background = background[-1]
    final_specificity = specificity[-1]

    stats_text = (
        f"Final values (step {int(steps[-1])}):\n"
        f"  Target: {final_target:.3f}\n"
        f"  Off-target: {final_background:.3f}\n"
        f"  Gap: {final_specificity:.3f}"
    )

    # Add text box
    props = dict(boxstyle='round', facecolor='white', alpha=0.9, edgecolor='gray')
    ax1.text(
        0.98, 0.02, stats_text,
        transform=ax1.transAxes,
        fontsize=9,
        verticalalignment='bottom',
        horizontalalignment='right',
        bbox=props,
        family='monospace'
    )

    # Save if output path provided
    if output_path:
        plt.savefig(output_path, dpi=300, bbox_inches='tight', facecolor='white')
        print(f"Saved: {output_path}")

    # Show if requested
    if show:
        plt.show()

    return fig, (ax1, ax2)


def main():
    parser = argparse.ArgumentParser(
        description="Plot optimization trajectory (target vs background activity)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    parser.add_argument(
        "csv_file",
        type=Path,
        help="Path to optimization history CSV file"
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        default=None,
        help="Output PNG path (overrides --output-dir)"
    )
    parser.add_argument(
        "--output-dir", "-d",
        type=Path,
        default=None,
        help="Output directory for PNG (default: results/coda-design/)"
    )
    parser.add_argument(
        "--format", "-f",
        choices=["auto", "coda", "decima"],
        default="auto",
        help="CSV format (default: auto-detect)"
    )
    parser.add_argument(
        "--title", "-t",
        type=str,
        default=None,
        help="Custom plot title"
    )
    parser.add_argument(
        "--show",
        action="store_true",
        help="Display plot interactively"
    )

    args = parser.parse_args()

    # Validate input
    if not args.csv_file.exists():
        print(f"ERROR: File not found: {args.csv_file}")
        sys.exit(1)

    # Load data
    print(f"Loading: {args.csv_file}")
    df = pd.read_csv(args.csv_file)
    print(f"  Rows: {len(df)}")
    print(f"  Columns: {list(df.columns)}")

    # Detect or use specified format
    if args.format == "auto":
        fmt = detect_format(df)
        print(f"  Detected format: {fmt}")
    else:
        fmt = args.format
        print(f"  Using format: {fmt}")

    # Normalize to standard columns
    df_norm = normalize_dataframe(df, fmt)
    print(f"  Steps: {df_norm['step'].min()} to {df_norm['step'].max()}")

    # Determine output path
    if args.output:
        output_path = args.output
    elif args.output_dir:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        output_path = args.output_dir / f"{args.csv_file.stem}_trajectory.png"
    else:
        # Default: results/coda-design/
        default_dir = Path("results/coda-design")
        default_dir.mkdir(parents=True, exist_ok=True)
        # Include parent directory name for uniqueness (e.g., myotome_simple)
        parent_name = args.csv_file.parent.name
        output_path = default_dir / f"{parent_name}_trajectory.png"

    # Determine title
    if args.title:
        title = args.title
    else:
        title = extract_title_from_path(args.csv_file)

    # Create plot
    print(f"Generating plot...")
    plot_trajectory(df_norm, title, output_path, show=args.show)

    print("Done!")


if __name__ == "__main__":
    main()
