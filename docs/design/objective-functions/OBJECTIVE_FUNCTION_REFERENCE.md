# Objective Function Reference Guide

> Consolidated reference for all 9 ISM objective modes in `optimize_sequence()`.
> Covers definitions, formulas, MHB benchmark results, failure modes, and recommendations.

**Implementation**: `src/agenticcre/tools/zebrafish_decima_tools.py` (`optimize_sequence` method)

---

## Quick Summary

| Mode | Formula | MHB Target | MHB BG | Ratio | Off-targets >50% T | Verdict |
|------|---------|-----------|--------|-------|--------------------|---------|
| `simple` | T - BG | 4.94 | 2.34 | 2.11x | 8/24 | Best raw gap, poor specificity |
| `similarity_weighted` | T - w*BG | 4.34 | 2.63 | 1.65x | 16/24 | Neural neighbors rise freely |
| `min_gap` | T - max_k(BG) | 0.43 | 0.29 | 1.49x | 24/24 | COLLAPSED |
| `hybrid_ratio` | T / (wBG + e) | 1.72 | 0.47 | 3.69x | -- | Low-expression trap |
| `two_phase` | gap then ratio | 2.24 | 0.87 | 2.59x | 6/24 | Best balance |
| `bent_min_gap` | a*g(T) - g(max_k) | 0.007 | 0.006 | -- | -- | COLLAPSED |
| `bent_mean_gap` | a*g(T) - g(BG) | 3.97 | 2.04 | 1.94x | 10/24 | Neural tube exceeded target |
| `bent_offtarget_gap` | a*T - g(max_k) | 0.002 | -- | -- | -- | COLLAPSED |
| **`log_gap`** | log(T+e) - log(BG+e) | **1.68** | **0.44** | **3.74x** | **4/24** | **BEST for imaging** |

---

## 1. Simple Gap (default)

```
score = target_mean - background_mean
```

The baseline objective. Maximizes the arithmetic difference between target celltype expression and mean off-target expression.

**Strengths**:
- Simple, interpretable, no hyperparameters
- Produces highest absolute target expression (4.94 on MHB)
- Strong gradient signal throughout optimization

**Weaknesses**:
- Treats all off-targets equally regardless of biological relationship
- High target comes with high off-targets (BG=2.34, 8/24 above 50% of target)
- No diminishing returns -- keeps pushing target even when specificity degrades

**When to use**: Baseline comparison; when absolute expression magnitude matters more than specificity.

---

## 2. Similarity-Weighted

```
weight[i] = dissimilarity(target, offtarget_i) ^ power
weighted_bg = sum(weight[i] * bg[i]) / sum(weight[i])

score = target_mean - lambda * weighted_bg
```

**Parameters**:
- `similarity_power` (default 2.0) -- exponent for dissimilarity. Higher = more aggressive downweighting of similar celltypes.
- `lambda_offtarget` (default 1.0) -- overall penalty strength

**How weights work** (MHB example, power=2.0):
```
neural tube   (sim=0.95): weight = 0.0025   (nearly free)
somite        (sim=0.85): weight = 0.0225
brain         (sim=0.50): weight = 0.25
hematopoietic (sim=0.20): weight = 0.64     (heavily penalized)
```

**Strengths**:
- Biologically informed -- dissimilar tissues penalized more
- Principled framework connecting biology to optimization

**Weaknesses**:
- On MHB, neural neighbors (neural tube, spinal cord) got near-zero penalty and rose uncontrolled
- Result: 16/24 off-targets above 50% of target (worst of all methods)
- Requires precomputed similarity matrix

**When to use**: Targets with few similar off-targets (e.g., liver-specific, blood-specific).
**Avoid**: Neural targets where many neighbors share regulatory grammar.

---

## 3. Min-Gap

```
top_k_bg = mean(top K off-target activities)

score = target_mean - lambda * top_k_bg
```

**Parameters**:
- `min_gap_top_k` (default 1) -- number of worst off-targets to consider
- `lambda_offtarget` (default 1.0)

