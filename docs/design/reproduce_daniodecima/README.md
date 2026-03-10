# Reproducing Danio Decima Sequence Design

## Summary

This directory documents how to reproduce Mathias Voges's directed evolution
experiments for designing cell-type-specific promoter sequences in zebrafish
using the Decima/Borzoi model architecture.

### What was done

A greedy directed evolution pipeline optimizes 200bp promoter sequences to
maximize cell-type specificity (`target_mean - background_mean`) across 25
zebrafish cell types at 16hpf. The pipeline was run with 16 fine-tuned models
(4 model types x 4 replicates) for a total of 400 SLURM jobs.

### Key results

- **398/400 jobs completed successfully** (99.5% success rate)
- **392 have full analysis** (ISM + TF motif scanning)
- **2 failures**: Tasks 13 and 310 due to genomepy cache race condition
- Human_Decima models achieve highest specificity, Random is baseline control

## Files

| File | Description |
|------|-------------|
| `notebooks/reproduce_daniodecima/00_design_analysis_overview.py` | Main analysis notebook (jupytext .py format) |
| `notebooks/reproduce_daniodecima/00_design_analysis_overview.ipynb` | Same notebook in .ipynb format |
| `results/reproduce_daniodecima/production_quality_summary.csv` | Quality metrics for all 398 production results |
| `results/reproduce_daniodecima/checkpoint_metadata.csv` | 16 model checkpoint metadata |
| `results/reproduce_daniodecima/01_job_timeline.png` | SLURM job timeline visualization |
| `results/reproduce_daniodecima/02_specificity_heatmap.png` | 25 cell types x 16 models heatmap |
| `results/reproduce_daniodecima/03_model_comparison.png` | Model type boxplot comparison |
| `results/reproduce_daniodecima/04_convergence_analysis.png` | Convergence analysis |
| `results/reproduce_daniodecima/05_per_celltype_specificity.png` | Per-cell-type faceted bar charts |
| `results/reproduce_daniodecima/06_cross_validation.png` | Evolution vs. analysis specificity |

## Model Types

| Model Type | Pretrained Source | Learning Rate | Fine-tune Date |
|------------|------------------|---------------|----------------|
| Human_Decima (x4) | Decima checkpoints (zebrafish) | 3e-05 | 2025-06-18 |
| Human_Borzoi (x4) | WandB human ENCODE | 3e-05 | 2025-06-17 |
| Mouse_Borzoi (x4) | WandB mouse ENCODE | 3e-05 | 2025-06-17 |
| Random (x4) | Random init (seeds 42-45) | 3e-06 | 2025-06-17 |

## Trust Hierarchy

Results ordered from most to least trustworthy:

1. **Tier 1** (use these): `evolved_25ct_20250619/` + `analysis_25ct_20250619/` - 392 results with full pipeline (evolution + ISM + motifs)
2. **Tier 2**: 6 results with evolution only (missing analysis)
3. **Tier 3**: `evolved_promoters_bg_mean_16hpf_20250611/` - HumanBorzoi only, same metric, pre-production
4. **Tier 4**: `evolved_promoters_bg_max_*` - different optimization metric (bg_max)
5. **Tier 5**: `evolved_promoters_20250609/` - earliest exploratory experiments
6. **Tier 6**: 2 failed tasks (re-runnable with `sbatch --array=13,310`)

## How to Reproduce

1. Run the notebook with `gReLu` conda env (CPU only, no GPU needed)
2. To re-run the evolution pipeline, see Section 3 of the notebook for exact SLURM parameters
3. The submit script is at: `decima-applications-main/notebooks/9_design/00_submit_evolve_combined.sh`

## Key Data Paths

- **Production evolved**: `/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/design/evolved_25ct_20250619/`
- **Production analysis**: `/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/design/analysis_25ct_20250619/`
- **Model checkpoints**: `/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/`
- **Training data**: `/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/data/celltypes_chrom_split_v1/`
- **Pipeline scripts**: `/hpc/projects/data.science/yangjoon.kim/step/decima-applications-main/notebooks/9_design/`
