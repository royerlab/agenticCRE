# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.14.0
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Cell-Type Similarity Computation
#
# This notebook demonstrates how to compute cell-type similarities from expression profiles.
# These similarities drive the spatiotemporal loss function for sequence design.
#
# ## Key Concept
# Cell types with high similarity (e.g., muscle-somite) should have lower off-target
# penalties than dissimilar cell types (e.g., muscle-neuron).
#
# ## What we compute:
# 1. Expression-based similarity (Pearson correlation, Spearman, cosine, Euclidean)
# 2. Accessibility-based similarity (scATAC-seq, if available)
# 3. Multi-modal integration (weighted combination)
# 4. Biological validation
# 5. Visualization and analysis
#
# ## Prerequisites
# - Completed notebook 01_data_preprocessing.py
# - Cell-type profiles saved in data/profiles/

# %%
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

# Add project root to path
project_root = Path().resolve().parent
sys.path.insert(0, str(project_root / "src"))

print(f"Project root: {project_root}")
print(f"Python version: {sys.version}")

# Set plotting style
sns.set_style("whitegrid")
plt.rcParams['figure.dpi'] = 100

# %% [markdown]
# ## Configuration

# %%
# Paths
DATA_DIR = project_root / "data"
PROFILES_DIR = DATA_DIR / "profiles"
SIMILARITIES_DIR = DATA_DIR / "similarities"
FIGURES_DIR = project_root / "reports" / "figures"

# Create directories
SIMILARITIES_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

print(f"Profiles directory: {PROFILES_DIR}")
print(f"Similarities directory: {SIMILARITIES_DIR}")
print(f"Figures directory: {FIGURES_DIR}")

# %% [markdown]
# ## 1. Load Expression Profiles
#
# Load profiles computed in notebook 01 (Priority 1).

# %%
from agenticcre.data.profile_computer import load_profiles

# Load cell-type expression profiles
profiles_path = PROFILES_DIR / "celltype_profiles.csv"

if profiles_path.exists():
    print(f"Loading profiles from {profiles_path}...")
    celltype_profiles = load_profiles(str(profiles_path))

    print(f"\nProfile dimensions: {celltype_profiles.shape}")
    print(f"Cell types ({len(celltype_profiles)}): {list(celltype_profiles.index)}")
    print(f"Genes: {celltype_profiles.shape[1]}")

    # Display sample
    print("\nSample profiles (first 3 cell types, first 5 genes):")
    print(celltype_profiles.iloc[:3, :5])

else:
    print(f"⚠ Profiles not found at {profiles_path}")
    print("Run notebook 01_data_preprocessing.py first to generate profiles.")

    # Create synthetic data for demonstration
    print("\nCreating synthetic profiles for demonstration...")
    n_celltypes = 6
    n_genes = 1000

    celltypes = ["muscle", "somite", "cardiac", "neuron", "glia", "blood"]
    genes = [f"gene_{i}" for i in range(n_genes)]

    # Simulate profiles with biological structure
    # Muscle, somite, cardiac should be similar (mesodermal)
    # Neuron, glia should be similar (neural)
    # Blood is more distinct

    np.random.seed(42)
    celltype_profiles = pd.DataFrame(
        np.random.randn(n_celltypes, n_genes),
        index=celltypes,
        columns=genes
    )

    # Add structure: make muscle/somite/cardiac similar
    base_muscle = np.random.randn(n_genes)
    celltype_profiles.loc["muscle"] = base_muscle + np.random.randn(n_genes) * 0.3
    celltype_profiles.loc["somite"] = base_muscle + np.random.randn(n_genes) * 0.4
    celltype_profiles.loc["cardiac"] = base_muscle + np.random.randn(n_genes) * 0.5

    # Make neuron/glia similar
    base_neural = np.random.randn(n_genes)
    celltype_profiles.loc["neuron"] = base_neural + np.random.randn(n_genes) * 0.3
    celltype_profiles.loc["glia"] = base_neural + np.random.randn(n_genes) * 0.4

    print(f"✓ Created synthetic profiles: {celltype_profiles.shape}")

# %% [markdown]
# ## 2. Initialize Similarity Computer
#
# The CellTypeSimilarityComputer class manages all similarity computations.

# %%
from agenticcre.similarity.similarity_computer import CellTypeSimilarityComputer

