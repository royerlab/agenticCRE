# Semantic Celltype Clustering and Re-analysis Plan
## Exploring Celltype Organization Before Gene Clustering

**Status:** Planning phase
**Date:** December 16, 2025

---

## User Request

**Goals:**
1. Keep previous analyses intact (cluster-celltypes, cluster-tracks)

3. Use semantic clusters for a new gene expression clustering (Option A)
4. All as separate exploration alongside existing results

---

## Context from Previous Work

**Completed:**
- ✅ cluster-celltypes: 119 celltypes (tissue-aggregated) → 7 gene clusters
- ✅ cluster-tracks: 304 full tasks (temporal) → 5 gene clusters
- ✅ Semantic analysis: Identified 154 unique celltype names with redundancy
- ✅ Found 99% within-celltype temporal correlation

**Key Findings:**
- 154 celltype names contain semantic duplicates (e.g., "neural keel", "neural plate", "neural tube")
- Median celltype has only 1 timepoint (sparse temporal coverage)
- TF-IDF clustering identified 30 automatic semantic groups
- Manual curation: 7 major tissue systems (Neural, Muscle/Mesoderm, Sensory, etc.)

**Files Available:**
- `results/all_promoters_analysis/celltype_semantic_groups.json` - existing semantic grouping
- `results/all_promoters_analysis/celltype_inventory.txt` - 154 celltypes with coverage
- `data/task_to_celltype_mapping.json` - task metadata

---

## New Analysis Plan

### Phase 1: Visualize Celltype Clustering

**Goal:** Show the user how 154 celltypes cluster semantically

**Approach:**

1. **Compute Celltype Similarity Matrix**
   - Method: TF-IDF on celltype names + cosine similarity
   - Alternative: Use gene expression to compute celltype-celltype correlation
   - Result: 154 × 154 similarity matrix

2. **Hierarchical Clustering of Celltypes**
   - Method: Hierarchical clustering on similarity matrix
   - Linkage: Average linkage (for semantic) or Ward (for expression-based)
   - Cut tree at multiple heights (k=7, 15, 30) to show hierarchy

3. **Visualizations to Create**
   - **Dendrogram:** Show hierarchical relationships between celltypes
   - **Clustered heatmap:** Similarity matrix with celltypes reordered by clusters
   - **UMAP projection:** 2D embedding of celltypes colored by clusters
   - **Cluster composition tables:** Which celltypes belong to each cluster

4. **Two Clustering Strategies to Compare**

   **Strategy A: Name-based (Semantic)**
   - TF-IDF vectors from celltype names
   - Captures naming patterns ("neural keel", "neural plate" cluster together)
   - Fast, interpretable

   **Strategy B: Expression-based (Data-driven)**
   - Compute average gene expression profile per celltype
   - Correlate celltype profiles (which tissues have similar expression?)
   - May reveal biological relationships missed by naming

**Output Directory:**
```
results/all_promoters_analysis/celltype_clustering/
├── celltype_dendrogram_semantic.png
├── celltype_dendrogram_expression.png
├── celltype_similarity_heatmap_semantic.png
├── celltype_similarity_heatmap_expression.png
├── celltype_umap_semantic.png
├── celltype_umap_expression.png
├── celltype_cluster_assignments_k7.csv
├── celltype_cluster_assignments_k15.csv
├── celltype_cluster_assignments_k30.csv
└── CELLTYPE_CLUSTERING_REPORT.md
```

---

### Phase 2: Semantic Gene Expression Clustering

**Goal:** Re-run gene clustering using semantic celltype groups

**Approach:**

1. **Choose Semantic Grouping Level**
   - User decision: k=7 (major systems), k=15 (refined), or k=30 (granular)?
   - Default recommendation: k=30 (balance between biology and resolution)

2. **Aggregate Gene Expression by Semantic Groups**
   - Map 304 tasks → semantic celltype groups
   - Average gene expression within each group
   - Result: 24,986 genes × k semantic groups

