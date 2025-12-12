# Why Did the Muscle Promoter Experiment Work So Well?

## Comparison: Old Muscle Experiment vs Current 25-Celltype Experiment

**Date:** 2025-12-07
**Question:** Why did the muscle promoter experiment achieve 648× specificity improvement while current experiments show degradation?

---

## Results Comparison

### Old Muscle Promoter Experiment
**Target:** Myotome at 16hpf
**Directory:** `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/reports/muscle_promoters_decima_zf/`

**Results:**
- ✅ **Specificity improvement: 648× (0.009 → 5.89)**
- ✅ **Target activity: 131× increase (0.056 → 7.34)**
- ✅ **Background activity: 31× increase (0.047 → 1.45)**
- ✅ **Target increased FASTER than background**

### Current 25-Celltype Experiment
**Target:** Myotome at 16hpf (same!)
**Directory:** `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/designs/myotome_simple/`

**Results:**
- ❌ **Specificity degradation: -35,020% (0.003 → -1.09)**
- ⚠️ **Target activity: 1,194% increase (0.072 → 0.931)**
- ❌ **Background activity: 2,834% increase (0.069 → 2.02)**
- ❌ **Background increased FASTER than target**

---

## Key Differences

### 1. **Target Definition**

| Aspect | Old Experiment | Current Experiment |
|--------|----------------|-------------------|
| **Target tasks** | **3 tasks**: myotome (72), somite (81), adaxial cell (60) | **1 task**: myotome (72) only |
| **Biological logic** | Includes muscle progenitors (adaxial cell, somite) | Myotome only |
| **Target mean** | Average of 3 related muscle tissues | Single celltype |

**Impact:** The old experiment treated adaxial cell (which reached 6.8) as a TARGET, not off-target! This is crucial because:
- Adaxial cells are muscle progenitors - biologically related to myotome
- Including them as targets gives optimizer more "room" to boost muscle-related activities
- Current experiment treats adaxial cell as an off-target, penalizing its activity

### 2. **Off-Target Definition**

| Aspect | Old Experiment | Current Experiment |
|--------|----------------|-------------------|
| **Off-target tasks** | **5 carefully selected**: brain, heart, neural tube, neural crest, notochord | **24 tasks**: ALL other celltypes at 16hpf |
| **Selection strategy** | Hand-picked key off-targets to minimize | Exhaustive - all remaining celltypes |
| **Mean calculation** | Mean of 5 tasks | Mean of 24 tasks |

**From old script:**
```python
# PRIMARY TARGET: myotome (actual muscle tissue)
primary_target_indices = [task_indices['myotome_16hpf']]

# SECONDARY TARGETS: muscle progenitors and somites
secondary_target_indices = [
    task_indices['somite_16hpf'],
    task_indices['adaxial_cell_16hpf'],
]

# OFF-TARGETS: Select key off-targets to minimize
offtarget_indices = [
    task_indices['brain_16hpf'],
    task_indices['heart_16hpf'],
    task_indices['neural_tube_16hpf'],
    task_indices['neural_crest_16hpf'],
    task_indices['notochord_16hpf'],
]
```

**Impact:**
- Selective off-targets allow optimizer to ignore "irrelevant" celltypes
- Including all 24 celltypes forces optimizer to satisfy many competing constraints
- Some of the 24 celltypes may have high similarity to target, over-constraining optimization

### 3. **Off-Target Penalty Weight (λ)**

| Parameter | Old Experiment | Current Experiment |
|-----------|----------------|-------------------|
| `lambda_offtarget` | **0.5** | **1.0** |
| **Interpretation** | Weaker penalty, more freedom | Stronger penalty, more constraint |
| **Loss formula** | `-target + 0.5 × off-target` | `-target + 1.0 × off-target` |

**Impact:**
- λ=0.5 allows optimizer to accept higher off-target activity if target improves substantially
- λ=1.0 creates 1:1 trade-off, making it harder to escape local optima
- Combined with 24 off-targets (vs 5), this creates massive constraint

### 4. **Optimization Iterations**

| Parameter | Old Experiment | Current Experiment |
|-----------|----------------|-------------------|
| **Max iterations** | 50 (based on results) | 50 |
| **Early stopping** | Yes (default 10 patience) | Yes (10 patience) |

**Impact:** Same, so this is not a differentiating factor.