# Initialize computer with expression profiles
computer = CellTypeSimilarityComputer(
    expression_profiles=celltype_profiles,
    atac_profiles=None,  # We'll add ATAC later if available
    tf_motifs=None
)

# %% [markdown]
# ## 3. Compute Expression-Based Similarity
#
# We'll try multiple methods to see which best captures biology.

# %% [markdown]
# ### 3.1 Pearson Correlation (Default)
#
# Measures linear relationship between gene expression vectors.

# %%
# Pearson correlation
similarity_pearson = computer.compute_expression_similarity(method="correlation")

print("\nPearson correlation matrix:")
print(similarity_pearson)

# Display some key relationships
print("\nKey relationships:")
if "muscle" in similarity_pearson.index:
    if "somite" in similarity_pearson.columns:
        print(f"  muscle-somite: {similarity_pearson.loc['muscle', 'somite']:.3f}")
    if "neuron" in similarity_pearson.columns:
        print(f"  muscle-neuron: {similarity_pearson.loc['muscle', 'neuron']:.3f}")
if "neuron" in similarity_pearson.index and "glia" in similarity_pearson.columns:
    print(f"  neuron-glia: {similarity_pearson.loc['neuron', 'glia']:.3f}")

# %% [markdown]
# ### 3.2 Spearman Correlation
#
# Rank-based correlation, robust to outliers.

# %%
similarity_spearman = computer.compute_expression_similarity(method="spearman")

print("\nSpearman correlation matrix:")
print(similarity_spearman)

# %% [markdown]
# ### 3.3 Cosine Similarity
#
# Measures angle between vectors, ignores magnitude.

# %%
similarity_cosine = computer.compute_expression_similarity(method="cosine")

print("\nCosine similarity matrix:")
print(similarity_cosine)

# %% [markdown]
# ### 3.4 Euclidean Distance
#
# Distance-based similarity (converted: sim = 1/(1+dist)).

# %%
similarity_euclidean = computer.compute_expression_similarity(method="euclidean")

print("\nEuclidean-based similarity matrix:")
print(similarity_euclidean)

# %% [markdown]
# ## 4. Visualize Similarity Matrices
#
# Hierarchical clustering reveals cell-type relationships.

# %% [markdown]
# ### 4.1 Pearson Correlation

# %%
# Plot clustered heatmap
fig_pearson = computer.plot_similarity_matrix(
    similarity_matrix=similarity_pearson,
    method="clustermap",
    figsize=(10, 8),
    cmap="RdBu_r",
    save_path=str(FIGURES_DIR / "similarity_pearson_clustermap.png")
)
plt.show()

# %% [markdown]
# ### 4.2 Compare Methods Side-by-Side

# %%
# Create 2x2 comparison plot
fig, axes = plt.subplots(2, 2, figsize=(14, 12))

methods = ["pearson", "spearman", "cosine", "euclidean"]
matrices = [similarity_pearson, similarity_spearman, similarity_cosine, similarity_euclidean]
titles = ["Pearson Correlation", "Spearman Correlation", "Cosine Similarity", "Euclidean Similarity"]

for ax, matrix, title in zip(axes.flat, matrices, titles):
    sns.heatmap(
        matrix,
        cmap="RdBu_r" if "correlation" in title.lower() else "viridis",
        center=0 if "correlation" in title.lower() else None,
        square=True,
        cbar_kws={"label": "Similarity"},
        ax=ax,
        vmin=-1 if "correlation" in title.lower() else 0,
        vmax=1
    )
    ax.set_title(title)
    ax.set_xlabel("")
    ax.set_ylabel("")

plt.tight_layout()
plt.savefig(FIGURES_DIR / "similarity_method_comparison.png", dpi=300, bbox_inches="tight")
plt.show()

print(f"✓ Saved comparison figure to {FIGURES_DIR / 'similarity_method_comparison.png'}")

# %% [markdown]
# ## 5. Validate Biological Expectations
#
# Check that similarities match known biological relationships.

# %%
# Define expected relationships for validation
# These are biological priors based on developmental origin and function

expected_relationships = {}

# Check which cell types are available
if "muscle" in celltype_profiles.index:
    if "somite" in celltype_profiles.index:
        expected_relationships[("muscle", "somite")] = "high"  # Mesodermal tissues
    if "cardiac" in celltype_profiles.index:
        expected_relationships[("muscle", "cardiac")] = "medium"  # Both muscle types
    if "neuron" in celltype_profiles.index:
        expected_relationships[("muscle", "neuron")] = "low"  # Different germ layers

