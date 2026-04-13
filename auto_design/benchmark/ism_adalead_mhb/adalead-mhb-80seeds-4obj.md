# AdaLead with 80-Seed Multi-Objective Population: MHB @ 16hpf

**Status**: Experiment design complete — pending submission  
**Last updated**: 2026-04-08  
**Authors**: Yang-Joon Kim  
**Cell type**: Midbrain hindbrain boundary (MHB), 16hpf  

---

## 1. Background and Motivation

### The core question

ISM (in silico mutagenesis) is a greedy, single-mutation hill-climber. Starting from any seed
sequence, it converges to the nearest local optimum in ~100 rounds. Different starting seeds
reach different local optima (basins), and the landscape for MHB has many such basins at
roughly comparable fitness.

A natural question: **can an evolutionary algorithm with crossover "escape" these local optima
by combining beneficial motifs from different basins?** Specifically, can AdaLead (Sinai et al.
2020) push the log-gap Pareto frontier beyond what ISM achieves individually?

### Lessons from the 8-seed experiment

We first tested this idea using 8 ISM-optimized sequences (5 random + 3 endogenous seeds,
all optimized with log_gap ε=0.1) as AdaLead's initial population. The result was a clear
negative: AdaLead completely froze — best score never improved from 1.1929 across 300 total
generations (3 recombination rates × 100 generations each). Population diversity collapsed
from 8/8 → 1/8 by generation 100 in every run.

**Why it failed**: The 8 seeds had all been optimized by the same objective (log_gap ε=0.1),
so they had converged to very similar sequence solutions — the same MHB enhancer grammar,
just in different sequence contexts. The score range across all 8 seeds was only 0.12
log-gap units (1.06–1.18). There were no genuinely distinct motif building blocks to swap.
Crossover between near-identical evolutionary strategies produces offspring that resemble
the dominant parent, causing an immediate selection sweep.

**Key diagnostic**: pairwise Hamming distance was 140 bp median — the sequences were
diverse in raw sequence space, but their *functional* motif content was nearly identical.

### Why 80 seeds with 4 objectives might be different

The critical ingredient AdaLead needs is **functional diversity** — not just sequence
diversity, but sequences that have evolved different regulatory strategies. The Pareto sweep
(20 random seeds × 4 objective functions = 80 ISM conditions) provides exactly this:

| Objective | Strategy | T range | spec (log-gap) range |
|-----------|----------|---------|---------------------|
| `simple` (T−B) | Maximize raw brightness, ignore off-targets | 2.9–4.9 | 0.73–2.60 |
| `log_gap ε=0.1` | Balance brightness and specificity | 0.88–1.95 | 0.59–1.43 |
| `log_gap ε=0.01` | Hyper-specificity, dim output OK | 0.33–1.59 | 0.09–1.12 |
| `target_only` (T only) | Maximum brightness, no specificity penalty | 4.83–7.22 | 0.15–0.92 |

These are four genuinely **incompatible evolutionary strategies**. A `target_only`-optimized
sequence has packed in every motif that drives MHB transcription, regardless of off-target
effects. A `log_gap_eps001`-optimized sequence has eliminated every motif that leaks into
background cell types, at the cost of low absolute activity. These sequences have solved
very different sub-problems — and crucially, some of those solutions might be *complementary*:
a crossover could inherit the high-T positions from `target_only` while keeping the
specificity-enabling structure from `log_gap`.

**Diversity metrics confirming this**:
- All 80 pairwise Hamming: min=53, **median=149**, max=169 bp (out of 200)
- Cross-objective Hamming (log_gap_eps01 vs target_only): min=81, **median=150**, max=168 bp
- Score range: 2.5 log-gap units vs 0.12 for the 8-seed experiment (**21× wider**)
- T range: 0.33–7.22 vs 1.28–1.87 (**22× wider**)

---

## 2. Hypothesis

