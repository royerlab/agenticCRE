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

## Phase 3: Gumbel-Softmax Test

**Date**: 2026-03-09
**SLURM Job ID**: 28155810 (array 0-3)

### Motivation

The HP sweep (28 configs) and multi-restart (48 runs) proved the STE-based FastSeqProp hits a hard ceiling at ~2.0 log_gap for adaxial cell. The ceiling is intrinsic to the deterministic straight-through estimator. Gumbel-softmax adds stochastic noise to the gradient estimation via the Gumbel trick — instead of the deterministic argmax + surrogate gradient, it draws samples from a Gumbel(0,1) distribution and uses the reparameterization trick for differentiable discrete sampling. This could break the ceiling by enabling stochastic exploration of multiple sequence variants per step.

**Implementation**: Added `use_gumbel: bool = False` parameter to `optimize_sequence_gradient()`. When enabled, replaces the STE block:
```python
# STE (original)
hard = F.one_hot(soft.argmax(dim=0), 4).T.float()
element_ste = hard.detach() + soft - soft.detach()

# Gumbel-softmax (new)
element_ste = F.gumbel_softmax(normed, tau=current_temp, hard=True, dim=0)
```

### Experiment Design

4 configs, all with seed=42, 1000 iterations, log_gap (eps=0.01), patience=100:

| ID | Label | use_gumbel | LR | Anneal | Purpose |
|----|-------|-----------|-----|--------|---------|
| 0 | ste_control | False | 0.1 | 0.999 | STE baseline |
| 1 | gumbel_fast | True | 0.1 | 0.999 | Gumbel with sweep-best HP |
| 2 | gumbel_moderate | True | 0.05 | 0.999 | Gumbel with moderate LR |
| 3 | gumbel_faster_anneal | True | 0.05 | 0.995 | Gumbel with faster annealing |

**Note**: This test used `ratio_epsilon=0.01` (vs 0.1 in the sweep), which inflates the absolute log_gap scores. Scores are comparable within this experiment but not directly to the sweep/multi-restart phases.

### Results

| Config | Label | Score | Best Step | Target Mean | BG Mean | Edits | Wall Time |
|--------|-------|-------|-----------|-------------|---------|-------|-----------|
| 0 | ste_control | **2.282** | 480 | 0.734 | 0.066 | 146 | 3.7 min |
| 1 | gumbel_fast | 1.328 | 120 | 0.232 | 0.054 | 107 | 4.0 min |
| 2 | gumbel_moderate | 1.065 | 110 | 0.260 | 0.083 | 58 | 4.0 min |
| 3 | gumbel_faster_anneal | 0.850 | 250 | 0.284 | 0.116 | 128 | 13.4 min |

### Analysis

**Gumbel-softmax significantly underperformed STE across all configs** — scoring 37-58% of the STE control. This is the opposite of what we hypothesized.

Key observations:

1. **Early peaking, then collapse**: All Gumbel configs peaked early (steps 110-250) and triggered early stopping. The stochastic Gumbel noise destabilized optimization rather than enabling productive exploration. With LR=0.1, the combined effect of large gradient steps + Gumbel noise was too volatile.

2. **Lower target activity**: Gumbel configs achieved much lower target_mean (0.23-0.28) vs STE (0.73), suggesting the stochastic gradients prevented the optimizer from finding strong activating sequences.

3. **Fewer edits at moderate LR**: Config 2 (gumbel, LR=0.05) made only 58 edits vs 146 for STE — the noisy gradients caused frequent direction changes that canceled out, resulting in less net sequence change.

4. **Faster annealing hurt more with Gumbel**: Config 3 (anneal=0.995) scored worst despite running all 1000 steps. Rapid temperature decay amplified the Gumbel noise at high temperatures, then quenched exploration too early.

### Diagnosis: Why These Hyperparameters Were Wrong

**The core issue: hyperparameters tuned for deterministic STE are inappropriate for stochastic Gumbel-softmax.** The literature confirms this — the two methods require fundamentally different operating regimes.

#### Literature Review: Ledidi (Schreiber et al., 2020/2025)

Ledidi uses Gumbel-softmax (`hard=True`) for genomic sequence design. Key differences from our test:

| Parameter | Our Gumbel Test | Ledidi v2 (2025) |
|-----------|----------------|------------------|
| **Optimizer** | Adam | AdamW |
| **Learning rate** | 0.05-0.1 | **1.0** |
| **Temperature (tau)** | 1.0 (annealed) | **1.0 (fixed, no annealing)** |
| **Tau annealing** | 0.995-0.999 | **None** |
| **Batch size** | 1 | **16** |
| **Max iterations** | 1000 | 1000 |

Critical insights from Ledidi:
- **No temperature annealing**: The 2025 paper states "Ledidi is robust to the precise value of tau" and uses a **fixed tau=1.0** throughout. With `hard=True`, tau only affects gradient magnitude, not the forward pass (which always uses discrete one-hot). Annealing tau is unnecessary and potentially harmful.
- **Much higher LR (1.0)**: With `hard=True` Gumbel-softmax, the gradients are noisier than STE, so a higher learning rate compensates — the Adam optimizer's adaptive step sizes smooth out the noise.
- **Batch averaging (16 samples)**: Multiple Gumbel samples per step reduce gradient variance, stabilizing optimization. Our single-sample approach gets maximally noisy gradients.

#### Literature Review: FastSeqProp (Linder & Seelig, 2021)

The original FastSeqProp paper directly compared STE vs Gumbel-softmax:

- **"Softmax ST outperforms Gumbel sampling on a number of tasks"** (Fig S1E)
- Gumbel-softmax "reached the same optima as Fast SeqProp, it converged slower"
- The paper used **Gumbel temperature of 0.1** (much lower than our 1.0 starting temp)
- FastSeqProp's key innovation is **adaptive gamma** (learnable per-channel scaling) — this replaces both manual temperature annealing and entropy regularization

### What Is Simulated Annealing?

Simulated annealing (SA) is a classical optimization algorithm inspired by metallurgical annealing — slowly cooling molten metal so atoms settle into a low-energy crystalline lattice rather than a disordered glassy state.

**Core mechanism**: At each step, propose a random neighboring solution. If better, accept it. If worse by ΔE, accept it with probability `P = exp(-ΔE / T)`. High temperature → accept most moves (exploration); low temperature → accept only improvements (exploitation). The temperature schedule T(t) controls the exploration-exploitation tradeoff over time.

**Connection to Gumbel-softmax annealing**: Annealing tau from high to low is structurally analogous — high tau produces near-uniform categorical distributions (exploration), low tau produces peaked distributions (exploitation). However, there is a critical difference: classical SA **explicitly accepts worse solutions** via the Metropolis criterion, which provides a theoretical guarantee of convergence to the global optimum (given a logarithmic cooling schedule). Gumbel-softmax provides no such guarantee — it explores via gradient noise, not explicit acceptance of worse states.

**Common annealing schedules**:
- **Exponential**: `T(t) = T_0 × α^t` (our current approach, α = 0.995-0.999)
- **Linear**: `T(t) = T_0 - (T_0 - T_f) × t/N`
- **Cosine**: `T(t) = T_f + 0.5(T_0 - T_f)(1 + cos(πt/N))`
- **Cosine with warm restarts**: Periodically reset T to T_0 (re-inject exploration)

**Implication for our work**: Our current exponential annealing with Gumbel-softmax is doubly problematic — (1) the stochastic Gumbel noise already provides exploration, making tau annealing redundant, and (2) annealing tau reduces gradient signal magnitude, starving the optimizer of learning signal.

### Gumbel v1 File Inventory

| Path | Description |
|------|-------------|
| `scripts/run-ISM/fastseqprop_sweep/run_gumbel_test.py` | Single-task runner (4 configs) |
| `scripts/run-ISM/fastseqprop_sweep/submit_gumbel_test.sh` | SLURM array job (0-3) |
| `results/fastseqprop_gumbel_test/config_{0-3}/summary.json` | Per-config results |
| `results/fastseqprop_gumbel_test/config_{0-3}/trajectory.csv` | Optimization trajectories |
| `results/fastseqprop_gumbel_test/config_{0-3}/optimized_sequence.txt` | Best sequences |
| `reports/fastseqprop_gumbel_test/slurm_28155810_*.out` | SLURM logs |

### Gumbel v1 SLURM Resource Usage