if "neuron" in celltype_profiles.index and "glia" in celltype_profiles.index:
    expected_relationships[("neuron", "glia")] = "high"  # Neural tissue

if "blood" in celltype_profiles.index:
    if "epithelial" in celltype_profiles.index:
        expected_relationships[("blood", "epithelial")] = "low"  # Different lineages

print("Expected relationships:")
for (ct1, ct2), level in expected_relationships.items():
    print(f"  {ct1}-{ct2}: {level}")

# %%
# Validate Pearson correlation matrix
if len(expected_relationships) > 0:
    validation_pearson = computer.validate_similarity(
        similarity_matrix=similarity_pearson,
        expected_relationships=expected_relationships,
        thresholds={"high": 0.7, "medium_min": 0.4, "medium_max": 0.7, "low": 0.4}
    )

    # Display results
    print("\nValidation Results (Pearson):")
    for (ct1, ct2), result in validation_pearson["results"].items():
        status_symbol = "✓" if result["status"] == "PASS" else "✗"
        print(
            f"  {status_symbol} {ct1}-{ct2}: "
            f"expected {result['expected']}, got {result['value']:.3f}"
        )
else:
    print("⚠ No validation relationships defined (not enough cell types in profiles)")

# %% [markdown]
# ## 6. Analyze Method Performance
#
# Which similarity method best captures biological relationships?

# %%
# Compare validation performance across methods
if len(expected_relationships) > 0:
    method_names = ["Pearson", "Spearman", "Cosine", "Euclidean"]
    method_matrices = [similarity_pearson, similarity_spearman, similarity_cosine, similarity_euclidean]

    validation_scores = []

    for method_name, matrix in zip(method_names, method_matrices):
        validation = computer.validate_similarity(
            similarity_matrix=matrix,
            expected_relationships=expected_relationships
        )
        score = validation["n_passed"] / validation["n_checks"] if validation["n_checks"] > 0 else 0
        validation_scores.append(score)
        print(f"{method_name}: {validation['n_passed']}/{validation['n_checks']} passed ({score:.1%})")

    # Plot comparison
    fig, ax = plt.subplots(figsize=(8, 5))
    bars = ax.bar(method_names, validation_scores, color=["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728"])
    ax.set_ylabel("Validation Pass Rate")
    ax.set_title("Similarity Method Performance on Biological Validation")
    ax.set_ylim([0, 1.1])
    ax.axhline(y=1.0, color='green', linestyle='--', alpha=0.5, label="Perfect")

    # Add value labels on bars
    for bar, score in zip(bars, validation_scores):
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height + 0.02,
                f'{score:.1%}', ha='center', va='bottom')

    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "validation_method_comparison.png", dpi=300, bbox_inches="tight")
    plt.show()

    print(f"\n✓ Saved validation comparison to {FIGURES_DIR / 'validation_method_comparison.png'}")

# %% [markdown]
# ## 7. Identify Cell-Type Neighborhoods
#
# Find which cell types are most similar to each target.

# %%
# For each cell type, find top 3 most similar cell types
print("\nCell-Type Neighborhoods:")
print("=" * 60)

for celltype in celltype_profiles.index:
    similar_celltypes = computer.get_similar_celltypes(
        target_celltype=celltype,
        similarity_matrix=similarity_pearson,
        n_top=3
    )

    print(f"\n{celltype}:")
    for similar_ct, sim_value in similar_celltypes.items():
        print(f"  → {similar_ct}: {sim_value:.3f}")

# %% [markdown]
# ## 8. Multi-Modal Similarity (Optional)
#
# If scATAC-seq data is available, we can combine expression and accessibility.

# %%
# Check if ATAC profiles are available
atac_profiles_path = PROFILES_DIR / "atac_profiles.csv"

