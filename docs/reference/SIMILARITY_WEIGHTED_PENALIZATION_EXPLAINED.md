# Similarity-Weighted Penalization Schema Explained

**Question:** How does the similarity-weighted penalization work?

**Answer:** The implementation uses a **dissimilarity-weighted regression objective** where off-target penalties are weighted by how **dissimilar** each celltype is from the target. This reflects biological reality: off-target activity in unrelated tissues is worse than in developmentally related tissues.

**Last Updated:** 2025-12-02

---

## Core Principle

### The Key Biological Insight

When designing a tissue-specific enhancer (e.g., for myotome/muscle):

✅ **Activity in similar tissues is acceptable**
- Somite (muscle precursor) activity is okay - shared developmental program
- Adaxial cells (muscle-related) activity is okay - same lineage

❌ **Activity in dissimilar tissues is BAD**
- Brain activity is completely wrong - different lineage
- Liver activity is unacceptable - unrelated tissue

### Therefore: Dissimilar Off-Targets Get Higher Penalties

```python
weight[i] = (1 - similarity(target, offtarget[i]))^power
         = dissimilarity(target, offtarget[i])^power
```

**Result:**
- High dissimilarity → High weight → High penalty ✓
- Low dissimilarity (similar tissues) → Low weight → Low penalty ✓

---

## Terminology Clarification

### What Was Implemented

The implementation is a **dissimilarity-weighted regression objective**:

1. **Regression problem** (not classification)
2. **Weighted mean deviation** from desired expression pattern
3. **Continuous predictions** (gene expression levels, not probabilities)

**Formula:**
```python
score = target_mean - lambda * weighted_offtarget_mean

where:
  weighted_offtarget_mean = sum(weight[i] * activity[i]) / sum(weight[i])
  weight[i] = (1 - similarity(target, offtarget[i])) ^ power
           = dissimilarity(target, offtarget[i]) ^ power
```

---

## How the Penalization Schema Works

### Step 1: Compute Celltype Similarity Matrix

**Input:** Single-cell RNA-seq data (Zebrahub)

**Method:** Pearson correlation of gene expression profiles

**Output:** Pairwise similarity matrix

```python
# Example similarity matrix (14 celltypes)
                   myotome  somite  brain  heart
myotome              1.000   0.950  0.500  0.600
somite               0.950   1.000  0.480  0.580
brain                0.500   0.480  1.000  0.550
heart                0.600   0.580  0.550  1.000
```

**Interpretation:**
- `similarity(myotome, somite) = 0.95` → Very similar (both muscle-related)
- `similarity(myotome, brain) = 0.50` → Distant (different lineages)
- Similarity ranges from 0 (unrelated) to 1 (identical)

---

### Step 2: Map Tasks to Celltypes

**Input:** Decima task metadata

**Output:** Task index → celltype mapping

```python
task_to_celltype = {
    72: {"celltype": "myotome", "timepoint": "16hpf"},
    60: {"celltype": "somite", "timepoint": "16hpf"},
    61: {"celltype": "brain", "timepoint": "16hpf"},
    67: {"celltype": "heart", "timepoint": "16hpf"},
    ...
}
```

---

### Step 3: Compute Off-Target Weights Using DISSIMILARITY

**For each off-target task:**

1. Look up its celltype
2. Look up similarity to target celltype
3. Compute dissimilarity: `dissimilarity = 1 - similarity`
4. Apply power transformation: `weight = dissimilarity^power`

**Code (from implementation):**
```python
def _compute_offtarget_weights(self):
    weights = []
    for offtarget_idx in self.offtarget_task_indices:
        offtarget_celltype = self.task_to_celltype[offtarget_idx]["celltype"]

        # Look up similarity
        sim = self.similarity_matrix.loc[target_celltype, offtarget_celltype]

        # Convert to dissimilarity
        dissimilarity = 1.0 - sim

        # Apply power transformation
        weight = dissimilarity ** self.similarity_power
        weights.append(weight)

    return np.array(weights)
```