**Strengths**:
- Directly targets the worst off-target -- theoretically ensures no single off-target dominates

**Weaknesses**:
- COLLAPSED on MHB (target=0.43, bg=0.29)
- Creates flat optimization landscape: worst off-target tracks target closely due to shared regulatory logic
- With 24 off-targets, the "worst" one is noisy and changes identity each round
- Weak gradient signal when gap between target and worst off-target is small

**When to use**: Possibly useful with very few off-targets (2-3) where worst-case is stable.
**Avoid**: Any setting with many off-targets (>5). Greedy ISM cannot navigate the flat landscape.

---

## 4. Hybrid Ratio

```
hybrid_weights = max(dissimilarity^power, floor)
weighted_bg = sum(hybrid_weights * bg) / sum(hybrid_weights)

score = target_mean / (weighted_bg + epsilon)
```

**Parameters**:
- `similarity_power` (default 2.0)
- `similarity_floor` (default 0.15) -- minimum weight prevents any off-target from being "free"
- `ratio_epsilon` (default 0.1) -- numerical stability

**Strengths**:
- Scale-invariant -- rewards ratio, not magnitude
- Best specificity ratio among non-log methods (3.69x)
- Floor parameter fixes the similarity-weighted failure mode

**Weaknesses**:
- Low-expression trap: optimizer finds it easier to suppress BG than elevate target
- Final target=1.72 vs 4.94 for simple (3x lower absolute expression)
- `T=0.1, BG=0.01` scores as highly as `T=5.0, BG=0.5`

**When to use**: When specificity ratio is all that matters and absolute magnitude is irrelevant.
**Avoid**: When minimum expression level is required for detection.

---

## 5. Two-Phase

```
Phase 1 (rounds 1-N):    score = T - BG          (build expression)
Phase 2 (rounds N+1-end): score = T / (wBG + e)   (refine specificity)
```

**Parameters**:
- `phase_switch_round` (default 50) -- when to switch from gap to ratio
- All hybrid_ratio parameters for phase 2

**Strengths**:
- Best balance between expression and specificity (target=2.24, ratio=2.59x)
- Phase 1 builds baseline expression, phase 2 refines without low-expression trap
- Only 6/24 off-targets above 50% of target

**Weaknesses**:
- Sensitive to switch point -- too early = low expression, too late = poor specificity
- Discontinuity at phase switch can cause oscillation
- More hyperparameters to tune

**When to use**: When both expression magnitude and specificity matter. Good default if log_gap hasn't been tested.
**Note**: The two_phase result with switch at round 50 could potentially be improved by tuning the switch point.

---

## 6. Bent Min-Gap (CODA-style)

```
g(x) = x - factor * (exp(-x) - 1)    [bending function]
g'(x) = 1 + factor * exp(-x)          [gradient ~2 near zero]

score = alpha * g(target_mean) - g(max_k_bg)
```

**Parameters**:
- `bending_factor` (default 1.0) -- curvature strength (0 = linear)
- `target_alpha` (default 1.0) -- scales target term
- `min_gap_top_k` (default 1)
- `pred_clip_min` / `pred_clip_max` (default 0.0 / 10.0) -- prediction clamping

**Origin**: Adapted from CODA (Gosai et al., Nature 2024), which used bending for K562/HepG2/SKNSH optimization (1 target + 2 off-targets).

**Strengths**:
- g'(0) ~ 2: strong gradient near zero, rewarding suppression of low-expression off-targets
- Proven in CODA's 3-celltype setting

**Weaknesses**:
- COLLAPSED to 0.007 on MHB (worse than unbent min_gap)
- With 24 off-targets, worst-case is noisy and bending amplifies the instability
- Steep gradient near zero drives both target AND off-targets toward zero simultaneously

**When to use**: Small number of off-targets (2-3) where worst-case is stable (the CODA setting).
**Avoid**: Many off-targets (>5). The bending + worst-case combination is catastrophic.

---

## 7. Bent Mean-Gap

```
score = alpha * g(target_mean) - g(background_mean)
```

