# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#   kernelspec:
#     display_name: gReLu
#     language: python
#     name: grelu
# ---

# %% [markdown]
# # Peak Specificity EDA
#
# Exploratory analysis of ATAC-seq peak specificity scores computed by
# `01_compute_peak_specificity.py`. Inspect top peaks per tissue type,
# associated genes, cluster enrichments, and cross-tissue patterns.

# %% Imports and paths
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import yaml
from pathlib import Path

# --- Key paths ---
REPO_ROOT = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ATAC-peak-seeds")
ZEBRAHUB_ROOT = Path("/hpc/projects/data.science/yangjoon.kim/zebrahub_multiome")

# Raw zebrahub data
PEAKS_CSV = ZEBRAHUB_ROOT / "data/annotated_data/objects_v2/all_peaks_annotated.csv"
LEIDEN_CLUSTERS_CSV = ZEBRAHUB_ROOT / "data/annotated_data/objects_v2/all_peaks_leiden_clusters.csv"
PSEUDOBULK_CSV = ZEBRAHUB_ROOT / "data/annotated_data/objects_v2/leiden_by_pseudobulk.csv"
MOTIF_ENRICHMENT_CSV = ZEBRAHUB_ROOT / "data/annotated_data/objects_v2/leiden_by_motifs_maelstrom.csv"
MOTIF_FACTORS_CSV = ZEBRAHUB_ROOT / "data/annotated_data/objects_v2/info_cisBP_v2_danio_rerio_motif_factors_consensus.csv"

# Computed results
RESULTS_DIR = REPO_ROOT / "results" / "peak-seeds"
CONFIG_PATH = REPO_ROOT / "configs" / "celltype_mapping_atac_to_decima.yaml"

# Tissue types
with open(CONFIG_PATH) as f:
    config = yaml.safe_load(f)
TISSUES = config["tissue_types"]

print(f"Tissues: {list(TISSUES.keys())}")

# %% [markdown]
# ## 1. Load raw peak annotations (640K peaks)

# %% Load full peak annotations
df_peaks = pd.read_csv(PEAKS_CSV, index_col=0)
print(f"Shape: {df_peaks.shape}")
print(f"\nColumns ({len(df_peaks.columns)}):")
print(df_peaks.columns.tolist())

# %% Quick overview
df_peaks.head(3)

# %% Peak type distribution
print(df_peaks["peak_type"].value_counts())
print(f"\n% distribution:")
print((df_peaks["peak_type"].value_counts(normalize=True) * 100).round(1))

# %% [markdown]
# ## 2. Load computed specificity scores (per tissue)
#
# Each tissue has a `peak_specificity_scores.csv` (640K rows) and `top50_peaks.csv`.

# %% Load all scored results
scored = {}
top50 = {}
for tissue_name in TISSUES:
    tissue_dir = RESULTS_DIR / tissue_name
    scored_path = tissue_dir / "peak_specificity_scores.csv"
    top50_path = tissue_dir / "top50_peaks.csv"

    if scored_path.exists():
        scored[tissue_name] = pd.read_csv(scored_path)
        print(f"{tissue_name}: {len(scored[tissue_name]):,} scored peaks")
    if top50_path.exists():
        top50[tissue_name] = pd.read_csv(top50_path)
        print(f"  Top 50: log_gap range [{top50[tissue_name]['log_gap_score'].min():.2f}, {top50[tissue_name]['log_gap_score'].max():.2f}]")

# %% [markdown]
# ## 3. Top peaks per tissue — inspect genes and locations

# %% Inspect top 10 peaks per tissue
for tissue_name, label_info in TISSUES.items():
    label = label_info["tissue_label"]
    if tissue_name not in top50:
        continue
    df = top50[tissue_name].head(10)
    print(f"\n{'='*70}")
    print(f"Top 10 peaks: {label} ({tissue_name})")
    print(f"{'='*70}")
    print(df[["peak_id", "chrom", "start", "end", "peak_type",
              "log_gap_score", "nearest_gene", "distance_to_tss", "leiden_coarse"]].to_string(index=False))

# %% [markdown]
# ## 4. Gene linkage analysis
#
# The raw peak CSV has `linked_gene`, `link_score`, `link_zscore`, `is_linked`
# columns from peak-to-gene linkage analysis. Let's see which genes are linked
# to our top peaks.

# %% Merge top peaks with gene linkage info from raw data
gene_cols = ["linked_gene", "link_score", "link_zscore", "link_pvalue", "is_linked",
             "nearest_gene", "distance_to_tss", "gene_body_overlaps"]

# Build lookup from raw peaks (index = peak_id like "1-32-526")
gene_info = df_peaks[gene_cols].copy()
gene_info.index.name = "peak_id"

