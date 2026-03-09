# Directed Evolution Sequence Design: Comprehensive Analysis

> Analysis of Mathias Voges's directed evolution experiments for cell-type-specific
> promoter design in zebrafish (June 2025). Generated Feb 25, 2026.

## 1. Pipeline Overview

The pipeline optimizes 200bp promoter sequences for cell-type specificity in zebrafish
at 16hpf using greedy single-mutation directed evolution. Each round tests all 600
possible mutations (200 positions x 3 bases) and picks the one that maximizes
`target_mean - background_mean` specificity.

**Scale**: 16 models x 25 cell types = 400 SLURM jobs

**Two-step pipeline per job**:
1. **Evolution** (`00_evolve_combined.py`): 100 rounds of greedy hill-climbing
2. **Analysis** (`1_read_celltypes.py`): ISM analysis + TF motif scanning on the final sequence

**Resources per job**: 1 GPU (H100/H200), 4 CPUs, 100GB RAM, ~83 min runtime

## 2. Model Checkpoints (16 total)

All models use Borzoi architecture fine-tuned on zebrafish single-cell data.
They differ only in their initialization:

| Model Type | Reps | Pretrained Source | LR | Fine-tune Date | Checkpoint |
|---|---|---|---|---|---|
| Human_Decima | 4 | `decima_checkpoints_lal/rep{0-3}.ckpt` | 3e-05 | 2025-06-18 | `decima_experiments_20250618_111138/` |
| Human_Borzoi | 4 | WandB `grelu/borzoi/human_state_dict_fold{0-3}` | 3e-05 | 2025-06-17 | `decima_experiments_20250617_225114/` |
| Mouse_Borzoi | 4 | WandB `grelu/borzoi/mouse_state_dict_fold{0-3}` | 3e-05 | 2025-06-17 | `decima_experiments_20250617_225114/` |
| Random | 4 | None (random init, seeds 42-45) | 3e-06 | 2025-06-17 | `decima_experiments_20250617_225114/` |

**Key details**:
- Human_Decima uses 5-channel input (4 DNA + 1 gene mask) natively
- Borzoi models get a mask channel added during init (4ch -> 5ch)
- Random models use 10x lower LR (3e-06) to compensate for no pretraining

## 3. SLURM Job Timeline (June 19, 2025)

| Job ID | Time | Tasks | Success | Notes |
|---|---|---|---|---|
| 20638056 | 17:15 | 16 | 0/16 | `torch.load(weights_only=True)` error |
| 20638118 | 17:25 | 16 | 0/16 | Fixed pilot, Human_Decima_0 only |
| 20639200 | 17:48 | 15 | 0/15 | Multi-celltype test |
| 20639394 | 17:51 | 32 | 0/32 | Init failures |
| 20639593 | 17:58 | 32 | 0/32 | Division-by-zero (NUM_CELLTYPES undefined) + SQLite corruption |
| 20639825 | 18:04 | 8 | 0/8 | Cell type init failure |
| 20640099 | 18:09 | 32 | 32/32 | Heart subset, first fully successful batch |
| **20643831** | **22:08** | **400** | **398/400** | **PRODUCTION RUN -- use this** |

**Two failed tasks** (genomepy cache race condition):
- Task 13: `Human_Decima_0 x neural crest`
- Task 310: `Random_0 x lens placode`
- Fix: `sbatch --array=13,310 00_submit_evolve_combined.sh`

## 4. Pre-Production Experiment Timeline

These earlier runs have no SLURM logs in the current `logs/` directory.
Metadata reconstructed from filenames:

