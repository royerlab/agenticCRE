# MHB Objective Function Benchmark: 8-Way Comparison

> **Corrections before you read this.** This is a single-job benchmark, one run per
> objective, from one start sequence (gReLU seed 42) on the legacy chr4 + EBFP reporter
> scaffold. It is kept because `src/agenticcre/sdk/prompts.py` and `src/agenticcre/sdk/qc.py`
> cite it as the source of the objective default. Three bounds apply to every number below.
>
> - **The absolute target and background values are legacy-scaffold values.** They are not
>   comparable to a number measured on the pIGLET14a reporter. See
>   [`docs/limitations.md` §4](../limitations.md).
> - **n = 1 per objective.** The table has no replicate and no error bar, so a gap between two
>   adjacent rows is not a measured difference.
> - **The ratio and off-target counts here disagree with other sources in the project.** Quote
>   them from this file only, and name this file as the source.
>
> What the file supports is the choice of `log_gap` as the default objective, on the strength of
> the per-cell-type profile rather than the aggregate ratio.

**Date**: 2026-02-27 (initial), **Updated**: 2026-03-03 (Round 2: CODA-inspired + log-gap)
**Branch**: `obj-functions`
**Target**: midbrain hindbrain boundary (MHB) at 16hpf

## Summary

We benchmarked 8 objective functions for ISM-based enhancer design on MHB, a "hard" neural celltype with low baseline specificity. All runs used identical starting conditions (grelu seed=42, 200bp, 100 iterations) to enable fair comparison.