**Example (targeting myotome with power=2.0):**

| Off-target | Celltype | Similarity | **Dissimilarity** | Weight (dissim²) |
|------------|----------|------------|-------------------|------------------|
| Task 60 | somite | 0.95 | **0.05** | **0.0025** (low!) |
| Task 61 | brain | 0.50 | **0.50** | **0.2500** (high!) |
| Task 67 | heart | 0.60 | **0.40** | **0.1600** (medium) |

**Key insight:** Brain gets **100x higher weight** than somite (0.2500 / 0.0025)!

This is biologically correct: brain activity is 100x worse than somite activity.

---

### Step 4: Compute Weighted Off-Target Penalty

**Formula:**
```python
weighted_offtarget_mean = sum(weight[i] * activity[i]) / sum(weight[i])
```

This is a **weighted average** of off-target activities.

**Code (from implementation):**
```python
def evaluate(self, predictions):
    # Extract activities
    target_activities = predictions[self.target_task_indices]
    offtarget_activities = predictions[self.offtarget_task_indices]

    # Compute target mean
    target_mean = target_activities.mean()

    # Compute weighted off-target mean
    weighted_sum = np.sum(self.offtarget_weights * offtarget_activities)
    weight_total = np.sum(self.offtarget_weights)
    weighted_offtarget_mean = weighted_sum / weight_total

    # Final score
    score = target_mean - self.lambda_offtarget * weighted_offtarget_mean
    return score
```

---

## Concrete Example

Let's walk through a complete example targeting **myotome**.

### Setup

```python
# Target and off-targets
target_task = 72  # myotome_16hpf
offtarget_tasks = [60, 61, 67]  # somite, brain, heart

# Similarity-weighted loss
loss = SimilarityWeightedLoss(
    target_task_indices=[72],
    offtarget_task_indices=[60, 61, 67],
    similarity_matrix=sim_matrix,
    task_to_celltype=task_mapping,
    lambda_offtarget=1.0,
    similarity_power=2.0  # Quadratic weighting
)
```

### Precomputed Weights

```python
# Similarities (from expression profiles)
sim(myotome, somite) = 0.95
sim(myotome, brain) = 0.50
sim(myotome, heart) = 0.60

# Dissimilarities
dissim(myotome, somite) = 1 - 0.95 = 0.05
dissim(myotome, brain) = 1 - 0.50 = 0.50
dissim(myotome, heart) = 1 - 0.60 = 0.40

# Weights (power=2.0 → quadratic)
weight[somite] = 0.05^2 = 0.0025
weight[brain] = 0.50^2 = 0.2500
weight[heart] = 0.40^2 = 0.1600

# Normalized weights (for interpretation)
total_weight = 0.0025 + 0.2500 + 0.1600 = 0.4125

norm_weight[somite] = 0.0025 / 0.4125 = 0.006  (0.6%)
norm_weight[brain] = 0.2500 / 0.4125 = 0.606   (61%)
norm_weight[heart] = 0.1600 / 0.4125 = 0.388   (39%)
```

**Interpretation:** Brain dominates the penalty (61%), while somite contributes only 0.6%.

**This is biologically correct!**

---

### Scenario 1: Good Sequence (Target High, All Off-Targets Low)

```python
# Model predictions (activity levels)
predictions = {
    72 (myotome): 0.90,  # High target activity ✓
    60 (somite):  0.10,  # Low similar off-target ✓
    61 (brain):   0.10,  # Low dissimilar off-target ✓
    67 (heart):   0.10,  # Low medium off-target ✓
}

# Compute score
target_mean = 0.90

weighted_offtarget_mean = (0.0025*0.10 + 0.2500*0.10 + 0.1600*0.10) / 0.4125
                        = (0.00025 + 0.0250 + 0.0160) / 0.4125
                        = 0.04125 / 0.4125
                        = 0.10

score = target_mean - lambda * weighted_offtarget_mean
      = 0.90 - 1.0 * 0.10
      = 0.80  ← Good score!
```

