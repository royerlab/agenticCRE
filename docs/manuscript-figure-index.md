# Manuscript Figure & Analysis Index

> Cross-worktree catalog of figures/plots (.png/.pdf) for the NeurIPS 2026 / Nature Methods
> manuscript. Built 2026-06-11 by sweeping all 45 `agenticCRE*` worktrees.
> Paths are absolute. Most figures are **untracked local artifacts** living in ONE worktree only
> (not committed), so they exist nowhere else — note the worktree before assuming `main` has them.

## TL;DR — where the good stuff lives

| Theme | Best worktree(s) | Anchor directory |
|-------|------------------|------------------|
| **MHB — final Pareto + picks** | `agenticCRE-pareto-mhb` (committed) | `analysis/pareto_master_mhb/` |
| **MHB — objective × seed sweep** | `agenticCRE-seed-exploration` | `results/pareto-sweep-midbrain_hindbrain_boundary/figures/` |
| **MHB — end-to-end agent demo (newest)** | `agenticCRE-mhb-demo-followup` | `examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/` |
| **Adaxial / muscle** | `agenticCRE-seed-exploration`, `agenticCRE` | `results/seed-exploration-log-gap-adaxial_cell/figures/`, `results/pareto-{analysis,landscape}/*_adaxial.png` |
| **Objective functions** | `agenticCRE-seed-exploration`, `agenticCRE-auto-design` | sequence-length-mhb-{log-gap,simple-gap}, `docs/design/MHB_objective_function_benchmark.md` |
| **Seeds** | `agenticCRE-seed-exploration` | `results/seed-exploration-log-gap-*/figures/` |
| **Optimizer comparison (ISM/AdaLead/SA)** | `agenticCRE-auto-design` | `auto_design/benchmark/ism_adalead_mhb/figures/` |
| **FastSeqProp** | `agenticCRE` (main) | `results/fastseqprop_sweep/`, `results/fastseqprop_multirestart/` |
| **Ledidi** | `agenticCRE` (main) | `agent_test/results/ledidi_vs_ism_20260211_001546/` |
| **Assembled paper figures** | `agenticCRE-manuscript` | `figures/Fig_agent_overview/`, `figures/Fig_agent_architecture/` |

---

## A. MHB (midbrain–hindbrain boundary) — ISM + sequence design

### A1. Pareto-master MHB — the canonical committed figure set (home: `agenticCRE-pareto-mhb`)
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-pareto-mhb/analysis/pareto_master_mhb/`
(also committed into `main` and every branch — but this is its home/edit branch; 2026-05-05)
- `master_pareto_mhb_16hpf.png/.pdf` — master Pareto scatter, 161 candidates × 2 metrics (simple gap | log gap), colored by scheme (AutoDesign / ISM / ISM-locus / ISM-pareto-sweep). **Main-text candidate.**
- `master_pareto_picked3.png/.pdf` — same plot, top-3 wet-lab picks annotated.
- `picked3/` — deep dive on the 3 picks: `picked3_scatter`, `picked3_motif_combined`, per-candidate motif maps (`AD-exploit-her5_c1_C`, `ISM-random_seed42`, `ISMps-simple-seed_888`).
- `motif_plots/` — per-candidate JASPAR motif maps (combined + 5 individual).
- `motif_family/` — `family_count_heatmap`, `all_seqs_mhb_ranking`, `scatter_target_loggap_by_mhb_score`.
- Metadata: `manifest.csv`, `metrics.csv`, `all_seqs.fasta`. Doc: `docs/analysis/pareto_master_mhb.md`.

### A2. Objective × seed Pareto sweep (home: `agenticCRE-seed-exploration`)
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/pareto-sweep-midbrain_hindbrain_boundary/figures/` (2026-03-30)
- 80 ISM runs = 20 seeds × 4 objectives (simple, log-gap ε0.1, log-gap ε0.01, target-only) on DanioDecima MHB@16hpf.
- Best: `diag_02_pareto_by_objective.png` (objective dominates Pareto position), `diag_01_pareto_gap_vs_target_leakage.png` (log-gap ε0.1 = 18% leak vs simple 37%), `03_objective_comparison.png`, `04_dense_landscape.png`, `diag_03_celltype_heatmap_top20.png`.

### A3. End-to-end 4-role agent demo — NEWEST, flagship (home: `agenticCRE-mhb-demo-followup`)
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-mhb-demo-followup/examples/mhb_16hpf_demo_run/session_20260609_222330_c69322ed/` (2026-06-09, PR #186)
- Biologist → ai-ml-scientist → comp-biologist → orchestrator pipeline; en2b-anchored discovery + multi-objective ISM sweep (random_seed42 + en2b × log_gap/simple/target_only) + Pareto + 3 picks.
- Mostly structured outputs (no PNG): `master_report.json/.md`, `ranked_candidates.csv`, 6× `ism_*.csv` trajectories, `run2_full_pipeline_trace.html`, per-role reasoning reviews. **Render the Pareto/3-picks figure from `ranked_candidates.csv`.**

### A4. MHB seed exploration trajectories (main)
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-mhb/figures/` (2026-02-26 → 03-12)
- `01_specificity_trajectories`, `02_final_specificity_bar`, `06_target_vs_offtarget_traces`, `07/08_activity_vs_specificity_{gap,loggap}`.