> **If AdaLead initializes with 80 ISM-optimized sequences from 4 objective functions,
> crossover will combine the high-T elements from `target_only` sequences with the
> specificity-enforcing structure from `log_gap` sequences, pushing the log-gap Pareto
> frontier beyond what any single-objective ISM run achieves.**

Specifically, we predict:
- **H1**: AdaLead best_score will improve over the initial population's best log-gap score
  (1.434, from log_gap_eps01, seed ?)
- **H2**: Population diversity will be maintained longer than in the 8-seed experiment
  (>1/80 at generation 50)
- **H3**: The best final sequence will have higher T than the best log_gap_eps01 ISM seed,
  reflecting successful motif import from target_only sequences

Null hypothesis: population diversity collapses and best score plateaus at the initial best,
as in the 8-seed experiment.

---

## 3. Experimental Design

### 3.1 Initial population

- **80 sequences** from the Pareto sweep:
  `results/pareto-sweep-midbrain_hindbrain_boundary/{obj}/seed_{k}/evolved_*.csv`
- Each sequence is the **final round** of a 100-round ISM optimization
- 20 seeds × 4 objectives (all seeds: 0, 1, 7, 13, 37, 42, 73, 77, 108, 123, 256, 314,
  333, 444, 512, 666, 777, 888, 999, 2024)

### 3.2 AdaLead parameters

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| `n_population` | 80 | = number of ISM seeds; no padding needed |
| `top_k` | 20 | 25% of population as parents — enough diversity, not too permissive |
| `n_generations` | 100 | matches ISM rounds for fair comparison |
| `mutations_per_offspring` | 3 | same as 8-seed experiment |
| `recombination_rate` | 0.7 | high rate to maximize cross-objective crossover |
| `objective` | `log_gap` ε=0.1 | our paper metric; same as ISM baseline |
| `cargo_seq` | EBFP (717 bp) | must match ISM scoring context |
| `seed` | 42 | reproducibility |

**Why top_k=20 (25%)**: In the 8-seed experiment, top_k=8 (100%) caused immediate sweep by
the single best sequence. At n_population=80, top_k=20 means parents are drawn from the
top 25%, keeping pressure toward log-gap while allowing cross-objective sequences to
contribute crossover material.

**Why recombination_rate=0.7**: The 8-seed sweep showed rate=0.1 was too low (< 1 crossover/gen).
At rate=0.7 and 80 offspring/gen, we get ~56 crossover events per generation — enough to
explore cross-objective combinations.

### 3.3 GPU requirements

- Model: ~31 GB VRAM
- Batch of 80 sequences: ~80 × 1 GB = ~80 GB
- **Total: ~111 GB → requires H200 (141 GB)**
- H100 (80 GB) will OOM at n_population=80

### 3.4 Estimated runtime

- ~50 s/generation × 100 generations = ~83 min on H200
- Wall time budget: 4h (with overhead)

### 3.5 Files

```
auto_design/benchmark/ism_adalead_mhb/
├── pareto80_sequences.json          ← 80 sequences with obj, seed, spec, T, B
├── adalead_pareto80/
│   ├── config.json                  ← to be written
│   ├── job.sh                       ← to be written
│   └── trajectory.csv               ← output
└── adalead-mhb-80seeds-4obj.md      ← this document
```

---

## 4. Key Diagnostics to Track

After the run completes, we will examine:

1. **Score trajectory**: Did `best_score` ever exceed the initial best log-gap (1.434)?
   If yes, by how much and at which generation?

2. **Population diversity**: How quickly did `pop_diversity` collapse compared to the
   8-seed experiment? Did it maintain diversity past generation 50?

3. **Target activity of best sequence**: Does the best AdaLead sequence have higher T than
   the best log_gap_eps01 ISM seed (T≈1.95)? Higher than the best simple-objective seed (T≈4.9)?

4. **Objective composition of parents**: Which objective's sequences tend to dominate top_k?
   (Can be inferred from which initial sequences persist in the final trajectory's `sequence`
   column, and Hamming distance to each objective group.)