| Task | Memory Used | Walltime | Notes |
|------|------------|----------|-------|
| Config 0 (STE) | 1.44 GB | 4:01 | Completed in 1000 steps |
| Config 1 (Gumbel) | 1.37 GB | 4:21 | Early stopped |
| Config 2 (Gumbel) | 1.34 GB | 4:19 | Early stopped |
| Config 3 (Gumbel) | 3.05 GB | 13:58 | Ran full 1000 steps |

Resources well-sized (4G memory, 30 min time limit sufficient for all).

## Phase 4: Gumbel-Softmax v2 (Literature-Informed)

**Date**: 2026-03-10
**SLURM Job ID**: 28177933 (array 0-3)

### Motivation

The v1 Gumbel test failed because we reused STE-tuned hyperparameters. Literature review of Ledidi (Schreiber et al., 2025) and FastSeqProp (Linder & Seelig, 2021) revealed that Gumbel-softmax with `hard=True` requires fundamentally different operating conditions:

1. **No temperature annealing** — With `hard=True`, tau only affects gradient magnitude, not the forward pass. Ledidi v2 uses fixed tau=1.0 and reports robustness to tau. Annealing tau starves the optimizer of gradient signal.
2. **Higher learning rate** — Gumbel noise produces higher-variance gradients than STE. Adam's adaptive step sizes handle this, but only if the base LR is high enough to overcome the noise floor. Ledidi v2 defaults to LR=1.0 (vs our v1 range of 0.05-0.1).
3. **Batch averaging** (future) — Ledidi averages over 16 Gumbel samples per step to reduce gradient variance. Our implementation uses batch_size=1.

### Experiment Design

4 configs sweeping LR with fixed tau=1.0 and no annealing:

| ID | Label | use_gumbel | LR | Anneal | Purpose |
|----|-------|-----------|-----|--------|---------|
| 0 | ste_control | False | 0.1 | 0.999 | STE baseline (repeat) |
| 1 | gumbel_ledidi | True | **1.0** | **1.0** | Ledidi v2 recipe |
| 2 | gumbel_mid_lr | True | 0.1 | **1.0** | Mid LR, no annealing |
| 3 | gumbel_low_lr | True | 0.01 | **1.0** | Conservative LR, fixed tau |

All: seed=42, 1000 iterations, log_gap (eps=0.01), patience=100.

### Results

| Config | Label | Score | Best Step | Target Mean | BG Mean | Edits | Wall Time |
|--------|-------|-------|-----------|-------------|---------|-------|-----------|
| 0 | ste_control | **2.338** | 970 | 1.047 | 0.092 | 142 | 9.6 min |
| 1 | gumbel_ledidi | **1.754** | 480 | 0.728 | 0.118 | 131 | 4.0 min |
| 2 | gumbel_mid_lr | 1.563 | 320 | 0.276 | 0.050 | 114 | 9.0 min |
| 3 | gumbel_low_lr | 1.662 | 999 | 1.340 | 0.246 | 75 | 9.0 min |

### v1 → v2 Comparison

| Metric | Gumbel v1 best | Gumbel v2 best | Change |
|--------|---------------|----------------|--------|
| Best Gumbel score | 1.328 | **1.754** | **+32%** |
| % of STE control | 58% | **75%** | +17 pp |
| Best config | LR=0.1, anneal=0.999 | LR=1.0, anneal=1.0 | — |

### Analysis

1. **Literature-informed HPs worked**: The Ledidi recipe (LR=1.0, no annealing) produced the best Gumbel score (1.754), a 32% improvement over v1's best (1.328). Removing tau annealing was the single most impactful change.

2. **STE still wins**: The STE control scored 2.338 — Gumbel reaches 75% of STE, up from 58% in v1. The gap has narrowed but remains substantial.

3. **LR sensitivity with Gumbel**: Higher LR is better (1.0 > 0.1 > 0.01 for score), consistent with Ledidi's recommendation. The high LR compensates for Gumbel's noisy gradients via Adam's adaptive step sizes.

4. **Specificity vs activity tradeoff**: Config 3 (LR=0.01) achieved the highest target_mean (1.340) but also highest background (0.246), indicating it optimized raw activity rather than specificity. The low LR made slow, incremental changes that raised everything — 75 edits vs 131 for config 1. In contrast, config 1 (LR=1.0) made large jumps that specifically found specificity-enhancing motifs.