| Directory | Date | Files | Models | Metric | Notes |
|---|---|---|---|---|---|
| `evolved_promoters_20250609/` | Jun 9 | 21 | HumanBorzoi reps 0-3 | unknown | 4 cell types, multiple seeds for neural_crest |
| `evolved_promoters_20250610/` | Jun 10 | 100 | HumanBorzoi rep0 | unknown | All 25 cell types |
| `evolved_promoters_bg_max_16hpf_20250610/` | Jun 10 | 23 | HumanBorzoi rep0 | bg_max | Subset |
| `evolved_promoters_bg_max_16hpf_20250610_combined/` | Jun 10 | 100 | HumanBorzoi rep0 | bg_max | All 25 cell types |
| `evolved_promoters_bg_mean20250610/` | Jun 10 | 5 | HumanBorzoi rep0 | bg_mean | Subset |
| `evolved_promoters_bg_mean_16hpf_20250611/` | Jun 11 | 100 | HumanBorzoi reps 0-3 | bg_mean | All 25 cell types |
| `evolved_promoters_bg_max_16hpf_20250611/` | Jun 11 | 77 | HumanBorzoi reps 0-3 | bg_max | Partial |

## 5. Trust Hierarchy

Results ranked from most to least trustworthy:

### Tier 1: Production + Full Analysis (393 results) -- USE THESE
- Source: `evolved_25ct_20250619/` + `analysis_25ct_20250619/`
- 16 models x 25 cell types, minus 2 failures and 5 missing analyses
- Includes: evolved CSVs, trajectory CSVs, ISM heatmaps, TF motif files

### Tier 2: Production, Evolution Only (5 results)
- Evolution completed but analysis files are missing
- Still usable for sequence/specificity data

### Tier 3: Pre-production bg_mean (100 files)
- Source: `evolved_promoters_bg_mean_16hpf_20250611/`
- HumanBorzoi only (4 reps), all 25 cell types
- Same specificity metric as production (`target_mean - background_mean`)

### Tier 4: Pre-production bg_max
- Source: `evolved_promoters_bg_max_*` directories
- Different optimization objective (`target_mean - background_max`)
- Not directly comparable to production

### Tier 5: Earliest experiments (21 files)
- Source: `evolved_promoters_20250609/`
- Exploratory, single model, multiple seeds for neural_crest

### Tier 6: Failed (2 tasks)
- Re-runnable with `sbatch --array=13,310`

## 6. Key Results

### Specificity by Model Type

| Model Type | Count | Mean | Median | Std | Min | Max |
|---|---|---|---|---|---|---|
| Human_Decima | 99 | 5.71 | 4.01 | 5.99 | 0.69 | 35.76 |
| Human_Borzoi | 100 | 5.65 | 4.52 | 4.97 | 0.34 | 31.65 |
| Mouse_Borzoi | 100 | 4.71 | 3.34 | 5.01 | 0.47 | 28.98 |
| Random | 99 | 0.25 | 0.11 | 0.35 | -0.01 | 2.02 |

**Takeaway**: Pretrained models (Human_Decima, Human_Borzoi) outperform Random by
~20x, confirming transfer learning from mammalian regulatory data helps zebrafish
sequence design. Mouse_Borzoi is slightly lower but still strong. Random models
essentially fail to evolve meaningful specificity.

### Top 10 Highest Specificity

| Model | Cell Type | Specificity |
|---|---|---|
| Human_Decima_3 | lateral mesoderm | 35.76 |
| Human_Borzoi_1 | lateral mesoderm | 31.65 |
| Human_Decima_1 | adaxial cell | 30.84 |
| Mouse_Borzoi_3 | lateral mesoderm | 28.98 |
| Human_Decima_3 | adaxial cell | 25.54 |
| Human_Decima_1 | lateral mesoderm | 25.07 |
| Mouse_Borzoi_2 | lateral mesoderm | 23.25 |
| Human_Decima_0 | hematopoietic system | 21.52 |
| Human_Borzoi_2 | hatching gland cell | 19.92 |
| Human_Borzoi_3 | lateral mesoderm | 19.01 |

### "Easy" vs "Hard" Cell Types

**Easy** (high specificity across models): lateral mesoderm, adaxial cell,
hematopoietic system, hatching gland cell, common myeloid progenitor

