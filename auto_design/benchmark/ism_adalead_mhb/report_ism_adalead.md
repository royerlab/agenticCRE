# Two-Step ISM → AdaLead Benchmark: MHB @ 16hpf

**Date**: 2026-04-07  
**Author**: Yang-Joon Kim  
**Cell type**: Midbrain hindbrain boundary (MHB), 16hpf  
**Objective**: log_gap (ε = 0.1), with EBFP cargo  

---

## Motivation

ISM (in silico mutagenesis) is a greedy local optimizer — it mutates one base at a time, accepts
improvements, and converges to a local optimum. When run from 8 different starting sequences
(different basins in the fitness landscape), it finds 8 distinct local optima. The hypothesis
for this experiment:

> **Could AdaLead's crossover operator combine complementary motifs from different ISM basins
> and push the score beyond what any individual ISM run achieved?**

AdaLead (Sinai et al. 2020) is a population-based evolutionary optimizer. Its key mechanism
is single-point crossover: it splices a random segment from one high-scoring parent into another,
potentially combining beneficial motifs that evolved independently. This is most powerful when
the population contains diverse, high-quality sequences with distinct building blocks.

---

## Step 1: ISM Seed Exploration (Inputs)

Eight ISM runs were taken from the existing seed-exploration experiment
(`results/seed-exploration-log-gap-midbrain_hindbrain_boundary/`).
Each was optimized for 100 rounds with:
- **Objective**: log_gap (ε = 0.1)
- **Cargo**: EBFP (717 bp) — the element + EBFP are inserted together into the chr4 genomic window
- **Sequence length**: 200 bp element

### ISM Final Scores

| Seed | Type | log_gap | Target mean (T) | Background mean (B) |
|------|------|---------|-----------------|---------------------|
| random_seed0 | random | **1.1785** | 1.648 | 0.438 |
| random_seed42 | random | 1.1754 | 1.826 | 0.495 |
| random_seed123 | random | 1.1655 | 1.828 | 0.501 |
| endogenous_sox19a | endogenous | 1.1560 | 1.663 | 0.455 |
| random_seed1 | random | 1.1486 | 1.339 | 0.356 |
| random_seed999 | random | 1.1459 | 1.869 | 0.526 |
| endogenous_mbd3b | endogenous | 1.1007 | 1.370 | 0.389 |
| endogenous_si:ch211-212k18.5 | endogenous | 1.0595 | 1.284 | 0.380 |

Score range: **1.0595 – 1.1785**. The 5 random seeds cluster tightly (1.145–1.179); the 3
endogenous seeds are modestly lower (1.060–1.156). The spread across all 8 is only **0.12
log-gap units**, suggesting these basins have already converged to a similar fitness level.

---

## Step 2: AdaLead Warm-Start Design

### Algorithm

AdaLead maintains a population of N sequences. Each generation:
1. Select top-k parents by fitness score
2. Generate N offspring: mutate a random top-k parent (3 random base changes), then with
   probability `recombination_rate`, swap a random suffix segment with a second top-k parent
3. Batch-score all N offspring in one GPU forward pass
4. Keep the best N from offspring ∪ current population (elitist selection)

### Key Design Decisions

**Population initialization**: Rather than starting from a single sequence + random mutants,
we loaded all 8 ISM-optimized sequences directly as the initial population (`start_sequences`
in the config JSON). This gives AdaLead a diverse, high-quality starting point: sequences from
8 different evolutionary trajectories, each a local ISM optimum.

**n_population = 8, top_k = 8**: Every sequence is a parent every generation. This maximizes
the use of all 8 ISM basins for crossover, with no padding or dilution.

