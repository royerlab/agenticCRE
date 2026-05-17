#!/usr/bin/env python3
"""
TF motif position maps for all key DanioCell-designed MHB enhancers.

Adapts peaks-parts-list 09i_motif_position_maps_v2.py style:
- One row per TF, motif positions shown as colored bars
- Sorted by enrichment (most-hit TFs first)

Sequences included:
  A. Cell-type-only (λ=0): 14-21, 24-34, 48-58, 72-82  (4 sequences)
  B. Joint temporal (λ=0.1): 14-21, 48-58, 72-82       (3 sequences)
  C. Baseline-normalized (λ=0.3): 14-21, 48-58, 72-82  (3 sequences)

Total: 10 individual motif maps + composite summary
"""

import json, os, sys, warnings
warnings.filterwarnings("ignore", category=FutureWarning)
from grelu.interpret.motifs import scan_sequences
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

matplotlib.rcParams.update(matplotlib.rcParamsDefault)
matplotlib.rcParams['font.family'] = 'Arial'
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
matplotlib.rcParams["savefig.dpi"] = 300

RESULTS = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell"
MEME = "/home/yang-joon.kim/.conda/envs/gReLu/lib/python3.10/site-packages/grelu/resources/meme/jaspar_2024_consensus.meme"
FIGS_DIR = f"{RESULTS}/figures/motif_maps_key_sequences"
os.makedirs(FIGS_DIR, exist_ok=True)

# Distinct colors for TF tracks (peaks-parts-list V2 palette)
TF_COLORS = [
    "#e41a1c", "#377eb8", "#4daf4a", "#984ea3", "#ff7f00",
    "#a65628", "#f781bf", "#999999", "#66c2a5", "#fc8d62",
    "#8da0cb", "#e78ac3", "#a6d854", "#ffd92f", "#e5c494",
]

TOP_N_TFS = 12  # max TFs per panel


def parse_tf(motif_id):
    parts = motif_id.split(":")
    return parts[1] if len(parts) >= 2 else motif_id


def load_key_sequences():
    """Load all 10 key sequences with metadata."""
    sequences = []
    # A. Cell-type-only
    for tp in ["14-21", "24-34", "48-58", "72-82"]:
        f = f"{RESULTS}/mhb_temporal/tp_{tp}/summary.json"
        if os.path.exists(f):
            d = json.load(open(f))
            sequences.append({
                "id": f"A_{tp}",
                "approach": "Cell-type only (λ=0)",
                "timepoint": tp,
                "seq": d["best_sequence"],
                "score": d["best_score"],
                "target": d["target_mean"],
                "bg": d["background_mean"],
            })
    # B. Joint temporal
    for tp in ["14-21", "48-58", "72-82"]:
        f = f"{RESULTS}/temporal_objective/tp_{tp}_lambda_0.1/summary.json"
        if os.path.exists(f):
            d = json.load(open(f))
            sequences.append({
                "id": f"B_{tp}",
                "approach": "Joint temporal (λ=0.1)",
                "timepoint": tp,
                "seq": d["best_sequence"],
                "score": d["best_score"],
                "target": d["target_mean"],
                "bg": d["background_mean"],
            })
    # C. Baseline-normalized
    for tp in ["14-21", "48-58", "72-82"]:
        f = f"{RESULTS}/baseline_normalized/tp_{tp}_lambda_0.3/summary.json"
        if os.path.exists(f):
            d = json.load(open(f))
            sequences.append({
                "id": f"C_{tp}",
                "approach": "Baseline-norm (λ=0.3)",
                "timepoint": tp,
                "seq": d["best_sequence"],
                "score": d["best_score"],
                "target": d["target_mean"],
                "bg": d["background_mean"],
            })
    return sequences


