# Seed Sequence Exploration for Directed Evolution

> **Corrections before you read this.** Every number here is a legacy chr4 + EBFP
> reporter-scaffold number and is not comparable to a pIGLET14a reporter number
> ([`docs/limitations.md` §4](../limitations.md)). Each condition ran once, so the spread
> across conditions measures the effect of the **start sequence**, not run-to-run variation:
> the optimizer takes no seed argument. See [`docs/limitations.md` §6](../limitations.md).
> This file is kept because `src/agenticcre/sdk/prompts.py` cites it as the source of the
> seed-strategy guidance it gives the agent.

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
_archive/scripts-2026-05/seed_exploration/
├── 01_prepare_endogenous_sequences.py   # DE analysis → promoter extraction → JSON (parameterized)
├── 02_evolve_with_start_sequence.py     # Fork of 00_evolve_combined.py + --start_sequence
├── 03_submit_seed_exploration.sh        # SLURM array job (parameterized: celltype, seeds, endogenous)
├── 04_analyze_seed_exploration.py       # Trajectory comparison + 6 plot types + multi-dir support
├── 05_run_exploration.sh                # Convenience wrapper: one command per cell type
├── endogenous_sequences.json            # MHB endogenous promoter sequences
└── endogenous_sequences_*.json          # Per-celltype endogenous sequences (generated)
```

### Execution (parameterized)

All scripts now accept cell type and seed arguments. The convenience wrapper handles the full pipeline:

```bash
# One-command launch for a new cell type
./_archive/scripts-2026-05/seed_exploration/05_run_exploration.sh "adaxial cell"

# MHB round 2: 8 extra seeds only
./_archive/scripts-2026-05/seed_exploration/05_run_exploration.sh "midbrain hindbrain boundary" 8 "extended-seeds"
```

**Individual script usage:**

```bash
# Step 1: Prepare endogenous sequences for any cell type
python _archive/scripts-2026-05/seed_exploration/01_prepare_endogenous_sequences.py \
    --celltype "adaxial cell" --timepoint "16hpf" --top-n 3

# Step 2: Submit SLURM jobs (auto-computes array size)
bash _archive/scripts-2026-05/seed_exploration/03_submit_seed_exploration.sh \
    "adaxial cell" "42,0,1,123,999" \
    _archive/scripts-2026-05/seed_exploration/endogenous_sequences_adaxial_cell.json

# Step 3: Analyze results (supports multi-dir for combined analysis)
python _archive/scripts-2026-05/seed_exploration/04_analyze_seed_exploration.py \
    --results-dir results/seed-exploration-adaxial_cell \
    --celltype "adaxial cell"

# Combined analysis across multiple result dirs
python _archive/scripts-2026-05/seed_exploration/04_analyze_seed_exploration.py \
    --results-dirs results/seed-exploration-mhb results/seed-exploration-mhb-extended-seeds \
    --celltype "midbrain hindbrain boundary" \
    --output-dir results/seed-exploration-mhb-combined/figures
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

## Experiment: MHB Round 2 — Extended Seeds (2026-02-26)

### Rationale
With only 5 random seeds, the distribution of final specificities is undersampled. 8 more seeds (13 total) will better characterize the variance and improve confidence in the mean/range estimates.

### Conditions
8 new random seeds, no endogenous sequences:

| # | Seed | Notes |
|---|------|-------|
| 0 | 7 | |
| 1 | 13 | |
| 2 | 37 | |
| 3 | 77 | |
| 4 | 256 | |
| 5 | 512 | |
| 6 | 777 | |
| 7 | 2024 | |

### Submission
```bash
bash _archive/scripts-2026-05/seed_exploration/03_submit_seed_exploration.sh \
    "midbrain hindbrain boundary" "7,13,37,77,256,512,777,2024" "" "extended-seeds"
# Output → results/seed-exploration-midbrain_hindbrain_boundary-extended-seeds/
```

### Analysis
Combined with round 1 for 13 random + 3 endogenous = 16 total conditions:
```bash
python _archive/scripts-2026-05/seed_exploration/04_analyze_seed_exploration.py \
    --results-dirs results/seed-exploration-mhb \
                   results/seed-exploration-midbrain_hindbrain_boundary-extended-seeds \
    --celltype "midbrain hindbrain boundary" \
    --output-dir results/seed-exploration-mhb-combined/figures
```

