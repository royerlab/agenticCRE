#!/usr/bin/env python3
"""Scatter of all 146 candidates colored by MHB-grammar score.

x = log_gap (specificity)
y = target_mean (predicted MHB activity)
colour = mhb_score (cividis)

Reads analysis/pareto_master_mhb/motif_family/all_seqs_mhb_score.csv
(produced by 05_mhb_grammar_scan.py).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

SCORE_CSV = Path("analysis/pareto_master_mhb/motif_family/all_seqs_mhb_score.csv")
OUT_DIR = Path("analysis/pareto_master_mhb/motif_family")
N_LABEL = 8  # annotate the N highest-scoring candidates


def main() -> int:
    df = pd.read_csv(SCORE_CSV).rename(columns={"sequence": "seq_id"})
    # Drop any candidates without metric values (shouldn't happen, but safe).
    df = df.dropna(subset=["target_mean", "log_gap", "mhb_score"])

    fig, ax = plt.subplots(figsize=(9, 6.5))

    sc = ax.scatter(
        df["log_gap"], df["target_mean"],
        c=df["mhb_score"], cmap="cividis",
        s=58, alpha=0.9, edgecolor="white", linewidth=0.5,
    )

    cb = fig.colorbar(sc, ax=ax, fraction=0.045, pad=0.02)
    cb.set_label("MHB-grammar score\n(positive - anti, weighted)")

    # Annotate the top-N by MHB score so the strong-grammar candidates stand
    # out without cluttering the scatter.
    top = df.nlargest(N_LABEL, "mhb_score")
    for _, r in top.iterrows():
        ax.annotate(
            r["seq_id"],
            (r["log_gap"], r["target_mean"]),
            xytext=(6, 4), textcoords="offset points",
            fontsize=7.5, color="black",
        )
        ax.scatter(r["log_gap"], r["target_mean"], s=140,
                   facecolor="none", edgecolor="black", linewidth=1.0,
                   zorder=5)

    ax.set_xlabel("log_gap   log((T+0.1)/(B+0.1))   - specificity")
    ax.set_ylabel("target_mean   - predicted MHB activity")
    ax.set_title(
        f"Master candidate scatter: activity vs specificity, "
        f"coloured by MHB-grammar score\n"
        f"(N={len(df)} unique sequences; top {N_LABEL} by MHB score "
        f"highlighted)",
        fontsize=11, loc="left",
    )
    ax.grid(True, linestyle=":", linewidth=0.5, alpha=0.6)
    plt.tight_layout()

    out_png = OUT_DIR / "scatter_target_loggap_by_mhb_score.png"
    out_pdf = OUT_DIR / "scatter_target_loggap_by_mhb_score.pdf"
    fig.savefig(out_png, dpi=240, bbox_inches="tight")
    fig.savefig(out_pdf, bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {out_png}")
    print(f"  wrote {out_pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