---

### Scenario 2: Bad Sequence (Dissimilar Off-Target High)

```python
# Model predictions
predictions = {
    72 (myotome): 0.90,  # High target activity ✓
    60 (somite):  0.10,  # Low similar off-target ✓
    61 (brain):   0.80,  # High dissimilar off-target ✗ (VERY BAD!)
    67 (heart):   0.10,  # Low medium off-target ✓
}

# Compute score
target_mean = 0.90

weighted_offtarget_mean = (0.0025*0.10 + 0.2500*0.80 + 0.1600*0.10) / 0.4125
                        = (0.00025 + 0.2000 + 0.0160) / 0.4125
                        = 0.21625 / 0.4125
                        = 0.524

score = target_mean - lambda * weighted_offtarget_mean
      = 0.90 - 1.0 * 0.524
      = 0.376  ← Bad score (brain penalty dominates!)
```

**Key insight:** High brain activity (0.80) causes large penalty because brain has high weight (0.2500).

**This is correct - we really don't want brain activity!**

---

### Scenario 3: Different Bad Sequence (Similar Off-Target High)

```python
# Model predictions
predictions = {
    72 (myotome): 0.90,  # High target activity ✓
    60 (somite):  0.80,  # High similar off-target (less bad!)
    61 (brain):   0.10,  # Low dissimilar off-target ✓
    67 (heart):   0.10,  # Low medium off-target ✓
}

# Compute score
target_mean = 0.90

weighted_offtarget_mean = (0.0025*0.80 + 0.2500*0.10 + 0.1600*0.10) / 0.4125
                        = (0.002 + 0.025 + 0.016) / 0.4125
                        = 0.043 / 0.4125
                        = 0.104

score = target_mean - lambda * weighted_offtarget_mean
      = 0.90 - 1.0 * 0.104
      = 0.796  ← Still good! (somite has low weight)
```

**Key insight:** High somite activity (0.80) causes small penalty because somite has low weight (0.0025).

**This is correct - somite activity is acceptable when targeting myotome!**

---

## Comparison: Simple vs Similarity-Weighted

### Simple Approach (Priority 3)

**Formula:**
```python
score = target_mean - background_mean
```

All off-targets weighted equally.

**Example (Scenario 2 predictions):**
```python
predictions = {
    72 (myotome): 0.90,
    60 (somite):  0.10,
    61 (brain):   0.80,
    67 (heart):   0.10,
}

target_mean = 0.90
background_mean = (0.10 + 0.80 + 0.10) / 3 = 0.333

score_simple = 0.90 - 0.333 = 0.567
```

---

### Dissimilarity-Weighted Approach (Priority 3.5 - FIXED)

**Formula:**
```python
score = target_mean - weighted_background_mean
```

Off-targets weighted by dissimilarity.

**Example (same predictions):**
```python
weighted_background_mean = 0.524  (from Scenario 2)

score_weighted = 0.90 - 0.524 = 0.376
```

---

### Comparison

| Metric | Simple | Dissimilarity-Weighted | Difference |
|--------|--------|------------------------|------------|
| **Background mean** | 0.333 | 0.524 | +0.191 |
| **Score** | 0.567 | 0.376 | -0.191 |

**Why the difference?**

**Simple approach:**
- Treats somite (0.10), brain (0.80), heart (0.10) equally
- Average: (0.10 + 0.80 + 0.10) / 3 = 0.333

**Dissimilarity-weighted approach:**
- Brain (0.80) gets 61% weight (most dissimilar to myotome)
- Heart (0.10) gets 39% weight (medium dissimilarity)
- Somite (0.10) gets 0.6% weight (very similar to myotome)
- Weighted average: 0.006×0.10 + 0.606×0.80 + 0.388×0.10 = 0.524

