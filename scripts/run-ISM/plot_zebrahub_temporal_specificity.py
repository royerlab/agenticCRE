#!/usr/bin/env python3
"""
Temporal trajectory + cell-type specificity for 16 Zebrahub-designed MHB enhancers.

For each sequence at each timepoint:
- MHB predicted expression (y-axis)
- % cell types > 50% of MHB expression (dot color)

Creates two figures:
1. Grid of 16 small panels (one per sequence, sorted by Zebrahub score)
2. Overlay of all 16 on one plot, with dot color = off-target fraction
"""

import os, sys, csv, json, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.cm as cm
from matplotlib.colors import Normalize

sys.path.insert(0, "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell/src")

RESULTS = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell"
FIGS = f"{RESULTS}/figures"
CKPT = ("/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/"
        "daniocell_experiments_20260406_114453/"
        "pretrained_decima-human_rep0_lr3e-05_seed42/version_0")
EBFP = ("ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAAC"
        "GGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCT"
        "GCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAG"
        "CCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGC"
        "ACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGA"
        "ACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTT"
        "CAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACA"
        "ATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTG"
        "CTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGT"
        "CCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG")

ALL_TPS = ["14-21", "24-34", "36-46", "48-58", "60-70", "72-82", "84-94", "96-106", "108-118", "120"]

matplotlib.rcParams.update(matplotlib.rcParamsDefault)
matplotlib.rcParams['font.family'] = 'Arial'
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
matplotlib.rcParams["savefig.dpi"] = 300


def load_zebrahub_sequences():
    dirs = [
        ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-mhb", "mhb"),
        ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-midbrain_hindbrain_boundary-extended-seeds", "ext"),
    ]
    sequences = {}
    for base, label in dirs:
        for entry in sorted(os.listdir(base)):
            entry_dir = os.path.join(base, entry)
            if not os.path.isdir(entry_dir):
                continue
            csvs = [f for f in os.listdir(entry_dir) if f.endswith('.csv')]
            if not csvs:
                continue
            with open(os.path.join(entry_dir, csvs[0])) as f:
                rows = list(csv.DictReader(f))
            if not rows:
                continue
            seq = rows[-1].get("Current_Element", "")
            score = float(rows[-1].get("Specificity", 0))
            if seq and len(seq) == 200:
                short = entry.replace("random_", "r").replace("endogenous_", "e_")
                sequences[short] = {"seq": seq, "score": score}
    return sequences


