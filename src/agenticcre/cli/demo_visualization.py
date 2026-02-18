"""
Demo visualization module for AgenticCRE demo mode.

Provides matplotlib plots for ISM optimization trajectories and final reports.
"""

from pathlib import Path
from typing import Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def plot_optimization_trajectory(
    history_df: pd.DataFrame,
    output_path: Optional[Path] = None,
    show: bool = True,
    figsize: Tuple[int, int] = (14, 10),
    title_suffix: str = "",
) -> plt.Figure:
    """
    Create multi-panel figure showing ISM optimization trajectory.

    Panels:
    - A: Specificity over rounds (line with fill to zero)
    - B: Target vs Background activity over rounds
    - C: Per-round improvement bars

    Parameters
    ----------
    history_df : pd.DataFrame
        Optimization history with columns:
        - round, specificity, target_mean, background_mean
    output_path : Path, optional
        Path to save the figure
    show : bool, default True
        Whether to display the figure
    figsize : tuple, default (14, 10)
        Figure size
    title_suffix : str, optional
        Additional text for the main title

    Returns
    -------
    plt.Figure
        The matplotlib figure object
    """
    fig, axes = plt.subplots(2, 2, figsize=figsize)

    rounds = history_df['round'].values
    specificity = history_df['specificity'].values
    target_mean = history_df['target_mean'].values
    background_mean = history_df['background_mean'].values

    # Panel A: Specificity over rounds
    ax_a = axes[0, 0]
    ax_a.fill_between(rounds, 0, specificity, alpha=0.3, color='steelblue')
    ax_a.plot(rounds, specificity, 'o-', color='steelblue', markersize=3, linewidth=1.5)
    ax_a.set_xlabel('Optimization Round', fontsize=11)
    ax_a.set_ylabel('Specificity Score', fontsize=11)
    ax_a.set_title('A) Specificity Trajectory', fontsize=12, fontweight='bold')
    ax_a.grid(True, alpha=0.3)
    ax_a.set_xlim(0, rounds.max() + 1)
    ax_a.set_ylim(0, max(specificity.max() * 1.1, 0.1))

    # Add final value annotation
    final_spec = specificity[-1]
    ax_a.annotate(
        f'Final: {final_spec:.3f}',
        xy=(rounds[-1], final_spec),
        xytext=(rounds[-1] - 10, final_spec + 0.05),
        fontsize=10,
        arrowprops=dict(arrowstyle='->', color='gray', lw=0.8),
        bbox=dict(boxstyle='round', facecolor='white', edgecolor='gray', alpha=0.8)
    )

    # Panel B: Target vs Background activity
    ax_b = axes[0, 1]
    ax_b.plot(rounds, target_mean, 'o-', color='green', markersize=3,
              linewidth=1.5, label='Target (myotome)')
    ax_b.plot(rounds, background_mean, 's-', color='red', markersize=3,
              linewidth=1.5, label='Background', alpha=0.7)
    ax_b.set_xlabel('Optimization Round', fontsize=11)
    ax_b.set_ylabel('Mean Predicted Activity', fontsize=11)
    ax_b.set_title('B) Target vs Background Activity', fontsize=12, fontweight='bold')
    ax_b.legend(loc='upper left', fontsize=10)
    ax_b.grid(True, alpha=0.3)
    ax_b.set_xlim(0, rounds.max() + 1)

    # Panel C: Per-round improvement bars
    ax_c = axes[1, 0]
    if len(specificity) > 1:
        improvements = np.diff(specificity)
        # Prepend 0 for the first round
        improvements = np.concatenate([[0], improvements])

        colors = ['green' if imp > 0 else 'red' for imp in improvements]
        ax_c.bar(rounds, improvements, color=colors, alpha=0.7, edgecolor='none')
        ax_c.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
        ax_c.set_xlabel('Optimization Round', fontsize=11)
        ax_c.set_ylabel('Δ Specificity', fontsize=11)
        ax_c.set_title('C) Per-Round Improvement', fontsize=12, fontweight='bold')
        ax_c.grid(True, alpha=0.3, axis='y')

        # Add statistics
        positive_rounds = (improvements > 0).sum()
        total_improvement = specificity[-1] - specificity[0]
        ax_c.text(
            0.95, 0.95,
            f'Improving rounds: {positive_rounds}/{len(rounds)}\n'
            f'Total gain: {total_improvement:.3f}',
            transform=ax_c.transAxes,
            fontsize=9,
            verticalalignment='top',
            horizontalalignment='right',
            bbox=dict(boxstyle='round', facecolor='white', alpha=0.8)
        )

    # Panel D: Summary statistics table
    ax_d = axes[1, 1]
    ax_d.axis('off')

    # Create summary table
    summary_data = [
        ['Metric', 'Initial', 'Final', 'Change'],
        ['Specificity', f'{specificity[0]:.4f}', f'{specificity[-1]:.4f}',
         f'+{specificity[-1] - specificity[0]:.4f}'],
        ['Target Activity', f'{target_mean[0]:.4f}', f'{target_mean[-1]:.4f}',
         f'{target_mean[-1] - target_mean[0]:+.4f}'],
        ['Background Activity', f'{background_mean[0]:.4f}', f'{background_mean[-1]:.4f}',
         f'{background_mean[-1] - background_mean[0]:+.4f}'],
        ['', '', '', ''],
        ['Total Rounds', str(len(rounds)), '', ''],
        ['Best Specificity', f'{specificity.max():.4f}', f'(round {rounds[specificity.argmax()]})', ''],
    ]

    table = ax_d.table(
        cellText=summary_data,
        loc='center',
        cellLoc='center',
        colWidths=[0.35, 0.2, 0.25, 0.2],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1.2, 1.8)

    # Style header row
    for i in range(4):
        table[(0, i)].set_facecolor('#4472C4')
        table[(0, i)].set_text_props(color='white', fontweight='bold')

    ax_d.set_title('D) Summary Statistics', fontsize=12, fontweight='bold', y=0.95)

    # Main title
    title = 'ISM Optimization Trajectory'
    if title_suffix:
        title += f' - {title_suffix}'
    fig.suptitle(title, fontsize=14, fontweight='bold', y=0.98)

    plt.tight_layout(rect=[0, 0, 1, 0.96])

    if output_path:
        plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')

    if show:
        plt.show()
    else:
        plt.close()

    return fig


