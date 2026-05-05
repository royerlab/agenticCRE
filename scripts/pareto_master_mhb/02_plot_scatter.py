#!/usr/bin/env python3
"""Master Pareto scatter for MHB @ 16hpf candidate CRE sequences.

Reads analysis/pareto_master_mhb/manifest.csv, computes simple_gap and
log_gap from the recorded target_mean / background_mean, identifies the
Pareto-optimal set per (specificity, target_mean) plane, picks 3 highlight
candidates per panel (max-spec / max-activity / knee), and emits a 1x2
scatter coloured by design scheme.

Outputs (in analysis/pareto_master_mhb/):
  master_pareto_mhb_16hpf.png / .pdf
  metrics.csv
  top3_simple_gap.fasta
  top3_log_gap.fasta
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

EPS = 0.1
MANIFEST_PATH = Path("analysis/pareto_master_mhb/manifest.csv")
OUT_DIR = Path("analysis/pareto_master_mhb")

SCHEME_COLOURS = {
    "AutoDesign":        "#1f77b4",  # blue
    "ISM":               "#ff7f0e",  # orange
    "ISM-pareto-sweep":  "#d62728",  # red (4-objective seed sweep)
    "ISM-locus":         "#2ca02c",  # green
}
LOCUS_MARKERS = {
    "MHB_default": "o",
    "pIGLET14a":   "s",
    "pIGLET24b":   "^",
}


def pareto_indices(xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Return indices of points not dominated by any other point.

    A point is dominated if some other point has both larger x AND larger y.
    """
    n = len(xs)
    keep = np.ones(n, dtype=bool)
    for i in range(n):
        if not keep[i]:
            continue
        # vectorised: any point strictly greater on both axes?
        dom = (xs > xs[i]) & (ys > ys[i])
        if dom.any():
            keep[i] = False
    return np.where(keep)[0]


def pick_topn(df: pd.DataFrame, x_col: str, n: int = 5) -> list[str]:
    """Return seq_ids for n highlight points along the Pareto front.

    Always includes max_x (max specificity) and max_y (max activity).
    The remaining n-2 points are picked along the front by even x-quantiles
    so the trade-off curve is sampled across its full range (e.g. for
    log_gap this naturally surfaces the ~0.8 mid-range regime).
    """
    pf_idx = pareto_indices(df[x_col].values, df["target_mean"].values)
    pf = df.iloc[pf_idx].sort_values(x_col).reset_index(drop=True)
    if pf.empty:
        return []
    if len(pf) <= n:
        return list(pf["seq_id"])

    chosen_idx = {0, len(pf) - 1}  # min-x and max-x endpoints
    chosen_idx.add(int(pf["target_mean"].idxmax()))  # max activity

    # Fill remaining slots with x-quantile picks along the front.
    if len(chosen_idx) < n:
        remaining = n - len(chosen_idx)
        # Quantiles strictly inside (0, 1).
        qs = np.linspace(0, 1, remaining + 2)[1:-1]
        x_vals = pf[x_col].values
        targets = np.quantile(x_vals, qs)
        for tx in targets:
            cand_idx = int(np.argmin(np.abs(x_vals - tx)))
            # Walk to nearest free slot if collision.
            for offset in range(len(pf)):
                for trial in (cand_idx + offset, cand_idx - offset):
                    if 0 <= trial < len(pf) and trial not in chosen_idx:
                        chosen_idx.add(trial)
                        break
                if len(chosen_idx) == n:
                    break
            if len(chosen_idx) == n:
                break

    return [pf.loc[idx, "seq_id"] for idx in sorted(chosen_idx)]


