# Objective Functions for Regulatory Sequence Design

**Purpose:** Comprehensive guide to objective functions used in AgenticCRE for designing tissue-specific enhancers

**Last Updated:** 2026-02-17

> **Terminology Note:** We use "objective function" rather than "loss function" because we are
> optimizing DNA sequences (maximizing an objective), not training neural network weights (minimizing loss).
> The underlying Python classes retain "Loss" in their names for backward compatibility.

---

## Table of Contents

1. [Overview](#overview)
2. [SimpleLoss (Basic)](#simpleloss-basic)
3. [ZebrafishSpecificityLoss](#zebrafishspecificityloss)
4. [SimilarityWeightedLoss (Priority 3.5)](#similarityweightedloss-priority-35)
5. [MultiTissueLoss](#multitissueloss)
6. [Temporal Objectives](#temporal-objectives)
7. [Comparison](#comparison)
8. [Usage Examples](#usage-examples)
9. [Best Practices](#best-practices)

---

## Overview

Objective functions guide sequence optimization by scoring how well a sequence achieves the desired tissue-specific expression pattern. All objective functions follow the same interface:

```python
score = loss_fn(predictions)  # Higher score = better sequence
```

Where `predictions` is the model output, typically shape `(n_tasks,)` for Decima (304 tasks for zebrafish).

### Key Concepts

**Target tasks:** Cell types/timepoints where we want HIGH activity
**Off-target tasks:** Cell types/timepoints where we want LOW activity

**Goal:** Maximize `target_activity` while minimizing `offtarget_activity`

---

## SimpleLoss (Basic)

### Overview

Equal weighting of all off-targets. Simple but effective baseline.

### Formula

```python
score = target_mean - lambda * offtarget_mean
```

Where:
- `target_mean = mean(predictions[target_indices])`
- `offtarget_mean = mean(predictions[offtarget_indices])`
- `lambda = penalty weight for off-targets (default: 0.5)`

### File

`src/agenticcre/design/simple_loss.py`

### Usage

```python
from agenticcre.design.simple_loss import SimpleLoss

# Define target and off-target tasks
loss = SimpleLoss(
    target_task_indices=[72],         # myotome_16hpf
    offtarget_task_indices=[61, 67],  # brain, heart
    lambda_offtarget=0.5              # 0.0-1.0
)

# Score predictions
predictions = model.predict(sequence)
score = loss(predictions)  # Higher is better

print(f"Score: {score:.4f}")
```

### Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `target_task_indices` | List[int] | Required | Indices of tasks to maximize |
| `offtarget_task_indices` | List[int] | Required | Indices of tasks to minimize |
| `lambda_offtarget` | float | 0.5 | Weight for off-target penalty (0-1) |

**Lambda interpretation:**
- `lambda=0.0`: Ignore off-targets completely (maximize target only)
- `lambda=0.5`: Balanced (default)
- `lambda=1.0`: Equal weighting (same as ZebrafishSpecificityLoss)

### Pros

✅ Simple and interpretable
✅ Fast computation
✅ Works for any number of tasks
✅ Configurable target vs off-target balance

### Cons

❌ Treats all off-targets equally (no biological similarity)
❌ Doesn't account for developmental relationships
❌ May penalize distant celltypes as much as similar ones

### When to Use

- Quick prototyping
- Small number of off-targets
- No celltype similarity data available
- When simplicity is preferred

---

## ZebrafishSpecificityLoss

### Overview

Simplified version of SimpleLoss with `lambda=1.0` fixed. Used in successful Priority 3 muscle enhancer design.

### Formula

```python
score = target_mean - background_mean
```

This is equivalent to `SimpleLoss` with `lambda_offtarget=1.0`.

### File

`src/agenticcre/design/zebrafish_loss.py`

### Usage

```python
from agenticcre.design.zebrafish_loss import ZebrafishSpecificityLoss

loss = ZebrafishSpecificityLoss(
    target_task_indices=[72, 60, 81],      # myotome-related
    background_task_indices=[61, 67, 74]   # other tissues
)

specificity = loss(predictions)
print(f"Specificity: {specificity:.4f}")
```

### Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `target_task_indices` | List[int] | Required | Indices of target tasks |
| `background_task_indices` | List[int] | Required | Indices of background tasks |

### Success Story

**Priority 3 Muscle Enhancer Design:**
- Baseline specificity: 0.0091
- Optimized specificity: 5.8927
- **647x improvement**
- Target activity increased 131-fold
- Duration: 1h 4m (H100 GPU)

### Pros

✅ Proven success in zebrafish enhancer design
✅ Maximally simple (just the difference)
✅ No hyperparameters to tune
✅ Fast computation

### Cons

❌ No flexibility in target/off-target weighting
❌ Treats all off-targets equally
❌ No biological similarity consideration

### When to Use

- Zebrafish-specific designs
- When Priority 3 approach is sufficient
- Reproducing successful designs
- When you want maximum simplicity

---

## SimilarityWeightedLoss (Priority 3.5)

### Overview

**Key Innovation:** Weights off-target penalties by celltype dissimilarity. Penalizes dissimilar celltypes (e.g., brain when targeting myotome) more heavily than similar celltypes (e.g., somite), reflecting biological reality.

### Formula

```python
score = target_mean - lambda * weighted_offtarget_mean

weighted_offtarget_mean = sum(weight[i] * activity[i]) / sum(weight[i])
weight[i] = (1 - similarity(target_celltype, offtarget_i)) ^ power
         = dissimilarity(target_celltype, offtarget_i) ^ power
```

Where:
- `similarity(A, B)` = Pearson correlation of expression profiles
- `dissimilarity(A, B)` = 1 - similarity(A, B)
- `power` = exponent amplifying dissimilarity differences (default: 2.0)
- `lambda` = overall off-target penalty weight (default: 1.0)

### File

`src/agenticcre/design/similarity_weighted_loss.py`

### Usage

```python
from agenticcre.design.similarity_weighted_loss import (
    SimilarityWeightedLoss,
    load_similarity_data
)

# Load precomputed similarity data
similarity_matrix, task_to_celltype = load_similarity_data()

# Create loss function
loss = SimilarityWeightedLoss(
    target_task_indices=[72],         # myotome_16hpf
    offtarget_task_indices=[60, 61, 67],  # adaxial, brain, heart
    similarity_matrix=similarity_matrix,
    task_to_celltype=task_to_celltype,
    lambda_offtarget=1.0,             # Overall off-target weight
    similarity_power=2.0              # Amplify differences
)

# Show similarity weights
loss.summary(top_k=10)

# Score predictions
score = loss(predictions)
print(f"Weighted score: {score:.4f}")
```

### Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `target_task_indices` | List[int] | Required | Indices of target tasks |
| `offtarget_task_indices` | List[int] | Required | Indices of off-target tasks |
| `similarity_matrix` | pd.DataFrame | Required | Pairwise celltype similarities |
| `task_to_celltype` | Dict | Required | Mapping task → celltype info |
| `lambda_offtarget` | float | 1.0 | Overall off-target penalty weight |
| `similarity_power` | float | 1.0 | Exponent for similarity weighting |

### Similarity Power Effects

```python
# Example: targeting myotome
# Similar off-target: somite (similarity=0.95, dissimilarity=0.05)
# Distant off-target: brain (similarity=0.50, dissimilarity=0.50)

power=0.0:  somite_weight=1.00,    brain_weight=1.00    # Equal (reduces to SimpleLoss)
power=1.0:  somite_weight=0.05,    brain_weight=0.50    # Linear (10x difference)
power=2.0:  somite_weight=0.0025,  brain_weight=0.25    # Quadratic (100x difference, default)
power=3.0:  somite_weight=0.000125, brain_weight=0.125  # Cubic (1000x difference)
```

Higher powers amplify the difference between similar and dissimilar celltypes. With power=2.0, brain gets 100x more penalty than somite!

### Similarity Data

Precomputed from Zebrahub RNA-seq data:

**Files:**
- `data/similarities/expression_pearson.csv` - 14×14 similarity matrix
- `data/task_to_celltype_mapping.json` - Task→celltype mapping
- `data/celltype_to_task_mapping.json` - Reverse mapping

**Computation:**
```bash
# If similarity data doesn't exist, compute it:
python scripts/compute_zebrahub_similarity.py
python scripts/create_task_celltype_mapping.py
```

### Pros

✅ Biologically informed (uses celltype dissimilarity)
✅ Penalizes dissimilar celltypes more heavily (biologically correct!)
✅ Allows activity in similar/related tissues
✅ Configurable dissimilarity power
✅ Comprehensive weight analysis via `summary()`
✅ Graceful fallback for missing celltypes

### Cons

❌ Requires precomputed similarity data
❌ More complex than SimpleLoss
❌ Current data has only 14 broad celltypes (limited granularity)
❌ Slightly slower computation

### When to Use

- When celltype similarity data is available
- Designing for specific lineages (want to allow related tissue activity)
- When biological realism is important
- Research applications exploring dissimilarity-based penalties

### Current Limitations

⚠️ **Data Quality:** Zebrahub data provides only 14 broad celltypes, not 304 task-specific combinations. This limits discrimination between similar celltypes.

**Impact:** Many off-targets receive identical weights (default 0.5^power) due to missing celltype mapping.

**Future:** Compute task-specific similarities from Decima training data for finer granularity.

---

### Quantitative Evaluation Metrics

To objectively evaluate and compare enhancer specificity across different loss functions, we use **five complementary metrics**:

1. **Selectivity Index (SI):** Ratio of target to mean off-target activity
   - Best for: Comparing final specificity values
   - Formula: `SI = target_final / mean(offtarget_finals)`

2. **Fold-Change Selectivity (FCS)** ⭐ BEST FOR OPTIMIZATION COMPARISON
   - Best for: Claiming "approach X optimized better than Y"
   - Formula: `FCS = target_fold_change / mean(offtarget_fold_changes)`
   - Example: Simple (3.10) vs Similarity-weighted (3.14) = +1.1% improvement

3. **Similarity-Weighted Specificity Score (SWSS):**
   - Best for: Biologically-informed specificity evaluation
   - Formula: `SWSS = target_final - weighted_mean(offtarget_finals)`
   - Uses dissimilarity weights (same as SimilarityWeightedLoss)

4. **Similarity-Activity Correlation** ⭐ KEY BIOLOGICAL VALIDATION
   - Best for: Testing if dissimilarity weighting achieves biological logic
   - Formula: `r = pearson_correlation(similarities, activities)`
   - Expectation: Positive correlation (similar tissues have higher activity)

5. **Dissimilar Off-Target Suppression Ratio:**
   - Best for: Specific example (e.g., brain suppression)
   - Formula: `ratio = brain_activity(weighted) / brain_activity(simple)`
   - Target: Ratio < 1.0 (better suppression)

**Computing Metrics:**
```bash
python scripts/compute_specificity_metrics.py \
  --simple-csv reports/simple/trajectories.csv \
  --weighted-csv reports/weighted/trajectories.csv \
  --target-celltype myotome \
  --similarity-matrix data/similarities/expression_pearson.csv
```

**Detailed Documentation:** See [`../reference/SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md`](../reference/SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md) for comprehensive metric explanations, formulas, pros/cons, and interpretation guidelines.

---

## Comparison

### Feature Matrix

| Feature | SimpleLoss | ZebrafishSpecificityLoss | SimilarityWeightedLoss |
|---------|------------|-------------------------|------------------------|
| **Simplicity** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ |
| **Speed** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| **Biological realism** | ⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ |
| **Flexibility** | ⭐⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ |
| **Setup complexity** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ |
| **Data requirements** | None | None | Similarity matrix |
| **Proven success** | ⭐⭐⭐ | ⭐⭐⭐⭐⭐ | 🚧 (in progress) |

### Recommendation Flow Chart

```
Do you have celltype similarity data?
│
├─ NO ──→ Use SimpleLoss or ZebrafishSpecificityLoss
│          │
│          └─ Need configurable lambda?
│             ├─ YES ──→ SimpleLoss
│             └─ NO ───→ ZebrafishSpecificityLoss (lambda=1.0 fixed)
│
└─ YES ─→ Are there many similar off-targets?
           │
           ├─ YES ──→ SimilarityWeightedLoss (Priority 3.5)
           │          (Penalize similar tissues more heavily)
           │
           └─ NO ───→ SimpleLoss or ZebrafishSpecificityLoss
                      (Similarity weighting provides little benefit)
```

---

## Usage Examples

### Example 1: Quick Muscle Enhancer Design (SimpleLoss)

```python
from agenticcre.design.simple_loss import SimpleLoss

# Target: myotome (task 72)
# Off-targets: brain, heart, neural tissues
loss = SimpleLoss(
    target_task_indices=[72],
    offtarget_task_indices=[61, 67, 73, 74, 75],
    lambda_offtarget=0.5
)

# Use in optimization
for iteration in range(max_iterations):
    mutant = generate_mutant(current_sequence)
    predictions = model.predict(mutant)
    score = loss(predictions)

    if score > best_score:
        best_sequence = mutant
        best_score = score
```

### Example 2: Zebrafish-Specific Design (ZebrafishSpecificityLoss)

```python
from agenticcre.design.zebrafish_loss import ZebrafishSpecificityLoss
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# Initialize tools
tools = ZebrafishDecimaTools(checkpoint_dir=CHECKPOINT_DIR)

# Filter tasks by celltype
target_tasks, background_tasks = tools.filter_celltypes(
    celltype='myotome',
    timepoint='16hpf'
)

# Create loss
loss = ZebrafishSpecificityLoss(
    target_task_indices=target_tasks.index.tolist(),
    background_task_indices=background_tasks.index.tolist()
)

# Optimize
result = tools.optimize_sequence(
    start_sequence=start_seq,
    target_celltype='myotome',
    timepoint='16hpf',
    max_iterations=50
)
```

### Example 3: Similarity-Weighted Design (SimilarityWeightedLoss)

```python
from agenticcre.design.similarity_weighted_loss import (
    create_similarity_weighted_loss
)

# Convenience function handles data loading
loss = create_similarity_weighted_loss(
    target_task_indices=[72],         # myotome_16hpf
    offtarget_task_indices=[60, 61, 67, 73, 74],
    lambda_offtarget=1.0,
    similarity_power=2.0              # Quadratic weighting
)

# Inspect similarity weights
loss.summary(top_k=10)

# Use in optimization
score = loss(predictions)
```

### Example 4: Comparing Approaches

```python
from agenticcre.design.simple_loss import SimpleLoss
from agenticcre.design.similarity_weighted_loss import SimilarityWeightedLoss

# Create both loss functions for same tasks
simple_loss = SimpleLoss(
    target_task_indices=[72],
    offtarget_task_indices=[60, 61, 67],
    lambda_offtarget=1.0
)

similarity_loss = create_similarity_weighted_loss(
    target_task_indices=[72],
    offtarget_task_indices=[60, 61, 67],
    lambda_offtarget=1.0,
    similarity_power=2.0
)

# Compare scores
predictions = model.predict(sequence)
simple_score = simple_loss(predictions)
similarity_score = similarity_loss(predictions)

print(f"Simple loss:       {simple_score:.4f}")
print(f"Similarity-weighted: {similarity_score:.4f}")
print(f"Difference:        {abs(similarity_score - simple_score):.4f}")
```

---

## Best Practices

### 1. Start Simple, Add Complexity as Needed

```python
# ✅ Good: Start with SimpleLoss
loss = SimpleLoss(
    target_task_indices=[72],
    offtarget_task_indices=[61, 67],
    lambda_offtarget=0.5
)

# ✅ Then upgrade if needed
if have_similarity_data and many_similar_offtargets:
    loss = SimilarityWeightedLoss(...)
```

### 2. Validate Indices

```python
# ✅ Good: Check for overlap
target_set = set(target_indices)
offtarget_set = set(offtarget_indices)
assert target_set.isdisjoint(offtarget_set), "Indices overlap!"

# ✅ Good: Verify indices exist
assert max(target_indices + offtarget_indices) < 304, "Invalid task index"
```

### 3. Use Task Name Mapping for Clarity

```python
# ❌ Hard to understand
loss = SimpleLoss(target_task_indices=[72], ...)

# ✅ Better: Comment what task 72 is
loss = SimpleLoss(
    target_task_indices=[72],  # myotome_16hpf
    ...
)

# ✅ Best: Use helper to map names
from agenticcre.design.simple_loss import create_task_loss

task_to_idx = {'myotome': 72, 'brain': 61, 'heart': 67}
loss = create_task_loss(
    target_task_names=['myotome'],
    offtarget_task_names=['brain', 'heart'],
    task_name_to_idx=task_to_idx
)
```

### 4. Tune Lambda for Your Application

```python
# Test multiple lambda values
for lambda_val in [0.1, 0.5, 1.0, 2.0]:
    loss = SimpleLoss(
        target_task_indices=[72],
        offtarget_task_indices=[61, 67],
        lambda_offtarget=lambda_val
    )

    # Run short optimization
    result = optimize(loss, max_iterations=10)

    print(f"Lambda={lambda_val}: target={result.target_mean:.2f}, "
          f"offtarget={result.offtarget_mean:.2f}")

# Choose lambda that balances target vs off-target
```

### 5. Monitor Both Target and Off-Target Activities

```python
# ❌ Don't just look at overall score
score = loss(predictions)
print(f"Score: {score}")

# ✅ Track components separately
target_mean = predictions[target_indices].mean()
offtarget_mean = predictions[offtarget_indices].mean()
score = target_mean - lambda_val * offtarget_mean

print(f"Target:     {target_mean:.4f}")
print(f"Off-target: {offtarget_mean:.4f}")
print(f"Score:      {score:.4f}")
print(f"Ratio:      {target_mean / offtarget_mean:.2f}x")
```

### 6. Save Loss Function Configuration

```python
import json

# ✅ Save loss configuration with results
config = {
    'loss_type': 'SimilarityWeightedLoss',
    'target_indices': [72],
    'offtarget_indices': [60, 61, 67],
    'lambda_offtarget': 1.0,
    'similarity_power': 2.0,
    'similarity_matrix': 'data/similarities/expression_pearson.csv'
}

with open('results/loss_config.json', 'w') as f:
    json.dump(config, f, indent=2)
```

### 7. Test Loss Functions Before Optimization

```python
# ✅ Test loss function on random predictions first
import numpy as np

# Create dummy predictions
predictions = np.random.rand(304)
predictions[72] = 0.9  # High target
predictions[61] = 0.1  # Low off-target

# Test loss
score = loss(predictions)
print(f"Test score: {score:.4f}")

# Verify higher target → higher score
predictions_bad = np.random.rand(304)
predictions_bad[72] = 0.1  # Low target
predictions_bad[61] = 0.9  # High off-target

score_bad = loss(predictions_bad)
print(f"Bad score: {score_bad:.4f}")

assert score > score_bad, "Loss function not working correctly!"
```

---

## Implementation Status

| Loss Function | Status | File | Lines | Tests |
|--------------|--------|------|-------|-------|
| SimpleLoss | ✅ Complete | `simple_loss.py` | 281 | ✅ |
| ZebrafishSpecificityLoss | ✅ Complete | `zebrafish_loss.py` | 227 | ✅ |
| SimilarityWeightedLoss | ✅ Complete | `similarity_weighted_loss.py` | 537 | ✅ |

---

## Future Enhancements

### 1. Multi-Modal Similarity

Combine expression, accessibility, and TF motif similarities:

```python
loss = MultiModalSimilarityLoss(
    target_task_indices=[72],
    offtarget_task_indices=[60, 61, 67],
    expression_weight=0.5,
    accessibility_weight=0.3,
    motif_weight=0.2,
    similarity_power=2.0
)
```

### 2. Temporal Weighting

Penalize off-targets at certain timepoints more heavily:

```python
loss = TemporalWeightedLoss(
    target_celltype='myotome',
    target_timepoint='16hpf',
    timepoint_weights={'16hpf': 2.0, '19hpf': 1.5, '24hpf': 1.0}
)
```

### 3. Hierarchical Penalties

Use ontology hierarchy to weight related tissues:

```python
loss = OntologyWeightedLoss(
    target='myotome',
    ontology='zebrafish_anatomy.obo',
    penalty_by_distance={1: 2.0, 2: 1.0, 3: 0.5}
)
```

### 4. Task-Specific Similarities

Compute similarities for all 304 tasks (celltype+timepoint pairs):

```bash
python scripts/compute_task_specific_similarities.py \
    --training-data path/to/decima/training/data.h5ad \
    --output data/similarities/task_specific_pearson.csv
```

---

## References

### Papers

1. **Decima:** Lal et al. (2024) - Predicting cell-type-specific gene expression from DNA sequence
2. **gReLU:** Sasse et al. (2023) - Deep learning models of regulatory sequence
3. **Similarity metrics:** Kiselev et al. (2019) - Challenges in unsupervised clustering of single-cell RNA-seq data

### Code

- `src/agenticcre/design/simple_loss.py`
- `src/agenticcre/design/zebrafish_loss.py`
- `src/agenticcre/design/similarity_weighted_loss.py`
- `src/agenticcre/similarity/similarity_computer.py`

### Documentation

- [`../development/EXPERIMENT_LOG.md`](../development/EXPERIMENT_LOG.md) - Priority 3 and 3.5 implementation
- [`../technical/ARCHITECTURE.md`](../technical/ARCHITECTURE.md) - Technical deep dive
- [`../reference/ZEBRAFISH_DECIMA_OPTION.md`](../reference/ZEBRAFISH_DECIMA_OPTION.md) - Zebrafish-specific approach
- [`REWARD_FUNCTION_DESIGN_DEEP_DIVE.md`](REWARD_FUNCTION_DESIGN_DEEP_DIVE.md) - Advanced reward function designs using validated tissue groupings
- [`../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md`](../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md) - Biological validation of tissue groupings for reward functions
- `data/celltype_tissue_groups_refined.json` - Validated tissue group structure

### Related Work

For advanced reward function designs that build on similarity-weighted approaches:
- **Threshold-based clustering**: Use validated tissue groups to define similar/dissimilar sets (see [`REWARD_FUNCTION_DESIGN_DEEP_DIVE.md`](REWARD_FUNCTION_DESIGN_DEEP_DIVE.md) Section 3.1.3)
- **Hierarchical penalties**: Leverage developmental hierarchy (germ layers → tissues) for structured rewards (see Section 4.4)
- **Usage examples**: `examples/tissue_grouping_reward_functions.py` demonstrates integration of validated groupings

---

## Support

For questions or issues:
1. Check [`../development/EXPERIMENT_LOG.md`](../development/EXPERIMENT_LOG.md) for implementation details
2. Review example scripts in `scripts/design_muscle_enhancer_*.py`
3. Examine test cases in loss function modules (`if __name__ == "__main__"`)

---

**Last Updated:** 2025-12-02
**Version:** 1.1
**Status:** Complete implementation with quantitative evaluation metrics, pending experimental validation
