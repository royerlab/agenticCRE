#!/usr/bin/env python3
"""
Composite figure: motif architecture (left) + temporal expression profile (right).

Left 3 rows: 200bp designed sequences with TF motifs color-coded by temporal role
Right panel: MHB predicted expression across all timepoints (3 colored curves)

Color scheme:
  blue  = early (14-21 hpf)
  green = mid   (48-58 hpf)
  red   = late  (72-82 hpf)
"""

import json, warnings, os, sys
warnings.filterwarnings("ignore", category=FutureWarning)
from grelu.interpret.motifs import scan_sequences
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.gridspec as gridspec

matplotlib.rcParams.update(matplotlib.rcParamsDefault)
matplotlib.rcParams['font.family'] = 'Arial'
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"]  = 42
matplotlib.rcParams["savefig.dpi"]  = 300

RESULTS = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell"
MEME = "/home/yang-joon.kim/.conda/envs/gReLu/lib/python3.10/site-packages/grelu/resources/meme/jaspar_2024_consensus.meme"
FIGS = f"{RESULTS}/figures"

TARGET_TPS = ["14-21", "48-58", "72-82"]
ALL_TPS = ["3-4", "5-6", "7-9", "10-12", "14-21", "24-34", "36-46",
           "48-58", "60-70", "72-82", "84-94", "96-106", "108-118", "120"]

SEQUENCE_COLORS = {
    "14-21": "#1f77b4",  # blue
    "48-58": "#2ca02c",  # green
    "72-82": "#d62728",  # red
}

# ── Temporal motif classification ──
CORE_MOTIFS = {
    "ELF_SPI", "MEIS_PBX", "NKX2", "HNF_POU4F", "PRDM_ZNF",
    "EWSR1-FLI1", "PLAG_ZNF", "ZFP14", "E2F_ZNF", "ZNF528",
    "ZNF770", "ZNF582", "ZKSCAN3", "ZNF",
}
EARLY_MOTIFS = {
    "SOX_SRY", "NEURO_TCF", "ZBED_ZBTB", "ARID5A", "YY2",
    "DMRT_SOX", "SP_ZNF", "SREBF", "NFYB", "LEF1_TCF",
}
MID_MOTIFS = {
    "BHLHE_OLIG", "GSC_PITX", "FOXI_FOXO", "NFI_TLX",
    "POU2F_POU3F", "DRGX_ETV", "ZNF692", "ZNF768",
    "GLIS_ZIC", "ZIC_ZNF", "NR1H_RXR",
}
LATE_MOTIFS = {
    "FOS_JUN", "ZNF384", "HES_SREBF", "PKNOX_TGIF",
    "PAX_PHOX2", "HOXB_LHX", "HOXC_HOXD", "MAF_ZNF",
    "ARID", "ZFX", "ZSCAN21", "ELK_ETV", "ZNF354A",
    "CTCF", "CDX_HOXA", "DUX",
}

TEMPORAL_COLORS = {
    "core": "#999999", "early": "#1f77b4", "mid": "#2ca02c", "late": "#d62728",
}


def parse_tf(motif_id):
    parts = motif_id.split(":")
    return parts[1] if len(parts) >= 2 else motif_id


def classify_motif(tf_name):
    if tf_name in CORE_MOTIFS: return "core"
    elif tf_name in EARLY_MOTIFS: return "early"
    elif tf_name in MID_MOTIFS: return "mid"
    elif tf_name in LATE_MOTIFS: return "late"
    return "other"


