#!/usr/bin/env python
"""Export the polygraph SI data panels as editable vector art (PDF + SVG) + 300-dpi PNG.

Reads the exact cached figure data (fig_embed.json — the same numbers rendered in the
Claude Designs prototype) so the exported panels match the prototype 1:1. Text is kept
as TEXT (not outlined) so it stays editable in Illustrator / Affinity Designer.

Panels: c (UMAP embedding), d (OOD kNN-distance histogram), e (calibration bars).
Panels a/b are schematics (best redrawn from the JSX), so they are not exported here.
"""
import json
import os
import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

# --- editable-vector rcParams: embed TrueType, keep SVG/PDF text as text ---
mpl.rcParams.update({
    "pdf.fonttype": 42,      # TrueType (editable text in Illustrator), not Type3
    "ps.fonttype": 42,
    "svg.fonttype": "none",  # keep <text> as text, not paths
    "font.family": "sans-serif",
    "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 7,
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.major.width": 0.8,
    "ytick.major.width": 0.8,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02,
})

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "figures")
os.makedirs(OUT, exist_ok=True)
emb = json.load(open(os.path.join(HERE, "fig_embed.json")))

# palette matching the Claude Designs prototype (manuscript semantic colors)
P = dict(distal="#a98f63", distalFill="#e8ddc8",
         promoter="#45617f", promoterFill="#dde6ef",
         design="#2f7a55", designFill="#d9ecdf",
         ood="#bf5a50",
         null="#d7d2c7", nullEdge="#b8b2a6",
         ink="#1c1a17", inksoft="#67625a", inkfaint="#a39d93")


def _save(fig, stem):
    for ext in ("pdf", "svg"):
        fig.savefig(os.path.join(OUT, f"{stem}.{ext}"))
    fig.savefig(os.path.join(OUT, f"{stem}.png"), dpi=300)
    plt.close(fig)
    print("wrote", stem, "(.pdf .svg .png)")


# ============ Panel c — UMAP embedding + designs ============
def panel_c():
    ref = np.array([[p[0], p[1], p[2]] for p in emb["umap"]["ref"]], dtype=float)
    des = emb["umap"]["designs"]  # [x, y, label, naturalness]
    fig, ax = plt.subplots(figsize=(3.6, 3.1))
    for cls, col, fill, lab in [(0, P["distal"], P["distalFill"], "distal enhancer"),
                                (1, P["promoter"], P["promoterFill"], "promoter")]:
        m = ref[:, 2] == cls
        ax.scatter(ref[m, 0], ref[m, 1], s=7, facecolors=fill, edgecolors=col,
                   linewidths=0.3, alpha=0.75, label=lab, zorder=2)
    for x, y, lab, nat in des:
        ax.scatter([x], [y], s=95, marker="*", facecolors=P["designFill"],
                   edgecolors=P["design"], linewidths=0.9, zorder=5)
        ax.annotate(f"{nat:.2f}", (x, y), (5, 3), textcoords="offset points",
                    fontsize=6, color=P["ink"], family="monospace", zorder=6)
    # homopolymer: off-manifold marker (fixed, not its transform coord)
    ax.scatter([0.93], [0.95], s=95, marker="X", facecolors=P["ood"], edgecolors="k",
               linewidths=0.5, transform=ax.transAxes, zorder=6, clip_on=False)
    ax.annotate("homopolymer\n(off-manifold)", (0.93, 0.95), (-6, -2),
                textcoords="offset points", xycoords="axes fraction", ha="right",
                va="top", fontsize=6, color=P["ood"], zorder=6)
    ax.set_xlabel("UMAP-1"); ax.set_ylabel("UMAP-2")
    ax.set_xticks([]); ax.set_yticks([])
    ax.spines["left"].set_visible(False); ax.spines["bottom"].set_visible(False)
    handles = [Line2D([0], [0], marker="o", ls="", mfc=P["distalFill"], mec=P["distal"], ms=5, label="distal enhancer"),
               Line2D([0], [0], marker="o", ls="", mfc=P["promoterFill"], mec=P["promoter"], ms=5, label="promoter"),
               Line2D([0], [0], marker="*", ls="", mfc=P["designFill"], mec=P["design"], ms=9, label="designed seq (naturalness)")]
    ax.legend(handles=handles, fontsize=5.8, frameon=False, loc="lower left",
              handletextpad=0.3, borderaxespad=0.1)
    ax.set_title("UMAP of 6-mer embeddings  (n_neighbors=30, min_dist=0.25)",
                 fontsize=6.5, color=P["inksoft"], pad=4)
    _save(fig, "panel_c_umap")