def plot_single_motif_map(seq_meta, hits_df, out_dir):
    """One motif map per sequence — peaks-parts-list V2 style."""
    seq_len = len(seq_meta["seq"])

    if len(hits_df) == 0:
        return None

    # Group hits by TF, ranked by # hits
    tf_counts = hits_df["tf_name"].value_counts()
    top_tfs = tf_counts.head(TOP_N_TFS).index.tolist()

    tf_hits = {tf: hits_df[hits_df["tf_name"] == tf] for tf in top_tfs}
    tf_color_map = {tf: TF_COLORS[i % len(TF_COLORS)] for i, tf in enumerate(top_tfs)}

    n_tracks = len(top_tfs)
    fig_height = max(2.5, 1.0 + n_tracks * 0.4)
    fig, ax = plt.subplots(figsize=(11, fig_height))

    # Sequence bar at top
    ax.barh(n_tracks, seq_len, left=0, height=0.6,
            color="#e0e0e0", edgecolor="#999999", linewidth=0.5)
    ax.text(seq_len / 2, n_tracks, f"{seq_len} bp",
            ha="center", va="center", fontsize=7, color="#555555")

    # Motif hits
    for track_i, tf in enumerate(top_tfs):
        color = tf_color_map[tf]
        for _, h in tf_hits[tf].iterrows():
            width = h["end"] - h["start"]
            ax.barh(track_i, width, left=h["start"],
                    height=0.6, color=color, edgecolor="black",
                    linewidth=0.3, alpha=0.85)

    # Y labels with hit counts
    labels = [f"{tf} ({tf_counts[tf]})" for tf in top_tfs] + ["Seq"]
    ax.set_yticks(list(range(n_tracks)) + [n_tracks])
    ax.set_yticklabels(labels, fontsize=8)
    ax.set_xlabel("Position within designed sequence (bp)", fontsize=9)
    ax.set_xlim(-3, seq_len + 3)
    ax.set_ylim(-0.5, n_tracks + 1)

    title = (f"{seq_meta['approach']} — MHB @ {seq_meta['timepoint']} hpf\n"
             f"log_gap={seq_meta['score']:.2f}  T={seq_meta['target']:.2f}  B={seq_meta['bg']:.2f}  "
             f"|  {n_tracks} TFs, {len(hits_df)} hits")
    ax.set_title(title, fontsize=10)
    ax.grid(axis="x", alpha=0.2)
    ax.grid(axis="y", visible=False)

    fig.tight_layout()
    fname = f"{seq_meta['id']}_{seq_meta['timepoint']}_motif_map"
    for ext in ["png", "pdf"]:
        fig.savefig(f"{out_dir}/{fname}.{ext}", bbox_inches="tight", dpi=300)
    plt.close(fig)

    return fname


