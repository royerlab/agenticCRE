#!/usr/bin/env python3
"""
Motif position maps v2 — temporal motifs highlighted, core collapsed.

Changes from v1:
- Core motifs collapsed into a single "Core MHB" summary track (top 5 shown)
- Temporal motifs (early/mid/late) get individual tracks — these are the story
- "Other" motifs omitted to reduce noise
- Each panel highlights the motifs matching that sequence's timepoint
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

matplotlib.rcParams.update(matplotlib.rcParamsDefault)
matplotlib.rcParams['font.family'] = 'Arial'
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"]  = 42
matplotlib.rcParams["savefig.dpi"]  = 300

RESULTS = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell"
MEME = "/home/yang-joon.kim/.conda/envs/gReLu/lib/python3.10/site-packages/grelu/resources/meme/jaspar_2024_consensus.meme"
FIGS = f"{RESULTS}/figures"

TARGET_TPS = ["14-21", "48-58", "72-82"]

# ── Temporal classification ──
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
    "core": "#999999",
    "early": "#1f77b4",
    "mid": "#2ca02c",
    "late": "#d62728",
}

TEMPORAL_LABELS = {
    "early": "Early (14-21 hpf)",
    "mid": "Mid (48-58 hpf)",
    "late": "Late (72-82 hpf)",
}


def parse_tf(motif_id):
    parts = motif_id.split(":")
    return parts[1] if len(parts) >= 2 else motif_id


def classify_motif(tf_name):
    if tf_name in CORE_MOTIFS:
        return "core"
    elif tf_name in EARLY_MOTIFS:
        return "early"
    elif tf_name in MID_MOTIFS:
        return "mid"
    elif tf_name in LATE_MOTIFS:
        return "late"
    return "other"


def plot_sequence_panel(seq, seq_label, hits_df, ax, target_class):
    """
    Plot motif map with:
    - 1 collapsed "Core MHB" track at the top (gray, top 5 core TFs merged)
    - Individual tracks for early (blue), mid (green), late (red) motifs
    - Motifs matching target_class are fully opaque; others semi-transparent
    """
    seq_len = len(seq)

    # Separate core vs temporal hits
    core_hits = hits_df[hits_df["temporal_class"] == "core"]
    early_hits = hits_df[hits_df["temporal_class"] == "early"]
    mid_hits = hits_df[hits_df["temporal_class"] == "mid"]
    late_hits = hits_df[hits_df["temporal_class"] == "late"]

    # Build track list: temporal TFs get individual tracks, sorted by hit count
    tracks = []  # (label, color, hits_subset, temporal_class)

    for cls, cls_hits, color in [
        ("early", early_hits, TEMPORAL_COLORS["early"]),
        ("mid", mid_hits, TEMPORAL_COLORS["mid"]),
        ("late", late_hits, TEMPORAL_COLORS["late"]),
    ]:
        if len(cls_hits) == 0:
            continue
        # Individual tracks per TF, sorted by number of hits
        for tf, tf_grp in cls_hits.groupby("tf_name"):
            tracks.append((tf, color, tf_grp, cls))

    # Sort temporal tracks: matching class first, then by hit count
    def sort_key(t):
        label, color, grp, cls = t
        class_priority = 0 if cls == target_class else 1
        return (class_priority, cls, -len(grp))
    tracks.sort(key=sort_key)

    # Limit to avoid overcrowding
    tracks = tracks[:15]

    # Add core as collapsed track at the end (will be at top of plot)
    n_temporal = len(tracks)

    # ── Draw ──
    total_tracks = n_temporal + 1 + 1  # temporal + core + seq bar

    # Sequence bar at top
    seq_y = n_temporal + 1
    ax.barh(seq_y, seq_len, left=0, height=0.5,
            color="#f0f0f0", edgecolor="#aaaaaa", linewidth=0.5)
    ax.text(seq_len / 2, seq_y, f"{seq_len} bp",
            ha="center", va="center", fontsize=7, color="#666666")

    # Core MHB collapsed track
    core_y = n_temporal
    if len(core_hits) > 0:
        # Show top 5 core TFs by hit count
        top_core_tfs = core_hits["tf_name"].value_counts().head(5).index.tolist()
        core_top = core_hits[core_hits["tf_name"].isin(top_core_tfs)]
        for _, hit in core_top.iterrows():
            width = hit["end"] - hit["start"]
            ax.barh(core_y, width, left=hit["start"],
                    height=0.45, color=TEMPORAL_COLORS["core"],
                    edgecolor="#bbbbbb", linewidth=0.3, alpha=0.6)
        n_core = len(core_hits)
        core_label = f"Core MHB ({n_core} hits)"
    else:
        core_label = "Core MHB (0)"

    # Temporal tracks
    for track_i, (tf, color, grp, cls) in enumerate(tracks):
        alpha = 0.9 if cls == target_class else 0.35
        edgecolor = "black" if cls == target_class else "#999999"
        lw = 0.6 if cls == target_class else 0.3

        for _, hit in grp.iterrows():
            width = hit["end"] - hit["start"]
            ax.barh(track_i, width, left=hit["start"],
                    height=0.5, color=color, edgecolor=edgecolor,
                    linewidth=lw, alpha=alpha)

    # Y-axis labels
    labels = [t[0] for t in tracks] + [core_label, "Seq"]
    label_colors = []
    for t in tracks:
        c = t[1]
        if t[3] != target_class:
            # Dim non-matching labels
            c = "#aaaaaa"
        label_colors.append(c)
    label_colors.append(TEMPORAL_COLORS["core"])
    label_colors.append("black")

    ax.set_yticks(list(range(len(labels))))
    ax.set_yticklabels(labels, fontsize=7)
    for i, c in enumerate(label_colors):
        tick = ax.get_yticklabels()[i]
        tick.set_color(c)
        # Bold the target-class labels
        if i < n_temporal and tracks[i][3] == target_class:
            tick.set_fontweight("bold")

    # Add a thin horizontal separator between temporal and core
    ax.axhline(y=core_y - 0.5, color="#cccccc", linewidth=0.5, linestyle="--")

    ax.set_xlim(-3, seq_len + 3)
    ax.set_ylim(-0.5, seq_y + 0.8)
    ax.set_title(seq_label, fontsize=10, fontweight="bold", pad=6)
    ax.grid(axis="x", alpha=0.15)
    ax.grid(axis="y", visible=False)


def main():
    os.makedirs(FIGS, exist_ok=True)

    print("Loading sequences and running FIMO...", flush=True)

    sequences = {}
    for tp in TARGET_TPS:
        f = f"{RESULTS}/temporal_objective/tp_{tp}_lambda_0.1/summary.json"
        d = json.load(open(f))
        sequences[tp] = d["best_sequence"]
        print(f"  {tp} λ=0.1: score={d['best_score']:.3f}, T={d['target_mean']:.3f}")

    all_hits = {}
    for tp, seq in sequences.items():
        hits = scan_sequences(
            seqs=[seq], motifs=MEME, seq_ids=[f"MHB_{tp}"], pthresh=0.001
        )
        if len(hits) > 0:
            hits["tf_name"] = hits["motif"].apply(parse_tf)
            hits["temporal_class"] = hits["tf_name"].apply(classify_motif)
        all_hits[tp] = hits
        n_by_class = hits["temporal_class"].value_counts().to_dict() if len(hits) > 0 else {}
        print(f"  {tp}: {len(hits)} hits — core:{n_by_class.get('core',0)} "
              f"early:{n_by_class.get('early',0)} mid:{n_by_class.get('mid',0)} "
              f"late:{n_by_class.get('late',0)} other:{n_by_class.get('other',0)}")

    # ── Figure: 3-panel stacked ──
    print("\nGenerating v2 motif maps (core collapsed, temporal highlighted)...", flush=True)

    fig, axes = plt.subplots(3, 1, figsize=(14, 14), sharex=True)

    tp_meta = {
        "14-21": ("early", "MHB @ 14-21 hpf (early)\nλ=0.1  |  target=1.31  |  log-gap=1.20"),
        "48-58": ("mid",   "MHB @ 48-58 hpf (mid)\nλ=0.1  |  target=3.09  |  log-gap=2.10"),
        "72-82": ("late",  "MHB @ 72-82 hpf (late)\nλ=0.1  |  target=2.80  |  log-gap=1.65"),
    }

    for ax, tp in zip(axes, TARGET_TPS):
        target_class, label = tp_meta[tp]
        hits = all_hits[tp]
        if len(hits) > 0:
            plot_sequence_panel(sequences[tp], label, hits, ax, target_class)

    axes[-1].set_xlabel("Position within designed sequence (bp)", fontsize=10)

    # Legend
    legend_patches = [
        mpatches.Patch(color=TEMPORAL_COLORS["core"], alpha=0.6, label="Core MHB (collapsed, top 5)"),
        mpatches.Patch(color=TEMPORAL_COLORS["early"], label="Early-enriched TFs (14-21 hpf)"),
        mpatches.Patch(color=TEMPORAL_COLORS["mid"], label="Mid-enriched TFs (48-58 hpf)"),
        mpatches.Patch(color=TEMPORAL_COLORS["late"], label="Late-enriched TFs (72-82 hpf)"),
    ]
    fig.legend(handles=legend_patches, loc="upper right", fontsize=9,
               bbox_to_anchor=(0.98, 0.98), framealpha=0.9)

    fig.suptitle("Synthetic MHB Enhancer — Temporal Motif Architecture\n"
                 "(bold = stage-matched motifs | gray = shared core | dim = other-stage motifs)",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()

    for ext in ["png", "pdf"]:
        fig.savefig(f"{FIGS}/designed_sequence_motif_maps_v2.{ext}",
                    dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved designed_sequence_motif_maps_v2.png/pdf")
    print(f"\nFigures at: {FIGS}/")


if __name__ == "__main__":
    main()
