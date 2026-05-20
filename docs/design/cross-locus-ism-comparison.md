# Cross-Locus ISM Comparison: pIGLET Safe Harbor Sites vs. chr4

## Context

All ISM optimization experiments to date used a single genomic locus (chr4:29480218, "MHB_default"). Since Decima uses a 524kb genomic window for prediction, the flanking sequence at the insertion site affects results. Two additional safe harbor loci from the pIGLET paper (doi:10.1126/sciadv.adn6603) are registered in the construct registry but never tested:

- **pIGLET14a**: chr14:32826253
- **pIGLET24b**: chr24:26386749

**Goal**: Paper figure/table showing whether ISM optimization (specificity scores, expression profiles, seed rankings) is consistent across 3 loci for 2 cell types. This validates that sequences designed at chr4 will perform similarly at safe harbor insertion sites intended for wet-lab use.

---

## Experiment Design: 32 New Jobs + 16 Existing

**Total conditions: 48** = 8 seeds x 3 loci x 2 cell types

- **32 new jobs**: 8 seeds x 2 pIGLET loci x 2 cell types (submitted via `launch_full_experiment.sh`)
- **16 existing**: 8 seeds x 1 chr4 locus x 2 cell types (reused from seed-exploration log-gap runs)

### 3 Loci (insertion sites)

| Locus | Genomic location | Description | Data source |
|-------|-----------------|-------------|-------------|
| MHB_default | chr4:29480218 | Default locus used in all prior experiments | **Existing** — `agenticCRE-seed-exploration/results/seed-exploration-log-gap-*/` |
| pIGLET14a | chr14:32826253 | Safe harbor site from pIGLET paper | **New** — this experiment |
| pIGLET24b | chr24:26386749 | Safe harbor site from pIGLET paper | **New** — this experiment |

### 2 Cell types x 8 seeds each

**MHB (midbrain hindbrain boundary)** — 5 random + 3 endogenous:

| Type | Seeds | Notes |
|------|-------|-------|
| Random | seed=42, 0, 1, 123, 999 | Matched to existing chr4 log-gap data |
| Endogenous | mbd3b, si:ch211-212k18.5, sox19a | Promoter sequences from DE genes |

**Adaxial (muscle)** — 5 random + 3 endogenous:

| Type | Seeds | Notes |
|------|-------|-------|
| Random | seed=42, 0, 1, 123, 999 | Matched to existing chr4 log-gap data |
| Endogenous | acta1a, apobec2a, txlnba | Promoter sequences from DE genes |

### What each job does

Each of the 48 conditions runs `decima_optimize()` with `log_gap` objective (epsilon=0.1) for 100 ISM rounds at 16hpf. The key variable is the **insertion site** — since Decima uses a 524kb genomic window, the flanking DNA at each locus differs, so the same seed/sequence could optimize differently at chr4 vs chr14 vs chr24.

### Why this matters

All designs so far used chr4 only, but wet-lab constructs will be inserted at the pIGLET safe harbor sites. This experiment tests whether:

1. **Scores are consistent** across loci (designed sequences work at the actual insertion site)
2. **Seed rankings are stable** (the best seed at chr4 is also best at pIGLET)
3. **Expression profiles correlate** (304-celltype vectors are similar across loci)

### Submission structure

The launcher submits **4 SLURM array jobs** (2 celltypes x 2 new loci), each array with 8 tasks:

```
MHB     @ MHB_default  → EXISTING (seed-exploration-log-gap-midbrain_hindbrain_boundary/)
adaxial @ MHB_default  → EXISTING (seed-exploration-log-gap-adaxial_cell/)
MHB     @ pIGLET14a    → array[0-7]   (8 new jobs)
adaxial @ pIGLET14a    → array[0-7]   (8 new jobs)
MHB     @ pIGLET24b    → array[0-7]   (8 new jobs)
adaxial @ pIGLET24b    → array[0-7]   (8 new jobs)
```

~1.3h per job, ~45 GPU-hours for the 32 new jobs. With cluster capacity they can all run in parallel.

### Experiment parameters

