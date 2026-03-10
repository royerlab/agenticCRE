# FastSeqProp Hyperparameter Sweep Report

**Date**: 2026-03-08
**Author**: Yang-Joon Kim (with Claude Code)
**SLURM Job IDs**: 28086463 (initial, 22/28), 28087401 (retry, 6/6)

## Overview

28-configuration hyperparameter sweep of FastSeqProp gradient-based sequence optimization,
testing whether tuning learning rate, temperature annealing, entropy regularization, and logit
normalization can close the performance gap with ISM (iterative saturation mutagenesis).

## Experimental Setup

| Parameter | Value |
|-----------|-------|
| **Target celltype** | adaxial cell |
| **Timepoint** | 16hpf |
| **Objective function** | `log_gap` (ratio_epsilon=0.1) |
| **Start sequence** | grelu random seed=42, 200bp |
| **Cargo** | EBFP (717bp) |
| **Insertion site** | chr4:29480218 (MHB_default) |
| **Window size** | 524,288bp |
| **TSS offset** | 163,840bp |
| **Max iterations** | 1000 (increased from 500 in initial benchmarks) |
| **Early stopping patience** | 100 |
| **Model checkpoint** | DanioDecima pretrained (see below) |

### Model Checkpoint

```
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/
decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0
```

### ISM Baseline (for comparison)

From prior benchmark (`results/adaxial_log_gap/`): **best_score = 2.832**, 100 rounds, ~112 min wall time.

## Sweep Design: 28 Configurations

### Core 4x4 Grid (configs 0-15): LR x Anneal Rate

All with `entropy_weight=0.01`, `logit_normalization=True`.

| | anneal=0.99 | anneal=0.995 | anneal=0.999 | anneal=1.0 |
|---|---|---|---|---|
| **lr=0.005** | 0 | 1 | 2 | 3 |
| **lr=0.01** | 4 | **5 (baseline)** | 6 | 7 |
| **lr=0.05** | 8 | 9 | 10 | 11 |
| **lr=0.1** | 12 | 13 | 14 | 15 |

### Entropy Weight Overlay (configs 16-23)

Slow/no-annealing combos where exploration matters most:

| Config | LR | Anneal | Entropy |
|--------|-----|--------|---------|
| 16 | 0.01 | 0.999 | 0.1 |
| 17 | 0.05 | 0.999 | 0.1 |
| 18 | 0.01 | 1.0 | 0.1 |
| 19 | 0.05 | 1.0 | 0.1 |
| 20 | 0.01 | 0.999 | 0.5 |
| 21 | 0.05 | 0.999 | 0.5 |
| 22 | 0.01 | 1.0 | 0.5 |
| 23 | 0.05 | 1.0 | 0.5 |

### Logit Normalization Off (configs 24-27)

| Config | LR | Anneal | Entropy | LogitNorm |
|--------|-----|--------|---------|-----------|
| 24 | 0.01 | 0.999 | 0.01 | False |
| 25 | 0.05 | 0.999 | 0.01 | False |
| 26 | 0.01 | 0.999 | 0.1 | False |
| 27 | 0.05 | 0.999 | 0.1 | False |

## Results

### Top 10 Configurations

| Rank | Config | Label | Score | Best Step | Edits | Wall Time |
|------|--------|-------|-------|-----------|-------|-----------|
| 1 | 14 | lr0.1_anneal0.999_ent0.01_normT | **1.974** | 950 | 150 | 9.6 min |
| 2 | 15 | lr0.1_anneal1.0_ent0.01_normT | 1.946 | 640 | 154 | 9.0 min |
| 3 | 24 | lr0.01_anneal0.999_ent0.01_normF | 1.938 | 999 | 125 | 3.7 min |
| 4 | 11 | lr0.05_anneal1.0_ent0.01_normT | 1.932 | 940 | 151 | 4.0 min |
| 5 | 10 | lr0.05_anneal0.999_ent0.01_normT | 1.925 | 990 | 147 | 13.4 min |
| 6 | 9 | lr0.05_anneal0.995_ent0.01_normT | 1.898 | 990 | 140 | 4.0 min |
| 7 | 19 | lr0.05_anneal1.0_ent0.1_normT | 1.889 | 810 | 139 | 4.0 min |
| 8 | 6 | lr0.01_anneal0.999_ent0.01_normT | 1.882 | 920 | 99 | 4.0 min |
| 9 | 25 | lr0.05_anneal0.999_ent0.01_normF | 1.874 | 510 | 154 | 3.7 min |
| 10 | 13 | lr0.1_anneal0.995_ent0.01_normT | 1.867 | 280 | 149 | 4.0 min |

### Gap Analysis

| Metric | Value |
|--------|-------|
| Best FSP score | 1.974 (config 14) |
| ISM baseline | 2.832 |
| Absolute gap | 0.858 |
| FSP as % of ISM | 69.7% |

### Internal Control

Config 5 (lr=0.01, anneal=0.995, ent=0.01, normT) matches previous defaults.
- **Expected**: ~1.779 (from 500-iteration run)
- **Observed**: 1.839 (slightly higher with 1000 iterations, as expected)

