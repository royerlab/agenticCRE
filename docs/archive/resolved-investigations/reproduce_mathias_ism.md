# Reproduce Mathias' Directed Evolution (adaxial_cell)

## Context

Mathias Voges ran directed evolution (greedy ISM) on 25 zebrafish cell types using **16 DanioDecima model variants** (4 Human Decima + 4 Human Borzoi + 4 Mouse Borzoi + 4 Random). The primary results are in the `analysis_25ct_20250619` run. Our previous attempts (on the `obj-functions` branch, using V1 tissue-level checkpoint for CNS) peaked at ~0.17 specificity.

**Goal**: Reproduce Mathias' adaxial_cell result using the `Human_Decima_0` checkpoint (our default) as a validated baseline, then improve the optimization.

**Branch**: `daniodecima-reproduce`

---

## Detective Work: Two Distinct Mathias Runs

Mathias ran two separate experiments with different scripts, checkpoints, and parameters:

### Run 1: June 11, 2025 (`evolved_promoters_bg_mean_16hpf_20250611`)
- **Script**: `0_evolve_celltypes.py`
- **Checkpoints**: 4× HumanBorzoi from `ray_results/logs/decima_tune_19136584/` (early hyperparameter search)
- **Parameters**: rounds=100, patience=15
- **Adaxial result**: specificity **6.24**, converged at round 80
- **Output suffix**: `_simple.csv`

### Run 2: June 19, 2025 (`analysis_25ct_20250619`) ← PRIMARY RESULTS
- **Script**: `00_evolve_combined.py` + `1_read_celltypes.py` (analysis pipeline)
- **Checkpoints**: 16 models from `experiments/` directory (newer, better-trained)
- **Parameters**: rounds=100, **patience=50**
- **Adaxial results** (by model):

| Model | Checkpoint | Epoch | Adaxial Specificity |
|-------|-----------|-------|-------------------|
| **Human_Decima_0** | `pretrained_decima-human_rep0` (our default) | 5 | **9.70** |
| Human_Decima_1 | `pretrained_decima-human_rep1` | - | 30.84 |
| Human_Decima_2 | `pretrained_decima-human_rep2` | - | 10.09 |
| Human_Decima_3 | `pretrained_decima-human_rep3` | - | 25.55 |
| Human_Borzoi_0 | `pretrained_wandb-human_rep0` | 4 | 14.17 |
| Human_Borzoi_1 | `pretrained_wandb-human_rep1` | - | 12.75 |
| Human_Borzoi_2 | `pretrained_wandb-human_rep2` | - | 17.33 |
| Human_Borzoi_3 | `pretrained_wandb-human_rep3` | - | 13.10 |
| Mouse_Borzoi_0 | `pretrained_wandb-mouse_rep0` | - | 6.99 |
| Mouse_Borzoi_1 | `pretrained_wandb-mouse_rep1` | - | 3.65 |
| Mouse_Borzoi_2 | `pretrained_wandb-mouse_rep2` | - | 16.38 |
| Mouse_Borzoi_3 | `pretrained_wandb-mouse_rep3` | - | 18.17 |
| Random_0-3 | `random_lr3e-06_seed{42-45}` | - | 0.03–0.11 |

- **Output suffix**: `_single.csv`
- **Additional analysis**: ISM heatmaps, motif scanning, comprehensive summary

---

## Checkpoint Map

Three different "human" model families exist — be careful not to confuse them:

| Label | Experiment Directory | Epoch | Step |
|-------|---------------------|-------|------|
| `Human_Decima_0` (our default) | `decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0` | 5 | 5514 |
| `Human_Borzoi_0` (June 19 run) | `decima_experiments_20250617_225114/pretrained_wandb-human_rep0_lr3e-05_seed42/version_0` | 4 | 4595 |
| `HumanBorzoi_rep0` (June 11 run) | `ray_results/logs/decima_tune_19136584/0/task_0/lr_3e-05_bs_4_w_0.0001/version_0` | 3 | 3676 |

The June 11 `HumanBorzoi` checkpoints (from `ray_results/`) are from an earlier hyperparameter search. The June 19 checkpoints (from `experiments/`) are newer and generally perform better.

