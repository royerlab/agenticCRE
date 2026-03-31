#!/usr/bin/env python3
"""Generate full 12-slide Pareto MHB analysis deck."""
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

# Figure base paths
SWEEP = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/pareto-sweep-midbrain_hindbrain_boundary/figures"
LANDSCAPE = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/pareto-landscape"
PARETO_ANALYSIS = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/pareto-analysis"
ALPHAGEN = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/alphagen-decima-predict"


def fig(base, name):
    p = f"{base}/{name}"
    return p if Path(p).exists() else None


prs = new_presentation()

# =========================================================================
# Slide 1: Title
# =========================================================================
slide = add_blank_slide(prs)
make_title_slide(slide,
    title="Pareto Front Analysis of ISM-Designed MHB Enhancers",
    author="Yang-Joon Kim",
    affiliation="CZ Biohub SF",
    date="March 2026",
)

# =========================================================================
# Slide 2: Motivation — seed basins
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide,
    title="ISM from different seeds finds distinct sequence basins, raising a key question")
add_bullets(slide, LEFT_MARGIN, Inches(1.4), Inches(5.5), Inches(3.5), [
    "16 seeds for MHB @ 16hpf, 100 ISM rounds each",
    "Final sequences are ~54% identical (Hamming ~90/200bp)",
    ("CV by difficulty: ", "MHB 21% (seed-dependent), adaxial 8.4%"),
    ("Question: ", "Is there a trade-off between target expression and specificity?"),
])
f = fig(PARETO_ANALYSIS, "02_trajectory_paths_mhb.png")
if f:
    add_figure(slide, f, Inches(7.0), Inches(1.4), width=Inches(5.8))

# =========================================================================
# Slide 3: Metric-dependent trade-off
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide,
    title="The trade-off structure depends on which specificity metric you use")
f = fig(LANDSCAPE, "01_dense_landscape_mhb.png")
if f:
    add_figure(slide, f, Inches(0.3), Inches(1.4), width=Inches(12.5))
add_bullets(slide, LEFT_MARGIN, Inches(5.8), CONTENT_W, Inches(1.5), [
    ("Gap (T\u2212B): ", "r=0.905 with target \u2014 essentially 1D, no trade-off"),
    ("Log-gap log(T/B): ", "r=0.528 \u2014 genuine 2D Pareto structure"),
])

# =========================================================================
# Slide 4: Experiment design
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide,
    title="Multi-objective sweep: 20 seeds \u00d7 4 objectives = 80 ISM runs on DanioDecima")
add_bullets(slide, LEFT_MARGIN, Inches(1.5), CONTENT_W, Inches(2.0), [
    ("Hypothesis: ", "Different objectives push seeds to different Pareto regions"),
    "Same 20 seeds across all objectives for paired comparison",
    "MHB @ 16hpf, chr4 insertion site, 100 rounds each, ~5.9M evaluations total",
])
# Table: objective grid
table_data = [
    ["Objective", "Formula", "Hypothesis"],
    ["Simple gap", "T \u2212 B", "High target, moderate leakage"],
    ["Log-gap \u03b5=0.1", "log(T+0.1) \u2212 log(B+0.1)", "Best specificity balance"],
    ["Log-gap \u03b5=0.01", "log(T+0.01) \u2212 log(B+0.01)", "Most conservative"],
    ["Target only", "T", "Max expression, no specificity"],
]
add_table(slide, Inches(0.8), Inches(3.8), Inches(11.5), Inches(2.8),
          rows=len(table_data), cols=len(table_data[0]), data=table_data)

# =========================================================================
# Slide 5: Pareto by objective
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide,
    title="Objective function choice \u2014 not seed \u2014 determines Pareto position")
f = fig(SWEEP, "diag_02_pareto_by_objective.png")
if f:
    add_figure(slide, f, Inches(0.3), Inches(1.3), width=Inches(12.5))

# =========================================================================
# Slide 6: Leakage gradient (dual panel: gap + log-gap)
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide,
    title="Off-target leakage shows a continuous gradient from clean (green) to leaky (red)")
f = fig(SWEEP, "diag_01b_pareto_dual_leakage.png")
if f:
    add_figure(slide, f, Inches(0.3), Inches(1.3), width=Inches(12.5))

# =========================================================================
# Slide 7: Log-gap wins
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide,
    title="Log-gap \u03b5=0.1 achieves the cleanest specificity: only 18% leaky off-targets")
add_bullets(slide, LEFT_MARGIN, Inches(1.5), CONTENT_W, Inches(3.0), [
    ("Gap (T\u2212B): ", "Target=4.15, 37% leaky \u2014 rising tide lifts all boats"),
    ("Log-gap \u03b5=0.1: ", "Target=1.57, 18% leaky \u00b13% \u2014 best balance for imaging"),
    ("Log-gap \u03b5=0.01: ", "Target=0.75, 22% leaky \u2014 below detection threshold"),
    ("Target-only: ", "Target=5.81, 100% leaky \u2014 positive control for non-specific"),
])
add_callout_box(slide, Inches(0.8), Inches(5.2), Inches(11.7), Inches(1.2),
                "Recommendation:", "Use log-gap \u03b5=0.1 for wet-lab MHB enhancer candidates")

# =========================================================================
# Slide 8: Celltype heatmap
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide,
    title="Neural crest and somite are the dominant off-target leakers across all objectives")