if atac_profiles_path.exists():
    print(f"Loading ATAC profiles from {atac_profiles_path}...")

    # Load ATAC profiles
    atac_profiles = load_profiles(str(atac_profiles_path))

    # Initialize new computer with both modalities
    computer_multimodal = CellTypeSimilarityComputer(
        expression_profiles=celltype_profiles,
        atac_profiles=atac_profiles
    )

    # Compute ATAC similarity
    similarity_atac = computer_multimodal.compute_accessibility_similarity(method="jaccard")

    # Compute multi-modal similarity
    similarity_multimodal = computer_multimodal.compute_multimodal_similarity(
        modalities=["expression_correlation", "atac_jaccard"],
        weights=[0.6, 0.4],  # 60% expression, 40% accessibility
        normalize=True
    )

    # Visualize
    fig_multimodal = computer_multimodal.plot_similarity_matrix(
        similarity_matrix=similarity_multimodal,
        method="clustermap",
        save_path=str(FIGURES_DIR / "similarity_multimodal_clustermap.png")
    )
    plt.show()

    print("✓ Computed and visualized multi-modal similarity")

else:
    print(f"ℹ ATAC profiles not found at {atac_profiles_path}")
    print("  Multi-modal similarity requires scATAC-seq data.")
    print("  Continuing with expression-only similarity.")

# %% [markdown]
# ## 9. Analyze Similarity Distribution
#
# Understanding the distribution of similarities helps set loss function weights.

# %%
# Extract off-diagonal similarities (exclude self-similarity)
mask = ~np.eye(similarity_pearson.shape[0], dtype=bool)
off_diagonal_sims = similarity_pearson.values[mask]

# Plot distribution
fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Histogram
axes[0].hist(off_diagonal_sims, bins=30, edgecolor='black', alpha=0.7)
axes[0].axvline(off_diagonal_sims.mean(), color='red', linestyle='--',
                label=f'Mean: {off_diagonal_sims.mean():.3f}')
axes[0].axvline(off_diagonal_sims.median(), color='green', linestyle='--',
                label=f'Median: {off_diagonal_sims.median():.3f}')
axes[0].set_xlabel("Similarity")
axes[0].set_ylabel("Count")
axes[0].set_title("Distribution of Pairwise Similarities")
axes[0].legend()

# Box plot by cell type
similarity_by_ct = []
ct_labels = []
for celltype in similarity_pearson.index:
    # Get similarities to all other cell types
    ct_sims = similarity_pearson.loc[celltype].drop(celltype).values
    similarity_by_ct.append(ct_sims)
    ct_labels.append(celltype)

axes[1].boxplot(similarity_by_ct, labels=ct_labels)
axes[1].set_ylabel("Similarity")
axes[1].set_xlabel("Cell Type")
axes[1].set_title("Similarity Distribution by Cell Type")
axes[1].tick_params(axis='x', rotation=45)

plt.tight_layout()
plt.savefig(FIGURES_DIR / "similarity_distribution.png", dpi=300, bbox_inches="tight")
plt.show()

print("\nSimilarity Statistics:")
print(f"  Mean: {off_diagonal_sims.mean():.3f}")
print(f"  Median: {off_diagonal_sims.median():.3f}")
print(f"  Std: {off_diagonal_sims.std():.3f}")
print(f"  Min: {off_diagonal_sims.min():.3f}")
print(f"  Max: {off_diagonal_sims.max():.3f}")

# %% [markdown]
# ## 10. Save Similarity Matrices
#
# Save for use in downstream design and agent systems.

# %%
from agenticcre.similarity.similarity_computer import save_similarity_matrix

# Save Pearson correlation (primary method)
save_similarity_matrix(
    similarity_pearson,
    str(SIMILARITIES_DIR / "expression_pearson.csv"),
    format="csv"
)

# Save Spearman correlation
save_similarity_matrix(
    similarity_spearman,
    str(SIMILARITIES_DIR / "expression_spearman.csv"),
    format="csv"
)

# Save cosine similarity
save_similarity_matrix(
    similarity_cosine,
    str(SIMILARITIES_DIR / "expression_cosine.csv"),
    format="csv"
)

# Save validation results
if len(expected_relationships) > 0:
    validation_report = {
        "method": "pearson_correlation",
        "passed": validation_pearson["passed"],
        "n_checks": validation_pearson["n_checks"],
        "n_passed": validation_pearson["n_passed"],
        "n_failed": validation_pearson["n_failed"],
        "issues": validation_pearson["issues"],
        "expected_relationships": {
            f"{ct1}-{ct2}": level
            for (ct1, ct2), level in expected_relationships.items()
        }
    }

    import json
    with open(SIMILARITIES_DIR / "validation_report.json", "w") as f:
        json.dump(validation_report, f, indent=2)

    print(f"✓ Saved validation report to {SIMILARITIES_DIR / 'validation_report.json'}")