### Results (MHB combined, 2026-02-27)

13 random seeds + 3 endogenous = 16 total conditions. All ran 100 rounds, none converged.

| Rank | Condition | Type | Specificity | Target Mean | Bg Mean |
|------|-----------|------|-------------|-------------|---------|
| 1 | seed=42 | random | **2.597** | 4.940 | 2.343 |
| 2 | seed=7 | random | 2.560 | 4.455 | 1.895 |
| 3 | seed=2024 | random | 2.515 | 4.630 | 2.115 |
| 4 | seed=37 | random | 2.485 | 4.431 | 1.946 |
| 5 | seed=0 | random | 2.458 | 4.544 | 2.086 |
| 6 | seed=512 | random | 2.293 | 4.653 | 2.360 |
| 7 | seed=777 | random | 2.254 | 4.307 | 2.053 |
| 8 | sox19a | endogenous | 2.151 | 3.724 | 1.573 |
| 9 | seed=1 | random | 2.055 | 3.858 | 1.803 |
| 10 | seed=123 | random | 2.049 | 3.939 | 1.889 |
| 11 | seed=77 | random | 2.015 | 4.046 | 2.031 |
| 12 | si:ch211-212k18.5 | endogenous | 2.007 | 3.986 | 1.978 |
| 13 | mbd3b | endogenous | 1.737 | 3.627 | 1.890 |
| 14 | seed=999 | random | 1.726 | 3.598 | 1.873 |
| 15 | seed=13 | random | 1.337 | 2.904 | 1.567 |
| 16 | seed=256 | random | 1.182 | 3.493 | 2.312 |

**Combined aggregate statistics:**

| | Random (n=13) | Endogenous (n=3) |
|--|--------------|-----------------|
| Mean | 2.117 | 1.965 |
| Std | **0.442** | 0.172 |
| Range | 1.182 – 2.597 | 1.737 – 2.151 |

With 13 seeds the variance picture is clearer: std=0.44 (was 0.31 with 5). Seeds 256 (1.18) and 13 (1.34) are notably poor outliers.

**Internal control**: Seed=42 matched reproduce-mhb reference exactly (0.0% difference).

**Figures**: `results/seed-exploration-mhb-combined/figures/` (6 plots + summary CSV). Round 1 figures preserved in `results/seed-exploration-mhb/figures/`.

---

## Experiment: Adaxial Cell (2026-02-27)

### Rationale
Adaxial cell achieves much higher baseline specificity (~9.7 with seed=42) compared to MHB (~2.6). Testing the same seed exploration framework on a high-specificity cell type reveals whether seed sensitivity scales with task difficulty — i.e., do easy targets show less variance because more of the landscape leads to good solutions?

### Conditions
Matched design to MHB round 1: same 5 random seeds + 3 endogenous = 8 total jobs.

| # | Condition | Type | Notes |
|---|-----------|------|-------|
| 0 | seed_42 | random | Baseline (matches reproduce-adaxial-cell reference) |
| 1 | seed_0 | random | |
| 2 | seed_1 | random | |
| 3 | seed_123 | random | |
| 4 | seed_999 | random | |
| 5 | acta1a | endogenous | Top DE gene (log2FC=8.93) |
| 6 | apobec2a | endogenous | 2nd DE gene (log2FC=7.26) |
| 7 | txlnba | endogenous | 3rd DE gene (log2FC=7.40) |

Known marker genes (fallback): myod1, myf5, smyhc1. DE analysis returned acta1a, apobec2a, txlnba instead — these are actual top DE genes, not the fallback markers.

### Submission
```bash
# Prepare endogenous sequences
python _archive/scripts-2026-05/seed_exploration/01_prepare_endogenous_sequences.py \
    --celltype "adaxial cell"

# Submit
bash _archive/scripts-2026-05/seed_exploration/03_submit_seed_exploration.sh \
    "adaxial cell" "42,0,1,123,999" \
    _archive/scripts-2026-05/seed_exploration/endogenous_sequences_adaxial_cell.json
# Output → results/seed-exploration-adaxial_cell/
```

Or using the convenience wrapper:
```bash
./_archive/scripts-2026-05/seed_exploration/05_run_exploration.sh "adaxial cell"
```

### Results (2026-02-27)