| Parameter | Value |
|-----------|-------|
| Cell types | MHB, adaxial |
| Loci | MHB_default (chr4), pIGLET14a (chr14), pIGLET24b (chr24) |
| Objective | `log_gap` (epsilon=0.1) |
| ISM steps | 100 |
| Timepoint | 16hpf |
| Early stopping | patience=50, min_improvement=0.001 |
| SLURM resources | 4h, 1 GPU (H100/H200), 100G RAM, 4 CPUs |
| **New jobs** | **32** |

---

## Data Sources

### Existing chr4 data (reused, not re-run)

```
/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/
├── seed-exploration-log-gap-midbrain_hindbrain_boundary/
│   ├── random_seed42/   → summary.json, trajectory.csv, optimized_sequence.txt
│   ├── random_seed0/
│   ├── random_seed1/
│   ├── random_seed123/
│   ├── random_seed999/
│   ├── endogenous_mbd3b/
│   ├── endogenous_si:ch211-212k18.5/
│   └── endogenous_sox19a/
└── seed-exploration-log-gap-adaxial_cell/
    ├── random_seed42/
    ├── random_seed0/
    ├── random_seed1/
    ├── random_seed123/
    ├── random_seed999/
    ├── endogenous_acta1a/
    ├── endogenous_apobec2a/
    └── endogenous_txlnba/
```

Format: `summary.json` (best_score, target_mean, background_mean, best_sequence, etc.) + `trajectory.csv` (per-round data).

### New pIGLET data (this experiment)

```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus/
├── midbrain_hindbrain_boundary/
│   ├── pIGLET14a/
│   │   ├── random_seed42/
│   │   │   ├── metadata.json                                          ← final scores, sequences, timing
│   │   │   └── random_seed42_pIGLET14a_16hpf_optimization.csv         ← per-round trajectory
│   │   ├── random_seed0/
│   │   ├── random_seed1/
│   │   ├── random_seed123/
│   │   ├── random_seed999/
│   │   ├── endogenous_mbd3b/
│   │   ├── endogenous_si:ch211-212k18.5/
│   │   └── endogenous_sox19a/
│   └── pIGLET24b/
│       └── (same 8 subdirectories)
├── adaxial_cell/
│   ├── pIGLET14a/
│   │   ├── random_seed42/
│   │   ├── random_seed0/
│   │   ├── random_seed1/
│   │   ├── random_seed123/
│   │   ├── random_seed999/
│   │   ├── endogenous_acta1a/
│   │   ├── endogenous_apobec2a/
│   │   └── endogenous_txlnba/
│   └── pIGLET24b/
│       └── (same 8 subdirectories)
├── figures/                                ← generated by analyze_cross_locus.py
│   ├── log_gap_bars.png                    ← bar chart: final log_gap per seed, grouped by locus
│   ├── rank_stability.png                  ← scatter: seed rank @ chr4 vs pIGLET + Spearman rho
│   ├── convergence_mhb.png                 ← log_gap vs round, overlaid per seed across 3 loci
│   ├── convergence_adaxial.png
│   ├── target_background.png               ← scatter: target_mean vs background_mean by locus
│   └── expression_correlation_heatmap.png  ← 3x3 Pearson r of 304-celltype vectors
├── predictions/                            ← generated by predict_final_sequences.py
│   └── *.npz                               ← 304-celltype prediction vectors per sequence per locus
├── cross_locus_summary.csv                 ← all 48 conditions in one table
└── expression_correlations.csv             ← pairwise Pearson r between loci
```

### Per-condition outputs (new pIGLET runs)

| File | Contents |
|------|----------|
| `metadata.json` | condition_name, insertion_site, seed, best_sequence, start_sequence, log_gap, target_mean, background_mean, rounds_completed, elapsed_seconds, SLURM job ID, timestamp |
| `*_optimization.csv` | Per-round trajectory: round, specificity, target_mean, background_mean, sequence |

---

## Scripts

All scripts live in the worktree at `agenticCRE-ism-construct/_archive/scripts-2026-05/cross_locus/`:

| Script | Purpose | Usage |
|--------|---------|-------|
| `run_cross_locus_ism.py` | Single-seed runner calling `decima_optimize()` with `--insertion_site` | Called by SLURM array tasks |
| `submit_cross_locus.sh` | SLURM array submission (1 celltype x 1 locus x N seeds) | `sbatch submit_cross_locus.sh <celltype> <locus> <seeds> [endo_json] [rounds]` |
| `launch_full_experiment.sh` | Convenience launcher for all 32 new jobs | `bash launch_full_experiment.sh [--dry-run]` |
| `analyze_cross_locus.py` | Loads chr4 + pIGLET data, generates figures + summary CSV | `python analyze_cross_locus.py --results_dir <path>` |
| `predict_final_sequences.py` | Post-hoc 304-celltype predictions at all 3 loci | Run as SLURM GPU job after optimization completes |

---

## Paper Deliverables

### Main Figure: Cross-Locus ISM Consistency (2x3 panel)

| | MHB | Adaxial |
|---|---|---|
| **(A)** Final log_gap per seed, grouped by locus | bar chart | bar chart |
| **(B)** Seed rank at chr4 vs pIGLET | scatter + rho | scatter + rho |
| **(C)** Expression profile correlation (304 celltypes) | 3x3 heatmap | 3x3 heatmap |

### Supplementary Table
All 48 conditions: `cross_locus_summary.csv`

### Supplementary Figure
Convergence trajectories (log_gap vs round)

---

## Results (2026-03-24)

### Experiment completed

- **Log-gap**: 32/32 pIGLET jobs completed (SLURM 28927846–49), ~1.5h each
- **Simple-gap**: 32/32 pIGLET jobs completed (SLURM 28928485–88 + 3 retries 28929935–37), ~1.8h each
- 3 simple-gap tasks failed on first attempt due to genomepy race condition (multiple tasks on same node deleting `~/.cache/genomepy`); fixed by removing the `rm -rf` and relying on per-task `GENOMEPY_CACHE_DIR`

### Score consistency across loci

**Log-gap objective (primary)**:

| | chr4 (MHB_default) | chr14 (pIGLET14a) | chr24 (pIGLET24b) |
|---|---|---|---|
| **MHB** | 1.140 +/- 0.041 | 1.148 +/- 0.204 | 0.978 +/- 0.242 |
| **Adaxial** | 2.907 +/- 0.083 | 3.163 +/- 0.037 | 3.145 +/- 0.048 |

**Simple-gap objective**:

| | chr4 (MHB_default) | chr14 (pIGLET14a) | chr24 (pIGLET24b) |
|---|---|---|---|
| **MHB** | 0.710 +/- 0.066 | 0.741 +/- 0.045 | 0.780 +/- 0.149 |
| **Adaxial** | 2.026 +/- 0.219 | 2.272 +/- 0.074 | 2.214 +/- 0.150 |

**Interpretation**: Mean scores are remarkably consistent across loci — within ~0.2 for both objectives and both cell types. The locus does not dramatically change achievable specificity. Task difficulty ordering (adaxial >> MHB) is locus-independent.

### Seed rank stability (Spearman rho)

**Log-gap**: All correlations near zero and non-significant (p > 0.05):

| Pair | MHB | Adaxial |
|------|-----|---------|
| chr4 vs chr14 | rho=0.476, p=0.23 | rho=-0.333, p=0.42 |
| chr4 vs chr24 | rho=-0.286, p=0.49 | rho=0.048, p=0.91 |
| chr14 vs chr24 | rho=0.095, p=0.82 | rho=-0.190, p=0.65 |

**Interpretation**: A seed that scores well at chr4 may not be best at pIGLET. Seed selection should be done per-locus if targeting a specific insertion site.

### Sequence divergence across loci (key finding)

ISM from the **same starting sequence** (same seed) at different loci produces **radically different final sequences**:

| Metric | MHB | Adaxial |
|--------|-----|---------|
| Mutations per run (of 200bp) | 61.7 +/- 11.0 (~31%) | 60.1 +/- 8.3 (~30%) |
| **Cross-locus Hamming distance** | **92.2 +/- 10.1 (~46%)** | **89.8 +/- 8.1 (~45%)** |
| **Cross-locus sequence identity** | **53.9%** | **55.1%** |
| Mutation position overlap (3-way Jaccard) | 0.07 (range 0.03–0.12) | 0.06 (range 0.03–0.12) |
| Pairwise mutation position Jaccard | 0.223 +/- 0.037 | 0.218 +/- 0.048 |

Per-seed breakdown (log-gap, MHB):

