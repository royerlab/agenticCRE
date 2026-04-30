# ---
# jupyter:
#   jupytext:
#     formats: py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.1
#   kernelspec:
#     display_name: gReLu
#     language: python
#     name: grelu
# ---

# %% [markdown]
# # drl: Exploring the Target Gene and Cell Type
#
# **Goal**: Understand drl (draculin) expression in zebrafish and set up
# the design problem before running any optimization.
#
# drl is the foundational pan-lateral plate mesoderm (LPM) marker in zebrafish,
# encoding a zinc-finger protein. It labels the entire LPM from gastrulation
# through initial differentiation, then progressively restricts to blood and
# cardiovascular lineages before disappearing (~24 hpf).
#
# ## Outline
# 1. Query Decima for available cell types at 16 hpf and 24 hpf
# 2. Identify LPM and blood-related cell types
# 3. Predict activity of the endogenous drl promoter region
# 4. Establish baseline specificity

# %% [markdown]
# ## Setup

# %%
import sys
sys.path.insert(0, "../../src")

from agenticcre.utils import GeneTarget, explore_target
from agenticcre.utils.plotting import plot_activity_profile, plot_specificity_comparison

# %% [markdown]
# ## 1. Run exploration
#
# drl is not in the default KNOWN_MARKERS auto-detection, so we set
# `target_celltype` explicitly. At 16 hpf, drl marks the broad LPM.

# %%
target = GeneTarget("drl", target_celltype="lateral_plate_mesoderm")
result = explore_target(target)

# %% [markdown]
# ## 2. Inspect results

# %%
print(f"Gene:           {result.gene}")
print(f"Cell type:      {result.target_celltype}")
print(f"Tissue group:   {result.tissue_group}")
print(f"Sequence:       {result.sequence[:60]}... ({len(result.sequence)} bp)")
print(f"Coordinates:    {result.sequence_coords}")
print(f"Marker genes:   {result.marker_genes}")

# %%
for tp in result.timepoint_results:
    print(
        f"{tp.timepoint}: "
        f"target={tp.target_activity:.4f}  "
        f"bg={tp.background_activity:.4f}  "
        f"specificity={tp.specificity:.4f}  "
        f"(n_target={len(tp.target_indices)}, n_bg={len(tp.background_indices)})"
    )

# %% [markdown]
# ## 3. Visualize activity across cell types

# %%
if result.timepoint_results:
    tp0 = result.timepoint_results[0]
    fig = plot_activity_profile(
        predictions=tp0.predictions,
        target_indices=tp0.target_indices,
        title=f"{result.gene} endogenous promoter: Decima predictions ({tp0.timepoint})",
        target_label="LPM",
        save_path="endogenous_activity_profile.png",
    )
    fig.show()
    print("Saved: endogenous_activity_profile.png")

# %%
if len(result.timepoint_results) > 1:
    fig2 = plot_specificity_comparison(
        timepoint_results=[
            {
                "timepoint": r.timepoint,
                "target_activity": r.target_activity,
                "background_activity": r.background_activity,
                "specificity": r.specificity,
            }
            for r in result.timepoint_results
        ],
        title=f"{result.gene}: specificity across timepoints",
        save_path="specificity_comparison.png",
    )
    fig2.show()
    print("Saved: specificity_comparison.png")

# %% [markdown]
# ## 4. Summary & Next Steps
#
# **Key question**: Does Decima see LPM specificity in the endogenous drl promoter
# at 16 hpf? And does the signal shift toward blood at 24 hpf (matching the known
# expression restriction)?
#
# **Next**: `02_design_lpm_cre.py` — optimize synthetic CREs for LPM specificity
# using marker gene promoter seeds.
