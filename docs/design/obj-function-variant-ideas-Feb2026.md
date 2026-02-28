# Objective Function Variants for CRE Specificity

**Date**: 2026-02-26
**Context**: After the similarity-weighted MHB experiment showed that relaxing penalty on neural neighbors actually *hurts* raw specificity (see `ISM_weighted_MHB_example.md`), we need alternative schemas that address the "general enhancer uplift" problem.

## Problem Statement

For neural celltypes like MHB, the optimizer finds mutations that boost neural activity broadly. The challenge is not distinguishing MHB from muscle (easy) — it's distinguishing MHB from other neural types (hard).

The current objectives and their failure modes:

| Objective | Formula | Failure Mode |
|-----------|---------|-------------|
| Simple | `target - bg_mean` | Treats all off-targets equally; works OK but can't distinguish "easy" vs "hard" off-targets |
| Similarity-weighted | `target - λ * weighted_bg_mean` | Relaxes penalty on similar celltypes → neural neighbors rise freely → worse raw gap |

## Desired Properties

A good objective should:
1. **Maximize target celltype activity** (MHB specifically, not "neural broadly")
2. **Suppress non-neural off-targets** (the easy part)
3. **Suppress neural neighbors that aren't the target** (the hard part)
4. **Resist general enhancer uplift** (mutations that boost everything equally should score poorly)

---

## Schema 1: Inverse Similarity Weighting

**Idea**: Penalize **similar** celltypes more heavily, not less. The reasoning: it's easy to be different from muscle — the hard specificity challenge is being different from other neural types.

```
weight[i] = similarity(target, offtarget_i) ^ power
score = target_mean - λ * weighted_bg_mean
```

For MHB: spinal cord neural tube gets **highest** penalty (weight ~0.80), periderm gets lowest (~0.11).

**Pros**:
- Directly attacks the "general neural enhancer" problem
- Simple to implement (flip the weighting in `SimilarityWeightedLoss`)
- Uses existing similarity matrix

**Cons**:
- Biologically counterintuitive: says "I don't care about muscle activation"
- May produce sequences that are neural-specific but broadly activate non-neural types
- Could miss important non-neural off-target issues

**Implementation**: Change `dissimilarity^power` to `similarity^power` in `SimilarityWeightedLoss._compute_offtarget_weights()`.

---

## Schema 2: Two-Tier Penalty (Baseline + Neural Suppression)

**Idea**: Keep a baseline penalty for ALL off-targets (preserving the simple gap benefit) AND add an extra penalty specifically for the most similar celltypes.

```
score = target_mean - λ_base * bg_mean - λ_similar * similar_neighbor_mean
```

where `similar_neighbor_mean` = mean activity of the top-K most similar off-targets (or those above a similarity threshold).

**Pros**:
- Best of both worlds: retains simple gap pressure + adds targeted neural suppression
- Tunable: `λ_base` controls general specificity, `λ_similar` controls fine-grained specificity
- Biologically principled: "be different from everything, and *especially* from your closest relatives"

**Cons**:
- More hyperparameters (`λ_base`, `λ_similar`, threshold or K)
- Requires defining "similar neighbors" (by threshold or top-K)

**Suggested defaults**:
- `λ_base = 1.0` (same as current simple)
- `λ_similar = 0.5` (moderate extra pressure on neighbors)
- Threshold: top-5 most similar, or similarity > 0.0 (raw cosine)

**Implementation**: New class `TwoTierLoss` or add a mode to `SimilarityWeightedLoss`.

---

## Schema 3: Min-Gap Objective (Worst-Case Specificity)

**Idea**: Instead of optimizing against the mean background, optimize against the **most active** off-target at each step.

```
score = target_mean - λ * max(background_activities)
```

At each ISM step, the optimizer must suppress whichever celltype is currently closest to MHB. If spinal cord neural tube is running neck-and-neck with MHB, it gets specifically targeted. If periderm spikes unexpectedly, that gets targeted instead.

**Pros**:
- Automatically identifies and suppresses the most problematic off-target
- No similarity matrix needed
- Guarantees the designed sequence has a minimum gap to ALL off-targets
- Simple to implement (one line change)

**Cons**:
- Can be unstable: the "worst offender" can change every round, causing oscillation
- Doesn't use biological knowledge from the similarity matrix
- May be too aggressive — suppressing the max can waste optimization budget on outliers

**Variant — top-K max**:
```
score = target_mean - λ * mean(top_K_background_activities)
```
Using K=3 or K=5 smooths out instability while still focusing on the worst offenders.

**Implementation**: Change `predictions[background_indices].mean()` to `.max()` (or top-K mean) in `optimize_sequence()`.

---

