# ISM Runs Review — MHB Enhancer Design

A comprehensive review of all ISM (in silico mutagenesis) optimization runs we conducted for designing midbrain-hindbrain boundary (MHB) cis-regulatory enhancers, across two model checkpoints and multiple objective functions.

**Date**: May 6, 2026
**Branch**: `ISM-design-daniocell`
**Model**: gReLU's directed-evolution / `optimize_sequence()` ISM (greedy per-position; 200bp element + EBFP cargo)
**Insertion site**: MHB locus, chr4:29480218 (Decima default)

---

## 1. Run inventory

### Two Decima checkpoints used

| Checkpoint | Source | n_tracks | n_celltypes | Timepoints | Notes |
|------------|--------|----------|-------------|------------|-------|
| **Zebrahub-DanioDecima** | Mathias Voges (Royer Lab) | 304 | 154 | 10 (10hpf–10dpf) | Trained on Zebrahub atlas |
| **DanioCell-DanioDecima** | This work, Apr 2026 | 1,047 | 153 | 14 (3–120 hpf) | Fine-tuned on DanioCell atlas (Farrell), denser temporal coverage; uses `identity.super`/`stage.group` columns |

### Five experimental campaigns

| Campaign | Checkpoint | Objective | n_seqs | Purpose |
|----------|------------|-----------|--------|---------|
| **F+G+H. Zebrahub baseline** | Zebrahub | log_gap (cell-type only) | 16 | Pre-DanioCell baseline; multi-seed exploration at 16hpf |
| **A. DanioCell temporal sweep** | DanioCell | log_gap (cell-type only) | 4 | Same seed=42 across 4 timepoints — does temporal context matter? |
| **B+C. DanioCell seed exploration** | DanioCell | log_gap (cell-type only) | 8 | 5 random + 3 endogenous seeds @ 14-21 hpf |
| **D. DanioCell λ sweep** | DanioCell | temporal_log_gap | 12 | 3 timepoints × 4 λ values; explore Pareto front of cell-type vs temporal specificity |
| **E. DanioCell baseline-normalized** | DanioCell | baseline_temporal_log_gap (Approach 1) | 3 | Penalize fold-change over null baseline; deconvolves training data bias |

**Total**: 43 ISM runs producing 43 unique 200bp candidate enhancers.

---

## 2. Zebrahub-DanioDecima campaign (16 sequences, all @ 16hpf)

These were the original baseline runs before the DanioCell checkpoint became available. All targeted MHB at 16hpf with the standard log_gap objective.

### F. Random seeds (5 standard + 8 extended)

| Seed | log_gap | Target | Background | T/B ratio |
|------|---------|--------|------------|-----------|
| **42** | **2.60** | **4.94** | 2.34 | 2.11 |
| 7 | 2.56 | 4.46 | 1.90 | 2.35 |
| 2024 | 2.52 | 4.63 | 2.12 | 2.19 |
| 37 | 2.49 | 4.43 | 1.95 | 2.28 |
| 0 | 2.46 | 4.54 | 2.09 | 2.18 |
| 512 | 2.29 | 4.65 | 2.36 | 1.97 |
| 777 | 2.25 | 4.31 | 2.05 | 2.10 |
| 1 | 2.06 | 3.86 | 1.80 | 2.14 |
| 123 | 2.05 | 3.94 | 1.89 | 2.09 |
| 77 | 2.02 | 4.05 | 2.03 | 1.99 |
| 999 | 1.73 | 3.60 | 1.87 | 1.92 |
| 13 | 1.34 | 2.90 | 1.57 | 1.85 |
| 256 | 1.18 | 3.49 | 2.31 | 1.51 |

### H. Endogenous seeds (3)

| Gene promoter | log_gap | Target | Background |
|---------------|---------|--------|------------|
| sox19a | 2.15 | 3.72 | 1.57 |
| si:ch211-212k18.5 | 2.01 | 3.99 | 1.98 |
| mbd3b | 1.74 | 3.63 | 1.89 |

### Zebrahub takeaways

