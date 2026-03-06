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
# # drl: Design LPM-Specific CREs
#
# **Goal**: Optimize synthetic CREs for lateral plate mesoderm (LPM) specificity
# using Decima, starting from multiple biologically-informed seeds.
#
# Unlike tbxta (where we validate known motifs), drl is a **discovery** case —
# the specific TF binding motifs within the regulatory region are not mapped.
# Model predictions will generate novel hypotheses about drl regulatory grammar.
#
# ## Outline
# 1. Baseline: endogenous drl promoter specificity
# 2. Generate seeds from LPM marker gene promoters
# 3. Run `decima_optimize()` from each seed
# 4. Compare convergence trajectories and final specificity
# 5. Cross-predict at 24 hpf — does LPM specificity shift toward blood?
# 6. Select best design(s)
#
# **SLURM**: Run inside a GPU session (~2-4 hours).
# ```bash
# srun --gres=gpu:1 --mem=32G --time=4:00:00 --pty bash
# conda activate gReLu
# jupytext --execute 02_design_lpm_cre.py
# ```

# %% [markdown]
# ## Setup

# %%
import sys
import time

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

sys.path.insert(0, "../../src")

from agenticcre.utils import GeneTarget, explore_target
from agenticcre.utils.explore import generate_seeds
from agenticcre.sdk.tools.decima_tools import (
    decima_optimize,
    decima_predict,
    decima_filter_tasks,
)

# -- Gene-specific config (change these for a different gene) --
GENE = "drl"
TARGET_CELLTYPE = "lateral_plate_mesoderm"
PRIMARY_TP = "16hpf"
SECONDARY_TP = "24hpf"

# -- Optimization parameters --
MAX_ITERATIONS = 100
LAMBDA_OFFTARGET = 1.0
N_MARKERS = 5
N_RANDOM = 1

# %% [markdown]
# ## 1. Baseline Exploration

# %%
target = GeneTarget(GENE, target_celltype=TARGET_CELLTYPE,
                    timepoints=[PRIMARY_TP, SECONDARY_TP])
baseline = explore_target(target)

# %% [markdown]
# ## 2. Generate Seeds
#
# Three seed sources:
# - Endogenous drl promoter + LPM co-marker promoters (hand2, tbx5a, foxf1, eomesa, foxh1)
# - Top tiles from the 6.35 kb specificity landscape (from `01b_tile_6kb_region.py`)
# - Random control

# %%
import json
from pathlib import Path
from agenticcre.utils.explore import Seed

seeds = generate_seeds(
    target,
    strategy="marker_promoters",
    n_markers=N_MARKERS,
    n_random=N_RANDOM,
)

# Load top tiles from 01b (if available)
tile_seeds_path = Path("top_tile_seeds.json")
if tile_seeds_path.exists():
    with open(tile_seeds_path) as f:
        tile_data = json.load(f)
    for td in tile_data:
        seeds.append(Seed(
            name=td["name"],
            sequence=td["sequence"],
            source="tile_6kb",
            gene=None,
        ))
    print(f"Loaded {len(tile_data)} tile seeds from {tile_seeds_path}")
else:
    print(f"Note: {tile_seeds_path} not found — run 01b_tile_6kb_region.py first "
          "to add tile seeds. Continuing with marker + random seeds only.")

print(f"\nTotal seeds: {len(seeds)}\n")
for s in seeds:
    gene_str = f" ({s.gene})" if s.gene else ""
    print(f"  {s.name:25s}  source={s.source:18s}{gene_str}")
    print(f"  {'':25s}  seq={s.sequence[:50]}...")
    print()

# %% [markdown]
# ## 3. Run Optimization

# %%
results = []

for i, seed in enumerate(seeds):
    print(f"\n{'='*60}")
    print(f"[{i+1}/{len(seeds)}] Optimizing from seed: {seed.name}")
    print(f"{'='*60}\n")

    t0 = time.time()

    res = decima_optimize(
        target_celltype=baseline.target_celltype,
        start_sequence=seed.sequence,
        timepoint=PRIMARY_TP,
        max_iterations=MAX_ITERATIONS,
        lambda_offtarget=LAMBDA_OFFTARGET,
        output_csv=f"optimization_{seed.name}.csv",
        verbose=True,
    )

    elapsed = time.time() - t0
    res["seed_name"] = seed.name
    res["seed_source"] = seed.source
    res["seed_gene"] = seed.gene
    res["elapsed_sec"] = elapsed
    results.append(res)

    print(f"\n  Start score:  {res['start_score']:.4f}")
    print(f"  Best score:   {res['best_score']:.4f}")
    print(f"  Improvement:  {res['improvement']:.4f}")
    print(f"  Converged:    {res['converged']}")
    print(f"  Time:         {elapsed:.0f}s")

# %% [markdown]
# ## 4. Compare Results

# %%
df = pd.DataFrame([
    {
        "seed": r["seed_name"],
        "source": r["seed_source"],
        "start_score": r["start_score"],
        "best_score": r["best_score"],
        "improvement": r["improvement"],
        "converged": r["converged"],
        "n_iterations": r["num_iterations"],
        "elapsed_sec": r["elapsed_sec"],
    }
    for r in results
]).sort_values("best_score", ascending=False)

print(df.to_string(index=False))

# %%
# Convergence trajectories
fig, ax = plt.subplots(figsize=(10, 5))

