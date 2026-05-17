# ISM CRE Design with DanioCell-Finetuned Decima

## Overview

This branch tests ISM (in silico mutagenesis) CRE design using a Decima checkpoint fine-tuned on the **DanioCell** single-cell atlas instead of Zebrahub. DanioCell has 3.4x more pseudobulk tracks (1,047 vs 304), 2.5x denser cell-type × stage coverage, and 14 developmental timepoints (3–120 hpf vs Zebrahub's 10 timepoints at 10 hpf–10 dpf).

### Why DanioCell

| Property | Zebrahub | DanioCell |
|----------|----------|-----------|
| Pseudobulk tracks | 304 | 1,047 |
| Cell types | 154 | 153 |
| Developmental stages | 10 | 14 (3–120 hpf) |
| Cell-type × stage coverage | 19.7% | 48.9% |
| MHB label | `midbrain hindbrain boundary` (1 tp) | `midbrain-hindbrain boundary` (10 tps) |

### DanioCell checkpoint

```
/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/
  daniocell_experiments_20260406_114453/
    pretrained_decima-human_rep0_lr3e-05_seed42/version_0
```

Gene-level Pearson r = 0.381 (matches Zebrahub DanioDecima at 0.38).

---

## Experiments

### Experiment 1: MHB Seed Exploration (DanioCell vs Zebrahub)

- **Target**: `midbrain-hindbrain boundary` at `14-21` hpf (1 target track, 73 background)
- **Seeds**: 5 random (42, 0, 1, 123, 999) + 3 endogenous (mbd3b, si:ch211-212k18.5, sox19a)
- **Objective**: log_gap (ε=0.1), 100 rounds
- **Results**: `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/seed_exploration_mhb/`

**Preliminary results (from first successful run before resubmission):**

| Seed | Round | Log-gap | Target | Background |
|------|-------|---------|--------|------------|
| seed=42 (completed) | 100 | **1.314** | 1.645 | 0.369 |
| seed=123 | 82 | 1.376 | 2.061 | 0.446 |
| seed=0 | 78 | 1.308 | 1.361 | 0.295 |
| endo sox19a | 78 | **1.447** | 1.480 | 0.272 |
| endo mbd3b | 80 | 1.357 | 1.662 | 0.354 |

DanioCell MHB at 14-21 hpf matches Zebrahub's ~1.3 log_gap baseline.

### Experiment 2: Temporal MHB (unique to DanioCell)

- **Target**: `midbrain-hindbrain boundary` at 4 timepoints
- **Seed**: 42 (same for all, isolates temporal effect)
- **Results**: `/hpc/scratch/.../ISM-design-daniocell/mhb_temporal/`

**Preliminary results:**

| Timepoint | BG cell types | Round | Log-gap |
|-----------|--------------|-------|---------|
| 14-21 hpf | 73 | 77 | 1.312 |
| 24-34 hpf | 90 | 73 | 1.616 |
| **48-58 hpf** | **106** | 75 | **2.203** |
| 72-82 hpf | 110 | 74 | 1.795 |

Later timepoints achieve much higher specificity — 48-58 hpf reached 2.2 log_gap (near Zebrahub's auto-design V8 record of 2.184), likely because more background cell types provide a sharper specificity signal.

---

## Objective Function Design — Current vs Future

### Current: Cell-type specificity within a single timepoint

For each run (e.g., MHB @ 48-58 hpf):

```
target:     MHB @ 48-58 hpf           (1 track)
background: all other cell types @ 48-58 hpf  (106 tracks)
objective:  log(target + ε) - log(mean(background) + ε)
```

This optimizes for **"be MHB-specific at this developmental stage"** — but does NOT penalize MHB activity at other timepoints. The CRE could be ON in MHB at all stages.

### Design principle: Joint cell-type + temporal specificity

#### Why sequential optimization doesn't work

A sequential approach (optimize cell-type specificity first, then fine-tune for temporal specificity) risks **local trapping**. After 100 rounds of cell-type-only ISM, the sequence has settled into a basin defined by cell-type-specific motifs (SOX, ETS, etc.). Phase 2 would need to modify positions causing temporal leakage — but those positions may carry the cell-type specificity signal. With greedy ISM, each single-base change must improve the new objective without destroying the old one.

Our data illustrates the problem: the 72-82 hpf sequence has 71% off-target at 14-21 hpf. That temporal leakage is baked into the regulatory grammar chosen (HOX/LHX, AP-1 motifs broadly active in early development). You can't surgically remove that leakage without disrupting the core motifs.

#### Chosen approach: Two-term log-gap objective (`temporal_log_gap`)

Cell-type specificity and temporal specificity are not independent — they're encoded by overlapping motifs. A joint objective explores the right region of sequence space from round 1.

```
score = log(MHB@target_tp + ε) - log(mean_bg@target_tp + ε)     [cell-type term]
      - λ * log(max(MHB@other_tps) + ε)                          [temporal penalty]
```

- **Term 1** (existing log_gap): maximizes MHB expression relative to other cell types at the target timepoint
- **Term 2** (new): penalizes the **worst** MHB expression at any other timepoint (uses `max`, not `mean`, to target the worst temporal leaker)
- **λ** (lambda_temporal): controls the cell-type vs temporal specificity tradeoff

**Why `max` and not `mean`**: The 72-82 hpf data shows the problem is specific leaky timepoints (36-46 hpf has expression 3.83, higher than the target 2.81). The mean would hide this behind quieter timepoints.

**Why this should work**: The 48-58 hpf sequence already achieves partial temporal specificity without a temporal penalty (drops from 3.62 to 0.86 one stage later). The model's learned grammar naturally encodes some temporal information. An explicit penalty amplifies this signal, steering toward motif combinations that are inherently stage-restricted (like GSC/PITX at 48-58 hpf, or PAX at 72-82 hpf).

#### Experiment B: λ sweep across developmental stages

| Array ID | Timepoint | λ | Design rationale |
|----------|-----------|---|------------------|
| 0-3 | 14-21 hpf (early) | 0.1, 0.3, 0.5, 1.0 | Early patterning — few off-target TPs (MHB absent before 14 hpf) |
| 4-7 | 48-58 hpf (mid) | 0.1, 0.3, 0.5, 1.0 | Peak specificity — best cell-type specificity, 9 temporal off-targets |
| 8-11 | 72-82 hpf (late) | 0.1, 0.3, 0.5, 1.0 | Worst temporal leaker — most to gain from temporal penalty |

At λ=0, this reduces to the standard log_gap (cell-type only). At large λ, temporal specificity dominates. The sweep maps the Pareto frontier.

**Implementation**: `objective_mode="temporal_log_gap"` in `optimize_sequence()`, added to `zebrafish_decima_tools.py`.

#### Experiment B Results: λ sweep

| Timepoint | λ | Score | Target | Background | Temporal leak ratio |
|-----------|---|-------|--------|------------|---------------------|
| 14-21 | 0.1 | 1.204 | **1.305** | 0.308 | 97% (was 149%) |
| 14-21 | 0.3 | 1.170 | 0.486 | 0.152 | 49% |
| 14-21 | 0.5+ | — | <0.22 | — | Kills expression |
| **48-58** | **0.1** | **2.102** | **3.085** | **0.264** | **61% (was 68%)** |
| 48-58 | 0.3 | 1.987 | 2.366 | 0.201 | 58% |
| 48-58 | 0.5+ | — | <1.06 | — | Over-penalized |
| 72-82 | 0.1 | 1.654 | **2.798** | 0.384 | 136% (unchanged) |
| 72-82 | 0.3 | 1.381 | 1.800 | 0.285 | 109% (was 136%) |
| 72-82 | 0.5+ | — | <0.001 | — | Kills expression |

**Key findings:**
- **λ=0.1 is the productive regime** — preserves 80-95% of target expression while reducing temporal leakage
- **λ≥0.5 kills target expression** — the temporal penalty dominates
- **48-58 hpf is the most robust timepoint** — maintains 3.09 target expression with temporal pressure
- **72-82 hpf is structurally hard** — the 36-46 hpf leaker persists even at λ=0.1

#### Forward-pass validation: temporal leakage comparison

| Condition | Target expr | Worst leak (TP) | Leak ratio | Mean other TPs |
|-----------|-------------|-----------------|------------|----------------|
| 14-21, λ=0 | 1.645 | 48-58 (2.451) | **149%** | 1.082 |
| **14-21, λ=0.1** | **1.305** | 48-58 (1.271) | **97%** | **0.624** |
| 48-58, λ=0 | 3.621 | 36-46 (2.456) | **68%** | 1.117 |
| **48-58, λ=0.1** | **3.085** | 36-46 (1.880) | **61%** | **0.836** |
| 72-82, λ=0 | 2.813 | 36-46 (3.832) | **136%** | 1.799 |
| **72-82, λ=0.3** | **1.800** | 36-46 (1.958) | **109%** | **1.335** |

The temporal penalty consistently reduces the mean expression at non-target timepoints by 25-42%.

#### Motif analysis: temporal encoding in λ=0.1 sequences

The temporal penalty steers the optimizer toward **stage-specific TF grammars**:

**What the temporal penalty changed (λ=0 → λ=0.1):**
- **14-21 hpf**: Lost broadly-active CEBP (3→0), SRF (2→0). Gained NEURO_TCF, reinforced SOX_SRY (1→2).
- **48-58 hpf**: Replaced broadly-active SOX_SRY (2→0) with temporally-restricted bHLH/POU factors. PRDM_ZNF massively increased (2→7).
- **72-82 hpf**: Increased FOS_JUN/AP-1 (4→6), lost earlier-stage DUX (2→0), NEURO_TCF (2→0). Gained ZNF384 (5), HOXC_HOXD.

**Temporal motif patterns in the λ=0.1 sequences:**

| TF Motif | 14-21 | 48-58 | 72-82 | Pattern | Biology |
|----------|-------|-------|-------|---------|---------|
| SOX_SRY | **2** | 0 | 0 | Early only | Core MHB identity — early patterning |
| NEURO_TCF | **2** | **2** | 0 | Early/Mid | Wnt/neural signaling |
| BHLHE_OLIG | 0 | **3** | 1 | Mid peak | Neural fate commitment |
| GSC_PITX | 0 | **2** | 1 | Mid peak | Hindbrain patterning |
| ELF_SPI (Ets) | 2 | **4** | 2 | Mid peak | Neural regulatory |
| FOS_JUN (AP-1) | 2 | 0 | **6** | Late | Boundary maintenance |
| ZNF384 | 0 | 1 | **5** | Late | Late differentiation |
| HES_SREBF | 0 | 0 | **2** | Late only | Notch target — maintenance |
| PKNOX_TGIF | 0 | 0 | **2** | Late only | TALE homeodomain |
| PAX_PHOX2 | 0 | 0 | **1** | Late only | Canonical MHB marker |

**14 core motifs** are shared across all 3 timepoints (e.g., ELF_SPI, MEIS_PBX, NKX2, HNF_POU4F) — these likely encode the cell-type (MHB) identity. **61 motifs** are timepoint-specific — these encode the temporal window. The two-term objective successfully decomposes cell-type and temporal regulatory grammar.

#### Critical confound: model temporal baseline

**The model has an inherent MHB temporal envelope** driven by training data cell abundance. MHB cells in DanioCell peak at 24-34 hpf (1,086 cells) and 36-46 hpf (859 cells), dropping to 32 cells at 120 hpf. This means the MHB pseudobulk tracks at mid-development have the most training signal, and the model naturally predicts higher MHB expression at those stages regardless of input sequence.

**Evidence**: Averaging the predicted MHB expression across 3 differently-optimized sequences (each optimized for a different timepoint) reveals a shared temporal envelope:

| Timepoint | Avg MHB expr (across 3 seqs) | MHB cell count | Interpretation |
|-----------|------------------------------|----------------|----------------|
| 14-21 | 1.91 | 218 | Moderate baseline |
| 24-34 | 2.00 | 1,086 | High baseline (most cells) |
| **36-46** | **2.82** | **859** | **Peak baseline** |
| **48-58** | **2.89** | 575 | **Peak baseline** |
| 60-70 | 1.14 | 146 | Sharp drop |
| 72-82 | 1.37 | 124 | Low baseline |
| 96-106 | 0.41 | 71 | Very low |
| 120 | 0.90 | 32 | Minimal training data |

**What this means for our temporal designs:**

1. **The "spike" at 36-58 hpf is largely model baseline, not sequence-driven.** All three designed sequences peak in this window because that's where the model has the most MHB training signal.

2. **The 48-58 hpf sequence's high log-gap (2.10) partly amplifies a favorable baseline.** The model already predicts high MHB expression there — the ISM optimizes cell-type specificity within a pre-existing temporal sweet spot.

3. **The 72-82 hpf sequence's "leak" at 36-46 hpf (3.83) is mostly model baseline.** The temporal penalty can't fully suppress this because it's fighting the model's inherent temporal profile.

4. **Relative differences between curves are genuine sequence effects.** At 72-82 hpf: red (2.81) >> blue (0.67) and green (0.63) — this ~4x difference reflects real regulatory grammar differences.

**Honest interpretation**: Our designed sequences achieve **relative temporal shifts within the model's temporal envelope**, not absolute temporal pulses. This is a fundamental property of expression models trained on uneven temporal coverage — temporal CRE design must account for the model's training data distribution.

**Implications for follow-up experiments:**

This confound motivates a **normalization strategy** for the temporal objective. Instead of penalizing raw MHB expression at off-target timepoints, we should penalize the **fold-change over the model's baseline prediction** at each timepoint. This would deconvolve the sequence-driven temporal signal from the model's inherent temporal bias.

#### Surprise: the null baseline is nearly flat

Computing the actual null baseline (20 dinucleotide-shuffled random sequences) reveals the model's inherent temporal bias is **much smaller than expected**:

| Timepoint | Null MHB baseline | Designed MHB (48-58 opt) | Fold change |
|-----------|-------------------|--------------------------|-------------|
| 14-21 | 0.141 | 2.137 | **15×** |
| 24-34 | 0.106 | 2.174 | **21×** |
| 36-46 | 0.086 | 2.456 | **29×** |
| **48-58** | **0.103** | **3.621** | **35×** |
| 60-70 | 0.075 | 0.863 | 12× |
| 72-82 | 0.087 | 0.628 | 7× |
| 96-106 | 0.050 | 0.279 | 6× |
| 120 | 0.031 | 0.461 | 15× |

The null baseline ranges from 0.03-0.14 — nearly flat compared to the 0.3-3.6 range in designed sequences. **The temporal spike at 36-58 hpf is genuinely sequence-driven**, not model baseline bias. The model's "bias" is not in what it predicts for random DNA, but in how strongly it *responds* to specific regulatory motifs at data-rich timepoints — ISM finds motif combinations that the model has learned to associate with MHB activity, and these motifs happen to be more "learnable" at stages with more training data.

This changes the interpretation: the temporal profiles we observed are a real property of the designed regulatory grammar, amplified (not created) by the model's training data distribution. The baseline-normalized objective (`baseline_temporal_log_gap`) penalizes fold-change over these null values, which should fairly compare amplification across timepoints.

#### Toward a unified celltype × timepoint objective

The fundamental question: **can we design a 200bp sequence that is specific to BOTH a cell type (MHB) AND a developmental time window (e.g., 48-58 hpf)?**

Our experiments show this requires penalizing two axes simultaneously:
1. **Cell-type axis**: MHB expression should exceed other cell types at the target timepoint
2. **Temporal axis**: MHB expression at the target timepoint should exceed MHB expression at other timepoints

These are not independent — a sequence's motif grammar determines both. The key insight from our motif analysis is that there exist TFs that are both cell-type-specific AND temporally restricted (e.g., GSC_PITX at 48-58 hpf, PAX_PHOX2 at 72-82 hpf). A good objective function should steer the optimizer toward these doubly-specific motifs.

**Proposed unified objective:**

```
score = log(MHB@target_tp + ε) - log(mean_bg@target_tp + ε)       [cell-type specificity]
      - λ_ct * log(max(other_CT@target_tp) + ε)                    [worst cell-type off-target]  
      - λ_tp * log(max(MHB@other_tps / baseline@other_tps) + ε)    [worst temporal off-target, normalized]
```

Three terms:
- **Term 1**: Drives MHB expression up at the target timepoint (same as standard log_gap)
- **Term 2**: Penalizes the single worst off-target cell type (sharper than penalizing the mean — prevents any individual off-target from exceeding MHB)
- **Term 3**: Penalizes the worst temporal leaker, normalized by the null baseline (Approach 1)

The two λ weights control the tradeoff: λ_ct=0 reduces to temporal-only; λ_tp=0 reduces to cell-type-only. Both at moderate values (e.g., λ_ct=0.5, λ_tp=0.3) should find sequences encoding doubly-specific motif grammar.

**Why this formulation?**
- Uses `max` (not `mean`) for both penalties — targets the worst offender on each axis, which is what matters for experimental specificity
- Temporal term is baseline-normalized — immune to training data abundance bias
- All three terms are in log-space — comparable scales, stable optimization
- Reduces to tested objectives at boundary values (backward-compatible)

#### Follow-up experiment designs: true temporal specificity

Given the model's temporal baseline bias, designing sequences that truly peak at different stages requires strategies that work *within* this constraint:

**Challenge**: The model's MHB temporal envelope peaks at 36-58 hpf and drops sharply after 60 hpf. Designing an "early peak" (14-21 hpf) or "late peak" (72-82 hpf) means fighting uphill against this baseline.

**Proposed approaches:**

**Approach 1: Baseline-normalized temporal objective**

Instead of penalizing raw expression at off-target timepoints, penalize deviation from the model's baseline temporal ratio:

```
# For each timepoint, predict a "null" sequence (dinucleotide-shuffled)
# to estimate the model's baseline MHB expression B(tp)
baseline_ratio(tp) = MHB_pred(tp) / B(tp)

# Objective: maximize baseline_ratio at target, minimize at others
score = log(baseline_ratio(target_tp) + ε) 
      - λ * log(max(baseline_ratio(other_tps)) + ε)
```

This deconvolves sequence-driven specificity from training data bias. A sequence scoring high at 72-82 hpf relative to its baseline would genuinely encode late temporal grammar, even if the absolute expression is lower than at 48-58 hpf.

**How to compute the baseline**: Average predictions from 10-20 dinucleotide-shuffled random sequences at each timepoint. This captures the model's inherent temporal profile for "generic" DNA.

**Approach 2: Rank-based temporal objective**

Instead of penalizing expression magnitude, penalize the **rank** of the target timepoint among all MHB timepoints:

```
# Sort MHB expression across all 10 timepoints
ranks = rankdata(MHB_expr_all_tps)
score = ranks[target_tp_index]  # maximize rank of target
```

This is scale-invariant — it doesn't matter if the model predicts 3.0 at 48-58 and 0.5 at 120 hpf. What matters is that the target timepoint has the *highest rank*.

**Advantage**: immune to baseline bias. **Disadvantage**: non-differentiable (but ISM is greedy, not gradient-based, so this is fine).

**Approach 3: Multi-timepoint contrastive objective**

Design three contrasting sequences simultaneously, each targeting a different temporal window, with a shared penalty:

```
# For each of 3 sequences (early, mid, late):
score_i = log_gap_celltype(target_tp_i) 
        + λ_self * log(MHB@target_tp_i + ε)           # boost own timepoint
        - λ_cross * log(max(MHB@other_2_target_tps) + ε)  # suppress other targets' TPs
```

This is a competition: the early sequence is penalized for activity at the mid and late target timepoints, and vice versa. It forces the optimizer to find truly distinct temporal grammars.

**Experimental design for all 3 approaches:**

| Experiment | Approach | Timepoints | Seeds | Rounds | Est. GPU-hours |
|-----------|----------|------------|-------|--------|----------------|
| C1 | Baseline-normalized | 14-21, 48-58, 72-82 | 42 | 100 | 6 (+ baseline computation) |
| C2 | Rank-based | 14-21, 48-58, 72-82 | 42 | 100 | 6 |
| C3 | Multi-contrastive | 14-21 vs 48-58 vs 72-82 | 42 | 100 | 6 |

**Recommended starting point**: Approach 1 (baseline-normalized) is the most principled and directly addresses the identified confound. It requires one additional step (computing the null baseline from shuffled sequences) but is otherwise identical to the current `temporal_log_gap` implementation.

---

## Results

### MHB Seed Exploration (DanioCell, 14-21 hpf) — Final

| Seed | Log-gap | Target | Background | Rounds |
|------|---------|--------|------------|--------|
| endo sox19a | **1.447** | 1.453 | 0.265 | 99 |
| random seed=123 | 1.376 | 2.061 | 0.446 | 100 |
| random seed=0 | 1.364 | 1.576 | 0.328 | 100 |
| endo mbd3b | 1.357 | 1.662 | 0.354 | 100 |
| endo si:ch211 | 1.338 | 1.467 | 0.311 | 87 |
| random seed=42 | 1.314 | 1.645 | 0.369 | 100 |
| random seed=1 | 1.247 | 1.222 | 0.280 | 100 |
| random seed=999 | 0.920 | 0.815 | 0.264 | 91 |

**Median log-gap: 1.348** — matches Zebrahub DanioDecima baseline (~1.3).

### MHB Temporal (seed=42 across developmental stages) — Final

| Timepoint | Log-gap | Target | Background | BG cell types |
|-----------|---------|--------|------------|---------------|
| 14-21 hpf | 1.314 | 1.645 | 0.369 | 73 |
| 24-34 hpf | 1.674 | 2.035 | 0.301 | 90 |
| **48-58 hpf** | **2.201** | **3.621** | 0.312 | 106 |
| 72-82 hpf | 1.795 | 2.813 | 0.384 | 110 |

Later timepoints achieve much higher specificity — 48-58 hpf reached 2.2 log_gap (near auto-design V8 record of 2.184).

---

## Motif Enrichment Analysis

### MHB Seed Exploration — Enriched TFs

Motif scan on 8 ISM-designed MHB sequences vs 10× dinucleotide-shuffled background (JASPAR 2024 consensus, FIMO p<0.001):

| Motif | TF Family | Fold Enrichment | FDR | Designed | Background |
|-------|-----------|-----------------|-----|----------|------------|
| **SOX_SRY** | Sox | **3.0×** | 0.038 | 8/8 | 27/80 |
| **ZBED_ZBTB** | BED ZF | **20.0×** | 0.038 | 4/8 | 2/80 |
| ZNF816 | C2H2 ZF | 3.3× | 0.070 | 7/8 | 21/80 |

SOX motifs are significantly enriched in all 8/8 designed MHB sequences — consistent with known MHB biology (Sox family TFs are key regulators of MHB identity). This replicates the Zebrahub ISM motif finding.

### MHB Temporal — Per-Timepoint Motif Profiles

Each temporal MHB sequence was scanned individually against JASPAR 2024. **The motif composition changes dramatically across timepoints**, even though the optimization objective was identical (cell-type specificity only, no temporal penalty).

#### Key temporally dynamic TF motifs

| TF Motif | 14-21 | 24-34 | 48-58 | 72-82 | Trend |
|----------|-------|-------|-------|-------|-------|
| **FOS_JUN** (AP-1) | 0 | 2 | 0 | **4** | Late activation |
| **MEIS_PBX** | 1 | 0 | 0 | **3** | Late activation |
| **PAX_PHOX2** | 0 | 0 | 0 | **2** | Late-only |
| **HOXB_LHX** | 0 | 0 | 0 | **2** | Late-only |
| **ZIC_ZNF** | 0 | 0 | 0 | **2** | Late-only |
| **ELK_ETV** (Ets) | 0 | 0 | **2** | 2 | Mid-late |
| **ELF_SPI** (Ets) | 1 | 1 | **3** | 2 | Peak 48-58 |
| **SOX_SRY** | 1 | 0 | **2** | 1 | Peak 48-58 |
| **GSC_PITX** | 0 | 0 | **2** | 0 | 48-58 only |
| **NR1H_RXR** (nuclear receptor) | 0 | 0 | **2** | 0 | 48-58 only |
| **RFX** | 0 | **4** | 0 | 0 | 24-34 only |
| **CEBP** | **3** | 0 | 0 | 0 | Early-only |
| **SRF** (MADS box) | **2** | 0 | 0 | 0 | Early-only |
| **PLAG_ZNF** | **5** | 2 | 0 | 1 | Decreasing |
| **E2F_ZNF** | **3** | 1 | 0 | 0 | Decreasing |

#### Biological interpretation

1. **Early MHB (14-21 hpf)**: CEBP, SRF, PLAG — consistent with early patterning and mesoderm-adjacent signaling
2. **Mid-development (24-34 hpf)**: RFX (4 hits, 24-34 only) — RFX family TFs are implicated in neural differentiation and ciliogenesis
3. **Peak specificity (48-58 hpf)**: SOX, ELF/ELK (Ets family), GSC/PITX (homeodomain), nuclear receptors — reflects mature neural fate commitment
4. **Late MHB (72-82 hpf)**: HOX/LHX, PAX/PHOX2, ZIC, FOS/JUN (AP-1), MEIS/PBX — HOX codes, PAX (Pax2 is the canonical MHB marker), and AP-1 suggest late differentiation and boundary maintenance

**Notably: PAX motifs appear exclusively at 72-82 hpf** — the classic MHB marker Pax2 plays its major role in boundary maintenance at later stages, which the model captures despite having no explicit temporal objective.

#### Sequence divergence

The 4 temporal sequences diverge substantially from each other:

| Pair | Hamming distance | % different |
|------|------------------|-------------|
| 14-21 vs 24-34 | 98/200 | 49% |
| 14-21 vs 48-58 | 80/200 | 40% |
| 14-21 vs 72-82 | 92/200 | 46% |
| 24-34 vs 48-58 | 92/200 | 46% |
| 24-34 vs 72-82 | 85/200 | 42% |
| 48-58 vs 72-82 | 79/200 | 40% |

**40-49% divergence between timepoints** — near random (50%), meaning the model converges to fundamentally different sequences at each stage, even though they all started from the same seed=42 sequence. The model implicitly learns temporal regulatory grammar.

Mutations from start: 24-48% of positions changed (48/200 at 48-58 hpf to 72/200 at 24-34 hpf).

### Motif position maps for all key sequences (May 2026)

`scripts/run-ISM/motif_maps_all_key_sequences.py` generates peaks-parts-list-style TF position maps for all 10 key DanioCell-designed sequences (4 cell-type-only + 3 joint temporal + 3 baseline-normalized) in one pass. Style adapted from `scripts/09i_motif_position_maps_v2.py` in the `peaks-parts-list` worktree.

- One row per TF (top-12 by hit count), motif positions as colored bars along the 200bp sequence
- 10 individual maps + 1 composite 10-panel grid
- Per-TF hit counts CSV for downstream comparison

Outputs at `results/figures/motif_maps_key_sequences/`.

---

## Grammar Score Analysis (May 2026)

### MHB-grammar scoring: adapting the pareto-master-mhb rubric

`scripts/run-ISM/mhb_grammar_score.py` applies the weighted TF-family scoring from the `pareto-master-mhb` worktree to all 10 key DanioCell-designed sequences. The score formula is taken verbatim from `scripts/pareto_master_mhb/05_mhb_grammar_scan.py`:

```
mhb_score = Σ(w_i × count_i, MHB-positive TFs) − Σ(w_j × count_j, MHB-anti TFs)
```

| Family | Sign | Weight |
|--------|------|--------|
| PAX / PAX_PHOX2 | + | 3.0 |
| MEIS / PKNOX | + | 2.0 |
| HES / BHLH / NEUROD | + | 2.0 |
| LEF / TCF | + | 1.5 |
| BARHL | + | 1.5 |
| LHX / ISL | + | 1.0 |
| POU | + | 1.0 |
| SOX / DMRT_SOX | + | 1.0 |
| IRX | + | 1.0 |
| HOX / CDX | − | 2.0 |
| GATA | − | 1.5 |
| RHOX / GFI | − | 1.0 |
| IRF / NFKB / REL | − | 1.0 |

### Key finding: log-gap and MHB-grammar score are DECOUPLED

| Rank | ID | Scheme | log-gap | mhb_score | n+/n− |
|------|----|--------|---------|-----------|-------|
| 1 | joint_48-58 | Joint temporal (λ=0.1) | 2.10 | **15.5** | +9/-0 |
| 2 | joint_14-21 | Joint temporal (λ=0.1) | 1.20 | 13.0 | +10/-1 |
| 3 | celltype_24-34 | Cell-type only (λ=0) | 1.67 | 12.0 | +6/-1 |
| ... | ... | ... | ... | ... | ... |
| 10 | celltype_48-58 | Cell-type only (λ=0) | **2.20** | 2.5 | +6/-4 |

**The sequence with the highest log-gap (celltype_48-58, 2.20) has the WORST MHB grammar score (2.5).** The sequence with the highest grammar score (joint_48-58, 15.5) has only marginally lower log-gap (2.10). These two sequences started from the same seed (42), targeted the same timepoint (48-58 hpf), and differ at 64/200 positions (32%) — yet have radically different motif grammars.

### Why the temporal penalty improves grammar

All 3 joint-temporal (λ=0.1) sequences land in the top 4 by MHB-grammar score:
- **Cell-type-only (λ=0)** rewards any motif combination that pushes T above B, including motifs broadly active at 48-58 hpf but not specific to MHB identity (Ets factors, PRDM_ZNF, IRF/NFKB).
- **Joint temporal (λ=0.1)** forces the optimizer away from broadly-active motifs that leak across timepoints, steering toward TFs that are both MHB-specific AND temporally restricted. These overlap with canonical MHB grammar (PAX, MEIS, HES/BHLH, POU, GSC/PITX).

### Implication for candidate selection

**log-gap alone is insufficient as a ranking criterion.** Grammar score must be applied as a post-hoc filter. High log-gap + low grammar suggests the model found "specificity" through non-canonical motif arrangements that may exploit model artifacts rather than encode genuine MHB regulatory logic.

### Late sequences carry HOX baggage

All 72-82 hpf sequences have 2-3 HOX motif hits (posterior identity penalty, weight -2.0). MHB is anatomically anterior — HOX should not be there. Two interpretations:
1. The DanioCell model has learned HOX↔late-development association, and ISM exploits this even for an anterior tissue
2. Late MHB regulatory regions may genuinely tolerate HOX binding sites without losing identity (less likely)

For wet-lab candidates, flag any 72-82 hpf sequence with `hox_hits > 0`.

### Wet-lab candidates (rank 1 vs rank 10 A/B test)

Two sequences saved to `results/wet_lab_candidates_MHB.fa`:

| Rank | Selection criterion | log-gap | MHB grammar | Motif content |
|------|---------------------|---------|-------------|---------------|
| 1 (joint_48-58) | Highest grammar score | 2.10 | 15.5 | +9 canonical / 0 anti — PAX, MEIS, HES×3, LEF/TCF, POU×2, SOX |
| 10 (celltype_48-58) | Highest log-gap | 2.20 | 2.5 | +6 / 4 anti (3× IRF/NFKB, 1× GATA) — SOX×5 dominant |

Both target MHB at 48-58 hpf, both started from seed=42, differ at 32% of positions. Wet-lab will reveal whether grammar score predicts in vivo specificity.

### Cross-worktree adaptation pattern

The grammar scoring was copied verbatim from `pareto-master-mhb` (`scripts/pareto_master_mhb/05_mhb_grammar_scan.py`) — same `MHB_POSITIVE` / `MHB_ANTI` regex patterns, same weights. Both worktrees use JASPAR2024 via the same gReLu install, so motif family names match byte-for-byte. **Future**: extract into `src/agenticcre/analysis/grammar_score.py` to eliminate copy-divergence.

### JASPAR2024 caveat — and HOCOMOCO v12 update

JASPAR2024 lacks dedicated OTX/EN/GBX/LMX/DMBX motifs (absorbed into generic homeodomain consensus). Grammar scoring under-counts canonical MHB drivers.

**Re-scored with HOCOMOCO v12** (`scripts/run-ISM/mhb_grammar_score_hocomoco.py`) using a tiered presence-only scoring (no anti-motif subtraction; warnings reported separately):

- Tier 1 (canonical drivers, w=4.0): OTX1/2, EN1/2 (HEN1/HEN2), GBX1/2, LMX1A/B, DMBX1, PAX2/5/8
- Tier 2 (cofactors, w=2.0): HES, MEIS/PKNOX, BHLHE/NEUROD, BARHL
- Tier 3 (neural-friendly, w=1.0): SOX, POU, LEF/TCF, IRX, LHX, ISL

**Key correction**: 21/26 sequences (10 DanioCell + 16 Zebrahub) contain at least one canonical Tier-1 MHB driver — far more than JASPAR2024 detected. The DC_celltype_48-58 sequence (the "worst grammar by JASPAR") actually contains **DMBX1, OTX1, OTX2** — three canonical drivers. JASPAR2024 was missing them entirely.

**Updated wet-lab candidate annotations** (HOCOMOCO Tier-1 hits):

| Candidate | log-gap | Tier-1 drivers (HOCOMOCO) |
|-----------|---------|---------------------------|
| Rank 1 (joint_48-58) | 2.10 | DMBX1, OTX1, OTX2, PAX2, PAX5 — 5 drivers |
| Rank 10 (celltype_48-58) | 2.20 | DMBX1, OTX1, OTX2 — 3 drivers |

Both candidates have credible MHB grammar when assessed with the right database. The JASPAR2024 "decoupling" was partly a database artifact, not a sequence property.

**Cross-cohort observation (Zebrahub vs DanioCell)**:
- ZB_rseed42 (Zebrahub's highest log-gap=2.60) still has **0 Tier-1 hits** — JASPAR-blind sequence
- ZB_rseed999 (log-gap=1.73, lower) has **7 Tier-1 drivers** — biologically rich
- ZB_e_sox19a (endogenous sox19a promoter) has **8 Tier-1 drivers** — natural validation

**Lesson**: Database choice matters more than scoring formula. Always check HOCOMOCO v12 (and ideally Vierstra) before declaring a sequence "grammar-poor".

**Pearson r(log-gap, HOCOMOCO grammar) = −0.33** (across all 26 sequences) — slightly negative correlation. The decoupling between log-gap and biological grammar persists with the better database, but the magnitude in either direction is small. The clearer story is that **most ISM-designed sequences DO contain canonical MHB drivers**; the question is how many and at what positions.

### Outputs

```
results/figures/mhb_grammar_score/
├── mhb_grammar_scores.csv           # Per-sequence scores
├── bucket_counts.csv                # Per-TF-family counts
├── bucket_count_matrix.csv          # Pivot: sequence × bucket
├── mhb_grammar_ranking.{png,pdf}    # Bar chart ranked by score
└── scatter_loggap_vs_mhb_score.{png,pdf}  # log-gap vs grammar scatter

results/wet_lab_candidates_MHB.fa    # rank-1 + rank-10 sequences
```

---

## Code Changes

### DanioCell checkpoint compatibility (backward-compatible)

The DanioCell checkpoint uses different column names than Zebrahub:
- Cell type: `identity.super` (vs `zebrafish_anatomy_ontology_class_fine`)
- Timepoint: `stage.group` (vs `timepoint`)
- `stage.group` values have leading whitespace (e.g., `' 14-21'`)

**Files modified:**
- `src/agenticcre/tools/zebrafish_decima_tools.py` — whitespace stripping on load + V3 column detection in `filter_celltypes()`
- `src/agenticcre/sdk/tools/decima_tools.py` — V3 column detection in `decima_filter_tasks()` and `decima_list_celltypes()`

### Results location

All results are saved to scratch (not in the git worktree):
```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/
├── seed_exploration_mhb/     # Exp 1: 5 random + 3 endogenous seeds
├── mhb_temporal/             # Exp 2: 4 timepoints
└── logs/                     # SLURM stdout/stderr
```

---

## Scripts

| Script | Purpose |
|--------|---------|
| `scripts/run-ISM/run_daniocell_seed_exploration.py` | Parameterized ISM runner (cell type, timepoint, seed, checkpoint) |
| `scripts/run-ISM/submit_daniocell_mhb_seeds.sh` | SLURM array: 5 random seeds for MHB @ 14-21 |
| `scripts/run-ISM/submit_daniocell_mhb_endogenous.sh` | SLURM array: 3 endogenous seeds (mbd3b, si:ch211, sox19a) |
| `scripts/run-ISM/submit_daniocell_mhb_temporal.sh` | SLURM array: MHB @ 4 timepoints (seed=42) |
| `scripts/run-ISM/motif_maps_all_key_sequences.py` | Peaks-parts-list-style TF position maps for all 10 key sequences (4+3+3) |
| `scripts/run-ISM/mhb_grammar_score.py` | MHB-grammar scoring (JASPAR2024, adapted from pareto-master-mhb); ranks candidates + wet-lab FASTA export |
| `scripts/run-ISM/mhb_grammar_score_zebrahub.py` | Apply MHB-grammar scoring (JASPAR2024) to 16 Zebrahub-designed MHB sequences |
| `scripts/run-ISM/mhb_grammar_score_hocomoco.py` | Re-score 26 sequences (10 DanioCell + 16 Zebrahub) with HOCOMOCO v12 — tiered, presence-only scoring with canonical MHB drivers (OTX/EN/GBX/LMX/DMBX/PAX2-5-8) |