**Hard** (low specificity): optic vesicle, midbrain hindbrain boundary,
neural crest, neural tube, notochord

### Convergence

- Pretrained models almost always run all 100 rounds (still finding improvements)
- Random models early-stop around 60-90 rounds (plateau quickly)
- Higher final specificity correlates with running the full 100 rounds

### Cross-Validation

Evolution-time specificity and analysis-time specificity (re-evaluated from trajectory
CSVs) fall almost perfectly on the y=x line. The scores are internally consistent.

## 7. Evolution Parameters (Production Run)

| Parameter | Value |
|---|---|
| `--rounds` | 100 |
| `--sequence_length` | 200 bp |
| `--early_stopping_patience` | 50 |
| `--min_improvement` | 0.001 |
| `--seed` | 42 |
| `--timepoint` | 16hpf |
| `--chrom` | 4 |
| `--tss_start` | 29480218 |
| `--window_size` | 524288 |
| `--tss_offset` | 163840 |
| Specificity metric | `target_mean - background_mean` |
| Cargo sequence | EBFP (~730bp) |
| Starting sequence | Random 200bp (seed=42) |

## 8. File Outputs per Job

**Evolution output** (`evolved_promoter_*_single.csv`):
- Columns: Round, Position, Base, Specificity, Target_Mean, Background_Mean, Current_Element, Time_Elapsed, Convergence_Status
- 101 rows (header + 100 rounds)

**Analysis outputs** (per evolved CSV):
- `*_trajectory.csv` -- Re-evaluated specificity for all rounds
- `*_final_ism_raw.npy` -- Raw ISM scores (200 positions x 3 mutations)
- `*_final_motifs.csv` -- TF motif hits with ISM weights (~500 hits, 746 reference motifs)
- `*_evolution_plots.png` -- Trajectory visualization
- `*_final_ism_heatmap.png` -- ISM heatmap
- `*_final_ism_line_plot.png` -- ISM line plot
- `*_final_motifs_plot.png` -- Motif visualization
- `*_final_motifs_ism_analysis.png` -- Motif ISM overlay

## 9. Key Data Paths

| Resource | Path |
|---|---|
| Evolution script | `.../notebooks/9_design/00_evolve_combined.py` |
| Submit script | `.../notebooks/9_design/00_submit_evolve_combined.sh` |
| Analysis script | `.../notebooks/9_design/1_read_celltypes.py` |
| Summarize script | `.../notebooks/9_design/02_summarize_results_designs.py` |
| Training data | `/hpc/scratch/.../data/celltypes_chrom_split_v1/zebrahub_aggregated.h5ad` |
| Human-Decima ckpts | `/hpc/scratch/.../experiments/decima_experiments_20250618_111138/` |
| Borzoi+Random ckpts | `/hpc/scratch/.../experiments/decima_experiments_20250617_225114/` |
| Decima pretrain weights | `/hpc/scratch/.../decima_checkpoints_lal/rep{0-3}.ckpt` |
| Production evolved | `/hpc/scratch/.../design/evolved_25ct_20250619/` |
| Production analysis | `/hpc/scratch/.../design/analysis_25ct_20250619/` |
| SLURM logs | `/hpc/scratch/.../design/logs/` |
| Analysis notebook | `.../agenticCRE/notebooks/reproduce_daniodecima/00_design_analysis_overview.py` |

## 10. Downstream Analysis Scripts

| Script | Purpose | Recommended For |
|---|---|---|
| `02_summarize_results_designs.py` | Motif occurrence tables, multi-model | Current pipeline flat output |
| `02_summarize_results_designs_test.py` | Same but nested directory support | `analysis_25ct_20250619/` |
| `02_summarize_results_spec.py` | Single-model with trajectory integration | Legacy data |
| `designs_clustering_analysis.ipynb` | Clustering of evolved sequences | Sequence diversity analysis |
| `designs_volcano_plot.ipynb` | Volcano plots of specificity | Publication figures |