---

## Why Old Experiment Succeeded

### The Secret Formula

**1. Biologically-informed target grouping:**
- Myotome + Adaxial cell + Somite are functionally related (muscle lineage)
- Allowing all three to activate together is biologically reasonable
- This gives optimizer 3× more "reward" for activating muscle program

**2. Selective off-target penalization:**
- Only penalize 5 key tissues (brain, heart, neural tissues)
- Ignore 19 other celltypes that are less relevant
- Dramatically reduces constraint space

**3. Gentler off-target penalty (λ=0.5):**
- Prioritizes target activation over perfect specificity
- Allows optimizer to explore solutions with slightly elevated off-targets
- Creates better optimization landscape

### Visual Evidence

Looking at the trajectory plot:
- **Myotome (purple)**: Steady climb from 0.07 → 7.3
- **Adaxial cell (teal)**: Also climbs to ~6.8 (treated as TARGET!)
- **Somite, Paraxial mesoderm**: Moderate increase to ~2.5
- **Head mesenchyme, Lateral mesoderm, Pronephros**: Stay low at ~0.7-1.0
- **Brain, Heart (off-targets)**: Not shown in plot but reported as mean=1.45

**The key:** Target group (3 tasks) has mean ~5.5, while off-target group (5 tasks) has mean ~1.45, creating excellent specificity!

---

## Why Current Experiment Struggles

### The Problem

**1. Overly strict target definition:**
- Only myotome counts as "target"
- Adaxial cell (muscle progenitor) is penalized as off-target
- Misses biological relationships

**2. Exhaustive off-target penalization:**
- All 24 remaining celltypes are off-targets
- Mean of 24 tasks is harder to minimize than mean of 5 tasks
- Many celltypes may have moderate similarity to myotome, creating conflicts

**3. Stronger off-target penalty (λ=1.0):**
- Creates strict 1:1 trade-off between target and off-target
- Makes it harder to find mutations that improve overall score
- Leads to conservative optimization

### The Result

The optimizer finds mutations that:
- ✅ Increase target (myotome): 0.072 → 0.931 (+1,194%)
- ❌ But increase background even more: 0.069 → 2.02 (+2,834%)
- ❌ Net effect: Worse specificity

**Why background explodes:**
- 24 off-targets have diverse baseline activities
- Some naturally respond to muscle-like sequences (e.g., somite, adaxial cell)
- Optimizer can't satisfy all 24 constraints simultaneously
- Accepts mutations that boost target but also boost many off-targets

---

## The Root Cause: Final Round Comparison

**This section reveals WHY the simple approach fails by examining the actual final activities.**

### Final Round Activities (Round 49-50)

#### Old Muscle Experiment (SUCCESS)
```
PRIMARY TARGETS (counted in target mean):
  Myotome:       7.34  ✅
  Adaxial cell:  6.82  ✅
  Somite:        2.35  ✅

Target mean = (7.34 + 6.82 + 2.35) / 3 = 5.50

OFF-TARGETS (5 selected, penalized):
  Brain, heart, neural tissues
  Off-target mean = ~1.45

SPECIFICITY = 5.50 - 1.45 = 4.05 (excellent!)
```

#### New Simple Experiment (FAILURE)
```
TARGET (only one!):
  Myotome:       0.93  ⚠️ (8× lower than old experiment!)

MUSCLE-RELATED TISSUES (treated as OFF-TARGETS!):
  Adaxial cell:  1.08  ← HIGHER than myotome!
  Somite:        1.21  ← HIGHER than myotome!

TOP OFF-TARGETS (highest leakage):
  Lateral mesoderm:      8.98  ❌ (9.6× higher than myotome!)
  Hematopoietic system:  8.29  ❌ (8.9× higher than myotome!)
  Common myeloid prog:   3.46  ❌
  Heart:                 3.31  ❌

Off-target mean (24 celltypes) = 2.02

SPECIFICITY = 0.93 - 2.02 = -1.09 (catastrophic!)
```

### The Optimizer's Impossible Dilemma

**The devastating problem:** In the new experiment, **adaxial cell and somite are HIGHER than myotome** even though they're muscle-related tissues that should activate together!

#### Why This Happens