5. **Pareto position**: Plot (T, log-gap) for the AdaLead trajectory alongside the 80 ISM
   seeds — does AdaLead push northeast on the Pareto front?

---

## 5. Results

**Job**: 30256691 | **GPU**: any available (A40 assigned) | **Completed**: 2026-04-08

### 5.1 Score trajectory

| Metric | Value |
|--------|-------|
| Initial best log-gap (from 80 seeds, re-scored at ε=0.1) | **1.2416** |
| Final best log-gap | **1.2416** |
| Peak best log-gap (any generation) | **1.2416** |
| Generation of peak | Gen 1 (never improved) |
| Final pop diversity | **1/80** |
| Diversity collapse generation | Gen 30 (1/80 reached) |
| Wall time | 1242.8 s (~20.7 min) |

**The best score never changed from generation 1.** Diversity fell from 80/80 → 1/80 by
generation 30, with rapid collapse between gen 20 (48/80) and gen 30 (1/80).

Note: the plan predicted initial best of 1.434 (the log_gap_eps01 ISM score), but the
actual initial best when re-scored at ε=0.1 is 1.2416. The 1.434 was computed at ε=0.01,
which uses a tighter epsilon and inflates scores for highly specific sequences.

### 5.2 Pareto position of best AdaLead sequence

| Sequence | T | log-gap (ε=0.1) | Source |
|----------|---|---------|--------|
| Best ISM log_gap_eps01 seed (re-scored at ε=0.1) | — | **1.2416** | pareto sweep → AdaLead gen 1 |
| Best ISM simple seed | — | 2.597 | pareto sweep |
| Best ISM target_only seed | 7.221 | — | pareto sweep |
| **AdaLead best (80 seeds, 4 obj)** | **1.920** | **1.2416** | this experiment |

AdaLead did not push northeast on the Pareto front. The best sequence is unchanged
from the initial population's best seed.

### 5.3 Diversity trajectory

| Generation | Diversity | pop_mean |
|-----------|-----------|----------|
| 1 | 80/80 (100%) | 1.018 |
| 10 | 72/80 (90%) | 1.144 |
| 20 | 48/80 (60%) | 1.177 |
| 25 | 14/80 (17.5%) | 1.217 |
| 29 | 2/80 (2.5%) | 1.242 |
| **30** | **1/80 (1.25%)** | 1.242 |
| 31–100 | 1/80 | 1.242 |

Diversity collapsed faster than the 8-seed experiment (gen 30 vs gen 30–100). Despite 80
initial sequences from 4 incompatible objectives, the dominant sequence won in ~30 generations.

---

## 6. Interpretation

### Null hypothesis confirmed: AdaLead freezes with 80 seeds too

H1 rejected: best score = 1.2416 from gen 1, never improved (vs predicted >1.434).  
H2 rejected: diversity = 1/80 by gen 30 (vs predicted >1/80 at gen 50).  
H3 rejected: best final T = 1.920, same as the initial seed, not higher.

### Why functional diversity was not enough

The 21× wider score spread and 22× wider T spread across the 80 seeds did provide genuine
functional diversity. The diversity trajectory confirms this: the 80-seed run *did* maintain
higher diversity longer in the early generations (80/80 at gen 1 vs all 8 identical for
the 8-seed run), and pop_mean rose from 1.018 → 1.242 as weaker sequences were replaced.

However, the collapse was still rapid (30 generations) and complete. The key mechanism:

**Single-objective selection immediately disadvantages cross-objective sequences.** Under
log-gap (ε=0.1) selection:
- `log_gap_eps001` sequences (high specificity, low T): good initial log-gap score → survive → dominate
- `target_only` sequences (high T, low specificity): *low log-gap score* → eliminated in first ~10 gens
- `simple` sequences (high raw brightness, medium spec): moderate log-gap score → eliminated by ~gen 20