**For our reproduction: use `Human_Decima_0` = our default checkpoint** (the `pretrained_decima-human_rep0` at `experiments/decima_experiments_20250618_111138/`).

---

## Objective Function

Both scripts use the same objective, confirmed in source code:

```python
# 00_evolve_combined.py, lines 239-241 (directed_evolution_single)
target_mean = predictions[target_indices].mean()
background_mean = predictions[background_indices].mean()
specificity = target_mean - background_mean
```

**Where the indices come from** (`filter_celltypes()`, lines 162-176):
```python
# Target: all tasks matching celltype AND timepoint
target_mask = (task_df['zebrafish_anatomy_ontology_class_fine'] == target_celltype) & \
              (task_df['timepoint'] == timepoint)

# Background: all OTHER celltypes at the SAME timepoint
background_mask = (task_df['zebrafish_anatomy_ontology_class_fine'] != target_celltype) & \
                 (task_df['timepoint'] == timepoint)
```

Key details:
- Column used: `zebrafish_anatomy_ontology_class_fine` (not `cell_type`)
- Background is **same timepoint, different celltype** (not all timepoints)
- The `target_indices` and `background_indices` are task_df index values (integer positions in the predictions array)
- A commented-out alternative used `background_max` instead of `background_mean` (line 255-256 of `0_evolve_celltypes.py`) but was NOT active

---

## Parameters for Reproduction (matching `analysis_25ct_20250619`)

| Parameter | Value | Source |
|-----------|-------|--------|
| Checkpoint | `pretrained_decima-human_rep0` (our default) | `00_submit_evolve_combined.sh` line 46 |
| Starting sequence | `grelu.sequence.utils.generate_random_sequences(200, seed=42)` | `00_evolve_combined.py` line 356 |
| Cargo | EBFP (720bp), appended during placement and masking | `00_evolve_combined.py` line 363 |
| Rounds | 100 | `00_submit_evolve_combined.sh` line 148 |
| Early stopping patience | **50** | `00_submit_evolve_combined.sh` line 148 |
| min_improvement | 0.001 | `00_submit_evolve_combined.sh` line 149 |
| Element length | 200bp | `00_evolve_combined.py` line 34 |
| Target celltype | `"adaxial cell"` | SLURM array |
| Timepoint | `"16hpf"` | `00_submit_evolve_combined.sh` line 144 |
| Chrom/TSS/Window/Offset | `"4"` / 29480218 / 524288 / 163840 | `00_evolve_combined.py` lines 43-46 |

**Note**: patience=50 means early stopping effectively didn't trigger (the run went all 100 rounds, oscillating between two solutions in the final rounds).

---

## Implementation

### File Structure

```
_archive/scripts-2026-05/reproduce/
├── reproduce_adaxial_cell.py     # Main reproduction script
├── submit_reproduce.sh           # SLURM submission
└── compare_with_mathias.py       # Comparison analysis

results/reproduce-adaxial-cell/
├── optimization_adaxial_cell_16hpf_rep0.csv  # Our results
├── comparison_plot.png                        # Trajectory plot
└── comparison_report.txt                      # Text summary
```

### Reference Data

**Mathias' results to compare against:**
```
# Evolution CSV (per-round with position/base info):
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/design/
  evolved_25ct_20250619/evolved_25ct_20250619_220840/
  evolved_promoter_Human_Decima_0_seed42_adaxial_cell_16hpf_single.csv

# Trajectory CSV (simplified format):
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/design/
  analysis_25ct_20250619/analysis_25ct_20250619_220840/
  evolved_promoter_Human_Decima_0_seed42_adaxial_cell_16hpf_single_trajectory.csv
```

### Step 1: SLURM Script (`submit_reproduce.sh`) — calls Mathias' script directly