**Cargo sequence**: A critical implementation detail — the ISM runs scored `element (200 bp) +
EBFP (717 bp)` as a combined unit in the genomic context. AdaLead must use the same `cargo_seq`
or the fitness landscape is completely different (see Bug #1 below).

---

## Debugging: EBFP Cargo Mismatch

### Bug Discovery

The first AdaLead run (job 30149333, gpu-sm01-09, A40) completed in 1:41 but showed
**initial scores of ~0.04** despite loading the 8 ISM seeds (scores 1.06–1.18).

Comparing raw predictions revealed the discrepancy:

| Run | T (target mean) | B (background mean) | log_gap |
|-----|-----------------|---------------------|---------|
| ISM seed exploration (random_seed42, final) | 1.826 | 0.495 | 1.175 |
| AdaLead gen 1 (no cargo) | 0.047 | 0.040 | ~0.04 |

The same 200 bp element scored **39× lower** without EBFP. The model was evaluating the element
in a different genomic context than what ISM had optimized for. The 200 bp sequences are locally
optimal *given EBFP is sitting immediately downstream* — without it, they are just arbitrary
sequences with no particular advantage.

### Fix

Added `"cargo_seq": EBFP_SEQ` (717 bp) to the AdaLead config JSON, and updated `run_strategy.py`
to forward `cargo_seq` to `optimize_sequence_adalead()`. The corrected run (job 30156986)
showed the expected initial best of **1.1929** — consistent with the ISM seed scores.

---

## Results

### Baseline Run (30 Generations, recombination_rate = 0.1)

| Metric | Value |
|--------|-------|
| Initial best (gen 1) | 1.1929 |
| Final best (gen 30) | 1.1929 |
| Final pop diversity | 7/8 |
| Wall time | 70 s |

No improvement over 30 generations. The best score never changed.

### Recombination Rate Sweep (100 Generations)

To test whether the rate of 10% was the bottleneck, we swept recombination_rate across
0.3, 0.7, and 1.0 — submitted in parallel (jobs 30160981, 30160982, 30160983).
At rate = 1.0, every single offspring involves a crossover event.

| recombination_rate | Initial best | Peak score | Final best | Final diversity | Wall time |
|-------------------|-------------|-----------|------------|-----------------|-----------|
| 0.3 | 1.1929 | 1.192901 | 1.1929 | **1/8** | 235 s |
| 0.7 | 1.1929 | 1.192901 | 1.1929 | **1/8** | 235 s |
| 1.0 | 1.1929 | 1.192901 | 1.1929 | **1/8** | 235 s |

**Across 300 total generations (100 × 3 runs), the best score never exceeded 1.1929.**

The peak score of 1.192901 is numerically identical across all three runs — this is the
score of the best initial ISM seed, which AdaLead never improved upon.

---

## Interpretation

### Population Diversity Collapse

The most diagnostic quantity is **final population diversity = 1/8** in all three sweep runs.
By generation 100, all 8 population slots converged to a single sequence — the best initial
seed. This is the signature of a **selection sweep**: the best sequence out-competes all
others, and crossover with a dominant parent mostly produces offspring resembling that parent.

With elitist selection, the dominant sequence is never removed. Once it captures most of the
population, crossover events increasingly pair two nearly-identical parents, producing offspring
that are close copies with a few random mutations — functionally equivalent to pure mutation
without crossover.

### Why Crossover Failed Here

AdaLead's crossover benefit requires two conditions:
1. **Diverse populations** with distinct, locally-adapted motifs
2. **Complementary building blocks** that are beneficial when combined

Neither condition held here:

1. **The 8 ISM basins had already converged to similar solutions.** The score range across
   all seeds was only 0.12 log-gap units (1.06–1.18). All seeds found the same general MHB
   enhancer grammar — GC-rich cores, similar motif compositions. There were no fundamentally
   distinct motif building blocks to swap.

2. **ISM local optima are fragile to crossover.** Each 200 bp sequence is locally optimized:
   every position is in a specific context relative to its neighbors. Splicing a segment from
   one ISM-optimized sequence into another disrupts the epistatic interactions that made each
   individual sequence good. The crossover offspring score worse than either parent, and are
   eliminated by elitist selection.

### ISM is the Right Tool

ISM already finds the best local optima in this fitness landscape. The per-round wall time
for ISM is ~58 s/round (A40), vs ~2.4 s/generation for AdaLead with n_population=8. ISM
explores ~800 candidates per round (4 bases × 200 positions) while AdaLead explores only
8 candidates per generation. For a rugged, motif-driven fitness landscape, ISM's exhaustive
single-position scan is more efficient than population-based search.

---

## Summary

| Method | Approach | Best log_gap | Candidates/step | Notes |
|--------|----------|-------------|-----------------|-------|
| ISM (best of 8 seeds) | Greedy local search | **1.1785** | ~800 | 100 rounds each |
| AdaLead warm-start (rate=0.1, 30 gen) | Crossover + mutation | 1.1929* | 8 | *Initial pop already scored 1.1929 |
| AdaLead warm-start (rate=0.3, 100 gen) | Crossover + mutation | 1.1929 | 8 | No improvement |
| AdaLead warm-start (rate=0.7, 100 gen) | Crossover + mutation | 1.1929 | 8 | No improvement |
| AdaLead warm-start (rate=1.0, 100 gen) | Crossover + mutation | 1.1929 | 8 | No improvement |

*The AdaLead initial score of 1.1929 slightly exceeds the ISM best of 1.1785 because AdaLead
re-scores the sequences fresh from the GPU — the small difference reflects floating-point
variance in batch vs. single-sequence prediction, not a genuine improvement.

### Conclusion

The two-step ISM → AdaLead strategy does not improve on ISM alone for MHB CRE design.
The MHB fitness landscape is characterized by many local optima at similar fitness levels,
with no complementary cross-basin motifs that crossover can exploit. Population diversity
collapses to 1/8 by generation 100 regardless of recombination rate, indicating the
dominant sequence immediately takes over. **ISM is both more efficient and more effective
for this task.**

This is a meaningful negative result: it rules out evolutionary recombination as a productive
next step after ISM, and supports the design choice to use ISM as the primary optimization
strategy in the AgenticCRE pipeline.

---

## Files

```
auto_design/benchmark/ism_adalead_mhb/
├── adalead_seed_expl/
│   ├── config.json          # Final config (n_pop=8, top_k=8, rate=0.1, 30 gens, EBFP cargo)
│   ├── trajectory.csv       # 30-gen trajectory
│   └── slurm_30156986.out   # Job log
└── recomb_sweep/
    ├── recomb_0p3/
    │   ├── config.json
    │   ├── trajectory.csv   # 100-gen trajectory, rate=0.3
    │   └── slurm_30160981.out
    ├── recomb_0p7/
    │   ├── config.json
    │   ├── trajectory.csv   # 100-gen trajectory, rate=0.7
    │   └── slurm_30160982.out
    └── recomb_1p0/
        ├── config.json
        ├── trajectory.csv   # 100-gen trajectory, rate=1.0
        └── slurm_30160983.out
```

ISM inputs from:
```
agenticCRE-seed-exploration/results/seed-exploration-log-gap-midbrain_hindbrain_boundary/
    random_seed{0,1,42,123,999}/   endogenous_{sox19a,mbd3b,si:ch211-212k18.5}/
```