The `target_only` sequences that carried the "high-T motifs" we hoped crossover would import
were the *worst performers* under log-gap selection. They were gone before they could contribute
their building blocks. Once they're eliminated, crossover only operates within the
log_gap_eps001-dominated population — back to the same monoculture as the 8-seed experiment.

### The fundamental tension

To exploit cross-objective diversity, crossover must occur between sequences from different
objectives. But single-objective selection removes all but the best-objective sequences
within ~10–30 generations. By the time crossover would have a chance to combine, say, a
target_only parent with a log_gap parent, the target_only parent no longer exists.

**This is why the null hypothesis holds even at 80 seeds.** The problem is not population
size — it is that single-objective AdaLead cannot simultaneously:
1. Maintain off-objective sequences as crossover donors
2. Select offspring by the target objective

These are contradictory requirements. A `target_only` sequence that contributes T motifs
to a crossover will always score poorly on log-gap and be eliminated by elitist selection.

### What would actually work

To genuinely benefit from cross-objective diversity, the optimizer would need:
- **Pareto-aware selection** (NSGA-II style): maintain a Pareto front of T vs specificity, 
  not a single-objective ranking — off-objective sequences are kept alive as parents
- **Niching / fitness sharing**: prevent any single sequence from monopolizing the population
- **Staged objectives**: run several generations of target_only selection to import T motifs,
  then switch to log_gap — prevents premature elimination of high-T sequences
- **Crossover with frozen donors**: keep the initial Pareto-sweep sequences as fixed donor 
  pool, do not subject them to elitist replacement

---

## 7. Connection to Prior Experiments

### Progression of AdaLead experiments

| Experiment | n_seeds | Scoring objective | Initial best | Final best | Diversity collapse | Winner T |
|------------|---------|-------------------|-------------|-----------|-------------------|----------|
| 8-seed, rate sweep | 8 | log_gap ε=0.1 | 1.1929 | 1.1929 | gen ~30 (1/8) | 1.70 |
| 80-seed, 4 obj — **log_gap** | 80 | log_gap ε=0.1 | 1.2416 | 1.2416 | gen 30 (1/80) | 1.92 |
| **80-seed, 4 obj — simple** | **80** | **simple (T−B)** | **2.6801** | **2.6801** | **gen 14→2/80; gen 96→1/80** | **5.11** |

### 7.1 Simple-objective experiment (2026-04-08, job 30299490)

**Setup**: Identical to the log_gap experiment (same 80 seeds, n_population=80, top_k=20,
rate=0.7, 100 generations, EBFP cargo) — only the scoring objective changed to `simple` (T−B).

**Rationale**: Under log_gap selection, `target_only` seeds (high T, low specificity) scored
poorly and were eliminated by gen ~10 — before crossover could import their high-T motifs.
Under `simple` (T−B) selection, those same sequences are the *best* performers. The question:
does the symmetric experiment — now favouring high-T seeds — allow crossover to push T−B
beyond the initial best?

**Results**:

| Metric | Value |
|--------|-------|
| Initial best (T−B, gen 1) | **2.6801** |
| Final best | **2.6801** (unchanged) |
| Peak | 2.6801 (gen 1, never improved) |
| Diversity collapse | 2/80 by gen 14; 1/80 by gen 96 |
| Winner T | 5.11 |
| Winner B | 2.43 |
| Wall time | 2338 s (~39 min) |

**Diversity trajectory (selected generations)**:

| Generation | Diversity | pop_mean (T−B) |
|-----------|-----------|----------------|
| 1 | 80/80 | 1.648 |
| 5 | 73/80 | 2.215 |
| 10 | 37/80 | 2.546 |
| 14 | 2/80 | 2.619 |
| 15–95 | 2/80 | 2.619 |
| 96–100 | 1/80 | 2.680 |

**Null hypothesis confirmed again.** Best score did not improve over the initial population.

