#!/usr/bin/env python
"""Off-target specificity heatmap (SI figure).

Rows = 24 off-target cell types at 16hpf; columns = 6 designs (ihhb, col2a1b) x
(MHB-default, pIGLET14a, pIGLET24b). Colour = predicted activity as % of the
notochord (target) level. Diverging scale centred on the 50%-of-target audit
threshold: cool (<50%, specific) -> grey (50%) -> red (>50%, off-target). Cells
that fail the 50% rule are outlined; each column is annotated with absolute
target activity T and the audit verdict.
"""
import csv
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
from matplotlib.patches import Rectangle
from pathlib import Path

SRC = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf_multisite/direct_34658342"
OUTDIR = Path(__file__).resolve().parent / "analysis/notochord-16hpf/figures"
OUTDIR.mkdir(parents=True, exist_ok=True)

rows = list(csv.DictReader(open(f"{SRC}/offtarget_profiles.csv")))
summary = json.load(open(f"{SRC}/offtarget_profiles_summary.json"))

# column order: locus groups MHB -> pIGLET14a -> pIGLET24b, ihhb then col2a1b
COLS = [
    ("r1_seedY_ihhb", "ihhb", "MHB-default"),
    ("r1_seedX_col2a1b", "col2a1b", "MHB-default"),
    ("ihhb_pIGLET14a", "ihhb", "pIGLET14a"),
    ("col2a1b_pIGLET14a", "col2a1b", "pIGLET14a"),
    ("ihhb_pIGLET24b", "ihhb", "pIGLET24b"),
    ("col2a1b_pIGLET24b", "col2a1b", "pIGLET24b"),
]
design_ids = [c[0] for c in COLS]

# build celltype -> {design: pct} for off-targets only (drop the target row)
cells = {}
for r in rows:
    if r["is_target"] == "1":
        continue
    cells.setdefault(r["celltype"], {})[r["design"]] = float(r["pct_of_target"])

celltypes = sorted(cells, key=lambda ct: -np.mean([cells[ct][d] for d in design_ids]))
M = np.array([[cells[ct][d] for d in design_ids] for ct in celltypes])  # rows x cols

norm = TwoSlopeNorm(vmin=0, vcenter=50, vmax=max(70, M.max()))
cmap = plt.get_cmap("RdBu_r")

fig, ax = plt.subplots(figsize=(8.2, 9.0))
im = ax.imshow(M, aspect="auto", cmap=cmap, norm=norm)

ax.set_xticks(range(len(COLS)))
ax.set_xticklabels([c[1] for c in COLS], fontsize=9)
ax.set_yticks(range(len(celltypes)))
ax.set_yticklabels(celltypes, fontsize=7.5)
ax.tick_params(length=0)
for s in ax.spines.values():
    s.set_visible(False)

# annotate each cell with integer % ; outline the >50% failures
for i in range(len(celltypes)):
    for j in range(len(COLS)):
        v = M[i, j]
        ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=6.5,
                color="white" if (v < 18 or v > 78) else "black")
        if v > 50:
            ax.add_patch(Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False,
                                   edgecolor="#111111", lw=1.4))

# locus-group separators + banners
group_bounds = [0, 2, 4, 6]
for b in group_bounds[1:-1]:
    ax.axvline(b - 0.5, color="white", lw=3)
for (lo, hi, lab) in [(0, 2, "MHB-default"), (2, 4, "pIGLET14a"), (4, 6, "pIGLET24b")]:
    ax.text((lo + hi) / 2 - 0.5, -1.4, lab, ha="center", va="center",
            fontsize=9.5, fontweight="bold")

# per-column T + verdict annotation (below the x tick labels)
for j, (did, warm, locus) in enumerate(COLS):
    s = summary[did]
    v = s["verdict"]
    ax.text(j, len(celltypes) + 0.15, f"T={s['target_mean']:.1f}",
            ha="center", va="top", fontsize=7.5)
    ax.text(j, len(celltypes) + 0.95,
            f"{v}\n({s['n_over_50']}/24>50%)", ha="center", va="top", fontsize=7.5,
            color=("#1a7a3a" if v == "PASS" else "#b31b1b"), fontweight="bold")

cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02, extend="max")
cbar.ax.axhline(50, color="#111111", lw=1.4)  # threshold marker on the bar
cbar.set_label("activity as % of notochord (target)  •  50% = audit threshold", fontsize=8.5)

ax.set_title("Off-target specificity of notochord@16hpf designs across insertion sites\n"
             "(Decima re-prediction; cells >50% of target are outlined = audit FAIL)",
             fontsize=10.5, pad=26)
ax.set_ylabel("off-target cell type (16hpf)", fontsize=9)

fig.tight_layout()
for ext in ("png", "pdf"):
    fig.savefig(OUTDIR / f"offtarget_heatmap.{ext}", dpi=300, bbox_inches="tight")
print("wrote", OUTDIR / "offtarget_heatmap.png", "+ .pdf")
print(f"matrix {M.shape}  range {M.min():.1f}-{M.max():.1f}%")