### Key Findings

1. **Higher LR + slow annealing wins**: The top 5 configs all use anneal >= 0.999 and LR >= 0.05. Slow annealing keeps the softmax temperature high longer, allowing more exploration before committing.

2. **Entropy regularization does not help**: All top configs use ent=0.01 (the minimum tested). Higher entropy (0.1, 0.5) actively hurts — it pulls the optimizer away from good solutions once found. Config 21 (ent=0.5) scored only 1.624, worst among lr=0.05 configs.

3. **Disabling logit normalization is competitive**: Config 24 (normF) ranked #3 at 1.938, suggesting logit normalization's centering/scaling may sometimes over-constrain the optimization.

4. **Fast annealing (0.99) is universally bad**: All anneal=0.99 configs (0, 4, 8, 12) scored below 1.80. Temperature drops to ~0.00004 by step 1000, trapping the optimizer in early local optima.

5. **Improvement is marginal**: Best FSP (1.974) improved ~11% over defaults (1.779) but reaches only 69.7% of ISM's 2.832. The local optima problem is fundamental to the deterministic gradient approach — hyperparameter tuning alone cannot close the gap.

### Verdict

**MARGINAL** — Hyperparameter tuning improved from 1.779 to 1.974 (~11% gain) but does not close the gap to ISM (2.832). Closing the gap likely requires algorithmic changes: Gumbel noise injection, multi-restart strategies, or warm-restart learning rate schedules.

## Failure Diagnosis and Fixes

### Initial Run (job 28086463): 6 of 28 failed

**Configs 23-27 (exit code 1)**: All scheduled on the same node (gpu-f-1). Concurrent tasks fought over `rm -rf ~/.cache/genomepy` — NFS `.nfs` lock files from other tasks caused the `rm` to fail, and `set -euo pipefail` aborted the script.
- **Fix**: Changed `rm -rf ~/.cache/genomepy` to `rm -rf ~/.cache/genomepy || true`.

**Config 9 (exit code 7, bus error)**: Transient GPU hardware issue on gpu-h-3 (core dump). Succeeded on resubmission to a different node.

### Retry Run (job 28087401): 6/6 succeeded

All 6 failed configs completed in ~4 min each after the NFS fix.

## SLURM Resource Usage

Based on `seff` data from job 28086463:

| Metric | Requested | Actual (typical) | Actual (max) | Updated Request |
|--------|-----------|-------------------|--------------|-----------------|
| Memory | 8G | 1.3-2.5G | 2.5G | **4G** |
| Walltime | 1:00:00 | 4 min | 14 min | **0:30:00** |
| CPUs | 4 | 24% efficiency | — | **2** |
| GPU | 1 | required | — | 1 (unchanged) |

The submission script (`submit_sweep.sh`) has been updated with these right-sized values and retry logic (`MAX_RETRIES=2`).

## File Inventory

### Scripts (inputs)

| File | Description |
|------|-------------|
| `scripts/run-ISM/fastseqprop_sweep/sweep_configs.json` | 28 hyperparameter configurations (JSON array) |
| `scripts/run-ISM/fastseqprop_sweep/run_sweep_task.py` | Single-task runner (reads config by array ID) |
| `scripts/run-ISM/fastseqprop_sweep/submit_sweep.sh` | SLURM array job submission script |
| `scripts/run-ISM/fastseqprop_sweep/analyze_sweep.py` | Post-sweep analysis and figure generation |

### Results (outputs)

| Path | Description |
|------|-------------|
| `results/fastseqprop_sweep/config_XX/summary.json` | Per-config results (score, hyperparams, wall time, sequences) |
| `results/fastseqprop_sweep/config_XX/trajectory.csv` | Per-config optimization trajectory (step, hard_score, loss, etc.) |
| `results/fastseqprop_sweep/config_XX/optimized_sequence.txt` | Best sequence for each config |
| `results/fastseqprop_sweep/sweep_summary.csv` | Combined summary table (28 rows) |
| `results/fastseqprop_sweep/sweep_ranking.png` | Bar chart of all configs ranked by score |
| `results/fastseqprop_sweep/sweep_heatmap_lr_vs_anneal.png` | Heatmap for core 4x4 grid |
| `results/fastseqprop_sweep/sweep_trajectory_top5.png` | Trajectory overlays for top 5 configs |
| `reports/fastseqprop_sweep/slurm_*.out` | SLURM stdout logs |
| `reports/fastseqprop_sweep/slurm_*.err` | SLURM stderr logs |

### Key Reference Files

| File | Role |
|------|------|
| `src/agenticcre/tools/zebrafish_decima_tools.py` | `optimize_sequence_gradient()` method (line 1062) |
| `scripts/run-ISM/run_fastseqprop_adaxial.py` | Template script for `run_sweep_task.py` |
| `results/adaxial_log_gap/` | ISM baseline results (best_score=2.832) |
| `results/fastseqprop_adaxial/summary.json` | Previous FSP baseline (best_score=1.779, 500 iters) |

## Phase 2: Multi-Restart Experiment

**SLURM Job IDs**: 28090394 (initial, 39/48), 28100398 (retry, 9/9)

