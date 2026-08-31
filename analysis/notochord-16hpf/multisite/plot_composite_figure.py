#!/usr/bin/env python
"""Combined A|B composite SI figure (figure-style skill), notochord@16hpf.

A (top-left): cross-locus target activity T (log) for ihhb/col2a1b across
   MHB-default / pIGLET14a / pIGLET24b; marker fill = off-target audit PASS/FAIL.
B (right, full height): per-celltype off-target specificity heatmap (% of target),
   6 designs x 24 off-target celltypes, diverging scale centred on the 50% audit
   threshold; failing cells outlined; per-column T + verdict.

Checkpoint: Zebrahub Decima (V2). Built + verified via figure-style helpers.
"""
import sys
import csv
import json
import numpy as np
from pathlib import Path

# --- figure-style helpers ---
_helpers_dirs = [
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/figure-style/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"),
]
for d in _helpers_dirs:
    if (d / "figure_helpers.py").exists():
        sys.path.insert(0, str(d))
        break
from figure_helpers import apply_style, save_figure  # noqa: E402
apply_style()

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import TwoSlopeNorm  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

BASE = Path(__file__).resolve().parent / "analysis/notochord-16hpf"
SRC = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf_multisite/direct_34658342"
rows = list(csv.DictReader(open(f"{SRC}/offtarget_profiles.csv")))
summary = json.load(open(f"{SRC}/offtarget_profiles_summary.json"))
endo = [float(x["target_mean"]) for x in csv.DictReader(open(BASE / "sequences/ranked_candidates.csv"))
        if x["source"] == "endogenous"]

BLUE, VERM = "#0072B2", "#D55E00"  # Okabe-Ito, CVD-validated
COLS = [("r1_seedY_ihhb", "ihhb", "MHB-default"), ("r1_seedX_col2a1b", "col2a1b", "MHB-default"),
        ("ihhb_pIGLET14a", "ihhb", "pIGLET14a"), ("col2a1b_pIGLET14a", "col2a1b", "pIGLET14a"),
        ("ihhb_pIGLET24b", "ihhb", "pIGLET24b"), ("col2a1b_pIGLET24b", "col2a1b", "pIGLET24b")]
design_ids = [c[0] for c in COLS]

cells = {}
for r in rows:
    if r["is_target"] == "1":
        continue
    cells.setdefault(r["celltype"], {})[r["design"]] = float(r["pct_of_target"])
celltypes = sorted(cells, key=lambda ct: -np.mean([cells[ct][d] for d in design_ids]))
M = np.array([[cells[ct][d] for d in design_ids] for ct in celltypes])

fig = plt.figure(figsize=(12.5, 8.6))
gs = fig.add_gridspec(2, 2, width_ratios=[0.82, 1.5], height_ratios=[1.05, 1.0],
                      wspace=0.32, hspace=0.35, left=0.09, right=0.88, top=0.9, bottom=0.13)
axA = fig.add_subplot(gs[0, 0])
axB = fig.add_subplot(gs[:, 1])  # lower-left (gs[1,0]) left empty for a fig-level legend + note

# ---------------- Panel A: cross-locus activity ----------------
LOCI = ["MHB-default", "pIGLET14a", "pIGLET24b"]
SER = {"ihhb": (BLUE, ["r1_seedY_ihhb", "ihhb_pIGLET14a", "ihhb_pIGLET24b"]),
       "col2a1b": (VERM, ["r1_seedX_col2a1b", "col2a1b_pIGLET14a", "col2a1b_pIGLET24b"])}
x = np.arange(3)
axA.axhspan(min(endo), max(endo), color="#9aa0a6", alpha=0.18, zorder=0)
axA.text(2.3, max(endo) * 1.05, f"endogenous\ncandidates (n={len(endo)})",
         fontsize=6, va="top", ha="right", color="#5f6368")
Tv = {w: [summary[i]["target_mean"] for i in ids] for w, (c, ids) in SER.items()}
vd = {w: [summary[i]["verdict"] for i in ids] for w, (c, ids) in SER.items()}
col = {w: SER[w][0] for w in SER}
for w in SER:
    axA.plot(x, Tv[w], "-", color=col[w], lw=1.6, zorder=2)
    for xi, ti, v in zip(x, Tv[w], vd[w]):
        axA.plot(xi, ti, "o", ms=8, zorder=3, mfc=(col[w] if v == "PASS" else "white"),
                 mec=col[w], mew=1.6)
