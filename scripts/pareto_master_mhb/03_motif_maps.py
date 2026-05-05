#!/usr/bin/env python3
"""Per-sequence TF motif maps in the zebrahub V3 'rank_synthetic_enhancers'
style: a thin grey bar represents the 200-bp sequence and motif hits are
drawn as small coloured boxes ABOVE it, coloured by TF family. Top-N
strongest hits are labelled with the TF name.

Adapted from
zebrahub-multiome-analysis/scripts/utils/rank_synthetic_enhancers.py
plot_peak_motif_map() (FAMILY_COLORS + tf_family + greedy y-stacking).

Inputs:  analysis/pareto_master_mhb/motif_scan/motif_hits_per_sequence.csv
         analysis/pareto_master_mhb/metrics.csv  (for title metadata)

Outputs: analysis/pareto_master_mhb/motif_plots/
           motif_map_<seq_id>.{png,pdf}     - one per candidate
           motif_map_combined.{png,pdf}     - 5-panel overview
"""

from __future__ import annotations

import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HITS_CSV    = Path("analysis/pareto_master_mhb/motif_scan/motif_hits_per_sequence.csv")
METRICS_CSV = Path("analysis/pareto_master_mhb/metrics.csv")
OUT_DIR     = Path("analysis/pareto_master_mhb/motif_plots")
SEQ_LEN     = 200
TOP_N_LABEL = 8     # strongest hits get TF name labels


# -- TF family classifier (lifted from rank_synthetic_enhancers.py:58-86) ---

TF_FAMILY_PATTERNS = [
    ("PAX",   re.compile(r"^PAX",   re.I)),
    ("SOX",   re.compile(r"^SOX",   re.I)),
    ("FOX",   re.compile(r"^FOX",   re.I)),
    ("HOX",   re.compile(r"^HOX|^HX[A-D]", re.I)),
    ("GATA",  re.compile(r"^GATA",  re.I)),
    ("TBX",   re.compile(r"^TBX|^T(BR|BX)|^TBR", re.I)),
    ("OTX",   re.compile(r"^OTX",   re.I)),
    ("EN",    re.compile(r"^EN[12]", re.I)),
    ("ETV",   re.compile(r"^ETV|^ETS|^FLI|^ELK", re.I)),
    ("KLF",   re.compile(r"^KLF|^SP[1-9]",  re.I)),
    ("NK",    re.compile(r"^NKX|^NK\d",     re.I)),
    ("MYC",   re.compile(r"^MYC|^MAX",      re.I)),
    ("ZF",    re.compile(r"^Z[NF]\d|^ZNF|^ZN\d|^ZBT", re.I)),
    ("HD",    re.compile(r"^DLX|^MSX|^EMX|^IRX|^LMX|^DBX|^GBX|^LHX|^POU|^DMBX|^OTX|^BARH|^MEIS|^PKNOX|^ISL|^RHOX|^MSANTD", re.I)),
    ("bHLH",  re.compile(r"^MYO[DG]?|^ASCL|^NEUROD|^TWIST|^HAND|^TAL|^MYF|^HER|^HEY|^E2F|^ARNT|^HIF", re.I)),
    ("HMG",   re.compile(r"^TCF|^LEF",      re.I)),
    ("RFX",   re.compile(r"^RFX",           re.I)),
    ("NR",    re.compile(r"^NR\d|^RAR|^RXR|^THR|^ESR|^GR|^PPAR|^HNF",   re.I)),
    ("IRF",   re.compile(r"^IRF",           re.I)),
    ("NFKB",  re.compile(r"^NFK|^REL",      re.I)),
    ("CREB",  re.compile(r"^CREB|^ATF|^JUN|^FOS|^MAF|^NRL", re.I)),
]

FAMILY_COLORS = {
    "PAX":  "#1f77b4", "SOX":  "#ff7f0e", "FOX":  "#2ca02c", "HOX":  "#d62728",
    "GATA": "#9467bd", "TBX":  "#8c564b", "OTX":  "#e377c2", "EN":   "#7f7f7f",
    "ETV":  "#bcbd22", "KLF":  "#17becf", "NK":   "#aec7e8", "MYC":  "#ffbb78",
    "ZF":   "#c8c8c8", "HD":   "#98df8a", "bHLH": "#ff9896", "HMG":  "#c5b0d5",
    "RFX":  "#c49c94", "NR":   "#f7b6d2", "IRF":  "#dbdb8d", "NFKB": "#9edae5",
    "CREB": "#393b79", "other":"#dddddd",
}


def tf_family(tf_name: str) -> str:
    if not isinstance(tf_name, str):
        return "other"
    for fam, pat in TF_FAMILY_PATTERNS:
        if pat.match(tf_name):
            return fam
    return "other"


# -- Drawing -----------------------------------------------------------------