| Seed | Muts (chr4/14/24) | Hamming (4↔14 / 4↔24 / 14↔24) | Seq identity | J3 |
|------|---|---|---|---|
| seed=42 | 55/66/52 | 82/82/89 | 59%/59%/55% | 0.08 |
| seed=0 | 77/58/53 | 102/91/88 | 49%/54%/56% | 0.06 |
| seed=1 | 79/52/74 | 109/113/101 | 45%/44%/50% | 0.05 |
| seed=123 | 69/50/78 | 92/104/92 | 54%/48%/54% | 0.10 |
| seed=999 | 81/71/54 | 109/104/89 | 45%/48%/55% | 0.09 |
| endo:mbd3b | 67/44/73 | 86/95/91 | 57%/52%/54% | 0.07 |
| endo:si:ch211-212k18.5 | 64/52/56 | 86/89/82 | 57%/55%/59% | 0.07 |
| endo:sox19a | 55/51/49 | 76/80/81 | 62%/60%/60% | 0.07 |

**Key observations**:

1. **~54% identity is near random** (4-letter alphabet → 50% by chance). ISM at different loci finds completely different local optima.

2. **Cross-locus Hamming (~90 mutations) exceeds start-to-final Hamming (~60 mutations).** The sequences diverge from each other more than they diverge from their shared starting point. The genomic context pulls ISM in different directions at each step.

3. **Only ~5-12% of mutated positions are shared across all 3 loci** (3-way Jaccard). ISM does not converge on a universal enhancer grammar — it adapts to locus-specific flanking context.

4. **Despite radical sequence divergence, scores are comparable.** The Decima fitness landscape has many distinct solutions — there is no single optimal enhancer, but rather a broad basin of different sequences achieving similar specificity.

### Wet-lab implications

- **Optimize at the intended insertion site.** Do not assume a sequence optimized at chr4 will perform the same at a pIGLET site — the sequence ISM finds will be completely different (~54% identity), even though scores are comparable.
- **Seed rankings are locus-specific.** Run seed exploration per-locus, not just at chr4.
- **Score comparisons across loci are valid.** Despite sequence divergence, the mean achievable specificity is consistent, so cross-locus benchmarking of objectives/methods is still meaningful.

---

## Result File Paths

### Log-gap results

| Data | Path |
|------|------|
| **pIGLET results** | `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus/` |
| **chr4 results (existing)** | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-midbrain_hindbrain_boundary/` |
| | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-adaxial_cell/` |
| **Figures** | `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus/figures/` |
| **Summary CSV** | `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus/cross_locus_summary.csv` |

### Simple-gap results

| Data | Path |
|------|------|
| **pIGLET results** | `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus-simple/` |
| **chr4 results (existing)** | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-mhb/` |
| | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-adaxial_cell/` |
| **Figures** | `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus-simple/figures/` |
| **Summary CSV** | `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus-simple/cross_locus_summary.csv` |

### SLURM job IDs

| Batch | Objective | Job IDs | Status |
|-------|-----------|---------|--------|
| Log-gap pIGLET | `log_gap` | 28927846, 28927847, 28927848, 28927849 | 32/32 COMPLETED |
| Simple-gap pIGLET | `simple` | 28928485, 28928486, 28928487, 28928488 | 29/32 COMPLETED, 3 FAILED |
| Simple-gap retries | `simple` | 28929935, 28929936, 28929937 | 3/3 COMPLETED |
| Smoke test | `log_gap` | 28916093 | COMPLETED (10 rounds only) |

---

## Smoke Test

Completed: SLURM job 28916093 (2026-03-24)

- MHB @ pIGLET14a, seed=42, 10 rounds
- log_gap = 0.273 after 10 rounds (8 min runtime)
- Model loaded at chr14:32662413-33186701 (correct pIGLET14a locus)
- Both metadata.json and optimization CSV saved correctly
- Memory: 1.05 GB / 100G requested; CPU efficiency: 30%

---

## Key Risks

1. **Genomepy cache corruption** — Mitigated: per-task cache dirs (existing pattern)
2. **Loci give wildly different results** — Still publishable ("locus context matters") and informs which site to use for wet-lab
3. **Chr4 data format mismatch** — Existing data uses `summary.json` + `trajectory.csv`; new data uses `metadata.json` + `*_optimization.csv`. Analysis scripts handle both formats.
