# Seed Sequence Exploration for Directed Evolution

**Branch**: `seed-seq-init`
**Worktree**: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration`
**PR**: https://github.com/royerlab/agenticCRE/pull/18

## Motivation

Our muscle-enhancer diagnosis (on the `feature/mathias-checkpoint-exploration` branch) showed that different starting sequences lead to dramatically different ISM outcomes. For myotome, specificity ranged from 0.04 to 8.27 depending on the random seed. This raised the question: **does starting sequence choice systematically affect directed evolution outcomes, and can endogenous regulatory sequences provide a better starting point?**

The midbrain_hindbrain_boundary (MHB) cell type was chosen as the test case because it achieved only moderate specificity (2.60 with seed=42) — leaving room to explore whether a better starting sequence could reach a deeper optimum.

## Experiment Design

### Cell type
- **Target**: midbrain_hindbrain_boundary @ 16hpf
- **Model**: Human_Decima_0 checkpoint (pretrained_decima-human_rep0)

### Parameters
- 100 rounds, patience=50, min_improvement=0.001
- 200bp promoter element + EBFP cargo
- Genomic locus: chr4:29480218, window=524288, offset=163840

### Conditions (8 total)

| # | Condition | Type | Source |
|---|-----------|------|--------|
| 0 | seed_42 | random | grelu seed=42 (baseline, internal control) |
| 1 | seed_0 | random | grelu seed=0 |
| 2 | seed_1 | random | grelu seed=1 |
| 3 | seed_123 | random | grelu seed=123 |
| 4 | seed_999 | random | grelu seed=999 |
| 5 | mbd3b | endogenous | 200bp upstream TSS, top DE gene |
| 6 | si:ch211-212k18.5 | endogenous | 200bp upstream TSS, 2nd DE gene |
| 7 | sox19a | endogenous | 200bp upstream TSS, 3rd DE gene |

### Endogenous sequence selection
DE analysis (`de_analysis("midbrain hindbrain boundary", timepoint="16hpf", top_n=5)`) identified:
1. mbd3b (log2FC=1.63)
2. si:ch211-212k18.5 (log2FC=1.97)
3. sox19a (log2FC=2.43)
4. cldn5a (log2FC=2.30)
5. gfap (log2FC=2.31)

Top 3 genes were used. 200bp upstream of TSS extracted from GRCz11.

## Scripts

```
scripts/seed_exploration/
├── 01_prepare_endogenous_sequences.py   # DE analysis → promoter extraction → JSON
├── 02_evolve_with_start_sequence.py     # Fork of 00_evolve_combined.py + --start_sequence
├── 03_submit_seed_exploration.sh        # SLURM array job (0-7)
├── 04_analyze_seed_exploration.py       # Trajectory comparison + plots
└── endogenous_sequences.json            # Extracted promoter sequences
```

### Execution
```bash
python scripts/seed_exploration/01_prepare_endogenous_sequences.py  # local, no GPU
sbatch scripts/seed_exploration/03_submit_seed_exploration.sh       # 8 GPU jobs (~1.5 hrs)
python scripts/seed_exploration/04_analyze_seed_exploration.py      # analysis + plots
```

## Results (MHB, 2026-02-26)

### Final specificity

| Rank | Condition | Type | Specificity | Target Mean | Background Mean |
|------|-----------|------|-------------|-------------|-----------------|
| 1 | seed=42 (baseline) | random | **2.597** | 4.940 | 2.343 |
| 2 | seed=0 | random | 2.458 | 4.544 | 2.086 |
| 3 | sox19a | endogenous | 2.151 | 3.724 | 1.573 |
| 4 | seed=1 | random | 2.055 | 3.858 | 1.803 |
| 5 | seed=123 | random | 2.049 | 3.939 | 1.889 |
| 6 | si:ch211-212k18.5 | endogenous | 2.007 | 3.986 | 1.978 |
| 7 | mbd3b | endogenous | 1.737 | 3.627 | 1.890 |
| 8 | seed=999 | random | 1.726 | 3.598 | 1.873 |

### Aggregate statistics

| | Random seeds | Endogenous promoters |
|--|-------------|---------------------|
| Mean | 2.177 | 1.965 |
| Std | 0.313 | 0.172 |
| Range | 1.726 – 2.597 | 1.737 – 2.151 |

### Internal control
Seed=42 baseline matched the reproduce-mhb reference exactly (0.0% difference).

### Key observations

1. **Starting sequence matters**: ~50% impact on final specificity (1.73 vs 2.60).

2. **Endogenous promoters take off faster** in early rounds (1-30) but random seeds ultimately reach higher optima. Endogenous sequences may start in more favorable landscape regions but get trapped in local optima earlier.

3. **Two strategies for specificity**:
   - **Target boosting** (seed=42, seed=0): High target activity (~4.5-4.9) with moderate background (~2.1-2.3)
   - **Background suppression** (sox19a): Moderate target (~3.7) with the lowest background of all conditions (~1.6)

4. **No convergence**: All 8 runs used the full 100 rounds without triggering early stopping, suggesting more rounds could improve results.

5. **Random seeds have higher variance** (std=0.31) than endogenous (std=0.17), meaning random starts explore more of the landscape — sometimes finding better optima, sometimes worse.

6. **mbd3b plateaus early** (~round 50) at ~1.74, suggesting it gets stuck in a local optimum despite being the top DE gene.

### Figures

Generated in `results/seed-exploration-mhb/figures/`:
- `01_specificity_trajectories.png` — All 8 trajectories overlaid (blue=random, red=endogenous)
- `02_final_specificity_bar.png` — Final specificity bar chart grouped by type
- `03_early_trajectory_zoom.png` — Rounds 1-20 takeoff diagnostic
- `04_hamming_distance_matrix.png` — Pairwise Hamming distance between final sequences
- `05_specificity_vs_target_activity.png` — Scatter: specificity vs predicted target activity
- `06_target_vs_offtarget_traces.png` — Target and off-target activity traces for all 8 conditions

## Next directions

1. **Scale to more cell types** — Run the same 8-condition experiment on cell types with different baseline specificities (e.g., adaxial_cell with high specificity ~9.7, notochord, neural_crest) to test if seed sensitivity is universal.

2. **Extend MHB runs** — 200+ rounds to find true ceiling, since no trajectories converged.

3. **Broader random seed sweep** — 20+ seeds to characterize the full distribution of outcomes for MHB.

4. **Alternative endogenous strategies** — Enhancer sequences (not just promoters), conserved non-coding elements, or sequences from known MHB regulatory regions (e.g., pax2a MHB enhancer).

5. **Multi-start ensemble** — Run top 3 seeds and take the best final sequence as a practical strategy for maximizing specificity.