| Rank | Condition | Type | Specificity | Target Mean | Bg Mean |
|------|-----------|------|-------------|-------------|---------|
| 1 | seed=999 | random | **10.290** | 11.447 | 1.157 |
| 2 | seed=1 | random | 10.050 | 11.373 | 1.323 |
| 3 | seed=42 | random | 9.698 | 10.846 | 1.148 |
| 4 | acta1a | endogenous | 9.260 | 10.512 | 1.253 |
| 5 | seed=123 | random | 9.148 | 10.270 | 1.122 |
| 6 | apobec2a | endogenous | 8.678 | 10.005 | 1.327 |
| 7 | seed=0 | random | 8.053 | 9.137 | 1.084 |
| 8 | txlnba | endogenous | **4.233** | 5.315 | 1.083 |

**Aggregate statistics:**

| | Random (n=5) | Endogenous (n=3) |
|--|-------------|-----------------|
| Mean | 9.448 | 7.390 |
| Std | 0.796 | **2.245** |
| Range | 8.053 – 10.290 | 4.233 – 9.260 |

**Internal control**: Seed=42 matched reproduce-adaxial-cell reference exactly (0.0% difference).

**txlnba is a dramatic outlier** at 4.23 — its promoter lands in a poor region of the model's fitness landscape despite the gene being highly differentially expressed. Without txlnba, endogenous mean = 8.97 (comparable to random mean = 9.45).

**Figures**: `results/seed-exploration-adaxial_cell/figures/` (6 plots + summary CSV).

---

## Cross-Cell-Type Comparison

### Seed variance scales with task difficulty

| | MHB (moderate) | Adaxial (easy) |
|--|---------------|----------------|
| Mean specificity | 2.12 | 9.45 |
| Std | 0.44 | 0.80 |
| **CV (std/mean)** | **21%** | **8.4%** |
| Range | 1.18 – 2.60 | 8.05 – 10.29 |

MHB has 2.5x higher coefficient of variation. Harder targets are more sensitive to starting sequence — the fitness landscape has more heterogeneous basins when the optimizer is trying to achieve something difficult.

### Seed rankings are NOT consistent across cell types

| Seed | MHB rank | Adaxial rank |
|------|----------|-------------|
| 42 | 1st (2.60) | 3rd (9.70) |
| 999 | 10th (1.73) | **1st (10.29)** |
| 0 | 2nd (2.46) | 5th (8.05) |
| 1 | 4th (2.05) | 2nd (10.05) |
| 123 | 5th (2.05) | 4th (9.15) |

Seed=42 dominates MHB but is only 3rd for adaxial. Seed=999 is nearly the worst for MHB but the best for adaxial. **There are no universally "good" seeds** — the optimal starting point is cell-type-dependent, which means the fitness landscape topology differs between targets.

### Endogenous sequences: fast start, early plateau

This is the most striking finding and is consistent across both cell types.

**MHB — mean specificity by round:**

| Round | Endogenous | Random | Who leads? |
|-------|-----------|--------|------------|
| 10 | **0.36** | 0.08 | Endogenous (4.5x) |
| 20 | **0.81** | 0.26 | Endogenous (3x) |
| 30 | **1.22** | 0.49 | Endogenous (2.5x) |
| 50 | **1.69** | 1.16 | Endogenous (1.5x) — gap closing |
| 100 | 1.97 | **2.12** | Random overtakes |

Mean gain in rounds 50→100: endogenous **+0.27**, random **+0.96** (3.5x more).

**Adaxial — individual trajectory snapshots:**

| Condition | R10 | R30 | R50 | R100 | Gain 50→100 |
|-----------|-----|-----|-----|------|------------|
| acta1a (endo) | **1.81** | **6.94** | 8.51 | 9.26 | +0.75 |
| apobec2a (endo) | **3.29** | **6.83** | 8.37 | 8.68 | +0.30 |
| txlnba (endo) | 0.05 | 2.08 | 3.35 | 4.23 | +0.89 |
| seed=42 (random) | 0.10 | 6.34 | 8.46 | 9.70 | +1.24 |
| seed=999 (random) | 0.10 | 4.24 | 8.04 | **10.29** | **+2.25** |
| seed=1 (random) | 2.69 | 6.78 | 8.29 | **10.05** | **+1.76** |