**Result:** Dissimilarity-weighted gives **worse score** (0.376 vs 0.567) because it correctly recognizes that having high brain activity is very bad when targeting myotome!

---

### Scenario 3 Comparison (High Somite)

**Simple approach:**
```python
predictions = {myotome: 0.90, somite: 0.80, brain: 0.10, heart: 0.10}
background_mean = (0.80 + 0.10 + 0.10) / 3 = 0.333
score_simple = 0.90 - 0.333 = 0.567
```

**Dissimilarity-weighted:**
```python
weighted_background_mean = 0.104  (from Scenario 3)
score_weighted = 0.90 - 0.104 = 0.796
```

**Comparison:**

| Metric | Simple | Dissimilarity-Weighted | Difference |
|--------|--------|------------------------|------------|
| **Background mean** | 0.333 | 0.104 | -0.229 |
| **Score** | 0.567 | 0.796 | +0.229 |

**Why this is better:**
- Simple approach penalizes high somite (0.80) as much as it would penalize brain
- Dissimilarity-weighted barely penalizes somite because it's similar to myotome
- Result: **Better score** (0.796) because the penalty focuses on truly bad off-targets

**Biological correctness:** Having somite activity when targeting myotome is not as bad as having brain activity!

---

## The Biological Hierarchy

### Where Does the Hierarchy Come From?

The hierarchy is **implicit** in the similarity matrix, derived from:

1. **Gene expression profiles** (RNA-seq data)
2. **Biological developmental relationships**
3. **Transcriptional similarity**

**Example hierarchy (derived from similarity):**

```
Mesoderm lineage (high similarity, LOW dissimilarity):
  ├─ myotome (muscle)
  │   ├─ somite (similarity=0.95, dissimilarity=0.05) → LOW penalty weight
  │   └─ adaxial cell (similarity=0.93, dissimilarity=0.07) → LOW penalty weight
  └─ heart (similarity=0.60, dissimilarity=0.40) → MEDIUM penalty weight

Ectoderm lineage (low similarity, HIGH dissimilarity):
  └─ brain (similarity=0.50, dissimilarity=0.50) → HIGH penalty weight
```

**Key point:** Celltypes closer in the **biological hierarchy** have higher similarity (lower dissimilarity), and thus receive **lower penalty weights** when they are off-targets.

**This reflects biological reality:** It's harder (and less critical) to discriminate between developmentally related tissues than between unrelated lineages.

---

## Effect of Similarity Power Parameter

The `similarity_power` parameter controls how much dissimilarity differences are amplified.

### Example: Myotome vs Somite (dissim=0.05) and Brain (dissim=0.50)

| Power | Somite Weight | Brain Weight | Ratio |
|-------|--------------|--------------|-------|
| 0.0 | 1.000 | 1.000 | 1.0x (equal) |
| 0.5 | 0.224 | 0.707 | 3.2x |
| 1.0 | 0.050 | 0.500 | 10.0x |
| 1.5 | 0.011 | 0.354 | 32.0x |
| **2.0** | **0.0025** | **0.250** | **100x** ← default |
| 2.5 | 0.00056 | 0.177 | 316x |
| 3.0 | 0.000125 | 0.125 | 1000x |

**Interpretation:**
- **Low power (0.5-1.0):** Moderate discrimination (10x difference)
- **Medium power (1.5-2.5):** Strong discrimination (100x difference) ← **default**
- **High power (3.0+):** Extreme discrimination (1000x difference)

**Default choice (2.0):** Provides 100x difference between similar and dissimilar tissues.

---

## Optimization Implications

### How This Guides Sequence Design

During iterative sequence optimization (ISM):

1. **Generate mutants** (single nucleotide changes)
2. **Predict activities** for all 304 tasks
3. **Score each mutant** using dissimilarity-weighted loss
4. **Select best mutant**
5. Repeat