3. **Perform Clustering**
   - Same methods as cluster-celltypes
   - Hierarchical clustering with Ward linkage
   - Find optimal k via silhouette scores
   - Generate all standard outputs (UMAP, heatmap, profiles, etc.)

4. **Compare to Previous Analyses**
   - How do results differ from cluster-celltypes (119 features)?
   - Are marker genes (meox1, myf5, pax6a) still in distinct clusters?
   - Does within-group temporal correlation drop (expected: from 99% to ~80-90%)?

**Output Directory:**
```
results/all_promoters_analysis/cluster-semantic/
├── cluster_assignments.csv
├── cluster_metadata.csv
├── cluster_marker_genes.csv
├── clustered_heatmap.png
├── cluster_profiles.png
├── umap_projection.png
├── pca_variance.png
├── silhouette_scores.png
├── SEMANTIC_CLUSTERING_ANALYSIS.md
└── gene_lists/
    ├── cluster_00_genes.txt
    ├── cluster_01_genes.txt
    └── ...
```

---

## Implementation Details

### Script 1: Celltype Clustering Visualization

**File:** `scripts/visualize_celltype_clustering.py`

**Key Functions:**
```python
def compute_semantic_similarity(celltypes):
    """TF-IDF + cosine similarity on celltype names."""
    vectorizer = TfidfVectorizer(tokenizer=...)
    tfidf = vectorizer.fit_transform(celltypes)
    similarity = cosine_similarity(tfidf)
    return similarity

def compute_expression_similarity(predictions, task_mapping):
    """Correlate average expression profiles per celltype."""
    # For each celltype, compute mean expression across tasks
    celltype_profiles = {}
    for celltype in unique_celltypes:
        tasks = [t for t in tasks if mapping[t]['celltype'] == celltype]
        celltype_profiles[celltype] = predictions[tasks].mean(axis=1)

    # Compute correlation matrix
    similarity = np.corrcoef(celltype_profiles)
    return similarity

def hierarchical_clustering_celltypes(similarity_matrix, n_clusters):
    """Cluster celltypes and return assignments."""
    distance = 1 - similarity_matrix
    linkage_matrix = linkage(distance, method='average')
    clusters = fcluster(linkage_matrix, n_clusters, criterion='maxclust')
    return clusters, linkage_matrix

def plot_celltype_dendrogram(linkage_matrix, celltype_names, output_file):
    """Plot dendrogram showing celltype relationships."""
    plt.figure(figsize=(20, 10))
    dendrogram(linkage_matrix, labels=celltype_names,
               leaf_rotation=90, leaf_font_size=8)
    plt.title('Celltype Hierarchical Clustering')
    plt.xlabel('Celltype')
    plt.ylabel('Distance')
    plt.tight_layout()
    plt.savefig(output_file, dpi=300)

def plot_celltype_similarity_heatmap(similarity_matrix, cluster_labels,
                                      celltype_names, output_file):
    """Clustered heatmap of celltype similarities."""
    # Reorder by cluster
    order = np.argsort(cluster_labels)
    sorted_matrix = similarity_matrix[order][:, order]
    sorted_names = [celltype_names[i] for i in order]

    # Plot heatmap
    plt.figure(figsize=(16, 14))
    sns.heatmap(sorted_matrix,
                xticklabels=sorted_names,
                yticklabels=sorted_names,
                cmap='viridis',
                cbar_kws={'label': 'Similarity'})
    plt.title('Celltype Similarity Matrix (Clustered)')
    plt.tight_layout()
    plt.savefig(output_file, dpi=300)

def plot_celltype_umap(similarity_matrix, cluster_labels,
                        celltype_names, output_file):
    """UMAP projection of celltypes colored by cluster."""
    # UMAP on similarity matrix
    umap_model = UMAP(n_components=2, metric='precomputed', random_state=42)
    distance = 1 - similarity_matrix
    embedding = umap_model.fit_transform(distance)

    # Plot
    plt.figure(figsize=(12, 10))
    for cluster_id in sorted(set(cluster_labels)):
        mask = cluster_labels == cluster_id
        plt.scatter(embedding[mask, 0], embedding[mask, 1],
                   label=f'Cluster {cluster_id}', alpha=0.7, s=100)

    # Annotate celltype names
    for i, name in enumerate(celltype_names):
        plt.annotate(name, (embedding[i, 0], embedding[i, 1]),
                    fontsize=6, alpha=0.7)

    plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')
    plt.xlabel('UMAP 1')
    plt.ylabel('UMAP 2')
    plt.title('UMAP Projection of Celltypes')
    plt.tight_layout()
    plt.savefig(output_file, dpi=300)
```