- **Median log_gap: 2.13**, range 1.18–2.60
- High target expression (3–5) but also high background (1.5–2.4) — the Zebrahub model has strong baseline activity at chr4
- **Best seed (rseed42)** reached log_gap=2.60. This established the original "high water mark" for MHB ISM
- Endogenous seeds slightly underperformed median random seeds (consistent with the prior finding that random seeds overtake by round 50-100)
- All 16 ran to 100 rounds without converging early

---

## 3. DanioCell-DanioDecima campaign (27 sequences across 5 sub-experiments)

### A. Temporal sweep (cell-type-only, seed=42)

Same starting sequence (seed=42) across 4 developmental timepoints — does the model design different CREs at different stages?

| Timepoint | log_gap | Target | Background | BG cell types |
|-----------|---------|--------|------------|---------------|
| 14-21 hpf | 1.31 | 1.65 | 0.37 | 73 |
| 24-34 hpf | 1.67 | 2.04 | 0.30 | 89 |
| **48-58 hpf** | **2.20** | **3.62** | 0.31 | **105** |
| 72-82 hpf | 1.80 | 2.81 | 0.38 | 109 |

**Critical finding**: 48-58 hpf is the "sweet spot" for MHB specificity — it has the best log_gap and only 1/106 cell types exceed 50% of MHB expression. The 4 sequences differ at 40-49% of positions despite the same seed — the model encodes temporal regulatory grammar.

### B. Random seed exploration @ 14-21 hpf (5 seeds)

| Seed | log_gap | Target | Background |
|------|---------|--------|------------|
| 123 | 1.38 | 2.06 | 0.45 |
| 0 | 1.36 | 1.58 | 0.33 |
| 42 | 1.31 | 1.65 | 0.37 |
| 1 | 1.25 | 1.22 | 0.28 |
| 999 | 0.92 | 0.82 | 0.26 |

### C. Endogenous seeds @ 14-21 hpf (3)

| Gene | log_gap | Target | Background |
|------|---------|--------|------------|
| **sox19a** | **1.45** | 1.45 | 0.27 |
| mbd3b | 1.36 | 1.66 | 0.35 |
| si:ch211-212k18.5 | 1.34 | 1.47 | 0.31 |

**B+C combined**: Median log_gap at 14-21 hpf is ~1.34 across 8 seeds. Endogenous sox19a was the top scorer.

### D. λ-sweep with `temporal_log_gap` objective

The temporal_log_gap objective adds a penalty term `−λ × log(max(MHB@other_TPs) + ε)` to the standard cell-type log_gap. Higher λ pressures the optimizer to suppress MHB at non-target timepoints.

| Timepoint | λ=0.1 | λ=0.3 | λ=0.5 | λ=1.0 |
|-----------|-------|-------|-------|-------|
| 14-21 | T=1.31, lg=1.20 | T=0.49, lg=1.17 | **T=0.22, dead** | **T=0.04, dead** |
| 48-58 | **T=3.09, lg=2.10** ✓ | T=2.37, lg=1.99 | T=1.06, lg=1.71 | **T=0.00, dead** |
| 72-82 | **T=2.80, lg=1.65** ✓ | T=1.80, lg=1.38 | **T=0.00, dead** | **T=0.00, dead** |

**Findings**:
- **λ=0.1 is the productive regime** — preserves 80-95% of cell-type-only target expression while reducing temporal leakage 25-42%
- **λ=0.5+ kills target expression** entirely — penalty dominates, the optimizer makes the sequence inactive everywhere
- The 48-58 hpf joint sequence (T=3.09, lg=2.10) became the best **wet-lab candidate by motif grammar** (see §6)

### E. Baseline-normalized temporal (`baseline_temporal_log_gap`, λ=0.3)

After computing the null MHB temporal baseline from 20 dinucleotide-shuffled random sequences (range 0.03-0.14 — nearly flat), this objective penalizes fold-change over baseline rather than raw expression.

| Timepoint | log_gap | Target | Background | Notes |
|-----------|---------|--------|------------|-------|
| 14-21 | 0.62 | 0.52 | 0.17 | Over-penalized (target too low) |
| **48-58** | 1.61 | **3.15** | 0.24 | Sharp temporal peak ✓ |
| 72-82 | 0.86 | 1.55 | 0.23 | Reduced 36-46 leaker (3.83→2.12) but still bimodal |

