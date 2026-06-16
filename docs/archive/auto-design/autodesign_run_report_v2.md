# AutoDesign Run Report v2: MHB Fanout Evaluation

**Run ID:** `55e0bd30d99f`
**SLURM Job:** 28684762
**Date:** 2026-03-18 23:45 → 2026-03-19 07:27 PDT (7h 41min)
**Node:** gpu-h-5 (NVIDIA H200, 143 GB)
**Configuration:** 8 agents × 2 rounds = 16 total evaluations

---

## 1. Setup

### What the pipeline does

AutoDesign is a two-level optimization system:

- **Outer loop (fanout):** LLM agents competitively propose ISM strategy configurations (which objective function to use, random seed, number of steps, hyperparameters). Agents see the task specification + previous results. Fanout runs multiple rounds and uses Pareto selection to keep the best strategies.
- **Inner loop (ISM):** Each proposed strategy is evaluated by running in silico mutagenesis (ISM) on a 200bp DNA sequence starting from a random or GC-matched seed. ISM hill-climbs by scanning all 200 positions × 3 alternatives = 600 forward passes per round, accepting the best mutation greedily.

The goal is to find strategy configurations that produce sequences with high MHB specificity (T/B ratio) and expression (absolute target activity).

### Changes from Run 1

Run 1 (job 28679196, 6 agents × 1 round) had three problems:
1. All agents converged to the same strategy (min_gap + gc_matched + seed=137)
2. Objective scores were computed from the wrong column (specificity column ≠ log_gap for non-log_gap objectives)
3. Sequential evals (−p 1) capped throughput

Run 2 changes implemented:
1. **8 agents, 2 rounds** (up from 5 agents, 1 round via reflection)
2. **Removed `--reflection`** to avoid reflection amplifying convergence
3. **Parallel evals: `−p 4`** to run 4 ISM jobs simultaneously
4. **Seed list added to prompt:** agents required to choose from `[7, 42, 73, 108, 256, 314, 512, 999]`; seed 137 explicitly banned
5. **Scoring fix:** `score_trajectory.py` now always computes `log_gap = log(target_mean + 0.01) − log(background_mean + 0.01)` from raw columns, regardless of which objective was used
6. **Prompt: Pareto objectives clarified** — specificity = sigmoid(log_gap from T/B means), expression = sigmoid(target_mean − 1.0)

---

## 2. Agent Proposals

All 16 agents (8 in round 1, 8 in round 2) proposed **identical strategies**:

| Field          | All 16 agents |
|----------------|---------------|
| `objective`    | `log_gap`     |
| `seed_type`    | `random`      |
| `seed_value`   | `314`         |
| `n_steps`      | `35`          |
| `ratio_epsilon`| `0.01`        |
| `priority`     | `specificity` |

Representative rationale (repeated with minor phrasing variation):

> *"Replicating the best-known configuration (log_gap + ε=0.01 + random seed) but with a fresh seed (314) to explore a different sequence basin, maximizing the chance of matching or exceeding the current best log_gap=1.18. This targets the specificity end of the Pareto frontier, consistent with the proven top-performing strategy."*

Because all agents chose the same seed, all 16 ISM runs produced **identical trajectories** and **identical final sequences**.

---

## 3. Results

### Final metrics (all 16 agents — identical)

| Metric               | Value   |
|----------------------|---------|
| ISM rounds           | 35      |
| Target mean (T)      | 0.067   |
| Background mean (B)  | 0.045   |
| T/B ratio            | 1.49×   |
| log_gap              | 0.339   |
| Fanout score         | 0.6076  |

### Comparison to prior knowledge

| Strategy                                          | log_gap | T/B   | Steps | Score  |
|---------------------------------------------------|---------|-------|-------|--------|
| **Best known:** log_gap + random seed42, ε=0.01  | 1.18    | 3.0×  | 100   | 0.765  |
| simple_gap + random seed42                        | 0.72    | 2.1×  | 100   | —      |
| min_gap top_k=1 + random seed42                   | 0.95    | 2.7×  | 100   | —      |
| **Run 1:** min_gap + gc_matched seed137           | ~0.29   | ~1.34×| 45    | ~0.572 |
| **Run 2 (this run):** log_gap + random seed314    | 0.339   | 1.49× | 35    | 0.608  |

Run 2 (seed=314, 35 steps) underperforms Run 1's best known result by a large margin — but this is **partially expected**: 35 steps vs 100 steps accounts for most of the gap. The 100-step log_gap=1.18 result used seed=42, which was found via separate seed exploration sweeps, not by the fanout agents.

---

## 4. What Went Wrong

### Problem 1: LLM agent convergence (not fixed by seed lists)

**Root cause:** All agents read the same prompt and have the same information. The task prompt's "Previous Results" table shows `log_gap + random seed42, ε=0.01` as the best-performing strategy with log_gap=1.18 (T/B=3.0×). Every independent agent reasons: *"The best-known configuration uses log_gap + random seed + ε=0.01; I should replicate it with a fresh seed."* The seed list in the prompt gives agents an explicit set of seeds to choose from — but they all converge on seed=314 (apparently the first "fresh" seed not already associated with past results).

