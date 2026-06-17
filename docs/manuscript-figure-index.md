# Manuscript Figure & Analysis Index

> Catalog of **source** analysis figures/plots (.png/.pdf) for the NeurIPS 2026 / Nature Methods
> manuscript. Built 2026-06-11 by sweeping all 45 `agenticCRE*` worktrees; **repointed 2026-06-12**
> after the artifact-promotion backfill (PRs #190/#192) committed most of them into `main`.
>
> **Two catalogs, two layers — don't confuse them:**
> - **This file** = the broad catalog of *source analysis plots* (where each raw figure lives).
> - [`docs/manuscript/figure-provenance.md`](manuscript/figure-provenance.md) = the provenance log
>   for the *final assembled manuscript PDFs* (the BioRender/Illustrator composites). See §F.
>
> **Committed vs worktree-only:** most source figures are now committed in `main` under
> `analysis/<theme>/figures/` (paths below are repo-relative). A few sets were deliberately **not**
> promoted (broken runs, bulky exploratory sweeps, structured-output sessions, composites) — those
> are marked **⚠ worktree-only** with their home worktree.
>
> **Layout:** at most one subfolder under `figures/` (the analysis area); any deeper nesting is
> flattened into the filename with `__` (e.g. `benchmark/ism_adalead_mhb__fig2_ism_vs_adalead.png`).

## TL;DR — where the good stuff lives (committed paths)

| Theme | Committed location (`main`) | Origin worktree |
|-------|------------------------------|-----------------|
| **MHB — final Pareto + picks** | `analysis/pareto_master_mhb/` | `pareto-mhb` |
| **MHB — objective × seed sweep** | `analysis/seed-exploration/figures/pareto-sweep-midbrain_hindbrain_boundary/` | `seed-exploration` |
| **Adaxial / muscle (seeds)** | `analysis/seed-exploration/figures/seed-exploration-log-gap-adaxial_cell/` | `seed-exploration` |
| **Objective functions** | `analysis/seed-exploration/figures/sequence-length-mhb-{log,simple}-gap/` | `seed-exploration` |
| **Optimizer head-to-head (6 methods, matched)** | `analysis/mhb-optimizer-benchmark/figures/unified_optimizer_mhb.{png,pdf}` | `mhb-optimizer-benchmark` |
| **Optimizer compute-budget ladder (iso-compute)** | `analysis/mhb-optimizer-benchmark/figures/budget_vs_score_mhb.{png,pdf}` | `optimizer-deep-dive` |
| **FastSeqProp** | `analysis/fastseqprop-optimization/figures/` | `agenticCRE` (main) |
| **Ledidi** | `analysis/ledidi-vs-ism/figures/` | `agenticCRE` (main) |
| **MHB Pareto landscape (MHB+adaxial)** | `analysis/mhb-pareto-landscape/figures/pareto-{landscape,analysis}/` | `agenticCRE` (main) |
| **Eye / neuron enhancer** | `analysis/eye-enhancer-neuron/figures/` | `agenticCRE` (main) |
| **Peaks parts-list (7 tissues)** | `analysis/peaks-parts-list/figures/` | `peaks-parts-list` |
| **Assembled paper figures** | ⚠ worktree-only → see §F + `figure-provenance.md` | `manuscript` |

---

## A. MHB (midbrain–hindbrain boundary) — ISM + sequence design

### A1. Pareto-master MHB — canonical committed set
`analysis/pareto_master_mhb/` (home: `pareto-mhb`; 2026-05-05)
- `master_pareto_mhb_16hpf.{png,pdf}` — master Pareto scatter, 161 candidates × 2 metrics (simple gap | log gap), colored by scheme. **Main-text candidate.**
- `master_pareto_picked3.{png,pdf}` — top-3 wet-lab picks annotated (now committable after the gitignore cleanup).
- `picked3/` — deep dive on the 3 picks (`picked3_scatter`, `picked3_motif_combined`, per-candidate motif maps).
- `motif_plots/` (combined + 5 individual), `motif_family/` (`family_count_heatmap`, `all_seqs_mhb_ranking`, `scatter_target_loggap_by_mhb_score`).
- Metadata: `manifest.csv`, `metrics.csv`, `all_seqs.fasta`. Doc: `docs/analysis/pareto_master_mhb.md`.

### A2. Objective × seed Pareto sweep
`analysis/seed-exploration/figures/pareto-sweep-midbrain_hindbrain_boundary/` (origin: `seed-exploration`; 2026-03-30)
- 80 ISM runs = 20 seeds × 4 objectives (simple, log-gap ε0.1, log-gap ε0.01, target-only) on DanioDecima MHB@16hpf.
- Best: `diag_02_pareto_by_objective.png` (objective dominates Pareto position), `diag_01_pareto_gap_vs_target_leakage.png` (log-gap ε0.1 = 18% leak vs simple 37%), `03_objective_comparison.png`, `04_dense_landscape.png`, `diag_03_celltype_heatmap_top20.png`.

### A3. End-to-end 4-role agent demo — flagship — ⚠ worktree-only
`agenticCRE-mhb-demo-followup/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/` (2026-06-09, PR #186). **Not promoted** (structured outputs, not figures).
- biologist→ai-ml-scientist→comp-biologist→orchestrator; en2b-anchored discovery + multi-objective ISM sweep + Pareto + 3 picks. `master_report.json/.md`, `ranked_candidates.csv`, 6× `ism_*.csv`, `run2_full_pipeline_trace.html`. **Render the Pareto/3-picks figure from `ranked_candidates.csv`.**

### A4. MHB seed-exploration trajectories
`analysis/mhb-seed-exploration/figures/seed-exploration-mhb/` (origin: main; 2026-02-26 → 03-12)
- `01_specificity_trajectories`, `02_final_specificity_bar`, `06_target_vs_offtarget_traces`, `07/08_activity_vs_specificity_{gap,loggap}`.

### A5. MHB motif scan @ pIGLET
`analysis/mhb-motif-scan/figures/` (origin: main `results/motif_scan/mhb_piglet/`; 2026-04-03) — `enrichment_dotplot.png`, `per_seq_hits.png`, `tf_family_bar.png`.

### A6. MHB Pareto landscape / analysis (MHB + adaxial)
`analysis/mhb-pareto-landscape/figures/pareto-landscape/` and `.../pareto-analysis/` (origin: main; 2026-03-24/25/30)
- `*_mhb.png` and `*_adaxial.png`: `01_dense_landscape`, `02_density_heatmap`, `03_pareto_evolution`, `04_tradeoff_assessment`, `05_pareto_extrapolation`; analysis side `01_pareto_target_vs_background`, `02_trajectory_paths`, `03_multi_metric_pareto`, `05_trajectory_angle`.

### A7. Sequence-length dependence, MHB
`analysis/seed-exploration/figures/sequence-length-mhb-log-gap/` and `.../sequence-length-mhb-simple-gap/` (origin: `seed-exploration`; 2026-03-05) — **have .pdf versions**. `log_gap_and_ratio_vs_length`, `offtarget_fraction_heatmap`, `expression_heatmap_similarity_ordered`, `specificity_vs_length`, `order_sensitivity`, etc.

---

## B. Adaxial / muscle — ISM + sequence design
> "adaxial" = **`adaxial_cell`** (seed-exploration) and **`myotome`** (directed_evo).

### B1. Adaxial seed exploration — best adaxial set
`analysis/seed-exploration/figures/seed-exploration-log-gap-adaxial_cell/` (origin: `seed-exploration`; 2026-03-05)
- 8 seeds (3 endogenous acta1a/apobec2a/txlnba + 5 random), log-gap. `01_specificity_trajectories`, `02_final_specificity_bar`, `04_hamming_distance_matrix`, `05_specificity_vs_target_activity`, `06_target_vs_offtarget_traces`. CV ≈ 8.4% (robust vs MHB 21%).

### B2. Adaxial Pareto landscape/analysis
`analysis/mhb-pareto-landscape/figures/pareto-{landscape,analysis}/*_adaxial.png` (origin: main) — adaxial counterpart to A6 (committed in the same theme).

### B3. Myotome directed-evolution designs
`analysis/directed-evo-celltypes/figures/directed_evo_celltypes_16hpf/` (origin: main; 2026-01-21 / 02-18)
- `designs/myotome_simple/` (`celltype_heatmap`, `celltype_trajectories`, `optimization_history_trajectory`) + `designs/heart_weighted/`; motif logos under `evaluations/myotome_{simple,weighted}/motif_logos/`.
- ⚠ worktree-only: the 28-celltype trajectory comparison panel (incl. `adaxial_cell_comparison.png`) lives in `agenticCRE/results/directed_evo_..._OLD_weighted_broken_similarity_20251206_221945/` — a **broken weighted-objective run**, deliberately not promoted.

---

## C. Objective-function comparison
- **MHB objective benchmark doc** (8 objectives, log-gap wins for lightsheet): `docs/research/MHB-benchmark.md` + `docs/lessons/objective-function-evaluation-protocol.md` (main).
- **By-objective Pareto separation**: A2. **Sequence-length × objective**: A7. **Myotome simple vs weighted** motif logos: B3.
- Caveats: `log_gap` vs MHB-grammar decoupling (r≈0.07); simple-gap yields motif-richer grammar; pIGLET inflates log_gap (project memory).

## D. Seeds
- **Dedicated seed worktree** `seed-exploration` → committed `analysis/seed-exploration/` (adaxial B1 + MHB A2/A7, Hamming matrices, per-seed trajectories).
- **MHB seed trajectories**: A4. **Cross-oracle** AlphaGenome-vs-DanioDecima: `analysis/seed-exploration/figures/alphagen-decima-predict/pareto_alphagen_vs_decima.png` (r≈0.13 — designs oracle-specific).
- ⚠ worktree-only: AutoDesign Phase-1 seed screening (28 seeds) `agenticCRE-auto-design/auto_design/v9/phase1/*/trajectory.csv` (CSV, no PNG).

## E. Optimization-method comparison (ISM / FastSeqProp / Ledidi / AdaLead / SA)

### E0. Unified head-to-head (matched) — THE optimizer-comparison figure
`analysis/mhb-optimizer-benchmark/figures/unified_optimizer_mhb.{png,pdf}` (origin: `mhb-optimizer-benchmark`; PRs #197/#198; 2026-06-16)
- All 6 methods on ONE matched problem (seed42 · MHB@16hpf · log_gap ε=0.1 · EBFP cargo · chr4 locus · Zebrahub oracle); only the optimizer varies. 2×2 panels: (A) final-score bars **+ ISM seed-spread overlay**, (B) native-step convergence, (C) **wall-clock** convergence, (D) target-vs-background. Rendered via the figure-style skill (17/17 checks, editable-text PDF).
- **Result: ISM 0.99 (slowest, ~5 h) > FastSeqProp-STE 0.54 (~55× faster) > SA 0.38 > FSP-Gumbel 0.06 ≈ AdaLead 0.04 > Ledidi −0.02.** ISM robust across 8 seeds (1.06–1.18). Bundles: `analysis/mhb-optimizer-benchmark/sequences/{final_scores.csv, final_sequences.fasta, ism_seed_distribution.csv}`; README + spec under that dir.
- **⚠ Iso-compute caveat — the discrete-method scores are single-operating-point, NOT equal-budget.** ISM/SA/AdaLead ran at very different oracle-call budgets here (ISM ~60k, SA ~8k, AdaLead ~240), so SA's 0.38 and AdaLead's 0.04 are **budget-starved**, not an intrinsic method gap. At *matched* budget (see **E0b**) the ranking collapses — SA→0.96, AdaLead→0.89 at 60k (vs ISM 0.99), and at ~20k both slightly **exceed** ISM. Read E0's bars as "each method at its default setting," not "iso-compute." (FSP-STE/Gumbel/Ledidi are gradient methods — a different regime, not on the budget ladder.)
- **E1–E3 below are the source / earlier per-method runs** that feed (ISM/SA/AdaLead, FastSeqProp) or predate (Ledidi) this matched figure.

### E0b. Compute-budget ladder (ISM/SA/AdaLead) — the iso-compute correction to E0
`analysis/mhb-optimizer-benchmark/figures/budget_vs_score_mhb.{png,pdf}` (origin: `optimizer-deep-dive`; 2026-06-17)
- Best log_gap vs oracle-call budget (log-x), ISM/SA/AdaLead each at {2k, 8k, 20k, 60k}; the ★ stars mark E0's three (unequal-budget) operating points. Figure-style 17/17, editable PDF. Data `analysis/mhb-optimizer-benchmark/sequences/budget_scores.csv`; write-up `analysis/mhb-optimizer-benchmark/budget_sweep/README.md`.
- **Finding: E0's ISM ≫ SA ≫ AdaLead ordering is largely a budget artifact.** AdaLead 0.04→0.89 and SA 0.38→0.96 when given ISM's 60k budget; **budget crossover** at low compute (AdaLead > SA > ISM at ≤8k; SA/AdaLead > ISM at 20k). Honest claim: *ISM wins given a large oracle budget; AdaLead/SA are more budget-efficient when calls are limited.* Caveats: single seed42; AdaLead's "60k" is approximate (offspring).

### E1. ISM vs AdaLead vs SA benchmark — the method-comparison set
`analysis/autodesign-mhb/figures/benchmark/` (files prefixed `ism_adalead_mhb__`; origin: `auto-design`; 2026-04-08)
- `fig2_ism_vs_adalead.png`, `fig6_pareto_scatter.png`, `fig1_score_diversity.png` (diversity collapse 8→1 by gen 30), `fig3/fig4_*_mutation_map.png`, `fig5_hamming_distances.png`; 80-seed AdaLead `adalead_pareto80/pareto_scatter_adalead.{png,pdf}`.
- **Finding: crossover never beats ISM** — single-objective elitist selection kills off-objective diversity. (Per-method trajectory CSVs `benchmark/seed42_mhb/` are ⚠ worktree-only.)

### E2. FastSeqProp
`analysis/fastseqprop-optimization/figures/` (origin: main; 2026-03-06/08) — `fastseqprop_sweep/` (`sweep_heatmap_lr_vs_anneal`, `sweep_ranking`, `sweep_trajectory_top5`, `sweep_hamming_heatmap`), `fastseqprop_multirestart/` (`multirestart_*`), + root `fastseqprop_summary.png`, `fastseqprop_comparison_{walltime,iteration}.png`. Finding: STE ≈ 70%, Gumbel ≈ 62% of ISM.

### E3. Ledidi vs ISM
`analysis/ledidi-vs-ism/figures/` (origin: main; 2026-02-11) — `ledidi_vs_ism_comparison_20260211_030729.png` + `results/ledidi_vs_ism_20260211_001546/`, plus the early SDK-migration trajectories (`sdk_optimization_trajectory`, `sdk_vs_old_comparison`).

---

## F. Assembled manuscript figures — ⚠ worktree-only (provenance: see figure-provenance.md)
The final composite PDFs live in `agenticCRE-manuscript/figures/` (`Fig_agent_overview.pdf`,
`Fig_hybrid_workflow.pdf`, `Fig_agent_architecture.pdf` + BioRender cartoons). They are **not** in
`main` (`*.pptx`/large composite PDFs stay in the manuscript worktree).
**Their source/regeneration provenance is tracked authoritatively in
[`docs/manuscript/figure-provenance.md`](manuscript/figure-provenance.md)** — update that file when a
composite is regenerated; this index does not duplicate it.

## G. Adjacent tissue/validation sets (committed)
- **Eye / neuron enhancer** (#65): `analysis/eye-enhancer-neuron/figures/` — `eye_enhancer_24hpf{,_agentV2/comparison,_SDK_v5}` (v1-simple vs v2-weighted vs v5-SDK + motif logos).
- **Peaks parts-list, 7 tissues**: `analysis/peaks-parts-list/figures/` (Pareto parts-list vs ISM, logap-by-timepoint DanioCell vs Zebrahub; cross-tissue `cross_tissue_*.png`) + `sequences/` (per-tissue `seeds.fasta`).
- **Biologist distal-peak discovery**: `analysis/biologist-peaks-distal/figures/` (`overlay_pareto_endogenous{,_zoom}.{png,pdf}`; pax2a recovery Jaccard 0.81–0.92).
- **Endogenous-promoter baseline** (#68, curated subset): `analysis/endogenous-promoter-baseline/figures/` — `results/-{6.3drl,2.8elavl3,1tbxta}_promotor/activity_heatmap.png`, `all_promoters_analysis/{marker_genes,olfactory_dominance}`, `all_promoters_analysis_comp/cluster_enrichment_2kb_summary` + a gene-UMAP. ⚠ worktree-only: the full clustering sweep (`agenticCRE/figures/all_promoters_analysis/clustering/`, `results/all_promoters_200bp_analysis/`).
- **Tissue design examples**: `analysis/design-seq-examples/` (`figures/specificity_landscape.png` LPM tiling + `sequences/top_tiles.fasta`); `analysis/crested/sequences/` (CREsted MHB designed seq). tbxta/notochord & hematopoietic are analysis-only (RESULTS.md, no plots, in `design-seq-examples`).