## Schema 4: Ratio-Based Objective (Fold-Change Specificity)

**Idea**: Optimize the **ratio** (fold-enrichment) rather than the additive difference.

```
score = target_mean / (bg_mean + ε)
```

or equivalently in log-space:

```
score = log(target_mean + ε) - log(bg_mean + ε)
```

This directly addresses the "general enhancer uplift" problem: if a mutation doubles both target and background, the additive gap doubles (looks like progress!) but the ratio stays the same (correctly scored as no improvement).

**Pros**:
- Directly optimizes what we biologically care about (fold-enrichment)
- Resistant to general enhancer uplift by construction
- Scale-invariant: works equally well at low and high expression levels

**Cons**:
- Early iterations (when both target and bg are near zero) can be numerically unstable
- `ε` needs tuning (too small → instability, too large → reverts to simple gap)
- May converge to low-expression but high-ratio solutions (target=0.1, bg=0.01 = 10x ratio but useless)

**Mitigation for low-expression trap**: add a magnitude floor:
```
score = target_mean / (bg_mean + ε)   if target_mean > min_expression
score = target_mean - bg_mean          otherwise (revert to simple gap to build up expression first)
```

**Suggested `ε`**: 0.1 (given Decima predictions are typically in the 0–10 range).

**Implementation**: New scoring branch in `optimize_sequence()`.

---

## Schema 5: Hybrid Weighted Ratio with Similarity Floor (Recommended)

**Idea**: Combine the biological insight from similarity weighting with ratio-based scoring, and add a weight floor so no off-target is ever fully "free."

```
weight[i] = max(dissimilarity(target, offtarget_i) ^ power, floor)
weighted_bg = sum(weight[i] * activity[i]) / sum(weight[i])
score = target_mean / (weighted_bg + ε)
```

The `floor` (e.g., 0.15) ensures that even spinal cord neural tube (most similar to MHB, dissimilarity-based weight = 0.01) still gets penalized with weight = 0.15. This prevents the "free neighbor" problem from the pure similarity-weighted approach.

The ratio-based scoring prevents general enhancer uplift.

**Pros**:
- Keeps biological insight (dissimilar off-targets penalized more)
- Floor prevents any off-target from being "free"
- Ratio resists general enhancer uplift
- Most principled combination of all ideas

**Cons**:
- Most hyperparameters: `power`, `floor`, `ε`, `λ`
- Requires tuning the floor — too high reverts to simple, too low reverts to pure similarity-weighted

**Suggested defaults**:
- `power = 2.0` (quadratic dissimilarity, same as current)
- `floor = 0.15` (ensures ~15% penalty even for most similar neighbors)
- `ε = 0.1` (numerical stability for ratio)
- `λ = 1.0`

**Implementation**: Modify `SimilarityWeightedLoss._compute_offtarget_weights()` to clamp weights with `np.maximum(weights, floor)`, and change `evaluate()` to use ratio instead of difference.

---

## Experiment Priority

Based on implementation complexity and expected impact:

| Priority | Schema | Why |
|----------|--------|-----|
| 1 | **Schema 3 (min-gap)** | One-line change, directly attacks worst-case specificity, no new hyperparameters |
| 2 | **Schema 5 (hybrid weighted ratio + floor)** | Most principled, addresses all failure modes, but more hyperparameters to tune |
| 3 | **Schema 4 (ratio-based)** | Good general improvement, but doesn't leverage similarity knowledge |
| 4 | **Schema 2 (two-tier)** | Solid but more ad-hoc than Schema 5 |
| 5 | **Schema 1 (inverse weighting)** | Interesting but biologically backwards; Schema 2/5 are strictly better |

## Proposed Benchmark

Run each schema on the same 5 celltypes from the original benchmark plan:

| Celltype | Specificity Category | Why Test |
|----------|---------------------|----------|
| midbrain hindbrain boundary | Low (gap=2.60) | Primary target — neural, high background |
| notochord | Low (gap~2.3) | Non-neural low specificity |
| head mesenchyme | Medium (gap~3.5) | Borders many tissues |
| otic placode | Medium (gap~3.2) | Sensory, distinct lineage |
| myotome | High (gap~8.2) | Control — already works well |

All with grelu seed=42, 100 iterations, same checkpoint and genomic context.

## References

- `docs/design/ISM_weighted_MHB_example.md` — Detailed MHB experiment results
- `src/agenticcre/design/similarity_weighted_loss.py` — Current SimilarityWeightedLoss implementation
- `src/agenticcre/tools/zebrafish_decima_tools.py` — `optimize_sequence()` with `objective_mode` parameter
- `data/similarities/celltype_similarity_cosine.csv` — 154x154 celltype similarity matrix