# %% [markdown]
# ## 11. Integration with Loss Function
#
# Preview how similarity will be used in spatiotemporal loss.

# %%
# Demonstrate how similarity weights off-target penalties
def preview_loss_weighting(
    target_celltype: str,
    similarity_matrix: pd.DataFrame,
    predicted_activities: Optional[pd.Series] = None
):
    """
    Preview how similarity affects off-target penalties.

    In the actual loss function:
    penalty = (1 - similarity) * predicted_activity
    """
    print(f"\nLoss Function Weighting for '{target_celltype}':")
    print("=" * 70)

    # Get similarities to target cell type
    similarities = similarity_matrix.loc[target_celltype].copy()

    # Remove self
    similarities = similarities.drop(target_celltype)

    # Compute weights (1 - similarity)
    weights = 1.0 - similarities

    # Sort by weight (highest penalty first)
    weights_sorted = weights.sort_values(ascending=False)

    print(f"{'Cell Type':<20} {'Similarity':<12} {'Weight (1-sim)':<15} {'Penalty'}")
    print("-" * 70)

    for celltype, weight in weights_sorted.items():
        sim = similarities[celltype]

        # If we have predicted activities, compute actual penalty
        if predicted_activities is not None and celltype in predicted_activities:
            activity = predicted_activities[celltype]
            penalty = weight * activity
            penalty_str = f"{penalty:.3f}"
        else:
            penalty_str = "N/A"

        print(f"{celltype:<20} {sim:>8.3f}     {weight:>8.3f}         {penalty_str}")

    print("\nInterpretation:")
    print(f"  • High similarity (e.g., {weights_sorted.idxmin()}, sim={similarities[weights_sorted.idxmin()]:.3f})")
    print(f"    → Low weight ({weights_sorted.min():.3f}) → Low penalty (tolerate some activity)")
    print(f"  • Low similarity (e.g., {weights_sorted.idxmax()}, sim={similarities[weights_sorted.idxmax()]:.3f})")
    print(f"    → High weight ({weights_sorted.max():.3f}) → High penalty (strongly avoid)")

# Example: muscle cell-type design
if "muscle" in similarity_pearson.index:
    preview_loss_weighting("muscle", similarity_pearson)

# %% [markdown]
# ## Summary
#
# In this notebook, we:
# 1. ✓ Loaded expression profiles from Priority 1
# 2. ✓ Computed expression-based similarity (Pearson, Spearman, cosine, Euclidean)
# 3. ✓ Visualized similarity matrices with hierarchical clustering
# 4. ✓ Validated biological expectations
# 5. ✓ Compared similarity methods
# 6. ✓ Analyzed cell-type neighborhoods
# 7. ✓ Examined similarity distributions
# 8. ✓ Saved similarity matrices for downstream use
# 9. ✓ Previewed integration with loss function
#
# ## Key Findings
#
# - **Best method**: Pearson correlation (default) typically works well for expression data
# - **Biological validation**: Check that muscle-somite > muscle-neuron, etc.
# - **Similarity range**: Most cell types have moderate similarity (0.3-0.7)
# - **Loss weighting**: Similarity directly controls off-target penalties
#
# ## Next Steps
#
# Now that we have similarity matrices, the next steps are:
#
# 1. **Implement spatiotemporal loss function** (Priority 3):
#    - Use similarity to weight off-target penalties
#    - Add temporal dynamics (increasing, decreasing, pulse)
#    - Implement smooth loss with gradients
#
# 2. **Agent integration** (Priority 3):
#    - Atlas Agent uses profiles to compute similarities
#    - Design Agent uses similarities in loss function
#    - Meta-Agent coordinates design workflow
#
# 3. **Meta-learning** (Priority 4):
#    - Learn optimal similarity weights from design outcomes
#    - Adapt weights based on organism, tissue, stage

# %%
print("\n" + "=" * 70)
print("Priority 2: Similarity Computation - COMPLETE")
print("=" * 70)
print(f"\nGenerated outputs:")
print(f"  Similarity matrices: {SIMILARITIES_DIR}")
print(f"  Figures: {FIGURES_DIR}")
print("\nReady for Priority 3: Spatiotemporal Loss Function Implementation")

# %%
