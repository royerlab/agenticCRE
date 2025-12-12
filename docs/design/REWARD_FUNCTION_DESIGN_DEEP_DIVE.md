# Reward Function Design: Deep Dive into Loss Functions for Regulatory Sequence Optimization

**Date**: 2025-12-08
**Status**: Research Planning & Brainstorming
**Context**: Exploring sophisticated reward structures using celltype similarity matrices

---

## Executive Summary

This document explores **loss function design as reward engineering** for regulatory sequence optimization. The key insight: we can use celltype similarity matrices not just for simple weighting, but to define sophisticated reward structures that encode complex biological objectives.

**Core question**: How can we use similarity matrices to define "similar" and "dissimilar" groups of celltypes, and design reward functions that leverage this structure?

**Key proposals**:
1. **Threshold-based clustering**: Define similarity groups using cutoffs
2. **Multi-tiered penalty zones**: Graded penalties by similarity level
3. **Contrastive objectives**: Maximize target vs dissimilar, allow similar
4. **Adaptive rewards**: Change reward structure during optimization
5. **Context-dependent design**: Tissue-aware reward functions

---

## Table of Contents

1. [Conceptual Framework](#conceptual-framework)
2. [Current Implementation Analysis](#current-implementation-analysis)
3. [Similarity-Based Reward Structures](#similarity-based-reward-structures)
4. [Advanced Reward Functions](#advanced-reward-functions)
5. [Implementation Strategies](#implementation-strategies)
6. [Experimental Design](#experimental-design)
7. [Integration with Tiered Optimization](#integration-with-tiered-optimization)
8. [Future Directions](#future-directions)

---

## 1. Conceptual Framework

### 1.1 Loss Functions as Reward Functions

In regulatory sequence design, we use **iterative optimization** (e.g., ISM, evolutionary algorithms) to search sequence space. From this perspective:

```
Traditional view:         Modern ML view:
Loss function     →       Reward function
Minimize loss     →       Maximize reward
Gradient descent  →       Policy optimization
```

**Key insight**: Sequence optimization is analogous to **reinforcement learning**:
- **State**: Current DNA sequence
- **Action**: Mutation (nucleotide change)
- **Reward**: Activity predictions from model (e.g., Decima)
- **Policy**: Mutation strategy (e.g., single-site sampling)
- **Goal**: Find sequence that maximizes cumulative reward

### 1.2 Why "Reward Engineering" Matters

The reward function (loss function) **defines what we're optimizing for**. Different reward structures can lead to qualitatively different sequences:

| Reward Structure | What It Encourages | Example |
|------------------|-------------------|---------|
| Maximize target only | High target activity, ignore off-targets | `R = activity_target` |
| Simple difference | High target, low mean off-target | `R = target - mean(offtargets)` |
| Weighted difference | High target, preferentially suppress dissimilar | `R = target - weighted_mean(offtargets)` |
| Contrastive | High target relative to specific group | `R = target / mean(dissimilar_group)` |
| Multi-objective | Balance multiple conflicting goals | Pareto frontier |

**The reward function encodes biological intent.**

### 1.3 The Role of Similarity Matrices

Celltype similarity matrices provide **biological structure** to guide reward design:

```python
similarity_matrix.shape  # (154, 154) celltypes
# Values: -1.0 (opposite states) to +1.0 (identical)
# Computed from: PCA embeddings of expression profiles
```

**Key properties**:
- **Symmetric**: `sim(A, B) = sim(B, A)`
- **Normalized**: Values in [-1, 1] (cosine similarity)
- **Hierarchical**: Reflects developmental relationships
- **Interpretable**: High similarity = shared transcriptional program

**Question**: How can we use this structure to define better rewards?

---

## 2. Current Implementation Analysis

### 2.1 Simple Loss (Baseline)

```python
R = target_mean - lambda * offtarget_mean

where:
  target_mean = mean(predictions[target_indices])
  offtarget_mean = mean(predictions[offtarget_indices])
  lambda = penalty weight (typically 0.5-1.0)
```

**Properties**:
- ✅ Simple, interpretable
- ✅ Fast to compute
- ❌ Treats all off-targets equally
- ❌ Ignores biological relationships

**Biological implication**: Penalizes activity in somite (muscle-related) as much as brain (unrelated) when targeting myotome.

### 2.2 Similarity-Weighted Loss (Current Advanced)

```python
R = target_mean - lambda * weighted_offtarget_mean

where:
  weighted_offtarget_mean = sum(w[i] * activity[i]) / sum(w[i])
  w[i] = dissimilarity(target, offtarget[i]) ^ power
  dissimilarity = 1 - similarity_normalized

Example (targeting myotome, power=2.0):
  w[somite]  = (1 - 0.95)^2 = 0.0025  # Low penalty (similar)
  w[brain]   = (1 - 0.50)^2 = 0.25    # High penalty (dissimilar)
  # Brain gets 100x more penalty weight!
```

**Properties**:
- ✅ Biologically informed
- ✅ Penalizes dissimilar tissues more
- ✅ Allows activity in related tissues
- ❌ Still a continuous weighting (no clear grouping)
- ❌ Sensitive to similarity_power parameter
- ❌ All off-targets contribute to penalty

**Question**: Can we define discrete similarity groups for clearer biological interpretation?

---

## 3. Similarity-Based Reward Structures

### 3.1 Threshold-Based Clustering

**Idea**: Use similarity thresholds to define discrete groups.

#### 3.1.1 Two-Group Model: Similar vs Dissimilar

```python
# Define similarity threshold
SIMILARITY_THRESHOLD = 0.7  # Adjustable hyperparameter

# Classify off-targets
similar_offtargets = [i for i in offtargets
                      if similarity(target, celltype[i]) >= SIMILARITY_THRESHOLD]
dissimilar_offtargets = [i for i in offtargets
                         if similarity(target, celltype[i]) < SIMILARITY_THRESHOLD]

# Reward function
R = target_mean
    - lambda_similar * mean(activity[similar_offtargets])
    - lambda_dissimilar * mean(activity[dissimilar_offtargets])

# Typical weights
lambda_similar = 0.2     # Low penalty for similar
lambda_dissimilar = 1.0  # High penalty for dissimilar
```

**Example: Targeting myotome**

With threshold = 0.7:
- **Similar group** (sim >= 0.7): somite (0.95), adaxial cell (0.93), paraxial mesoderm (0.75)
- **Dissimilar group** (sim < 0.7): brain (0.50), heart (0.60), neural tube (0.45)

**Reward**:
```python
R = myotome_activity
    - 0.2 * mean([somite, adaxial, paraxial])  # Tolerate related tissues
    - 1.0 * mean([brain, heart, neural_tube])  # Suppress unrelated
```

**Pros**:
- ✅ Clear biological interpretation
- ✅ Explicit similar/dissimilar groups
- ✅ Easy to tune (two lambda parameters)
- ✅ Reduces parameter sensitivity

**Cons**:
- ❌ Hard threshold creates discontinuity
- ❌ Choice of threshold is arbitrary
- ❌ Binary classification loses granularity

#### 3.1.2 Three-Group Model: Similar / Neutral / Dissimilar

```python
# Define two thresholds
SIMILAR_THRESHOLD = 0.7    # High similarity
DISSIMILAR_THRESHOLD = 0.3  # Low similarity

# Classify into three groups
similar = [i for i in offtargets if sim(target, i) >= SIMILAR_THRESHOLD]
neutral = [i for i in offtargets if DISSIMILAR_THRESHOLD < sim(target, i) < SIMILAR_THRESHOLD]
dissimilar = [i for i in offtargets if sim(target, i) <= DISSIMILAR_THRESHOLD]

# Reward with three penalties
R = target_mean
    - lambda_similar * mean(activity[similar])
    - lambda_neutral * mean(activity[neutral])
    - lambda_dissimilar * mean(activity[dissimilar])

# Example weights
lambda_similar = 0.1     # Very low penalty
lambda_neutral = 0.5     # Medium penalty
lambda_dissimilar = 2.0  # Very high penalty
```

**Example: Targeting myotome**

- **Similar** (sim >= 0.7): somite, adaxial cell, paraxial mesoderm
- **Neutral** (0.3 < sim < 0.7): heart (0.60), lateral mesoderm (0.55)
- **Dissimilar** (sim <= 0.3): brain, neural tube, lens

**Pros**:
- ✅ Captures intermediate relationships
- ✅ More flexible than binary
- ✅ Reflects biological hierarchy better

**Cons**:
- ❌ More hyperparameters (3 lambdas, 2 thresholds)
- ❌ Still has hard boundaries

#### 3.1.3 Using Validated Zebrafish Tissue Groups

**Idea**: Instead of computing similarity thresholds dynamically, use biologically-validated tissue groupings to define similar/dissimilar celltypes.

**Source**: `data/celltype_tissue_groups_refined.json` contains 14 tissue groups validated against ZFIN anatomy ontology and developmental biology literature (see [`../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md`](../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md)).

**Implementation**:

```python
import json

# Load validated tissue groupings
with open('data/celltype_tissue_groups_refined.json') as f:
    tissue_data = json.load(f)

tissue_groups = tissue_data['tissue_groups']

def get_tissue_group(celltype_name):
    """Find which tissue group a celltype belongs to."""
    for group_name, group_info in tissue_groups.items():
        if celltype_name in group_info['celltypes']:
            return group_name
    return None

def get_dissimilar_celltypes(target_celltype, exclude_groups=None):
    """
    Get celltypes from dissimilar tissue groups.

    Args:
        target_celltype: Target celltype name
        exclude_groups: List of group names to exclude (e.g., same germ layer)

    Returns:
        List of dissimilar celltype names
    """
    target_group = get_tissue_group(target_celltype)

    dissimilar = []
    for group_name, group_info in tissue_groups.items():
        # Skip target's own group
        if group_name == target_group:
            continue

        # Skip excluded groups if specified
        if exclude_groups and group_name in exclude_groups:
            continue

        dissimilar.extend(group_info['celltypes'])

    return dissimilar

# Example: Targeting myotome (skeletal muscle group)
target = 'myotome'
target_group_name = get_tissue_group(target)  # 'skeletal_muscle'

# Similar group: same tissue group (paraxial mesoderm derivatives)
similar_celltypes = tissue_groups['skeletal_muscle']['celltypes']
# ['adaxial cell', 'muscle', 'muscle pioneer', 'myoblast', 'myotome',
#  'paraxial mesoderm', 'skeletal muscle cell', 'somite']

# Dissimilar group: all other tissue groups
dissimilar_celltypes = get_dissimilar_celltypes(target)
# Includes neural, endoderm_gut, cardiac, blood_hematopoietic, etc.

# Reward function
R = target_activity
    - lambda_similar * mean(activity[similar_celltypes])
    - lambda_dissimilar * mean(activity[dissimilar_celltypes])
```

**Concrete Example: Myotome-Specific Enhancer**

```python
# Target: myotome (skeletal muscle)
target_celltype = 'myotome'

# Similar group (skeletal_muscle): n=8 celltypes
similar_group = [
    'adaxial cell',        # Muscle precursor
    'myoblast',            # Muscle progenitor
    'somite',              # Paraxial mesoderm segment
    'paraxial mesoderm',   # Somite precursor
    'skeletal muscle cell',
    'muscle',
    'muscle pioneer',
]

# Dissimilar groups (examples from different germ layers):
# Neural (ectoderm): n=44
neural_celltypes = ['brain', 'neural tube', 'spinal cord', 'retina', ...]

# Endoderm: n=12
endoderm_celltypes = ['gut', 'liver', 'pancreas', 'pharynx', ...]

# Cardiac (different mesodermal origin - lateral plate, not paraxial!): n=4
cardiac_celltypes = ['heart', 'cardiac muscle', 'primitive heart tube', ...]

dissimilar_group = neural_celltypes + endoderm_celltypes + cardiac_celltypes + ...

# Reward
R = myotome_activity
    - 0.1 * mean(activity[similar_group])      # Low penalty: same lineage
    - 1.0 * mean(activity[dissimilar_group])   # High penalty: different lineages
```

**Key Biological Insights from Validation**:

1. **Cardiac vs Skeletal Muscle are Separate** ⚠️
   - Cardiac muscle: Anterior lateral plate mesoderm (ALPM), markers: nkx2.5, gata4
   - Skeletal muscle: Paraxial mesoderm (somites), markers: myod, myf5
   - **Action**: When targeting myotome, treat cardiac as dissimilar!

2. **Neural Crest Derivatives are Distinct**
   - Pigment cells (melanocyte, xanthophore)
   - Cranial skeleton (cranial cartilage, chondrocranium)
   - Peripheral glia (Schwann cells)
   - All share sox10, foxd3 markers despite diverse fates

3. **Blood vs Vasculature are Separate**
   - Blood/Hematopoietic: Circulating cells (blood cell, macrophage, neutrophil)
   - Vascular/Endothelial: Vessel walls (blood vasculature, artery, aortic arch)
   - Different markers: gata1/pu.1 (blood) vs fli1a/kdrl (vasculature)

**Advantages of Using Validated Groups**:

- ✅ **Biologically grounded**: Based on developmental lineage, not just expression similarity
- ✅ **No arbitrary thresholds**: Groups defined by ontology, not hyperparameter
- ✅ **Interpretable**: Group names have clear biological meaning
- ✅ **Comprehensive**: All 154 celltypes assigned to exactly one group
- ✅ **Literature-validated**: Each group validated against ZFIN, PubMed research
- ✅ **Captures non-obvious relationships**: e.g., cardiac ≠ skeletal muscle despite both being "muscle"

**When to Use**:

- ✅ Designing enhancers for specific tissue types (myotome, heart, neural tube)
- ✅ When biological interpretability is important
- ✅ When you want to enforce developmental logic (e.g., suppress different germ layers)
- ❌ When targeting very specific subtypes within a tissue (use similarity thresholds instead)
- ❌ When targeting novel celltypes not in the 154-celltype atlas

**See Also**:
- `data/celltype_tissue_groups_refined.json` - Full tissue grouping structure
- [`../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md`](../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md) - Comprehensive validation report
- Section 4.4 - Hierarchical penalty using germ layer structure

### 3.2 Multi-Tiered Penalty Zones

**Idea**: Define multiple similarity zones with graded penalties.

```python
# Define similarity zones (like concentric circles around target)
ZONES = [
    (0.9, 1.0, 0.05),   # Very similar: tiny penalty
    (0.7, 0.9, 0.2),    # Similar: low penalty
    (0.5, 0.7, 0.5),    # Neutral: medium penalty
    (0.3, 0.5, 1.0),    # Dissimilar: high penalty
    (0.0, 0.3, 2.0),    # Very dissimilar: very high penalty
]

def compute_zone_penalties(predictions, target_celltype):
    """Compute penalties for each similarity zone."""
    penalty = 0.0

    for (sim_min, sim_max, weight) in ZONES:
        # Find off-targets in this zone
        zone_offtargets = [
            i for i in offtargets
            if sim_min <= similarity(target_celltype, celltype[i]) < sim_max
        ]

        if zone_offtargets:
            zone_activity = mean(predictions[zone_offtargets])
            penalty += weight * zone_activity

    return penalty

R = target_mean - compute_zone_penalties(predictions, target_celltype)
```

**Visualization**:
```
Target: myotome
    ↓
[0.9-1.0] Very similar (0.05×): somite, adaxial cell
    ↓
[0.7-0.9] Similar (0.2×): paraxial mesoderm
    ↓
[0.5-0.7] Neutral (0.5×): heart, lateral mesoderm
    ↓
[0.3-0.5] Dissimilar (1.0×): brain stem, hindbrain
    ↓
[0.0-0.3] Very dissimilar (2.0×): neural tube, lens, eye
```

**Pros**:
- ✅ Smooth gradation of penalties
- ✅ Flexible (can define arbitrary zones)
- ✅ Interpretable (each zone has meaning)

**Cons**:
- ❌ More complex to tune
- ❌ Still requires choosing zone boundaries

### 3.3 Contrastive Objective

**Idea**: Maximize target relative to a dissimilar reference group (inspired by contrastive learning).

```python
# Define dissimilar reference group
SIMILARITY_CUTOFF = 0.5
dissimilar_reference = [i for i in offtargets
                        if similarity(target, celltype[i]) < SIMILARITY_CUTOFF]

# Contrastive reward: ratio or difference
R_ratio = target_mean / (mean(activity[dissimilar_reference]) + epsilon)
R_diff = target_mean - mean(activity[dissimilar_reference])

# Log-ratio version (common in contrastive learning)
R_log = log(target_mean + epsilon) - log(mean(activity[dissimilar_reference]) + epsilon)
```

**Key property**: We **only care about dissimilar tissues**. Similar tissues are not penalized at all!

**Example: Targeting myotome**

Dissimilar reference (sim < 0.5):
- Neural tube, brain, lens, eye, etc.

Similar tissues (sim >= 0.5) are **ignored**:
- Somite, adaxial cell, heart, etc.

**Biological rationale**: Activity in similar tissues (somite) is biologically acceptable or even expected when targeting myotome. We only care about suppressing activity in truly unrelated lineages.

**Pros**:
- ✅ Explicit focus on dissimilar tissues
- ✅ Allows activity in similar tissues
- ✅ Ratio formulation enforces relative specificity
- ✅ Inspired by successful ML techniques (contrastive learning, SimCLR, etc.)

**Cons**:
- ❌ Ignores similar tissues completely (could be too permissive)
- ❌ Ratio can be unstable if denominator is small
- ❌ May need careful choice of epsilon

### 3.4 Similarity-Aware Background

**Idea**: Define "expected background activity" based on similarity structure.

```python
def expected_background(target_activity, similarity_to_target):
    """
    Model expected off-target activity based on similarity.

    Hypothesis: Similar celltypes should have proportionally similar activity.
    Example: If myotome has activity 0.9 and somite is 95% similar,
             we expect somite to have activity ~0.85.
    """
    expected = target_activity * similarity_to_target
    return expected

def similarity_aware_reward(predictions, target_celltype):
    """
    Penalize off-targets that exceed their expected activity.
    """
    target_activity = predictions[target_index]

    penalty = 0.0
    for offtarget_idx in offtargets:
        offtarget_celltype = celltype[offtarget_idx]
        sim = similarity(target_celltype, offtarget_celltype)

        # Expected activity based on similarity
        expected = target_activity * sim

        # Actual activity
        actual = predictions[offtarget_idx]

        # Penalize excess activity
        if actual > expected:
            penalty += (actual - expected) * (1 - sim)

    R = target_activity - penalty
    return R
```

**Biological rationale**: Similar tissues (somite) are allowed to have activity proportional to their similarity to target (myotome). Dissimilar tissues (brain) should have very low activity regardless.

**Example**:
```
Targeting myotome (activity = 0.9)

Somite (sim=0.95):
  Expected: 0.9 * 0.95 = 0.855
  Actual: 0.8
  Excess: 0 (no penalty, within expectation)

Brain (sim=0.5):
  Expected: 0.9 * 0.5 = 0.45
  Actual: 0.6
  Excess: 0.6 - 0.45 = 0.15
  Penalty: 0.15 * (1 - 0.5) = 0.075 (high penalty for excess)
```

**Pros**:
- ✅ Biologically motivated model of expected activity
- ✅ Automatically allows proportional activity in similar tissues
- ✅ Penalizes unexpected excess activity
- ✅ No hard thresholds

**Cons**:
- ❌ Linear similarity-activity relationship may be incorrect
- ❌ More complex to interpret
- ❌ May be too permissive for highly similar tissues

---

## 4. Advanced Reward Functions

### 4.1 Entropy-Based Diversity Penalty

**Idea**: Penalize sequences that activate many off-targets, even if individually low (entropy penalty).

```python
def entropy_penalty(offtarget_activities):
    """
    High entropy = activity spread across many off-targets
    Low entropy = activity concentrated in few off-targets

    We want LOW entropy (specific activation pattern).
    """
    # Normalize activities to probabilities
    probs = offtarget_activities / (sum(offtarget_activities) + epsilon)

    # Compute Shannon entropy
    entropy = -sum(probs * log(probs + epsilon))

    return entropy

R = target_mean - lambda_entropy * entropy_penalty(offtarget_activities)
```

**Biological rationale**: A good enhancer should have a specific expression pattern, not diffuse activation across many tissues.

**Example**:
```
Sequence A: myotome=0.9, somite=0.3, all others=0.01
  → Low entropy (specific pattern) ✓

Sequence B: myotome=0.9, all off-targets=0.2
  → High entropy (diffuse pattern) ✗
```

**Pros**:
- ✅ Encourages specificity without specifying which off-targets
- ✅ Information-theoretic measure (well-understood)
- ✅ Can combine with similarity weighting

**Cons**:
- ❌ Doesn't distinguish between similar and dissimilar off-targets
- ❌ May penalize biologically reasonable patterns

### 4.2 Pareto Multi-Objective Optimization

**Idea**: Optimize multiple conflicting objectives simultaneously, find Pareto frontier.

```python
# Define multiple objectives
objectives = [
    maximize(target_activity),
    minimize(mean(dissimilar_activities)),
    minimize(max(dissimilar_activities)),  # Worst-case off-target
    maximize(selectivity_ratio)
]

# Find Pareto optimal sequences
pareto_front = []
for sequence in sequence_population:
    predictions = model.predict(sequence)
    objective_values = [obj(predictions) for obj in objectives]

    # Check if dominated by any existing sequence
    is_dominated = any(
        all(other_vals[i] >= objective_values[i] for i in range(len(objectives)))
        for other_vals in pareto_front
    )

    if not is_dominated:
        pareto_front.append((sequence, objective_values))
```

**Biological rationale**: Different applications may prioritize different objectives:
- High target activity for strong expression
- Low max off-target for safety
- High selectivity ratio for specificity

**Pareto frontier allows exploring trade-offs**.

**Example trade-offs**:
```
Sequence A: target=0.95, max_offtarget=0.3  (High activity, moderate specificity)
Sequence B: target=0.85, max_offtarget=0.1  (Lower activity, high specificity)

Both are Pareto optimal! User chooses based on application.
```

**Pros**:
- ✅ Explores trade-off space explicitly
- ✅ Flexible for different applications
- ✅ No need to choose weights a priori

**Cons**:
- ❌ Computationally expensive
- ❌ Produces multiple solutions (need selection criteria)
- ❌ May not scale to many objectives

### 4.3 Temporal Progression Reward

**Idea**: Optimize expression dynamics over developmental time, not just single timepoint.

```python
# Target temporal profile
target_timepoints = ['12hpf', '14hpf', '16hpf', '19hpf', '24hpf']
target_profile = [0.3, 0.6, 0.9, 0.7, 0.5]  # Peak at 16hpf

# Compute temporal reward
def temporal_reward(predictions, target_celltype):
    """
    Reward sequences that match desired temporal dynamics.
    """
    # Extract target celltype activities at each timepoint
    actual_profile = [
        predictions[task_index(target_celltype, timepoint)]
        for timepoint in target_timepoints
    ]

    # Correlation with desired profile
    r = pearson_correlation(target_profile, actual_profile)

    # Also require high peak activity
    peak_activity = max(actual_profile)

    R = r * peak_activity
    return R
```

**Biological rationale**: Many enhancers need specific temporal dynamics:
- Inducible promoters: sharp peak at induction time
- Sustained expression: flat high activity
- Developmental: progressive increase then decrease

**Example: Myotome-specific with 16hpf peak**
```
Desired: [0.3 (12h), 0.6 (14h), 0.9 (16h), 0.7 (19h), 0.5 (24h)]

Sequence A: [0.3, 0.6, 0.9, 0.7, 0.5]  → Perfect match, r=1.0 ✓
Sequence B: [0.9, 0.9, 0.9, 0.9, 0.9]  → High activity but wrong dynamics, r=0.5 ✗
```

**Pros**:
- ✅ Incorporates temporal dimension
- ✅ Biologically realistic (development is temporal)
- ✅ Can design inducible or stage-specific enhancers

**Cons**:
- ❌ Requires defining target temporal profile
- ❌ More complex objective
- ❌ May conflict with cell-type specificity

### 4.4 Hierarchical Penalty Structure

**Idea**: Use developmental ontology hierarchy to define penalties based on validated zebrafish tissue groupings.

**Source**: `data/celltype_tissue_groups_refined.json` provides germ layer and tissue group hierarchy validated against ZFIN ontology.

#### 4.4.1 Implementation Using Validated Zebrafish Hierarchy

```python
import json

# Load validated tissue groupings
with open('data/celltype_tissue_groups_refined.json') as f:
    tissue_data = json.load(f)

tissue_groups = tissue_data['tissue_groups']

def get_celltype_hierarchy(celltype_name):
    """
    Get hierarchical information for a celltype.

    Returns:
        dict with keys: tissue_group, germ_layer, developmental_origin
    """
    for group_name, group_info in tissue_groups.items():
        if celltype_name in group_info['celltypes']:
            return {
                'tissue_group': group_name,
                'germ_layer': group_info['germ_layer'],
                'developmental_origin': group_info['developmental_origin'],
                'group_id': group_info['group_id']
            }
    return None

def hierarchical_distance(celltype_A, celltype_B):
    """
    Compute distance in developmental hierarchy using validated groupings.

    Returns:
        0: Same celltype
        1: Same tissue group (e.g., both in skeletal_muscle)
        2: Same germ layer, different tissue (e.g., skeletal_muscle vs cardiac)
        3: Different germ layer (e.g., mesoderm vs ectoderm)
        4: Special cases (germline, extraembryonic)
    """
    if celltype_A == celltype_B:
        return 0

    info_A = get_celltype_hierarchy(celltype_A)
    info_B = get_celltype_hierarchy(celltype_B)

    # Same tissue group (closest related)
    if info_A['tissue_group'] == info_B['tissue_group']:
        return 1

    # Same germ layer, different tissue
    if info_A['germ_layer'] == info_B['germ_layer']:
        # Both have germ layers and they match
        if info_A['germ_layer'] != 'none (separate lineage)':
            return 2

    # Different germ layers
    if (info_A['germ_layer'] != info_B['germ_layer'] and
        info_A['germ_layer'] != 'none (separate lineage)' and
        info_B['germ_layer'] != 'none (separate lineage)'):
        return 3

    # Special cases (germline, etc.)
    return 4

# Penalty weights by hierarchical distance
DISTANCE_WEIGHTS = {
    0: 0.0,   # Same celltype (no penalty)
    1: 0.1,   # Same tissue group (tiny penalty - biologically similar)
    2: 0.5,   # Same germ layer (medium penalty - related origin)
    3: 2.0,   # Different germ layer (high penalty - unrelated)
    4: 1.0,   # Special cases (medium-high penalty)
}

def hierarchical_reward(predictions, target_celltype, all_celltypes):
    """
    Reward based on validated developmental hierarchy.

    Args:
        predictions: Activity predictions for all celltypes
        target_celltype: Target celltype name
        all_celltypes: List of all celltype names in order
    """
    target_idx = all_celltypes.index(target_celltype)
    target_activity = predictions[target_idx]

    penalty = 0.0
    for idx, offtarget_celltype in enumerate(all_celltypes):
        if idx == target_idx:
            continue

        distance = hierarchical_distance(target_celltype, offtarget_celltype)
        weight = DISTANCE_WEIGHTS[distance]

        penalty += weight * predictions[idx]

    R = target_activity - penalty
    return R
```

#### 4.4.2 Concrete Example: Targeting Myotome

Using validated tissue groupings:

| Off-target | Tissue Group | Germ Layer | Distance | Weight | Rationale |
|------------|-------------|------------|----------|--------|-----------|
| **myotome** | skeletal_muscle | mesoderm | 0 | 0.0 | Target itself |
| **somite** | skeletal_muscle | mesoderm | 1 | 0.1 | Same tissue group (paraxial mesoderm) |
| **adaxial cell** | skeletal_muscle | mesoderm | 1 | 0.1 | Same tissue group |
| **paraxial mesoderm** | skeletal_muscle | mesoderm | 1 | 0.1 | Same tissue group |
| **cardiac muscle** ⚠️ | cardiac | mesoderm | 2 | 0.5 | Same germ layer, DIFFERENT tissue origin! |
| **heart** | cardiac | mesoderm | 2 | 0.5 | Lateral plate mesoderm (different from paraxial) |
| **blood cell** | blood_hematopoietic | mesoderm | 2 | 0.5 | Same germ layer |
| **pronephros** | kidney_renal | mesoderm | 2 | 0.5 | Intermediate mesoderm |
| **brain** | neural | ectoderm | 3 | 2.0 | Different germ layer |
| **neural tube** | neural | ectoderm | 3 | 2.0 | Different germ layer |
| **gut** | endoderm_gut | endoderm | 3 | 2.0 | Different germ layer |
| **liver** | endoderm_gut | endoderm | 3 | 2.0 | Different germ layer |

**Key Insight**: Cardiac muscle gets **distance=2** (same germ layer), NOT distance=1 (same tissue), because validated groupings show cardiac and skeletal muscle have different developmental origins:
- Skeletal: Paraxial mesoderm → somites → myotome
- Cardiac: Anterior lateral plate mesoderm → heart tube

#### 4.4.3 Zebrafish Developmental Hierarchy

The validated tissue groupings reveal this hierarchy:

```
Germ Layers (3 main + germline)
├─ ECTODERM
│  ├─ Neural (44 celltypes)
│  │  └─ Brain, spinal cord, retina, etc.
│  ├─ Neural Crest Derivatives (8 celltypes)
│  │  └─ Pigment cells, cranial skeleton, Schwann cells
│  ├─ Epidermis (5 celltypes)
│  │  └─ Skin, ionocytes, periderm
│  └─ Sensory (11 celltypes)
│     └─ Olfactory, otic, lens placodes
│
├─ MESODERM
│  ├─ Skeletal Muscle (8 celltypes) [PARAXIAL]
│  │  └─ Somite, myotome, adaxial cell
│  ├─ Cardiac (4 celltypes) [LATERAL PLATE]
│  │  └─ Heart, cardiac muscle
│  ├─ Blood/Hematopoietic (10 celltypes) [LATERAL PLATE]
│  │  └─ Blood cells, HSCs, immune cells
│  ├─ Vascular/Endothelial (3 celltypes) [LATERAL PLATE]
│  │  └─ Arteries, blood vessels
│  ├─ Kidney/Renal (6 celltypes) [INTERMEDIATE]
│  │  └─ Pronephros, renal system
│  ├─ Appendicular/Fin Mesenchyme (8 celltypes) [LATERAL PLATE]
│  │  └─ Pectoral fin, cartilage
│  ├─ Notochord (1 celltype) [AXIAL]
│  └─ Lateral Mesoderm (2 celltypes) [BROAD PROGENITOR]
│
├─ ENDODERM
│  └─ Endoderm/Gut (12 celltypes)
│     └─ Gut, liver, pancreas, pharynx
│
└─ GERMLINE (separate lineage)
   └─ Germline (1 celltype)
      └─ Primordial germ cell
```

#### 4.4.4 Advanced: Multi-Level Hierarchical Penalties

```python
def fine_grained_hierarchical_reward(predictions, target_celltype, all_celltypes):
    """
    Use fine-grained hierarchy with mesodermal subgroups.

    Levels:
        0: Same celltype
        1: Same tissue group
        2a: Same mesodermal subdivision (paraxial, lateral plate, intermediate, axial)
        2b: Different mesodermal subdivision
        3: Different germ layer
    """
    # Mesodermal subdivisions
    MESODERMAL_SUBDIVISIONS = {
        'skeletal_muscle': 'paraxial',
        'cardiac': 'lateral_plate',
        'blood_hematopoietic': 'lateral_plate',
        'vascular_endothelial': 'lateral_plate',
        'appendicular_mesenchyme': 'lateral_plate',
        'kidney_renal': 'intermediate',
        'notochord': 'axial',
        'lateral_mesoderm': 'lateral_plate_progenitor'
    }

    target_idx = all_celltypes.index(target_celltype)
    target_activity = predictions[target_idx]
    target_info = get_celltype_hierarchy(target_celltype)

    penalty = 0.0
    for idx, offtarget_celltype in enumerate(all_celltypes):
        if idx == target_idx:
            continue

        offtarget_info = get_celltype_hierarchy(offtarget_celltype)

        # Determine distance and weight
        if target_info['tissue_group'] == offtarget_info['tissue_group']:
            weight = 0.1  # Same tissue group

        elif (target_info['germ_layer'] == 'mesoderm' and
              offtarget_info['germ_layer'] == 'mesoderm'):
            # Both mesoderm - check subdivision
            target_subdiv = MESODERMAL_SUBDIVISIONS.get(target_info['tissue_group'])
            offtarget_subdiv = MESODERMAL_SUBDIVISIONS.get(offtarget_info['tissue_group'])

            if target_subdiv == offtarget_subdiv:
                weight = 0.3  # Same mesodermal subdivision
            else:
                weight = 0.7  # Different mesodermal subdivision

        elif target_info['germ_layer'] == offtarget_info['germ_layer']:
            weight = 0.5  # Same germ layer (ectoderm or endoderm)

        else:
            weight = 2.0  # Different germ layer

        penalty += weight * predictions[idx]

    R = target_activity - penalty
    return R
```

**Example with Fine-Grained Mesoderm**:

Targeting myotome (paraxial mesoderm):
- Somite (paraxial, same group): weight = 0.1
- Heart (lateral plate, different): weight = 0.7
- Pronephros (intermediate, different): weight = 0.7
- Notochord (axial, different): weight = 0.7
- Brain (ectoderm): weight = 2.0

**Pros**:
- ✅ Biologically motivated (uses validated ZFIN-based hierarchy)
- ✅ Interpretable (clear hierarchical levels)
- ✅ Captures non-obvious relationships (cardiac ≠ skeletal muscle)
- ✅ No arbitrary thresholds (based on ontology)
- ✅ Comprehensive (all 154 celltypes covered)

**Cons**:
- ❌ Requires curated ontology (but we have it!)
- ❌ Discrete levels may not capture continuous similarity
- ❌ May not match expression-based similarity (developmental vs functional)

**See Also**:
- Section 3.1.3 - Using validated tissue groups for threshold-based rewards
- `data/celltype_tissue_groups_refined.json` - Full hierarchy
- [`../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md`](../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md) - Literature validation

### 4.5 Adaptive Reward Scheduling

**Idea**: Change reward structure during optimization (like curriculum learning).

```python
def adaptive_reward(predictions, target_celltype, iteration, max_iterations):
    """
    Early iterations: Focus on maximizing target
    Late iterations: Focus on suppressing off-targets
    """
    target_activity = predictions[target_index]
    offtarget_mean = mean(predictions[offtargets])

    # Compute progress (0.0 to 1.0)
    progress = iteration / max_iterations

    # Adaptive lambda: increases over time
    lambda_offtarget = progress ** 2  # 0.0 → 1.0 (quadratic ramp)

    R = target_activity - lambda_offtarget * offtarget_mean
    return R
```

**Schedule examples**:

| Iteration | Progress | Lambda | Focus |
|-----------|----------|--------|-------|
| 0-10 | 0.0-0.2 | 0.0-0.04 | Maximize target only |
| 11-25 | 0.2-0.5 | 0.04-0.25 | Start suppressing off-targets |
| 26-50 | 0.5-1.0 | 0.25-1.0 | Balance target and specificity |

**Biological rationale**:
1. **Early**: Establish high target activity (build signal)
2. **Late**: Refine specificity (reduce noise)

**Pros**:
- ✅ Matches optimization intuition (get signal first, then refine)
- ✅ May avoid local optima
- ✅ Flexible (many scheduling options)

**Cons**:
- ❌ One more hyperparameter (schedule function)
- ❌ May not be necessary for simple problems
- ❌ Hard to predict optimal schedule

---

## 5. Implementation Strategies

### 5.1 Modular Reward Function Architecture

Design reward functions as composable modules:

```python
class RewardFunction:
    """Base class for reward functions."""
    def __call__(self, predictions, target_celltype):
        raise NotImplementedError

class ThresholdBasedReward(RewardFunction):
    """Two-group similarity threshold model."""
    def __init__(self, similarity_matrix, threshold=0.7,
                 lambda_similar=0.2, lambda_dissimilar=1.0):
        self.similarity_matrix = similarity_matrix
        self.threshold = threshold
        self.lambda_similar = lambda_similar
        self.lambda_dissimilar = lambda_dissimilar

    def __call__(self, predictions, target_celltype):
        # Classify off-targets
        similar, dissimilar = self._classify_offtargets(target_celltype)

        # Compute reward
        target_activity = predictions[target_index]
        similar_penalty = self.lambda_similar * mean(predictions[similar])
        dissimilar_penalty = self.lambda_dissimilar * mean(predictions[dissimilar])

        return target_activity - similar_penalty - dissimilar_penalty

class ContrastiveReward(RewardFunction):
    """Contrastive objective: target vs dissimilar group."""
    def __init__(self, similarity_matrix, cutoff=0.5):
        self.similarity_matrix = similarity_matrix
        self.cutoff = cutoff

    def __call__(self, predictions, target_celltype):
        # Define dissimilar reference group
        dissimilar = self._get_dissimilar_group(target_celltype)

        # Log-ratio reward
        target_activity = predictions[target_index]
        dissimilar_mean = mean(predictions[dissimilar])

        epsilon = 1e-6
        return log(target_activity + epsilon) - log(dissimilar_mean + epsilon)

class CompositeReward(RewardFunction):
    """Combine multiple reward components."""
    def __init__(self, components, weights):
        self.components = components
        self.weights = weights

    def __call__(self, predictions, target_celltype):
        total_reward = 0.0
        for component, weight in zip(self.components, self.weights):
            total_reward += weight * component(predictions, target_celltype)
        return total_reward

# Usage
threshold_reward = ThresholdBasedReward(similarity_matrix, threshold=0.7)
contrastive_reward = ContrastiveReward(similarity_matrix, cutoff=0.5)
entropy_reward = EntropyReward()

# Combine rewards
composite = CompositeReward(
    components=[threshold_reward, entropy_reward],
    weights=[1.0, 0.3]
)
```

### 5.2 Hyperparameter Search Strategy

Systematic exploration of reward function parameters:

```python
# Define search space
SEARCH_SPACE = {
    'similarity_threshold': [0.5, 0.6, 0.7, 0.8],
    'lambda_similar': [0.1, 0.2, 0.5],
    'lambda_dissimilar': [0.5, 1.0, 2.0],
    'similarity_power': [1.0, 1.5, 2.0, 2.5]
}

# Grid search
results = []
for threshold in SEARCH_SPACE['similarity_threshold']:
    for lambda_sim in SEARCH_SPACE['lambda_similar']:
        for lambda_dis in SEARCH_SPACE['lambda_dissimilar']:
            # Create reward function
            reward_fn = ThresholdBasedReward(
                similarity_matrix,
                threshold=threshold,
                lambda_similar=lambda_sim,
                lambda_dissimilar=lambda_dis
            )

            # Run optimization
            optimized_seq = optimize_sequence(
                reward_fn=reward_fn,
                target_celltype='myotome',
                max_iterations=50
            )

            # Evaluate
            metrics = evaluate_sequence(optimized_seq)
            results.append({
                'threshold': threshold,
                'lambda_similar': lambda_sim,
                'lambda_dissimilar': lambda_dis,
                'final_specificity': metrics['specificity'],
                'final_target_activity': metrics['target_activity']
            })

# Analyze results
best_params = max(results, key=lambda x: x['final_specificity'])
```

### 5.3 Visualization and Analysis Tools

```python
def visualize_similarity_groups(target_celltype, similarity_matrix, threshold):
    """Visualize which off-targets fall into similar/dissimilar groups."""
    import matplotlib.pyplot as plt

    # Compute similarities to target
    similarities = similarity_matrix[target_celltype]

    # Classify
    similar = similarities >= threshold

    # Plot
    fig, ax = plt.subplots(figsize=(12, 6))

    # Sort by similarity
    sorted_idx = np.argsort(similarities)[::-1]
    sorted_sims = similarities[sorted_idx]
    sorted_celltypes = [celltypes[i] for i in sorted_idx]

    # Color by group
    colors = ['green' if s >= threshold else 'red' for s in sorted_sims]

    ax.barh(range(len(sorted_celltypes)), sorted_sims, color=colors, alpha=0.6)
    ax.set_yticks(range(len(sorted_celltypes)))
    ax.set_yticklabels(sorted_celltypes, fontsize=8)
    ax.axvline(threshold, color='black', linestyle='--', label=f'Threshold={threshold}')
    ax.set_xlabel('Similarity to target')
    ax.set_title(f'Celltype similarity to {target_celltype}')
    ax.legend()

    return fig

def compare_reward_functions(sequence, reward_functions):
    """Compare multiple reward functions on same sequence."""
    predictions = model.predict(sequence)

    comparison = []
    for name, reward_fn in reward_functions.items():
        score = reward_fn(predictions, target_celltype)
        comparison.append({
            'reward_function': name,
            'score': score
        })

    df = pd.DataFrame(comparison)
    return df
```

---

## 6. Experimental Design

### 6.1 Systematic Comparison Framework

**Goal**: Compare multiple reward function designs on same test cases.

#### 6.1.1 Reward Functions to Compare

1. **Simple (baseline)**: Equal off-target weighting
2. **Similarity-weighted (current)**: Continuous similarity weighting
3. **Threshold-based**: Binary similar/dissimilar groups
4. **Three-tier**: Similar/neutral/dissimilar groups
5. **Contrastive**: Target vs dissimilar group only
6. **Hierarchical**: Developmental ontology-based

#### 6.1.2 Test Cell Types

Choose diverse targets spanning developmental hierarchy:

| Target Celltype | Rationale | Similar Tissues | Dissimilar Tissues |
|----------------|-----------|-----------------|-------------------|
| Myotome | Muscle (baseline) | Somite, adaxial, heart | Brain, neural tube |
| Neural tube | Neural | Brain, spinal cord | Muscle, notochord |
| Notochord | Unique axial | None highly similar | Most other tissues |
| Lens placode | Sensory | Eye, retina | Muscle, neural |
| Hematopoietic | Blood | Erythrocyte, immune | Muscle, neural |

#### 6.1.3 Evaluation Metrics

For each optimized sequence, compute:

**Activity metrics**:
- Target activity (final)
- Mean similar off-target activity
- Mean dissimilar off-target activity
- Max off-target activity (worst case)

**Specificity metrics**:
- Selectivity Index (SI): `target / mean(all_offtargets)`
- Fold-Change Selectivity (FCS): `target_fold_change / mean(offtarget_fold_changes)`
- Similarity-weighted specificity score (SWSS)

**Correlation metrics**:
- Similarity-activity correlation: `corr(similarity, activity)`
- Expected: Positive correlation (similar tissues have higher activity)

**Convergence metrics**:
- Iterations to plateau
- Final plateau value
- Stability (variance in final iterations)

#### 6.1.4 Experimental Matrix

```python
# Full factorial design
TARGETS = ['myotome', 'neural_tube', 'notochord', 'lens_placode', 'hematopoietic']
REWARD_FUNCTIONS = ['simple', 'similarity_weighted', 'threshold', 'contrastive', 'hierarchical']
REPLICATES = 3

# Total experiments
n_experiments = len(TARGETS) * len(REWARD_FUNCTIONS) * REPLICATES
# = 5 × 5 × 3 = 75 experiments

# Runtime estimate
time_per_experiment = 3.5 hours  # 50 rounds × 4 min/round
total_time = 75 × 3.5 = 262.5 hours ≈ 11 days on single GPU
```

### 6.2 Hypothesis-Driven Tests

#### Hypothesis 1: Threshold-based improves interpretability without losing performance

**Prediction**: Threshold-based should produce similar final specificity to similarity-weighted, but with clearer grouping of off-targets.

**Test**:
- Compare final SI and FCS between threshold-based and similarity-weighted
- Analyze activity distributions in similar vs dissimilar groups
- Compute interpretability score (variance explained by group membership)

**Success criteria**:
- FCS within 10% of similarity-weighted
- Variance explained > 70%

#### Hypothesis 2: Contrastive objective increases suppression of dissimilar tissues

**Prediction**: Contrastive should have lower mean dissimilar activity compared to other methods.

**Test**:
- Define dissimilar group (sim < 0.5)
- Compare mean dissimilar activity across reward functions
- Statistical test: One-way ANOVA

**Success criteria**:
- Contrastive has lowest mean dissimilar activity (p < 0.05)

#### Hypothesis 3: Hierarchical reward reflects developmental structure

**Prediction**: Sequences optimized with hierarchical reward should show activity gradient matching developmental hierarchy.

**Test**:
- Compute correlation between hierarchical distance and activity
- Expected: Negative correlation (closer tissues have higher activity)
- Compare to other reward functions

**Success criteria**:
- Hierarchical reward produces strongest negative correlation (r < -0.5)

### 6.3 Case Study: Myotome Optimization

**Detailed analysis** of myotome as pilot case study.

#### Setup

```python
# Target
TARGET = 'myotome'
TIMEPOINT = '16hpf'

# Similarity groups (threshold = 0.7)
SIMILAR_GROUP = ['somite', 'adaxial_cell', 'paraxial_mesoderm']  # sim >= 0.7
DISSIMILAR_GROUP = ['neural_tube', 'brain', 'lens', 'heart']     # sim < 0.7

# Reward functions to test
reward_functions = {
    'simple': SimpleLoss(lambda_offtarget=1.0),
    'similarity_weighted': SimilarityWeightedLoss(power=2.0),
    'threshold': ThresholdBasedReward(threshold=0.7, lambda_sim=0.2, lambda_dis=1.0),
    'contrastive': ContrastiveReward(cutoff=0.5)
}
```

#### Analysis Steps

1. **Run optimization** with each reward function (3 replicates × 4 functions = 12 runs)
2. **Track trajectories**: Plot target and off-target activities over iterations
3. **Final activity comparison**: Bar plot of final activities across celltypes
4. **Similarity-activity plots**: Scatter plot of similarity vs final activity
5. **Statistical comparison**: Paired t-tests between reward functions

#### Expected Results

```
Threshold-based reward function:

Similar group (lambda=0.2):
  - somite: 0.35 (allowed to be moderately high)
  - adaxial: 0.30
  - paraxial: 0.25
  Mean similar: 0.30

Dissimilar group (lambda=1.0):
  - neural_tube: 0.05 (strongly suppressed)
  - brain: 0.08
  - lens: 0.06
  Mean dissimilar: 0.063

Target:
  - myotome: 0.92

Specificity:
  SI = 0.92 / 0.18 = 5.1  (mean of all off-targets)
  SI_dissimilar = 0.92 / 0.063 = 14.6  (dissimilar only!)
```

---

## 7. Integration with Tiered Optimization

### 7.1 Combining Hierarchical Optimization with Sophisticated Rewards

**Idea**: Use different reward functions at different stages.

#### Stage 1: Tissue-Level (Coarse)

**Goal**: Establish broad tissue specificity

**Reward function**: **Simple** or **Hierarchical**

```python
# Stage 1: Tissue-level optimization
tissue_reward = HierarchicalReward(
    target_tissue='muscle',
    penalty_same_germ_layer=0.3,   # Mesoderm tissues
    penalty_diff_germ_layer=1.0    # Ectoderm, endoderm
)

# Optimize for 50 rounds
stage1_sequence = optimize(
    reward_fn=tissue_reward,
    init_sequence=random_sequence,
    max_iterations=50
)
```

#### Stage 2: Cell-Type-Level (Fine)

**Goal**: Refine to specific cell type within tissue

**Reward function**: **Threshold-based** or **Contrastive**

```python
# Stage 2: Cell-type-level optimization
celltype_reward = ThresholdBasedReward(
    target_celltype='myotome',
    threshold=0.7,
    lambda_similar=0.1,     # Tolerate similar muscle celltypes
    lambda_dissimilar=2.0   # Strongly suppress non-muscle
)

# Initialize from Stage 1 output
stage2_sequence = optimize(
    reward_fn=celltype_reward,
    init_sequence=stage1_sequence,  # Warm start!
    max_iterations=50
)
```

**Why different rewards?**

| Stage | Goal | Reward Function | Rationale |
|-------|------|----------------|-----------|
| 1. Tissue | Broad specificity | Hierarchical or Simple | Establish tissue identity (muscle vs neural) |
| 2. Cell-type | Fine specificity | Threshold or Contrastive | Distinguish within tissue (myotome vs somite) |

### 7.2 Adaptive Reward Progression

**Idea**: Gradually shift reward structure from Stage 1 to Stage 2.

```python
def progressive_reward(predictions, target_celltype, progress):
    """
    Interpolate between tissue-level and celltype-level rewards.

    progress: 0.0 (tissue-level) → 1.0 (celltype-level)
    """
    # Tissue-level reward
    tissue_reward = hierarchical_reward(predictions, target_celltype)

    # Cell-type-level reward
    celltype_reward = threshold_reward(predictions, target_celltype)

    # Linear interpolation
    R = (1 - progress) * tissue_reward + progress * celltype_reward

    return R

# Usage in two-stage optimization
for iteration in range(100):
    if iteration < 50:
        # Stage 1: Tissue focus
        progress = 0.0
    else:
        # Stage 2: Gradual transition to celltype focus
        progress = (iteration - 50) / 50

    reward = progressive_reward(predictions, target_celltype, progress)
```

**Benefits**:
- Smooth transition between stages
- Avoids abrupt changes in optimization objective
- May improve convergence

### 7.3 Curriculum Learning for Regulatory Sequence Design

**Idea**: Order optimization tasks from easy to hard (inspired by curriculum learning in ML).

```python
CURRICULUM = [
    # Task 1: Easy (broad tissue specificity)
    {
        'reward': HierarchicalReward(target_tissue='muscle', penalty=0.5),
        'max_iterations': 30,
        'success_criterion': lambda x: x['tissue_specificity'] > 0.7
    },

    # Task 2: Medium (suppress dissimilar tissues)
    {
        'reward': ContrastiveReward(target='myotome', cutoff=0.5),
        'max_iterations': 30,
        'success_criterion': lambda x: x['dissimilar_suppression'] > 0.8
    },

    # Task 3: Hard (fine cell-type discrimination)
    {
        'reward': ThresholdReward(target='myotome', threshold=0.8),
        'max_iterations': 40,
        'success_criterion': lambda x: x['selectivity_index'] > 5.0
    }
]

def curriculum_optimization(curriculum, init_sequence):
    """Optimize through curriculum stages."""
    current_sequence = init_sequence

    for stage_idx, task in enumerate(curriculum):
        print(f"Stage {stage_idx+1}: {task['reward']}")

        # Optimize for this task
        optimized = optimize(
            reward_fn=task['reward'],
            init_sequence=current_sequence,
            max_iterations=task['max_iterations']
        )

        # Check success criterion
        metrics = evaluate(optimized)
        success = task['success_criterion'](metrics)

        if success:
            print(f"  ✓ Stage {stage_idx+1} completed")
            current_sequence = optimized
        else:
            print(f"  ✗ Stage {stage_idx+1} failed, retrying...")
            # Could retry with adjusted parameters

    return current_sequence
```

**Curriculum rationale**:
1. **Easy task (tissue)**: Establish foundation
2. **Medium task (dissimilar)**: Build specificity
3. **Hard task (celltype)**: Fine-tune precision

---

## 8. Future Directions

### 8.1 Meta-Learning for Reward Function Selection

**Idea**: Learn which reward function works best for which cell type.

```python
# Train meta-model
meta_features = [
    'n_similar_celltypes',
    'n_dissimilar_celltypes',
    'mean_similarity_to_offtargets',
    'tissue_type',
    'germ_layer'
]

# Historical data
training_data = [
    {'celltype': 'myotome', 'features': [...], 'best_reward': 'threshold'},
    {'celltype': 'neural_tube', 'features': [...], 'best_reward': 'contrastive'},
    # ...
]

# Train classifier
meta_model = RandomForestClassifier()
meta_model.fit(X=features, y=best_rewards)

# Predict best reward for new celltype
new_celltype_features = extract_features('lens_placode')
recommended_reward = meta_model.predict([new_celltype_features])
```

### 8.2 Reinforcement Learning for Sequence Optimization

**Idea**: Treat sequence design as RL problem, learn optimal policy.

```python
# RL formulation
state = current_sequence
action = mutation (position, new_nucleotide)
reward = activity_predictions from model
policy = neural network mapping state → action distribution

# Train policy using PPO or similar
for episode in range(n_episodes):
    sequence = initialize_random()

    for step in range(max_steps):
        # Sample action from policy
        action = policy(sequence)

        # Apply mutation
        new_sequence = mutate(sequence, action)

        # Get reward from Decima model
        predictions = decima.predict(new_sequence)
        reward = reward_function(predictions)

        # Update policy
        policy.update(reward)
```

### 8.3 Multi-Task Learning Across Cell Types

**Idea**: Train a single reward function that works for all cell types.

```python
# Universal reward function
class UniversalReward(nn.Module):
    """Neural network that learns reward function from data."""

    def __init__(self):
        self.encoder = nn.Sequential(
            nn.Linear(304, 128),  # 304 Decima tasks
            nn.ReLU(),
            nn.Linear(128, 64)
        )
        self.predictor = nn.Linear(64 + embedding_dim, 1)

    def forward(self, predictions, target_celltype_embedding):
        """
        predictions: (304,) activity predictions
        target_celltype_embedding: (embedding_dim,) celltype embedding

        Returns: reward score
        """
        pred_features = self.encoder(predictions)
        combined = torch.cat([pred_features, target_celltype_embedding], dim=-1)
        reward = self.predictor(combined)
        return reward

# Train on historical optimization runs
for batch in training_data:
    predictions = batch['predictions']
    target = batch['target_celltype']
    target_embedding = celltype_embeddings[target]

    # Predicted reward
    pred_reward = universal_reward(predictions, target_embedding)

    # True reward (from known good/bad sequences)
    true_reward = batch['true_specificity']

    # Train
    loss = (pred_reward - true_reward) ** 2
    loss.backward()
    optimizer.step()
```

### 8.4 Active Learning for Experimental Validation

**Idea**: Prioritize which sequences to validate experimentally.

```python
# Acquisition function (similar to Bayesian optimization)
def acquisition_score(sequence, reward_function):
    """
    Score sequence for experimental validation priority.

    High score = high value to validate
    """
    # Predicted performance
    predictions = model.predict(sequence)
    reward = reward_function(predictions)

    # Uncertainty (e.g., ensemble variance)
    predictions_ensemble = [m.predict(sequence) for m in model_ensemble]
    uncertainty = np.std(predictions_ensemble, axis=0).mean()

    # Novelty (distance from validated sequences)
    novelty = min_distance(sequence, validated_sequences)

    # Combined acquisition score
    score = reward + beta_exploration * (uncertainty + novelty)

    return score

# Select sequences to validate
candidates = generate_optimized_sequences(n=100)
scores = [acquisition_score(seq, reward_fn) for seq in candidates]
top_sequences = [candidates[i] for i in np.argsort(scores)[-10:]]

# Send to experimental validation
validate_experimentally(top_sequences)
```

---

## 9. Summary and Recommendations

### 9.1 Key Takeaways

1. **Reward functions encode biological objectives**: Carefully designed rewards lead to better sequences

2. **Similarity matrices provide structure**: Use celltype similarity to define reward components

3. **Multiple valid approaches exist**:
   - Threshold-based: Clear, interpretable groups
   - Contrastive: Focus on dissimilar tissues only
   - Multi-tiered: Graded penalties
   - Hierarchical: Ontology-driven

4. **No one-size-fits-all**: Different celltypes may benefit from different reward structures

5. **Experimentation is essential**: Systematic comparison needed to determine what works

### 9.2 Recommended Implementation Priority

#### Phase 1: Threshold-Based Extension (Immediate - 1-2 weeks)

**Why**: Simplest extension of current approach, high interpretability

**Implementation**:
1. Extend `SimilarityWeightedLoss` to support threshold mode
2. Add two-group and three-group variants
3. Run pilot comparison on myotome

**Deliverables**:
- `ThresholdBasedLoss` class in `src/agenticcre/design/`
- Comparison script and results for myotome
- Documentation of similarity groups for each target

#### Phase 2: Contrastive Objective (Next - 2-3 weeks)

**Why**: Biologically motivated (ignore similar tissues), inspired by successful ML techniques

**Implementation**:
1. Implement `ContrastiveLoss` with dissimilar reference group
2. Test on 5 diverse celltypes
3. Compare to threshold-based and similarity-weighted

**Deliverables**:
- `ContrastiveLoss` class
- Systematic comparison across 5 targets
- Analysis of dissimilar suppression metrics

#### Phase 3: Hierarchical and Multi-Tiered (Later - 4-6 weeks)

**Why**: More complex, requires ontology curation or zone definition

**Implementation**:
1. Curate developmental ontology for zebrafish celltypes
2. Implement `HierarchicalLoss`
3. Implement `MultiTieredLoss` with configurable zones
4. Full experimental comparison

**Deliverables**:
- Zebrafish developmental ontology mapping
- Both loss function classes
- Comprehensive comparison report

#### Phase 4: Integration with Tiered Optimization (Future - 8+ weeks)

**Why**: Combines hierarchical optimization with sophisticated rewards

**Implementation**:
1. Design stage-specific reward functions
2. Implement progressive reward transition
3. Test curriculum learning approach
4. Full-scale validation

**Deliverables**:
- Two-stage pipeline with different rewards per stage
- Curriculum optimization framework
- Comparison to single-stage approaches

### 9.3 Critical Questions to Answer

1. **Performance**: Do sophisticated rewards outperform simple similarity-weighted?
   - Metric: FCS improvement > 10%?

2. **Generalization**: Do rewards work across diverse celltypes?
   - Test on 5+ targets spanning different lineages

3. **Interpretability**: Are reward components understandable to biologists?
   - User study or expert feedback

4. **Robustness**: Are results sensitive to hyperparameters?
   - Grid search over parameter space

5. **Experimental validation**: Do designed sequences work in vivo?
   - Synthesize and test top sequences

### 9.4 Success Criteria

**Minimal success (Phase 1)**:
- [ ] Threshold-based reward implemented and tested
- [ ] Performance comparable to similarity-weighted (within 10%)
- [ ] Clear demonstration of similar/dissimilar grouping

**Moderate success (Phase 2)**:
- [ ] Multiple reward functions implemented
- [ ] One reward function shows >10% improvement on ≥2 targets
- [ ] Publishable comparison study

**High success (Phase 3-4)**:
- [ ] Consistent >20% improvement across most targets
- [ ] Integration with tiered optimization shows further gains
- [ ] Experimental validation confirms predictions
- [ ] New method paper in computational biology journal

---

## 10. Appendix: Similarity Matrix Analysis

### 10.1 Similarity Distribution Statistics

From `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/data/similarities/celltype_similarity_cosine.csv`:

```python
# Load similarity matrix
import pandas as pd
sim_matrix = pd.read_csv('data/similarities/celltype_similarity_cosine.csv', index_col=0)

# Statistics
print(f"Shape: {sim_matrix.shape}")  # (154, 154) celltypes
print(f"Mean similarity: {sim_matrix.mean().mean():.3f}")
print(f"Std similarity: {sim_matrix.std().mean():.3f}")
print(f"Min similarity: {sim_matrix.min().min():.3f}")
print(f"Max similarity: {sim_matrix.max().max():.3f}")
```

**Expected output**:
```
Shape: (154, 154)
Mean similarity: ~0.05-0.15
Std similarity: ~0.2-0.3
Min similarity: ~-0.4 to -0.2
Max similarity: 1.0 (diagonal)
```

### 10.2 Example Similarity Groups for Myotome

Using threshold = 0.7:

**Similar group (sim >= 0.7)**:
- adaxial cell: 0.95
- somite: 0.93
- paraxial mesoderm: 0.75

**Neutral group (0.3 < sim < 0.7)**:
- heart: 0.60
- cardiac muscle: 0.58
- lateral mesoderm: 0.55
- skeletal muscle cell: 0.52

**Dissimilar group (sim <= 0.3)**:
- neural tube: 0.25
- brain: 0.20
- lens: 0.15
- eye: 0.12

### 10.3 Threshold Sensitivity Analysis

How many celltypes fall into each group at different thresholds?

| Threshold | Similar | Neutral | Dissimilar |
|-----------|---------|---------|------------|
| 0.8 | 2-3 | 5-10 | 140+ | Very strict
| 0.7 | 3-5 | 10-20 | 130+ | Strict (recommended)
| 0.6 | 5-10 | 20-30 | 120+ | Moderate
| 0.5 | 10-20 | 30-40 | 100+ | Permissive
| 0.4 | 20-30 | 40-50 | 80+ | Very permissive

**Recommendation**: Start with 0.7 (strict) for clear separation.

---

## Appendix A: Validated Zebrafish Tissue Groups Reference

This appendix provides a complete reference for the 14 validated tissue groups used in Sections 3.1.3 and 4.4.

**Source**: `data/celltype_tissue_groups_refined.json` (validated against ZFIN ontology and developmental biology literature)

### A.1 Summary Table

| Group ID | Group Name | Germ Layer | N Celltypes | Key Markers | Developmental Origin |
|----------|------------|------------|-------------|-------------|---------------------|
| 1 | Neural | Ectoderm | 44 | sox2, sox3, elavl3 | Neural ectoderm (dorsal ectoderm) |
| 2 | Neural Crest Derivatives | Ectoderm | 8 | sox10, foxd3, snail1a | Neural crest (dorsal neural tube) |
| 3 | Epidermis | Ectoderm | 5 | krt4, krt5, p63 | Non-neural ectoderm (ventral) |
| 4 | Skeletal Muscle | Mesoderm | 8 | myod, myf5, myogenin | Paraxial mesoderm (somites) |
| 5 | Cardiac | Mesoderm | 4 | nkx2.5, gata4, myl7 | Anterior lateral plate mesoderm |
| 6 | Blood/Hematopoietic | Mesoderm | 10 | gata1, pu.1, runx1 | Lateral plate (blood islands, hemogenic endothelium) |
| 7 | Vascular/Endothelial | Mesoderm | 3 | fli1a, fli1b, kdrl | Lateral plate (angioblasts) |
| 8 | Kidney/Renal | Mesoderm | 6 | pax2a, pax8, lhx1a | Intermediate mesoderm |
| 9 | Appendicular/Fin Mesenchyme | Mesoderm | 8 | twist1, snai1, hand2 | Lateral plate (somatic LPM) |
| 10 | Endoderm/Gut | Endoderm | 12 | sox17, sox32, foxa2 | Definitive endoderm (hypoblast) |
| 11 | Sensory | Ectoderm | 11 | six1, eya1, pax2a | Cranial ectodermal placodes |
| 12 | Germline | None (separate) | 1 | nanos, vasa, dnd | Maternally inherited germ plasm |
| 13 | Notochord | Mesoderm | 1 | flh, ntl, shh | Chordamesoderm (axial dorsal mesoderm) |
| 14 | Lateral Mesoderm | Mesoderm | 2 | hand2, tbx5, foxf1 | Lateral plate (broad progenitor territory) |

**Total**: 154 celltypes across 14 groups

### A.2 Key Biological Insights

#### Critical Separation: Cardiac vs Skeletal Muscle ⚠️

Despite both being "muscle", these groups have **different developmental origins**:

| Feature | Skeletal Muscle (Group 4) | Cardiac (Group 5) |
|---------|---------------------------|-------------------|
| **Origin** | Paraxial mesoderm | Anterior lateral plate mesoderm |
| **Markers** | myod, myf5, myogenin | nkx2.5, gata4, myl7 |
| **Celltypes** | somite, myotome, adaxial cell | heart, cardiac muscle |
| **Regulatory Network** | MyoD family | GATA/NKX network |

**Implication**: When targeting myotome, treat cardiac muscle as **dissimilar** (not similar)!

#### Blood vs Vasculature Separation

| Feature | Blood/Hematopoietic (Group 6) | Vascular/Endothelial (Group 7) |
|---------|-------------------------------|--------------------------------|
| **Function** | Circulating cells ("cargo") | Vessel walls ("pipes") |
| **Markers** | gata1, pu.1, cmyb | fli1a, kdrl, cdh5 |
| **Celltypes** | blood cell, macrophage, neutrophil | blood vasculature, artery, aortic arch |

**Both derive from lateral plate mesoderm** but have distinct fates.

#### Neural Crest Expansion

Neural crest derivatives span diverse fates despite common origin:
- **Pigment cells**: melanocyte, xanthophore (most visible)
- **Cranial skeleton**: cranial cartilage, chondrocranium (structural)
- **Peripheral glia**: Schwann cells (neural support)

All share sox10, foxd3 markers from neural crest origin.

### A.3 Detailed Group Composition

#### Group 1: Neural (44 celltypes)
**Confidence**: HIGH | **Validation**: approved_no_changes

Includes CNS, PNS, and retina (all neural tube-derived):
```
anterior neural keel, anterior neural plate, brain, central nervous system,
cone retinal bipolar cell, diencephalon, eye, eye photoreceptor cell,
floor plate neural tube, forebrain, forebrain neural keel, glial cell,
hindbrain, hindbrain neural keel, hindbrain neural plate, hindbrain neural tube,
midbrain, midbrain hindbrain boundary, midbrain hindbrain boundary neural keel,
midbrain interneuron, midbrain neural keel, neural crest, neural plate,
neural tube, neuron, neuroblast, neuronal stem cell, oligodendrocyte,
optic cup, optic tectum, optic vesicle, peripheral nervous system,
presumptive diencephalon, presumptive enteric nervous system,
presumptive telencephalon, primary neuron, radial glial cell, retina,
retinal cone cell, retinal ganglion cell, retinal neural layer,
retinal photoreceptor layer, retinal rod cell, spinal cord,
spinal cord neural tube, telencephalon
```

#### Group 4: Skeletal Muscle (8 celltypes)
**Confidence**: HIGH | **Validation**: revised (cardiac muscle removed)

All paraxial mesoderm derivatives:
```
adaxial cell, muscle, muscle pioneer, myoblast, myotome,
paraxial mesoderm, skeletal muscle cell, somite
```

#### Group 5: Cardiac (4 celltypes)
**Confidence**: HIGH | **Validation**: expanded (cardiac muscle added)

All anterior lateral plate mesoderm:
```
heart, primitive heart tube, cardiac muscle, cardiac muscle cell
```

### A.4 Usage in Reward Functions

#### For Threshold-Based Rewards (Section 3.1.3)

```python
# Load tissue groups
with open('data/celltype_tissue_groups_refined.json') as f:
    tissue_data = json.load(f)

# Get similar group
target_group = 'skeletal_muscle'
similar_celltypes = tissue_data['tissue_groups'][target_group]['celltypes']

# Get dissimilar groups (exclude similar)
dissimilar_celltypes = []
for group_name, group_info in tissue_data['tissue_groups'].items():
    if group_name != target_group:
        dissimilar_celltypes.extend(group_info['celltypes'])
```

#### For Hierarchical Rewards (Section 4.4)

```python
# Compute hierarchical distance based on:
# 1. Same tissue group (distance=1)
# 2. Same germ layer (distance=2)
# 3. Different germ layer (distance=3)

# Example: myotome vs other celltypes
#   - somite: distance=1 (same skeletal_muscle group)
#   - cardiac muscle: distance=2 (same mesoderm, different tissue)
#   - brain: distance=3 (different germ layer - ectoderm)
```

### A.5 Validation Status Legend

- **approved_no_changes**: Validated as-is, no modifications needed
- **expanded**: Celltypes added from other groups
- **revised**: Celltypes removed/added, structure maintained
- **major_restructure**: Significant reorganization
- **new_group**: Created to hold removed broad categories

### A.6 See Also

- **Full validation report**: [`../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md`](../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md) (60+ pages, comprehensive literature review)
- **JSON source**: `data/celltype_tissue_groups_refined.json` (machine-readable, includes metadata)
- **Atlas data**: `data/similarities/celltype_similarity_metadata.json` (PCA-based similarity matrix)
- **ZFIN ontology**: https://zfin.org/action/ontology/ontology-search (zebrafish anatomy database)

---

## References

### Papers

1. **Contrastive Learning**: Chen et al. (2020) "A Simple Framework for Contrastive Learning of Visual Representations" (SimCLR)
2. **Curriculum Learning**: Bengio et al. (2009) "Curriculum Learning" (ICML)
3. **Multi-objective Optimization**: Deb et al. (2002) "A Fast and Elitist Multiobjective Genetic Algorithm" (NSGA-II)
4. **Hierarchical RL**: Sutton et al. (1999) "Between MDPs and semi-MDPs: A framework for temporal abstraction in reinforcement learning"
5. **Reward Shaping**: Ng et al. (1999) "Policy Invariance Under Reward Transformations"

### Code

- `src/agenticcre/design/simple_loss.py` - SimpleLoss (baseline)
- `src/agenticcre/design/similarity_weighted_loss.py` - SimilarityWeightedLoss (current advanced)
- `data/similarities/celltype_similarity_cosine.csv` - Similarity matrix
- `notebooks/02_similarity_computation.py` - Similarity computation

### Documentation

- [`LOSS_FUNCTIONS.md`](LOSS_FUNCTIONS.md) - Overview of existing loss functions
- [`../reference/SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md`](../reference/SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md) - Detailed explanation of current approach
- [`TIERED_OPTIMIZATION_STRATEGY.md`](TIERED_OPTIMIZATION_STRATEGY.md) - Hierarchical optimization framework
- [`../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md`](../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md) - Comprehensive validation of tissue groupings (60+ pages)
- `data/celltype_tissue_groups_refined.json` - Validated tissue grouping structure

---

**Last Updated**: 2025-12-09
**Version**: 2.0
**Status**: Research planning document with validated tissue groupings integrated

**Next Steps**:
1. Review with collaborators
2. Prioritize implementation phases
3. Begin Phase 1 (threshold-based extension)
4. Design systematic comparison experiment
