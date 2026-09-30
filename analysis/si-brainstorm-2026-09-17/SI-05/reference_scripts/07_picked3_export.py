#!/usr/bin/env python3
"""Package the user-picked top-3 candidates: write FASTA, render V3-style
motif maps for each, and highlight them on the master MHB-score scatter.

Picks (by seq_id):
  1. ISM-random_seed42                     - Pareto-optimal (high T, modest score)
  2. ISMps-simple-seed_888                 - moderate T, high MHB-grammar score
  3. AD-exploit-her5_c1_C                  - AutoDesign V9 her5 basin

Reads:
  analysis/pareto_master_mhb/manifest.csv
  analysis/pareto_master_mhb/motif_family/all_seqs_mhb_score.csv
  analysis/pareto_master_mhb/motif_scan_all/motif_hits_per_sequence.csv

Writes:
  analysis/pareto_master_mhb/picked3/
      picked3.fasta                       full FASTA, named in pick order
      picked3_summary.csv                 metrics + MHB scores + sequences
      picked3_scatter.{png,pdf}           master scatter, picks highlighted
      picked3_motif_combined.{png,pdf}    3-panel V3-style motif maps
      motif_map_<seq_id>.{png,pdf}        individual maps per pick
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

OUT_DIR = Path("analysis/pareto_master_mhb/picked3")
MANIFEST = Path("analysis/pareto_master_mhb/manifest.csv")
MHB_SCORE = Path("analysis/pareto_master_mhb/motif_family/all_seqs_mhb_score.csv")
ALL_HITS = Path("analysis/pareto_master_mhb/motif_scan_all/motif_hits_per_sequence.csv")

PICKS = [
    ("ISM-random_seed42",       "Pareto-optimal (T=4.94)"),
    ("ISMps-simple-seed_888",   "MHB-grammar leader (score=22.5)"),
    ("AD-exploit-her5_c1_C",    "AutoDesign her5 basin"),
]
SEQ_LEN = 200


# ── V3 motif-map style (lifted from rank_synthetic_enhancers.py) ────────────

TF_FAMILY_PATTERNS = [
    ("PAX",   re.compile(r"^PAX",   re.I)),
    ("SOX",   re.compile(r"^SOX",   re.I)),
    ("FOX",   re.compile(r"^FOX",   re.I)),
    ("HOX",   re.compile(r"^HOX|^HX[A-D]|^CDX", re.I)),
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


def tf_family(name: str) -> str:
    if not isinstance(name, str):
        return "other"
    for fam, pat in TF_FAMILY_PATTERNS:
        if pat.match(name):
            return fam
    return "other"


def draw_motif_track(ax, hits: pd.DataFrame, seq_len: int = SEQ_LEN) -> int:
    ax.add_patch(mpatches.Rectangle((0, 0.45), seq_len, 0.10,
                                     facecolor="#dddddd", edgecolor="none"))
    if hits.empty:
        return 0
    n_rows = 7
    ys = np.linspace(0.65, 0.95, n_rows)
    row_endpos = [-1] * n_rows
    rec_y = []
    sub = hits.sort_values("start").reset_index(drop=True)
    for _, h in sub.iterrows():
        placed = False
        for r in range(n_rows):
            if h["start"] >= row_endpos[r] + 5:
                rec_y.append(ys[r])
                row_endpos[r] = h["end"]
                placed = True
                break
        if not placed:
            rec_y.append(ys[len(rec_y) % n_rows])
    sub = sub.copy()
    sub["y"] = rec_y
    sub["family"] = sub["tf_name"].apply(tf_family)
    for _, h in sub.iterrows():
        c = FAMILY_COLORS.get(h["family"], "#999")
        w = max(int(h["end"]) - int(h["start"]), 5)
        ax.add_patch(mpatches.Rectangle((h["start"], h["y"] - 0.012), w, 0.024,
                                         facecolor=c, edgecolor="black",
                                         linewidth=0.3, alpha=0.9, zorder=3))
    top_hits = sub.nsmallest(8, "fimo_p-value")
    for _, h in top_hits.iterrows():
        ax.text(h["start"] + (h["end"] - h["start"]) / 2,
                h["y"] + 0.02,
                str(h["tf_name"]).split(":")[0],
                fontsize=6.5, ha="center", color="#222", fontweight="bold")
    fams = sorted(sub["family"].unique())
    handles = [mpatches.Patch(facecolor=FAMILY_COLORS.get(f, "#999"),
                               edgecolor="black", label=f) for f in fams]
    ax.legend(handles=handles, loc="upper left",
              bbox_to_anchor=(1.005, 1.0), fontsize=7, frameon=False,
              title="TF family", title_fontsize=8)
    return len(sub)


def style_axes(ax) -> None:
    ax.set_xlim(-5, SEQ_LEN + 5)
    ax.set_ylim(0.30, 1.05)
    ax.set_xlabel("Position within sequence (bp)", fontsize=9)
    ax.set_yticks([])
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.grid(False)


# ── Outputs ─────────────────────────────────────────────────────────────────

def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    manifest = pd.read_csv(MANIFEST)
    scores = pd.read_csv(MHB_SCORE).rename(columns={"sequence": "seq_id"})
    hits = pd.read_csv(ALL_HITS)

    rows = []
    for sid, _ in PICKS:
        m = manifest[manifest["seq_id"] == sid]
        if m.empty:
            print(f"  [warn] {sid} not in manifest", file=sys.stderr)
            continue
        m = m.iloc[0]
        s = scores[scores["seq_id"] == sid]
        s = s.iloc[0] if not s.empty else {}
        rows.append({
            "seq_id": sid,
            "scheme": m["scheme"],
            "native_locus": m["native_locus"],
            "sequence": m["sequence"],
            "target_mean": m["target_mean"],
            "background_mean": m["background_mean"],
            "simple_gap": float(m["target_mean"]) - float(m["background_mean"]),
            "log_gap": float(np.log(
                (float(m["target_mean"]) + 0.1)
                / (float(m["background_mean"]) + 0.1))),
            "mhb_score": s.get("mhb_score", None),
            "n_positive": s.get("n_positive", None),
            "n_anti": s.get("n_anti", None),
            "n_hits_total": int((hits["sequence"] == sid).sum()),
        })
    picked = pd.DataFrame(rows)
    picked.to_csv(OUT_DIR / "picked3_summary.csv", index=False)
    print(picked.to_string(index=False))

    # ── 1. FASTA ─────────────────────────────────────────────────────────
    fa = OUT_DIR / "picked3.fasta"
    with fa.open("w") as f:
        for i, ((sid, label), (_, r)) in enumerate(zip(PICKS,
                                                        picked.iterrows()), 1):
            f.write(
                f">pick{i}_{sid} role=\"{label}\" "
                f"scheme={r['scheme']} locus={r['native_locus']} "
                f"target={r['target_mean']:.4f} bg={r['background_mean']:.4f} "
                f"simple_gap={r['simple_gap']:.4f} "
                f"log_gap={r['log_gap']:.4f} "
                f"mhb_score={r['mhb_score']}\n"
            )
            f.write(r["sequence"] + "\n")
    print(f"  wrote {fa}")

    # ── 2. Highlighted scatter ───────────────────────────────────────────
    fig, ax = plt.subplots(figsize=(9, 6.5))
    bg = scores.dropna(subset=["target_mean", "log_gap", "mhb_score"])
    sc = ax.scatter(bg["log_gap"], bg["target_mean"],
                    c=bg["mhb_score"], cmap="cividis",
                    s=50, alpha=0.65, edgecolor="white", linewidth=0.4)
    cb = fig.colorbar(sc, ax=ax, fraction=0.045, pad=0.02)
    cb.set_label("MHB-grammar score")

    pick_palette = ["#d62728", "#1f77b4", "#2ca02c"]  # pick 1/2/3
    for (sid, label), colour in zip(PICKS, pick_palette):
        r = picked[picked["seq_id"] == sid]
        if r.empty:
            continue
        r = r.iloc[0]
        ax.scatter(r["log_gap"], r["target_mean"], s=300,
                   facecolor="none", edgecolor=colour, linewidth=2.4,
                   zorder=6)
        ax.annotate(
            f"{sid}\n({label})",
            (r["log_gap"], r["target_mean"]),
            xytext=(8, 6), textcoords="offset points",
            fontsize=8, color=colour, fontweight="bold",
        )
    ax.set_xlabel("log_gap   log((T+0.1)/(B+0.1))   - specificity")
    ax.set_ylabel("target_mean   - predicted MHB activity")
    ax.set_title("Picked 3 candidates on the master MHB landscape",
                 fontsize=11, loc="left")
    ax.grid(True, linestyle=":", linewidth=0.5, alpha=0.6)
    plt.tight_layout()
    fig.savefig(OUT_DIR / "picked3_scatter.png", dpi=240, bbox_inches="tight")
    fig.savefig(OUT_DIR / "picked3_scatter.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {OUT_DIR}/picked3_scatter.{{png,pdf}}")

    # ── 3. Individual + combined motif maps (V3 style) ───────────────────
    seq_ids = picked["seq_id"].tolist()
    for sid in seq_ids:
        sub = hits[hits["sequence"] == sid]
        n_unique = sub["tf_name"].nunique()
        fig, ax = plt.subplots(figsize=(13, 3.4))
        n = draw_motif_track(ax, sub)
        style_axes(ax)
        r = picked[picked["seq_id"] == sid].iloc[0]
        ax.set_title(
            f"{sid}  |  scheme: {r['scheme']}  |  locus: {r['native_locus']}  "
            f"({SEQ_LEN} bp)\n"
            f"target: {r['target_mean']:.3f}  |  bg: {r['background_mean']:.3f}  |  "
            f"simple_gap: {r['simple_gap']:.3f}  |  log_gap: {r['log_gap']:.3f}  |  "
            f"hits: {n}  |  unique TFs: {n_unique}  |  "
            f"MHB score: {r['mhb_score']}",
            fontsize=9, loc="left")
        fig.tight_layout()
        fig.savefig(OUT_DIR / f"motif_map_{sid}.png", dpi=300,
                    bbox_inches="tight")
        fig.savefig(OUT_DIR / f"motif_map_{sid}.pdf", bbox_inches="tight")
        plt.close(fig)
        print(f"  wrote {OUT_DIR}/motif_map_{sid}.{{png,pdf}}")

    # 3-panel combined.
    n = len(seq_ids)
    fig, axes = plt.subplots(n, 1, figsize=(13, 3.0 * n),
                              gridspec_kw={"hspace": 0.9})
    if n == 1:
        axes = [axes]
    for ax, sid in zip(axes, seq_ids):
        sub = hits[hits["sequence"] == sid]
        nh = draw_motif_track(ax, sub)
        style_axes(ax)
        r = picked[picked["seq_id"] == sid].iloc[0]
        ax.set_title(
            f"{sid}  |  T: {r['target_mean']:.2f}  |  log_gap: {r['log_gap']:.2f}  |  "
            f"MHB score: {r['mhb_score']}  |  hits: {nh}",
            fontsize=9, loc="left")
    fig.suptitle("Picked 3 candidates - TF motif maps "
                 "(JASPAR2024 consensus, FIMO p<1e-3)",
                 fontsize=12, y=0.995)
    plt.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(OUT_DIR / "picked3_motif_combined.png",
                dpi=300, bbox_inches="tight")
    fig.savefig(OUT_DIR / "picked3_motif_combined.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {OUT_DIR}/picked3_motif_combined.{{png,pdf}}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