def plot_composite_grid(sequences, all_hits, out_dir):
    """Composite figure: one panel per sequence (peaks-parts-list style)."""
    n_seqs = len(sequences)
    n_cols = 4
    n_rows = (n_seqs + n_cols - 1) // n_cols

    fig, axes = plt.subplots(n_rows, n_cols, figsize=(22, 5 * n_rows))
    axes_flat = axes.flatten() if n_rows > 1 else (axes if isinstance(axes, np.ndarray) else [axes])

    for idx, seq_meta in enumerate(sequences):
        ax = axes_flat[idx]
        hits_df = all_hits[seq_meta["id"]]
        seq_len = len(seq_meta["seq"])

        if len(hits_df) == 0:
            ax.text(0.5, 0.5, "no hits", ha="center", va="center", transform=ax.transAxes)
            continue

        tf_counts = hits_df["tf_name"].value_counts()
        top_tfs = tf_counts.head(10).index.tolist()
        tf_hits = {tf: hits_df[hits_df["tf_name"] == tf] for tf in top_tfs}
        tf_color_map = {tf: TF_COLORS[i % len(TF_COLORS)] for i, tf in enumerate(top_tfs)}

        n_tracks = len(top_tfs)

        # Sequence bar
        ax.barh(n_tracks, seq_len, left=0, height=0.6,
                color="#e0e0e0", edgecolor="#999999", linewidth=0.4)

        for track_i, tf in enumerate(top_tfs):
            color = tf_color_map[tf]
            for _, h in tf_hits[tf].iterrows():
                width = h["end"] - h["start"]
                ax.barh(track_i, width, left=h["start"],
                        height=0.6, color=color, edgecolor="black",
                        linewidth=0.25, alpha=0.85)

        labels = [f"{tf}({tf_counts[tf]})" for tf in top_tfs] + ["Seq"]
        ax.set_yticks(list(range(n_tracks)) + [n_tracks])
        ax.set_yticklabels(labels, fontsize=6)
        ax.set_xlim(-3, seq_len + 3)
        ax.set_ylim(-0.5, n_tracks + 1)
        ax.set_title(f"{seq_meta['id']} — {seq_meta['approach']} @ {seq_meta['timepoint']}\n"
                     f"log_gap={seq_meta['score']:.2f}",
                     fontsize=9, fontweight="bold")
        ax.grid(axis="x", alpha=0.15)
        ax.tick_params(axis="x", labelsize=6)

    # Hide unused panels
    for idx in range(len(sequences), len(axes_flat)):
        axes_flat[idx].axis("off")

    fig.supxlabel("Position within designed sequence (bp)", fontsize=11)
    fig.suptitle("TF Motif Position Maps — All Key DanioCell-Designed MHB Enhancers\n"
                 "(JASPAR 2024, FIMO p<0.001; numbers in labels = hit count)",
                 fontsize=13, fontweight="bold")
    plt.tight_layout(rect=[0, 0.02, 1, 0.97])

    for ext in ["png", "pdf"]:
        fig.savefig(f"{out_dir}/composite_grid.{ext}", bbox_inches="tight", dpi=300)
    plt.close(fig)


def main():
    print("Loading key sequences...", flush=True)
    sequences = load_key_sequences()
    print(f"  Loaded {len(sequences)} sequences")
    for s in sequences:
        print(f"    {s['id']:<10s}  {s['approach']:<25s}  @ {s['timepoint']:<6s}  log_gap={s['score']:.2f}")

    # Run FIMO on each sequence
    print(f"\nRunning FIMO scans (JASPAR 2024)...", flush=True)
    all_hits = {}
    enrichment_records = []

    for s in sequences:
        hits = scan_sequences(
            seqs=[s["seq"]], motifs=MEME, seq_ids=[s["id"]], pthresh=0.001
        )
        if len(hits) > 0:
            hits["tf_name"] = hits["motif"].apply(parse_tf)
        all_hits[s["id"]] = hits
        n_hits = len(hits)
        n_unique = hits["tf_name"].nunique() if n_hits > 0 else 0
        print(f"  {s['id']:<10s}  {n_hits:3d} hits, {n_unique:3d} unique TFs")

        # Per-TF enrichment record
        if n_hits > 0:
            for tf, count in hits["tf_name"].value_counts().items():
                enrichment_records.append({
                    "id": s["id"],
                    "approach": s["approach"],
                    "timepoint": s["timepoint"],
                    "tf": tf,
                    "n_hits": count,
                })

    # Save TF hit table
    enrich_df = pd.DataFrame(enrichment_records)
    enrich_df.to_csv(f"{FIGS_DIR}/tf_hit_counts_all_sequences.csv", index=False)
    print(f"\nSaved CSV: {FIGS_DIR}/tf_hit_counts_all_sequences.csv")

    # Per-sequence motif maps
    print(f"\nGenerating individual motif maps...", flush=True)
    for s in sequences:
        fname = plot_single_motif_map(s, all_hits[s["id"]], FIGS_DIR)
        if fname:
            print(f"  {fname}.png/pdf")

    # Composite grid
    print(f"\nGenerating composite grid...", flush=True)
    plot_composite_grid(sequences, all_hits, FIGS_DIR)
    print(f"  composite_grid.png/pdf")

    print(f"\nAll outputs at: {FIGS_DIR}/")


if __name__ == "__main__":
    main()