def plot_sequence_composition(
    sequence: str,
    output_path: Optional[Path] = None,
    show: bool = True,
    window_size: int = 20,
) -> plt.Figure:
    """
    Plot nucleotide composition along the sequence.

    Parameters
    ----------
    sequence : str
        DNA sequence
    output_path : Path, optional
        Path to save the figure
    show : bool, default True
        Whether to display the figure
    window_size : int, default 20
        Sliding window size for GC content

    Returns
    -------
    plt.Figure
        The matplotlib figure object
    """
    fig, axes = plt.subplots(2, 1, figsize=(12, 6))

    # Panel 1: Base composition bar
    ax1 = axes[0]
    bases = ['A', 'T', 'C', 'G']
    colors = {'A': '#2ca02c', 'T': '#d62728', 'C': '#1f77b4', 'G': '#ff7f0e'}

    counts = {base: sequence.upper().count(base) for base in bases}
    total = sum(counts.values())
    percentages = {base: count / total * 100 for base, count in counts.items()}

    bars = ax1.bar(
        bases,
        [percentages[b] for b in bases],
        color=[colors[b] for b in bases],
        edgecolor='black',
        linewidth=0.5
    )

    ax1.set_ylabel('Percentage (%)', fontsize=11)
    ax1.set_title('Nucleotide Composition', fontsize=12, fontweight='bold')
    ax1.set_ylim(0, 40)

    # Add percentage labels
    for bar, base in zip(bars, bases):
        height = bar.get_height()
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            height + 1,
            f'{height:.1f}%\n({counts[base]})',
            ha='center',
            va='bottom',
            fontsize=10
        )

    # Panel 2: GC content sliding window
    ax2 = axes[1]
    gc_content = []
    positions = []

    seq_upper = sequence.upper()
    for i in range(len(seq_upper) - window_size + 1):
        window = seq_upper[i:i + window_size]
        gc = (window.count('G') + window.count('C')) / window_size * 100
        gc_content.append(gc)
        positions.append(i + window_size // 2)

    ax2.fill_between(positions, gc_content, alpha=0.3, color='steelblue')
    ax2.plot(positions, gc_content, '-', color='steelblue', linewidth=1)
    ax2.axhline(y=50, color='red', linestyle='--', alpha=0.5, label='50% GC')
    ax2.set_xlabel('Position in Sequence', fontsize=11)
    ax2.set_ylabel('GC Content (%)', fontsize=11)
    ax2.set_title(f'GC Content ({window_size}bp sliding window)', fontsize=12, fontweight='bold')
    ax2.set_xlim(0, len(sequence))
    ax2.set_ylim(0, 100)
    ax2.legend(loc='upper right')
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()

    if output_path:
        plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')

    if show:
        plt.show()
    else:
        plt.close()

    return fig


def create_final_report(
    sequence: str,
    scores: Dict[str, float],
    target_celltype: str,
    timepoint: str,
    total_rounds: int,
    motifs: Optional[List[Dict]] = None,
) -> str:
    """
    Generate formatted text report for terminal display.

    Parameters
    ----------
    sequence : str
        Final designed sequence
    scores : dict
        Dictionary with keys: specificity, target_mean, background_mean
    target_celltype : str
        Target cell type
    timepoint : str
        Developmental timepoint
    total_rounds : int
        Number of optimization rounds
    motifs : list of dict, optional
        List of motif dictionaries with name, start, end, score

    Returns
    -------
    str
        Formatted report string for terminal display
    """
    lines = []

    # Header
    lines.append("=" * 70)
    lines.append("DESIGN REPORT")
    lines.append("=" * 70)
    lines.append("")

    # Target info
    lines.append(f"Target Cell Type: {target_celltype}")
    lines.append(f"Timepoint:        {timepoint}")
    lines.append(f"Sequence Length:  {len(sequence)} bp")
    lines.append(f"Optimization:     {total_rounds} rounds of ISM")
    lines.append("")

    # Performance metrics
    lines.append("-" * 70)
    lines.append("PERFORMANCE METRICS")
    lines.append("-" * 70)
    lines.append(f"  Specificity Score:     {scores.get('specificity', 0):.4f}")
    lines.append(f"  Target Activity:       {scores.get('target_mean', 0):.4f}")
    lines.append(f"  Background Activity:   {scores.get('background_mean', 0):.4f}")

    # Calculate ratio if possible
    bg = scores.get('background_mean', 0)
    tgt = scores.get('target_mean', 0)
    if bg > 0:
        ratio = tgt / bg
        lines.append(f"  Target/Background:     {ratio:.2f}x")

    lines.append("")

    # Sequence
    lines.append("-" * 70)
    lines.append("DESIGNED SEQUENCE")
    lines.append("-" * 70)
    # Format sequence with line breaks every 60 chars
    for i in range(0, len(sequence), 60):
        chunk = sequence[i:i + 60]
        line_num = i + 1
        lines.append(f"  {line_num:3d} {chunk}")
    lines.append("")

    # Motifs if provided
    if motifs and len(motifs) > 0:
        lines.append("-" * 70)
        lines.append("TOP TF BINDING MOTIFS")
        lines.append("-" * 70)
        for i, motif in enumerate(motifs[:10], 1):
            name = motif.get('name', motif.get('motif_name', 'Unknown'))
            start = motif.get('start', 0)
            end = motif.get('end', 0)
            score = motif.get('score', 0)
            lines.append(f"  {i:2d}. {name:<15} pos {start:3d}-{end:3d}  score={score:.2f}")
        lines.append("")

    # Footer
    lines.append("=" * 70)

    return "\n".join(lines)


def create_progress_summary(
    current_round: int,
    total_rounds: int,
    current_specificity: float,
    target_mean: float,
    background_mean: float,
    last_change_position: Optional[int] = None,
    last_change_base: Optional[str] = None,
    delta_specificity: Optional[float] = None,
) -> str:
    """
    Create a summary string for the current optimization progress.

    Parameters
    ----------
    current_round : int
        Current round number
    total_rounds : int
        Total number of rounds
    current_specificity : float
        Current specificity score
    target_mean : float
        Current target activity
    background_mean : float
        Current background activity
    last_change_position : int, optional
        Position of last mutation
    last_change_base : str, optional
        New base at last mutation
    delta_specificity : float, optional
        Change in specificity from last round

    Returns
    -------
    str
        Formatted progress summary
    """
    lines = []

    # Progress bar
    progress = current_round / total_rounds
    bar_width = 40
    filled = int(bar_width * progress)
    bar = "█" * filled + "░" * (bar_width - filled)
    lines.append(f"[{bar}] {current_round}/{total_rounds}")
    lines.append("")

    # Current metrics
    lines.append(f"Specificity: {current_specificity:.4f}")
    lines.append(f"  Target mean:     {target_mean:.4f}")
    lines.append(f"  Background mean: {background_mean:.4f}")

    # Last change info
    if last_change_position is not None and last_change_base is not None:
        lines.append("")
        delta_str = ""
        if delta_specificity is not None:
            sign = "+" if delta_specificity >= 0 else ""
            delta_str = f" (Δ specificity: {sign}{delta_specificity:.4f})"
        lines.append(f"Round {current_round}: Position {last_change_position} → {last_change_base}{delta_str}")

    return "\n".join(lines)