for tissue_name in TISSUES:
    if tissue_name not in top50:
        continue
    label = TISSUES[tissue_name]["tissue_label"]
    df = top50[tissue_name].copy()

    # Merge gene linkage
    merged = df.merge(gene_info, left_on="peak_id", right_index=True,
                      how="left", suffixes=("", "_raw"))

    n_linked = merged["is_linked"].sum() if "is_linked" in merged.columns else 0
    print(f"\n{label}: {n_linked}/{len(merged)} peaks with gene linkage")

    # Show linked genes
    linked = merged[merged.get("is_linked", False) == True]
    if len(linked) > 0:
        print(linked[["peak_id", "log_gap_score", "linked_gene", "link_score",
                       "nearest_gene", "distance_to_tss"]].to_string(index=False))
    else:
        # Fall back to nearest gene
        print("  No linked genes; showing nearest genes:")
        print(merged[["peak_id", "log_gap_score", "nearest_gene",
                       "distance_to_tss"]].head(10).to_string(index=False))

# %% [markdown]
# ## 5. Log-gap score distributions

# %% Distribution of log-gap scores (all peaks, per tissue)
fig, axes = plt.subplots(1, len(scored), figsize=(4 * len(scored), 4), sharey=True)
if len(scored) == 1:
    axes = [axes]

for ax, (tissue_name, df) in zip(axes, scored.items()):
    label = TISSUES[tissue_name]["tissue_label"]
    scores = df["log_gap_score"].dropna()

    ax.hist(scores, bins=100, color="steelblue", alpha=0.7, edgecolor="none")
    ax.axvline(scores.quantile(0.99), color="red", linestyle="--", label="99th pctl")
    ax.axvline(0, color="gray", linestyle=":", alpha=0.5)
    ax.set_xlabel("Log-gap score")
    ax.set_title(label)
    ax.legend(fontsize=8)

axes[0].set_ylabel("Count")
fig.suptitle("ATAC Accessibility Log-gap Score Distributions (640K peaks)", y=1.02)
fig.tight_layout()
plt.show()

# %% Top 1% threshold per tissue
print("99th percentile log-gap scores (threshold for 'specific' peaks):")
for tissue_name, df in scored.items():
    label = TISSUES[tissue_name]["tissue_label"]
    q99 = df["log_gap_score"].quantile(0.99)
    q95 = df["log_gap_score"].quantile(0.95)
    n_above_1 = (df["log_gap_score"] > 1.0).sum()
    print(f"  {label:20s} 95th={q95:.2f}  99th={q99:.2f}  n(>1.0)={n_above_1:,}")

# %% [markdown]
# ## 6. Leiden cluster enrichment of top peaks
#
# Are top peaks concentrated in specific Leiden clusters?

# %% Cluster distribution of top peaks vs all peaks
fig, axes = plt.subplots(1, len(top50), figsize=(4 * len(top50), 4), sharey=False)
if len(top50) == 1:
    axes = [axes]

for ax, (tissue_name, df_top) in zip(axes, top50.items()):
    label = TISSUES[tissue_name]["tissue_label"]

    # Background: all non-promoter/exonic peaks
    if tissue_name in scored:
        bg = scored[tissue_name]
        bg = bg[~bg["peak_type"].isin(["promoter", "exonic"])]
        bg_counts = bg["leiden_coarse"].value_counts(normalize=True).sort_index()
    else:
        bg_counts = pd.Series(dtype=float)

    top_counts = df_top["leiden_coarse"].value_counts(normalize=True).sort_index()

    # Plot
    all_clusters = sorted(set(bg_counts.index) | set(top_counts.index))
    x = np.arange(len(all_clusters))
    width = 0.4
    ax.bar(x - width/2, [bg_counts.get(c, 0) for c in all_clusters],
           width, label="All peaks", color="gray", alpha=0.5)
    ax.bar(x + width/2, [top_counts.get(c, 0) for c in all_clusters],
           width, label="Top 50", color="steelblue", alpha=0.8)
    ax.set_xlabel("Leiden cluster")
    ax.set_title(label)
    ax.legend(fontsize=7)

fig.suptitle("Leiden Cluster Enrichment: Top 50 vs Background", y=1.02)
fig.tight_layout()
plt.show()

# %% [markdown]
# ## 7. Pseudobulk: celltype × timepoint accessibility for top clusters
#
# Which celltype-timepoint combinations drive each enriched cluster?

# %% Load pseudobulk matrix
df_pseudobulk = pd.read_csv(PSEUDOBULK_CSV, index_col=0)
print(f"Pseudobulk shape: {df_pseudobulk.shape}")
print(f"Index (clusters): {df_pseudobulk.index.tolist()[:5]}...")
print(f"Columns sample: {df_pseudobulk.columns.tolist()[:6]}...")

# %% For each tissue, show top cluster's pseudobulk profile
for tissue_name, df_top in top50.items():
    label = TISSUES[tissue_name]["tissue_label"]
    atac_ct = TISSUES[tissue_name]["atac_celltype"]
    tp = TISSUES[tissue_name]["atac_timepoint"]

    # Most common cluster in top peaks
    top_cluster = df_top["leiden_coarse"].mode()
    if len(top_cluster) == 0:
        continue
    top_cluster = top_cluster.iloc[0]

    if top_cluster not in df_pseudobulk.index:
        print(f"\n{label}: cluster {top_cluster} not in pseudobulk matrix")
        continue

    # Get pseudobulk profile for this cluster
    profile = df_pseudobulk.loc[top_cluster].sort_values(ascending=False)

    print(f"\n{label}: dominant cluster = {top_cluster}")
    print(f"  Top 10 celltype_timepoint combinations:")
    print(profile.head(10).to_string())
    print(f"  Target ({atac_ct}_{tp}): {profile.get(f'{atac_ct}_{tp}', 'N/A')}")

