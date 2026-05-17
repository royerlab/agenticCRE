# Session Wrap-up: ISM-design-daniocell

**Dates**: Apr 12–30, 2026
**Branch**: `ISM-design-daniocell` (12 commits ahead of main)
**Worktree**: `agenticCRE-ISM-design-daniocell`
**Design doc**: `docs/design/ISM-design-daniocell.md`

---

## What was accomplished

### 1. DanioCell checkpoint integration
- Added `identity.super` / `stage.group` column support (backward-compatible with Zebrahub)
- Whitespace stripping for DanioCell's stage labels (leading spaces in `stage.group`)
- Checkpoint: `/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/daniocell_experiments_20260406_114453/pretrained_decima-human_rep0_lr3e-05_seed42/version_0`
- 1,047 tracks, 153 cell types, 14 timepoints (3–120 hpf)

### 2. MHB ISM experiments
- **Seed exploration** (8 seeds: 5 random + 3 endogenous): median log-gap 1.348, matches Zebrahub baseline (~1.3)
- **Temporal experiment** (4 timepoints, seed=42): 48-58 hpf achieves 2.20 log-gap with only 1% off-target at >50% threshold
- **Cross-model validation**: 16 Zebrahub-designed MHB sequences through DanioCell — mostly early-peaking (10/16 peak at 14-21 hpf), specificity improves at later stages

### 3. Temporal objective function development
- **`temporal_log_gap`**: joint cell-type + temporal specificity. λ=0.1 reduces temporal leakage 25-42% while preserving 80-95% target expression. λ≥0.5 kills expression.
- **`baseline_temporal_log_gap`**: fold-change over null baseline. Null baseline is nearly flat (0.03-0.14), confirming temporal spike is sequence-driven, not model bias.
- **λ sweep**: 3 timepoints × 4 λ values = 12 SLURM jobs. Mapped the Pareto frontier.
- **Forward-pass validation**: confirmed temporal penalty sharpens MHB peak at target timepoint

### 4. Motif enrichment analysis
- SOX_SRY significantly enriched in all 8/8 MHB designs (FDR=0.038)
- Stage-specific TF grammar discovered:
  - Early (14-21): SOX_SRY, NEURO_TCF, DMRT_SOX (Wnt/neural patterning)
  - Mid (48-58): BHLHE_OLIG, GSC_PITX, ELF_SPI, POU2F_POU3F (neural commitment)
  - Late (72-82): FOS_JUN/AP-1, ZNF384, HES_SREBF, PAX_PHOX2, HOXB_LHX (boundary maintenance)
- **14 core motifs** shared across all timepoints (cell-type identity)
- **61 timepoint-specific motifs** (temporal window encoding)

### 5. Visualizations (10 publication-quality figures)
- Composite motif architecture + temporal expression profile
- Motif position maps (v1 and v2 — core collapsed, temporal highlighted)
- Motif class composition bar chart
- MHB temporal profiles, MHB vs background, cell-type × timepoint heatmaps
- Off-target fraction across timepoints
- Temporal objective comparison (λ=0 vs λ=0.1 vs λ=0.3)
- Zebrahub designs temporal specificity (overlay + 16-panel grid)

---

## Key scientific findings

1. **48-58 hpf is the sweet spot for MHB specificity**: 106 background cell types, 1% off-target (1/106 above 50% of MHB). Far better than 14-21 hpf (14% off-target with only 73 background CTs).

2. **Stage-specific TF grammar**: The model designs fundamentally different 200bp sequences at each stage (40-49% sequence divergence, near random). PAX motifs appear exclusively at 72-82 hpf — consistent with Pax2 as the canonical late MHB marker.

3. **Null baseline is flat**: Random DNA predicts 0.03-0.14 MHB expression across timepoints. The temporal spike at 36-58 hpf in designed sequences is genuinely sequence-driven (15-35× fold-change over baseline), not model training data bias. The bias is in how strongly ISM *amplifies* motifs at data-rich timepoints.

4. **Temporal penalty works but has limits**: λ=0.1 consistently reduces temporal leakage. 48-58 hpf responds best (sharpest peak). 72-82 hpf is structurally hard — the 36-46 hpf leaker persists even with temporal penalty.

5. **Zebrahub designs transfer**: 16 Zebrahub-designed MHB sequences (optimized at single 16hpf timepoint) show early-peaking profiles through DanioCell, but with large variation in temporal shape and cell-type specificity.

---

## Results location

All on scratch (survives worktree operations):
```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell/
├── seed_exploration_mhb/          # 5 random + 3 endogenous seeds
├── mhb_temporal/                  # 4 timepoints, cell-type only (λ=0)
├── temporal_objective/            # 12 runs: 3 TPs × 4 λ values
├── baseline_normalized/           # 3 runs: Approach 1, λ=0.3
├── baseline_mhb_temporal.json     # Null baseline from 20 shuffled sequences
├── motif_analysis/
│   ├── mhb_seeds_motifs/          # Seed exploration motif enrichment
│   ├── mhb_temporal_motifs/       # Temporal motif enrichment
│   └── temporal_objective/        # λ=0 vs λ=0.1 motif comparison
├── figures/                       # All plots (png + pdf)
│   ├── composite_motif_trajectory.*           # Main summary figure
│   ├── designed_sequence_motif_maps_v2.*      # Temporal motif architecture
│   ├── motif_class_composition.*              # Bar chart
│   ├── mhb_temporal_profiles.*                # Expression over timepoints
│   ├── mhb_vs_background_temporal.*           # MHB vs bg, 4 panels
│   ├── celltype_timepoint_heatmaps.*          # Top 40 CTs × TPs
│   ├── specificity_heatmaps.*                 # Log2 fold over mean
│   ├── offtarget_fraction_temporal.*           # % off-target over time
│   ├── baseline_normalized_profiles.*         # Approach 1 comparison
│   ├── baseline_normalized_foldchange.*       # Fold-change view
│   ├── temporal_objective_comparison.*        # λ=0 vs λ=0.1 vs λ=0.3
│   ├── temporal_objective_offtarget.*         # Off-target comparison
│   ├── zebrahub_designs_daniocell_temporal.*  # 16 Zebrahub designs
│   ├── zebrahub_temporal_specificity_overlay.* # Activity + specificity
│   └── zebrahub_temporal_specificity_grid.*   # 16-panel grid
└── logs/                          # SLURM stdout/stderr
```

