# Objective Function Selection for Lightsheet Imaging of Synthetic CREs

**Date**: 2026-03-13
**Authors**: Yang-Joon Kim
**Status**: Analysis complete, detection threshold calibration pending

---

## Motivation

We are designing synthetic cis-regulatory elements (CREs) to drive fluorescent protein (FP) expression in specific zebrafish cell types, imaged with lightsheet microscopy. The choice of optimization objective function determines the tradeoff between **expression strength** (brightness) and **cell-type specificity** (contrast against off-target tissues).

This document synthesizes:
1. A literature survey of objective functions used in CRE/enhancer design
2. Our 8-way objective function benchmark on MHB at 16hpf
3. Seed exploration data comparing simple-gap vs log-gap ISM optimization
4. Sequence length concatenation experiments resolving the brightness concern
5. Practical considerations for lightsheet microscopy readouts

**Related documents:**
- [`objective-function-lit-search.md`](objective-function-lit-search.md) — 13-paper survey with exact formulations
- [`MHB_objective_function_benchmark.md`](MHB_objective_function_benchmark.md) — 8-way comparison with per-celltype profiles
- [`objective-function-evaluation-protocol.md`](../lessons/objective-function-evaluation-protocol.md) — Mandatory per-celltype analysis protocol
- [`sequence-length/sequence-length-comparison-report.md`](sequence-length/sequence-length-comparison-report.md) — Concatenation experiment (simple-gap vs log-gap at 200–1000bp)

---

## Table of Contents

