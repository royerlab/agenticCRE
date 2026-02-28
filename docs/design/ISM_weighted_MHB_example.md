# Similarity-Weighted ISM for Midbrain Hindbrain Boundary (MHB)

**Date**: 2026-02-26
**Branch**: `obj-functions`
**Comparison**: Simple vs Similarity-Weighted objective for MHB enhancer design at 16hpf

## Motivation

The standard ISM objective (`target_mean - background_mean`) treats all off-target celltypes equally. The hypothesis is that weighting off-target penalties by celltype **dissimilarity** should improve specificity for hard celltypes by:

- Allowing biologically expected co-activation in similar celltypes (low penalty for neural neighbors of MHB)
- Aggressively suppressing activation in unrelated celltypes (high penalty for muscle, blood, skin)

MHB was chosen because it showed "mild" specificity in prior runs (final gap ~2.6, compared to myotome's ~8.2).

## Experimental Setup

Both runs used **identical** parameters to ensure a fair comparison:

| Parameter | Value |
|-----------|-------|
| Starting sequence | gReLU seed=42 (200bp) |
| Checkpoint | `pretrained_decima-human_rep0_lr3e-05_seed42/version_0` |
| Cargo | EBFP (720bp) |
| Genomic context | chr4:29480218, window=524kb, offset=163840 |
| Max iterations | 100 |
| Early stopping patience | 50 |
| Min improvement | 0.001 |
| ISM strategy | Greedy (test all 3 alt bases at each of 200 positions per round) |

**Only difference**: the objective function.

| Setting | Objective |
|---------|-----------|
| Simple (baseline) | `score = target_mean - background_mean` |
| Similarity-weighted | `score = target_mean - λ * weighted_background_mean` (power=2.0, λ=1.0) |

Baseline results from: `agenticCRE/results/reproduce-mhb/`
Weighted results from: `agenticCRE-obj-functions/results/mhb_similarity_weighted/`

## Similarity Weights

The similarity-weighted loss computes dissimilarity weights for each off-target celltype:

```
weight = ((1 - normalized_similarity) ^ power)
normalized_similarity = (raw_cosine_similarity + 1) / 2   # map [-1,1] → [0,1]
```

Similarity was computed from PCA embeddings (50 components) of the Zebrahub scRNA-seq atlas (154 celltypes, cosine similarity).

### Neural vs Non-Neural Background at 16hpf

**Neural neighbors** (7/24 background tasks) — barely penalized:

| Task | Celltype | Raw Sim | Weight |
|------|----------|---------|--------|
| 82 | spinal cord neural tube | +0.785 | **0.0115** |
| 76 | optic vesicle | +0.559 | 0.0485 |
| 83 | telencephalon | +0.552 | 0.0503 |
| 74 | neural tube | +0.453 | 0.0749 |
| 64 | floor plate | +0.099 | 0.2029 |
| 73 | neural crest | +0.068 | 0.2170 |
| 61 | brain | -0.111 | 0.3086 |

**Non-neural** (17/24 background tasks) — heavily penalized:

| Task | Celltype | Raw Sim | Weight |
|------|----------|---------|--------|
| 79 | periderm | -0.336 | **0.4464** |
| 63 | ectodermal cell | -0.305 | 0.4256 |
| 69 | lateral mesoderm | -0.284 | 0.4119 |
| 66 | head mesenchyme | -0.232 | 0.3796 |
| 60 | adaxial cell | -0.225 | 0.3753 |
| 67 | heart | -0.192 | 0.3553 |
| 72 | myotome | -0.184 | 0.3502 |
| ... | *(12 more non-neural)* | ... | 0.22–0.45 |

**Weight statistics**:
- Neural neighbors: mean weight = 0.13 (barely penalized)
- Non-neural: mean weight = 0.34 (heavily penalized)
- Ratio: 2.6x difference

## Trajectory Comparison

| Round | Simple Target | Simple BG | Simple Gap | Weighted Target | Weighted BG | Weighted Gap |
|-------|--------------|-----------|------------|----------------|-------------|--------------|
| 1 | 0.2975 | 0.2715 | 0.0259 | 0.2975 | 0.2716 | 0.0259 |
| 5 | 0.8153 | 0.7206 | 0.0948 | 0.8145 | 0.7198 | 0.0947 |
| 10 | 1.3750 | 1.2194 | 0.1556 | 1.3746 | 1.2191 | 0.1556 |
| 20 | 2.5219 | 2.1600 | 0.3618 | 2.5221 | 2.1602 | 0.3619 |
| 30 | 3.2044 | 2.4261 | 0.7783 | 3.1072 | 2.3082 | 0.7990 |
| 50 | 3.9952 | 2.4949 | 1.5003 | 4.2798 | 2.7455 | 1.5343 |
| 75 | 4.6636 | 2.3577 | 2.3059 | 4.2874 | 2.5806 | 1.7067 |
| 100 | 4.9402 | 2.3430 | 2.5973 | 4.3429 | 2.6258 | 1.7171 |

Note: trajectories diverge around round 30, when the optimizer starts making different mutation choices.

## Final Results

| Metric | Simple | Similarity-Weighted | Diff |
|--------|--------|-------------------|------|
| Target mean | **4.9402** | 4.3429 | -0.5974 |
| Background mean (equal weight) | **2.3430** | 2.6258 | +0.2828 |
| Raw specificity gap (T - BG) | **2.5973** | 1.7171 | **-33.9%** |
| Target/Background ratio | **2.11x** | 1.65x | — |

**The similarity-weighted objective produced a worse raw specificity gap for MHB.**

## Analysis: Why Did It Not Help?

### 1. Neural neighbors rose freely

With near-zero penalty on neural celltypes (spinal cord: weight=0.01, optic vesicle: 0.05), these off-targets were essentially unconstrained. Their activity rose along with MHB's, pulling up the unweighted background mean from 2.34 to 2.63.

### 2. Target activity was lower

The weighted objective spent optimization budget suppressing non-neural off-targets (periderm, ectodermal cell, lateral mesoderm) rather than maximizing absolute target expression. Final target: 4.34 vs 4.94.

### 3. MHB's problem isn't neural specificity

MHB is a neural celltype. At 16hpf, 17/24 background celltypes are already non-neural. The simple objective already effectively penalizes these "easy" off-targets. The similarity-weighted approach relaxed penalty on the 7 neural neighbors — which is biologically sensible but doesn't help the raw gap metric because these neural types co-activate with MHB regardless.

### 4. The "general enhancer" problem persists

The core challenge for MHB is that mutations that boost MHB tend to boost neural activity broadly. The weighted objective tolerates this co-activation (by design), but the simple objective fights it — and fighting it actually produces better numerical specificity.

## Conclusions

1. **Similarity weighting did what it was designed to do**: it differentiated between biologically similar and dissimilar off-targets. The weights are biologically correct (spinal cord neural tube is most similar to MHB, periderm is most dissimilar).

2. **But it didn't improve raw specificity for MHB**. The main "confounders" for MHB are neural neighbors that the weighted objective intentionally tolerates. This tolerance raises the unweighted background mean.

3. **The approach may work better for**:
   - Celltypes where the confounders are **similar** celltypes (e.g., distinguishing myotome from somite)
   - Metrics that account for biological relationships (e.g., "specificity relative to non-neural celltypes")
   - Multi-objective formulations that separately track neural vs non-neural background

4. **Future directions**:
   - Run the full 5-celltype benchmark (MHB, notochord, head mesenchyme, otic placode, myotome) to test if non-neural celltypes benefit more
   - Try higher `lambda_offtarget` (e.g., 1.5, 2.0) to increase penalty on dissimilar off-targets while keeping the weighting scheme
   - Consider a **hybrid objective**: simple gap + weighted penalty bonus, to get the best of both
   - Analyze per-celltype activity profiles (not just means) to see if the weighted design has a qualitatively different off-target pattern
   - Compare motif content between the two designed sequences

## File References

| File | Description |
|------|-------------|
| `results/mhb_similarity_weighted/trajectory.csv` | Weighted run trajectory (100 iterations) |
| `results/mhb_similarity_weighted/summary.json` | Weighted run summary |
| `results/mhb_similarity_weighted/optimized_sequence.txt` | Final weighted sequence |
| `data/similarities/celltype_similarity_cosine.csv` | 154x154 similarity matrix |
| `data/task_to_celltype_mapping.json` | Decima task index → celltype mapping |
| `src/agenticcre/tools/zebrafish_decima_tools.py` | `optimize_sequence()` with `objective_mode` parameter |
| `src/agenticcre/design/similarity_weighted_loss.py` | `SimilarityWeightedLoss` class |