**Key behavior:**
- Mutations that **reduce dissimilar off-targets** (brain) are strongly rewarded
- Mutations that **reduce similar off-targets** (somite) are weakly rewarded
- Mutations that **increase target** (myotome) are strongly rewarded

**Expected outcome:**
- Designed enhancer should be **highly specific** to myotome
- Should have **very low activity** in dissimilar tissues (brain, liver)
- May have **moderate activity** in similar tissues (somite, adaxial) - **this is acceptable!**

---

## Summary

### Core Formula

```python
score = target_mean - lambda * weighted_offtarget_mean

weighted_offtarget_mean = sum(w[i] * activity[i]) / sum(w[i])

w[i] = (1 - similarity(target, offtarget[i])) ^ power
     = dissimilarity(target, offtarget[i]) ^ power
```

### Key Insight

**Dissimilar celltypes receive higher penalty weights**

This reflects biological reality:
- ✅ Activity in similar tissues (somite) is acceptable
- ❌ Activity in dissimilar tissues (brain) is very bad

### Weight Calculation Example

Targeting myotome with power=2.0:

| Off-target | Similarity | Dissimilarity | Weight | Penalty Level |
|------------|-----------|---------------|--------|---------------|
| Somite | 0.95 | 0.05 | 0.0025 | Very low ✓ |
| Adaxial | 0.93 | 0.07 | 0.0049 | Very low ✓ |
| Heart | 0.60 | 0.40 | 0.16 | Medium |
| Brain | 0.50 | 0.50 | 0.25 | High ✓ |

**Result:** Brain gets 100x more penalty than somite (biologically correct!)

---

## Code Reference

**Full implementation:**
- File: `src/agenticcre/design/similarity_weighted_loss.py`
- Class: `SimilarityWeightedLoss`
- Key computation (lines 224-230):
  ```python
  dissimilarity = 1.0 - avg_similarity
  weight = dissimilarity ** self.similarity_power
  ```

**Similarity computation:**
- File: `scripts/compute_zebrahub_similarity.py`
- Method: Pearson correlation of pseudobulk expression profiles

**Task mapping:**
- File: `scripts/create_task_celltype_mapping.py`
- Maps 304 Decima tasks to (celltype, timepoint) pairs

---

## Quantitative Evaluation Metrics

To objectively compare the simple (equal off-target penalization) and similarity-weighted (dissimilarity-based penalization) approaches, we use **five complementary metrics** that capture different aspects of enhancer specificity.

### Metric Selection Guide

**For demonstrating optimization improvement:**
- ⭐ **Fold-Change Selectivity (FCS)** - BEST metric for comparing optimization results

**For validating biological logic:**
- ⭐ **Similarity-Activity Correlation** - KEY metric for testing the hypothesis that dissimilarity weighting reduces activity in dissimilar tissues

**For comprehensive evaluation:**
- Use all 5 metrics together for complete picture

---

### Metric 1: Selectivity Index (SI)

**Definition:** Ratio of target activity to mean off-target activity

**Formula:**
```python
SI = target_activity_final / mean(offtarget_activities_final)
```

**Interpretation:**
- Higher SI = better specificity
- SI = 1.0 means target and off-targets have equal activity
- SI = 10.0 means target is 10x more active than average off-target

**Pros:**
- ✅ Simple and intuitive
- ✅ Standard metric in drug design

**Cons:**
- ❌ Doesn't account for starting activity (ignores fold-change improvement)
- ❌ Sensitive to absolute activity levels

**When to use:** Comparing final specificity values when starting sequences are similar

---

### Metric 2: Fold-Change Selectivity (FCS) ⭐ BEST FOR OPTIMIZATION

**Definition:** Ratio of target fold-change to mean off-target fold-change

**Formula:**
```python
target_fold_change = target_final / target_initial
offtarget_fold_changes = [offtarget_final[i] / offtarget_initial[i] for i in offtargets]

FCS = target_fold_change / mean(offtarget_fold_changes)
```