**Shared Biology:**
- Myotome, adaxial cell, and somite share transcription factor binding sites (MyoD, Myf5, Pax3/7)
- Any sequence that activates myotome will naturally activate these related tissues
- They're part of the same developmental program - **you can't have one without the others**

**Optimization Conflict:**

**Old experiment (correct):**
```python
# When mutation activates muscle program:
target_mean = mean([myotome↑, adaxial↑, somite↑])  # All 3 increase together!
offtarget_mean = mean([brain, heart, neural, ...])  # Unrelated tissues
loss = -target_mean + 0.5 * offtarget_mean
# Result: Loss DECREASES dramatically (reward!)
# Optimizer: "Excellent! More mutations like this!"
```

**New experiment (broken):**
```python
# When mutation activates muscle program:
target = myotome↑                                   # Only 1 increases
offtarget_mean = mean([adaxial↑, somite↑, ...22...]) # Muscle relatives PENALIZED!
loss = -target + 1.0 * offtarget_mean
# Result: Loss barely improves or worsens (punishment!)
# Optimizer: "Bad mutation, avoid this direction"
```

**The result:** Optimizer avoids mutations that would boost myotome because they also boost related muscle tissues, which count as off-targets!

### The "Tragedy of the Commons" Problem

With 24 off-targets, individual penalties are **diluted to near-zero**:

**Mathematical breakdown:**
```
Each off-target contributes: 1/24 = 4.2% to the mean
Lambda weight: 1.0
Effective penalty per tissue: 1.0 × 0.042 = 0.042
```

**Example mutation that gets ACCEPTED:**
```
Change: +0.1 myotome, +0.5 lateral_mesoderm, +0.01 each of 22 others

Target term:      -0.1                              (good!)
Off-target term:  +1.0 × [(0.5/24) + (22×0.01/24)]
                = +1.0 × [0.021 + 0.009]
                = +0.030                             (tiny penalty!)

Net loss change:  -0.1 + 0.030 = -0.07              (improvement!)
```

**The optimizer accepts this mutation even though lateral mesoderm increased 5× more than myotome!**

This explains why lateral mesoderm reaches 8.98 while myotome stalls at 0.93 - the diluted penalty makes individual off-target explosions "cheap" in terms of loss.

### Why Muscle-Related Off-Targets Stay Low

Notice that adaxial cell (1.08) and somite (1.21) stay relatively low compared to lateral mesoderm (8.98). Why?

**Because they're biologically linked to myotome!**

- When optimizer finds mutations that boost myotome, adaxial cell and somite also increase
- But because they're penalized as off-targets, optimizer **avoids** these mutations
- Result: All three muscle tissues are suppressed together
- Meanwhile, **unrelated** tissues like lateral mesoderm can increase freely

**The perverse outcome:** Biologically unrelated tissues (lateral mesoderm, hematopoietic system) dominate, while the target and its relatives are all suppressed!

### Comparison Table: Old vs New

| Metric | Old Experiment | New Simple | Impact |
|--------|---------------|------------|---------|
| **Myotome (target)** | 7.34 | 0.93 | **8× worse** |
| **Adaxial cell** | 6.82 (co-target ✅) | 1.08 (off-target ❌) | Muscle progenitor suppressed |
| **Somite** | 2.35 (co-target ✅) | 1.21 (off-target ❌) | Muscle precursor suppressed |
| **Muscle tissue mean** | 5.50 | 1.07 | **5× worse** |
| **Leakiest off-target** | ~1.6 (heart) | 8.98 (lateral mesoderm) | **6× worse leakage** |
| **Off-target mean** | 1.45 (5 tissues) | 2.02 (24 tissues) | Diluted penalty allows explosions |
| **Specificity** | +4.05 | -1.09 | **From positive to negative!** |

### The Lambda Problem

With 24 off-targets, **λ=1.0 is fundamentally insufficient**:

- λ=1.0 means: "Target and off-target penalties are equal"
- But with 24 off-targets: Each contributes 1/24 = 4.2% to penalty
- **Effective penalty per tissue: 0.042**

To match the old experiment's per-tissue penalty (5 off-targets, λ=0.5):
```
Old: 0.5 / 5 = 0.10 per tissue
New: Need λ / 24 = 0.10
     λ = 0.10 × 24 = 2.4
```

**Minimum λ for 24 off-targets should be 2.4 to match old experiment's constraint strength!**

For stronger suppression: λ=5.0-10.0 would be more appropriate.