def plot_panel(ax, df: pd.DataFrame, x_col: str, x_label: str,
               highlight_ids: list[str]) -> None:
    for scheme, sub in df.groupby("scheme"):
        for locus, sub2 in sub.groupby("native_locus"):
            ax.scatter(
                sub2[x_col], sub2["target_mean"],
                c=SCHEME_COLOURS.get(scheme, "grey"),
                marker=LOCUS_MARKERS.get(locus, "o"),
                s=55, alpha=0.75, edgecolor="white", linewidth=0.6,
                label=f"{scheme} ({locus})" if locus != "MHB_default" else scheme,
            )

    # Pareto front line (sorted by x).
    pf_idx = pareto_indices(df[x_col].values, df["target_mean"].values)
    pf = df.iloc[pf_idx].sort_values(x_col)
    ax.plot(pf[x_col], pf["target_mean"], color="black",
            linestyle="--", linewidth=0.8, alpha=0.4, zorder=1)

    # Highlight top-3.
    hi = df[df["seq_id"].isin(highlight_ids)]
    ax.scatter(hi[x_col], hi["target_mean"],
               s=200, facecolor="none", edgecolor="black",
               linewidth=1.6, zorder=5)
    for _, row in hi.iterrows():
        ax.annotate(
            row["seq_id"],
            (row[x_col], row["target_mean"]),
            xytext=(6, 6), textcoords="offset points",
            fontsize=8, color="black",
        )

    ax.set_xlabel(x_label)
    ax.set_ylabel("MHB activity (target_mean)")
    ax.grid(True, linestyle=":", linewidth=0.5, alpha=0.6)


def write_top3_fasta(df: pd.DataFrame, ids: list[str], path: Path,
                     metric_label: str) -> None:
    sub = df[df["seq_id"].isin(ids)].drop_duplicates("seq_id")
    with path.open("w") as f:
        for _, r in sub.iterrows():
            f.write(
                f">{r['seq_id']} scheme={r['scheme']} "
                f"locus={r['native_locus']} "
                f"target_mean={r['target_mean']:.4f} "
                f"background_mean={r['background_mean']:.4f} "
                f"simple_gap={r['simple_gap']:.4f} "
                f"log_gap={r['log_gap']:.4f} "
                f"selected_for={metric_label}\n"
            )
            f.write(r["sequence"] + "\n")


def main() -> int:
    df = pd.read_csv(MANIFEST_PATH)
    df["target_mean"] = df["target_mean"].astype(float)
    df["background_mean"] = df["background_mean"].astype(float)

    df["simple_gap"] = df["target_mean"] - df["background_mean"]
    df["log_gap"] = np.log(
        (df["target_mean"] + EPS) / (df["background_mean"] + EPS)
    )

    # Dedupe identical sequences - keep the row with the highest target_mean.
    df = df.sort_values("target_mean", ascending=False).drop_duplicates("sequence")
    df = df.reset_index(drop=True)

    # Mark Pareto-front membership in metrics.csv
    df["on_pareto_simple"] = False
    df.loc[df.index[pareto_indices(df["simple_gap"].values,
                                   df["target_mean"].values)],
           "on_pareto_simple"] = True
    df["on_pareto_log"] = False
    df.loc[df.index[pareto_indices(df["log_gap"].values,
                                   df["target_mean"].values)],
           "on_pareto_log"] = True

    top_simple = pick_topn(df, "simple_gap", n=5)
    top_log = pick_topn(df, "log_gap", n=5)

    # Plot
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5), sharey=True)
    plot_panel(axes[0], df, "simple_gap", "simple gap (target - background)",
               top_simple)
    plot_panel(axes[1], df, "log_gap",
               f"log gap   log((T+{EPS})/(B+{EPS}))", top_log)

    # Single shared legend (dedupe entries from both panels).
    handles, labels = [], []
    for ax in axes:
        for h, l in zip(*ax.get_legend_handles_labels()):
            if l not in labels:
                handles.append(h)
                labels.append(l)
    fig.legend(handles, labels, loc="upper center",
               bbox_to_anchor=(0.5, 1.02), ncol=min(len(labels), 5),
               frameon=False, fontsize=9)

    fig.suptitle("MHB @ 16hpf candidate CRE Pareto landscape "
                 "(N={} unique sequences)".format(len(df)), y=1.06)
    plt.tight_layout()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_DIR / "master_pareto_mhb_16hpf.png", dpi=200,
                bbox_inches="tight")
    fig.savefig(OUT_DIR / "master_pareto_mhb_16hpf.pdf",
                bbox_inches="tight")

    df.to_csv(OUT_DIR / "metrics.csv", index=False)
    write_top3_fasta(df, top_simple, OUT_DIR / "top5_simple_gap.fasta",
                     "Pareto-front sweep on simple_gap")
    write_top3_fasta(df, top_log, OUT_DIR / "top5_log_gap.fasta",
                     "Pareto-front sweep on log_gap")

    print(f"Plotted {len(df)} unique sequences -> {OUT_DIR}")
    print(f"  Top-5 (simple_gap panel): {top_simple}")
    print(f"  Top-5 (log_gap panel):    {top_log}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