def draw_motif_track(ax, hits: pd.DataFrame, seq_len: int = SEQ_LEN) -> int:
    """Draw the grey sequence bar + stacked motif rectangles on `ax`.

    Returns the number of hits actually drawn (== len(hits)).
    """
    # Grey sequence bar (thin, ~10% tall, vertically centred at y=0.50).
    ax.add_patch(mpatches.Rectangle(
        (0, 0.45), seq_len, 0.10,
        facecolor="#dddddd", edgecolor="none",
    ))

    if hits.empty:
        return 0

    # Greedy stacking ABOVE the bar across N rows so motifs don't overlap.
    n_rows = 7
    ys = np.linspace(0.65, 0.95, n_rows)
    row_endpos = [-1] * n_rows
    rec_y = []
    sorted_hits = hits.sort_values("start").reset_index(drop=True)
    for _, h in sorted_hits.iterrows():
        placed = False
        for r in range(n_rows):
            if h["start"] >= row_endpos[r] + 5:
                rec_y.append(ys[r])
                row_endpos[r] = h["end"]
                placed = True
                break
        if not placed:
            rec_y.append(ys[len(rec_y) % n_rows])
    sorted_hits = sorted_hits.copy()
    sorted_hits["y"] = rec_y
    sorted_hits["family"] = sorted_hits["tf_name"].apply(tf_family)

    for _, h in sorted_hits.iterrows():
        colour = FAMILY_COLORS.get(h["family"], "#999999")
        width = max(int(h["end"]) - int(h["start"]), 5)
        ax.add_patch(mpatches.Rectangle(
            (h["start"], h["y"] - 0.012),
            width, 0.024,
            facecolor=colour, edgecolor="black",
            linewidth=0.3, alpha=0.9, zorder=3,
        ))

    # TF-name labels on the strongest TOP_N hits (lowest p-value).
    top_hits = sorted_hits.nsmallest(TOP_N_LABEL, "fimo_p-value")
    for _, h in top_hits.iterrows():
        ax.text(
            h["start"] + (h["end"] - h["start"]) / 2,
            h["y"] + 0.02,
            str(h["tf_name"]).split(":")[0],
            fontsize=6.5, ha="center", color="#222", fontweight="bold",
        )

    # Family legend (only families present in this panel).
    present_fams = sorted(sorted_hits["family"].unique())
    handles = [
        mpatches.Patch(facecolor=FAMILY_COLORS.get(f, "#999"),
                       edgecolor="black", label=f)
        for f in present_fams
    ]
    ax.legend(handles=handles, loc="upper left",
              bbox_to_anchor=(1.005, 1.0), fontsize=7, frameon=False,
              title="TF family", title_fontsize=8)

    return len(sorted_hits)


def style_axes(ax, seq_len: int = SEQ_LEN) -> None:
    ax.set_xlim(-5, seq_len + 5)
    ax.set_ylim(0.30, 1.05)
    ax.set_xlabel("Position within sequence (bp)", fontsize=9)
    ax.set_yticks([])
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.grid(False)


def title_for(seq_id: str, metrics: pd.DataFrame, n_hits: int,
              n_unique_tfs: int) -> str:
    row = metrics[metrics["seq_id"] == seq_id]
    if row.empty:
        return f"{seq_id}  |  hits: {n_hits}  |  unique TFs: {n_unique_tfs}"
    r = row.iloc[0]
    return (
        f"{seq_id}  |  scheme: {r['scheme']}  |  locus: {r['native_locus']}  "
        f"({SEQ_LEN} bp)\n"
        f"target: {r['target_mean']:.3f}  |  bg: {r['background_mean']:.3f}  |  "
        f"simple_gap: {r['simple_gap']:.3f}  |  log_gap: {r['log_gap']:.3f}  |  "
        f"hits: {n_hits}  |  unique TFs: {n_unique_tfs}"
    )


def main() -> int:
    df = pd.read_csv(HITS_CSV)
    metrics = pd.read_csv(METRICS_CSV)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    seq_ids = list(df["sequence"].drop_duplicates())
    print(f"Loaded {len(df)} hits across {len(seq_ids)} sequences")

    # 1. Per-sequence individual figures.
    for sid in seq_ids:
        sub = df[df["sequence"] == sid]
        n_unique_tfs = sub["tf_name"].nunique()

        fig, ax = plt.subplots(figsize=(13, 3.4))
        n = draw_motif_track(ax, sub)
        style_axes(ax)
        ax.set_title(title_for(sid, metrics, n, n_unique_tfs),
                     fontsize=9, loc="left")
        fig.tight_layout()
        out_pdf = OUT_DIR / f"motif_map_{sid}.pdf"
        out_png = OUT_DIR / f"motif_map_{sid}.png"
        fig.savefig(out_pdf, bbox_inches="tight")
        fig.savefig(out_png, dpi=300, bbox_inches="tight")
        plt.close(fig)
        print(f"  wrote {out_png}  (n_hits={n}, unique_TFs={n_unique_tfs})")

    # 2. Combined multi-panel figure (one row per candidate).
    n_panels = len(seq_ids)
    fig, axes = plt.subplots(
        n_panels, 1,
        figsize=(13, 3.0 * n_panels),
        gridspec_kw={"hspace": 0.9},
    )
    if n_panels == 1:
        axes = [axes]
    for ax, sid in zip(axes, seq_ids):
        sub = df[df["sequence"] == sid]
        n_unique_tfs = sub["tf_name"].nunique()
        n = draw_motif_track(ax, sub)
        style_axes(ax)
        ax.set_title(title_for(sid, metrics, n, n_unique_tfs),
                     fontsize=9, loc="left")
    fig.suptitle(
        "TF motif maps - top-5 Pareto MHB candidates "
        "(JASPAR 2024 consensus, FIMO p<1e-3)",
        fontsize=12, y=0.995,
    )
    plt.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(OUT_DIR / "motif_map_combined.png",
                dpi=300, bbox_inches="tight")
    fig.savefig(OUT_DIR / "motif_map_combined.pdf",
                bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {OUT_DIR}/motif_map_combined.{{png,pdf}}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