**Usage:**
```bash
python scripts/visualize_celltype_clustering.py \
    --input results/all_promoters_analysis \
    --output results/all_promoters_analysis/celltype_clustering \
    --method both  # semantic and expression
    --k_values 7 15 30
```

---

### Script 2: Semantic Gene Clustering

**File:** `scripts/cluster_gene_expression_semantic.py`

**Differences from cluster_gene_expression.py:**
1. Load semantic celltype grouping from JSON
2. Aggregate by semantic groups instead of raw celltype names
3. Measure within-group temporal correlation (compare to 99%)
4. All other logic identical

**Key Function:**
```python
def aggregate_by_semantic_groups(predictions, task_mapping,
                                  semantic_groups, k=30):
    """
    Aggregate 304 tasks by semantic celltype groups.

    Args:
        predictions: 24,986 genes × 304 tasks
        task_mapping: task_idx → {celltype, timepoint}
        semantic_groups: celltype → group_id (from clustering)
        k: number of semantic groups

    Returns:
        DataFrame: 24,986 genes × k semantic groups
    """
    group_data = {i: [] for i in range(k)}

    # Map tasks to semantic groups
    for task_col in predictions.columns:
        task_idx = task_col.replace('task_', '')
        celltype = task_mapping[task_idx]['celltype']
        group_id = semantic_groups[celltype]
        group_data[group_id].append(task_col)

    # Average within each group
    semantic_matrix = pd.DataFrame(index=predictions.index)
    for group_id, task_cols in group_data.items():
        if len(task_cols) > 0:
            semantic_matrix[f'group_{group_id}'] = \
                predictions[task_cols].mean(axis=1)

    return semantic_matrix
```

**Usage:**
```bash
python scripts/cluster_gene_expression_semantic.py \
    --input results/all_promoters_analysis \
    --output results/all_promoters_analysis/cluster-semantic \
    --semantic_groups results/all_promoters_analysis/celltype_clustering/celltype_cluster_assignments_k30.csv \
    --find_optimal_k \
    --normalization zscore
```

---

## Questions for User

Before implementation, please decide:

### 1. Celltype Clustering Method Preference

**Question:** Which celltype clustering method do you want to prioritize?

**Options:**
- **A. Semantic (name-based):** Fast, uses celltype name patterns
  - Pros: Interpretable, captures naming conventions
  - Cons: May miss biological relationships

- **B. Expression-based (data-driven):** Uses actual gene expression profiles
  - Pros: Discovers biological similarity, not just naming
  - Cons: More complex, sensitive to normalization

- **C. Both (recommended):** Compare and contrast
  - Shows agreement and disagreement between naming and biology

**Recommendation:** C (both) - most informative

---

### 2. Number of Semantic Groups (k)

**Question:** How many semantic groups for gene clustering?

**Options:**
- **k=7:** Major tissue systems (Neural, Muscle, Sensory, Blood, Pharyngeal, Epithelial, Other)
  - Simplest, most interpretable

- **k=15:** Refined tissue subdivisions
  - Balance between simplicity and resolution

- **k=30:** Granular semantic groups
  - Matches automatic TF-IDF clustering
  - More detailed but more complex

- **All three:** Run all and compare

**Recommendation:** k=30 first (most resolution), then compare to k=7

---

### 3. Expected Within-Group Correlation

**Question:** When we group "neural keel + neural plate + neural tube" → "Neural tube lineage", what correlation do you expect?

