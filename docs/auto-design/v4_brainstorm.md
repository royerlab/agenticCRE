# AutoDesign v4 — Brainstorm

*Written during Run 3 (job 28696842). These are ideas for the next iteration.*

---

## The Core Insight Behind v4

Runs 1–3 tried to do everything at once: let LLM agents jointly pick the objective,
hyperparameters, and starting seed. The result was convergence to one strategy.

v4 proposes **decoupling** these choices into sequential phases, each with a clear question:

| Phase | Question | Variable | Fixed |
|-------|----------|----------|-------|
| 1 | Which objective is best? | objective | seed |
| 2 | Which starting sequences are best? | seed | objective |
| 3 | Is the Pareto front well-covered? | (stop/continue) | — |
| 4 | Is ISM the right optimizer? | algorithm | (objective, seed) |

---

## Idea 1 — Objective Ablation (same seed, different objectives)

**Concept:** All 8 agents start from the same seed sequence. Each agent is pre-assigned a
different objective function. Optimize for 100 steps. Score on (T/B ratio, target_mean).

**Why this is better than the current setup:**
- Controls for seed → isolates the effect of the objective function cleanly
- Direct head-to-head comparison (all sequences start from the same point)
- Analogous to `agenticCRE-obj-functions` benchmark, but integrated into the AutoDesign loop

**Proposed agent assignments:**

| Agent | Objective | Key hyperparameter |
|-------|-----------|-------------------|
| 1 | `log_gap` | ε=0.01 (best known) |
| 2 | `log_gap` | ε=0.1 (more expression-friendly) |
| 3 | `log_gap` | ε=0.3 (high expression) |
| 4 | `simple_gap` | — (maximize absolute gap) |
| 5 | `min_gap` | top_k=1 (suppress worst off-target) |
| 6 | `min_gap` | top_k=3 (moderate suppression) |
| 7 | `hybrid_ratio` | ε=0.1 |
| 8 | `bent_offtarget_gap` | bending_factor=1.5 |

**Starting seed:** `seed=42, random` (best known, for comparability with baseline)

**LLM role:** Narrowed — only decides ε/top_k/bending_factor within the assigned objective.
Or even simpler: pre-assign everything and skip the LLM for Phase 1 entirely.

**Output:** Pareto front in (log_gap, target_mean) space — tells us which objectives dominate.

**Implementation:** Modify `task_mhb.txt` to say "you are assigned objective X — choose
hyperparameters only". Or bypass the LLM entirely and pre-generate 8 strategy JSONs.

---

## Idea 2 — Seed Exploration (different seeds, best objective from Phase 1)

**Concept:** Take the winning objective from Phase 1. Spawn 8–16 agents with diverse starting
sequences (different random seeds). Goal: find which sequence basins yield the best final designs.

**The diversity problem:** Not all random seeds are equally good starting points. Seeds differ
in their GC content, motif landscape, and distance from high-specificity basins.

**Proposed sampling strategy:**
1. Generate N=64 candidate starting sequences (random seeds 0–63)
2. Run a short ISM warm-up (10–20 steps) for each — fast, just to assess basin quality
3. Cluster by final sequence in embedding space (or just by final log_gap)
4. Select 8 "representative" seeds: best log_gap, most diverse pairwise Hamming distance,
   and at least 1 gc_matched seed

**Why Hamming diversity matters:** Two seeds might converge to the same local optimum even if
they started from different sequences. Hamming distance on the *final* sequence (not the seed)
is the right diversity metric.

**Alternative (simpler):** Run 16 seeds in parallel with `decima_optimize_seeds`
(already implemented!) and take the top 8 by log_gap. Skip the clustering step.

**Output:** 8 optimized sequences at 100 steps, covering different sequence basins.

---

## Idea 3 — Pareto Coverage Assessment

**Concept:** After Phase 2, check whether the Pareto front in (specificity, expression) is
well-covered. If sparse or dominated, sample more.

**What "well-covered" means:**

```
expression
  ▲
1 │       ★  ★  ★        Well-covered: points spread across the front
  │   ★                  (both ends + middle)
  │
0 └──────────────────►  specificity
                1

expression
  ▲
1 │              ★       Sparse: only specificity-end explored
  │                      → need more expression-focused seeds
  │
0 └──────────────────►  specificity
                1
```

**Stopping criterion proposal:**
- Compute the hypervolume of the current Pareto front
- Run N more seeds; if hypervolume improves by < 5%, stop
- Otherwise continue