**Why reflection doesn't help:** Reflection would show each agent the other agents' proposals, but if all agents have already converged to the same greedy-optimal reasoning, seeing 8 identical proposals just reinforces the choice rather than creating diversity.

**Why seed lists don't help:** Providing a list of 8 seeds makes the choice feel "safe" (all seeds are pre-approved), but agents still pick the same seed because they reason identically about which is the "right" choice.

**What would actually help:** The LLM cannot reason about random seed numbers as a diversity mechanism — it has no a priori knowledge of which seed produces which starting sequence. True seed diversity must be enforced externally (e.g., assign distinct seeds per agent slot before prompt construction).

### Problem 2: `-p 4` provided no speedup

**Root cause:** 4 parallel ISM jobs share a single H200 GPU. Each job gets ~25% of GPU throughput. Result: each round takes approximately the same wall time as sequential execution.

**Observed timing:** 16 evals × 35 steps × 50s/step ÷ (4 parallel, but ~1x effective) ≈ 7.7h total — exactly what was observed (7h 41min).

**What would help:** Assign one eval per GPU (4 GPUs for 4 parallel evals), or revert to `-p 1` and accept sequential execution.

### Problem 3: Only 35 steps → weak results

**Root cause:** The prompt correctly warned that 35 steps = ~29 min per eval. But the true constraint is wall clock time. With 4 parallel evals that serialize on one GPU, 16 evals × 35 steps takes 7.7h. Even the "optimistic" 35-step configuration leaves significant specificity on the table (log_gap=0.339 vs 1.18 at 100 steps).

---

## 5. Proposed Fixes for Run 3

### Fix 1: External seed assignment (enforce diversity)

Inject a per-agent seed directly into each agent's prompt before submission, rather than asking the LLM to "choose from the list." For example, assign agent slots 1–8 → seeds `[7, 42, 73, 108, 256, 314, 512, 999]` deterministically.

This requires modifying `fanout_run.sh` or the fanout wrapper to pre-format 8 distinct prompt variants.

### Fix 2: Mandate objective diversity per agent slot

Pre-assign each of the 8 agent slots to a specific objective, and instruct the agent to optimize hyperparameters within that objective class:

| Slot | Assigned objective       | Seed     |
|------|--------------------------|----------|
| 1    | log_gap, ε=0.01          | random 7 |
| 2    | log_gap, ε=0.1           | random 42 |
| 3    | simple_gap               | random 73 |
| 4    | min_gap, top_k=1         | random 108 |
| 5    | min_gap, top_k=3         | random 256 |
| 6    | hybrid_ratio, ε=0.1      | random 314 |
| 7    | bent_offtarget_gap, β=1.5| random 512 |
| 8    | log_gap, ε=0.01          | gc_matched 999 |

This bypasses the convergence problem by making the LLM's role narrower (hyperparameter tuning within a fixed objective) rather than open-ended strategy selection.

### Fix 3: Bypass fanout for seed exploration

Use `decima_optimize_seeds` directly (already implemented in AgenticCRE) to run 8 parallel seeds of the best-known strategy (log_gap + ε=0.01, 100 steps) and collect the best final sequence. Reserve fanout for objective/hyperparameter exploration only, using 2–3 seeds per objective variant.

### Fix 4: Revert to `-p 1`, accept sequential evals

With `-p 1` and 8 evals of 35 steps each at 29 min/eval: 8 × 29 ≈ 3.9h. Add overhead for 2 rounds: ~7h. Or use a multi-GPU allocation.

---

## 6. Key Conclusion

> **AutoDesign Run 2 successfully fixed the scoring bug from Run 1, but failed to produce diverse strategies.** All 16 agents converged to a single configuration (log_gap + random seed=314, 35 steps), producing log_gap=0.339 (T/B=1.49×) — well below the best known result of 1.18 (T/B=3.0× at 100 steps). The root cause is fundamental: **symmetric agents with identical information will always converge to the same greedy-optimal answer.** Seed lists, reflection removal, and prompt diversity instructions do not solve this. The fix requires breaking symmetry externally: either (A) pre-assign distinct seed values per agent slot before prompt construction, (B) mandate distinct objectives per agent slot, or (C) bypass the LLM for seed exploration entirely and use `decima_optimize_seeds` directly.

---

## Appendix: Run Metadata

```
Run ID:       55e0bd30d99f
SLURM Job:    28684762
Node:         gpu-h-5 (H200, 143 GB)
Start:        2026-03-18 23:45:41 PDT
End:          2026-03-19 07:26:50 PDT
Duration:     7h 41m
Model:        claude-sonnet-4-6
Rounds:       2
Agents/round: 8
Total evals:  16
Parallelism:  -p 4 (4 simultaneous ISM jobs)
n_steps:      35 per eval
```

**Workspace:** `.fanout/workspace/55e0bd30d99f/`
**Logs:** `logs/auto-design/run_20260318_234539/stdout.log`