Same bending function as bent_min_gap, but applied to mean background instead of worst-case.

**Strengths**:
- Avoids the worst-case instability of bent_min_gap
- Achieves high target expression (3.97)

**Weaknesses**:
- Neural tube (4.23) EXCEEDED the MHB target (3.97)
- Built a generic neural enhancer, not an MHB-specific one
- 10/24 off-targets above 50% of target
- Aggregate metrics (gap=1.93) looked deceptively good

**When to use**: Not recommended -- log_gap achieves the same mean-based stability with better specificity.
**Critical lesson**: This is the case that motivated the mandatory per-celltype evaluation protocol. Aggregate gap=1.93 hid the fact that neural tube exceeded target.

---

## 8. Bent Offtarget-Gap

```
score = alpha * target_mean - g(max_k_bg)
```

One-sided bending: target is linear, only off-targets are bent.

**Strengths**:
- In theory, separates the target-elevation and off-target-suppression incentives

**Weaknesses**:
- COLLAPSED to 0.002 by round 20 (worst of all methods)
- Same worst-case instability as bent_min_gap, but without any bending on target to compensate

**When to use**: Not recommended in any setting tested so far.

---

## 9. Log-Gap (Winner)

```
score = log(target_mean + epsilon) - log(background_mean + epsilon)
      = log((target_mean + epsilon) / (background_mean + epsilon))
```

**Parameters**:
- `ratio_epsilon` (default 0.1) -- prevents log singularity

**Origin**: Inspired by Castillo-Hair et al. (2025) log fold-change formulation.

**Strengths**:
- Mathematically equivalent to log fold-change
- At low expression: log is steep, strong separation signal
- At high expression: log compresses, no incentive to push past diminishing returns (avoids the "general enhancer uplift" problem)
- Operates on mean background -- stable, not noisy like worst-case
- **Best MHB result**: ratio=3.74x, only 4/24 off-targets above 50% of target, only 7/24 above 25%
- All non-neural tissues suppressed to near-background

**Weaknesses**:
- Moderate absolute expression (1.68 vs 4.94 for simple) -- may be insufficient if detection threshold is high
- The 4 elevated off-targets are neural neighbors (telencephalon 88%, neural tube 65%, spinal cord 63%, trigeminal 53%) -- biologically unavoidable given shared regulatory grammar

**Per-celltype profile** (MHB @ 16hpf):
```
midbrain hindbrain boundary (TARGET):  1.68 (100%)
telencephalon:                         1.48 (88%)   [neural neighbor]
neural tube:                           1.09 (65%)   [neural neighbor]
spinal cord neural tube:               1.06 (63%)   [neural neighbor]
trigeminal placode:                    0.90 (53%)   [neural neighbor]
floor plate:                           0.72 (43%)
optic vesicle:                         0.67 (40%)
All other 18 celltypes:                <0.44 (<26%)
```

**When to use**: Default recommendation for lightsheet imaging and most CRE design tasks. The concave compression naturally balances expression vs specificity without hyperparameter tuning.

---

## Decision Tree

```
What is your primary goal?
|
+-- Maximum absolute expression (detection sensitivity matters)
|   --> simple (baseline) or two_phase
|
+-- Maximum specificity ratio (off-target suppression is critical)
|   |
|   +-- Do you have many off-targets (>5)?
|   |   --> log_gap (stable, compresses extremes)
|   |
|   +-- Only 2-3 off-targets?
|       --> bent_min_gap or hybrid_ratio
|
+-- Best balance (good expression + good specificity)
|   --> log_gap (default) or two_phase
|
+-- Known biology (similarity matrix available, non-neural target)
    --> similarity_weighted
```

---

## Common Failure Modes

### 1. General Enhancer Uplift
**Symptom**: Target and background increase together.
**Cause**: Mutations that enhance regulatory activity broadly affect all celltypes sharing TF binding sites.
**Affected**: simple, similarity_weighted, bent_mean_gap
**Solution**: Use log_gap or ratio-based objectives.