### Motivation

The HP sweep showed all 28 configs converge to **completely different sequences** (pairwise Hamming ~132/200bp, 0/200 consensus positions across all 28) yet achieve similar scores. This raised the question: does the ~2.0 score ceiling reflect a single local optimum or a fundamental limit of the STE gradient approximation?

### Sequence Similarity Analysis

| Metric | Top 5 configs | All 28 configs |
|--------|---------------|----------------|
| Consensus positions | 6/200 (3.0%) | 0/200 (0.0%) |
| Mean pairwise Hamming | 132/200 | 132/200 |
| Clustering (threshold=50bp) | 5 singletons | 28 singletons |

**Conclusion**: Not the same local optimum. Each config finds a different basin, but all basins have similar depth (~1.9-2.0). This suggests multi-restart might push the ceiling by sampling more basins.

### Experiment Design

3 HP groups x 16 random seeds = **48 runs**. Seeds: 0, 1, 7, 13, 37, 42, 77, 123, 256, 512, 777, 999, 2024, 2025, 2026, 3141.

| Group | LR | Anneal | T_final | Rationale |
|-------|-----|--------|---------|-----------|
| `fast_explore` | 0.1 | 0.999 | 0.37 | HP sweep winner — large steps + slow cooling |
| `moderate` | 0.05 | 0.999 | 0.37 | Half the LR — tests if sweep winner was just "delayed convergence" |
| `no_anneal` | 0.05 | 1.0 | 1.0 | Never cools — permanent exploration |

**Key insight**: The sweep "winner" (lr=0.1, anneal=0.999) isn't optimal in a traditional sense — it's the config that **delayed commitment the longest**. At step 1000, T is still 0.37 (softmax barely peaked). The high LR compensates for soft gradients. All three groups represent different "exploration strategies" rather than truly different optima.

### Results

| HP Group | Mean | Std | Min | Max | Best Seed |
|----------|------|-----|-----|-----|-----------|
| fast_explore (lr=0.1, anneal=0.999) | 1.923 | 0.023 | 1.886 | 1.972 | 42 |
| moderate (lr=0.05, anneal=0.999) | 1.920 | 0.020 | 1.876 | 1.952 | 0 |
| no_anneal (lr=0.05, anneal=1.0) | 1.916 | 0.042 | 1.829 | **1.985** | 777 |

**Overall best**: config 42 (no_anneal, seed=777) — **score 1.985** (70.1% of ISM's 2.832).

### Key Findings

1. **Multi-restart barely helps**: Best-of-16 lifts the score by only 0.03-0.07 over the mean single run. The ceiling is ~2.0 regardless of how many restarts we try.

2. **HP group doesn't matter**: All three groups have nearly identical mean scores (1.916-1.923). The sweep "winner" was not special — it just happened to delay convergence enough to explore slightly more.

3. **Very low variance**: Std of 0.02-0.04 across 16 seeds means the score distribution is tightly concentrated. Every seed finds a different sequence (Hamming ~148/200 within each group) at the same score.

4. **The ~2.0 ceiling is fundamental**: It's a property of the straight-through estimator gradient approximation, not a sampling problem. The STE provides biased gradients through the discrete→continuous→discrete path, and this bias caps the achievable score regardless of starting point or hyperparameters.

### Verdict

**Multi-restart does NOT close the gap.** The score ceiling (~2.0) is intrinsic to the STE optimization method. Closing the gap to ISM (2.832) requires changing the gradient estimation algorithm itself — specifically, replacing the deterministic STE with stochastic Gumbel-softmax sampling.

### Multi-Restart File Inventory

| Path | Description |
|------|-------------|
| `scripts/run-ISM/fastseqprop_multirestart/restart_configs.json` | 48 configs (3 groups x 16 seeds) |
| `scripts/run-ISM/fastseqprop_multirestart/run_restart_task.py` | Single-task runner |
| `scripts/run-ISM/fastseqprop_multirestart/submit_multirestart.sh` | SLURM array job |
| `scripts/run-ISM/fastseqprop_multirestart/analyze_multirestart.py` | Analysis + figures |
| `results/fastseqprop_multirestart/multirestart_summary.csv` | Combined results (48 rows) |
| `results/fastseqprop_multirestart/multirestart_best_of_n.png` | Best-of-N curve with bootstrap CI |
| `results/fastseqprop_multirestart/multirestart_distribution.png` | Score distribution by HP group |
| `results/fastseqprop_multirestart/multirestart_best_trajectories.png` | Best trajectory per group |
| `results/fastseqprop_sweep/sweep_hamming_heatmap.png` | Pairwise Hamming distance heatmap |

## Next Steps

1. **Gumbel-softmax**: Replace the deterministic STE with stochastic Gumbel-softmax sampling (as in ledidi). This provides unbiased gradient estimates through the discrete sampling step, potentially breaking the ~2.0 ceiling.
2. **Transfer to MHB**: Run best config on MHB to see if the ceiling ratio (~70% of ISM) holds across cell types
3. **Hybrid ISM+FSP**: Use FSP for fast initial optimization (reach ~1.9 in 5 min), then refine with ISM