def draw_motif_panel(ax, seq, hits_df, target_class, title_line1, title_line2):
    """Draw a single motif map panel (same logic as v2 but compact)."""
    seq_len = len(seq)

    core_hits = hits_df[hits_df["temporal_class"] == "core"]
    temporal_hits = hits_df[hits_df["temporal_class"].isin(["early", "mid", "late"])]

    # Build temporal tracks (target class first, then others)
    tracks = []
    for cls in ["early", "mid", "late"]:
        cls_hits = temporal_hits[temporal_hits["temporal_class"] == cls]
        if len(cls_hits) == 0:
            continue
        for tf, tf_grp in cls_hits.groupby("tf_name"):
            tracks.append((tf, TEMPORAL_COLORS[cls], tf_grp, cls))

    # Sort: target class first, then by hit count
    def sort_key(t):
        return (0 if t[3] == target_class else 1, t[3], -len(t[2]))
    tracks.sort(key=sort_key)
    tracks = tracks[:12]

    n_temporal = len(tracks)
    core_y = n_temporal
    seq_y = n_temporal + 1

    # Sequence bar
    ax.barh(seq_y, seq_len, left=0, height=0.45,
            color="#f0f0f0", edgecolor="#aaaaaa", linewidth=0.5)
    ax.text(seq_len / 2, seq_y, f"{seq_len} bp",
            ha="center", va="center", fontsize=6, color="#666666")

    # Core collapsed track
    if len(core_hits) > 0:
        top_core = core_hits[core_hits["tf_name"].isin(
            core_hits["tf_name"].value_counts().head(5).index)]
        for _, hit in top_core.iterrows():
            ax.barh(core_y, hit["end"] - hit["start"], left=hit["start"],
                    height=0.4, color="#999999", edgecolor="#bbbbbb",
                    linewidth=0.3, alpha=0.5)

    # Temporal tracks
    for track_i, (tf, color, grp, cls) in enumerate(tracks):
        alpha = 0.9 if cls == target_class else 0.3
        ec = "black" if cls == target_class else "#aaaaaa"
        lw = 0.6 if cls == target_class else 0.3
        for _, hit in grp.iterrows():
            ax.barh(track_i, hit["end"] - hit["start"], left=hit["start"],
                    height=0.45, color=color, edgecolor=ec,
                    linewidth=lw, alpha=alpha)

    # Y labels
    labels = [t[0] for t in tracks] + [f"Core ({len(core_hits)})", ""]
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=6)
    for i, t in enumerate(tracks):
        tick = ax.get_yticklabels()[i]
        tick.set_color(t[1] if t[3] == target_class else "#aaaaaa")
        if t[3] == target_class:
            tick.set_fontweight("bold")
    ax.get_yticklabels()[n_temporal].set_color("#999999")

    ax.axhline(y=core_y - 0.5, color="#dddddd", linewidth=0.5, linestyle="--")
    ax.set_xlim(-2, seq_len + 2)
    ax.set_ylim(-0.5, seq_y + 0.6)
    ax.set_title(title_line1, fontsize=9, fontweight="bold", color=SEQUENCE_COLORS[target_class.replace("early","14-21").replace("mid","48-58").replace("late","72-82")], pad=2, loc="left")
    ax.text(0.99, 1.02, title_line2, transform=ax.transAxes, fontsize=7,
            ha="right", va="bottom", color="#666666")
    ax.grid(axis="x", alpha=0.15)
    ax.grid(axis="y", visible=False)


def draw_trajectory_panel(ax, expr_df):
    """Draw MHB expression over timepoints for all 3 sequences."""
    tp_idx_map = {tp: i for i, tp in enumerate(ALL_TPS)}

    for opt_tp in TARGET_TPS:
        sub = expr_df[(expr_df["opt_tp"] == opt_tp) & (expr_df["lambda"] == "λ=0.1")]
        sub = sub.copy()
        sub["tp_idx"] = sub["timepoint"].map(tp_idx_map)
        sub = sub.sort_values("tp_idx")

        color = SEQUENCE_COLORS[opt_tp]
        ax.plot(sub["tp_idx"], sub["mhb_expr"], "o-",
                color=color, linewidth=2.5, markersize=6, label=f"Opt @ {opt_tp} hpf",
                zorder=3)

        # Star at target timepoint
        target_row = sub[sub["timepoint"] == opt_tp]
        if len(target_row) > 0:
            ax.plot(target_row["tp_idx"].values[0], target_row["mhb_expr"].values[0],
                    "*", color=color, markersize=18, zorder=5,
                    markeredgecolor="white", markeredgewidth=0.8)

    # Mean background (average across the 3 sequences)
    for opt_tp in TARGET_TPS:
        sub = expr_df[(expr_df["opt_tp"] == opt_tp) & (expr_df["lambda"] == "λ=0.1")]
        sub = sub.copy()
        sub["tp_idx"] = sub["timepoint"].map(tp_idx_map)
        sub = sub.sort_values("tp_idx")
        color = SEQUENCE_COLORS[opt_tp]
        ax.fill_between(sub["tp_idx"], 0, sub["bg_mean"],
                         color=color, alpha=0.06)

    ax.set_xticks(range(len(ALL_TPS)))
    ax.set_xticklabels(ALL_TPS, rotation=45, ha="right", fontsize=8)
    ax.set_xlabel("Developmental Stage (hpf)", fontsize=10)
    ax.set_ylabel("Predicted MHB Expression", fontsize=10)
    ax.set_title("MHB Temporal Expression Profile", fontsize=11, fontweight="bold")
    ax.legend(fontsize=9, loc="upper right")
    ax.grid(True, alpha=0.2)
    ax.set_ylim(bottom=0)

    # Annotate stars
    ax.text(0.02, 0.95, "★ = optimization target", transform=ax.transAxes,
            fontsize=8, color="#666666", va="top")


