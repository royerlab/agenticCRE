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
# # tbxta: Exploring the Target Gene and Cell Type
#
# **Goal**: Understand tbxta (brachyury/no tail) expression in zebrafish and set up
# the design problem before running any optimization.
#
# tbxta is a T-box transcription factor essential for mesoderm formation and
# notochord development in zebrafish. It's one of the best-characterized
# developmental genes, making it an ideal test case for CRE design.
#
# ## Outline
# 1. Query Decima for available cell types at relevant timepoints
# 2. Identify notochord and related cell types
# 3. Predict activity of the endogenous tbxta promoter region
# 4. Establish baseline: what does specificity look like before optimization?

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
# `GeneTarget("tbxta")` auto-detects **notochord** as the target cell type.
# `explore_target()` then:
# - Extracts the endogenous 200 bp promoter (handling strand, rev-comp)
# - Queries Decima at 16 hpf and 24 hpf
# - Computes per-timepoint specificity (target - background)

# %%
target = GeneTarget("tbxta")  # auto-detects notochord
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
# Per-timepoint summary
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
# Plot activity profile for the first available timepoint
tp0 = result.timepoint_results[0]

fig = plot_activity_profile(
    predictions=tp0.predictions,
    target_indices=tp0.target_indices,
    title=f"{result.gene} endogenous promoter: Decima predictions ({tp0.timepoint})",
    target_label="Notochord",
    save_path="endogenous_activity_profile.png",
)
fig.show()
print("Saved: endogenous_activity_profile.png")

# %%
# Compare specificity across timepoints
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
# | Metric | Value |
# |--------|-------|
# | Endogenous specificity | (from above) |
# | Notochord task count | (from above) |
# | Background task count | (from above) |
#
# **Observations**:
# - TODO: fill in after running
#
# **Next**: `02_design_notochord_enhancer.py` — run ISM optimization to design
# a synthetic sequence with improved notochord specificity.
