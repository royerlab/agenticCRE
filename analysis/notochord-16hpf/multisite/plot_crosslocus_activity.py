#!/usr/bin/env python
"""Cross-locus target-activity panel (companion to the off-target heatmap).

Absolute predicted notochord (target) activity T for the two warm-starts
(ihhb, col2a1b) across the three insertion sites (MHB-default, pIGLET14a,
pIGLET24b). Log y so the endogenous notochord ceiling and the designs share one
axis. Marker fill encodes the off-target audit verdict (filled = PASS, hollow =
FAIL). Shows that activity drops 2-6x from the MHB context to the safe-harbor
loci while staying far above the endogenous ceiling.

Checkpoint: Zebrahub Decima (V2). Same numbers as the heatmap panel.
"""
import csv
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from pathlib import Path

BASE = Path(__file__).resolve().parent / "analysis/notochord-16hpf"
summary = json.load(open(BASE / "multisite/offtarget_profiles_summary.json"))
endo = [float(x["target_mean"]) for x in csv.DictReader(open(BASE / "sequences/ranked_candidates.csv"))
        if x["source"] == "endogenous"]
OUTDIR = BASE / "figures"

LOCI = ["MHB-default", "pIGLET14a", "pIGLET24b"]
SERIES = {
    "ihhb": ("#0072B2", ["r1_seedY_ihhb", "ihhb_pIGLET14a", "ihhb_pIGLET24b"]),
    "col2a1b": ("#D55E00", ["r1_seedX_col2a1b", "col2a1b_pIGLET14a", "col2a1b_pIGLET24b"]),
}

fig, ax = plt.subplots(figsize=(5.6, 5.0))

# endogenous reference band (best-to-worst of the 20 endogenous candidates)
ax.axhspan(min(endo), max(endo), color="#9aa0a6", alpha=0.18, zorder=0)
ax.text(2.02, max(endo), f"endogenous\nnotochord\ncandidates\n(n={len(endo)})",
        fontsize=7.5, va="top", ha="left", color="#5f6368")

x = np.arange(len(LOCI))
warms = list(SERIES)
color = {w: SERIES[w][0] for w in warms}
Tv = {w: [summary[i]["target_mean"] for i in SERIES[w][1]] for w in warms}
verd = {w: [summary[i]["verdict"] for i in SERIES[w][1]] for w in warms}

for w in warms:
    ax.plot(x, Tv[w], "-", color=color[w], lw=2, zorder=2)
    for xi, ti, v in zip(x, Tv[w], verd[w]):
        ax.plot(xi, ti, "o", ms=10, zorder=3,
                mfc=(color[w] if v == "PASS" else "white"), mec=color[w], mew=2)

# value labels: at each locus, higher series above / lower below (avoids overlap)
for xi in x:
    for rank, w in enumerate(sorted(warms, key=lambda w: Tv[w][xi], reverse=True)):
        dy, va = (13, "bottom") if rank == 0 else (-16, "top")
        ax.annotate(f"{Tv[w][xi]:.1f}", (xi, Tv[w][xi]), textcoords="offset points",
                    xytext=(0, dy), ha="center", va=va, fontsize=8, color=color[w])

# series names in the left margin, clear of the value labels
for w in warms:
    ax.text(-0.5, Tv[w][0], w, color=color[w], fontsize=10.5, fontweight="bold",
            ha="right", va="center")

ax.set_yscale("log")
ax.set_xticks(x)
ax.set_xticklabels(LOCI, fontsize=9.5)
ax.set_xlim(-1.15, 2.35)
ax.set_ylim(0.013, 16)
ax.set_ylabel("target (notochord) activity T  —  log scale", fontsize=9.5)
ax.set_title("Target activity drops across insertion sites\n"
             "Zebrahub Decima (V2) · notochord @ 16hpf", fontsize=10.5)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", which="both", color="#e6e6e6", lw=0.6, zorder=0)

legend = [Line2D([0], [0], marker="o", color="#444", mfc="#444", ms=9, lw=0, label="passes off-target audit"),
          Line2D([0], [0], marker="o", color="#444", mfc="white", mec="#444", mew=2, ms=9, lw=0, label="fails off-target audit")]
ax.legend(handles=legend, fontsize=8, loc="lower left", frameon=False)

fig.tight_layout()
for ext in ("png", "pdf"):
    fig.savefig(OUTDIR / f"crosslocus_activity.{ext}", dpi=300, bbox_inches="tight")
print("wrote", OUTDIR / "crosslocus_activity.png", "+ .pdf")