---

## Commits on branch

```
a7c03c1 feat: add cross-model validation — 16 Zebrahub MHB designs through DanioCell
cfc2090 docs: add null baseline analysis and unified celltype×timepoint objective
760060b feat: add baseline-normalized temporal objective (Approach 1)
c6b77f7 docs: add model temporal baseline analysis and follow-up experiment designs
db60227 feat: add composite figure — motif architecture + temporal expression
ae8bfb6 feat: add v2 motif position maps — core collapsed, temporal highlighted
d6a15fd feat: add designed sequence motif position maps with temporal color coding
b9bec5f docs: add temporal objective results, forward-pass validation, and motif analysis
31c7c2d feat: add temporal_log_gap objective for joint celltype+temporal CRE design
d8d4629 feat: add temporal expression profile analysis with visualizations
5c0f36a docs: add ISM results and temporal motif enrichment analysis
e38a32c feat: add DanioCell checkpoint support and ISM exploration scripts
```

---

## Technical learnings

### DanioCell checkpoint column names
DanioCell uses `identity.super` (cell type) and `stage.group` (timepoint) with **leading whitespace** (e.g., `' 14-21'`). Fix: strip all string columns in `task_df` at load time in `_load_model()`. The code also needed `identity.super` added to the celltype column detection in `filter_celltypes()`, `decima_filter_tasks()`, and `decima_list_celltypes()`.

### SLURM libstdc++ conflict
`module load data.science` loads R 4.3 which puts an older `libstdc++.so.6` on `LD_LIBRARY_PATH`, breaking scipy/pandas imports. Fix:
```bash
export LD_LIBRARY_PATH=$CONDA_PREFIX/lib:$(echo $LD_LIBRARY_PATH | tr ':' '\n' | grep -v '/hpc/apps/r/' | tr '\n' ':')
```

### Temporal penalty lambda tuning
- λ=0.1 is productive for raw `temporal_log_gap`
- λ=0.3 works for `baseline_temporal_log_gap` (fold-change numbers are larger)
- λ≥0.5 kills target expression across all timepoints — the penalty dominates

### Null baseline verification protocol
Always compute null baseline (20 dinucleotide-shuffled sequences) before interpreting temporal results. Any temporal spike must be compared against this baseline to distinguish sequence-driven signal from model bias.

---

## Follow-up tasks (prioritized)

### P0 — Urgent
1. **Create PR** for ISM-design-daniocell branch (12 clean commits)
2. **Wire motif_scan_mcp / motif_interpret_mcp** stubs in analysis_server.py to real implementation

### P1 — High priority
3. **Rank-based temporal objective** (Approach 2) for the 72-82 hpf case where baseline-norm didn't fully resolve the 36-46 leaker
4. **Adaxial cell type experiments** with DanioCell checkpoint (paper target, issue #64)
5. **Unified 3-term objective** (cell-type + max CT off-target + temporal fold-change) — design documented, not yet implemented
6. **Unit tests** for temporal objectives and motif scanner

### P2 — Medium priority
7. **Document DanioCell checkpoint** in main CLAUDE.md (path, 1047 tracks, timepoint format)
8. **Regenerate task_to_celltype_mapping.json** for DanioCell (current version uses DanioDecima's timepoint strings)
9. **Lambda sweep summary** — formal recommendation for paper
10. **Cross-model correlation analysis** — Spearman r between DanioDecima and DanioCell per celltype

### P3 — Low priority
11. **Expand ZEBRAFISH_TF_DB** for adaxial/muscle tissue (MyoD, MEF2, Tbx)
12. **Integrate motif scanner with Decima predictions** (annotate TFs with model-predicted activity)

---

## Open questions

1. **Does the rank-based objective (Approach 2) solve the 72-82 hpf temporal leaker?** The 36-46 hpf leaker persists through both raw and baseline-normalized temporal penalties. Rank-based would penalize the *relative position* of MHB expression rather than absolute magnitude.

2. **Can the unified 3-term objective achieve true temporal pulses?** The proposed formulation penalizes both worst cell-type off-target and worst temporal off-target simultaneously. Unknown whether the two penalties conflict or synergize.

3. **How do DanioCell-designed sequences compare to Zebrahub-designed sequences in wet lab?** The cross-model validation shows they encode different regulatory grammar. Experimental testing would reveal which model's grammar better predicts in vivo activity.

---

## Memory items saved
- `daniocell_ism_design.md` — project context for future sessions
- `feedback_slurm_libstdcpp.md` — SLURM environment fix
- `feedback_temporal_lambda.md` — lambda tuning guidance
- `MEMORY.md` index updated with DanioCell section
