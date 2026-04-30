#!/usr/bin/env python3
"""Preview: 2 slides to test layout and styling."""
import sys
from pathlib import Path

_helpers_dirs = [
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/generate-slides/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/generate-slides/*/scripts"),
]
for d in _helpers_dirs:
    if (d / "pptx_helpers.py").exists():
        sys.path.insert(0, str(d))
        break

from pptx_helpers import *

# Figure paths
SWEEP = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/pareto-sweep-midbrain_hindbrain_boundary/figures"
LANDSCAPE = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/pareto-landscape"

prs = new_presentation()

# --- Preview Slide 1: Content slide with bullets (Slide 7 in outline) ---
slide = add_blank_slide(prs)
make_content_slide(
    slide,
    title="Log-gap \u03b5=0.1 achieves the cleanest specificity: only 18% leaky off-targets",
)
add_bullets(slide, LEFT_MARGIN, Inches(1.5), CONTENT_W, Inches(3.0), [
    ("Gap (T\u2212B): ", "Target=4.15, 37% leaky \u2014 rising tide lifts all boats"),
    ("Log-gap \u03b5=0.1: ", "Target=1.57, 18% leaky \u2014 best balance for imaging"),
    ("Log-gap \u03b5=0.01: ", "Target=0.75, 22% leaky \u2014 too conservative, below detection"),
    ("Target-only: ", "Target=5.81, 100% leaky \u2014 no specificity at all"),
])
add_callout_box(slide, Inches(0.8), Inches(5.2), Inches(11.7), Inches(1.2),
                "Recommendation:", "Use log-gap \u03b5=0.1 for wet-lab MHB enhancer candidates")

# --- Preview Slide 2: Figure slide (Slide 5 in outline) ---
slide = add_blank_slide(prs)
make_content_slide(
    slide,
    title="Objective function choice \u2014 not seed \u2014 determines Pareto position",
)
fig_path = f"{SWEEP}/diag_02_pareto_by_objective.png"
if Path(fig_path).exists():
    add_figure(slide, fig_path, Inches(0.5), Inches(1.4), width=Inches(12.0))

# Save
out = "docs/slides/preview_pareto_mhb.pptx"
Path("docs/slides").mkdir(parents=True, exist_ok=True)
prs.save(out)
print(f"Preview saved: {out} ({len(prs.slides)} slides)")