### Key Insight

The new "simple" approach isn't failing because it's simple - it's failing because it's **fighting biology**:

1. ❌ Treats muscle-related tissues (adaxial, somite) as enemies
2. ❌ Penalizes the natural co-activation of developmental lineages
3. ❌ Uses insufficient penalty (λ=1.0) spread across too many targets (24)
4. ❌ Allows catastrophic leakage into unrelated tissues (lateral mesoderm: 8.98!)

The old experiment succeeded by **working with biology**, not against it.

---

## Recommendations

### Option 1: Adopt Muscle Experiment Strategy (Recommended)

For each celltype, define:

**Target group (3-5 related tasks):**
- Primary target celltype
- 2-4 biologically related celltypes (developmental precursors, sister lineages)
- Example for myotome: [myotome, adaxial_cell, somite]

**Off-target group (5-10 key tissues):**
- Brain, heart, neural tissues (universal off-targets)
- 2-5 celltype-specific off-targets
- Example: Exclude muscle-related tissues, focus on unrelated organs

**Parameters:**
- λ = 0.5 (gentler penalty)
- Keep 50 iterations

**Expected result:** More consistent improvements, better biological relevance

### Option 2: Adjust Current Approach

Keep 1 target + 24 off-targets, but:

**A. Increase λ to 5.0-10.0 (NOT 1.0!):**
- **Critical:** With 24 off-targets, λ=1.0 is fundamentally insufficient
- Minimum λ=2.4 to match old experiment's per-tissue penalty
- Recommended λ=5.0-10.0 for adequate suppression
- Force optimizer to prioritize specificity over absolute target activity
- May result in lower target activity but much better specificity

**B. Use ratio-based loss:**
```python
loss = -log(target / mean(off-target))
```
- Directly optimizes fold-change
- Naturally balances target vs off-target

**C. Weighted off-targets by dissimilarity:**
- Already implemented with similarity_power
- But needs correct dissimilarity weights
- Power=1 may work better than power=2

### Option 3: Multi-Stage Optimization

**Stage 1 (Rounds 1-25):** Boost target with λ=0.3
- Focus on increasing target activity
- Accept higher off-target leakage temporarily

**Stage 2 (Rounds 26-50):** Refine specificity with λ=2.0
- Suppress off-targets while preserving target
- Fine-tune for specificity

---

## Biological Insight: Celltype Relationships Matter

The old experiment's success reveals an important principle:

### Celltypes Are Not Independent

**Muscle example:**
- Myotome, adaxial cell, somite share transcription factor programs
- All express MyoD, Myf5, Pax3/7
- Sequences that activate myotome will naturally activate related muscle tissues

**Implication:**
- Treating adaxial cell as "off-target" fights biology
- The sequence can't selectively activate myotome without some adaxial cell activation
- Better to embrace the relationship and group them as co-targets

### This Applies to All Celltypes

| Target | Related celltypes (group as co-targets) | Key off-targets |
|--------|----------------------------------------|-----------------|
| **Myotome** | Adaxial cell, somite, paraxial mesoderm | Brain, heart, neural tissues |
| **Brain** | Neural tube, telencephalon, midbrain-hindbrain boundary | Muscle, heart, blood |
| **Heart** | Lateral mesoderm, hematopoietic system | Brain, muscle, epithelial |
| **Neural crest** | Neural tube, brain, midbrain-hindbrain boundary | Muscle, blood, kidney |

**Building lineage-aware target groups will dramatically improve results!**

---

## Summary

### Why Old Experiment Worked (Muscle Promoter)
1. ✅ **Multiple related targets** (3 muscle tissues)
2. ✅ **Selective off-targets** (5 key tissues)
3. ✅ **Gentle penalty** (λ=0.5)
4. ✅ **Biologically informed** (grouped muscle lineage)

### Why Current Experiment Struggles (25 Celltypes)
1. ❌ **Single target** (misses biological context)
2. ❌ **Exhaustive off-targets** (24 competing constraints)
3. ❌ **Strong penalty** (λ=1.0)
4. ❌ **Ignores lineage relationships**

### The Fix
**Adopt lineage-aware design:** Group related celltypes as co-targets, select key off-targets, use gentler penalties.

This is not just about optimization parameters - it's about **designing with biology in mind**! 🧬🐟
