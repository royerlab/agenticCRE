# AutoDesign V4 — Design Document

*Written after Run 3 results. Builds on learnings from Runs 1–3.*

---

## What We've Learned (Runs 1–3)

| Run | Change | Finding |
|-----|--------|---------|
| 1 | Baseline | LLM converges to 1 strategy; scoring bug masked results |
| 2 | Fixed scoring, 8 agents, seed list | LLM still converges; seed list doesn't help |
| 3 | External seed assignment | **Seed diversity is the dominant variable** — same objective (log_gap, ε=0.1), different seeds, 4× spread in log_gap (0.25→0.97) |

**Core conclusion:** The LLM is good at *nothing* in the current setup — it always converges to
the same greedy-optimal strategy. But once seeds are forced to be diverse, ISM naturally explores
different basins and produces meaningfully different results.

This reframes the V4 question: **what should the LLM actually be doing?**

---

## The V4 Concept: Agents as Scientists, Not Strategy Pickers

The current fanout setup asks agents to *choose a strategy blind* — without seeing any data.
That's a poorly-posed problem for an LLM, so it always picks the most defensible answer.

V4 flips this: agents *observe results and reason about what to try next*.

```
V1-V3 (blind choice):          V4 (data-driven reasoning):

 Prompt                          Round 1 results
    │                                  │
    ▼                                  ▼
 LLM → "pick strategy"          LLM → "I see X pattern →
    │                                  try Y next"
    ▼                                  │
 ISM run                               ▼
                                  ISM run (targeted)
```

This is the "autoresearch" spirit: agents form hypotheses from data, design experiments,
and update beliefs based on outcomes.

---

## V4 Pipeline: Three Phases

### Phase 1 — Seed Pre-Screening (fast, wide)

**Goal:** Find which sequence basins are worth investing 100 ISM steps in.

**Method:** Run N=16–32 seeds for just 20 steps each.
- 20 steps × 50s/step = ~17 min per seed
- 16 seeds × 17 min = ~4.5h (fits one SLURM job)
- Use `decima_optimize_seeds` (already parallel-capable)

**Seed selection:** Rather than sequential integers, sample seeds designed to cover GC-content
and sequence composition space:
- 8 `random` seeds (uniform ACGT)
- 4 `gc_matched` seeds (~38% GC)
- 4 `high_gc` seeds (~50% GC)

**Output:** 16 trajectories at step 20. Score by log_gap. Select top 8 by score + diversity
(Hamming distance on final sequence > 30bp minimum between selected seeds).

---

### Phase 2 — LLM-Guided Full Optimization (targeted, deep)

**Goal:** Run 100-step ISM on the top seeds. LLM agents reason about the Phase 1 results
and decide *which seeds to run and with which objective*.

**The key change from V1–V3:** Agents receive the Phase 1 results as context:

```
Phase 1 summary (injected into prompt):
  seed=73:  step-20 log_gap=0.31, T=0.12, B=0.04, trajectory rising steeply
  seed=512: step-20 log_gap=0.18, T=0.09, B=0.05, trajectory plateau at step 15
  seed=314: step-20 log_gap=0.22, T=0.11, B=0.05, trajectory still climbing
  ...

  Best known final result: log_gap=1.324 (seed=42, log_gap ε=0.01, 100 steps)
```

Each agent is given:
- A pre-assigned seed (from Phase 1 top-8)
- The Phase 1 summary for ALL seeds
- Task: choose the **objective and hyperparameters** for its assigned seed

Now the LLM has actual signal to reason about:
- "seed=73 is climbing steeply at step 20 → more steps will pay off → use log_gap ε=0.01
  for maximum specificity"
- "seed=512 plateaued early → switch to simple_gap to push expression instead"
- "seed=314 still climbing → try hybrid_ratio to balance both objectives"

This turns the LLM into a thoughtful optimizer rather than a blind guesser.

**Output:** 8 full 100-step trajectories, each with an LLM-chosen objective suited to its basin.

---

### Phase 3 — Pareto Coverage + Targeted Refinement

**Goal:** Assess the Pareto front from Phase 2. If under-covered, run targeted follow-up.

**Coverage check:**
```python
# pseudo-code
front = pareto_front([(agent.log_gap, agent.target_mean) for agent in phase2_results])
hypervolume = compute_hypervolume(front, reference=(0, 0))
if hypervolume < THRESHOLD or not both_axes_covered(front):
    run_phase2_again(with_different_seeds_or_objectives)
```

**Targeted refinement (optional):** For the top 1–2 sequences from Phase 2:
- Run motif analysis (JASPAR scan or TF-MoDISco) on the final sequence
- LLM agent: "I see en2a/pax2a motifs at positions 45-65 — the adjacent GC-rich region at
  80-100 may be suppressing expression. Try a targeted re-seed from this sequence with
  simple_gap to push expression up while preserving the specificity motifs."