**Interpretation:**
- Higher FCS = better optimization
- FCS > 1.0 means target improved more than off-targets
- FCS = 10.0 means target fold-change is 10x larger than average off-target fold-change

**Pros:**
- ✅ Accounts for optimization improvement (not just final values)
- ✅ Robust to starting sequence differences
- ✅ **BEST metric for claiming "approach X optimized better than approach Y"**

**Cons:**
- ❌ Requires both initial and final activities
- ❌ Can be unstable if initial activities are very low

**When to use:** Comparing optimization methods starting from same sequence

**Example Result:**
```
Muscle Enhancer Design (myotome target, 9 off-target celltypes):
  Simple approach:        FCS = 3.10
  Similarity-weighted:    FCS = 3.14
  Improvement:            +1.1%
```

---

### Metric 3: Similarity-Weighted Specificity Score (SWSS)

**Definition:** Dissimilarity-weighted difference between target and off-target activities

**Formula:**
```python
weight[i] = (1 - similarity(target_celltype, offtarget_celltype[i])) ^ power

weighted_offtarget_mean = sum(weight[i] * offtarget_activity[i]) / sum(weight[i])

SWSS = target_activity_final - weighted_offtarget_mean
```

**Interpretation:**
- Higher SWSS = better dissimilarity-weighted specificity
- Positive SWSS means target exceeds weighted off-target mean
- Weights dissimilar off-targets more heavily (e.g., brain gets 100x weight vs somite when targeting myotome)

**Pros:**
- ✅ Biologically informed (uses celltype similarity)
- ✅ Matches the dissimilarity-weighted loss objective
- ✅ Penalizes dissimilar off-targets appropriately

**Cons:**
- ❌ Requires celltype similarity data
- ❌ Less interpretable than SI or FCS
- ❌ Value depends on similarity_power parameter

**When to use:** Evaluating designs when celltype similarity is known and biologically relevant

**Example Result:**
```
Muscle Enhancer Design (power=2.0):
  Simple approach:        SWSS = 5.33
  Similarity-weighted:    SWSS = 5.31
  Difference:             -0.5%
```

---

### Metric 4: Similarity-Activity Correlation ⭐ KEY BIOLOGICAL VALIDATION

**Definition:** Pearson correlation between celltype similarity to target and final activity levels

**Formula:**
```python
similarities = [similarity(target_celltype, offtarget_celltype[i]) for i in offtargets]
activities = [offtarget_activity_final[i] for i in offtargets]

r, p = pearson_correlation(similarities, activities)
```

**Interpretation:**
- **Positive correlation (r > 0):** Similar celltypes have higher activity ✓ EXPECTED
- **Negative correlation (r < 0):** Dissimilar celltypes have higher activity ✗ BAD
- **Zero correlation (r ≈ 0):** No relationship (may indicate insufficient data)

**Biological Hypothesis:**
If dissimilarity-weighted optimization works correctly, we expect:
- Higher activity in similar tissues (e.g., somite when targeting myotome)
- Lower activity in dissimilar tissues (e.g., brain when targeting myotome)
- **Result:** Positive correlation between similarity and activity

**Pros:**
- ✅ Tests the biological logic directly
- ✅ Validates that dissimilarity weighting achieves intended effect
- ✅ Provides statistical significance (p-value)

**Cons:**
- ❌ Requires comprehensive celltype coverage
- ❌ May have low power with only 9-14 celltypes
- ❌ Can be confounded by missing celltype data

**When to use:** Validating that dissimilarity-weighted approach produces biologically sensible patterns

**Current Limitation:**
⚠️ With only 9 celltypes and limited similarity diversity in current data, this metric may show r ≈ 0 even when dissimilarity weighting is working. Future work should include all 25+ Zebrahub celltypes for better statistical power.

**Example Result:**
```
Muscle Enhancer Design (9 celltypes):
  Simple approach:        r = 0.000 (p = 1.000)
  Similarity-weighted:    r = 0.000 (p = 1.000)
  Interpretation:         Insufficient data - need more celltypes for meaningful correlation
```

