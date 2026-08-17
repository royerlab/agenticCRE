#!/usr/bin/env python
"""Export polygraph SI schematic panels a & b as editable vector art (PDF + SVG) + 300-dpi PNG.

Panel a — endogenous reference construction pipeline (scATAC atlas -> filter ->
          200 bp extract -> stratified 4:1 sample).
Panel b — k-mer embedding (200 bp sequence -> sliding 6-mer -> 4,096-dim frequency vector).

These mirror the Claude Designs prototype's schematic panels. Everything is a real vector
object (patches, lines, text kept as text) for editing in Illustrator / Affinity Designer.
"""
import os
import numpy as np
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Polygon, FancyArrowPatch

mpl.rcParams.update({
    "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
    "font.family": "sans-serif",
    "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
    "savefig.bbox": "tight", "savefig.pad_inches": 0.03,
})

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
os.makedirs(OUT, exist_ok=True)

P = dict(ink="#1c1a17", inksoft="#67625a", inkfaint="#a39d93",
         rule="#d7d2c7", ruleSoft="#ece8df", page="#f7f5ef", paper="#ffffff",
         agent="#2f7a55", agentFill="#d9ecdf", agentSoft="#eef6f1",
         base="#a98f63", baseFill="#e8ddc8",
         human="#45617f", humanFill="#dde6ef",
         base2="#c9bca2", base2Fill="#efe9dc",
         A="#3a9b5c", C="#3b6fb0", G="#cf9a2d", T="#cc5b52")
MONO = "monospace"


def _save(fig, stem):
    for ext in ("pdf", "svg"):
        fig.savefig(os.path.join(OUT, f"{stem}.{ext}"))
    fig.savefig(os.path.join(OUT, f"{stem}.png"), dpi=300)
    plt.close(fig)
    print("wrote", stem, "(.pdf .svg .png)")


def box(ax, x, y, w, h, fc="#ffffff", ec=None, lw=0.8, r=0.8):
    ec = ec or P["rule"]
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc, ec=ec, lw=lw, mutation_aspect=1))


def arrow(ax, x0, y0, x1, y1, color=None, lw=1.3):
    color = color or P["inksoft"]
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>",
                                 mutation_scale=9, lw=lw, color=color,
                                 shrinkA=0, shrinkB=0))


# ==================== Panel a — reference construction ====================
def panel_a():
    W, H = 168, 42
    fig, ax = plt.subplots(figsize=(9.4, 2.35))
    ax.set_xlim(0, W); ax.set_ylim(0, H); ax.set_aspect("equal"); ax.axis("off")

    def title(x, t, s):
        ax.text(x, 39.5, t, fontsize=8.5, weight="bold", color=P["ink"], va="top")
        ax.text(x, 35.5, s, fontsize=6.6, color=P["inkfaint"], va="top")

    # --- stage 1: atlas + ATAC track ---
    title(2, "Zebrahub scATAC-seq atlas", "GRCz11 · ~640k accessible peaks")
    box(ax, 2, 6, 34, 25, fc=P["paper"])
    xs = np.linspace(0, 1, 80)
    prof = (0.14 * np.abs(np.sin(xs * 37))
            + 0.95 * np.exp(-((xs - 0.55) / 0.05) ** 2)
            + 0.35 * np.exp(-((xs - 0.27) / 0.045) ** 2))
    px = 5 + xs * 28
    py = 10 + prof * 16
    pts = [(px[0], 10)] + list(zip(px, py)) + [(px[-1], 10)]
    ax.add_patch(Polygon(pts, closed=True, fc=P["agentSoft"], ec=P["agent"], lw=0.9))
    ax.add_patch(Rectangle((5 + 0.55 * 28 - 2.2, 10), 4.4, 17, fill=False,
                           ec=P["agent"], lw=0.9, ls=(0, (2, 1.6))))
    ax.text(19, 8.2, "peak calls across cell types × stages", fontsize=6,
            color=P["inkfaint"], ha="center", va="top")

    arrow(ax, 37.5, 18.5, 43.5, 18.5)

    # --- stage 2: filter ---
    title(45, "filter by annotation", "peak_type")
    def tag(x, y, w, txt, fc, tc):
        ax.add_patch(Rectangle((x, y), w, 5.2, fc=fc, ec="none"))
        ax.text(x + w / 2, y + 2.6, txt, fontsize=6.4, weight="bold", color=tc,
                ha="center", va="center", family="sans-serif")
    tag(45, 24, 15, "PROMOTER", P["humanFill"], P["human"])
    tag(61.5, 24, 17, "INTERGENIC", P["baseFill"], "#7a6336")
    ax.text(45, 20, "drop", fontsize=6.2, color=P["inkfaint"], va="top")
    def pill(x, txt):
        ax.add_patch(FancyBboxPatch((x, 14.5), 15, 4.4, boxstyle="round,pad=0,rounding_size=0.6",
                                    fc=P["page"], ec=P["rule"], lw=0.7))
        ax.text(x + 7.5, 16.7, txt, fontsize=5.8, color=P["inksoft"], ha="center",
                va="center", family=MONO)
    pill(53.5, "intronic"); pill(70, "exonic")

    arrow(ax, 87.5, 18.5, 93.5, 18.5)

    # --- stage 3: extract 200 bp ---
    title(95, "extract 200 bp", "centered on peak")
    ax.plot([96, 122], [18.5, 18.5], color=P["rule"], lw=1.0, solid_capstyle="round")
    ax.add_patch(Rectangle((105, 15.5), 8, 6, fc=P["agentSoft"], ec=P["agent"], lw=0.9))
    ax.plot([105, 113], [23.5, 23.5], color=P["inksoft"], lw=0.9)
    ax.plot([105, 105], [22.8, 24.2], color=P["inksoft"], lw=0.9)
    ax.plot([113, 113], [22.8, 24.2], color=P["inksoft"], lw=0.9)
    ax.text(109, 25.4, "200 bp", fontsize=6.2, color=P["inksoft"], ha="center",
            va="bottom", family=MONO)
    ax.text(109, 18.5, "center", fontsize=5.6, color=P["agent"], ha="center",
            va="center", family=MONO)

    arrow(ax, 124.5, 18.5, 130.5, 18.5)

    # --- stage 4: stratified sample ---
    title(132, "stratified sample", "chrom 1–25 · seed 42")
    box(ax, 132, 6, 34, 25, fc=P["page"])
    # bars 4:1
    bx = 138
    ax.add_patch(Rectangle((bx, 12), 5, 4.2, fc=P["humanFill"], ec=P["human"], lw=0.9))
    ax.text(bx + 2.5, 10.8, "1,000\nprom.", fontsize=5.4, color=P["inksoft"],
            ha="center", va="top", linespacing=0.95)
    ax.add_patch(Rectangle((bx + 10, 12), 5, 16.8, fc=P["baseFill"], ec=P["base"], lw=0.9))
    ax.text(bx + 12.5, 10.8, "4,000\ndistal", fontsize=5.4, color=P["inksoft"],
            ha="center", va="top", linespacing=0.95)
    ax.text(bx + 20.5, 20, "4 : 1", fontsize=8, weight="bold", color=P["inksoft"],
            ha="center", va="center")
    ax.text(132, 3.4, "10% held out → n ≈ 4,500 reference CREs", fontsize=6,
            color=P["ink"], ha="left", va="top")

    _save(fig, "panel_a_reference_construction")