for res in results:
    csv_path = f"optimization_{res['seed_name']}.csv"
    try:
        hist = pd.read_csv(csv_path)
        score_col = None
        for col in ["score", "best_score", "specificity", "objective"]:
            if col in hist.columns:
                score_col = col
                break
        if score_col is None:
            score_col = hist.select_dtypes(include="number").columns[-1]

        ax.plot(hist[score_col], label=res["seed_name"], linewidth=1.5)
    except FileNotFoundError:
        print(f"  Warning: {csv_path} not found, skipping")

ax.set_xlabel("Iteration")
ax.set_ylabel("Specificity score")
ax.set_title(f"{GENE}: convergence across seeds ({PRIMARY_TP})")
ax.legend(fontsize=8, loc="lower right")
plt.tight_layout()
plt.savefig("convergence_comparison.png", dpi=150, bbox_inches="tight")
plt.show()
print("Saved: convergence_comparison.png")

# %% [markdown]
# ## 5. Cross-Predict at 24 hpf
#
# drl expression restricts from broad LPM to blood/heart at 24 hpf.
# Check whether LPM-optimized sequences also show blood enrichment
# (expected from lineage relationship).

# %%
tasks_secondary = decima_filter_tasks(baseline.target_celltype, SECONDARY_TP)
print(f"{SECONDARY_TP}: {tasks_secondary['target_count']} target tasks, "
      f"{tasks_secondary['background_count']} background tasks")

for res in results:
    pred = decima_predict(res["best_sequence"], return_full=True)
    preds = np.array(pred["predictions"])

    tgt_act = float(preds[tasks_secondary["target_indices"]].mean())
    bg_act = float(preds[tasks_secondary["background_indices"]].mean())
    res["specificity_primary"] = res["best_score"]
    res["specificity_secondary"] = tgt_act - bg_act
    res["temporal_consistency"] = res["specificity_secondary"] / max(res["specificity_primary"], 1e-8)

# %%
df_cross = pd.DataFrame([
    {
        "seed": r["seed_name"],
        f"spec_{PRIMARY_TP}": r["specificity_primary"],
        f"spec_{SECONDARY_TP}": r["specificity_secondary"],
        "temporal_consistency": r["temporal_consistency"],
    }
    for r in results
]).sort_values(f"spec_{PRIMARY_TP}", ascending=False)

print(df_cross.to_string(index=False))

# %%
fig, ax = plt.subplots(figsize=(6, 6))

for res in results:
    color = {"endogenous": "#d62728", "marker_promoter": "#1f77b4", "random": "#2ca02c"}
    ax.scatter(
        res["specificity_primary"],
        res["specificity_secondary"],
        c=color.get(res["seed_source"], "gray"),
        s=80,
        zorder=3,
    )
    ax.annotate(
        res["seed_name"].replace("marker_", "").replace("endogenous_", "endo_"),
        (res["specificity_primary"], res["specificity_secondary"]),
        fontsize=7, xytext=(5, 5), textcoords="offset points",
    )

ax.set_xlabel(f"Specificity at {PRIMARY_TP} (LPM)")
ax.set_ylabel(f"Specificity at {SECONDARY_TP} (LPM→blood?)")
ax.set_title(f"{GENE}: temporal transfer of specificity")

lims = [min(ax.get_xlim()[0], ax.get_ylim()[0]), max(ax.get_xlim()[1], ax.get_ylim()[1])]
ax.plot(lims, lims, "k--", alpha=0.3, linewidth=1)

from matplotlib.patches import Patch
ax.legend(
    handles=[
        Patch(color="#d62728", label="Endogenous"),
        Patch(color="#1f77b4", label="Marker promoter"),
        Patch(color="#2ca02c", label="Random"),
    ],
    fontsize=8,
)

plt.tight_layout()
plt.savefig("cross_prediction_24hpf.png", dpi=150, bbox_inches="tight")
plt.show()
print("Saved: cross_prediction_24hpf.png")

# %% [markdown]
# ## 6. Select Best Design(s)

# %%
ranked = sorted(results, key=lambda r: r["best_score"], reverse=True)

print("Top designs:\n")
for i, r in enumerate(ranked[:3]):
    print(f"  #{i+1}: {r['seed_name']}")
    print(f"       spec_{PRIMARY_TP}={r['specificity_primary']:.4f}  "
          f"spec_{SECONDARY_TP}={r['specificity_secondary']:.4f}")
    print(f"       sequence={r['best_sequence'][:60]}...")
    print()

with open("best_designs.fasta", "w") as f:
    for i, r in enumerate(ranked):
        header = (
            f">{r['seed_name']}|spec_{PRIMARY_TP}={r['specificity_primary']:.4f}"
            f"|spec_{SECONDARY_TP}={r['specificity_secondary']:.4f}"
            f"|source={r['seed_source']}"
        )
        f.write(f"{header}\n{r['best_sequence']}\n")

print(f"Saved {len(ranked)} designs to best_designs.fasta")

# %% [markdown]
# ## Summary
#
# **Key questions**:
# - Does the LPM-optimized sequence show blood enrichment at 24 hpf?
#   (expected from lineage restriction)
# - Which seed converges best? Do LPM co-marker promoters (hand2, foxf1)
#   outperform random?
#
# **Deferred**: temporal pulse optimization (`temporal_pattern="pulse"`,
# `peak_timepoint="16hpf"`) — follow-up experiment.
#
# **Next**: `03_motif_analysis.py` — scan for TF motifs to generate
# hypotheses about drl regulatory grammar (EomesA, FoxH1, MixL1, Smads).