---

### Metric 5: Dissimilar Off-Target Suppression Ratio

**Definition:** Activity ratio for specific dissimilar off-target celltype

**Formula:**
```python
# Choose dissimilar off-target (e.g., brain when targeting myotome)
brain_activity_simple = brain_final_simple
brain_activity_weighted = brain_final_weighted

ratio = brain_activity_weighted / brain_activity_simple
```

**Interpretation:**
- **Ratio < 1.0:** Better suppression in similarity-weighted approach ✓
- **Ratio = 1.0:** No difference
- **Ratio > 1.0:** Worse suppression in similarity-weighted approach ✗

**Pros:**
- ✅ Simple and interpretable
- ✅ Focuses on biologically critical off-target (e.g., brain)
- ✅ Easy to explain to experimentalists

**Cons:**
- ❌ Only compares single off-target (not comprehensive)
- ❌ Cherry-picking risk if not prespecified
- ❌ May be confounded by stochastic optimization

**When to use:** Highlighting specific dissimilar off-target as key example

**Example Result:**
```
Brain Suppression (myotome target):
  Brain activity (simple):            0.8885
  Brain activity (similarity-weighted): 0.8926
  Ratio:                              1.005
  Interpretation:                     Minimal difference (nearly identical)
```

---

### Summary Table: Muscle Enhancer Design Results

| Metric | Simple | Sim-Weighted | Change | Better? |
|--------|--------|--------------|--------|---------|
| **SI** (Selectivity Index) | 3.62 | 3.61 | -0.1% | ✗ |
| **FCS** (Fold-Change Selectivity) | 3.10 | 3.14 | **+1.1%** | ✓ |
| **SWSS** (Similarity-Weighted Score) | 5.33 | 5.31 | -0.5% | ✗ |
| **Correlation** (r) | 0.000 | 0.000 | - | ? |
| **Brain Suppression** (ratio) | 1.000 | 1.005 | +0.5% | ✗ |

**Result:** Similarity-weighted approach performs better on **1/5 metrics** (FCS).

---

### Interpretation: Why Both Approaches Converged

For the muscle enhancer design task, both approaches produced nearly identical sequences (activities differ by < 0.001), suggesting:

1. **Strong global optimum:** The optimization landscape has a dominant peak that both methods found
2. **Simple task:** Myotome is already quite distinct from most off-targets
3. **Limited similarity diversity:** Current celltype panel (9 celltypes) may not span enough developmental relationships

**When would dissimilarity weighting help more?**
- Targeting celltypes with **many similar off-targets** (e.g., designing for one neuron subtype with 10+ other neuron types as off-targets)
- Tasks where **similar tissue activity is acceptable** but dissimilar activity is critical to suppress
- Comprehensive celltype coverage (25+ celltypes spanning all major lineages)

---

### Recommendations by Use Case

| Claim | Best Metric(s) | Threshold |
|-------|---------------|-----------|
| "Optimization improved specificity" | **FCS** | FCS > 1.0 |
| "Designed enhancer is highly specific" | **SI** | SI > 5.0 |
| "Dissimilarity weighting works biologically" | **Correlation** | r > 0.3, p < 0.05 |
| "Suppressed critical off-target (brain)" | **Brain Ratio** | Ratio < 1.0 |
| "Comprehensive specificity evaluation" | **All 5 metrics** | Report all |

---

### Computing Metrics

Metrics can be computed using the provided script:

```bash
python scripts/compute_specificity_metrics.py \
  --simple-csv reports/muscle_promoters_decima_zf/celltype_trajectories_per_round.csv \
  --weighted-csv reports/muscle_promoters_similarity_weighted/celltype_trajectories_per_round.csv \
  --target-celltype myotome \
  --similarity-matrix data/similarities/expression_pearson.csv \
  --output-summary reports/specificity_metrics_summary.txt \
  --output-plot reports/figures/specificity_metrics_comparison.png
```

