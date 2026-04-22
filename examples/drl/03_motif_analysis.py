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
# # drl: Motif Analysis of Optimized CREs — Hypothesis Generation
#
# **Goal**: Scan Decima-optimized sequences for TF motifs to generate hypotheses
# about drl regulatory grammar. Unlike tbxta (where we validate known motifs),
# the specific binding sites within the drl regulatory region are **not mapped**
# — this is a discovery opportunity.
#
# **Known upstream regulators** (Prummel 2019):
# - EomesA (T-box) — constitutive-active forms augment +2.0drl reporter
# - FoxH1 (Forkhead) — interaction partner of EomesA
# - MixL1 (Homeodomain) — LPM specification
# - Smad2/3 (BMP/Nodal pathway) — bind enhancer region
#
# **Depends on**: `02_design_lpm_cre.py` output (`best_designs.fasta`)
#
# ## Outline
# 1. Load optimized sequences + endogenous baseline
# 2. Scan for JASPAR TF binding motifs
# 3. Validate against known LPM markers
# 4. Compare motif composition — what did the model learn?
# 5. Positional analysis of key motifs
# 6. Summary: novel hypotheses about drl regulatory grammar

# %% [markdown]
# ## Setup

# %%
import sys
from pathlib import Path
from collections import defaultdict

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

sys.path.insert(0, "../../src")

from agenticcre.sdk.tools.jaspar_tools import jaspar_scan
from agenticcre.sdk.tools.motif_validate_tools import validate_motifs, get_known_markers
from agenticcre.utils import GeneTarget, explore_target

# -- Gene-specific config --
GENE = "drl"
TARGET_CELLTYPE = "lateral_plate_mesoderm"

# %% [markdown]
# ## 1. Load Sequences

# %%
fasta_path = Path("best_designs.fasta")
if not fasta_path.exists():
    raise FileNotFoundError(
        f"{fasta_path} not found. Run 02_design_lpm_cre.py first."
    )

sequences = {}
with open(fasta_path) as f:
    name = None
    for line in f:
        line = line.strip()
        if line.startswith(">"):
            name = line[1:].split("|")[0]
        elif name:
            sequences[name] = line
            name = None

print(f"Loaded {len(sequences)} optimized sequences:")
for name, seq in sequences.items():
    print(f"  {name:30s}  {seq[:40]}... ({len(seq)} bp)")

# %%
target = GeneTarget(GENE, target_celltype=TARGET_CELLTYPE, timepoints=[])
baseline = explore_target(target)
sequences["endogenous_baseline"] = baseline.sequence

print(f"\nAdded endogenous baseline: {baseline.sequence[:40]}... ({len(baseline.sequence)} bp)")

# %% [markdown]
# ## 2. Scan for JASPAR Motifs

# %%
scan_results = {}

for name, seq in sequences.items():
    print(f"Scanning {name}...")
    hits = jaspar_scan(seq, pval_threshold=0.0001, top_n=50)

    if "error" in hits:
        print(f"  ERROR: {hits['error']}")
        continue

    scan_results[name] = hits
    print(f"  Found {hits['n_motifs']} motif hits, {hits['unique_tfs']} unique TFs")

# %% [markdown]
# ## 3. Validate Against Known LPM Markers

# %%
expected = get_known_markers(TARGET_CELLTYPE)
print(f"Known {TARGET_CELLTYPE} markers ({expected['n_markers']}):")
print(f"  Genes:      {', '.join(expected['markers'])}")
print(f"  TF families: {', '.join(expected['tf_families'])}")
print()

# %%
validation_results = {}

for name, hits in scan_results.items():
    val = validate_motifs(
        motifs=hits["motifs"],
        target_celltype=TARGET_CELLTYPE,
        species="zebrafish",
        query_zfin=False,
    )
    validation_results[name] = val

    stats = val["validation_stats"]
    print(f"{name}:")
    print(f"  Validated: {stats['n_validated']}/{stats['n_total']} "
          f"({stats['validation_rate']:.0%})")
    print(f"  Missing expected: {val['missing_expected']}")
    print()

# %% [markdown]
# ## 4. Compare Motif Composition
#
# Key question: do optimized sequences enrich for the known upstream
# regulators (T-box/EomesA, Forkhead/FoxH1, Homeodomain/MixL1, SMAD)?

# %%
rows = []
for name in sequences:
    if name not in scan_results:
        continue
    hits = scan_results[name]
    val = validation_results[name]
    stats = val["validation_stats"]

    family_counts = defaultdict(int)
    for m in hits["motifs"]:
        family_counts[m.get("tf_family", "unknown")] += 1

    rows.append({
        "sequence": name,
        "n_motifs": hits["n_motifs"],
        "unique_tfs": hits["unique_tfs"],
        "n_validated": stats["n_validated"],
        "validation_rate": stats["validation_rate"],
        "T-box": family_counts.get("T-box", 0),
        "Forkhead": family_counts.get("Forkhead", 0) + family_counts.get("Fox", 0),
        "Homeodomain": family_counts.get("Homeodomain", 0),
        "GATA": family_counts.get("GATA", 0),
        "Zinc_finger": family_counts.get("Zinc finger", 0) + family_counts.get("C2H2", 0),
        "n_missing": len(val["missing_expected"]),
    })

