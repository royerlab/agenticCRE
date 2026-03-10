#!/usr/bin/env python3
"""Figure 6: CODA Bending Function Diagnostic.

Main panel: g(x) = x - exp(-x) + 1 vs identity f(x) = x
  - Shaded region where g(x) > x (near zero)
  - Vertical dashed lines at bent_min_gap final (~0.007) and log_gap final (~1.68)
Inset: g'(x) = 1 + exp(-x), highlight g'(0) = 2
Text annotations explaining CODA 2-offtarget vs our 24-offtarget context.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import save_fig, setup_style

import matplotlib.pyplot as plt
import numpy as np


def main():
    setup_style()

    x = np.linspace(-0.5, 5, 500)

    # CODA bending function (from paper)
    g = x - np.exp(-x) + 1
    f = x  # identity

    # Reference values from benchmark
    bent_min_gap_final = 0.007   # min-gap background level at collapse
    log_gap_final = 1.68         # log-gap target expression

    fig, ax = plt.subplots(figsize=(8, 5.5))

    # Main curves
    ax.plot(x, f, "k-", lw=1.5, label="Identity: f(x) = x")
    ax.plot(x, g, color="#d62728", lw=2.2,
            label=r"CODA bending: g(x) = x $-$ $e^{-x}$ + 1")

    # Shade region where g(x) > f(x)
    mask = g > f
    ax.fill_between(x, f, g, where=mask, alpha=0.15, color="#d62728",
                    label="g(x) > x region")

    # Vertical reference lines
    ax.axvline(bent_min_gap_final, color="#9467bd", ls="--", lw=1.2, alpha=0.8)
    ax.annotate(
        f"bent_min_gap\nfinal ≈ {bent_min_gap_final}",
        xy=(bent_min_gap_final, 0.5), xytext=(0.8, 0.3),
        fontsize=8, color="#9467bd",
        arrowprops=dict(arrowstyle="->", color="#9467bd", lw=1),
    )

    ax.axvline(log_gap_final, color="#8c564b", ls="--", lw=1.2, alpha=0.8)
    ax.annotate(
        f"log_gap\ntarget ≈ {log_gap_final}",
        xy=(log_gap_final, 2.5), xytext=(2.5, 3.5),
        fontsize=8, color="#8c564b",
        arrowprops=dict(arrowstyle="->", color="#8c564b", lw=1),
    )

    # Text annotations: context difference (positioned top-right to avoid inset)
    ax.text(
        0.97, 0.96,
        "CODA: 2 off-targets \u2192 max is stable, bending works well\n"
        "Ours: 24 off-targets \u2192 max is noisy, bending destabilizes",
        transform=ax.transAxes, fontsize=8, va="top", ha="right",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="lightyellow",
                  edgecolor="gray", alpha=0.9),
    )

    ax.set_xlabel("x (expression value)")
    ax.set_ylabel("Function value")
    ax.set_title("CODA Bending Function Diagnostic",
                 fontsize=13, fontweight="bold")
    ax.legend(loc="upper left", fontsize=9)
    ax.set_xlim(-0.5, 5)
    ax.set_ylim(-1, 5.5)

    # --- Inset: derivative g'(x) = 1 + exp(-x) ---
    ax_in = fig.add_axes([0.55, 0.18, 0.32, 0.28])
    x_in = np.linspace(-0.5, 5, 200)
    gprime = 1 + np.exp(-x_in)

    ax_in.plot(x_in, gprime, color="#d62728", lw=1.8)
    ax_in.axhline(1, color="gray", ls=":", lw=0.8, alpha=0.6)
    ax_in.plot(0, 2, "o", color="#d62728", ms=7, zorder=5)
    ax_in.annotate("g'(0) = 2", xy=(0, 2), xytext=(0.8, 1.85),
                   fontsize=8, color="#d62728",
                   arrowprops=dict(arrowstyle="->", color="#d62728", lw=0.8))
    ax_in.set_xlabel("x", fontsize=8)
    ax_in.set_ylabel("g'(x)", fontsize=8)
    ax_in.set_title(r"Derivative: g'(x) = 1 + $e^{-x}$", fontsize=9)
    ax_in.set_ylim(0.8, 2.2)
    ax_in.tick_params(labelsize=7)

    save_fig(fig, "coda_bending_diagnostic")
    plt.close(fig)
    print("Done: Figure 6 (CODA bending diagnostic)")


if __name__ == "__main__":
    main()