f = fig(SWEEP, "diag_03_celltype_heatmap_top20.png")
if f:
    add_figure(slide, f, Inches(0.8), Inches(1.3), width=Inches(11.5))

# =========================================================================
# Slide 9: Cross-model disagreement
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide,
    title="AlphaGenome-ft and DanioDecima disagree completely on MHB sequence quality (r=0.13)")
f = fig(ALPHAGEN, "pareto_alphagen_vs_decima.png")
if f:
    add_figure(slide, f, Inches(0.3), Inches(1.3), width=Inches(12.5))

# =========================================================================
# Slide 10: Motif enrichment
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide,
    title="ISM-optimized MHB sequences are enriched for biologically correct TF motifs")
add_bullets(slide, LEFT_MARGIN, Inches(1.5), Inches(6.0), Inches(2.5), [
    "Top 8 MHB sequences (by gap) vs 100 random sequences, consensus motif scan",
])
motif_data = [
    ["Motif", "Fold Enrichment", "MHB-relevant?", "Notes"],
    ["Sox (SOX2/3)", "20.8\u00d7", "Yes", "Neural/MHB identity"],
    ["TCF/LEF (Wnt)", "7.5\u00d7", "Yes", "Canonical MHB pathway"],
    ["TATA-box", "4.8\u00d7", "Promoter", "Core promoter element"],
    ["E-box (bHLH)", "1.7\u00d7", "General", "Neural, ubiquitous"],
    ["ETS (FGF)", "1.3\u00d7", "Yes", "FGF signaling downstream"],
]
add_table(slide, Inches(0.8), Inches(2.5), Inches(11.5), Inches(3.5),
          rows=len(motif_data), cols=len(motif_data[0]), data=motif_data)
add_callout_box(slide, Inches(0.8), Inches(6.0), Inches(11.7), Inches(0.8),
                "Key:", "DanioDecima ISM learns Wnt + Sox motifs \u2014 the canonical MHB patterning signals")

# =========================================================================
# Slide 11: Conclusions
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide,
    title="Conclusions: objective function navigates the Pareto front between expression and specificity")
add_bullets(slide, LEFT_MARGIN, Inches(1.5), CONTENT_W, Inches(4.5), [
    ("1. ", "Objective function choice > seed choice for determining where designs land on the Pareto front"),
    ("2. ", "Log-gap \u03b5=0.1 is the best objective for clean MHB expression: 18% leaky, log-gap=1.11"),
    ("3. ", "Neural crest and somite are the main off-target leakers (biologically plausible)"),
    ("4. ", "AlphaGenome-ft and DanioDecima disagree completely (r=0.13) \u2014 designs are model-specific"),
    ("5. ", "ISM learns biologically correct MHB motifs: Sox (20.8\u00d7), TCF/LEF (7.5\u00d7)"),
])

# =========================================================================
# Slide 12: Next steps
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide,
    title="Next steps: wet-lab candidates, full motif analysis, and cross-model investigation")
add_bullets(slide, LEFT_MARGIN, Inches(1.5), CONTENT_W, Inches(4.5), [
    ("Wet-lab: ", "Select top 3\u20135 log-gap \u03b5=0.1 seeds + 1 gap + 1 target-only control for Vera"),
    ("Motifs: ", "Install MOODS/pyjaspar for full JASPAR PWM scanning (not just consensus)"),
    ("Cross-model: ", "Investigate why AlphaGenome-ft and DanioDecima disagree \u2014 fine-tuning issue?"),
    ("Paper figure: ", "Overlay DanioDecima ISM + AlphaGenome-ft + endogenous on same Pareto plot"),
])

# =========================================================================
# Backup Slide 1: Pareto evolution over rounds
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide, title="[Backup] The Pareto front emerges and sharpens over ISM rounds")
f = fig(LANDSCAPE, "03_pareto_evolution_mhb.png")
if f:
    add_figure(slide, f, Inches(0.5), Inches(1.3), width=Inches(12.0))

# =========================================================================
# Backup Slide 2: Extrapolation
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide, title="[Backup] Bootstrap extrapolation: ~12% Pareto-optimal at N=100 seeds")
f = fig(LANDSCAPE, "05_pareto_extrapolation_mhb.png")
if f:
    add_figure(slide, f, Inches(0.5), Inches(1.3), width=Inches(12.0))

# =========================================================================
# Backup Slide 3: Objective summary 4-panel
# =========================================================================
slide = add_blank_slide(prs)
make_content_slide(slide, title="[Backup] Quantitative comparison across all 4 objective functions")
f = fig(SWEEP, "diag_06_objective_summary.png")
if f:
    add_figure(slide, f, Inches(0.3), Inches(1.3), width=Inches(12.5))

# =========================================================================
# Save
# =========================================================================
out = "docs/slides/pareto-mhb-2026-03-30.pptx"
Path("docs/slides").mkdir(parents=True, exist_ok=True)
prs.save(out)
print(f"Generated: {out}")
print(f"  {len(prs.slides)} slides ({12} main + {len(prs.slides)-12} backup)")

# Verify
total_img = sum(1 for s in prs.slides for sh in s.shapes if sh.shape_type == 13)
print(f"  {total_img} figures embedded")

import os
size_kb = os.path.getsize(out) / 1024
print(f"  File size: {size_kb:.0f} KB")