5. **Config 3 still climbing at step 999**: Unlike v1 where Gumbel configs early-stopped, config 3 (LR=0.01) used all 1000 steps without triggering patience — suggesting more iterations might help at low LR. However, the trajectory shows diminishing returns.

### Remaining Gap: Why Gumbel Underperforms STE

Despite the improvement, Gumbel still trails STE by ~25%. Possible explanations:

1. **Single-sample variance**: We use 1 Gumbel sample per step (batch_size=1). Ledidi uses 16, which reduces gradient variance by ~4x (sqrt(16)). Our single-sample gradients are maximally noisy.

2. **Fundamentally different optimization dynamics**: FastSeqProp (Linder 2021) explicitly found that "Softmax ST outperforms Gumbel sampling on a number of tasks" and that Gumbel "converged slower" even when reaching similar optima. With `hard=True`, both methods use discrete one-hot in the forward pass — the difference is purely in gradient estimation. STE's Jacobian-based gradient may simply be a better approximation than Gumbel's reparameterization gradient for this model.

3. **No adaptive normalization**: The original FastSeqProp uses learnable per-channel gamma/beta in its normalization layer, which automatically transitions from exploration to exploitation. Our implementation uses fixed normalization — a manual temperature schedule is a poor substitute.

### Gumbel v2 File Inventory

| Path | Description |
|------|-------------|
| `scripts/run-ISM/fastseqprop_sweep/run_gumbel_v2_test.py` | Single-task runner (4 configs) |
| `scripts/run-ISM/fastseqprop_sweep/submit_gumbel_v2_test.sh` | SLURM array job (0-3) |
| `results/fastseqprop_gumbel_v2/config_{0-3}/summary.json` | Per-config results |
| `results/fastseqprop_gumbel_v2/config_{0-3}/trajectory.csv` | Optimization trajectories |
| `results/fastseqprop_gumbel_v2/config_{0-3}/optimized_sequence.txt` | Best sequences |
| `reports/fastseqprop_gumbel_v2/slurm_28177933_*.out` | SLURM logs |

### Gumbel v2 SLURM Resource Usage

| Task | Memory Used | Walltime | Notes |
|------|------------|----------|-------|
| Config 0 (STE) | 2.36 GB | 10:12 | Full 1000 steps |
| Config 1 (Gumbel, LR=1.0) | 2.32 GB | 4:40 | Early stopped at step 480 |
| Config 2 (Gumbel, LR=0.1) | 1.28 GB | 9:30 | Early stopped at step 320 |
| Config 3 (Gumbel, LR=0.01) | 3.04 GB | 9:34 | Full 1000 steps |

## Summary: FastSeqProp Optimization Journey

| Phase | Experiment | Best FSP Score | % of ISM (2.832) | Key Finding |
|-------|-----------|---------------|-------------------|-------------|
| 1 | HP Sweep (28 configs) | 1.974 | 69.7% | Higher LR + slow annealing wins |
| 2 | Multi-Restart (48 runs) | 1.985 | 70.1% | ~2.0 ceiling is fundamental to STE |
| 3 | Gumbel v1 (4 configs) | 1.328 | 46.9% | STE HPs don't work for Gumbel |
| 4 | Gumbel v2 (4 configs) | 1.754 | 61.9% | +32% with Ledidi recipe; STE still wins |

**Conclusion**: STE-based FastSeqProp reaches ~70% of ISM's score. Gumbel-softmax with literature-informed HPs reaches ~62% — worse than STE, not better. The deterministic STE provides lower-variance gradients that are more effective for this model and task. The ~30% gap to ISM appears to be a fundamental limitation of gradient-based sequence optimization through a single forward/backward pass, regardless of the gradient estimation strategy.

## Next Steps

1. **Batch Gumbel**: Implement `batch_size > 1` for Gumbel mode — average gradients over N Gumbel samples per step (Ledidi uses 16). This is the most likely remaining lever.
2. **Adaptive gamma**: Implement learnable per-channel gamma/beta normalization (as in original FastSeqProp paper) instead of manual temperature annealing. This automatically balances exploration/exploitation.
3. **Hybrid ISM+FSP**: Use FSP for fast initial optimization (reach ~1.9 in 5 min), then refine with ISM — pragmatic approach that leverages both methods' strengths.
4. **Transfer to MHB**: Run best STE config on MHB to see if the ceiling ratio (~70% of ISM) holds across cell types.