Calls `00_evolve_combined.py` (verified identical to Mathias' original) with the exact same
parameters from `00_submit_evolve_combined.sh`:
- Script: `/hpc/projects/data.science/yangjoon.kim/step/decima-applications-main/notebooks/9_design/00_evolve_combined.py`
- GPU partition, 1 GPU, 100GB RAM, 4 CPUs, 4hr walltime
- Same genomepy cache isolation, same PyTorch opts
- Parameters: `--rounds 100 --early_stopping_patience 50 --min_improvement 0.001 --seed 42`
- Output: `results/reproduce-adaxial-cell/evolved_promoter_Human_Decima_0_seed42_adaxial_cell_16hpf_single.csv`

### Step 2: Verification Script (`reproduce_adaxial_cell.py`)

Optional pre-flight check (no GPU needed):
- Generates starting sequence with `grelu` seed=42
- Verifies it matches Mathias' Round 1 CSV (pre-mutation)
- Run with `--verify-only` before submitting the SLURM job

### Step 3: Comparison Script (`compare_with_mathias.py`)

Compares our results with Mathias' evolution CSV. Analysis includes:
1. Starting sequence verification (should differ by exactly 1 mutation at Round 1)
2. Round-by-round specificity trajectory comparison
3. Milestone comparison at rounds 1, 5, 10, 20, 40, 60, 80, 100
4. Final specificity and Hamming distance
5. Comparison plot (PNG) and text report

---

## How to Run

```bash
# Quick verification (no GPU needed):
python _archive/scripts-2026-05/reproduce/reproduce_adaxial_cell.py --verify-only

# Submit full job:
mkdir -p logs results/reproduce-adaxial-cell
sbatch _archive/scripts-2026-05/reproduce/submit_reproduce.sh

# After completion, compare:
python _archive/scripts-2026-05/reproduce/compare_with_mathias.py
```

---

## Expected Results

Target: reproduce `Human_Decima_0` adaxial_cell from `analysis_25ct_20250619`.

- **Final specificity**: ~9.70 (oscillating 9.67–9.70 in final rounds)
- **Target mean**: ~10.85
- **Background mean**: ~1.15
- **Rounds**: 100 (does not converge with patience=50)
- **Time**: ~4800s (~80 min)
- Starting sequence identical to Mathias' (both use `grelu` seed=42)

### Success Criteria

| Level | Threshold | Meaning |
|-------|-----------|---------|
| Excellent | <1% difference | Near-exact reproduction |
| Good | <5% difference | Successful reproduction |
| Partial | <10% difference | Close, investigate divergence |
| Failed | >10% difference | Significant divergence |

### If Results Diverge

1. Check starting sequence (should be identical)
2. Check cell type name exact match (`"adaxial cell"`)
3. Check checkpoint: must be `epoch=5-step=5514.ckpt` from `pretrained_decima-human_rep0`
4. Compare Round 1 predictions — if these differ, the model loading is wrong
5. Check mask computation: mask should cover element (200bp) + EBFP (720bp)

---

## Root Cause of Previous Low Specificity (~0.17)

1. **Wrong checkpoint**: V1 tissue-level checkpoint vs V2 cell-type-level (different training)
2. **Too few iterations**: 10-24 rounds vs 100 needed
3. **Different cell type**: CNS (tissue-level) vs adaxial cell (fine-grained cell type)
4. **No EBFP cargo**: Predictions without cargo may behave differently
5. **Different starting sequence**: `random.choices()` vs `grelu.sequence.utils` with seed=42
6. **Lower patience**: 10 vs 50 (may cause premature stopping)

---

## Reference Scripts

| Script | Purpose | Used By |
|--------|---------|---------|
| `00_evolve_combined.py` | Greedy ISM evolution (single seq per model) | `analysis_25ct_20250619` (primary) |
| `00_submit_evolve_combined.sh` | SLURM launcher for 16 models × 25 celltypes | `analysis_25ct_20250619` |
| `0_evolve_celltypes.py` | Older evolution script | `evolved_promoters_bg_mean_16hpf_20250611` |
| `0_evolve.sh` | Older SLURM launcher (4 HumanBorzoi models) | `evolved_promoters_bg_mean_16hpf_20250611` |
| `1_read_celltypes.py` | Post-evolution analysis (ISM, motifs) | `analysis_25ct_20250619` |

All scripts at: `/hpc/projects/data.science/yangjoon.kim/step/decima-applications-main/notebooks/9_design/`
(Mathias' originals at: `/hpc/mydata/mathias.voges/Projects/research/seq2fun/step/decima-applications-main/notebooks/9_design/`)