**Result (Round 2 update)**: **Log-gap** (`log(T+ε) - log(B+ε)`) is the best overall objective for lightsheet imaging. It achieves the best specificity ratio (3.74x) with only 4/24 off-targets above 50% of target — the cleanest per-celltype profile of any objective. CODA-style bending functions **do not transfer** to the many-off-target setting (24 off-targets vs CODA's 2).

| Objective | Target | Background | Gap | Ratio | >50% T | >25% T | Verdict |
|-----------|--------|-----------|-----|-------|--------|--------|---------|
| Simple | **4.94** | 2.34 | **2.60** | 2.11x | 8/24 | 24/24 | Best raw gap, high bg |
| Similarity-weighted | 4.34 | 2.63 | 1.72 | 1.65x | 16/24 | 24/24 | Neural neighbors rise freely |
| Min-gap (Schema 3) | 0.43 | 0.29 | 0.14 | 1.49x | 24/24 | 24/24 | Collapsed to low expression |
| Hybrid ratio (Schema 5) | 1.72 | 0.47 | 1.26 | 3.69x | — | — | Best ratio, low magnitude |
| Two-phase | 2.24 | 0.87 | 1.37 | 2.59x | 6/24 | 16/24 | Good balance |
| Bent min-gap (CODA) | 0.007 | 0.006 | 0.001 | — | — | — | **Collapsed** (worse than min-gap) |
| Bent mean-gap | 3.97 | 2.04 | 1.93 | 1.94x | 10/24 | 24/24 | High expression, poor specificity |
| **Log-gap** | **1.68** | **0.44** | 1.24 | **3.74x** | **4/24** | **7/24** | **Best for imaging** |

### Per-celltype profile analysis (critical)

The aggregate metrics (gap, ratio) are **insufficient** — you must examine the per-celltype prediction distribution. See [Per-Celltype Profile Analysis](#per-celltype-profile-analysis) below.

---

## Experimental Setup

All 4 runs shared identical parameters:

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

**Only difference**: the objective function scored during ISM.

| Run | Objective | Formula | Key Parameters |
|-----|-----------|---------|----------------|
| Simple | `target - bg_mean` | Equal penalty on all off-targets | lambda=1.0 |
| Similarity-weighted | `target - λ * weighted_bg_mean` | dissimilarity^power weighting | power=2.0, lambda=1.0 |
| Min-gap (Schema 3) | `target - λ * mean(top_K_bg)` | Worst-case off-target suppression | top_k=3, lambda=1.0 |
| Hybrid ratio (Schema 5) | `target / (weighted_bg + ε)` | Ratio scoring + similarity floor | power=2.0, floor=0.15, ε=0.1 |
| Two-phase | Phase 1: `target - bg_mean`, Phase 2: `target / (weighted_bg + ε)` | Simple then ratio | switch at round 50, power=2.0, floor=0.15, ε=0.1 |

---

## Trajectory Comparison

### Key rounds

| Round | Simple T | Simple BG | SimWt T | SimWt BG | MinGap T | MinGap BG | Hybrid T | Hybrid BG |
|-------|----------|-----------|---------|----------|----------|-----------|----------|-----------|
| 1 | 0.30 | 0.27 | 0.30 | 0.27 | 0.05 | 0.02 | 0.30 | 0.27 |
| 5 | 0.82 | 0.72 | 0.81 | 0.72 | 0.04 | 0.01 | 0.81 | 0.72 |
| 10 | 1.38 | 1.22 | 1.37 | 1.22 | 0.04 | 0.01 | 1.13 | 0.99 |
| 20 | 2.52 | 2.16 | 2.52 | 2.16 | 0.03 | 0.01 | 1.60 | 1.33 |
| 30 | 3.20 | 2.43 | 3.11 | 2.31 | 0.01 | 0.00 | 0.68 | 0.35 |
| 50 | 4.00 | 2.49 | 4.28 | 2.75 | 0.04 | 0.03 | 1.54 | 0.53 |
| 75 | 4.66 | 2.36 | 4.29 | 2.58 | 0.20 | 0.14 | 1.66 | 0.45 |
| 100 | 4.94 | 2.34 | 4.34 | 2.63 | 0.43 | 0.29 | 1.72 | 0.47 |

### Trajectory plots

See `results/mhb_trajectory_comparison.png` (2x2: target, background, gap, ratio) and `results/mhb_target_vs_bg_overlay.png` (all target/background on one axis).

---

## Per-Objective Analysis

### 1. Simple Baseline — Best Raw Gap

**Final**: target=4.94, bg=2.34, gap=2.60, ratio=2.11x

The simple objective drives the strongest absolute target expression and achieves the largest raw specificity gap. Both target and background rise together for the first ~30 rounds (the "general enhancer uplift" phase), then the optimizer finds mutations that differentially benefit MHB over the mean background, causing the gap to widen from rounds 30-100.

**Why it works for MHB**: At 16hpf, 17/24 background celltypes are non-neural. The mean background is dominated by non-neural types that are easy to suppress. The simple objective inadvertently fights neural neighbor co-activation because these neighbors also contribute to the mean.

### 2. Similarity-Weighted — Neural Neighbors Rise Freely

**Final**: target=4.34, bg=2.63, gap=1.72 (-33.9% vs simple), ratio=1.65x

The similarity-weighted approach assigns near-zero penalty to neural neighbors (spinal cord neural tube: weight=0.01, optic vesicle: 0.05) and high penalty to non-neural types (periderm: 0.45). This is biologically correct but counterproductive for MHB specificity.

**Failure mode**: Neural off-targets rise freely with MHB due to shared regulatory logic, pulling up the unweighted background mean. The optimizer spends budget suppressing non-neural types instead of maximizing target expression.

**Detailed analysis**: See `docs/design/ISM_weighted_MHB_example.md`.

### 3. Min-Gap (Schema 3) — Collapsed to Low Expression

**Final**: target=0.43, bg=0.29, gap=0.14, ratio=1.49x

The min-gap objective (`target - mean(top_3_bg)`) was the biggest failure. Expression collapsed to near-zero across all celltypes.

**Failure mode**: The optimizer got trapped in a low-expression regime. The formula `target - max(top3_bg)` means that any mutation boosting the target also tends to boost the worst off-target by a similar amount. The gradient signal is extremely weak — the score at round 1 was essentially 0, and it only crawled to 0.055 by round 100.

The fundamental problem: for MHB, the worst off-targets are always neural neighbors that share regulatory logic with MHB. You can't boost MHB without also boosting spinal cord neural tube. The simple objective sidesteps this by averaging over all 24 background types, diluting the neural neighbor effect.

**Lesson**: Min-gap/worst-case objectives are too aggressive for greedy ISM. The objective landscape is nearly flat (mutations that help target help worst off-target equally), so the optimizer has no directional signal and drifts aimlessly.

### 4. Hybrid Ratio (Schema 5) — Best Ratio, Low Magnitude

**Final**: target=1.72, bg=0.47, gap=1.26, ratio=3.69x

The hybrid ratio achieved the best target/background ratio by a wide margin (3.69x vs 2.11x for simple). However, absolute expression is much lower (target=1.72 vs 4.94).

**Three-phase trajectory** (see `results/mhb_hybrid_ratio_trajectory.png`):

1. **Rounds 1-20 (growth phase)**: Both target and background rise normally, tracking the simple/similarity-weighted trajectories closely. Ratio slowly improves from ~1.0x to ~1.2x.

2. **Rounds 20-30 (phase transition)**: The optimizer discovers that crashing background expression is the fastest way to improve the ratio. Target drops from 1.60 to 0.68, background crashes from 1.33 to 0.35. This is the **low-expression trap**: `target=0.7 / (bg=0.35 + 0.1) = 1.55` scores better than `target=1.6 / (bg=1.3 + 0.1) = 1.14`.

3. **Rounds 30-75 (recovery + saturation)**: Target slowly recovers to ~1.72 while background stays low (~0.45). Ratio climbs from 1.6x to 3.5x.

4. **Rounds 75-100 (oscillation)**: The optimizer ping-pongs between two single-base variants every round, alternating between (target=1.66, bg=0.45) and (target=1.72, bg=0.47). Fully converged/stuck.

**Failure mode**: The ratio objective is scale-invariant by design — it rewards `target=0.1, bg=0.01` equally to `target=5.0, bg=0.5`. Without a magnitude floor, the optimizer finds it easier to suppress background than to lift target, converging to low-expression, high-ratio solutions.

**The floor partially worked**: The similarity floor (0.15) clamped 4/24 off-target weights (the closest neural neighbors), preventing them from being completely free. But it couldn't fix the more fundamental issue of ratio-based scoring preferring low-magnitude solutions.

### 5. Two-Phase (Simple → Hybrid Ratio) — Best Balance

**Final**: target=2.24, bg=0.87, gap=1.37, ratio=2.59x

The two-phase approach successfully avoided the low-expression trap by building up expression first (Phase 1: simple gap, rounds 1-50), then switching to ratio-based refinement (Phase 2: hybrid weighted ratio, rounds 51-100).

**Phase 1 trajectory (rounds 1-50)**: Tracks the simple baseline closely. By round 50: target=3.48, bg=2.00, gap=1.48. The optimizer built strong expression using the same mutations the simple objective would choose.

**Phase transition (round 50→51)**: When the objective switches from additive (`target - bg`) to ratio (`target / (weighted_bg + ε)`), the optimizer's mutation preferences change dramatically. The score jumps from 1.48 (gap) to 1.98 (ratio), but crucially, the optimizer now starts making different choices — mutations that improve the ratio rather than the absolute gap.

**Phase 2 trajectory (rounds 51-100)**: Target drops from 3.48 to 2.24, background drops from 2.00 to 0.87. Unlike the pure hybrid ratio run where background crashed to near-zero, the two-phase run starts Phase 2 at a much higher expression level, so the optimizer doesn't need to crash everything down. Instead, it selectively suppresses background while retaining more target signal.

**Oscillation (rounds ~80-100)**: Same ping-pong pattern as pure hybrid ratio, alternating between (target=2.08, bg=0.80) and (target=2.24, bg=0.87). The greedy ISM hits a local optimum and can't escape.

**Comparison with pure hybrid ratio**:

| Metric | Pure hybrid ratio | Two-phase | Improvement |
|--------|------------------|-----------|-------------|
| Target mean | 1.72 | **2.24** | +30% |
| Background mean | **0.47** | 0.87 | +85% (worse) |
| Raw gap | 1.26 | **1.37** | +9% |
| Ratio | **3.69x** | 2.59x | -30% (trade-off) |

The two-phase approach trades some ratio for significantly higher target expression. Whether this is better depends on the detection threshold (see "What Are We Actually Optimizing For?" section below).

---

## GPU Hardware Note

The min-gap job ran on an NVIDIA H200 (144GB) at ~80s/iter, while the hybrid ratio job ran on an NVIDIA A40 (49GB) at ~198s/iter. The 2.5x speed difference is entirely due to GPU hardware, not the objective function. The per-iteration scoring math (numpy operations) is negligible compared to the ~600 forward passes through Decima per round.

| Job | GPU | Per-round | Total |
|-----|-----|-----------|-------|
| Simple | H200 | ~80s | ~2h |
| Similarity-weighted | H200 | ~80s | ~2h |
| Min-gap (Schema 3) | H200 | ~80s | ~2.3h |
| Hybrid ratio (Schema 5) | A40 | ~198s | ~5.6h |
| Two-phase | H200 | ~73s | ~2h |

---

## Conclusions

1. **Simple remains king for raw specificity gap** (2.60), but has the highest background (2.34). If most off-targets are above the detection threshold, the designed enhancer will appear as a "general neural enhancer" in the microscope.

2. **Two-phase is the best balanced approach.** It achieves higher target expression than pure hybrid ratio (+30%), a better ratio than simple (2.59x vs 2.11x), and background ~3x lower than simple (0.87 vs 2.34). The gap (1.37) is lower than simple but the imaging outcome may be better because more off-targets may fall below the detection threshold.

3. **The "general enhancer uplift" problem is fundamental for MHB.** Mutations that boost MHB inevitably boost neural neighbors. The alternative objectives address this differently but all sacrifice absolute target expression to varying degrees.

4. **Ratio-based scoring (Schema 5) has the best *relative* specificity** (3.69x) but falls into a low-expression trap. The two-phase approach successfully mitigates this by building expression first.

5. **Min-gap (Schema 3) is unsuitable for greedy ISM.** The worst-case off-target tracks the target too closely, creating a flat optimization landscape.

6. **Greedy ISM oscillation is a universal problem.** All ratio-based runs (hybrid ratio, two-phase) converge to an oscillating state where the optimizer ping-pongs between two single-base variants. This is a limitation of the greedy search, not the objective function. Stochastic methods (simulated annealing, genetic algorithms) or beam search could potentially escape these local optima.

7. **The right objective depends on the detection threshold.** Without knowing where the autofluorescence floor is in Decima units, we can't definitively say which objective produces the best experimental outcome. Calibration experiments are needed (see next section).

---

## What Are We Actually Optimizing For? (Imaging-Aware Considerations)

The benchmark above reveals a deeper question: none of our objectives directly optimize for what matters experimentally. The designed enhancers will drive fluorescent protein (EBFP) expression in zebrafish embryos imaged by **lightsheet microscopy**. The actual readout is fluorescence intensity per cell/tissue, which means the optimization metric should be grounded in imaging physics, not just abstract prediction scores.

### The imaging readout

What the microscope sees per voxel:

```
observed_signal = FP_expression + autofluorescence + detector_noise
```

For a tissue to be "visible" as expressing the construct, the FP signal must exceed a **detection threshold**:

```
FP_expression > autofluorescence + k * noise    (for some SNR threshold k)
```

This creates three distinct concerns that our current objectives handle differently:

| Concern | What matters | Which objective addresses it? |
|---------|-------------|------------------------------|
| **Target must be bright enough** | Absolute expression above autofluorescence floor | Simple gap (drives high target) |
| **Off-targets should be invisible** | Off-target expression below autofluorescence floor | Hybrid ratio (keeps bg low) |
| **If off-targets are visible, contrast matters** | Visual distinguishability in the image | Ratio or log-contrast |

### Why current objectives miss the mark

- **Simple gap** (`T - BG`): Achieves the highest target expression (4.94) but background is also high (2.34). If the detection floor is ~1.0 Decima units, most off-targets are *visible* in the image — the enhancer is strong but not clean.

- **Hybrid ratio** (`T / (wBG + ε)`): Keeps background very low (0.47), potentially below detection — the image might look *cleaner* despite lower target signal (1.72). But if 1.72 is also near the detection floor, the target itself may be dim.

- **The ideal outcome**: Target well above detection threshold, all off-targets below it. This is a **constrained optimization** problem, not a simple scalar objective.

### Imaging-aware objective candidates

**Threshold-penalized gap** — only penalize off-targets above detection:
```
score = target_mean - λ * mean(max(bg_activity - threshold, 0))
```
Off-targets already below the detection floor contribute zero penalty. No optimization budget wasted pushing invisible things further down.

**Log-contrast** — matches visual perception:
```
score = log(target + ε) - log(bg + ε)
```
Log-space difference equals ratio in linear space. This is how cameras and eyes perceive contrast. Has a natural magnitude bias: `log(5) - log(2.5) = 0.69` while `log(0.1) - log(0.05) = 0.69` — same score, but the first is clearly more useful experimentally.

**Target-floor + ratio hybrid** — smooth version of two-phase:
```
if target_mean > min_expression:
    score = target_mean / (bg_mean + ε)       # refine specificity
else:
    score = target_mean - bg_mean              # build expression first
```

### Open calibration questions

To design a truly imaging-aware objective, we need two pieces of information we currently lack:

1. **Decima units → fluorescence calibration**: What does a Decima prediction of 1.0, 2.0, 5.0 correspond to in fluorescence AU? This can be calibrated by:
   - Running Decima on endogenous genes with known expression patterns
   - Running Decima on known reporter constructs (e.g., existing transgenic lines expressing eGFP/mCherry) where fluorescence intensity has been measured
   - Rough mapping: Decima prediction at the endogenous locus → known in-situ or lightsheet signal

2. **Autofluorescence / detection threshold in Decima units**: Below what predicted expression level is a tissue effectively invisible in lightsheet imaging? This can be estimated by:
   - Literature search on existing zebrafish transgenic constructs (e.g., Tg lines expressing eGFP under tissue-specific promoters) — what promoter strengths produce visible vs. invisible signal?
   - Empirical measurement: image wild-type embryos to quantify autofluorescence per tissue at relevant wavelengths (EBFP channel)
   - Cross-reference with Decima predictions for the regulatory elements used in those transgenic lines

Once we have even a rough calibration (e.g., "Decima > 2.0 is reliably visible, Decima < 0.5 is invisible"), we can design a threshold-aware objective that directly optimizes for the experimental outcome: bright target, dark off-targets.

---

## Round 2: CODA-Inspired + Log-Gap (2026-03-03)

### Motivation

The literature review (`objective-function-lit-search.md`) identified CODA's bent-MinGap (Gosai et al., Nature 2024) as the most experimentally validated objective (94.1% success rate). We also identified log-gap (Castillo-Hair et al., 2025) as a simple candidate. We implemented and tested 4 new modes.

### New objectives tested

| Objective | Formula | Rationale |
|-----------|---------|-----------|
| `bent_min_gap` | `α*g(T) - g(max(BG))`, g(x)=x-e^(-x)+1 | Direct CODA port, bending on both sides, strict max |
| `bent_mean_gap` | `α*g(T) - g(BG_mean)` | Adapted for 24 off-targets: bending on mean bg |
| `bent_offtarget_gap` | `α*T - g(top3_BG)` | One-sided bending: linear target, bent off-target |
| `log_gap` | `log(T+ε) - log(BG_mean+ε)` | Log fold-change, compresses extremes |

### Results

**Bending functions do NOT transfer from CODA's 2-offtarget setting to our 24-offtarget setting.**

- `bent_min_gap` (CODA direct port): Collapsed **worse than unbent min_gap** — target=0.007 by round 28. Cancelled early. The bending function's steep gradient near zero (`g'(0)≈2`) accelerates the collapse because both target and worst off-target are pushed toward zero.
- `bent_offtarget_gap` (one-sided bending): Also collapsed to target=0.002 by round 20. Even with the target term linear, the worst-case formulation with 24 off-targets makes global suppression the easiest path. Cancelled early.
- `bent_mean_gap`: Did NOT collapse (target=3.97, bg=2.04, gap=1.93). Using mean background avoids the noisy strict-max, but the gap (1.93) doesn't translate to specificity — 10/24 off-targets above 50% of target, and neural tube actually exceeded MHB (4.23 vs 3.97).

**Log-gap is the clear winner.**

- `log_gap`: target=1.68, bg=0.44, gap=1.24, ratio=3.74x. Only 4/24 off-targets above 50% of target. Healthy expression that plateaus stably around round 50 with no oscillation.

### Why bending collapsed: the CODA mismatch

CODA had **3 cell types** (1 target + 2 off-targets). With 2 off-targets, `max(off-targets)` is a meaningful signal — it tracks one specific competitor. With **24 off-targets**, the max is dominated by whichever off-target is highest, and that identity changes from round to round. The bending function makes this worse because `g'(x) = 1 + e^{-x}` ≈ 2 near zero — so driving everything to zero is doubly rewarded.

### Why log-gap works

`score = log(T+ε) - log(B+ε) = log((T+ε)/(B+ε))` is mathematically equivalent to log fold-change. Key properties:
- At low expression, differences are amplified (log is steep near zero) → strong signal to create separation
- At high expression, log compresses extremes → no incentive to push target past the point of diminishing returns
- Uses mean background → stable, not noisy like worst-case
- The ε=0.1 prevents the log singularity without creating the ratio objective's low-expression trap

---

## Per-Celltype Profile Analysis

**This analysis is essential for evaluating any objective function.** Aggregate metrics (gap, ratio) can be misleading — an objective can have a great ratio while having specific off-targets that are brighter than the target.

### Method

For each optimized sequence, we ran a single forward pass through Decima and extracted predictions for all 25 celltypes at 16hpf.

### Key findings

**Log-gap off-target distribution (the 4 stubborn ones are all neural):**

| Cell type | Log-gap pred | % of target | Simple pred |
|-----------|-------------|-------------|-------------|
| **MHB (target)** | **1.68** | **100%** | **4.94** |
| telencephalon | 1.48 | 88% | 3.12 |
| neural tube | 1.09 | 65% | 4.87 |
| spinal cord neural tube | 1.06 | 63% | 3.71 |
| floor plate | 0.72 | 43% | 2.45 |
| trigeminal placode | 0.90 | 53% | 4.85 |
| *All other 19 celltypes* | *< 0.44* | *< 26%* | *1.3–2.7* |

The neural off-targets are biologically expected — MHB shares regulatory grammar with other brain regions. Log-gap suppressed all non-neural tissues to near-background while maintaining the biological reality that neural tissues are harder to separate.

**Bent mean-gap has a fatal flaw**: neural tube (4.23) exceeded MHB (3.97). The optimizer built a general neural enhancer, not an MHB-specific one.

**Simple baseline**: 8/24 off-targets above 50% of target, ALL 24 above 25%. Under the microscope, the whole embryo would glow.

### The critical lesson

> **Evaluating an objective function requires per-celltype profile analysis, not just aggregate metrics.** An objective with gap=1.93 (bent_mean_gap) is worse than one with gap=1.24 (log_gap) because the distribution matters: 10/24 off-targets bright vs 4/24.

### File references for this analysis

| File | Description |
|------|-------------|
| `results/celltype_profile_comparison/summary.json` | Per-objective summary statistics |
| `results/celltype_profile_comparison/per_celltype_predictions.csv` | Full prediction table |
| `results/celltype_profile_comparison/per_task_predictions.csv` | Per-task (raw) predictions |
| `scripts/run-ISM/analyze_celltype_profiles.py` | Analysis script |

---

## Proposed Next Steps

### Optimization experiments

1. **Two-phase optimization** *(completed)*: Simple for 50 rounds then hybrid ratio for 50 rounds. Successfully avoids the low-expression trap. Final: target=2.24, bg=0.87, ratio=2.59x. See analysis above.

2. **Schema 2 (two-tier penalty)**: `target - λ_base * bg_mean - λ_similar * neural_bg_mean`. Keeps the simple gap's advantage while adding extra pressure on neural neighbors specifically. May be the sweet spot.

3. **Test on non-neural celltypes**: MHB is the hardest case (neural target, mostly non-neural background). Celltypes like notochord or head mesenchyme may benefit more from similarity-aware objectives.

4. **Increase Schema 5's epsilon**: Using ε=1.0 instead of 0.1 would make the ratio scoring behave more like additive scoring at low expression levels, potentially avoiding the phase transition.

### Calibration (prerequisite for imaging-aware objectives)

5. **Decima → fluorescence calibration**: Run Decima on known reporter constructs / endogenous genes and compare predictions to measured lightsheet fluorescence or in-situ data. Even a rough mapping (e.g., "Decima 2.0 ≈ moderate eGFP signal") would be valuable.

6. **Detection threshold estimation**: Literature search on existing zebrafish transgenic eGFP/mCherry lines to estimate what promoter strengths produce visible vs. invisible signal in lightsheet. Cross-reference with Decima predictions for those regulatory elements.

7. **Implement threshold-penalized objective**: Once we have a rough detection threshold, implement `score = target - λ * mean(max(bg - threshold, 0))` — directly optimizes for "bright target, invisible off-targets."

---

## File References

| File | Description |
|------|-------------|
| `results/mhb_trajectory_comparison.png` | 2x2 trajectory comparison (all 4 objectives) |
| `results/mhb_target_vs_bg_overlay.png` | Target vs background overlay (solid/dotted) |
| `results/mhb_hybrid_ratio_trajectory.png` | Schema 5 detail with phase transition markers |
| `results/mhb_min_gap/trajectory.csv` | Schema 3 full trajectory (100 rounds) |
| `results/mhb_min_gap/summary.json` | Schema 3 summary |
| `results/mhb_hybrid_ratio/trajectory.csv` | Schema 5 full trajectory (100 rounds) |
| `results/mhb_hybrid_ratio/summary.json` | Schema 5 summary |
| `results/mhb_two_phase/trajectory.csv` | Two-phase trajectory (with `phase` column) |
| `results/mhb_two_phase/summary.json` | Two-phase summary |
| `results/mhb_similarity_weighted/trajectory.csv` | Similarity-weighted trajectory |
| `docs/design/ISM_weighted_MHB_example.md` | Detailed MHB sim-weighted analysis |
| `docs/design/obj-function-variant-ideas-Feb2026.md` | Original 5 schema proposals |
| `scripts/run-ISM/plot_mhb_trajectory_comparison.py` | Plotting script |
| `scripts/run-ISM/` | All MHB run scripts and SLURM submissions |
| `results/mhb_log_gap/trajectory.csv` | Log-gap trajectory (100 rounds) |
| `results/mhb_bent_mean_gap/trajectory.csv` | Bent mean-gap trajectory (100 rounds) |
| `results/mhb_bent_min_gap/trajectory.csv` | Bent min-gap trajectory (28 rounds, cancelled) |
| `results/celltype_profile_comparison/` | Per-celltype prediction profiles for all objectives |
| `src/agenticcre/tools/zebrafish_decima_tools.py` | `optimize_sequence()` with all 8 modes |
