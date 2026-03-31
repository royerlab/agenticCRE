# Report Outline: Pareto Front Analysis of ISM-Designed MHB Enhancers

**Date:** 2026-03-30
**Duration:** ~12 minutes (~12 slides)
**Audience:** Computational biology team / PI (balanced technical + narrative)
**Analysis Directory:** `agenticCRE-seed-exploration` (branch: `seed-exploration-pareto`, PR #73)

---

## Narrative Arc

We asked whether ISM-designed CRE sequences exhibit a Pareto trade-off between target expression and specificity. Using 80 ISM runs (20 seeds x 4 objective functions) on DanioDecima for MHB at 16hpf, we found that objective function choice — not seed — is the dominant factor in where designs land on the Pareto front. Log-gap (epsilon=0.1) emerges as the best objective for lightsheet imaging: it produces the cleanest specificity (18% leaky off-targets) with acceptable expression, outperforming simple gap (37% leaky) and target-only (100% leaky). Cross-model evaluation of AlphaGenome-ft sequences revealed near-zero correlation with DanioDecima, motivating model-specific optimization. Motif analysis confirms ISM learns biologically correct MHB motifs (Sox 20.8x, TCF/LEF 7.5x enriched).

---

## Slide-by-Slide Outline

### Slide 1: Title
- **Title:** Pareto Front Analysis of ISM-Designed MHB Enhancers
- **Subtitle:** 80 conditions (20 seeds x 4 objectives) — DanioDecima, 16hpf
- **Date:** March 30, 2026

### Slide 2: Motivation & Question
- **Key message:** Does ISM produce a trade-off between target expression and specificity? Can we navigate it by choosing different objectives?
- **Talking points:**
  - ISM (In-Silico Mutagenesis) is greedy hill-climbing — each seed finds one local optimum
  - Previous 16-seed exploration showed MHB log-gap r=0.528 with target — weak positive, suggesting 2D structure
  - Question: does a multi-objective sweep reveal a clear Pareto front?
- **Speaker notes:** Mention that this builds on the Feb 2026 seed exploration (PR #18)

### Slide 3: Experiment Design — Multi-Objective Pareto Sweep
- **Key message:** 20 seeds x 4 objectives = 80 ISM runs, each 100 rounds on DanioDecima
- **Talking points:**
  - 4 objectives: simple gap (T-B), log-gap epsilon=0.1, log-gap epsilon=0.01, target-only
  - Same 20 seeds across all objectives for paired comparison
  - MHB @ 16hpf, chr4 insertion site, EBFP cargo
  - ~5.9M total DanioDecima forward passes
- **Speaker notes:** Each run takes ~1.5hr (H100) or ~4-5hr (A6000). Total: ~400 GPU-hours on preempted partition.

### Slide 4: The Pareto Front Exists — Colored by Objective
- **Key message:** The 4 objectives land in completely separate regions of the expression-specificity landscape
- **Figure(s):** `results/pareto-sweep-midbrain_hindbrain_boundary/figures/diag_02_pareto_by_objective.png`
- **Talking points:**
  - Target-only (red): top-left — high expression, no specificity
  - Gap (blue): mid-right — best absolute gap, moderate leakage
  - Log-gap (green/orange): lower-right — best specificity, lower expression
  - Clear separation: objective choice > seed choice for Pareto position
- **Speaker notes:** Left panel = gap metric, right = log-gap metric. The Pareto front connects all four clusters.

### Slide 5: Off-Target Leakage — The Key Diagnostic
- **Key message:** Log-gap epsilon=0.1 has only 18% leaky off-targets vs 37% for gap and 100% for target-only
- **Figure(s):** `results/pareto-sweep-midbrain_hindbrain_boundary/figures/diag_01_pareto_gap_vs_target_leakage.png`
- **Talking points:**
  - Color = % of 24 off-target cell types with >50% of target expression
  - Top-left cluster (target-only) is all dark red — no specificity at all
  - Bottom-right (gap-optimized) is green — but at lower target expression
  - The trade-off gradient is clear and continuous
- **Speaker notes:** This is perhaps the most important figure — it shows you can't have both high expression AND clean specificity with any single objective.

### Slide 6: Quantitative Comparison Across Objectives
- **Key message:** Log-gap epsilon=0.1 is the sweet spot — highest log-gap (1.11) with tightest variance (+/-0.09)
- **Figure(s):** `results/pareto-sweep-midbrain_hindbrain_boundary/figures/diag_06_objective_summary.png`
- **Talking points:**
  - Gap: Target=4.15, leaky=37% — "rising tide lifts all boats" strategy
  - Log-gap 0.1: Target=1.57, leaky=18% — 2.5x less expression but 2x less leakage
  - Log-gap 0.01: Target=0.75 — too conservative, likely below detection threshold
  - Target-only: Target=5.81, leaky=100% — positive control for non-specific
- **Speaker notes:** Table from the report. Key message: epsilon=0.1 gives the best balance.

### Slide 7: Per-Celltype Expression Profiles
- **Key message:** Neural crest, somite, and spinal cord are the main off-target leakers across all objectives
- **Figure(s):** `results/pareto-sweep-midbrain_hindbrain_boundary/figures/diag_03_celltype_heatmap_top20.png`
- **Talking points:**
  - MHB column (blue highlight) is enriched but not dominant
  - Neural crest and somite consistently high — likely share TF binding grammar with MHB
  - These off-targets are biologically plausible: neural crest derives from neural plate border
  - Important for wet-lab validation: expect some signal in these cell types
- **Speaker notes:** Heatmap shows top 20 sequences by gap. All are from simple-gap objective (they have highest absolute expression).

### Slide 8: Dense Pareto Landscape — 1600 Trajectory Points
- **Key message:** The Pareto envelope peaks at mid-range target expression and curves downward for log-gap
- **Figure(s):** `results/pareto-landscape/01_dense_landscape_mhb.png`
- **Talking points:**
  - Every ISM round from 16 original seeds plotted (1600 points total)
  - Left panel: gap vs target — nearly linear (r=0.905), no trade-off
  - Middle panel: log-gap vs target — clear Pareto envelope with negative slope at high target
  - Right panel: ratio — similar to log-gap
  - Color = ISM round (early=purple, late=yellow)
- **Speaker notes:** This is from the original 16-seed exploration. The 80-condition sweep confirms and extends this finding.

### Slide 9: Cross-Model Disagreement — AlphaGenome-ft vs DanioDecima
- **Key message:** Two models have learned fundamentally different sequence-expression mappings for MHB (r=0.13)
- **Figure(s):** `results/alphagen-decima-predict/pareto_alphagen_vs_decima.png`
- **Talking points:**
  - 50 AlphaGenome-ft MHB-optimized sequences evaluated by DanioDecima
  - DanioDecima: near-zero target expression, negative specificity for all 50
  - Cross-model correlation: r=0.13 (target), r=-0.20 (log-gap)
  - Motivates model-specific optimization — can't transfer designs between oracles
- **Speaker notes:** This doesn't necessarily mean AlphaGenome is wrong — the models trained on different data with different architectures. But it means designs are model-specific.

### Slide 10: Motif Enrichment Confirms Biological Relevance
- **Key message:** ISM-optimized MHB sequences are enriched for biologically correct TF motifs
- **Talking points:**
  - Sox (SOX2/3): 20.8x enriched — neural/MHB identity
  - TCF/LEF (Wnt pathway): 7.5x enriched — canonical MHB patterning signal
  - TATA-box: 4.8x enriched — core promoter element
  - ETS (FGF targets): 1.3x — ubiquitous, consistent with FGF signaling
  - Simple consensus matching; full JASPAR PWM would give finer resolution
- **Speaker notes:** This is reassuring — the model isn't just learning arbitrary sequence patterns, but biologically meaningful TF binding sites.

### Slide 11: Sampling & Scalability
- **Key message:** 98 ISM-optimized sequences cover the major Pareto structure; diminishing returns beyond ~50 seeds
- **Talking points:**
  - Total: 98 unique sequences (90 MHB + 8 adaxial), ~5.9M DanioDecima evaluations
  - Sequence space: 4^200 ~ 10^120 — ISM explores ~60K evaluations per run
  - Bootstrap extrapolation: ~12% Pareto-optimal at N=100 (power law -0.44)
  - Task difficulty matters: MHB CV=21% (seed-dependent), adaxial CV=8.4% (robust)
- **Speaker notes:** 20 seeds x 4 objectives is sufficient for the major conclusions. More seeds would refine the front but not change the qualitative picture.

### Slide 12: Conclusions & Next Steps
- **Key message:** Log-gap epsilon=0.1 is the recommended objective for MHB enhancer design
- **Talking points:**
  - **Recommendation for Vera:** Use log-gap 0.1, select top 3-5 seeds, include gap + target-only controls
  - **Next:** Full JASPAR motif scan (MOODS/pyjaspar), cross-model investigation, wet-lab candidate selection
  - **Paper claim:** Objective function choice navigates the Pareto front; ISM learns biologically relevant motifs
  - **Open question:** Why do AlphaGenome-ft and DanioDecima disagree? Fine-tuning issue or fundamental architecture difference?

---

## Backup Slides

### Backup 1: Pareto Evolution Over Rounds
- **Figure(s):** `results/pareto-landscape/03_pareto_evolution_mhb.png`
- **When to use:** "How does the Pareto front develop over ISM rounds?"

### Backup 2: Pareto Scaling Extrapolation
- **Figure(s):** `results/pareto-landscape/05_pareto_extrapolation_mhb.png`
- **When to use:** "How many seeds do we need?"

### Backup 3: Density Heatmap of Reachable Space
- **Figure(s):** `results/pareto-landscape/02_density_heatmap_mhb.png`
- **When to use:** "What does the full reachable expression space look like?"

### Backup 4: Target vs Background by Objective
- **Figure(s):** `results/pareto-sweep-midbrain_hindbrain_boundary/figures/diag_05_target_vs_background.png`
- **When to use:** "How do the objectives differ in raw target vs background?"

### Backup 5: Cross-Celltype Comparison (MHB vs Adaxial)
- **Figure(s):** `results/pareto-analysis/04_cross_celltype_comparison.png`
- **When to use:** "Does the Pareto structure differ across cell types?"

### Backup 6: Trajectory Paths in Expression Space
- **Figure(s):** `results/pareto-analysis/02_trajectory_paths_mhb.png`
- **When to use:** "How do individual seeds navigate the expression landscape?"

### Backup 7: Off-Target Leakage Detail
- **Figure(s):** `results/pareto-sweep-midbrain_hindbrain_boundary/figures/diag_04_offtarget_leakage.png`
- **When to use:** "What's the worst-case off-target for each objective?"

---

## Artifact Summary

### Included (7 figures)
| Figure | Slide | Purpose |
|--------|-------|---------|
| `diag_02_pareto_by_objective.png` | 4 | Pareto front colored by objective |
| `diag_01_pareto_gap_vs_target_leakage.png` | 5 | Leakage gradient visualization |
| `diag_06_objective_summary.png` | 6 | 4-panel quantitative comparison |
| `diag_03_celltype_heatmap_top20.png` | 7 | Per-celltype expression profiles |
| `01_dense_landscape_mhb.png` | 8 | 1600-point Pareto landscape |
| `pareto_alphagen_vs_decima.png` | 9 | Cross-model disagreement |
| (text-only slide) | 10 | Motif enrichment table |

### Backup (7 figures)
| Figure | Purpose |
|--------|---------|
| `03_pareto_evolution_mhb.png` | Pareto front over ISM rounds |
| `05_pareto_extrapolation_mhb.png` | How many seeds needed |
| `02_density_heatmap_mhb.png` | Reachable expression space |
| `diag_05_target_vs_background.png` | Raw Target vs Background |
| `04_cross_celltype_comparison.png` | MHB vs Adaxial comparison |
| `02_trajectory_paths_mhb.png` | Trajectory paths per seed |
| `diag_04_offtarget_leakage.png` | Leakage detail by objective |

### Skipped (15 figures)
| Figure | Reason |
|--------|--------|
| `01_pareto_target_vs_loggap.png` (sweep) | Redundant with diag_02 |
| `02_pareto_target_vs_gap.png` (sweep) | Redundant with diag_02 |
| `03_objective_comparison.png` (sweep) | Superseded by diag_06 |
| `04_dense_landscape.png` (sweep) | Partial data version |
| `05_seed_consistency.png` (sweep) | Minor finding |
| `06_target_vs_background_by_obj.png` (sweep) | Redundant with diag_05 |
| All adaxial-specific figures (5) | Different cell type, backup only |
| `03_multi_metric_pareto_*.png` | Covered by dense landscape |
| `05_trajectory_angle_*.png` | Minor finding |
| `04_tradeoff_assessment_*.png` | Superseded by sweep results |