# ============ Panel d — OOD kNN-distance histogram ============
def panel_d():
    H = emb["hist"]
    nulls = np.array(H["null"], dtype=float)
    xmin, xmax = 0.082, 0.104
    fig, ax = plt.subplots(figsize=(3.7, 2.2))
    ax.hist(nulls, bins=np.linspace(xmin, xmax, 35), color=P["null"],
            edgecolor=P["nullEdge"], linewidth=0.3, zorder=1,
            label="within-reference null")
    for lab, v in [("median", H["median"]), ("95th pct", H["p95"])]:
        ax.axvline(v, color=P["inkfaint"], lw=0.8, ls=(0, (2, 2)), zorder=2)
        ax.annotate(lab, (v, 1.0), (0, 2), xycoords=("data", "axes fraction"),
                    textcoords="offset points", ha="center", fontsize=5.6,
                    color=P["inkfaint"])
    for lab, dist, nat in H["designs"]:
        xx = min(dist, xmax)
        ax.axvline(xx, color=P["design"], lw=1.2, zorder=3)
        ax.plot([xx], [ax.get_ylim()[1]], marker="o", ms=3, color=P["design"],
                clip_on=False, zorder=4)
    # homopolymer far off-scale
    ax.annotate(f"homopolymer  {H['homopolymer_dist']:.3f} →",
                (xmax, 0.86), (-2, 0), xycoords=("data", "axes fraction"),
                textcoords="offset points", ha="right", fontsize=6,
                color=P["ood"], weight="bold")
    ax.set_xlim(xmin, xmax)
    ax.set_xlabel("mean distance to 10 nearest reference neighbours")
    ax.set_ylabel("count")
    ax.legend(fontsize=5.8, frameon=False, loc="upper left")
    _save(fig, "panel_d_histogram")


# ============ Panel e — calibration bars ============
def panel_e():
    cal = emb["calibration"]
    rows = [("endogenous CRE (held-out)", cal["endogenous CRE (held-out)"], P["distal"], P["distalFill"]),
            ("designed (ISM / AutoDesign)", cal["ISM/AutoDesign design"], P["design"], P["designFill"]),
            ("dinucleotide-shuffled", cal["dinucleotide-shuffled"], "#c9bca2", "#efe9dc"),
            ("homopolymer", cal["homopolymer"], P["ood"], "#f2d9d5")]
    fig, ax = plt.subplots(figsize=(3.9, 1.9))
    ys = np.arange(len(rows))[::-1]
    for y, (lab, v, ec, fc) in zip(ys, rows):
        ax.barh(y, v, height=0.62, facecolor=fc, edgecolor=ec, linewidth=1.0)
        ax.text(v + 0.015, y, f"{v:.2f}", va="center", fontsize=6.4,
                color=ec, family="monospace", weight="bold")
    ax.set_yticks(ys)
    ax.set_yticklabels([r[0] for r in rows], fontsize=6.6)
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.5, 1.0])
    ax.set_xlabel("naturalness score  (1 − OOD percentile)")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    _save(fig, "panel_e_calibration")


panel_c(); panel_d(); panel_e()
print("\nOUTPUT DIR:", OUT)
for f in sorted(os.listdir(OUT)):
    print("  ", f)