The pattern holds: endogenous sequences (acta1a, apobec2a) have a blazing start but exhaust their gradient by round 50. Random seeds start slowly but gain 1.2–2.3 specificity points in the last 50 rounds — more than most endogenous sequences gain in total during that period.

### Interpretation: exploitation vs exploration in the fitness landscape

1. **Endogenous sequences start near a local optimum.** They contain real regulatory grammar (TF binding sites, GC content patterns) that the model recognizes as functional. The optimizer quickly climbs the nearby hill because the gradient is strong and clear.

2. **But they get trapped.** Because they start close to a real regulatory solution, the optimizer refines that solution rather than exploring distant regions. The sequence stays in the basin of attraction of the original regulatory program — mbd3b's promoter converges to something that still resembles an mbd3b promoter.

3. **Random sequences explore more broadly.** They start from nowhere specific, so the optimizer has to find structure from scratch. This is slower initially, but means the optimizer samples more of the landscape before committing to a basin. By round 50, many random seeds have found equally good or better basins — and crucially, they haven't exhausted the gradient yet.

4. **The "late acceleration" of random seeds is key.** The large gains at rounds 50–100 mean they found basins with deeper optima and longer runways for improvement. The endogenous basins are shallower — likely because real promoters are already at reasonable local optima in the biological fitness landscape, which correlates with but doesn't perfectly match the model's landscape.

5. **Not all endogenous sequences are created equal.** txlnba (adaxial) ended at 4.23 vs acta1a at 9.26. A gene being differentially expressed in the target cell type doesn't guarantee its promoter starts in a favorable region of the *model's* fitness landscape. DE log2FC measures transcriptional output, not promoter-level regulatory architecture compatibility with the model.

### Practical implications

- **For best final specificity**: use random seeds and run long (100+ rounds). Run multiple seeds (at least 5) and take the best.
- **For "good enough" fast**: endogenous seeds reach ~70% of final specificity in ~30 rounds (vs ~50 rounds for random). Useful for quick screening.
- **Multi-start ensemble**: run top 3 seeds and take the best — the variance between seeds is large enough that this meaningfully improves outcomes.
- **Two-phase strategy (untested)**: use endogenous-like initialization to quickly reach a reasonable solution, then perturb (e.g., random mutagenesis) to escape the local optimum before continuing optimization.

---

## Next directions

1. ~~**Scale to more cell types**~~ — Done (adaxial cell).

2. ~~**Broader random seed sweep**~~ — Done (MHB: 13 total random seeds).

3. **Extend MHB runs** — 200+ rounds to find true ceiling, since no trajectories converged. Particularly interesting: do random seeds eventually plateau too, or is the late-stage gain sustained?

4. **Alternative endogenous strategies** — Enhancer sequences (not just promoters), conserved non-coding elements, or sequences from known MHB regulatory regions (e.g., pax2a MHB enhancer). The current results suggest promoter sequences get trapped in local optima — enhancers might behave differently.

5. **Multi-start ensemble** — Run top 3 seeds and take the best final sequence as a practical strategy for maximizing specificity. The data strongly supports this: for MHB, top-3 average is 2.52 vs all-seed average of 2.12.

6. ~~**Two-phase optimization**~~ — See dedicated section below.

7. **Sequence length exploration** — Test whether longer promoter elements (400bp, 600bp) give more dynamic range. The `02_evolve_with_start_sequence.py` already supports `--sequence_length`. Would require a separate parameter sweep.

---

## Proposed Experiment: Two-Phase Optimization

### Motivation

The central finding from the seed exploration is an exploitation-exploration tradeoff:
- **Endogenous sequences** reach ~70% of final specificity in ~30 rounds (fast exploitation of nearby regulatory grammar), but plateau in shallow local optima.
- **Random sequences** start slowly but find deeper basins — gaining 3.5x more in rounds 50-100.

This suggests a hybrid strategy: **use an endogenous sequence to quickly reach a good region of the landscape, then perturb it to escape the local optimum before continuing optimization.** If it works, this combines the fast early gains of endogenous seeds with the deep-basin discovery of random seeds.

### Hypothesis

A single perturbation event (random mutagenesis of 10-20% of positions) applied at the point where endogenous trajectories begin to plateau (~round 30-40) will:
1. Displace the sequence out of its current basin of attraction
2. Allow the optimizer to discover a new, potentially deeper basin
3. Achieve final specificity competitive with or exceeding the best random seeds

