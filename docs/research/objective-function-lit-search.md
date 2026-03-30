# Literature Review: Objective Functions for CRE / Enhancer Sequence Design

**Date**: 2026-02-28
**Purpose**: Comprehensive survey of how objective functions are formulated for cell-type-specific regulatory sequence optimization, with focus on specificity (target vs off-target) handling.

---

## Table of Contents

1. [Summary of Findings](#summary-of-findings)
2. [CODA/Malinois — bent-MinGap (Gosai et al., Nature 2024)](#1-codamalinois--bent-mingap)
3. [FastSeqProp (Linder & Seelig, 2021)](#2-fastseqprop)
4. [Deep Exploration Networks (Linder et al., Cell Systems 2020)](#3-deep-exploration-networks)
5. [Greedy ISM — Implicit Specificity (Taskiran et al., Nature 2024)](#4-greedy-ism--implicit-specificity)
6. [Iterative Design-Test-Learn (Yin, Castillo-Hair, Kreimer et al., Cell Systems 2025)](#5-iterative-design-test-learn)
7. [Atlas of AI-Designed Enhancers (Castillo-Hair, Reddy et al., bioRxiv 2025)](#6-atlas-of-ai-designed-enhancers)
8. [Constrained RL — Ctrl-DNA (2025)](#7-constrained-rl--ctrl-dna)
9. [RL with TFBS Priors — TACO (ICLR 2025)](#8-rl-with-tfbs-priors--taco)
10. [Conservative Model-Based Optimization — COMs (2024)](#9-conservative-model-based-optimization--coms)
11. [Generative Approaches — DNA-Diffusion (Nature Genetics 2025)](#10-generative-approaches--dna-diffusion)
12. [gReLU Framework (Lal et al., Nature Methods 2025)](#11-grelu-framework)
13. [NucleoBench (2025)](#12-nucleobench)
14. [Protein Design Parallels](#13-protein-design-parallels)
15. [Comparison Table](#comparison-table)
16. [Key Insights for agenticCRE](#key-insights-for-agenticcre)
17. [Remaining Action Items](#remaining-action-items)

---

## Summary of Findings

Three main families of objective functions emerge:

| Family | Formula Pattern | Key Property |
|--------|----------------|-------------|
| **Gap/Difference** | `target - f(off-targets)` | Intuitive, stable, but scale-dependent |
| **Ratio** | `target / (off-targets + ε)` | Scale-invariant, but prone to low-expression trap |
| **Constrained** | `max(target) s.t. off-target ≤ δ` | Principled, but harder to optimize |

How off-targets are aggregated:

| Aggregation | Used By | Behavior |
|-------------|---------|----------|
| Mean of all off-targets | Simple gap, COMs, Castillo-Hair | Dilutes worst offenders |
| **Worst-case / max** | **CODA MinGap** | Guarantees minimum gap, can be harsh |
| Weighted mean | agenticCRE similarity_weighted | Biologically informed but can backfire |
| Per-constraint thresholds | Ctrl-DNA | Most flexible, most complex |

**The single most important finding**: CODA (Gosai et al.) uses `bent-MinGap = g(y_target) - g(max(y_off-targets))` with a bending function `g(x) = x - e^(-x) + 1` that asymmetrically penalizes high off-target expression. This is the most thoroughly validated objective in the literature (94.1% success rate in experimental validation).

---

## 1. CODA/Malinois — bent-MinGap

**Paper**: Gosai, S.J. et al. "Machine-guided design of cell-type-targeting cis-regulatory elements." *Nature* 634, 1211–1220 (2024).
**Code**: [github.com/sjgosai/boda2](https://github.com/sjgosai/boda2)

### Model

**Malinois**: CNN trained on 776,474 MPRA sequences. Predicts log2[FC] for K562 (blood), HepG2 (liver), SK-N-SH (neural). Input: 600bp (200bp oligo + flanking). Pearson r = 0.88–0.89 on test chromosomes.

### Objective

**MinGap** (raw specificity):
```
MinGap = y_target - max(y_off-target_1, y_off-target_2)
```

**Bending function** (asymmetric transform):
```
g(x) = x - e^(-x) + 1
```

**bent-MinGap** (the actual optimized objective):
```
bent-MinGap = g(y_target) - g(max(y_off-targets))
```

**Why the bending function matters**: For large positive x (high expression), `g(x) ≈ x + 1` (roughly linear). For small/negative x (low/repressed expression), the `e^(-x)` term dominates, providing stronger reward for driving off-targets below zero. This means:
- A sequence with target=3.0, off-target=-1.0 scores **better** than target=4.0, off-target=0.0
- The optimizer is incentivized to actively *repress* off-target expression, not just fail to activate it

**Prediction clamping**: All predictions clipped to `[-2, 6]` before bending, preventing the optimizer from exploiting model behavior outside the training distribution.

### Source code (`boda2/boda/generator/energy.py`)

```python
class MinGapEnergy(BaseEnergy):
    def bend(self, x):
        return x - self.bending_factor * (torch.exp(-x) - 1)

    def energy_calc(self, x):
        hook = self.bend(self.model(x).clamp(self.a_min, self.a_max))
        # Energy = max(off-targets) - alpha * target  (minimized)
        non_target = [i for i in range(hook.shape[-1]) if i != self.target_feature]
        energy = hook[..., non_target].max(-1).values - hook[..., self.target_feature] * self.target_alpha
        return energy
```

### Three optimization methods compared

| Algorithm | Type | Objective Used | Key Parameters |
|-----------|------|---------------|----------------|
| **FastSeqProp** | Gradient-based | Mean bent-MinGap over 20 samples | Adam, lr=0.5, 300 steps |
| **Simulated Annealing** | Stochastic | Raw MinGap (unbent) | temp = 1/(1+s^0.501), 3 mutations/step |
| **AdaLead** | Evolutionary | bent-MinGap | 20 seeds, 30 generations |

FastSeqProp achieved the highest consistency and slightly higher MinGap across all cell types.

### Motif penalty (iterative de-enrichment)

To prevent convergence on narrow motif sets:
```
Total_penalty = (1/mn) * Σ_i (m-i+1)^(1/3) * Σ_{j: s_j(i)≥t(i)} s_j(i)
```
Applied over 5 rounds: generate → find enriched motifs via STREME → add to penalty pool → re-generate.

### Specificity classification

A CRE is cell-type-specific if:
- MaxGap > 1 (gap between target and *minimum* off-target)
- MinGap:MaxGap > 0.5 (target preferred over *both* off-targets)

### Key result

94.1% of CODA-designed sequences drove cell-type-specific expression. Synthetic CREs used *both* activating AND repressing motif programs (91.9%, vs. ~26% for natural sequences).

---

## 2. FastSeqProp

**Paper**: Linder, J. & Seelig, G. "Fast activation maximization for molecular sequence design." *BMC Bioinformatics* 22, 510 (2021).

### Objective

Basic activation maximization:
```
L = -P(x)
```
where P is a differentiable sequence-to-function predictor.

### Key innovation: Straight-through estimator + instance normalization

```python
# Discrete sampling with differentiable gradients
probs = softmax(logits)
samples = categorical_sample(probs)  # discrete one-hot
output = samples - probs.detach() + probs  # straight-through trick
```

Instance normalization on logits prevents vanishing gradients, enabling ~50–100x faster convergence than PWM-based methods.

### VAE regularization (optional, to stay in-distribution)

```
L = -P(x) + λ * max[log₁₀(p_ref) - log₁₀(p_VAE(x)) - ρ, 0]
```
Penalizes sequences whose likelihood under a pre-trained VAE falls below a reference threshold.

### Relevance to our work

FastSeqProp is the optimization *method*, not the objective. Any differentiable objective can be used. CODA, Yin et al., and Castillo-Hair et al. all use FastSeqProp as their optimizer with different objectives. Our ISM-based approach is a discrete analog — we could potentially switch to FastSeqProp for gradient-based optimization with Decima.

---

## 3. Deep Exploration Networks

**Paper**: Linder, J. et al. "A Generative Neural Network for Maximizing Fitness and Diversity of Synthetic DNA and Protein Sequences." *Cell Systems* 11(1), 49–62 (2020).

### Objective (multi-component)

```
C_Total = λ_F * C_Fitness + λ_D * C_Diversity + λ_E * C_Entropy + λ_R * C_Reg
```

- **C_Fitness**: `-P(x)` — maximize predicted fitness
- **C_Diversity**: Margin-based cosine similarity penalty between generated sequences
- **C_Entropy**: Entropy of sampling distribution (encourages confident designs)
- **C_Reg**: Optional regularization

### Relevance

DEN generates *diverse* high-fitness sequences, not just one optimum. For CRE design, this could produce multiple candidate enhancers with different motif compositions but similar specificity — useful for experimental validation where multiple candidates are tested.

---

## 4. Greedy ISM — Implicit Specificity

**Paper**: Taskiran, I.I. et al. "Cell-type-directed design of synthetic enhancers." *Nature* 626, 212–220 (2024).

### Objective

Remarkably simple — maximize target class prediction with **no explicit off-target penalty**:
```
fitness = P(seq_mutated)[target_class] - P(seq_current)[target_class]
```

At each iteration: exhaustive saturation mutagenesis (all ~1,500 single-nucleotide mutations for 500bp), select mutation with highest positive delta for target class.

### Why it works without off-target penalty

The model (DeepFlyBrain, trained as multi-class classifier over 81 cell types) implicitly handles specificity:
1. The model learned cell-type-specific regulatory grammar from training on accessible regions
2. Random sequences contain more repressor than activator binding sites
3. Destroying repressor sites during optimization maintains specificity naturally

### Key result

Only ~10 mutations needed to convert a random 500bp sequence into a functional cell-type-specific enhancer. Specificity emerged without being explicitly optimized.

### Relevance to our work

This is the closest analog to our ISM approach. The key difference: Decima predicts continuous expression levels across 304 tasks (not class probabilities), so implicit specificity is weaker — hence our need for explicit off-target penalties. However, this paper suggests we may be *over-engineering* the objective for celltypes that are already naturally specific (e.g., myotome).

---

## 5. Iterative Design-Test-Learn

**Paper**: Yin, J., Castillo-Hair, S.M., Kreimer, A. et al. "Iterative deep learning design of human enhancers exploits condensed sequence grammar to achieve cell-type specificity." *Cell Systems* (2025).

### Objective

Log-ratio difference between target and off-target:
```
log2FC_H2K = log2FC_HepG2 - log2FC_K562
```

**Round 1 (clipped/bounded)**:
```
L_HepG2 = max(log2FC_K562 - log2FC_HepG2 + fitness_target, 0)
```

**Round 2 (unbounded)**:
```
L_HepG2 = log2FC_K562 - log2FC_HepG2  (minimize → maximize HepG2 specificity)
```

### Key finding

**Unbounded designs outperformed clipped designs** in both cell types. They could also tune intermediate specificity targets (r² = 0.93 between target and measured specificity).

### Iterative loop

R0 (train on published MPRA data) → R1 (design sequences, test in MPRA, retrain model on R0+R1 data) → R2 (design with improved models, achieving dramatically higher specificities). The R2 fitness target was set at 1.1× the highest predicted specificity from R1.

### Relevance

The iterative design-test-learn cycle is the gold standard. Our current Decima-based approach is single-shot (no experimental feedback yet). The unbounded vs. clipped finding is directly relevant: our simple gap (`target - bg`) is unbounded and works better than min-gap (which implicitly clips by focusing on worst-case).

---

## 6. Atlas of AI-Designed Enhancers

**Paper**: Castillo-Hair, S.M., Reddy, T. et al. "Programming human cell type-specific gene expression via an atlas of AI-designed enhancers." *bioRxiv* (2025).

### Objective

One-versus-all difference in log-accessibility:
```
objective = log₁₀(accessibility_target) - mean(log₁₀(accessibility_all_others))
```

145nt sequences, 500 per biosample (250 FastSeqProp + 250 DEN). Uses mini-ensemble of 2 models for optimization, 3rd for independent validation. 64 biosamples from DHS model.

### Relevance

The log-space formulation is equivalent to optimizing the ratio in linear space. This is conceptually between our simple gap and hybrid ratio objectives. Worth testing with Decima: `log(target + ε) - log(bg + ε)`.

---

## 7. Constrained RL — Ctrl-DNA

**Paper**: "Ctrl-DNA: Controllable Cell-Type-Specific Regulatory DNA Design via Constrained RL." *arXiv* (2025).

### Objective (most principled specificity formulation)

```
max_θ  E[R₀(X)]                          (maximize target cell fitness)
s.t.   E[R_i(X)] ≤ δ_i   for all i ∈ {1,...,m}  (off-target constraints)
```

Solved via **Lagrangian relaxation** with adaptive multipliers:
```
L(θ, λ) = J₀(θ) - Σ λ_i * (J_i(θ) - δ_i)
```

Lagrangian advantage:
```
Â(j) = (m - Σλ_i) * A₀(j) + Σ λ_i * A_i(j)
```

Multipliers automatically increase when constraints are violated, decrease when satisfied. Uses PPO-style clipped surrogates + KL regularization.

### Relevance

This is the most mathematically principled approach to the specificity problem. Instead of choosing between gap vs. ratio vs. weighted, you directly specify: "maximize target, keep each off-target below threshold δ." The Lagrangian multipliers automatically learn the right trade-off weights.

**Direct application to our problem**: We could reformulate MHB optimization as:
```
max  E[MHB_expression]
s.t. E[spinal_cord_neural_tube] ≤ 1.0
     E[optic_vesicle] ≤ 1.0
     E[periderm] ≤ 0.5
     ...
```
This would require switching from greedy ISM to RL, but the formulation itself is clean.

---

## 8. RL with TFBS Priors — TACO

**Paper**: "Regulatory DNA Sequence Design with Reinforcement Learning." *ICLR* (2025).

### Reward (dual-component)

```
r(s, a) = r_fitness       (at final step — end of sequence)
         + α * μ_SHAP(t)  (when action creates TFBS t with p < 0.05)
         + 0              (otherwise)
```

TFBS reward encodes biological priors: positive SHAP values for activating TFs, negative for repressors. Uses REINFORCE with hill-climbing replay buffer.

### Relevance

The TFBS reward is an interesting way to inject biological knowledge. In our context, we could add a bonus for creating binding sites for known MHB-associated TFs (e.g., PAX2, EN1) and penalties for pan-neural TFs. However, this requires prior knowledge of relevant TFs per celltype.

---

## 9. Conservative Model-Based Optimization — COMs

**Paper**: "Designing Cell-Type-Specific Promoter Sequences Using Conservative Model-Based Optimization." (2024).

### Objective

Differential expression across cell types:
```
DE_x^tc = 1/(|C|-1) * Σ_oc (PE_x^tc - PE_x^oc)   for oc ≠ tc
```

**Conservative regularization** (prevents model exploitation):
```
min_θ Σ_c E[PE_θ(x) - PE(x)]² + α * E_μ[DE_θ(x) - E_D[DE_θ(x)]]
```

The α term penalizes high predictions on unseen sequences. Multiple α values tested: {0, 0.0003, 0.001, 0.003, 0.01, 0.03}.

### Relevance

The conservative regularization addresses a fundamental problem: models can be exploited by optimizers that push sequences out of distribution. This is analogous to CODA's prediction clamping `[-2, 6]` and bending function. We should consider whether Decima predictions at the extreme sequences we design are trustworthy.

---

## 10. Generative Approaches — DNA-Diffusion

**Paper**: "Designing synthetic regulatory elements using the generative AI framework DNA-Diffusion." *Nature Genetics* (2025).

### Approach

Conditional denoising diffusion model. Cell-type label is the conditioning input. No explicit objective function during design — specificity is achieved through conditional generation.

**Specificity metric** (post-hoc evaluation):
```
specificity = signal_target / (signal_target + signal_offtarget_1 + signal_offtarget_2)
```

**Classifier-free guidance** controls specificity strength:
```
score_guided = (1 + w) * score_conditional - w * score_unconditional
```

### Relevance

Generative approaches sidestep the objective function problem entirely — you train a model to generate cell-type-specific sequences directly. This is a fundamentally different paradigm from optimization-based approaches. Requires large training sets of cell-type-specific regulatory elements.

---

## 11. gReLU Framework

**Paper**: Lal, A. et al. "gReLU: a comprehensive framework for DNA sequence modeling and design." *Nature Methods* (2025).

### Design methods

Three methods, all with **user-defined objective functions**:
1. **Directed Evolution by ISM**: Iterative single-base substitutions (our approach)
2. **Directed Evolution by Motif Insertion**: Insert motifs at all positions, evaluate
3. **Gradient-based (Ledidi)**: Gradient descent with edit count penalties

### Demonstrated objective

```
objective = mean(blood_expression_tracks) - mean(brain_expression_tracks)
```

For the PPIF enhancer: +54.26% blood expression, -10.26% brain expression.

### Relevance

gReLU is the framework underlying our Decima predictions. Its ISM implementation is essentially what we use. The framework supports any user-defined objective, which is why we can freely experiment with different formulations.

---

## 12. NucleoBench

**Paper**: "NucleoBench: A Large-Scale Benchmark of Neural Nucleic Acid Design Algorithms." *bioRxiv* (2025).

Benchmarks 9 algorithms across 16 tasks including cell-type-specific gene expression.

### Algorithms compared

| Algorithm | Type | Notes |
|-----------|------|-------|
| Directed Evolution | Greedy ISM | Baseline |
| AdaLead | Evolutionary | Adaptive threshold |
| FastSeqProp | Gradient | Straight-through |
| Ledidi | Gradient + edit penalty | Constrained edits |
| Simulated Annealing | Stochastic | Temperature-scheduled |
| Ordered Beam Search | Heuristic | Position-ordered |
| Unordered Beam Search | Heuristic | Score-ordered |
| Gradient Evo | Hybrid | Gradient + evolution |
| **AdaBeam** | Novel | **Outperforms on 11/16 tasks** |

### Key finding for us

**AdaBeam** (combining beam search with adaptive expansion) outperformed all others on most tasks. This is relevant to our greedy ISM oscillation problem — beam search could maintain multiple candidate sequences and avoid local optima.

---

## 13. Protein Design Parallels

### Rosetta Multi-State Design (Havranek & Harbury, 2003)

Positive + negative design:
```
fitness(seq) = Δscore_positive(seq) - w * Δscore_negative(seq)
```
Maximizes transfer free energy from desired to undesired conformations.

### ProteinMPNN (Dauparas et al., Science 2022)

Multi-state design via **linear combination of logits with positive and negative coefficients**:
```
logits_combined = Σ coeff_i * logits_state_i
```
Directly analogous to CRE design: positive coefficients on target, negative on off-targets.

### BindCraft (2024)

Composite AF2 loss with 9 terms (pLDDT, pAE, contacts, etc.) but **no explicit negative design** — specificity validated post-hoc. Parallels Taskiran et al.'s finding that simple objectives can produce specific designs.

---

## Comparison Table

| Paper/Method | Year | Objective | Off-Target Handling | Optimization | Validated? |
|---|---|---|---|---|---|
| **CODA** (Gosai) | 2024 | `g(y+) - g(max(y-))` | Worst-case, bent | FastSeqProp/SA/AdaLead | **94.1%** |
| **Taskiran** | 2024 | `ΔP(target_class)` | None (implicit) | Greedy ISM | Yes (Drosophila) |
| **de Almeida** | 2024 | Screening (no opt.) | Manual inspection | Filter 3B sequences | 78% active |
| **Yin/Kreimer** | 2025 | `log2FC_T - log2FC_O` | Explicit difference | FastSeqProp/DEN/SA | Yes (MPRA R1→R2) |
| **Castillo-Hair** | 2025 | `log₁₀(T) - mean(log₁₀(O))` | One-vs-all | FastSeqProp/DEN | Yes (64 biosamples) |
| **Ctrl-DNA** | 2025 | `max(T) s.t. O≤δ` | Explicit constraints | Constrained RL (PPO) | In silico |
| **TACO** | 2025 | `r_fitness + r_TFBS` | TFBS SHAP priors | REINFORCE | In silico |
| **COMs** | 2024 | `mean(T-O)` + conservative reg. | Mean all off-targets | Gradient + regularization | In silico |
| **DNA-Diffusion** | 2025 | Conditional generation | Classifier-free guidance | Denoising diffusion | Yes (1 locus) |
| **gReLU** | 2025 | User-defined | User-defined | ISM/Motif/Ledidi | Yes (PPIF) |
| **agenticCRE** (ours) | 2026 | 5 modes (see below) | Configurable | Greedy ISM | In silico (MHB) |

### Our 5 implemented modes vs. literature

| Our Mode | Closest Literature Analog | Key Difference |
|----------|--------------------------|----------------|
| `simple` | gReLU default, Taskiran-like | We penalize off-targets; Taskiran doesn't |
| `similarity_weighted` | Novel (no direct analog) | Uses celltype similarity for weighting |
| `min_gap` | CODA MinGap (unbent) | CODA uses bending function; we don't |
| `hybrid_weighted_ratio` | Castillo-Hair (log-space) | We weight by similarity; they use uniform |
| `two_phase` | Novel (no direct analog) | Phase-switching during optimization |

---

## Key Insights for agenticCRE

### 1. We should implement the CODA bending function

The bending function `g(x) = x - e^(-x) + 1` is the most important missing piece. It:
- Prevents the low-expression trap (asymmetrically penalizes high off-target)
- Keeps predictions in a reasonable range (with clamping)
- Has been experimentally validated (94.1% success)

**Proposed new mode**: `bent_min_gap`
```python
def bend(x, factor=1.0):
    return x - factor * (np.exp(-x) - 1)

score = bend(target_mean) - bend(max(background_activities))
```

### 2. Prediction clamping is important

CODA clamps to `[-2, 6]`. We should consider clamping Decima predictions before scoring. Our MHB target reached 4.94 — if this is near the edge of Decima's training distribution, the optimizer may be exploiting model artifacts. Need to characterize what Decima prediction values are trustworthy.

### 3. Constrained optimization (Ctrl-DNA) is the most principled formulation

Instead of manually tuning `λ`, `power`, `floor`, `ε`, etc., the constrained formulation directly expresses what we want:
```
max MHB_expression
s.t. each_off-target ≤ threshold
```
The Lagrangian multipliers learn the right penalties automatically. This requires switching from greedy ISM to RL (PPO), which is a bigger change but may be worth it.

### 4. Log-space objectives may be a simple win

Castillo-Hair et al. use `log₁₀(target) - mean(log₁₀(off-targets))`, which is equivalent to optimizing the geometric ratio. This naturally:
- Handles scale differences (log compresses high values)
- Avoids the low-expression trap (log(0.01) is very negative)
- Is simple to implement

**Proposed new mode**: `log_gap`
```python
score = np.log(target_mean + epsilon) - np.log(background_mean + epsilon)
```

### 5. No one else has our exact problem (154 off-targets)

Most papers deal with 2–3 cell types (CODA: 3, Yin: 2). Having 24 background tasks at a single timepoint (and 304 total across timepoints) is unique to Decima. The similarity-weighted approach is our novel contribution — no other paper uses celltype similarity to weight off-target penalties.

### 6. Beam search / AdaBeam could solve our oscillation problem

NucleoBench shows AdaBeam outperforms greedy ISM on 11/16 tasks. Our greedy ISM oscillation (ping-ponging between two variants) is a known limitation. Implementing beam search would maintain multiple candidate sequences and potentially escape local optima.

### 7. Iterative design is the gold standard but requires experiments

Yin et al. achieved the highest specificities by retraining models on designed+tested sequences. This is the eventual goal but requires MPRA or in-vivo validation of our current designs first.

---

## Remaining Action Items

### Objective function improvements (code changes)

| Priority | Item | Rationale |
|----------|------|-----------|
| **P0** | Implement CODA-style `bent_min_gap` mode | Most validated objective in literature; addresses our low-expression trap |
| **P0** | Add prediction clamping option | Prevent model exploitation (CODA uses `[-2, 6]`) |
| **P1** | Implement `log_gap` mode | Simple, principled (Castillo-Hair), avoids scale issues |
| **P1** | Implement beam search (AdaBeam) | Solve greedy ISM oscillation problem (NucleoBench) |
| **P2** | Constrained RL formulation (Ctrl-DNA) | Most principled specificity formulation; requires RL infrastructure |
| **P2** | CODA-style motif penalty | Prevent convergence on narrow motif sets |

### Benchmarking

| Priority | Item |
|----------|------|
| **P0** | Run bent-MinGap on MHB and compare to our 5 existing modes |
| **P0** | Run multi-celltype benchmark (5 celltypes × settings) with best objectives |
| **P1** | Characterize Decima prediction range — what values are trustworthy? |
| **P1** | Compare greedy ISM vs. beam search on MHB |

### Calibration (prerequisite for imaging-aware objectives)

| Priority | Item |
|----------|------|
| **P1** | Run Decima on endogenous genes / known reporters for unit calibration |
| **P1** | Literature search: zebrafish transgenic eGFP detection threshold |
| **P2** | Implement threshold-penalized objective once calibration is done |

---

## References

1. Gosai, S.J. et al. "Machine-guided design of cell-type-targeting cis-regulatory elements." *Nature* 634, 1211–1220 (2024). [doi:10.1038/s41586-024-08070-z](https://www.nature.com/articles/s41586-024-08070-z)
2. Linder, J. & Seelig, G. "Fast activation maximization for molecular sequence design." *BMC Bioinformatics* 22, 510 (2021). [PMC8527647](https://pmc.ncbi.nlm.nih.gov/articles/PMC8527647/)
3. Linder, J. et al. "A Generative Neural Network for Maximizing Fitness and Diversity." *Cell Systems* 11(1), 49–62 (2020). [PMC8694568](https://pmc.ncbi.nlm.nih.gov/articles/PMC8694568/)
4. Taskiran, I.I. et al. "Cell-type-directed design of synthetic enhancers." *Nature* 626, 212–220 (2024). [PMC10830415](https://pmc.ncbi.nlm.nih.gov/articles/PMC10830415/)
5. Yin, J., Castillo-Hair, S.M., Kreimer, A. et al. "Iterative deep learning design of human enhancers." *Cell Systems* (2025). [PMC11195158](https://pmc.ncbi.nlm.nih.gov/articles/PMC11195158/)
6. Castillo-Hair, S.M., Reddy, T. et al. "Programming human cell type-specific gene expression via an atlas of AI-designed enhancers." *bioRxiv* (2025). [doi:10.1101/2025.09.30.679565](https://www.biorxiv.org/content/10.1101/2025.09.30.679565v1.full)
7. "Ctrl-DNA: Controllable Cell-Type-Specific Regulatory DNA Design via Constrained RL." *arXiv* (2025). [arXiv:2505.20578](https://arxiv.org/abs/2505.20578)
8. "Regulatory DNA Sequence Design with Reinforcement Learning (TACO)." *ICLR* (2025). [arXiv:2503.07981](https://arxiv.org/abs/2503.07981)
9. "Designing Cell-Type-Specific Promoter Sequences Using Conservative Model-Based Optimization." (2024). [PMC11213138](https://pmc.ncbi.nlm.nih.gov/articles/PMC11213138/)
10. "Designing synthetic regulatory elements using DNA-Diffusion." *Nature Genetics* (2025). [PMC10862870](https://pmc.ncbi.nlm.nih.gov/articles/PMC10862870/)
11. Lal, A. et al. "gReLU: a comprehensive framework for DNA sequence modeling and design." *Nature Methods* (2025). [doi:10.1038/s41592-025-02868-z](https://www.nature.com/articles/s41592-025-02868-z)
12. "NucleoBench: A Large-Scale Benchmark of Neural Nucleic Acid Design Algorithms." *bioRxiv* (2025). [doi:10.1101/2025.06.20.660785](https://www.biorxiv.org/content/10.1101/2025.06.20.660785v1)
13. Dauparas, J. et al. "Robust deep learning-based protein sequence design using ProteinMPNN." *Science* 378, 49–56 (2022). [doi:10.1126/science.add2187](https://www.science.org/doi/10.1126/science.add2187)
14. Havranek, J.J. & Harbury, P.B. "Automated design of specificity in molecular recognition." *Nature Struct. Mol. Biol.* 10, 45–52 (2003).
15. de Almeida, B.P. et al. "Targeted design of synthetic enhancers for selected tissues in the Drosophila embryo." *Nature* 626, 207–211 (2024). [PMC10830412](https://pmc.ncbi.nlm.nih.gov/articles/PMC10830412/)
16. de Almeida, B.P. et al. "DeepSTARR predicts enhancer activity from DNA sequence." *Nature Genetics* 54, 613–624 (2022). [PMID:35551305](https://pubmed.ncbi.nlm.nih.gov/35551305/)
17. Sinai, S. et al. "AdaLead: A simple and robust adaptive greedy search algorithm." *arXiv* (2020). [arXiv:2010.02141](https://arxiv.org/abs/2010.02141)
18. Schreiber, J. et al. "Ledidi: Designing genomic edits that induce functional activity." [GitHub](https://github.com/jmschrei/ledidi)

---

## Cross-References

- Our benchmark results: [`MHB_objective_function_benchmark.md`](MHB_objective_function_benchmark.md)
- Our variant proposals: [`obj-function-variant-ideas-Feb2026.md`](obj-function-variant-ideas-Feb2026.md)
- Similarity-weighted analysis: [`ISM_weighted_MHB_example.md`](ISM_weighted_MHB_example.md)
- CODA tools in our codebase: `src/agenticcre/sdk/tools/coda_tools.py`
- CODA source code: [github.com/sjgosai/boda2](https://github.com/sjgosai/boda2) (especially `boda/generator/energy.py`)