### A5. MHB motif scan @ pIGLET (main)
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/motif_scan/mhb_piglet/figures/` (2026-04-03)
- `enrichment_dotplot.png`, `per_seq_hits.png`, `tf_family_bar.png`.

### A6. MHB Pareto landscape / analysis (main; both MHB & adaxial variants)
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/pareto-landscape/` and `results/pareto-analysis/` (2026-03-24/25/30)
- `*_mhb.png`: `01_dense_landscape_mhb`, `02_density_heatmap_mhb`, `03_pareto_evolution_mhb`, `04_tradeoff_assessment_mhb`, `05_pareto_extrapolation_mhb`; analysis side `01_pareto_target_vs_background_mhb`, `02_trajectory_paths_mhb`, `03_multi_metric_pareto_mhb`, `05_trajectory_angle_mhb`.

### A7. Sequence-length dependence, MHB (home: `agenticCRE-seed-exploration`)
`.../results/sequence-length-mhb-log-gap/figures/` and `.../sequence-length-mhb-simple-gap/figures/` (2026-03-05) — **have .pdf versions**. `log_gap_and_ratio_vs_length`, `offtarget_fraction_heatmap`, `expression_heatmap_similarity_ordered`, `specificity_vs_length`, `order_sensitivity`, etc.

---

## B. Adaxial / muscle — ISM + sequence design
> Note: "adaxial" appears as **`adaxial_cell`** (seed-exploration) and as **`myotome`** (directed_evo). The
> `directed_evo_..._OLD_weighted_broken_similarity_...` weighted runs had a similarity bug — prefer `myotome_simple`.

### B1. Adaxial seed exploration (home: `agenticCRE-seed-exploration`) — best adaxial set
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-adaxial_cell/figures/` (2026-03-05)
- 8 seeds (3 endogenous: acta1a/apobec2a/txlnba + 5 random) under log-gap. `01_specificity_trajectories`, `02_final_specificity_bar`, `04_hamming_distance_matrix`, `05_specificity_vs_target_activity`, `06_target_vs_offtarget_traces`. Low CV ≈ 8.4% (robust task vs MHB 21%). Summary CSV included.

### B2. Adaxial Pareto landscape/analysis (main)
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/pareto-landscape/*_adaxial.png` and `results/pareto-analysis/*_adaxial.png` (2026-03-24/25) — full adaxial Pareto counterpart set to A6.

