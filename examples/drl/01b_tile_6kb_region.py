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
# # drl: Tiling the 6.35 kb Regulatory Region
#
# **Goal**: Build a "specificity landscape" of the 6.35 kb upstream region
# by scoring overlapping 200 bp tiles for LPM specificity via Decima.
# Identify the sub-regions that actually drive specificity vs. passengers.
#
# **Background**: The 6.35 kb region (Mosimann 2015) drives pan-LPM
# expression but is "large and imperfect" — it produces extended and ectopic
# expression. Prummel 2019 narrowed it to a +2.0 kb element. This analysis
# maps the specificity signal at 200 bp resolution.
#
# ## Outline
# 1. Load the 6.35 kb sequence from FASTA
# 2. Tile into 200 bp windows (step = 50 bp, 123 tiles)
# 3. Score each tile with Decima for LPM specificity at 16 hpf
# 4. Plot the specificity landscape
# 5. Identify top tiles and save as seeds for optimization
#
# **GPU time**: ~10-15 min (123 predictions)

# %% [markdown]
# ## Setup

# %%
import sys
import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

sys.path.insert(0, "../../src")

from agenticcre.utils.explore import tile_and_score, tile_sequence, TilingResult
from agenticcre.sdk.tools.decima_tools import decima_list_celltypes, decima_filter_tasks

# -- Config --
_REPO_ROOT = Path(__file__).resolve().parents[2]
FASTA_PATH = str(_REPO_ROOT / "prediction" / "input_data" / "tbxta_elavl3_drl_promotors.fasta")
SEQUENCE_HEADER = "-6.3drl_promotor"
TIMEPOINT = "16hpf"
WINDOW = 200
STEP = 50
N_TOP_TILES = 5

# -- Discover the correct Decima cell type name for LPM --
# "lateral plate mesoderm" may or may not exist in Decima's task list.
# Try candidate names and pick the first that matches.
_CANDIDATES = ["lateral plate mesoderm", "lateral mesoderm",
               "lateral_plate_mesoderm", "lateral_mesoderm"]

ct_info = decima_list_celltypes(timepoint=TIMEPOINT)
print(f"{TIMEPOINT}: {ct_info['count']} cell types")

TARGET_CELLTYPE = None
for name in _CANDIDATES:
    result = decima_filter_tasks(target_celltype=name, timepoint=TIMEPOINT)
    if result["target_count"] > 0:
        TARGET_CELLTYPE = name
        print(f"Found LPM cell type: {name!r} ({result['target_count']} target tasks)")
        break

if TARGET_CELLTYPE is None:
    # Show available cell types containing "lateral" or "mesoderm"
    matches = [c for c in ct_info["celltypes"]
               if "lateral" in c.lower() or "mesoderm" in c.lower() or "lpm" in c.lower()]
    print(f"WARNING: No LPM cell type found. Candidates tried: {_CANDIDATES}")
    print(f"Cell types containing 'lateral'/'mesoderm': {matches}")
    print(f"All cell types: {ct_info['celltypes']}")
    raise ValueError("Could not find LPM cell type in Decima. "
                     "Update _CANDIDATES list above with the correct name.")

# %% [markdown]
# ## 1. Load the 6.35 kb Sequence

# %%
# Parse the drl sequence from the multi-gene FASTA
sequences = {}
with open(FASTA_PATH) as f:
    name = None
    seqs = []
    for line in f:
        line = line.strip()
        if line.startswith(">"):
            if name and seqs:
                sequences[name] = "".join(seqs).upper()
            name = line[1:]
            seqs = []
        else:
            seqs.append(line)
    if name and seqs:
        sequences[name] = "".join(seqs).upper()

drl_seq = sequences[SEQUENCE_HEADER]
print(f"Loaded: {SEQUENCE_HEADER}")
print(f"Length: {len(drl_seq)} bp")
print(f"First 60: {drl_seq[:60]}")
print(f"Last 60:  {drl_seq[-60:]}")

# %%
# Preview tiling (no GPU)
tiles_preview = tile_sequence(drl_seq, window=WINDOW, step=STEP)
print(f"\nTiling: {len(tiles_preview)} tiles, {WINDOW}bp window, {STEP}bp step")
print(f"Coverage: positions 0–{(len(tiles_preview)-1)*STEP + WINDOW} of {len(drl_seq)} bp")

# %% [markdown]
# ## 2. Score Each Tile
#
# Run `decima_predict()` on all 123 tiles and compute LPM specificity.

# %%
print(f"Scoring {len(tiles_preview)} tiles for {TARGET_CELLTYPE} at {TIMEPOINT}...\n")

tiling_result = tile_and_score(
    sequence=drl_seq,
    target_celltype=TARGET_CELLTYPE,
    timepoint=TIMEPOINT,
    window=WINDOW,
    step=STEP,
    source_name="drl_6.35kb",
)