1. [Taxonomy of Objective Functions in the Literature](#1-taxonomy-of-objective-functions)
2. [Key Papers and Their Formulations](#2-key-papers-and-their-formulations)
3. [MPRA vs Lightsheet Imaging: Why the Readout Matters](#3-mpra-vs-lightsheet-imaging)
4. [Empirical Evidence: Simple-Gap vs Log-Gap Seed Exploration](#4-empirical-evidence-seed-exploration)
5. [Our Benchmark Results](#5-our-benchmark-results)
6. [Resolving the Brightness Gap: Concatenation Strategy](#6-concatenation-strategy)
7. [Recommendations for Lightsheet Experiments](#7-recommendations)
8. [Open Questions and Future Directions](#8-open-questions)

---

## 1. Taxonomy of Objective Functions

Across the literature, objective functions for cell-type-specific CRE design fall into several families:

| Family | Formula Pattern | Key Property | Representative Papers |
|--------|----------------|-------------|----------------------|
| **Simple gap** | `T - mean(OT)` | Intuitive, stable, favors high expression | gReLU (Lal 2025), COMs (2024) |
| **Min-gap** | `T - max(OT)` | Worst-case guarantee | CODA raw (Gosai 2024) |
| **Bent min-gap** | `g(T) - g(max(OT))` | Asymmetric off-target suppression | CODA optimized (Gosai 2024) |
| **Log-gap** | `log(T+e) - log(mean(OT)+e)` | Scale-invariant, geometric ratio | Castillo-Hair 2025, agenticCRE |
| **L2 target vector** | `\|\|pred - target_vec\|\|²` | Jointly optimizes all cell types | CREsted (Aerts lab, 2025) |
| **Constrained** | `max(T) s.t. OT_i <= δ` | Most principled, auto-balances | Ctrl-DNA (2025) |
| **No explicit penalty** | `Δ(target_class)` only | Relies on model to encode specificity | Taskiran 2024 |
| **Maximize activity** | `T` only | Maximal brightness, no specificity | DeepSTARR (de Almeida 2022) |

---

## 2. Key Papers and Their Formulations

### 2.1 CODA/Malinois (Gosai et al., Nature 2024)

The most experimentally validated CRE design framework (94.1% success rate).

**Objective**: Bent min-gap
```
g(x) = x - e^(-x) + 1           # bending function
bent-MinGap = g(T) - g(max(OT))  # predictions clipped to [-2, 6]
```

- **Context**: 3 cell types only (K562, HepG2, SK-N-SH) — 1 target + 2 off-targets
- **Readout**: MPRA (log2[RNA/DNA])
- **Why it works**: With only 2 off-targets, the `max()` operator is stable. The bending function asymmetrically penalizes off-target activity near zero (steep gradient from `e^(-x)`)
- **Why it failed for us**: With 24 off-targets (Decima, single timepoint), the worst off-target changes identity each round, creating noisy gradients → collapsed to T=0.007 in our benchmark

**Source code**: `boda2/boda/generator/energy.py` — `MinGapEnergy` class

### 2.2 Castillo-Hair et al. (bioRxiv 2025) — Atlas of AI-Designed Enhancers

Closest precedent to our log-gap formulation.

**Objective**:
```
log10(accessibility_target) - mean(log10(accessibility_all_others))
```

- **Context**: 64 biosamples, 500 sequences each, DHS model ensemble
- **Readout**: MPRA validation (STARR-seq)
- **Why it matters**: This is essentially our `log_gap` objective. Successfully designed cell-type-specific enhancers at atlas scale using FastSeqProp + Deep Exploration Networks

### 2.3 Yin, Castillo-Hair, Kreimer (Cell Systems 2025) — Iterative Design-Test-Learn

**Key finding**: Unbounded objectives outperform clipped/bounded ones.

- Round 1 (clipped): `max(OT - T + margin, 0)` → median specificity 4.96
- Round 2 (unbounded): `OT - T` (minimize) → median specificity **5.80**

This supports our observation that log_gap (unbounded, continuous gradient) outperforms min_gap variants (noisy, worst-case).

### 2.4 Taskiran et al. (Nature 2024) — No Explicit Specificity Penalty

Demonstrated that cell-type specificity can emerge from the model alone.

**Objective**: Greedy ISM maximizing only `Δ(target_class_probability)`
- **Context**: DeepFlyBrain model, 81 cell types, Drosophila adult brain
- **Readout**: **Transgenic GFP reporter in vivo** (most similar to our use case)
- **Result**: ~10 mutations converted random 500bp into cell-type-specific enhancer
- **Why it works**: Multi-class model implicitly encodes that increasing one class requires decreasing others. Random sequences contain excess repressor sites; destroying them during ISM naturally yields specificity.

**Relevance**: Suggests that for well-trained multi-output models like Decima, even simple objectives may yield specificity.

### 2.5 CREsted (Aerts lab, bioRxiv 2025) — L2 Vector Matching

Novel formulation validated **in zebrafish**.

**Objective**:
```
minimize ||model(seq) - target_vector||²
```
where `target_vector` has high value at the target cell type and zero elsewhere.

- **Context**: scATAC-seq atlas of zebrafish development
- **Readout**: **In vivo transgenic reporter** in three zebrafish tissues
- **Why interesting**: Jointly optimizes all cell types simultaneously. The L2 norm naturally balances pushing the target up and all off-targets down.

### 2.6 Ctrl-DNA (2025) — Constrained Optimization

The most principled formulation from a mathematical perspective.

**Objective**:
```
maximize E[R_target(X)]
subject to: E[R_i(X)] <= δ_i  for all off-target i
```

**Lagrangian relaxation**: `L(θ,λ) = J_target(θ) - Σ_i λ_i (J_i(θ) - δ_i)`

- Lagrange multipliers automatically learn the right tradeoff weights
- No manual tuning of epsilon, lambda, power parameters
- **Directly maps to the imaging problem**: δ_i = detection threshold

### 2.7 DeepSTARR (de Almeida et al., Nat Genet 2022) — Pure Activity Maximization

**Objective**: Maximize predicted enhancer activity (no specificity term)
- Evolutionary algorithm: 90 generations, 100K population
- Result: Synthetic enhancers 3.6x stronger than strongest natural Drosophila enhancer
- **Caveat**: This is for maximizing STARR-seq signal, not for tissue-specific imaging

### 2.8 Additional Notable Approaches

**TACO (ICLR 2025)**: RL with TFBS SHAP priors — injects biological knowledge via reward shaping

**DNA-Diffusion (Nat Genet 2025)**: Classifier-free guidance — specificity from conditional generation, no explicit objective

**NucleoBench (2025)**: 9-algorithm benchmark across 16 tasks — **AdaBeam** wins on 11/16, suggesting beam search may outperform greedy ISM

---

## 3. MPRA vs Lightsheet Imaging: Why the Readout Matters

This is a critical gap in the literature — **no paper has explicitly discussed how the experimental readout should influence objective function choice**.

### Fundamental Differences

| Property | MPRA (Sequencing) | Lightsheet Imaging |
|----------|-------------------|--------------------|
| Dynamic range | 4-5 orders of magnitude | 2-3 orders (single exposure) |
| Measurement | Population average (millions of cells) | Single-cell, spatial |
| What matters | Fold-change ratio | **Signal above noise floor** |
| Off-target cost | Reduced statistical enrichment | **Visible fluorescence in wrong tissue** |
| Detection threshold | Effectively continuous | **Hard floor** (autofluorescence + camera) |
| Failure mode | Noisy enrichment | No signal OR wrong-tissue signal |

### Implications for Objective Choice

**For MPRA**: Ratio-based metrics (log fold-change) are natural because the readout IS a ratio (RNA/DNA). Any positive expression is detectable with enough sequencing depth. Papers like CODA and Castillo-Hair optimize in this regime.

**For lightsheet imaging**:
1. There is a **hard detection threshold** — below it, you see nothing regardless of specificity
2. Off-target expression below the threshold is **free** — dim off-target fluorescence is invisible
3. Above-threshold off-target expression is **very costly** — visible fluorescence in the wrong tissue ruins the experiment
4. The target must be **bright enough** to image with acceptable signal-to-noise ratio

This creates an asymmetric optimization landscape:
- **Below threshold**: only target brightness matters (want it above threshold)
- **Above threshold**: only specificity matters (want off-targets below threshold)

---

## 4. Empirical Evidence: Seed Exploration Data

We compared 24 seed conditions across two ISM objective functions on MHB at 16hpf:
- **Simple-gap objective**: 16 seeds (13 random + 3 endogenous) — optimizes `target - mean(offtarget)`
- **Log-gap objective**: 8 seeds (5 random + 3 endogenous) — optimizes `log(T+ε) - log(OT+ε)`

### Results

| Metric | Simple-Gap Seeds | Log-Gap Seeds |
|--------|-----------------|---------------|
| Target activity range | 2.9 – 5.0 | 1.3 – 1.9 |
| Off-target activity range | 1.6 – 2.4 | 0.4 – 0.5 |
| Simple gap (T - OT) | 1.2 – 2.6 | 0.9 – 1.3 |
| Log-gap metric | 0.4 – 0.86 | 1.2 – 1.3 |

### Key Observations

**Simple-gap objective** produces sequences that are:
- **Bright**: target activity 3–5 (well above any plausible detection threshold)
- **Leaky**: off-target activity 1.6–2.4 (likely visible under lightsheet)
- **Variable**: wide spread in both target and specificity across seeds

**Log-gap objective** produces sequences that are:
- **Dim**: target activity 1.3–1.9 (may be near detection threshold)
- **Specific**: off-target activity 0.4–0.5 (likely below detection threshold)
- **Consistent**: tight clustering in log-gap metric (~1.2–1.3), low seed sensitivity

### Scatter Plots

Two visualizations saved at:
- `results/seed-exploration-mhb/figures/07_activity_vs_specificity_gap.png` — x: target activity, y: simple gap metric
- `results/seed-exploration-mhb/figures/08_activity_vs_specificity_loggap.png` — x: target activity, y: log-gap metric

In both plots, simple-gap seeds (filled circles) and log-gap seeds (open diamonds) occupy distinct regions, confirming that the two objectives find fundamentally different solutions.

---

## 5. Our Benchmark Results

From the 8-way MHB objective function benchmark (see `MHB_objective_function_benchmark.md` for full details):

### Ranking for Lightsheet Imaging

| Rank | Objective | Target | Ratio | Off-targets >50% of T | Fatal Flaw? |
|------|-----------|--------|-------|----------------------|-------------|
| 1 | **log_gap** | 1.68 | 3.74x | **4/24** | No |
| 2 | two_phase | 2.24 | 2.59x | 6/24 | No |
| 3 | simple | 4.94 | 2.11x | 8/24 | No |
| 4 | bent_mean_gap | 3.97 | 1.94x | 10/24 | **YES** (neural tube > target) |
| 5 | hybrid_ratio | 1.72 | 3.69x | — | Low-expression trap |
| 6 | similarity_weighted | — | — | 16/24 | Neighbors rose freely |
| 7 | min_gap | 0.43 | — | 24/24 | Collapsed |
| 8 | bent_min_gap | 0.007 | — | — | Catastrophic collapse |

**Log-gap per-celltype profile** (the 4 off-targets >50% of target):
- Telencephalon: 1.48 (88% of target) — neural neighbor, biologically expected
- Neural tube: 1.09 (65%) — neural neighbor
- Diencephalon: 0.73 (43%)
- All other 21 cell types: <26% of target

**Critical lesson**: bent_mean_gap had better aggregate gap (1.93 vs 1.24) but was strictly worse because neural tube *exceeded* the target. **Always run per-celltype profile analysis.**

---

## 6. Resolving the Brightness Gap: Concatenation Strategy

The central tension from Sections 4–5 is clear: log-gap produces clean specificity but dim sequences (target ~1.3–1.9), while simple-gap produces bright but leaky sequences (target ~3–5). For lightsheet imaging, we need both brightness AND specificity.

**Key insight**: The 200bp optimized unit is the "minimal enhancer." We can treat it as a modular building block and concatenate multiple copies to boost absolute expression while preserving the specificity ratio.

Full details in [`sequence-length/sequence-length-comparison-report.md`](sequence-length/sequence-length-comparison-report.md).

### 6.1 Experimental Design

We concatenated the top-5 optimized 200bp sequences (ranked by specificity) into multi-copy constructs at 400, 600, 800, and 1000bp, testing both forward (rank 1 at 5' end) and reverse (rank 1 at 3' end) orientations, with random-DNA and padding controls.

### 6.2 Results: Log-Gap Ratio Is Stable Across Lengths

| Length | Log-Gap Target | Log-Gap BG | Log-Gap Ratio | Off-targets >25% of T |
|--------|---------------|------------|---------------|----------------------|
| 200bp  | 1.65          | 0.44       | 3.01x         | 7.4/24               |
| 400bp  | 2.02          | 0.57       | 3.06x         | 10/24                |
| 600bp  | 2.44          | 0.70       | **3.06x**     | 10/24                |
| 800bp  | 2.38          | 0.69       | 3.02x         | 10/24                |

The specificity ratio is remarkably **flat** from 200bp to 800bp (~3.0x), while absolute target expression scales ~1.5x. This means concatenation successfully boosts brightness without degrading specificity.

For comparison, simple-gap sequences start with ratio ~2.1x at 200bp and improve to ~2.4x with concatenation — but never reach log-gap's baseline of 3.0x.

### 6.3 The 1000bp Forward-Concat Crash

At 1000bp with forward concatenation, target expression **drops below the 200bp baseline** (1.43 vs 1.65). This is caused by the weakest sequence (rank 5) occupying the 3' position closest to the promoter, suppressing the entire construct.

**Reverse concatenation avoids this** — placing the strongest sequence at the 3' end preserves activity (target=2.43 at 1000bp reverse).

**Practical rule**: When building multi-copy enhancer constructs, **always place the strongest sequence closest to the promoter** (3' end).

### 6.4 Best Constructs for Imaging

| Rank | Construct | Absolute Gap | Log-Gap | Ratio | Off-targets >50% of T |
|------|-----------|-------------|---------|-------|----------------------|
| 1 | Log-gap fwd 600bp | 1.74 | **1.16** | **3.06x** | **3/24** |
| 2 | Log-gap rev 800bp | **1.87** | 1.12 | 2.94x | 4/24 |
| 3 | Log-gap rev 1000bp | 1.70 | 1.11 | 2.92x | 4/24 |

**Recommended construct**: **Log-gap forward 600bp** (3 x 200bp enhancers in rank order)
- Best specificity ratio (3.06x) with only 3/24 off-targets above 50% of target
- Target expression 1.5x higher than single 200bp unit
- More practical than 800bp for cloning

### 6.5 Implications for the Objective Function Decision

The concatenation results resolve the brightness concern with log-gap:

1. **Log-gap is the correct objective** — optimize the 200bp unit for maximum specificity ratio
2. **Concatenation is the correct strategy for brightness** — stack multiple ratio-optimized units to scale expression above the detection threshold
3. **These are orthogonal levers**: the objective controls specificity (ratio), the construct length controls brightness (absolute expression)
4. **Simple-gap cannot substitute** — even at 1000bp, simple-gap never reaches log-gap's specificity ratio

This decouples the tradeoff: **optimize for ratio, then scale for brightness**.

### 6.6 Off-Target Profile Comparison

The off-target landscape also shifts dramatically between objectives:

| Off-target | Simple-gap (% of T) | Log-gap (% of T) |
|------------|---------------------|-------------------|
| Neural tube | **99%** | 64% |
| Trigeminal placode | **98%** | 49% |
| Spinal cord neural tube | **75%** | 56% |
| Telencephalon | 63% | **87%** (dominant) |
| Periderm | **69%** | <25% |

Log-gap cleans up neural tube (99% → 64%) and trigeminal placode (98% → 49%). The dominant off-target shifts to telencephalon (87%), which likely reflects genuine biological TF program sharing with MHB and may be acceptable if the two structures are anatomically resolvable under lightsheet.

---

## 7. Recommendations

### Decision Framework

```
                    Use log_gap as the objective function
                    (optimize 200bp units for specificity ratio)
                                    │
                    Is target activity above detection threshold?
                                    │
               ┌────────────────────┼─────────────────────┐
               │                    │                     │
              YES              UNCERTAIN                  NO
               │                    │                     │
        Use single 200bp     Calibrate first      Concatenate 2-3 copies
        (simplest construct)  (Decima vs known     (600bp recommended)
                              endogenous genes)    preserves ratio, boosts
                                                   brightness ~1.5x
```

### Recommended Strategy: Log-Gap + Concatenation

The concatenation experiments (Section 6) resolve the brightness concern and lead to a clear two-step strategy:

**Step 1 — Optimize for ratio**: Use `log_gap` as the ISM objective to produce 200bp minimal enhancer units with maximum specificity ratio (~3x for MHB).

**Step 2 — Scale for brightness**: Concatenate multiple ratio-optimized units to push absolute expression above the detection threshold. The specificity ratio stays flat (~3.0x) from 200bp to 800bp.

This works because **ratio and brightness are orthogonal levers**:
- The objective function controls the ratio (specificity)
- The construct length controls absolute expression (brightness)
- Simple-gap cannot substitute — even at 1000bp, it never reaches log-gap's specificity ratio

### Why `log_gap`

1. **Literature support**: Equivalent to Castillo-Hair 2025 (`log10(T) - mean(log10(OT))`), the largest-scale enhancer design study to date
2. **Empirical validation**: Won our 8-way benchmark — only 4/24 off-targets above 50% of target, all biologically expected neural neighbors
3. **Low seed sensitivity**: Log-gap seeds cluster tightly (CV ~5%) vs simple-gap (CV ~25%)
4. **Off-target suppression**: Off-target activity ~0.4-0.5, likely below lightsheet detection threshold for most FPs
5. **No off-target exceeds target**: Critical for imaging — you never see the wrong tissue brighter than the target
6. **Stable under concatenation**: Ratio stays ~3.0x from 200bp to 800bp (Section 6.2)

### Recommended Constructs

| Use Case | Construct | Why |
|----------|-----------|-----|
| **Default / first test** | Log-gap fwd 600bp (3 x 200bp) | Best ratio (3.06x), only 3/24 >50%, practical for cloning |
| **Maximum expression** | Log-gap rev 800bp (4 x 200bp, strongest at 3') | Highest absolute gap (1.87), ratio 2.94x |
| **Minimal construct** | Log-gap single 200bp | If expression is sufficient, simplest to clone |

**Construction rule**: Always place the strongest enhancer unit closest to the promoter (3' end). The 1000bp forward-concat crash (Section 6.3) demonstrates that a weak sequence at the 3' position suppresses the entire construct.

### FP Choice Matters

The detection threshold is FP-dependent. For a given Decima-predicted expression level:
- **Bright FPs** (eGFP, sfGFP, mNeonGreen): single 200bp may suffice
- **Dim FPs** (EBFP): likely need 600–800bp concatenation
- **Red FPs** (mCherry, tdTomato): intermediate, but lower autofluorescence in red channel may compensate

---

## 8. Open Questions and Future Directions

### 8.1 Detection Threshold Calibration (Priority)

No paper has incorporated a microscopy detection threshold into the optimization objective. Calibration plan:
1. Identify endogenous zebrafish genes with known lightsheet visibility at 16hpf
2. Run Decima forward predictions on their promoter sequences
3. Establish the mapping: predicted Decima units → detectable/undetectable
4. Use this threshold to determine if single 200bp or concatenated constructs are needed per FP

### 8.2 Constrained Formulation

Following Ctrl-DNA (2025), a constrained objective would be the most natural fit for imaging:
```
maximize target_expression
subject to: all off_target_i < detection_threshold
```
The Lagrangian relaxation automatically balances brightness vs specificity without manual parameter tuning. With our concatenation results, the constraint thresholds could be calibrated from endogenous gene data.

### 8.3 L2 Vector Matching (CREsted-style)

CREsted's `||pred - target_vec||²` objective was validated in zebrafish and jointly optimizes all cell types. Worth benchmarking against log_gap on our Decima setup.

### 8.4 Algorithm Improvements

NucleoBench (2025) showed AdaBeam outperforms greedy ISM on 11/16 tasks. Implementing beam search could escape the local optima and oscillation problems we observe in late ISM rounds, potentially improving both objectives.

### 8.5 Cross-Objective Hybrid Constructs

An untested idea from the concatenation experiments: concatenate a log-gap-optimized unit (for specificity) with a simple-gap-optimized unit (for raw expression). This could potentially get the best of both — the specificity anchor from log-gap with the expression boost from simple-gap. Whether the specificity ratio holds in such a hybrid is unknown.

### 8.6 Telencephalon Off-Target

Telencephalon persists as the dominant off-target (87% of MHB target) across both objectives. This likely reflects genuine shared TF programs. Open questions:
- Is MHB vs telencephalon anatomically resolvable under lightsheet? (If so, 87% cross-reactivity is acceptable)
- Could a temporal objective (optimize across multiple timepoints) exploit developmental timing differences?

---

## References

1. Gosai, S.J. et al. "Machine-guided design of cell-type-targeting cis-regulatory elements." *Nature* 634, 1211-1220 (2024).
2. Castillo-Hair, S.M., Reddy, T. et al. "An atlas of AI-designed enhancers across large-scale diverse human biosamples." *bioRxiv* (2025).
3. Yin, Y., Castillo-Hair, S.M., Kreimer, A. et al. "Iterative design-test-learn cycles for cell-type-specific enhancers." *Cell Systems* (2025).
4. Taskiran, I.I. et al. "Cell-type-directed design of synthetic enhancers." *Nature* 626, 212-220 (2024).
5. De Marez, A. et al. (CREsted) "Deep learning-based design of synthetic cis-regulatory elements from chromatin accessibility atlases." *bioRxiv* (2025).
6. Ctrl-DNA. "Constrained reinforcement learning for regulatory sequence design." *arXiv* 2505.20578 (2025).
7. de Almeida, B.P. et al. "DeepSTARR predicts enhancer activity from DNA sequence." *Nature Genetics* 54, 613-624 (2022).
8. Linder, J. & Seelig, G. "Fast activation maximization for molecular sequence design." *BMC Bioinformatics* 22, 510 (2021).
9. Lal, A. et al. "gReLU: a unified framework for genomic regulatory element analysis." *Nature Methods* (2025).
10. NucleoBench. "A benchmark for nucleic acid sequence design algorithms." *bioRxiv* (2025).
11. TACO. "Transcription factor-aware CRE optimization via reinforcement learning." *ICLR* (2025).
12. Minnoye, L. et al. "Modelling and design of transcriptional enhancers." *Nature Reviews Bioengineering* (2025).
