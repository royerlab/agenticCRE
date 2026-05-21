#!/usr/bin/env python3
"""Master 1x2 Pareto scatter with the user-picked 3 candidates highlighted.

Same layout as 02_plot_scatter.py (simple_gap | log_gap, x = specificity,
y = target_mean, marker shape per locus, colour per scheme), but rings
and labels the 3 picks from analysis/pareto_master_mhb/picked3/picked3.fasta
instead of the per-panel Pareto-front top-N.

Outputs: analysis/pareto_master_mhb/master_pareto_picked3.{png,pdf}
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

EPS = 0.1
METRICS = Path("analysis/pareto_master_mhb/metrics.csv")
OUT_DIR = Path("analysis/pareto_master_mhb")

PICKS = [
    ("ISM-random_seed42",     "Pareto-optimal",       "#d62728"),
    ("ISMps-simple-seed_888", "MHB-grammar leader",   "#1f77b4"),
    ("AD-exploit-her5_c1_C",  "her5 basin",           "#2ca02c"),
]

SCHEME_COLOURS = {
    "AutoDesign":        "#1f77b4",
    "ISM":               "#ff7f0e",
    "ISM-pareto-sweep":  "#d62728",
    "ISM-locus":         "#2ca02c",
}
LOCUS_MARKERS = {
    "MHB_default": "o",
    "pIGLET14a":   "s",
    "pIGLET24b":   "^",
}


def pareto_indices(xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    n = len(xs)
    keep = np.ones(n, dtype=bool)
    for i in range(n):
        if not keep[i]:
            continue
        if ((xs > xs[i]) & (ys > ys[i])).any():
            keep[i] = False
    return np.where(keep)[0]


def plot_panel(ax, df: pd.DataFrame, x_col: str, x_label: str) -> None:
    # Background scatter, faded so the picks pop.
    for scheme, sub in df.groupby("scheme"):
        for locus, sub2 in sub.groupby("native_locus"):
            ax.scatter(
                sub2[x_col], sub2["target_mean"],
                c=SCHEME_COLOURS.get(scheme, "grey"),
                marker=LOCUS_MARKERS.get(locus, "o"),
                s=45, alpha=0.45, edgecolor="white", linewidth=0.4,
                label=(f"{scheme} ({locus})"
                       if locus != "MHB_default" else scheme),
            )

    # Pareto front (dashed).
    pf_idx = pareto_indices(df[x_col].values, df["target_mean"].values)
    pf = df.iloc[pf_idx].sort_values(x_col)
    ax.plot(pf[x_col], pf["target_mean"], color="black",
            linestyle="--", linewidth=0.7, alpha=0.4, zorder=2)

    # The 3 picks: large opaque marker + ring in the pick colour, label.
    for sid, role, colour in PICKS:
        row = df[df["seq_id"] == sid]
        if row.empty:
            continue
        r = row.iloc[0]
        ax.scatter(r[x_col], r["target_mean"],
                   s=240, facecolor="none", edgecolor=colour,
                   linewidth=2.4, zorder=6)
        ax.scatter(r[x_col], r["target_mean"],
                   s=80, color=colour, alpha=0.95,
                   edgecolor="black", linewidth=0.6, zorder=7)
        ax.annotate(
            f"{sid}\n({role})",
            (r[x_col], r["target_mean"]),
            xytext=(8, 6), textcoords="offset points",
            fontsize=8, color=colour, fontweight="bold",
        )

    ax.set_xlabel(x_label)
    ax.set_ylabel("MHB activity (target_mean)")
    ax.grid(True, linestyle=":", linewidth=0.5, alpha=0.6)


def main() -> int:
    df = pd.read_csv(METRICS)
    df["target_mean"] = df["target_mean"].astype(float)
    df["background_mean"] = df["background_mean"].astype(float)
    if "simple_gap" not in df.columns:
        df["simple_gap"] = df["target_mean"] - df["background_mean"]
    if "log_gap" not in df.columns:
        df["log_gap"] = np.log(
            (df["target_mean"] + EPS) / (df["background_mean"] + EPS))

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), sharey=True)
    plot_panel(axes[0], df, "simple_gap",
               "simple gap (target - background)")
    plot_panel(axes[1], df, "log_gap",
               f"log gap   log((T+{EPS})/(B+{EPS}))")

    handles, labels = [], []
    for ax in axes:
        for h, l in zip(*ax.get_legend_handles_labels()):
            if l not in labels:
                handles.append(h)
                labels.append(l)
    fig.legend(handles, labels, loc="upper center",
               bbox_to_anchor=(0.5, 1.02), ncol=min(len(labels), 5),
               frameon=False, fontsize=9)
    fig.suptitle(
        "MHB @ 16hpf candidate landscape - the 3 picked candidates "
        f"(N={len(df)} unique sequences)",
        y=1.06,
    )
    plt.tight_layout()

    fig.savefig(OUT_DIR / "master_pareto_picked3.png",
                dpi=240, bbox_inches="tight")
    fig.savefig(OUT_DIR / "master_pareto_picked3.pdf",
                bbox_inches="tight")
    print(f"  wrote {OUT_DIR}/master_pareto_picked3.{{png,pdf}}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
