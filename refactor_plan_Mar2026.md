# Repository Refactoring Plan

## Context

The agenticCRE repo has grown organically through many experiments and features. The result: 148 tracked scripts with flat structure, 169 tracked files in `reports/` (138 of which are PNGs/CSVs/SLURM logs that shouldn't be in git), redundant documentation across 68 docs files, and stray files at root level. This refactor will clean the repo into a maintainable state.

**Timing**: Execute AFTER all active worktree PRs are merged to main (11 worktrees currently active). The refactor branch should be created from a clean main.

**Branch**: `refactor` (created from main after PR merges)

---

## Phase 1: Root Directory Cleanup

### 1a. Remove stray files
```
git rm run_muscle_design.sh                    # move to scripts/ first
git rm agent_test/plot_optimization_trajectory.py
git rm agent_test/run_plot.slurm
git rm agent_test/run_test.slurm
git rm agent_test/test_sdk_agent.py
git rm agent_test/test_sdk_design.py
git rm agent_test/test_sdk_predict.py
```
- Move `run_muscle_design.sh` → `scripts/design/run_muscle_design.sh`
- Delete `agent_test/` entirely (old scratch directory, superseded by `tests/` and `scripts/agent-test-V6/`)

### 1b. Delete root CSV files (untracked, just disk cleanup)
```bash
rm cns_enhancer_optimization_16hpf.csv cns_optimization_run{1,2,3,4,5}.csv
```

### 1c. Verify .gitignore covers output dirs
Already covered: `results/`, `figures/`, `lightning_logs/`, `prediction/`, `*.egg-info/`

---

## Phase 2: `reports/` — Untrack Binary/Log Files (138 files)

**Problem**: 138 tracked PNGs, CSVs, SLURM .err/.out files. These are experiment outputs, not source code.

### 2a. Untrack all binary and log files
```bash
# Add to .gitignore
reports/**/*.png
reports/**/*.csv
reports/**/*.err
reports/**/*.out
reports/**/*.fasta
reports/**/*.json
reports/**/*.txt

# Remove from git tracking (keeps files on disk)
git rm --cached reports/**/*.png reports/**/*.csv reports/**/*.err reports/**/*.out reports/**/*.fasta reports/**/*.json reports/**/*.txt
```

### 2b. Keep only markdown reports and scripts in git
These 31 files stay tracked:
- `reports/.gitkeep`
- `reports/MATHIAS_DIRECTED_EVOLUTION_RESULTS_ANALYSIS.md`
- `reports/TRAJECTORY_COMPARISON_MATHIAS_VS_YOURS.md`
- `reports/figures/README.md`
- `reports/figures/scripts/*.py` and `*.sh` (3 files)
- `reports/figures/src/agenticcre/analysis/*.py` (3 files)
- `reports/muscle_promoters_decima_zf/*.py` and `*.sh` (analysis scripts, 9 files)
- `reports/muscle_promoters_decima_zf/decima_zebrahub_finetuned_checkpoint.md`
- `reports/simple_vs_weighted_power2/ANALYSIS_REPORT.md`
- `reports/simple_vs_weighted_power2/MUSCLE_EXPERIMENT_COMPARISON.md`

### 2c. Move analysis scripts out of reports/
Scripts inside `reports/` should live in `scripts/`:
```
reports/figures/scripts/analyze_promoter_clusters.py     → scripts/analysis/
reports/figures/scripts/run_genome_wide_prediction.py     → scripts/genome-wide/
reports/figures/scripts/submit_genome_wide_prediction.sh  → scripts/genome-wide/
reports/muscle_promoters_decima_zf/*.py (7 scripts)      → scripts/analysis/muscle-promoters/
reports/muscle_promoters_decima_zf/*.sh (2 scripts)      → scripts/analysis/muscle-promoters/
```

### 2d. Move analysis source code out of reports/
```
reports/figures/src/agenticcre/analysis/__init__.py           → already exists in src/
reports/figures/src/agenticcre/analysis/clustering_analyzer.py → src/agenticcre/analysis/
reports/figures/src/agenticcre/analysis/genome_wide_predictor.py → src/agenticcre/analysis/
```
Check if these already exist in `src/agenticcre/analysis/` — if so, delete the duplicates.

### 2e. Consolidate reports/ with results/
After cleanup, `reports/` will contain only a few markdown reports. Consider:
- Move `reports/MATHIAS_DIRECTED_EVOLUTION_RESULTS_ANALYSIS.md` → `docs/reference/`
- Move `reports/TRAJECTORY_COMPARISON_MATHIAS_VS_YOURS.md` → `docs/reference/`
- Move `reports/simple_vs_weighted_power2/ANALYSIS_REPORT.md` → `docs/reference/`
- Move `reports/simple_vs_weighted_power2/MUSCLE_EXPERIMENT_COMPARISON.md` → `docs/reference/`
- Then `reports/` can be reduced to just `.gitkeep` (all outputs are gitignored)
- `results/` stays as the single output directory (already mostly gitignored, only 8 tracked files)

### 2f. Untrack results/ tracked files
```bash
git rm --cached results/reproduce-adaxial-cell/*.png results/reproduce-adaxial-cell/*.csv results/reproduce-adaxial-cell/*.txt
git rm --cached results/reproduce-mhb/*.csv
# Add to .gitignore: results/**
```

---

## Phase 3: `scripts/` Reorganization

**Problem**: 42 Python scripts + many shell scripts at root level with flat structure.

### Proposed structure:
```
scripts/
├── design/                          # CRE design workflows
│   ├── design_all_celltypes.py
│   ├── design_muscle_enhancer.py
│   ├── design_muscle_enhancer_similarity_weighted.py
│   ├── design_muscle_enhancer_zebrafish.py
│   ├── design_eye_enhancer_v2.py
│   ├── run_muscle_design.sh         (from root)
│   ├── run_agenticcre_design.sh
│   ├── interactive_design.sh
│   └── slurm/                       (existing, keep)
│       └── submit_all_celltypes.sh
│
├── analysis/                        # Post-optimization analysis (existing dir, expand)
│   ├── analyze_simple_vs_weighted.py
│   ├── analyze_approach_comparison.py
│   ├── analyze_intermediate_rounds.py
│   ├── analyze_muscle_promoter_profile.py
│   ├── investigate_simple_vs_mathias_mystery.py
│   ├── compare_aggregation_methods.py
│   ├── analyze_2kb_clusters.py
│   ├── compare_evaluations.py       (already here)
│   ├── __init__.py                  (already here)
│   └── muscle-promoters/            (new, from reports/)
│       ├── analyze_celltype_activities.py
│       ├── calculate_specificity_metrics.py
│       └── ...
│
├── consolidation/                   # Result consolidation & metrics
│   ├── consolidate_results.py
│   ├── consolidate_predictions.py
│   ├── consolidate_gene_expression_by_lineage.py
│   ├── compute_all_metrics.py
│   ├── compute_specificity_metrics.py
│   ├── compute_celltype_similarity.py
│   ├── compute_zebrahub_similarity.py
│   ├── regenerate_simple_trajectories.py
│   ├── generate_similarity_weighted_trajectories.py
│   └── extract_mathias_trajectories.py
│
├── visualization/                   # All plotting scripts
│   ├── plot_all_trajectories.py
│   ├── plot_optimization_trajectory.py
│   ├── plot_gene_expression_heatmaps.py
│   ├── plot_muscle_gene_heatmaps.py
│   ├── plot_three_way_trajectory_comparison.py
│   ├── cluster_gene_expression.py
│   ├── cluster_gene_expression_tracks.py
│   ├── visualize_tissue_groups.py
│   ├── visualize_myf5_olfactory_bias.py
│   ├── promoter_length_umap_comparison.py
│   └── publication/                 (rename from plotting/)
│       ├── _common.py
│       ├── plot_trajectory_all_objectives.py
│       ├── plot_objective_schematics.py
│       ├── plot_pareto_frontier.py
│       ├── plot_celltype_diagnosis.py
│       ├── plot_radar_comparison.py
│       └── plot_coda_bending.py
│
├── genome-wide/                     # Genome-wide prediction pipeline
│   ├── predict_single_batch.py
│   ├── slurm_submit.py
│   ├── submit_parallel_prediction.sh
│   ├── submit_1kb_prediction.sh
│   ├── submit_2kb_prediction.sh
│   └── analyze_promoter_clusters.py  (from reports/)
│
├── evaluation/                      # (existing, keep as-is)
│   ├── sanity_checks.py
│   ├── literature_validation.py
│   ├── evaluate_sequence.py
│   ├── run_eye_enhancer_analysis.py
│   ├── batch_evaluate_designs.py
│   ├── motif_celltype_eval.py
│   └── mpra/
│
├── inspection/                      # Diagnostic & inspection tools
│   ├── find_muscle_tasks.py
│   ├── inspect_decima_tasks.py
│   ├── create_task_celltype_mapping.py
│   ├── sanity_check_gtf.py
│   ├── debug_optimization.py
│   └── monitor_designs.py
│
├── cross-species/                   # Cross-species validation
│   └── test_cross_species_transfer.py
│
├── seed_exploration/                # (existing, keep)
├── run-ISM/                         # (existing, keep)
├── reproduce/                       # (existing, keep)
│
├── experiments/                     # Experiment-specific scripts (archive-ish)
│   ├── eye-enhancer/                # Consolidate 6 eye enhancer dirs
│   │   ├── README.md                # Note: v1-v5 are SDK iteration history
│   │   ├── design_eye_enhancer_1kb.py
│   │   ├── design_eye_enhancer_24hpf_v2.py
│   │   ├── design_eye_enhancer_agentic_v5.py  # Keep only latest
│   │   ├── analyze_eye_enhancer_motifs.py
│   │   ├── compare_simple_vs_weighted_eye_enhancer.py
│   │   └── plot_trajectory_comparison.py
│   ├── agent-test-V6/              # (existing, move here)
│   └── muscle-enhancer-test/       # (existing, move here)
│
├── slurm/                           # Generic SLURM wrappers (consolidate scattered .sh)
│   ├── slurm_tool_runner.sh
│   ├── slurm_decima.sh
│   └── submit_all_celltypes_variants/  # (from slurm_scripts/)
│
├── utils/                           # (existing, keep)
│   ├── FishEnrichR.py
│   └── cast_to_mp4.py              (move from root)
│
└── reasoning_tests/                 # (existing, keep)
```

### Key moves:
- 42 root-level .py files → organized into 8 subdirectories
- 5 eye enhancer SDK version dirs → consolidated into `experiments/eye-enhancer/` (keep latest + analysis scripts only)
- Scattered `submit_*.sh` files → moved next to their Python scripts or into `slurm/`
- `slurm_scripts/` → merged into `slurm/`

---

## Phase 4: `docs/` Deduplication

### 4a. ISM Caveats (3 copies → 1)
- **Keep**: `docs/design/objective-functions/ISM_OPTIMIZATION_CAVEATS.md` (canonical location)
- **Delete**: `docs/ISM_caveats.md` (root-level duplicate)
- **Delete**: `docs/design/loss-functions/ISM_CAVEATS.md` (duplicate)

### 4b. Objective functions (3 overlapping → 1 canonical + 1 archive)
- **Keep**: `docs/design/objective-functions/OBJECTIVE_FUNCTION_REFERENCE.md` (Mar 2026, canonical)
- **Archive**: `docs/design/objective-functions/OBJECTIVE_FUNCTIONS.md` → `docs/archive/`
- **Archive**: `docs/design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md` → `docs/archive/`

### 4c. Orchestration (7 docs → 3 active + archive rest)
- **Keep**: `docs/design/orchestration/AGENT_ARCHITECTURE.md` (current state)
- **Keep**: `docs/design/orchestration/ORCHESTRATION_IMPLEMENTATION.md` (implementation reference)
- **Keep**: `docs/design/orchestration/RICH_CLI_DESIGN.md` (still planned)
- **Archive**: `ORCHESTRATION_IMPROVEMENT_PLAN.md` → `docs/archive/`
- **Archive**: `AGENT_IMPROVEMENT_V2.md` → `docs/archive/`
- **Archive**: `AGENTIC_ARCHITECTURE_PROPOSAL.md` → `docs/archive/`
- **Archive**: `agentic-workflow-debug.md` → `docs/archive/`

### 4d. Architecture (7 docs → consolidate)
- **Keep**: `docs/architecture/FRAMEWORK_COMPARISON.md`
- **Keep**: `docs/architecture/agent_architecture.md`
- **Archive**: `CLAUDE_AGENT_SDK_MIGRATION_PLAN.md` → `docs/archive/`
- **Archive**: `migration_to_agent_sdk.md` → `docs/archive/`
- **Archive**: `REASONING_IMPROVEMENT_PLAN.md` → `docs/archive/`
- **Archive**: `REASONING_PHILOSOPHY_COMPARISON.md` → `docs/archive/`

### 4e. Temporal objectives (2 → 1)
- **Merge**: `TEMPORAL_OBJECTIVE_STRATEGIES.md` + `TEMPORAL_OBJECTIVE_IMPLEMENTATION.md` → single `TEMPORAL_OBJECTIVES.md`

### 4f. Evaluation (3 docs — keep as-is)
These cover distinct aspects (plan, scoring, composite). Keep but add a `README.md` index.

### 4g. Technical (2 docs → 1)
- **Keep**: `docs/technical/ARCHITECTURE.md` (comprehensive)
- **Archive**: `docs/technical/core_architecture_design.md` (older, largely duplicated)

### 4h. Loss functions dir
- **Delete**: `docs/design/loss-functions/ISM_CAVEATS.md` (moved above)
- **Keep**: `docs/design/loss-functions/MULTI_TISSUE_LOSS_PLAN.md`
- Consider merging `loss-functions/` into `objective-functions/` since they're closely related

### 4i. Other cleanup
- **Archive**: `docs/design/TIERED_OPTIMIZATION_STRATEGY.md` (no recent activity)
- **Archive**: `docs/design/PHASE2_MOTIF_ANALYSIS_PLAN.md` (no recent activity)
- **Archive**: `docs/design/SLURM_JOB_OFFLOADING.md` (implemented or deferred)
- **Keep**: `docs/design/MHB_objective_function_benchmark.md` (recent, active)
- **Keep**: `docs/design/seed-sequence-exploration.md` (active work)
- **Move**: `docs/coda_implementation.md` → `docs/design/coda_implementation.md`

### Net result: ~68 tracked docs → ~40 active + ~20 archived

---

## Phase 5: `figures/` — .gitignore + Organize

**Status**: Already 0 tracked files in git. Just ensure .gitignore coverage and organize on disk.

### 5a. Confirm .gitignore entry
```
figures/
```
Already present — no action needed.

### 5b. Organize on-disk structure (not tracked, just for local use)
```
figures/
├── genome-wide/           # rename from all_promoters_analysis/
│   ├── clustering/
│   └── marker-genes/
├── objective-benchmarks/  # ISM objective comparison figures
├── seed-exploration/      # Seed strategy figures
└── README.md              # Document figure organization
```

---

## Phase 6: `notebooks/` — Minor Cleanup

Current state is already clean (5 tutorial notebooks). Minor improvements:

### 6a. Add topic prefixes for clarity
```
notebooks/
├── setup/
│   └── 00_setup_check.py
├── tutorials/
│   ├── 01_data_preprocessing.py
│   ├── 02_similarity_computation.py
│   ├── 03_minimal_agent_design.py
│   └── 04_meta_agent_reasoning.py
└── analysis/
    └── reproduce_daniodecima/   (move from untracked to here, if ready)
```

OR keep flat structure with clear numbering (current is fine if no growth expected).

---

## Phase 7: .gitignore Updates

Add/consolidate these entries:
```gitignore
# Output directories (consolidate existing entries)
results/
reports/**/*.png
reports/**/*.csv
reports/**/*.err
reports/**/*.out
reports/**/*.fasta
reports/**/*.json
reports/**/*.txt
figures/

# Keep reports markdown and scripts tracked
!reports/**/*.md
!reports/**/*.py
!reports/**/*.sh
!reports/.gitkeep
```

---

## Phase 8: Update CLAUDE.md

After refactoring, update:
- `Key Files to Know` table with new paths
- `scripts/run-ISM/` references
- Any script paths referenced in docs

---

## Execution Checklist

1. [ ] Merge/close all active worktree PRs
2. [x] Clean up stale worktrees (tools-expand, daniodecima-reproduce, reasoning-improve, evaluation-analysis)
3. [ ] Create `refactor` branch from updated main
4. [ ] Execute Phase 1 (root cleanup)
5. [ ] Execute Phase 2 (reports/ untrack + consolidate)
6. [ ] Execute Phase 3 (scripts/ reorganize)
7. [ ] Execute Phase 4 (docs/ deduplicate)
8. [ ] Execute Phase 5 (figures/ organize)
9. [ ] Execute Phase 6 (notebooks/ minor)
10. [ ] Execute Phase 7 (.gitignore)
11. [ ] Execute Phase 8 (CLAUDE.md update)
12. [ ] Run tests: `TEST_MODE=fast pytest tests/unit -x -q`
13. [ ] Verify no broken imports
14. [ ] Create PR with summary of all changes

## Stale Worktrees Cleaned Up

These worktrees were removed (0 dirty files, 0 commits ahead of main):

| Worktree | Branch | Status |
|----------|--------|--------|
| `agenticCRE-tools-expand` | tools-expand | Removed |
| `agenticCRE-daniodecima-reproduce` | daniodecima-reproduce | Removed |
| `agenticCRE-reasoning-improve` | reasoning-improve | Removed |
| `agenticCRE-evaluation-analysis` | evaluation-analysis | Removed |
