"""
Visualization helpers for gene exploration results.

No GPU required; depends only on matplotlib and numpy.
"""

from typing import Dict, List, Optional, Sequence, TYPE_CHECKING

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

if TYPE_CHECKING:
    from matplotlib.figure import Figure


def plot_activity_profile(
    predictions: np.ndarray,
    target_indices: Sequence[int],
    title: str = "Activity profile",
    target_label: str = "Target",
    background_label: str = "Other",
    target_color: str = "#d62728",
    background_color: str = "#1f77b4",
    save_path: Optional[str] = None,
    figsize: tuple = (12, 4),
) -> "Figure":
    """
    Bar chart of predicted activity across all cell-type tasks.

    Tasks are sorted by activity; target tasks are highlighted.

    Args:
        predictions: 1-D array of per-task predictions.
        target_indices: Indices of target cell-type tasks.
        title: Plot title.
        target_label: Legend label for target tasks.
        background_label: Legend label for non-target tasks.
        target_color: Bar color for target tasks.
        background_color: Bar color for background tasks.
        save_path: If provided, save figure to this path.
        figsize: Figure size (width, height).

    Returns:
        matplotlib Figure.
    """
    predictions = np.asarray(predictions).ravel()
    target_set = set(target_indices)

    sorted_idx = np.argsort(predictions)
    sorted_preds = predictions[sorted_idx]
    colors = [
        target_color if i in target_set else background_color
        for i in sorted_idx
    ]

    fig, ax = plt.subplots(figsize=figsize)
    ax.bar(range(len(sorted_preds)), sorted_preds, color=colors, width=1.0)
    ax.set_xlabel("Cell type (sorted by activity)")
    ax.set_ylabel("Predicted activity")
    ax.set_title(title)

    # Background mean line
    bg_indices = [i for i in range(len(predictions)) if i not in target_set]
    if bg_indices:
        bg_mean = predictions[bg_indices].mean()
        ax.axhline(y=bg_mean, color="gray", linestyle="--", alpha=0.5)

    ax.legend(
        handles=[
            Patch(color=target_color, label=target_label),
            Patch(color=background_color, label=background_label),
        ],
        loc="upper left",
    )

    plt.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
    return fig


def plot_specificity_comparison(
    timepoint_results: List[Dict],
    title: str = "Specificity across timepoints",
    save_path: Optional[str] = None,
    figsize: tuple = (8, 5),
) -> "Figure":
    """
    Grouped bar chart comparing target vs background activity per timepoint.

    Args:
        timepoint_results: List of dicts, each with keys:
            timepoint, target_activity, background_activity, specificity
        title: Plot title.
        save_path: If provided, save figure to this path.
        figsize: Figure size.

    Returns:
        matplotlib Figure.
    """
    timepoints = [r["timepoint"] for r in timepoint_results]
    target_vals = [r["target_activity"] for r in timepoint_results]
    bg_vals = [r["background_activity"] for r in timepoint_results]
    spec_vals = [r["specificity"] for r in timepoint_results]

    x = np.arange(len(timepoints))
    width = 0.3

    fig, ax1 = plt.subplots(figsize=figsize)

    ax1.bar(x - width / 2, target_vals, width, label="Target", color="#d62728")
    ax1.bar(x + width / 2, bg_vals, width, label="Background", color="#1f77b4")
    ax1.set_xlabel("Timepoint")
    ax1.set_ylabel("Mean predicted activity")
    ax1.set_xticks(x)
    ax1.set_xticklabels(timepoints)
    ax1.legend(loc="upper left")

    # Overlay specificity as text
    for i, s in enumerate(spec_vals):
        y_pos = max(target_vals[i], bg_vals[i]) * 1.05
        ax1.text(i, y_pos, f"spec={s:.3f}", ha="center", fontsize=9, color="#2ca02c")

    ax1.set_title(title)
    plt.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight")
    return fig