- Run ISM from the top sequence (not random seed) with a different objective

---

## Detailed Agent Prompt Design for Phase 2

The key upgrade is the **context injection** — agents see Phase 1 data before deciding.

```
## Your Phase 1 trajectory summary

You have been assigned seed_value={SEED}. Here is the 20-step ISM result for your seed
and all other seeds in this run:

| seed | step-20 log_gap | T | B | trajectory trend |
|------|----------------|---|---|-----------------|
| {SEED} | {LG} | {T} | {B} | {rising/plateau/declining} |
| 73   | 0.31           | 0.12 | 0.04 | rising steeply |
| 512  | 0.18           | 0.09 | 0.05 | plateau (step 12) |
...

Best known result for MHB: log_gap=1.324 (seed=42, log_gap ε=0.01, 100 steps).

## Your task

Choose the objective and hyperparameters for your seed that will maximize its
contribution to the Pareto front. Consider:
- If your seed is rising steeply → choose specificity-maximizing objective (log_gap ε=0.01)
- If your seed plateaued early → try expression-oriented objective (simple_gap, or log_gap ε=0.3)
- If your seed has moderate B (off-targets rising) → try min_gap or bent_offtarget_gap

seed_value and n_steps (100) are fixed. Choose: objective, epsilon/top_k/bending_factor, priority.
```

This is a fundamentally different task: **data interpretation + targeted selection**, not blind guessing.

---

## Implementation Plan

### New scripts needed

| Script | Purpose |
|--------|---------|
| `run_phase1_screening.py` | Run N seeds for K steps, output summary CSV |
| `summarize_phase1.py` | Format Phase 1 results as prompt context (markdown table + trend labels) |
| `submit_v4_phase1.sh` | SLURM job: phase 1 screening (16 seeds × 20 steps) |
| `submit_v4_phase2.sh` | SLURM job: phase 2 full optimization (8 seeds × 100 steps) |
| `pareto_coverage.py` | Compute hypervolume, check axis coverage, decide if Phase 3 needed |

### Modified scripts

| Script | Change |
|--------|--------|
| `task_mhb.txt` | Add "Phase 1 summary" section (injected at runtime) |
| `fanout_run.sh` | Accept `--phase1-summary` arg; inject into prompt template |
| `eval_strategy.sh` | No changes needed (seed override still applies) |
| `report_run.py` | Add Phase 1 vs Phase 2 delta column |

### Execution flow

```bash
# Phase 1: 4.5h job
./_archive/scripts-2026-05/auto-design/submit_v4_phase1.sh --seeds 16 --steps 20

# After completion: generate Phase 2 prompt context
python _archive/scripts-2026-05/auto-design/summarize_phase1.py \
    --log-dir logs/auto-design/v4_phase1_* \
    --output logs/auto-design/phase1_summary.md

# Phase 2: 11h job (uses phase1 summary in prompt)
./_archive/scripts-2026-05/auto-design/submit_v4_phase2.sh \
    --phase1-summary logs/auto-design/phase1_summary.md \
    --seeds 8 --steps 100
```

---

## Expected Improvements Over V3

| Metric | V3 actual | V4 expected |
|--------|-----------|-------------|
| Objective diversity | 1/8 unique (all log_gap ε=0.1) | 3–5/8 unique |
| Best log_gap | 0.972 (73% of baseline) | >1.0 (>75% of baseline) |
| Seeds below log_gap=0.3 | 3/8 (wasted evals) | 0–1/8 (screened out in Phase 1) |
| LLM reasoning quality | Blind guess | Data-informed |

**The big bet:** By giving agents trajectory data from Phase 1, the LLM can distinguish
"this seed is in a good basin, push harder" from "this seed is stuck, try a different objective".
That's a task LLMs are actually good at — pattern recognition and conditional recommendation.

---

## Open Questions

1. **What step count for Phase 1 screening?** 20 steps is cheap but might not reveal basin
   quality. 30 steps is more reliable (from the seed exploration work: slope at steps 15–25
   predicts final quality). Worth testing.

2. **Trend labeling:** "rising steeply" vs "plateau" is subjective. A simple metric:
   `slope = (log_gap[step_K] - log_gap[step_K/2]) / (K/2)`. Threshold: slope > 0.01 = rising.

3. **Does Phase 1 screening actually predict Phase 2 quality?** Need to verify: does step-20
   rank correlate with step-100 rank across seeds? If not, the screening is noise.
   (Can check with existing Run 3 data: rank correlation of step-20 log_gap vs final log_gap.)

4. **Celltype generalization:** The whole pipeline above is MHB-specific. Does it generalize
   to adaxial, telencephalon, etc.? The Phase 1 screening step should help — different celltypes
   may have very different basin landscapes.

5. **Timepoint specificity:** Run the same pipeline for MHB at 12hpf vs 16hpf simultaneously.
   Phase 2 agents receive both timepoint trajectories and optimize for joint specificity.