print(f"\nDone. Best tile: index={tiling_result.best_tile.index}, "
      f"pos={tiling_result.best_tile.start}-{tiling_result.best_tile.end}, "
      f"specificity={tiling_result.best_tile.specificity:.4f}")

# %% [markdown]
# ## 3. Specificity Landscape
#
# Plot specificity (target - background) across the 6.35 kb region.

# %%
positions = [t.start for t in tiling_result.tiles]
specificities = [t.specificity for t in tiling_result.tiles]
target_acts = [t.target_activity for t in tiling_result.tiles]
bg_acts = [t.background_activity for t in tiling_result.tiles]

fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True,
                          gridspec_kw={"height_ratios": [2, 1]})

# Top panel: specificity
ax1 = axes[0]
ax1.fill_between(positions, specificities, alpha=0.3, color="#1f77b4")
ax1.plot(positions, specificities, color="#1f77b4", linewidth=1.5)
ax1.axhline(y=0, color="gray", linestyle="--", alpha=0.5)

# Mark top tiles
top_tiles = sorted(tiling_result.tiles, key=lambda t: t.specificity, reverse=True)[:N_TOP_TILES]
for rank, t in enumerate(top_tiles):
    ax1.axvspan(t.start, t.end, alpha=0.15, color="#d62728")
    ax1.annotate(f"#{rank+1}", (t.start + WINDOW // 2, t.specificity),
                 fontsize=8, ha="center", va="bottom", color="#d62728", fontweight="bold")

ax1.set_ylabel("Specificity (target - background)")
ax1.set_title(f"drl 6.35 kb: LPM specificity landscape ({TIMEPOINT})")

# Bottom panel: raw activities
ax2 = axes[1]
ax2.plot(positions, target_acts, color="#d62728", linewidth=1, label="LPM (target)")
ax2.plot(positions, bg_acts, color="#1f77b4", linewidth=1, label="Background", alpha=0.7)
ax2.set_xlabel("Position in 6.35 kb region (bp)")
ax2.set_ylabel("Mean predicted activity")
ax2.legend(fontsize=8)

plt.tight_layout()
plt.savefig("specificity_landscape.png", dpi=150, bbox_inches="tight")
plt.show()
print("Saved: specificity_landscape.png")

# %% [markdown]
# ## 4. Top Tiles

# %%
print(f"Top {N_TOP_TILES} tiles by LPM specificity:\n")
rows = []
for rank, t in enumerate(top_tiles):
    print(f"  #{rank+1}: pos={t.start:5d}-{t.end:5d}  "
          f"spec={t.specificity:.4f}  "
          f"target={t.target_activity:.4f}  bg={t.background_activity:.4f}")
    rows.append({
        "rank": rank + 1,
        "start": t.start,
        "end": t.end,
        "specificity": t.specificity,
        "target_activity": t.target_activity,
        "background_activity": t.background_activity,
        "sequence": t.sequence,
    })

df_top = pd.DataFrame(rows)

# %% [markdown]
# ## 5. Save Results
#
# Save top tiles as a FASTA (for use as seeds in `02_design_lpm_cre.py`)
# and full tiling data as CSV.

# %%
# Save top tiles as FASTA
with open("top_tiles.fasta", "w") as f:
    for _, row in df_top.iterrows():
        f.write(f">tile_pos_{row['start']}|rank={row['rank']}|spec={row['specificity']:.4f}\n")
        f.write(f"{row['sequence']}\n")
print(f"Saved: top_tiles.fasta ({len(df_top)} tiles)")

# Save full tiling as CSV
df_all = pd.DataFrame([
    {
        "index": t.index,
        "start": t.start,
        "end": t.end,
        "target_activity": t.target_activity,
        "background_activity": t.background_activity,
        "specificity": t.specificity,
    }
    for t in tiling_result.tiles
])
df_all.to_csv("tiling_scores.csv", index=False)
print(f"Saved: tiling_scores.csv ({len(df_all)} rows)")

# Save top tile sequences as JSON (easy to load in notebook 02)
top_seeds = [
    {"name": f"tile_pos_{t.start}", "start": t.start, "end": t.end,
     "sequence": t.sequence, "specificity": t.specificity}
    for t in top_tiles[:3]  # top 3 for optimization seeds
]
with open("top_tile_seeds.json", "w") as f:
    json.dump(top_seeds, f, indent=2)
print(f"Saved: top_tile_seeds.json ({len(top_seeds)} seeds)")

# %% [markdown]
# ## Summary
#
# | Metric | Value |
# |--------|-------|
# | Total tiles | (from above) |
# | Best tile position | (from above) |
# | Best tile specificity | (from above) |
# | Specificity range | (from above) |
#
# **Next**: Load `top_tile_seeds.json` in `02_design_lpm_cre.py` as
# additional seeds for optimization. These tiles start from the most
# LPM-specific sub-regions of the 6.35 kb — they should outperform
# random seeds and possibly marker promoter seeds.