df_motifs = pd.DataFrame(rows)
print(df_motifs.to_string(index=False))

# %%
# TF presence/absence heatmap
all_tfs = set()
tf_matrix = {}
for name in sequences:
    if name not in scan_results:
        continue
    tfs_present = set(m["tf_name"] for m in scan_results[name]["motifs"])
    all_tfs |= tfs_present
    tf_matrix[name] = tfs_present

all_tfs_sorted = sorted(all_tfs)
seq_names = list(tf_matrix.keys())
matrix = np.array([
    [1 if tf in tf_matrix[name] else 0 for tf in all_tfs_sorted]
    for name in seq_names
])

if matrix.size > 0:
    fig, ax = plt.subplots(figsize=(max(12, len(all_tfs_sorted) * 0.3), len(seq_names) * 0.6 + 2))
    im = ax.imshow(matrix, cmap="Blues", aspect="auto", interpolation="nearest")
    ax.set_xticks(range(len(all_tfs_sorted)))
    ax.set_xticklabels(all_tfs_sorted, rotation=90, fontsize=7)
    ax.set_yticks(range(len(seq_names)))
    ax.set_yticklabels(seq_names, fontsize=8)
    ax.set_title(f"{GENE}: TF motif presence across designs")
    plt.colorbar(im, ax=ax, shrink=0.5, label="Present")
    plt.tight_layout()
    plt.savefig("motif_heatmap.png", dpi=150, bbox_inches="tight")
    plt.show()
    print("Saved: motif_heatmap.png")

# %% [markdown]
# ## 5. Positional Analysis

# %%
best_name = [n for n in sequences if n != "endogenous_baseline"][0]
best_hits = scan_results.get(best_name, {})

if best_hits and "motifs" in best_hits:
    key_families = {"T-box", "Forkhead", "Fox", "Homeodomain", "GATA"}
    family_colors = {
        "T-box": "#d62728",
        "Forkhead": "#1f77b4",
        "Fox": "#1f77b4",
        "Homeodomain": "#2ca02c",
        "GATA": "#ff7f0e",
    }

    fig, axes = plt.subplots(2, 1, figsize=(12, 5), sharex=True)

    for ax_idx, (seq_name, ax) in enumerate(
        [(best_name, axes[0]), ("endogenous_baseline", axes[1])]
    ):
        hits = scan_results.get(seq_name, {})
        if not hits or "motifs" not in hits:
            ax.set_title(f"{seq_name}: no motif data")
            continue

        y_pos = 0
        for m in hits["motifs"]:
            family = m.get("tf_family", "other")
            color = family_colors.get(family, "#cccccc")
            alpha = 0.9 if family in key_families else 0.2

            start = m.get("start", 0)
            end = m.get("end", start + 8)
            ax.barh(y_pos, end - start, left=start, height=0.8,
                    color=color, alpha=alpha, edgecolor="none")

            if family in key_families:
                ax.text(start, y_pos, m["tf_name"], fontsize=6,
                        va="center", ha="right")
            y_pos += 1

        ax.set_title(seq_name)
        ax.set_ylabel("Motif hits")

    axes[1].set_xlabel("Position (bp)")
    fig.suptitle(f"{GENE}: motif positions (key families highlighted)", y=1.02)

    from matplotlib.patches import Patch
    fig.legend(
        handles=[Patch(color=c, label=f) for f, c in
                 [("T-box/EomesA", "#d62728"), ("Fox/FoxH1", "#1f77b4"),
                  ("Homeodomain/MixL1", "#2ca02c"), ("GATA", "#ff7f0e"),
                  ("Other", "#cccccc")]],
        loc="upper right", fontsize=8,
    )
    plt.tight_layout()
    plt.savefig("motif_positions.png", dpi=150, bbox_inches="tight")
    plt.show()
    print("Saved: motif_positions.png")

# %% [markdown]
# ## 6. Summary — Hypotheses About drl Regulatory Grammar
#
# ### Expected motifs (from literature)
#
# | TF | Family | Evidence | Found in optimized? |
# |----|--------|----------|---------------------|
# | EomesA | T-box | Augments +2.0drl (Prummel 2019) | (check above) |
# | FoxH1 | Forkhead | Interaction partner of EomesA | (check above) |
# | MixL1 | Homeodomain | LPM specification | (check above) |
# | Smad2/3 | SMAD | BMP/Nodal, binds enhancer | (check above) |
#
# ### Novel predictions
#
# Any motifs enriched in optimized sequences but NOT in the known marker list
# are **novel hypotheses** about drl regulatory grammar — testable via:
# - Motif mutagenesis in the optimized element
# - ChIP-qPCR for the predicted TF at the drl locus
# - Reporter assays with motif-deleted constructs
#
# ### Key comparisons
#
# 1. **Optimized vs endogenous**: more T-box/Forkhead in optimized?
# 2. **drl vs tbxta motifs**: shared T-box enrichment (both LPM and notochord
#    use T-box TFs), but different co-factors?
# 3. **GATA enrichment**: drl restricts to blood at 24 hpf — are GATA sites
#    present even in LPM-optimized sequences? (lineage priming signal)
