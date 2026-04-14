#!/usr/bin/env python3
"""
Generate publication-quality saturation analysis figure.

Reads saturation_results.csv and produces a 4-panel figure.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd


# Style constants
AXIS_LABEL_SIZE = 8
TICK_LABEL_SIZE = 6
TITLE_SIZE = 9
LEGEND_SIZE = 6

COLOR_QUERY_KNN = "#c0392b"
COLOR_QUERY_PCTL = "#2471a3"
COLOR_REF_INTERNAL = "#1e8449"
COLOR_REF_NN = "#7d3c98"


def style_ax(ax, xlabel, ylabel, title):
    """Apply consistent styling to an axis."""
    ax.set_xlabel(xlabel, fontsize=AXIS_LABEL_SIZE)
    ax.set_ylabel(ylabel, fontsize=AXIS_LABEL_SIZE)
    ax.set_title(title, fontsize=TITLE_SIZE, fontweight="bold", pad=8)
    ax.tick_params(axis="both", labelsize=TICK_LABEL_SIZE)
    ax.grid(False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=str, required=True, help="saturation_results.csv")
    parser.add_argument("--output-dir", type=str, required=True)
    args = parser.parse_args()

    df = pd.read_csv(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    n = df["n_ref"].values

    fig, axes = plt.subplots(2, 2, figsize=(7, 5.5))

    # --- Panel A: Query KNN distance ---
    ax = axes[0, 0]
    ax.errorbar(
        n, df["query_mean_knn_dist"], yerr=df["query_std_knn_dist"],
        marker="o", markersize=4, capsize=3, linewidth=1.5,
        color=COLOR_QUERY_KNN, ecolor=COLOR_QUERY_KNN, elinewidth=0.8,
    )
    # Annotate the 5K point
    idx_5k = (df["n_ref"] - 5000).abs().idxmin()
    ax.annotate(
        f"N=5K", (n[idx_5k], df["query_mean_knn_dist"].iloc[idx_5k]),
        textcoords="offset points", xytext=(12, 6), fontsize=LEGEND_SIZE,
        color=COLOR_QUERY_KNN, fontstyle="italic",
        arrowprops=dict(arrowstyle="-", color=COLOR_QUERY_KNN, lw=0.5),
    )
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}" if x >= 1 else ""))
    style_ax(ax, "Reference set size (N)", "Mean KNN distance", "A. Query-to-Reference Distance")

    # --- Panel B: OOD percentile ---
    ax = axes[0, 1]
    ax.errorbar(
        n, df["query_mean_ood_percentile"], yerr=df["query_std_ood_percentile"],
        marker="s", markersize=4, capsize=3, linewidth=1.5,
        color=COLOR_QUERY_PCTL, ecolor=COLOR_QUERY_PCTL, elinewidth=0.8,
    )
    ax.axhline(50, color="grey", linestyle="--", linewidth=0.7, alpha=0.6)
    ax.text(n[-1] * 0.9, 52, "50th pctl", fontsize=LEGEND_SIZE, color="grey",
            ha="right", va="bottom")
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}" if x >= 1 else ""))
    style_ax(ax, "Reference set size (N)", "OOD percentile (%)", "B. Query OOD Percentile")

    # --- Panel C: Internal reference self-distance distribution ---
    ax = axes[1, 0]
    ax.fill_between(
        n, df["ref_self_knn_p5"], df["ref_self_knn_p95"],
        alpha=0.12, color=COLOR_REF_INTERNAL, linewidth=0,
    )
    ax.fill_between(
        n, df["ref_self_knn_p25"], df["ref_self_knn_p75"],
        alpha=0.25, color=COLOR_REF_INTERNAL, linewidth=0,
    )
    ax.plot(
        n, df["ref_self_knn_median"],
        marker="^", markersize=4, color=COLOR_REF_INTERNAL, linewidth=1.5,
    )
    # Manual legend
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    legend_elements = [
        Line2D([0], [0], marker="^", color=COLOR_REF_INTERNAL, markersize=4, linewidth=1.5, label="Median"),
        Patch(facecolor=COLOR_REF_INTERNAL, alpha=0.25, label="IQR"),
        Patch(facecolor=COLOR_REF_INTERNAL, alpha=0.12, label="5th-95th"),
    ]
    ax.legend(handles=legend_elements, fontsize=LEGEND_SIZE, loc="upper right",
              frameon=False, handlelength=1.2, handletextpad=0.4)
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}" if x >= 1 else ""))
    style_ax(ax, "Reference set size (N)", "Self KNN distance", "C. Internal Reference Distribution")

    # --- Panel D: Reference nearest-neighbor distance ---
    ax = axes[1, 1]
    ax.fill_between(
        n, df["ref_self_nearest_p5"], df["ref_self_nearest_p95"],
        alpha=0.12, color=COLOR_REF_NN, linewidth=0,
    )
    ax.plot(
        n, df["ref_self_nearest_median"],
        marker="D", markersize=4, color=COLOR_REF_NN, linewidth=1.5,
    )
    legend_elements_nn = [
        Line2D([0], [0], marker="D", color=COLOR_REF_NN, markersize=4, linewidth=1.5, label="Median"),
        Patch(facecolor=COLOR_REF_NN, alpha=0.12, label="5th-95th"),
    ]
    ax.legend(handles=legend_elements_nn, fontsize=LEGEND_SIZE, loc="upper right",
              frameon=False, handlelength=1.2, handletextpad=0.4)
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{int(x):,}" if x >= 1 else ""))
    style_ax(ax, "Reference set size (N)", "Nearest-neighbor distance", "D. Reference NN Distance")

    fig.tight_layout(h_pad=2.0, w_pad=1.5)
    fig.savefig(output_dir / "saturation_analysis.png", dpi=200, bbox_inches="tight")
    fig.savefig(output_dir / "saturation_analysis.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {output_dir / 'saturation_analysis.png'}")
    print(f"Saved: {output_dir / 'saturation_analysis.pdf'}")


if __name__ == "__main__":
    main()