### Experimental Design

**Cell type**: MHB (moderate difficulty, well-characterized from rounds 1+2)

**Conditions** (9 total):

| # | Condition | Description |
|---|-----------|-------------|
| 0 | endo_acta1a_1phase | Baseline: endogenous acta1a, 100 rounds (existing data) |
| 1 | endo_acta1a_perturb_r30_10pct | Perturb 10% of positions at round 30 |
| 2 | endo_acta1a_perturb_r30_15pct | Perturb 15% of positions at round 30 |
| 3 | endo_acta1a_perturb_r30_20pct | Perturb 20% of positions at round 30 |
| 4 | endo_acta1a_perturb_r40_10pct | Perturb 10% at round 40 (later, closer to plateau) |
| 5 | endo_acta1a_perturb_r40_20pct | Perturb 20% at round 40 |
| 6 | endo_acta1a_perturb_r20_10pct | Perturb 10% at round 20 (earlier, before plateau) |
| 7 | random_seed42_perturb_r50_10pct | Control: perturb best random seed at round 50 |
| 8 | random_seed42_1phase | Control: unperturbed random seed=42, 100 rounds (existing data) |

For MHB, use the endogenous conditions (mbd3b, sox19a). For adaxial, use acta1a (strongest endogenous performer).

**Parameters**: Same as base experiments (100 rounds total, patience=50, 200bp).

### Implementation

Modify `02_evolve_with_start_sequence.py` to support perturbation:

```python
# New arguments
parser.add_argument("--perturb_at_round", type=int, default=None,
                    help="Round at which to apply random mutagenesis")
parser.add_argument("--perturb_fraction", type=float, default=0.1,
                    help="Fraction of positions to randomly mutate (0.0-1.0)")
parser.add_argument("--perturb_seed", type=int, default=42,
                    help="Random seed for perturbation (reproducibility)")
```

At the designated round, replace `perturb_fraction` of positions with random bases:
```python
if round_num == args.perturb_at_round:
    n_mutate = int(len(sequence) * args.perturb_fraction)
    positions = rng.choice(len(sequence), size=n_mutate, replace=False)
    bases = list("ATGC")
    for pos in positions:
        current = sequence[pos]
        sequence[pos] = rng.choice([b for b in bases if b != current])
    # Log the perturbation event
    log_perturbation(round_num, n_mutate, specificity_before, sequence)
```

### Key questions to answer

1. **Does perturbation help at all?** Compare perturbed endogenous final specificity vs unperturbed baseline.
2. **What fraction is optimal?** 10% might be too gentle (stays in same basin), 20% might be too aggressive (loses all accumulated motifs). Plot final specificity vs perturbation fraction.
3. **When to perturb?** Round 20 (before plateau), 30 (at plateau onset), or 40 (deep in plateau). Earlier perturbation preserves less of the endogenous advantage; later perturbation may not escape.
4. **Does perturbing random seeds help?** If yes, the plateau problem isn't specific to endogenous sequences — all trajectories get trapped, and periodic perturbation is a general strategy.
5. **Is the post-perturbation trajectory qualitatively different?** Does the optimizer find the same basin again, or a genuinely new one? Check Hamming distance between pre-perturbation and final sequences.

### Expected outcomes

- **Best case**: Perturbed endogenous matches or exceeds best random seed. This would establish a practical protocol: "start from endogenous, perturb at round 30, continue for 70 more rounds."
- **Neutral case**: Perturbation resets progress and the optimizer converges to a similar specificity as random seeds starting from scratch. This would mean the endogenous advantage is entirely in early rounds and perturbation destroys it.
- **Worst case**: Perturbed sequences perform worse than both baselines. This would suggest the basins near endogenous sequences are uniquely fragile — small perturbations push into barren landscape regions.

### Connection to simulated annealing

This is conceptually similar to **simulated annealing**: the current greedy ISM optimizer has no mechanism to accept worse mutations. A perturbation event is equivalent to a single high-temperature step in an annealing schedule. If effective, this motivates implementing a proper annealing schedule in the evolution loop (gradually decreasing perturbation frequency/magnitude over rounds) as a longer-term improvement to the optimization algorithm.