### 2. Low-Expression Trap
**Symptom**: High specificity ratio but target expression too low for detection.
**Cause**: Scale-invariant objectives reward T=0.1/BG=0.01 equally to T=5/BG=0.5.
**Affected**: hybrid_ratio, min_gap
**Solution**: Use log_gap (concave, not linear) or two_phase (builds expression first).

### 3. Worst-Case Instability
**Symptom**: Optimization collapses to near-zero expression.
**Cause**: With many off-targets, the "worst" one changes identity each round, creating noisy gradient.
**Affected**: min_gap, bent_min_gap, bent_offtarget_gap
**Solution**: Use mean-based objectives (simple, log_gap, bent_mean_gap).

### 4. Aggregate Metric Deception
**Symptom**: Good aggregate gap/ratio, but individual off-target exceeds target.
**Cause**: Mean hides outliers. One off-target at 120% of target averages away with 23 others at 30%.
**Affected**: All objectives. bent_mean_gap is the canonical example (neural tube 4.23 > MHB 3.97).
**Solution**: ALWAYS run per-celltype profile analysis. See evaluation protocol.

### 5. Greedy ISM Oscillation
**Symptom**: Score oscillates in late rounds, no convergence.
**Cause**: Greedy single-mutation search hits local optimum; each mutation trades target vs off-target.
**Affected**: All objectives under greedy ISM.
**Solution**: Beam search / AdaBeam (NucleoBench showed improvement on 11/16 tasks).

---

## Evaluation Protocol (MANDATORY)

When evaluating ANY objective function, you MUST:

1. **Run per-celltype predictions** for the final optimized sequence across all celltypes
2. **Rank celltypes by predicted expression** and compute % of target for each
3. **Count off-targets** above 50% and 25% of target
4. **Identify the worst offender** and whether it exceeds the target
5. **Report both aggregate AND per-celltype metrics**

Aggregate metrics alone (gap, ratio) are insufficient and can be deeply misleading.

Full protocol: `docs/lessons/objective-function-evaluation-protocol.md`
Analysis script: `scripts/run-ISM/analyze_celltype_profiles.py`

---

## Related Documents

| Document | Content |
|----------|---------|
| `docs/design/MHB_objective_function_benchmark.md` | Full 8-way MHB comparison with trajectory plots and per-celltype analysis |
| `docs/lessons/objective-function-evaluation-protocol.md` | Mandatory per-celltype evaluation protocol |
| `docs/design/objective-function-lit-search.md` | Literature review (13 papers) on objective function design |
| `docs/design/obj-function-variant-ideas-Feb2026.md` | Design brainstorming that led to the 8 variants |
| `docs/design/objective-functions/OBJECTIVE_FUNCTIONS.md` | Earlier objective function reference (subset) |
| `docs/design/objective-functions/ISM_OPTIMIZATION_CAVEATS.md` | ISM-specific pitfalls |
| `docs/design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md` | Deep dive on reward shaping tradeoffs |
| `docs/reference/SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md` | Similarity-weighted objective details and weight computation |
| `docs/design/TIERED_OPTIMIZATION_STRATEGY.md` | Two-phase / tiered optimization approaches |
| `docs/design/objective-functions/TEMPORAL_OBJECTIVE_STRATEGIES.md` | Temporal multi-timepoint objective extensions |
| `scripts/plotting/` | Publication figures visualizing the benchmark results |
| `src/agenticcre/tools/zebrafish_decima_tools.py` | Canonical implementation of all 9 modes |

---

## Open Questions

1. **Multi-celltype generalization**: Does log_gap's superiority hold for non-neural targets (adaxial cell, blood, liver)?
2. **Beam search**: Can AdaBeam rescue collapsed objectives (min_gap, bent variants)?
3. **Detection threshold**: What is the actual autofluorescence floor in lightsheet? If >0.5, log_gap's target=1.68 may be marginal.
4. **Temporal optimization**: How to extend log_gap to joint multi-timepoint specificity?
5. **Seed sensitivity**: How much does the starting sequence (currently gReLu random seed=42) affect final outcome?