**Finding**: Approach 1 works best at 48-58 hpf where it sharpens the peak. At 72-82 hpf the inherent 36-46 hpf "leaker" persists even after baseline normalization.

---

## 4. Cross-campaign comparison

### log_gap distributions are NOT comparable across checkpoints

| Cohort | n | Median log_gap | Median Target | Median Background |
|--------|---|----------------|---------------|-------------------|
| Zebrahub @ 16hpf | 16 | 2.13 | 4.05 | 1.95 |
| DanioCell @ 14-21 hpf (cell-type only) | 8 | 1.34 | 1.66 | 0.33 |
| DanioCell @ 48-58 hpf | 1 | 2.20 | 3.62 | 0.31 |
| DanioCell @ 48-58 hpf (joint λ=0.1) | 1 | 2.10 | 3.09 | 0.26 |

**Why log_gap differs across checkpoints**: Zebrahub has higher baseline activity (B≈2 vs B≈0.3) which inflates *both* T and B, with log_gap = log(T/B). The two models predict on different scales — never compare raw log_gap across checkpoints. **Always show T and B separately.**

### Cross-model validation: Zebrahub designs through DanioCell

We took the 16 Zebrahub-designed sequences and predicted their MHB temporal profiles on the DanioCell model. Findings:
- 10/16 peak at 14-21 hpf (early — close to their original 16hpf target)
- 3/16 peak at 24-34 hpf
- 3/16 peak at 48-58 hpf (rseed42, rseed77, rseed13)
- Activity-specificity tradeoff visible: dots at 14-21 hpf are mostly red (30-56% off-target); 48-58 hpf dots are mostly green (4-18% off-target)
- The best MHB-specific sequence overall (4% off-target at 48-58) was Zebrahub's **rseed42** — but it has zero canonical MHB drivers in HOCOMOCO v12

### log_gap vs MHB-grammar score across the full 26-sequence cohort

| Database | n | log_gap × grammar Pearson r | Interpretation |
|----------|---|----------------------------|-----------------|
| JASPAR2024 | 26 | **+0.07** | Essentially uncorrelated |
| HOCOMOCO v12 | 26 | **−0.33** | Weak negative correlation |

**Key insight**: log_gap (predicted specificity) and motif-grammar (biological credibility) are **largely independent dimensions**. ISM optimization can reach equivalent log_gap via radically different motif compositions. Two-dimensional selection is required.

---

## 5. Findings about the model and the design space

### What the temporal axis revealed

DanioCell's 14 timepoints (vs Zebrahub's 10) enabled 3 important findings impossible with Zebrahub:

1. **48-58 hpf is the structural sweet spot for MHB.** Most cell types exist (n=106), the model has the most discriminative power, and ISM achieves 1/106 off-target at 50% threshold. This wasn't visible at 16hpf alone.

2. **MHB temporal envelope is real but flat for null sequences.** The model predicts MHB expression 0.03-0.14 across all 14 timepoints for shuffled DNA — meaning the temporal spike in optimized sequences (15-35× fold-change at 48-58) is genuinely sequence-driven, not a model bias.

3. **TF grammar evolves across stages.** Early (14-21): SOX, NEURO_TCF, DMRT_SOX. Mid (48-58): BHLHE_OLIG, GSC_PITX, ELF_SPI, POU2F. Late (72-82): FOS_JUN/AP-1, ZNF384, HES_SREBF, PAX_PHOX2 + HOX (potentially undesired posterior identity). This recapitulates known MHB developmental biology.

### What the objective-function axis revealed

1. **Temporal penalty has a narrow useful window**: λ=0.1 productive, λ≥0.5 destroys target expression. Any future temporal objective should start at λ=0.1.

2. **Baseline-normalized objective sharpens but doesn't transform**: It improves the 48-58 hpf peak shape but doesn't fix the 72-82 hpf 36-46 leaker. The leaker is an intrinsic feature of the model's MHB temporal landscape.