def main():
    os.makedirs(FIGS, exist_ok=True)

    sequences = load_zebrahub_sequences()
    print(f"Loaded {len(sequences)} sequences")

    # Load model
    print("Loading DanioCell model...", flush=True)
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    tools = ZebrafishDecimaTools(checkpoint_dir=CKPT, genome="GRCz11",
        tss_location=("4", 29480218), window_size=524288, tss_offset=163840, device="cuda")
    tools._load_model()
    task_df = tools.task_df
    ct_col = "identity.super"
    tp_col = "stage.group"

    # Forward pass + off-target computation
    print(f"Running forward passes and computing off-targets...", flush=True)
    records = []
    for name, info in sequences.items():
        preds = tools.predict_activity(info["seq"], cargo_seq=EBFP)

        for tp in ALL_TPS:
            mhb_mask = (task_df[ct_col] == "midbrain-hindbrain boundary") & (task_df[tp_col] == tp)
            bg_mask = (task_df[ct_col] != "midbrain-hindbrain boundary") & (task_df[tp_col] == tp)
            if mhb_mask.sum() == 0:
                continue

            mhb_expr = float(preds[task_df[mhb_mask].index.values].mean())
            bg_preds = preds[task_df[bg_mask].index.values]
            n_bg = len(bg_preds)

            if n_bg > 0 and mhb_expr > 0.01:
                n_above_50 = int((bg_preds > 0.5 * mhb_expr).sum())
                frac_50 = n_above_50 / n_bg * 100
                n_above_25 = int((bg_preds > 0.25 * mhb_expr).sum())
                frac_25 = n_above_25 / n_bg * 100
            else:
                n_above_50 = frac_50 = n_above_25 = frac_25 = 0

            records.append({
                "name": name, "zb_score": info["score"], "timepoint": tp,
                "mhb_expr": mhb_expr, "n_bg": n_bg,
                "n_above_50pct": n_above_50, "frac_50pct": frac_50,
                "n_above_25pct": n_above_25, "frac_25pct": frac_25,
            })

    df = pd.DataFrame(records)
    df.to_csv(f"{FIGS}/zebrahub_designs_temporal_specificity.csv", index=False)
    print(f"Saved CSV: {len(df)} rows")

    tp_idx = {tp: i for i, tp in enumerate(ALL_TPS)}

    # ── FIGURE 1: Overlay plot with dot color = off-target fraction ──
    print("Generating overlay figure...", flush=True)

    # Sort sequences by Zebrahub score
    sorted_names = sorted(sequences.keys(), key=lambda n: -sequences[n]["score"])

    fig, ax = plt.subplots(figsize=(14, 7))
    cmap = cm.RdYlGn_r  # red = many off-targets, green = few
    norm = Normalize(vmin=0, vmax=50)

    for name in sorted_names:
        sub = df[df["name"] == name].copy()
        sub["tp_idx"] = sub["timepoint"].map(tp_idx)
        sub = sub.sort_values("tp_idx")

        # Line in gray
        ax.plot(sub["tp_idx"], sub["mhb_expr"], "-", color="#cccccc",
                linewidth=0.8, alpha=0.5, zorder=1)

        # Dots colored by off-target fraction
        sc = ax.scatter(sub["tp_idx"], sub["mhb_expr"],
                       c=sub["frac_50pct"], cmap=cmap, norm=norm,
                       s=60, edgecolors="black", linewidths=0.3, zorder=2)

    cbar = plt.colorbar(sc, ax=ax, shrink=0.7, pad=0.02)
    cbar.set_label("% cell types > 50% of MHB expression\n(lower = more specific)", fontsize=9)

    ax.set_xticks(range(len(ALL_TPS)))
    ax.set_xticklabels(ALL_TPS, rotation=45, ha="right")
    ax.set_xlabel("Developmental Stage (hpf)", fontsize=11)
    ax.set_ylabel("Predicted MHB Expression (DanioCell)", fontsize=11)
    ax.set_title("16 Zebrahub-Designed MHB Enhancers: Activity & Specificity Across Development\n"
                 "(dot color = cell-type off-target fraction at each timepoint)",
                 fontsize=12, fontweight="bold")
    ax.grid(True, alpha=0.15)

    plt.tight_layout()
    for ext in ["png", "pdf"]:
        fig.savefig(f"{FIGS}/zebrahub_temporal_specificity_overlay.{ext}",
                    dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved zebrahub_temporal_specificity_overlay.png/pdf")

    # ── FIGURE 2: Grid of 16 panels ──
    print("Generating grid figure...", flush=True)

    n_cols = 4
    n_rows = 4
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(20, 16), sharex=True, sharey=True)

    for idx, name in enumerate(sorted_names):
        row, col = divmod(idx, n_cols)
        ax = axes[row][col]

        sub = df[df["name"] == name].copy()
        sub["tp_idx"] = sub["timepoint"].map(tp_idx)
        sub = sub.sort_values("tp_idx")

        # Line
        ax.plot(sub["tp_idx"], sub["mhb_expr"], "-", color="#888888", linewidth=1, zorder=1)

        # Dots colored by off-target fraction
        sc = ax.scatter(sub["tp_idx"], sub["mhb_expr"],
                       c=sub["frac_50pct"], cmap=cmap, norm=norm,
                       s=80, edgecolors="black", linewidths=0.4, zorder=2)

        # Annotate off-target count at peak
        peak_row = sub.loc[sub["mhb_expr"].idxmax()]
        ax.annotate(f"{int(peak_row['n_above_50pct'])}/{int(peak_row['n_bg'])}",
                    xy=(peak_row["tp_idx"], peak_row["mhb_expr"]),
                    xytext=(0, 8), textcoords="offset points",
                    fontsize=7, ha="center", color="#333333")

        score = sequences[name]["score"]
        ax.set_title(f"{name}\n(ZB score: {score:.2f})", fontsize=8, fontweight="bold")
        ax.grid(True, alpha=0.15)

        if row == n_rows - 1:
            ax.set_xticks(range(len(ALL_TPS)))
            ax.set_xticklabels(ALL_TPS, rotation=45, ha="right", fontsize=6)
        if col == 0:
            ax.set_ylabel("MHB expr", fontsize=8)

    fig.colorbar(sc, ax=axes.ravel().tolist(), shrink=0.4, pad=0.02,
                 label="% cell types > 50% of MHB")
    fig.suptitle("Zebrahub MHB Enhancers → DanioCell: Activity & Specificity per Timepoint\n"
                 "(green dots = high specificity, red dots = many off-targets; annotation = #off-target/total at peak)",
                 fontsize=13, fontweight="bold")
    plt.tight_layout(rect=[0, 0, 0.95, 0.95])

    for ext in ["png", "pdf"]:
        fig.savefig(f"{FIGS}/zebrahub_temporal_specificity_grid.{ext}",
                    dpi=300, bbox_inches="tight")
    plt.close()
    print("  Saved zebrahub_temporal_specificity_grid.png/pdf")

    # Print summary
    print("\n" + "=" * 100)
    print("SUMMARY: OFF-TARGET FRACTION AT PEAK TIMEPOINT")
    print("=" * 100)
    for name in sorted_names:
        sub = df[df["name"] == name]
        peak = sub.loc[sub["mhb_expr"].idxmax()]
        print(f"  {name:<35s} peak={peak['timepoint']:>6s} MHB={peak['mhb_expr']:.2f}  "
              f"offtarget_50%={int(peak['n_above_50pct']):2d}/{int(peak['n_bg'])} ({peak['frac_50pct']:.0f}%)")

    print(f"\nFigures at: {FIGS}/")


if __name__ == "__main__":
    main()