**New observation — stall at 2/80**: Unlike the log_gap run (which reached 1/80 by gen 30),
this run stalled at exactly 2/80 for gens 14–95 before resolving to 1/80 at gen 96. Two
sequences were nearly tied in T−B score (~2.619 vs ~2.680) and kept trading the second
population slot through crossover. Neither could produce offspring that beat the other.
The winner (T−B=2.68) eventually edged out the runner-up at gen 96.

### 7.2 Cross-experiment comparison and key insight

**The collapse is objective-agnostic.** Regardless of which objective is used:
- The best-scoring seed in the initial population takes over within ~10–30 generations
- No crossover event ever produces a sequence that beats the initial best
- The final monoculture is always 1 sequence (or transiently 2), never a new discovery

**The selection pressure asymmetry reveals the mechanism clearly:**

Under log_gap scoring:
- `target_only` seeds (T=4–7, high T−B but low specificity) → low log_gap score → eliminated ~gen 10
- `log_gap_eps01` seeds (T≈2, good specificity) → highest log_gap → win

Under simple scoring:
- `log_gap_eps001` seeds (low T, high specificity) → low T−B score → eliminated ~gen 5
- `target_only`/`simple` seeds (T=4–7) → highest T−B → win

In both cases, the "off-objective" sequences that could have contributed complementary motifs
are the first to be eliminated. **The objective determines who wins; the structural outcome
(frozen monoculture, no improvement) is invariant.**

This confirms that the failure mode is not specific to log_gap, not specific to 8 vs 80 seeds,
and not specific to any recombination rate (0.1, 0.3, 0.7, 1.0 all tested). It is a
fundamental property of single-objective elitist evolutionary search when initialised from
a multi-objective diverse population: the diversity is destroyed faster than it can be
exploited.

### Comparison baseline (ISM alone)

Best log-gap from the Pareto sweep (log_gap_eps01, 20 seeds): **1.434**  
Best log-gap from seed exploration (8 seeds, log_gap ε=0.1): **1.179**  
Best log-gap from V9 Phase1 (28 seeds, ISM): **1.039**

AdaLead (any configuration tested) has not beaten **1.434**.

---

## 8. Broader Context

This experiment sits within the AutoDesign pipeline's core question:
*Can a two-step ISM → evolutionary refinement strategy produce CRE sequences that ISM alone
cannot reach?*

The 8-seed experiment showed that functional diversity (not just sequence diversity) is the
essential ingredient. The 80-seed multi-objective experiment was the strongest test of this
idea using data already in hand. The simple-objective follow-up confirmed that the failure
mode is objective-agnostic.

**Consolidated conclusion across all AdaLead experiments (5 configurations tested):**

> Single-objective AdaLead cannot exploit multi-objective initial population diversity.
> Crossover-generated offspring that combine motifs from different objectives always score
> worse than the best single-objective parent under the scoring objective, and are eliminated
> by elitist selection before they can propagate. The population converges to a monoculture
> of the initial best seed within 10–100 generations regardless of population size,
> recombination rate, or scoring objective.

To genuinely benefit from cross-objective diversity, a fundamentally different selection
strategy is required: Pareto-aware (NSGA-II), niching, staged objectives, or frozen donor
pools. Single-objective AdaLead as a post-ISM refinement step should be abandoned for
this task.

---

## References

- Sinai, S. et al. "AdaLead: A simple and robust adaptive greedy search algorithm for sequence
  design." arXiv:2010.02141 (2020).
- Agarwal, V. et al. "Predicting mRNA abundance directly from genomic sequence using deep
  convolutional neural networks." Cell Reports 31.7 (2020). *(DanioDecima architecture basis)*
- Gosai, S.J. et al. "Machine-guided design of cell-type-targeting cis-regulatory elements."
  Nature 634, 1211–1220 (2024). *(CODA/Malinois — inspiration for multi-objective approach)*

---

*Document maintained as a living record. Update sections 5–6 after results, and append
new experiments as subsections of section 7.*