### B3. Myotome directed-evolution designs (main)
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/designs/myotome_simple/` (2026-01-21 / 02-18)
- `figures/celltype_heatmap.{png,pdf}`, `figures/celltype_trajectories.{png,pdf}`, `optimization_history_trajectory.png`; motif logos under `evaluations/myotome_{simple,weighted}/motif_logos/`.
- 28-celltype trajectory comparison panel (incl. `myotome_comparison.png`, `adaxial_cell_comparison.png`) in `.../directed_evo_..._OLD_weighted_broken_similarity_20251206_221945/figures/trajectories/` (2025-12-05, weighted-objective bug — use cautiously).

---

## C. Objective-function comparison
- **MHB objective benchmark doc** (8 objectives, log-gap wins for lightsheet): `agenticCRE-auto-design/docs/design/MHB_objective_function_benchmark.md` (mirrors `docs/research/MHB-benchmark.md` + `docs/lessons/objective-function-evaluation-protocol.md` in main).
- **By-objective Pareto separation**: see A2 (`diag_02_pareto_by_objective.png`, `03_objective_comparison.png`).
- **Sequence-length × objective** (log-gap vs simple-gap, side by side, with PDFs): see A7.
- **Myotome simple vs weighted** motif logos: B3.
- Caveat memos: `log_gap` vs MHB-grammar decoupling (r≈0.07); simple-gap yields motif-richer grammar; pIGLET inflates log_gap. (See project memory.)

## D. Seeds
- **Dedicated seed worktree**: `agenticCRE-seed-exploration` — adaxial (B1) + MHB (A2, A7) seed sweeps, Hamming-distance matrices, per-seed trajectories, seed-vs-objective Pareto.
- **MHB seed trajectories in main**: A4.
- **AutoDesign Phase-1 seed screening** (28 seeds: 20 random + 8 endogenous en2a/fgf8a/gbx2/her5/otx2b/pax2a/pax5/wnt1): `agenticCRE-auto-design/auto_design/v9/phase1/*/trajectory.csv` (CSV, no PNG).
- Finding: endogenous seeds plateau, random overtake by round 50–100; CV scales with task difficulty.

## E. Optimization-method comparison (ISM / FastSeqProp / Ledidi / AdaLead / SA)

### E1. ISM vs AdaLead vs SA benchmark (home: `agenticCRE-auto-design`) — the method-comparison set
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/figures/` (2026-04-08)
- `fig2_ism_vs_adalead.png` (head-to-head trajectory), `fig6_pareto_scatter.png`, `fig1_score_diversity.png` (diversity collapse 8→1 by gen 30), `fig3/fig4_*_mutation_map.png`, `fig5_hamming_distances.png`.
- 80-seed multi-objective AdaLead: `.../adalead_pareto80/pareto_scatter_adalead.{png,pdf}`.
- Single-seed 3-way (ISM/SA/AdaLead, seed42): `.../benchmark/seed42_mhb/{ism,sa,adalead}/trajectory.csv`.
- Reports: `report_ism_adalead.md`, `adalead-mhb-80seeds-4obj.md`. **Finding: crossover never beats ISM — single-objective elitist selection kills off-objective diversity.**

### E2. FastSeqProp (main)
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/fastseqprop_sweep/` and `results/fastseqprop_multirestart/` (2026-03-08) + root `fastseqprop_summary.png`, `fastseqprop_comparison_{walltime,iteration}.png` (2026-03-06).
- `sweep_heatmap_lr_vs_anneal`, `sweep_ranking`, `sweep_trajectory_top5`, `sweep_hamming_heatmap`; `multirestart_best_of_n`, `multirestart_best_trajectories`, `multirestart_distribution`.
- Finding: STE ≈ 70%, Gumbel ≈ 62% of ISM performance.

### E3. Ledidi vs ISM (main)
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/agent_test/results/ledidi_vs_ism_20260211_001546/ledidi_vs_ism_comparison_20260211_030729.png` (2026-02-11; dup in `agent_test/figures/`). Early agent-test phase, single comparison plot.

---

## F. Assembled manuscript figures (worktree: `agenticCRE-manuscript`)
`/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-manuscript/` — LaTeX paper skeleton (`main.tex`, `sections/`, `paperpile.bib`). Composite figures (2026-05-03):
- `figures/Fig_agent_overview/Fig_agent_overview.pdf` (16 MB), `Fig_hybrid_workflow.pdf` (22 MB)
- `figures/Fig_agent_architecture/Fig_agent_architecture.pdf` (20 MB)
- `figures/Fig_agent_overview/biorender-cartoons/` — `DNA-design-biologists.pdf`, `synthetic_promoter_zebrafish_ct_tp.pdf`
> These are the only **assembled/illustrator-level** main figures; everything above is source analysis.

## G. Adjacent tissue/validation sets (useful for supp / context)
- **Eye / optic enhancer design** (main, largest single set, 33 imgs, 2026-01): `results/eye_enhancer_24hpf{,_agentV2/comparison,_SDK_v5}/` — v1-simple vs v2-weighted vs v5-SDK trajectories + motif logos. (Neuron tissue #65.)
- **Peaks parts-list, 7 tissues** (`agenticCRE-peaks-parts-list`): `results/peaks-parts-list/{midbrain_hindbrain_boundary,optic_cup,epidermis,neural_crest,hindbrain,hemangioblasts,hatching_gland}/figures/` — Pareto parts-list vs ISM, logap-by-timepoint (DanioCell vs Zebrahub); cross-tissue summary in `.../figures/cross_tissue_*.png`.
- **Biologist distal-peak discovery** (`agenticCRE-biologist-peaks-distal`): `analysis/biologist_peaks_distal_mhb/figures/overlay_pareto_endogenous{,_zoom}.{png,pdf}` (pax2a recovery Jaccard 0.81–0.92).
- **Endogenous-promoter baseline** (main, #68): `figures/all_promoters_analysis/` (clustering, UMAP, marker genes) + `results/all_promoters_analysis_comp/` (cluster enrichment barplots, gene UMAPs) + `prediction/results/-{6.3drl,2.8elavl3,1tbxta}_promotor/activity_heatmap.png`.
- **Tissue design examples** (`agenticCRE-design-seq-examples`): `examples/drl/specificity_landscape.png` (LPM tiling); tbxta/notochord & hematopoietic are analysis-only (RESULTS.md, no plots).
- **Cross-oracle check** (`agenticCRE-seed-exploration`): `results/alphagen-decima-predict/pareto_alphagen_vs_decima.png` (AlphaGenome vs DanioDecima, r≈0.13 — designs are oracle-specific).
