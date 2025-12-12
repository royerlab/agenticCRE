# How Weights Between Cell Types Are Computed

**Complete Pipeline:** From RNA-seq data → Similarity matrix → Dissimilarity weights

---

## Overview

The weight computation is a 4-step pipeline:

1. **Load single-cell RNA-seq data** (Zebrahub)
2. **Compute pseudobulk expression profiles** per celltype
3. **Calculate pairwise Pearson correlation** (similarity matrix)
4. **Convert to dissimilarity weights** using power transformation

---

## Step 1: Load Single-Cell RNA-seq Data

**Data Source:** Zebrahub TDR118 dataset
- **13,022 cells** × **32,057 genes**
- Single-cell RNA-seq from zebrafish development
- Contains ~14 broad celltypes (Neural_Anterior, Lateral_Mesoderm, etc.)

**File:** `/hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/data/annotated_data/TDR118/TDR118_processed_RNA.h5ad`

**Code:**
```python
from agenticcre.data.atlas_loader import load_atlas

adata = load_atlas(ZEBRAHUB_RNA_PATH, backed=False)
# adata: 13,022 cells × 32,057 genes
```

**What we have:** Raw expression matrix where each row is a cell, each column is a gene.

---

## Step 2: Compute Pseudobulk Expression Profiles

**Goal:** Average expression across all cells of each celltype

**Method:** Group cells by celltype annotation, compute mean expression

**Code:**
```python
from agenticcre.data.profile_computer import compute_expression_profiles

celltype_profiles = compute_expression_profiles(
    adata,
    groupby='predicted.id',  # Celltype column
    layer=None,              # Use .X (main expression matrix)
    method='mean',           # Average across cells
    min_cells=10,            # Require at least 10 cells
    log_transform=False
)
# celltype_profiles: 14 celltypes × 32,057 genes
```

**What this does:**
```python
# For each celltype:
for celltype in celltypes:
    cells_of_type = adata[adata.obs['predicted.id'] == celltype]

    # Average expression of each gene across all cells of this type
    mean_expression = cells_of_type.X.mean(axis=0)

    celltype_profiles.loc[celltype] = mean_expression
```

**Result:** Expression profile for each celltype

Example for myotome (muscle):
```
Gene        Expression
myod1       245.3      ← High (muscle marker)
sox2        12.1       ← Low (neural marker)
pax6        8.7        ← Low (eye marker)
actb        523.1      ← High (structural protein)
...
```

---

## Step 3: Compute Pairwise Pearson Correlation

**Goal:** Measure how similar the expression profiles are between each pair of celltypes

**Method:** Pearson correlation coefficient

**Code:**
```python
from agenticcre.similarity.similarity_computer import CellTypeSimilarityComputer

computer = CellTypeSimilarityComputer(
    expression_profiles=celltype_profiles
)

similarity_matrix = computer.compute_expression_similarity(
    method='correlation'  # Pearson correlation
)
# similarity_matrix: 14 × 14 (symmetric matrix)
```

**Mathematical Details:**

Pearson correlation between celltype A and celltype B:

```
         Σ (x_i - x̄)(y_i - ȳ)
r = ──────────────────────────────
    √[Σ(x_i - x̄)²] · √[Σ(y_i - ȳ)²]

where:
  x_i = expression of gene i in celltype A
  y_i = expression of gene i in celltype B
  x̄ = mean expression across all genes in A
  ȳ = mean expression across all genes in B
```

**Interpretation:**
- `r = 1.0`: Perfect positive correlation (identical expression patterns)
- `r = 0.5`: Moderate positive correlation
- `r = 0.0`: No linear relationship
- `r = -1.0`: Perfect negative correlation (opposite patterns)

**Example similarity matrix:**
```
                 myotome  somite  adaxial  heart  brain
myotome            1.000   0.950   0.930  0.600  0.500
somite             0.950   1.000   0.920  0.580  0.480
adaxial            0.930   0.920   1.000  0.570  0.470
heart              0.600   0.580   0.570  1.000  0.550
brain              0.500   0.480   0.470  0.550  1.000
```

**Biological interpretation:**
- **High similarity (0.95):** Myotome ↔ Somite
  - Both are muscle lineage
  - Share developmental program
  - Similar gene expression patterns

- **Medium similarity (0.60):** Myotome ↔ Heart
  - Both are mesoderm derivatives
  - Share some muscle genes
  - But different programs