def main():
    os.makedirs(FIGS, exist_ok=True)

    # ── Load temporal expression data ──
    expr_df = pd.read_csv(f"{FIGS}/temporal_objective_comparison.csv")

    # ── Load sequences and run FIMO ──
    print("Loading sequences and running FIMO...", flush=True)
    sequences = {}
    all_hits = {}
    for tp in TARGET_TPS:
        f = f"{RESULTS}/temporal_objective/tp_{tp}_lambda_0.1/summary.json"
        d = json.load(open(f))
        sequences[tp] = d["best_sequence"]

        hits = scan_sequences(
            seqs=[d["best_sequence"]], motifs=MEME,
            seq_ids=[f"MHB_{tp}"], pthresh=0.001
        )
        if len(hits) > 0:
            hits["tf_name"] = hits["motif"].apply(parse_tf)
            hits["temporal_class"] = hits["tf_name"].apply(classify_motif)
        all_hits[tp] = hits
        print(f"  {tp}: {len(hits)} hits")

    # ── Build composite figure ──
    print("Building composite figure...", flush=True)

    fig = plt.figure(figsize=(20, 14))
    gs = gridspec.GridSpec(3, 2, width_ratios=[2.2, 1], hspace=0.35, wspace=0.25,
                           left=0.06, right=0.97, top=0.92, bottom=0.06)

    # Left column: 3 motif map panels
    tp_meta = {
        "14-21": ("early", "MHB @ 14-21 hpf (early)", "λ=0.1 | T=1.31 | log-gap=1.20"),
        "48-58": ("mid",   "MHB @ 48-58 hpf (mid)",   "λ=0.1 | T=3.09 | log-gap=2.10"),
        "72-82": ("late",  "MHB @ 72-82 hpf (late)",  "λ=0.1 | T=2.80 | log-gap=1.65"),
    }

    for row, tp in enumerate(TARGET_TPS):
        ax_motif = fig.add_subplot(gs[row, 0])
        target_class, title1, title2 = tp_meta[tp]
        draw_motif_panel(ax_motif, sequences[tp], all_hits[tp], target_class, title1, title2)
        if row == 2:
            ax_motif.set_xlabel("Position within designed sequence (bp)", fontsize=9)

    # Right column: trajectory panel spanning all 3 rows
    ax_traj = fig.add_subplot(gs[:, 1])
    draw_trajectory_panel(ax_traj, expr_df)

    # Legend for motif panels
    legend_patches = [
        mpatches.Patch(color="#999999", alpha=0.5, label="Core MHB (shared)"),
        mpatches.Patch(color="#1f77b4", label="Early TFs (14-21 hpf)"),
        mpatches.Patch(color="#2ca02c", label="Mid TFs (48-58 hpf)"),
        mpatches.Patch(color="#d62728", label="Late TFs (72-82 hpf)"),
    ]
    fig.legend(handles=legend_patches, loc="upper center", ncol=4, fontsize=9,
               bbox_to_anchor=(0.40, 0.97), framealpha=0.9)

    fig.suptitle("Temporally-Specific Synthetic MHB Enhancers: Motif Architecture & Predicted Expression",
                 fontsize=14, fontweight="bold", y=0.99)

    for ext in ["png", "pdf"]:
        fig.savefig(f"{FIGS}/composite_motif_trajectory.{ext}",
                    dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved composite_motif_trajectory.png/pdf")
    print(f"\nFigure at: {FIGS}/composite_motif_trajectory.png")


if __name__ == "__main__":
    main()
