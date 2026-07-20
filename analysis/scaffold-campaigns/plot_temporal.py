#!/usr/bin/env python
"""Plot notochord temporal specificity across DanioCell stages (3 enhancers)."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

_helpers_dirs = [
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/figure-style/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"),
]
for d in _helpers_dirs:
    if (d / "figure_helpers.py").exists():
        sys.path.insert(0, str(d)); break
from figure_helpers import apply_style, save_figure, get_palette
import matplotlib.pyplot as plt
apply_style()
for k in ("xtick.major.width", "ytick.major.width", "xtick.minor.width", "ytick.minor.width"):
    plt.rcParams[k] = 0.4

T ="/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/campaigns_scaffold/temporal"
df = pd.read_csv(f"{T}/noto_temporal_daniocell.csv")

def start(s): return float(str(s).split("-")[0])
stages = sorted(df["stage"].unique(), key=start)
x = np.arange(len(stages))
labels = {"NOTO_v2_ISM_random_seed_42": "seed_42 (lead)",
          "NOTO_v2_ISM_NOTO16_C02_noto_v2": "noto_v2", "NOTO_v2_ISM_NOTO16_C03_foxa2": "foxa2"}
pal = get_palette(3)

fig, axes = plt.subplots(2, 1, figsize=(5, 4.6), sharex=True)
axA, axB = axes
# requested-stage shading (16/24/48 hpf window where specificity holds)
req = [stages.index(s) for s in ("14-21", "24-34", "48-58") if s in stages]
for ax in axes:
    ax.axvspan(min(req) - 0.4, max(req) + 0.4, color="0.90", zorder=0)

for i, (sid, lab) in enumerate(labels.items()):
    d = df[df["sequence"] == sid].set_index("stage").reindex(stages)
    axA.plot(x, d["target_mean"].values, "-o", ms=3, lw=1.2, color=pal[i], label=lab)
    axB.plot(x, d["frac_50pct"].values, "-o", ms=3, lw=1.2, color=pal[i], label=lab)

axA.set_ylabel("notochord activity (target mean)")
axA.set_title("notochord enhancers on daniocell decima — temporal profile")
axA.legend(frameon=False, fontsize=6)
axB.set_ylabel("off-target load\n(% cell types > 50% of target)")
axB.set_xlabel("developmental stage (hpf bin)")
axB.set_xticks(x); axB.set_xticklabels(stages, rotation=45, ha="right")
# annotate the held-specificity window
axB.annotate("optimized window\n(16–48 hpf): specific",
             xy=(np.mean(req), 8), xytext=(np.mean(req), 30),
             ha="center", fontsize=6, color="0.35",
             arrowprops=dict(arrowstyle="-", color="0.6", lw=0.4))
for ax in axes:
    ax.tick_params(width=0.4)
    for sp in ax.spines.values():
        sp.set_linewidth(0.4)
save_figure(fig, f"{T}/noto_temporal_specificity.png")
print("done")
