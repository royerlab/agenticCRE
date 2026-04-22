#!/usr/bin/env python3
"""
Motif position maps for ISM-designed MHB enhancers.

Adapts the peak parts list visualization (09i_motif_position_maps_v2.py)
for 200bp synthetic enhancers optimized at different timepoints.

Color scheme encodes temporal role:
  - CORE (all timepoints): gray
  - EARLY-enriched (14-21): blue
  - MID-enriched (48-58): green
  - LATE-enriched (72-82): red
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

# Publication figure settings
matplotlib.rcParams.update(matplotlib.rcParamsDefault)
matplotlib.rcParams['font.family'] = 'Arial'
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"]  = 42
matplotlib.rcParams["savefig.dpi"]  = 300

RESULTS = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell"
MEME = "/home/yang-joon.kim/.conda/envs/gReLu/lib/python3.10/site-packages/grelu/resources/meme/jaspar_2024_consensus.meme"
FIGS = f"{RESULTS}/figures"

TARGET_TPS = ["14-21", "48-58", "72-82"]

# ── Temporal classification from our motif analysis ──
# Core: present in all 3 timepoints at λ=0.1
CORE_MOTIFS = {
    "ELF_SPI", "MEIS_PBX", "NKX2", "HNF_POU4F", "PRDM_ZNF",
    "EWSR1-FLI1", "PLAG_ZNF", "ZFP14", "E2F_ZNF", "ZNF528",
    "ZNF770", "ZNF582", "ZKSCAN3", "ZNF",
}

# Early-enriched (14-21 hpf dominant or early-only)
EARLY_MOTIFS = {
    "SOX_SRY", "NEURO_TCF", "ZBED_ZBTB", "ARID5A", "YY2",
    "DMRT_SOX", "SP_ZNF", "SREBF", "NFYB", "LEF1_TCF",
}

# Mid-enriched (48-58 hpf dominant)
MID_MOTIFS = {
    "BHLHE_OLIG", "GSC_PITX", "FOXI_FOXO", "NFI_TLX",
    "POU2F_POU3F", "DRGX_ETV", "ZNF692", "ZNF768",
    "GLIS_ZIC", "ZIC_ZNF", "NR1H_RXR",
}

# Late-enriched (72-82 hpf dominant)
LATE_MOTIFS = {
    "FOS_JUN", "ZNF384", "HES_SREBF", "PKNOX_TGIF",
    "PAX_PHOX2", "HOXB_LHX", "HOXC_HOXD", "MAF_ZNF",
    "ARID", "ZFX", "ZSCAN21", "ELK_ETV", "ZNF354A",
    "CTCF", "CDX_HOXA", "DUX",
}

TEMPORAL_COLORS = {
    "core": "#888888",
    "early": "#1f77b4",
    "mid": "#2ca02c",
    "late": "#d62728",
    "other": "#cccccc",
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


def plot_single_sequence_motif_map(seq, seq_label, hits_df, ax, highlight_temporal=None):
    """
    Plot motif position map for a single 200bp sequence on a given axis.

    hits_df: DataFrame with columns [motif, start, end, strand, tf_name, temporal_class]
    highlight_temporal: if set, make non-matching motifs semi-transparent
    """
    seq_len = len(seq)

    # Group hits by TF, sorted by temporal class then position
    tf_groups = hits_df.groupby("tf_name")

    # Order: core first, then early, mid, late, other
    class_order = {"core": 0, "early": 1, "mid": 2, "late": 3, "other": 4}
    tf_list = []
    for tf, grp in tf_groups:
        cls = grp["temporal_class"].iloc[0]
        tf_list.append((tf, cls, class_order.get(cls, 5), grp))

    tf_list.sort(key=lambda x: (x[2], x[0]))

    # Limit to top motifs
    tf_list = tf_list[:12]
    n_tracks = len(tf_list)

    # Sequence bar at top
    ax.barh(n_tracks, seq_len, left=0, height=0.55,
            color="#f0f0f0", edgecolor="#999999", linewidth=0.5)
    ax.text(seq_len / 2, n_tracks, f"{seq_len} bp",
            ha="center", va="center", fontsize=7, color="#555555")

    # Motif hits
    for track_i, (tf, cls, _, grp) in enumerate(tf_list):
        color = TEMPORAL_COLORS.get(cls, "#cccccc")
        alpha = 0.85
        if highlight_temporal and cls != highlight_temporal and cls != "core":
            alpha = 0.25

        for _, hit in grp.iterrows():
            width = hit["end"] - hit["start"]
            edgecolor = "black" if cls != "other" else "#aaaaaa"
            ax.barh(track_i, width, left=hit["start"],
                    height=0.55, color=color, edgecolor=edgecolor,
                    linewidth=0.4, alpha=alpha)
            # Strand arrow
            if hit["strand"] == "+":
                ax.annotate("", xy=(hit["end"], track_i),
                            xytext=(hit["end"] - 3, track_i),
                            arrowprops=dict(arrowstyle="->", color="black", lw=0.5))

    # Y-axis labels with temporal class indicator
    labels = []
    label_colors = []
    for tf, cls, _, _ in tf_list:
        labels.append(tf)
        label_colors.append(TEMPORAL_COLORS.get(cls, "black"))

    ax.set_yticks(list(range(n_tracks)) + [n_tracks])
    ax.set_yticklabels(labels + ["Seq"], fontsize=7)
    for i, color in enumerate(label_colors):
        ax.get_yticklabels()[i].set_color(color)
        ax.get_yticklabels()[i].set_fontweight("bold" if color != "#888888" else "normal")

    ax.set_xlim(-3, seq_len + 3)
    ax.set_ylim(-0.5, n_tracks + 1)
    ax.set_title(seq_label, fontsize=10, fontweight="bold", pad=4)
    ax.grid(axis="x", alpha=0.2)
    ax.grid(axis="y", visible=False)


def main():
    os.makedirs(FIGS, exist_ok=True)

    print("Loading sequences and running FIMO...", flush=True)

    # Load sequences
    sequences = {}
    for tp in TARGET_TPS:
        # λ=0.1 (temporal objective)
        f = f"{RESULTS}/temporal_objective/tp_{tp}_lambda_0.1/summary.json"
        d = json.load(open(f))
        sequences[tp] = d["best_sequence"]
        print(f"  {tp} λ=0.1: {d['best_sequence'][:40]}... (score={d['best_score']:.3f})")

    # Run FIMO on all sequences
    all_hits = {}
    for tp, seq in sequences.items():
        hits = scan_sequences(
            seqs=[seq], motifs=MEME, seq_ids=[f"MHB_{tp}"], pthresh=0.001
        )
        # Parse TF names and classify
        if len(hits) > 0:
            hits["tf_name"] = hits["motif"].apply(parse_tf)
            hits["temporal_class"] = hits["tf_name"].apply(classify_motif)
        all_hits[tp] = hits
        print(f"  {tp}: {len(hits)} motif hits")

    # ── Figure 1: Side-by-side motif maps (3 panels) ──
    print("\nGenerating motif position maps...", flush=True)

    fig, axes = plt.subplots(3, 1, figsize=(14, 12), sharex=True)

    tp_labels = {
        "14-21": "MHB @ 14-21 hpf (early)\nλ=0.1 | target=1.31 | log-gap=1.20",
        "48-58": "MHB @ 48-58 hpf (mid)\nλ=0.1 | target=3.09 | log-gap=2.10",
        "72-82": "MHB @ 72-82 hpf (late)\nλ=0.1 | target=2.80 | log-gap=1.65",
    }

    temporal_highlight = {"14-21": "early", "48-58": "mid", "72-82": "late"}

    for ax, tp in zip(axes, TARGET_TPS):
        hits = all_hits[tp]
        if len(hits) > 0:
            plot_single_sequence_motif_map(
                sequences[tp], tp_labels[tp], hits, ax,
                highlight_temporal=temporal_highlight[tp]
            )
        ax.set_xlabel("")

    axes[-1].set_xlabel("Position within designed sequence (bp)", fontsize=10)

    # Legend
    legend_patches = [
        mpatches.Patch(color=TEMPORAL_COLORS["core"], label="Core MHB (all TPs)"),
        mpatches.Patch(color=TEMPORAL_COLORS["early"], label="Early-enriched (14-21)"),
        mpatches.Patch(color=TEMPORAL_COLORS["mid"], label="Mid-enriched (48-58)"),
        mpatches.Patch(color=TEMPORAL_COLORS["late"], label="Late-enriched (72-82)"),
        mpatches.Patch(color=TEMPORAL_COLORS["other"], label="Other"),
    ]
    fig.legend(handles=legend_patches, loc="upper right", fontsize=9,
               bbox_to_anchor=(0.98, 0.98), framealpha=0.9)

    fig.suptitle("Synthetic MHB Enhancer Motif Architecture\n"
                 "(temporal_log_gap objective, λ=0.1 | JASPAR 2024, FIMO p<0.001)",
                 fontsize=13, fontweight="bold", y=1.01)
    plt.tight_layout()

    for ext in ["png", "pdf"]:
        fig.savefig(f"{FIGS}/designed_sequence_motif_maps.{ext}",
                    dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved designed_sequence_motif_maps.png/pdf")

    # ── Figure 2: Compact summary — motif class composition per sequence ──
    print("\nGenerating motif composition summary...", flush=True)

    fig, axes = plt.subplots(1, 3, figsize=(12, 4))

    for ax, tp in zip(axes, TARGET_TPS):
        hits = all_hits[tp]
        if len(hits) == 0:
            continue
        class_counts = hits["temporal_class"].value_counts()
        classes = ["core", "early", "mid", "late", "other"]
        counts = [class_counts.get(c, 0) for c in classes]
        colors = [TEMPORAL_COLORS[c] for c in classes]

        bars = ax.bar(classes, counts, color=colors, edgecolor="black", linewidth=0.5)
        ax.set_title(f"MHB @ {tp} hpf", fontsize=11, fontweight="bold")
        ax.set_ylabel("# motif hits" if tp == "14-21" else "")
        ax.set_ylim(0, max(max(counts) + 5, 30))

        for bar, count in zip(bars, counts):
            if count > 0:
                ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                        str(count), ha="center", fontsize=9)

    fig.suptitle("Motif Temporal Class Composition\n(λ=0.1 designed sequences)",
                 fontsize=12, fontweight="bold")
    plt.tight_layout()

    for ext in ["png", "pdf"]:
        fig.savefig(f"{FIGS}/motif_class_composition.{ext}",
                    dpi=300, bbox_inches="tight")
    plt.close()
    print(f"  Saved motif_class_composition.png/pdf")

    print(f"\nAll figures at: {FIGS}/")


if __name__ == "__main__":
    main()