# %% [markdown]
# ## 8. Motif enrichment of top clusters
#
# What TF motifs are enriched in the Leiden clusters containing our top peaks?

# %% Load motif enrichment (maelstrom z-scores)
df_motifs = pd.read_csv(MOTIF_ENRICHMENT_CSV, index_col=0)
print(f"Motif enrichment shape: {df_motifs.shape}")

# Load motif-to-TF mapping
df_motif_factors = pd.read_csv(MOTIF_FACTORS_CSV)
print(f"Motif factors: {len(df_motif_factors)} entries")
df_motif_factors.head()

# %% Top motifs per tissue's dominant cluster
for tissue_name, df_top in top50.items():
    label = TISSUES[tissue_name]["tissue_label"]

    top_cluster = df_top["leiden_coarse"].mode()
    if len(top_cluster) == 0:
        continue
    top_cluster = top_cluster.iloc[0]

    if top_cluster not in df_motifs.index:
        print(f"\n{label}: cluster {top_cluster} not in motif matrix")
        continue

    # Get motif z-scores for this cluster
    motif_scores = df_motifs.loc[top_cluster].sort_values(ascending=False)

    print(f"\n{label} (cluster {top_cluster}): top 10 enriched motifs")
    for motif_id, zscore in motif_scores.head(10).items():
        # Look up TF name
        tf_match = df_motif_factors[df_motif_factors["motif"] == motif_id]
        if len(tf_match) > 0:
            tf_names = tf_match.iloc[0].get("direct", tf_match.iloc[0].get("consensus", "?"))
        else:
            tf_names = "?"
        print(f"  {motif_id:30s} z={zscore:6.2f}  TF={tf_names}")

# %% [markdown]
# ## 9. Cross-tissue overlap
#
# Do any peaks appear in multiple tissue top-50 lists?

# %% Check overlap between tissue top peaks
from itertools import combinations

all_peak_sets = {}
for tissue_name, df_top in top50.items():
    label = TISSUES[tissue_name]["tissue_label"]
    all_peak_sets[label] = set(df_top["peak_id"].tolist())

print("Pairwise overlap between top-50 peak sets:")
for (t1, s1), (t2, s2) in combinations(all_peak_sets.items(), 2):
    overlap = s1 & s2
    print(f"  {t1} vs {t2}: {len(overlap)} shared peaks")

# %% [markdown]
# ## 10. Score vs distance-to-TSS
#
# Are the most specific peaks near or far from gene TSSs?

# %% Scatter: log-gap vs distance to TSS (per tissue)
fig, axes = plt.subplots(1, len(scored), figsize=(4 * len(scored), 4))
if len(scored) == 1:
    axes = [axes]

for ax, (tissue_name, df) in zip(axes, scored.items()):
    label = TISSUES[tissue_name]["tissue_label"]
    # Filter to top 1% by score for visibility
    threshold = df["log_gap_score"].quantile(0.99)
    top_pct = df[df["log_gap_score"] >= threshold].copy()
    top_pct["abs_dist"] = top_pct["distance_to_tss"].abs()

    ax.scatter(top_pct["abs_dist"] / 1000, top_pct["log_gap_score"],
               s=5, alpha=0.5, color="steelblue")
    ax.set_xlabel("Distance to TSS (kb)")
    ax.set_ylabel("Log-gap score")
    ax.set_title(f"{label} (top 1%)")

fig.suptitle("Peak Specificity vs Distance to Nearest TSS", y=1.02)
fig.tight_layout()
plt.show()

# %% [markdown]
# ## 11. Summary table for all tissues

# %% Summary
summary_rows = []
for tissue_name in TISSUES:
    label = TISSUES[tissue_name]["tissue_label"]
    if tissue_name not in top50:
        continue
    df_top = top50[tissue_name]

    # Gene linkage from raw peaks
    merged = df_top.merge(gene_info, left_on="peak_id", right_index=True,
                          how="left", suffixes=("", "_raw"))
    n_linked = merged["is_linked"].sum() if "is_linked" in merged.columns else 0

    summary_rows.append({
        "Tissue": label,
        "Top log-gap": f"{df_top['log_gap_score'].max():.2f}",
        "Median log-gap": f"{df_top['log_gap_score'].median():.2f}",
        "Min log-gap": f"{df_top['log_gap_score'].min():.2f}",
        "Dominant cluster": df_top["leiden_coarse"].mode().iloc[0] if len(df_top) > 0 else "?",
        "Linked genes": n_linked,
        "Top gene": df_top.iloc[0]["nearest_gene"],
    })

pd.DataFrame(summary_rows)