**Practical heuristic (simpler):**
- If the best expression score (target_mean) < 1.5 → run more simple_gap seeds
- If the best log_gap < 0.8 → run more min_gap/log_gap seeds
- Stop when both axes have at least 1 point above threshold

**Implementation:** Add a `pareto_coverage.py` script that reads the existing trajectory CSVs
and decides whether to trigger another round of seed exploration.

---

## Idea 4 — Replace or Augment ISM

**Context:** ISM is the bottleneck. At ~50s/round × 100 rounds = ~83 min per design.
With 8 agents sequentially, that's ~11h. Any faster optimizer would unlock more exploration.

**Option A — Beam search ISM**
Instead of greedy best mutation, keep top-k sequences at each step:
- k=3: 3× more sequence space explored, ~3× slower
- Could find better local optima than greedy
- Natural fit with Pareto: keep beam solutions that are Pareto-non-dominated

**Option B — FastSeqProp / gradient-based**
Already benchmarked (`docs/design/fastseqprop-sweep.md`):
- STE-based: ~70% of ISM quality in ~30s total (vs 83 min)
- Gumbel-softmax: ~62% of ISM quality
- **Use case:** Run FSP as Phase 1 warm-up (fast, wide search), then ISM on winners

**Option C — ISM + FSP hybrid**
1. FSP for 30s → get a good starting point (not random seed)
2. ISM from FSP output for 20–30 steps → refine to local optimum
- Hypothesis: FSP moves faster through sequence space initially; ISM refines precisely
- Could reduce total time to ~30 min while retaining ISM quality

**Option D — MCMC with simulated annealing**
- Accept uphill moves with probability exp(−ΔE/T), T anneals over time
- Better at escaping local optima than greedy ISM
- Similar compute cost to ISM (~50s/round × 100 rounds)
- Could find higher peaks but less predictable convergence

**Option E — Genetic algorithm across agent pool**
After Phase 2 produces 8 diverse sequences, use them as a population:
1. Crossover: recombine high-scoring sequence pairs (splice first 100bp of seq A + last 100bp of seq B)
2. Mutation: apply greedy ISM for 10 steps
3. Select: Pareto front from the pool
- Leverages diversity of multiple seeds rather than independent optimization
- Natural multi-objective optimizer

**Recommendation for v4:**
Start with Option C (FSP warm-up + ISM refinement) — it reuses existing infrastructure
and could cut per-design time from 83 min to ~30 min, enabling more seeds per run.

---

## Proposed v4 Pipeline

```
Phase 1: Objective Ablation (1 seed × 8 objectives × 100 ISM steps)
         └── Output: ranked objectives, Pareto front
                  │
                  ▼
Phase 2: Seed Exploration (best 2-3 objectives × 16 seeds × 100 ISM steps)
         └── Diversity filter: keep 8 most Hamming-diverse final sequences
                  │
                  ▼
Phase 3: Pareto Coverage Check
         └── If hypervolume plateau → STOP
         └── If sparse → go to Phase 2 with more seeds
                  │
                  ▼
Phase 4 (optional): Beam search or FSP+ISM hybrid on top sequences
         └── Final best designs for experimental validation
```

**Total compute estimate (v4, Phase 1+2):**
- Phase 1: 8 evals × 83 min = 664 min ≈ 11h (same as v3)
- Phase 2: 16 evals × 83 min = 1,328 min ≈ 22h
- Phase 2 with FSP+ISM hybrid: 16 × 30 min = 480 min ≈ 8h
- Phase 1+2 combined with hybrid: ~19h total (fits in two 14h SLURM jobs)

---

## Open Questions

1. **LLM role in Phase 1:** Should agents still choose hyperparameters, or should Phase 1
   be fully scripted (no LLM)? The LLM adds interpretability (rationale) but also cost and latency.

2. **Which seed for Phase 1?** seed=42 (reproducible, known baseline) or random? Using a
   random seed means Phase 1 results are seed-dependent; using seed=42 makes them directly
   comparable to `agenticCRE-obj-functions` results.

3. **Crossover in Phase 2:** Is sequence crossover biologically meaningful for 200bp enhancers?
   Splicing two independently optimized sequences may destroy motif arrangements.

4. **FSP quality gap:** The 70% quality ceiling of FSP vs ISM — is it fundamental (gradient
   approximation error) or fixable (better HPs, more steps)? Worth one more FSP ablation
   with longer training (300–500 steps).

5. **Multi-timepoint extension:** Run Phase 1+2 for MHB at 12hpf AND 16hpf simultaneously —
   Pareto selection on (specificity@12hpf, specificity@16hpf, expression).