**Outputs:**
- `reports/specificity_metrics_summary.txt` - Text report with all metrics
- `reports/figures/specificity_metrics_comparison.png` - 6-panel comparison figure

**See also:** [`../design/LOSS_FUNCTIONS.md`](../design/LOSS_FUNCTIONS.md) for brief metrics overview and cross-references

---

## Future Enhancements

### 1. Task-Specific Dissimilarities

Compute 304×304 dissimilarity matrix (celltype+timepoint combinations):

```python
# Current: 14×14 (broad celltypes)
dissimilarity_matrix.shape  # (14, 14)

# Future: 304×304 (task-specific)
task_specific_dissimilarity.shape  # (304, 304)
```

This would provide finer-grained discrimination between:
- myotome_16hpf vs myotome_19hpf
- somite_16hpf vs somite_19hpf

---

### 2. Multi-Modal Dissimilarity

Combine expression, accessibility, and TF motifs:

```python
dissimilarity_total = (w_expr * dissim_expr +
                      w_atac * dissim_atac +
                      w_motif * dissim_motif)
```

---

### 3. Adaptive Power Parameter

Automatically tune power during optimization:

```python
loss = AdaptiveSimilarityLoss(
    initial_power=2.0,
    max_power=3.0,
    adaptation_rate=0.1
)
```

---

## Questions?

For more details, see:
- [`../design/LOSS_FUNCTIONS.md`](../design/LOSS_FUNCTIONS.md) - Comprehensive loss function guide
- [`../archive/priority3.5_completion.md`](../archive/priority3.5_completion.md) - Implementation report
- `src/agenticcre/design/similarity_weighted_loss.py` - Source code

## See Also: Alternative Reward Function Designs

The similarity-weighted approach described here uses **continuous similarity weighting**. For alternative approaches that use **discrete tissue groupings** and **hierarchical structures**, see:

### Validated Tissue Groupings
- **[`CELLTYPE_TISSUE_GROUPING_VALIDATION.md`](CELLTYPE_TISSUE_GROUPING_VALIDATION.md)** - Biological validation of 14 zebrafish tissue groups based on ZFIN ontology and developmental biology
- **`data/celltype_tissue_groups_refined.json`** - Machine-readable tissue grouping structure with germ layers and developmental origins

### Advanced Reward Function Designs
- **[`../design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md`](../design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md)** - Comprehensive exploration of reward function alternatives:
  - **Section 3.1.3**: Threshold-based clustering using validated tissue groups (discrete similar/dissimilar sets)
  - **Section 4.4**: Hierarchical penalty structures leveraging developmental hierarchy (germ layer → tissue → celltype)
  - **Appendix A**: Complete reference for all 14 tissue groups with examples

### Practical Usage Examples
- **`examples/tissue_grouping_reward_functions.py`** - Working code examples demonstrating:
  - `threshold_based_reward()` - Binary similar/dissimilar classification using tissue groups
  - `hierarchical_reward()` - Distance-based penalties using developmental hierarchy
  - `germ_layer_aware_reward()` - Germ layer-specific penalization
  - `fine_grained_mesoderm_reward()` - Mesodermal subdivision awareness (paraxial vs lateral plate)

### When to Use Each Approach

**Use Similarity-Weighted (this document)** when:
- ✅ You want continuous, gradual penalties based on expression similarity
- ✅ Targeting specific celltypes with nuanced off-target relationships
- ✅ Working with novel celltypes not in standard tissue groupings

**Use Tissue Grouping-Based (REWARD_FUNCTION_DESIGN_DEEP_DIVE)** when:
- ✅ You want biologically interpretable, ontology-grounded groupings
- ✅ Designing broad tissue-specific enhancers (e.g., "muscle-specific")
- ✅ Leveraging known developmental relationships (e.g., cardiac ≠ skeletal muscle)
- ✅ Implementing tiered/hierarchical optimization strategies