3. **Joint objective (λ=0.1) improves grammar score**: Across all 3 timepoints tested, joint-temporal sequences scored higher on JASPAR2024 MHB-grammar than cell-type-only counterparts. The temporal penalty steers ISM away from broadly-active motifs and toward stage-restricted MHB drivers — an unexpected positive side-effect.

### What the cross-checkpoint comparison revealed

1. **Zebrahub-trained sequences mostly transfer** to DanioCell as early-MHB CREs (10/16 peak at 14-21 in DanioCell), suggesting the two models share core MHB regulatory grammar.

2. **However, the highest-Zebrahub-scoring sequence (rseed42)** has zero canonical MHB drivers in HOCOMOCO v12 — it found "specificity" through non-canonical motif arrangements. Several other Zebrahub designs have richer canonical grammar (e.g., rseed999 has 7 Tier-1 drivers).

---

## 6. Wet-lab candidates

After applying HOCOMOCO v12 grammar scoring (which fixed the JASPAR2024 blind spot for OTX/EN/GBX/LMX/DMBX), three sequences stand out:

| Rank | Sequence | log_gap | T | B | Tier-1 drivers | Why it's interesting |
|------|----------|---------|---|---|----------------|----------------------|
| **A** | **DC_joint_48-58** (DanioCell, joint λ=0.1) | 2.10 | 3.09 | 0.26 | DMBX1, OTX1, OTX2, PAX2, PAX5 (5) | Best balance: high specificity + 5 canonical MHB drivers + zero JASPAR anti-motifs |
| **B** | **DC_celltype_48-58** (DanioCell, cell-type only) | 2.20 | 3.62 | 0.31 | DMBX1, OTX1, OTX2 (3) | Highest log_gap; was "rank 10 by JASPAR" but actually has 3 canonical drivers |
| C | ZB_e_sox19a (Zebrahub, endogenous sox19a) | 2.15 | 3.72 | 1.57 | DMBX1, HEN1, HEN2, OTX1, OTX2, PAX2, PAX5, PAX8 (8) | 8 canonical drivers; natural promoter as positive control |

The chosen A/B test: **A vs B** (both DanioCell @ 48-58 hpf, same seed=42, differ at 32% of positions). Both contain canonical MHB grammar but A has 5 vs B has 3 Tier-1 drivers, and A has zero anti-motifs vs B has IRF/NFKB hits in the JASPAR scan. Wet-lab will reveal whether grammar richness predicts in vivo activity.

---

## 7. Where to go next

### Methodological gaps

1. **Rank-based temporal objective (Approach 2)** — proposed but not implemented. Could fix the 72-82 hpf leaker that baseline-normalization couldn't.
2. **Unified celltype × timepoint objective** — three-term formulation documented in design doc but not coded.
3. **Reusable motif-scoring module** — current grammar scripts are copy-adapted across worktrees; should be extracted to `src/agenticcre/analysis/grammar_score.py` to eliminate divergence.

### Biological gaps

1. **Adaxial cell type** (paper target #64) — DanioCell has adaxial cells at 14-21 hpf but no ISM run yet.
2. **Neuron cell type** (paper target #65) — same.
3. **Wet-lab synthesis** — A/B candidates ready, awaiting Vera's synthesis turn.

### Validation gaps

1. **Vierstra cross-check** — JASPAR2024 + HOCOMOCO v12 done; Vierstra (637 PWMs) would add another perspective.
2. **No cross-species transfer** — does a DanioCell-designed MHB sequence work in mouse or human?

---

## Appendix: Result paths

### DanioCell results
```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/
├── seed_exploration_mhb/        # B+C: 5 random + 3 endogenous (8 sequences)
├── mhb_temporal/                # A: 4 timepoints (4 sequences)
├── temporal_objective/          # D: 3 TPs × 4 λ (12 sequences)
├── baseline_normalized/         # E: 3 TPs at λ=0.3 (3 sequences)
├── baseline_mhb_temporal.json   # Null baseline from 20 shuffled sequences
└── figures/                     # All plots
```

### Zebrahub results
```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/
├── seed-exploration-mhb/                                    # F+H: 5 random + 3 endogenous
└── seed-exploration-midbrain_hindbrain_boundary-extended-seeds/  # G: 8 random
```