- **Low similarity (0.50):** Myotome ↔ Brain
  - Different germ layers (mesoderm vs ectoderm)
  - Completely different developmental programs
  - Few shared genes

---

## Step 4: Convert to Dissimilarity Weights

**Goal:** Transform similarities into penalty weights for the loss function

**Key transformation:** Use **dissimilarity** (1 - similarity), not similarity!

**Code:**
```python
def _compute_offtarget_weights(self):
    """Compute weights for each off-target celltype."""

    weights = []
    for offtarget_celltype in offtarget_celltypes:
        # Look up similarity to target
        sim = similarity_matrix.loc[target_celltype, offtarget_celltype]

        # Convert to dissimilarity
        dissimilarity = 1.0 - sim

        # Apply power transformation
        weight = dissimilarity ** self.similarity_power

        weights.append(weight)

    return np.array(weights)
```

**Mathematical formula:**
```
weight[i] = (1 - similarity[target, offtarget_i])^power
         = dissimilarity[target, offtarget_i]^power
```

---

## Complete Example: Targeting Myotome

### Input Data

**Target:** Myotome (muscle)
**Off-targets:** Somite, Adaxial, Heart, Brain
**Similarity power:** 2.0 (quadratic weighting)

### Step-by-Step Calculation

#### 1. Similarities (from Pearson correlation)
```
similarity(myotome, somite)  = 0.95
similarity(myotome, adaxial) = 0.93
similarity(myotome, heart)   = 0.60
similarity(myotome, brain)   = 0.50
```

#### 2. Convert to Dissimilarities
```
dissimilarity(myotome, somite)  = 1 - 0.95 = 0.05
dissimilarity(myotome, adaxial) = 1 - 0.93 = 0.07
dissimilarity(myotome, heart)   = 1 - 0.60 = 0.40
dissimilarity(myotome, brain)   = 1 - 0.50 = 0.50
```

#### 3. Apply Power Transformation (power=2.0)
```
weight[somite]  = 0.05² = 0.0025
weight[adaxial] = 0.07² = 0.0049
weight[heart]   = 0.40² = 0.1600
weight[brain]   = 0.50² = 0.2500
```

#### 4. Normalized Weights (for interpretation)
```
total = 0.0025 + 0.0049 + 0.1600 + 0.2500 = 0.4174

normalized_weight[somite]  = 0.0025 / 0.4174 = 0.006  (0.6%)
normalized_weight[adaxial] = 0.0049 / 0.4174 = 0.012  (1.2%)
normalized_weight[heart]   = 0.1600 / 0.4174 = 0.383  (38.3%)
normalized_weight[brain]   = 0.2500 / 0.4174 = 0.599  (59.9%)
```

**Result:** Brain dominates the penalty (60%), while somite contributes almost nothing (0.6%).

**Biological correctness:** Brain activity is 100x more penalized than somite activity!

---

## Effect of Similarity Power Parameter

The `power` parameter controls how much dissimilarity differences are amplified.

### Example: Somite (dissim=0.05) vs Brain (dissim=0.50)

| Power | Formula | Somite Weight | Brain Weight | Ratio |
|-------|---------|--------------|--------------|-------|
| 0.0 | dissim^0 | 1.000 | 1.000 | 1x (equal) |
| 0.5 | dissim^0.5 | 0.224 | 0.707 | 3x |
| 1.0 | dissim^1 | 0.050 | 0.500 | 10x |
| 1.5 | dissim^1.5 | 0.011 | 0.354 | 32x |
| **2.0** | **dissim^2** | **0.0025** | **0.2500** | **100x** ← default |
| 2.5 | dissim^2.5 | 0.00056 | 0.177 | 316x |
| 3.0 | dissim^3 | 0.000125 | 0.125 | 1000x |

**Interpretation:**
- **Low power (0.5-1.0):** Gentle discrimination
- **Medium power (1.5-2.5):** Strong discrimination ← **typical range**
- **High power (3.0+):** Extreme discrimination

**Default choice (2.0):** Provides 100x difference between similar and dissimilar tissues, which reflects biological reality.

---

## Why Pearson Correlation?

Several metrics were considered:

| Metric | Description | Pros | Cons |
|--------|-------------|------|------|
| **Pearson** | Linear correlation | ✅ Captures transcriptional programs<br>✅ Standard in scRNA-seq<br>✅ Fast computation | ⚠️ Sensitive to outliers |
| Spearman | Rank correlation | ✅ Robust to outliers<br>✅ Non-linear relationships | ⚠️ Loses magnitude info |
| Cosine | Angle between vectors | ✅ Ignores scale differences | ⚠️ Treats zeros as negatives |
| Euclidean | Distance-based | ✅ Intuitive | ⚠️ Dominated by highly expressed genes |

**Pearson was chosen** because it best captures the shared transcriptional programs between celltypes.

---

## Biological Validation

The similarity matrix should reflect known biology:

### Expected High Similarities (0.9-1.0)
✅ Myotome ↔ Somite (0.95) - Both muscle lineage
✅ Neural_Anterior ↔ Neural_Posterior (0.99) - Both neural
✅ Adaxial ↔ Myotome (0.93) - Both muscle precursors

### Expected Medium Similarities (0.5-0.7)
✅ Myotome ↔ Heart (0.60) - Same germ layer (mesoderm)
✅ Neural ↔ Epidermal (0.55) - Same germ layer (ectoderm)

### Expected Low Similarities (0.3-0.5)
✅ Myotome ↔ Brain (0.50) - Different germ layers
✅ Muscle ↔ Endoderm (0.45) - Unrelated lineages

**Current limitation:** Zebrahub data provides only 14 broad celltypes, not 304 task-specific (celltype+timepoint) combinations.

---

## Data Flow Summary

```
Single-cell RNA-seq (13K cells × 32K genes)
              ↓
         Group by celltype
              ↓
Pseudobulk profiles (14 celltypes × 32K genes)
              ↓
    Pearson correlation (all pairs)
              ↓
 Similarity matrix (14 × 14)
              ↓
  Convert to dissimilarity (1 - sim)
              ↓
 Apply power transformation (dissim^power)
              ↓
      Weights for loss function
```

---

## Code Files

### Computation Pipeline
1. **Load data:** `src/agenticcre/data/atlas_loader.py`
2. **Compute profiles:** `src/agenticcre/data/profile_computer.py`
3. **Compute similarity:** `src/agenticcre/similarity/similarity_computer.py`
4. **Compute weights:** `src/agenticcre/design/similarity_weighted_loss.py`

### Scripts
- **Full pipeline:** `scripts/compute_zebrahub_similarity.py`
- **Output:** `data/similarities/expression_pearson.csv`

---

## Limitations

### Current Data (Zebrahub TDR118)

**Coverage:**
- ✅ 14 broad celltypes available
- ❌ Only ~5% of Decima's 304 tasks have celltype mapping
- ❌ No timepoint-specific similarities

**Impact:**
- Many off-targets use default similarity (0.5)
- Default dissimilarity: 1 - 0.5 = 0.5
- Default weight: 0.5² = 0.25 (with power=2.0)

**Example:** Current test shows all weights = 0.25 because celltypes not in matrix.

### Future Improvements

1. **Task-specific similarities:**
   - Compute 304×304 matrix from Decima training data
   - Include timepoint information
   - Finer discrimination

2. **Multi-modal similarities:**
   - Add scATAC-seq (chromatin accessibility)
   - Add TF motif enrichment
   - Combined similarity score

3. **Hierarchical similarities:**
   - Use zebrafish anatomy ontology
   - Developmental lineage tree
   - Explicit hierarchy

---

## Summary

### The Weight Computation Formula

```
weight[i] = (1 - pearson_correlation(target_profile, offtarget_profile_i))^power
```

Where:
- **target_profile:** Mean gene expression in target celltype (32K genes)
- **offtarget_profile_i:** Mean gene expression in off-target celltype i
- **pearson_correlation:** Measures linear similarity (-1 to 1, typically 0.4-0.99)
- **power:** Amplification factor (default: 2.0)

### Result

- **Dissimilar celltypes** (low Pearson r) → **High dissimilarity** → **High weight** → **High penalty** ✓
- **Similar celltypes** (high Pearson r) → **Low dissimilarity** → **Low weight** → **Low penalty** ✓

This reflects biological reality: it's acceptable to have activity in related tissues!

---

## Questions?

For more details:
- `SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md` - Full loss function explanation
- `src/agenticcre/similarity/similarity_computer.py` - Implementation
- `LOSS_FUNCTIONS.md` - Usage guide