# ==================== Panel b — k-mer embedding ====================
def panel_b():
    W, H = 120, 62
    fig, ax = plt.subplots(figsize=(4.4, 2.35))
    ax.set_xlim(0, W); ax.set_ylim(0, H); ax.set_aspect("equal"); ax.axis("off")
    rng = np.random.RandomState(7)

    ax.text(0, 60, "k-mer embedding", fontsize=8.5, weight="bold", color=P["ink"], va="top")
    ax.text(0, 55.5, "composition, not alignment", fontsize=6.6, color=P["inkfaint"], va="top")

    # sequence (colored monospace), highlighted 6-mer window
    seq = "GACTTGCCAATGGCACGTTAGCCTGACAAGTGCCA"
    x0, cw, ys = 1.0, 3.05, 45.5
    for i, ch in enumerate(seq):
        x = x0 + i * cw
        if 12 <= i < 18:
            ax.add_patch(Rectangle((x - cw / 2, ys - 2.6), cw, 5.2, fc=P["agentSoft"], ec="none"))
        ax.text(x, ys, ch, fontsize=8, family=MONO, color=P.get(ch, P["ink"]),
                ha="center", va="center")
    ax.text(x0 + len(seq) * cw + 1, ys, "…  (200 bp)", fontsize=6.5,
            color=P["inkfaint"], va="center")
    ax.add_patch(Rectangle((x0 + 12 * cw - cw / 2, ys - 2.6), 6 * cw, 5.2, fill=False,
                           ec=P["agent"], lw=0.9))
    ax.text(x0 + 15 * cw - cw / 2, ys + 4.5, "6-mer window", fontsize=6, color=P["agent"],
            ha="center", va="bottom", family=MONO)

    # count & normalize -> arrow -> frequency vector
    ax.text(2, 33, "count & ℓ1-normalize every 6-mer (sliding, step 1)", fontsize=6.4,
            color=P["inksoft"], va="top")
    arrow(ax, 8, 27.5, 8, 22.5, color=P["agent"])

    # frequency-vector bar strip (illustrative, deterministic)
    n = 60
    bx0, bw, base_y, maxh = 16, 1.55, 4, 14
    heights = 1 + rng.rand(n) * maxh
    for i in range(n):
        ax.add_patch(Rectangle((bx0 + i * bw, base_y), bw * 0.8, heights[i],
                               fc=P["agentFill"], ec=P["agent"], lw=0.3))
    ax.plot([bx0, bx0 + n * bw], [base_y, base_y], color=P["inksoft"], lw=0.9)
    ax.text(bx0 + n * bw / 2, 1.5, "4^6 = 4,096-dim frequency vector · alignment-free · CPU-only",
            fontsize=6.2, color=P["ink"], ha="center", va="top")

    _save(fig, "panel_b_kmer_embedding")


panel_a(); panel_b()
print("\nOUTPUT DIR:", OUT)
for f in sorted(os.listdir(OUT)):
    if f.startswith(("panel_a", "panel_b")):
        print("  ", f)