for xi in x:
    for rank, w in enumerate(sorted(SER, key=lambda w: Tv[w][xi], reverse=True)):
        dy, va = (10, "bottom") if rank == 0 else (-12, "top")
        axA.annotate(f"{Tv[w][xi]:.1f}", (xi, Tv[w][xi]), textcoords="offset points",
                     xytext=(0, dy), ha="center", va=va, fontsize=6, color=col[w])
for w in SER:
    axA.text(-0.5, Tv[w][0], w, color=col[w], fontweight="bold", ha="right", va="center", fontsize=6)
axA.set_yscale("log")
axA.set_xticks(x); axA.set_xticklabels(LOCI, fontsize=6)
axA.set_xlim(-1.15, 2.35); axA.set_ylim(0.013, 24)
axA.set_xlabel("insertion site")
axA.set_ylabel("target activity T (log scale)")
axA.set_title("cross-locus target activity")
axA.spines[["top", "right"]].set_visible(False)

# legend + note in the (empty) lower-left region, as fig-level artists
fig.legend(handles=[
    Line2D([0], [0], marker="o", color="#444", mfc="#444", ms=8, lw=0, label="passes off-target audit"),
    Line2D([0], [0], marker="o", color="#444", mfc="white", mec="#444", mew=1.6, ms=8, lw=0, label="fails off-target audit")],
    loc="upper left", frameon=False, fontsize=6, bbox_to_anchor=(0.10, 0.40))
fig.text(0.10, 0.29,
         "Zebrahub Decima (V2), notochord @ 16hpf.\n"
         "Activity drops 2–6× from MHB to the safe-harbor\n"
         "loci yet stays ~25–65× above the endogenous\n"
         "ceiling; specificity (B) collapses at pIGLET14a/24b.",
         va="top", ha="left", fontsize=6, color="#333")

# ---------------- Panel B: off-target heatmap ----------------
norm = TwoSlopeNorm(vmin=0, vcenter=50, vmax=max(70, M.max()))
im = axB.imshow(M, aspect="auto", cmap="RdBu_r", norm=norm)
axB.set_xticks(range(6)); axB.set_xticklabels([c[1] for c in COLS], fontsize=6)
axB.set_yticks(range(len(celltypes))); axB.set_yticklabels(celltypes, fontsize=6)
axB.tick_params(length=0)
for s in axB.spines.values():
    s.set_visible(False)
for i in range(len(celltypes)):
    for j in range(6):
        v = M[i, j]
        axB.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=6,
                 color="white" if (v < 16 or v > 80) else "black")
        if v > 50:
            axB.add_patch(Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, edgecolor="#111", lw=1.1))
for b in (2, 4):
    axB.axvline(b - 0.5, color="white", lw=2.5)
for lo, hi, lab in [(0, 2, "MHB-default"), (2, 4, "pIGLET14a"), (4, 6, "pIGLET24b")]:
    axB.text((lo + hi) / 2 - 0.5, -1.5, lab, ha="center", va="center", fontsize=6, fontweight="bold")
for j, (did, warm, locus) in enumerate(COLS):
    s = summary[did]
    axB.text(j, len(celltypes) + 0.1, f"T={s['target_mean']:.1f}", ha="center", va="top", fontsize=6)
    axB.text(j, len(celltypes) + 0.9, f"{s['verdict']}\n({s['n_over_50']}/24>50%)", ha="center",
             va="top", fontsize=6, color=("#1a7a3a" if s["verdict"] == "PASS" else "#b31b1b"), fontweight="bold")
axB.set_ylabel("off-target cell type (16hpf)")  # columns self-labelled by warm-start ticks + locus banners
axB.set_title("off-target specificity — % of notochord target (>50% outlined = audit fail)")

# colorbar on a dedicated axis, clear of both panels
cbar_ax = fig.add_axes([0.905, 0.18, 0.014, 0.5])
cb = fig.colorbar(im, cax=cbar_ax, extend="max")
cb.ax.axhline(50, color="#111", lw=1.2)
cb.set_label("% of notochord target  •  50% = audit threshold", fontsize=6)
cb.ax.tick_params(labelsize=6)

# panel letters
fig.text(0.015, 0.945, "A", fontsize=11, fontweight="bold")
fig.text(0.44, 0.945, "B", fontsize=11, fontweight="bold")

save_figure(fig, str(BASE / "figures/composite_crosslocus_specificity.png"))