**Current:** Within "neural keel" across time = 99%
**New:** Within "Neural tube lineage" across time+stages = ?

**Hypothesis:** Should drop to ~80-90% because we're now comparing:
- Early stage (neural keel) vs late stage (neural tube)
- Different developmental states of same lineage

**Would you like us to compute this as part of the analysis?** Yes/No

---

## Success Criteria

### Phase 1: Celltype Clustering Visualizations

✅ **Success if:**
1. Dendrogram clearly shows semantic relationships (e.g., all "neural" together)
2. Expression-based clustering reveals biological groupings
3. UMAP shows clear separation of major tissue systems
4. Cluster assignments at k=7, 15, 30 are biologically interpretable

### Phase 2: Semantic Gene Clustering

✅ **Success if:**
1. Marker genes (meox1, myf5, pax6a) still in distinct clusters
2. Within-group temporal correlation drops (if measuring developmental progression)
3. Gene clusters are more biologically interpretable than cluster-celltypes
4. Results differ meaningfully from 119-celltype analysis

---

## Timeline Estimate

**Phase 1 (Celltype visualization):** ~30-45 minutes
- 10 min: Compute similarity matrices (semantic + expression)
- 15 min: Hierarchical clustering at multiple k
- 15 min: Generate all visualizations (dendrogram, heatmap, UMAP)
- 5 min: Export cluster assignments

**Phase 2 (Semantic gene clustering):** ~45-60 minutes
- 10 min: Aggregate by semantic groups
- 15 min: Clustering analysis
- 15 min: Visualizations
- 10 min: Comparison to previous results
- 10 min: Documentation

**Total: ~1.5-2 hours**

---

## Output Structure

```
results/all_promoters_analysis/
├── cluster-celltypes/           # Previous (119 celltypes)
├── cluster-tracks/              # Previous (304 tasks)
├── celltype_clustering/         # NEW: Celltype organization
│   ├── semantic/
│   │   ├── dendrogram.png
│   │   ├── similarity_heatmap.png
│   │   ├── umap_k7.png
│   │   ├── umap_k15.png
│   │   ├── umap_k30.png
│   │   └── assignments/
│   │       ├── k7_assignments.csv
│   │       ├── k15_assignments.csv
│   │       └── k30_assignments.csv
│   ├── expression/
│   │   ├── dendrogram.png
│   │   ├── similarity_heatmap.png
│   │   └── umap_k30.png
│   └── CELLTYPE_CLUSTERING_REPORT.md
└── cluster-semantic/            # NEW: Semantic gene clustering
    ├── cluster_assignments.csv
    ├── cluster_metadata.csv
    ├── clustered_heatmap.png
    ├── cluster_profiles.png
    ├── umap_projection.png
    ├── comparison_to_celltypes.png  # Side-by-side comparison
    └── SEMANTIC_CLUSTERING_ANALYSIS.md
```

---

## Next Steps After User Input

1. Implement celltype clustering visualization script
2. Run both semantic and expression-based clustering
3. Show results to user for review
4. User selects preferred k value
5. Implement semantic gene clustering
6. Compare results across all three approaches:
   - cluster-celltypes (119 features)
   - cluster-tracks (304 features)
   - cluster-semantic (k=7/15/30 features)
7. Create comprehensive comparison document

---

## References

### Methods
- TF-IDF: Text similarity for semantic clustering
- Cosine similarity: Measure semantic distance
- Pearson correlation: Measure expression similarity
- Hierarchical clustering: Reveal celltype relationships
- UMAP: Visualize high-dimensional celltype space

### Previous Findings
- 99% within-celltype temporal correlation (CELLTYPE_SEMANTIC_ANALYSIS.md)
- 154 unique celltypes → 30 semantic groups (celltype_semantic_groups.json)
- 7 major tissue systems identified

---

**Status:** Awaiting user decisions on:
1. Clustering method preference (A/B/C)
2. Number of semantic groups (k=7/15/30/all)
3. Measure within-group correlation? (Yes/No)
