# AutoDesign V2 & V3 — Conclusions

---

## Run Summary

| Run | Seeds | Objective | ε | Steps | Best log_gap | Best T/B |
|-----|-------|-----------|---|-------|-------------|---------|
| ISM baseline | 42 (fixed) | log_gap | 0.01 | 100 | **1.324** | **3.82×** |
| V1 | 137 (converged) | min_gap | — | 45 | 0.288 | 1.34× |
| V2 | 314 (converged) | log_gap | 0.01 | 35 | 0.339 | 1.49× |
| V3 | 7,42,73,108,256,314,512,999 | log_gap | 0.1 | 100 | **0.972** | **2.74×** |

### V3 per-seed breakdown (all log_gap, ε=0.1, 100 steps)

| Seed | log_gap | T/B | T | B |
|------|---------|-----|---|---|
| 73 | **0.972** | **2.74×** | 0.455 | 0.166 |
| 512 | 0.596 | 1.88× | 0.251 | 0.134 |
| 314 | 0.454 | 1.64× | 0.153 | 0.093 |
| 999 | 0.395 | 1.54× | 0.134 | 0.087 |
| 108 | 0.334 | 1.43× | 0.187 | 0.131 |
| 256 | 0.328 | 1.42× | 0.172 | 0.121 |
| 7   | 0.294 | 1.38× | 0.129 | 0.093 |
| 42  | 0.251 | 1.29× | 0.377 | 0.291 |

---

## Conclusion 1 — Seed basin is the dominant variable

**Finding:** With the same objective (log_gap, ε=0.1) and same step count (100), final log_gap
ranged from 0.251 to 0.972 — a **4× spread** driven purely by starting sequence.

This is larger than the spread across different objective functions in the baseline benchmark
(log_gap=1.324 vs hybrid_ratio=1.290 — only 2.6% difference between top-2 objectives).

**Implication:** Seed exploration is more impactful than objective tuning at this stage.
The V4 priority should be: **find the right basin first**, then optimize within it.

---

## Conclusion 2 — ε matters more than expected

**Finding:** seed=42, ε=0.1 (V3) → log_gap=0.251. seed=42, ε=0.01 (baseline) → log_gap=1.324.
**Same seed, different ε = 5× difference in final quality.**

This is a much larger gap than expected from a single hyperparameter. ε controls how much the
optimizer penalizes small background values — ε=0.01 is more aggressive at separating T from B
in the log space, especially early in optimization when B is low.

**Implication:** ε=0.01 is clearly superior for specificity. The V3 LLM's choice of ε=0.1
("middle ground between expression and specificity") was actively harmful.

---

## Conclusion 3 — LLM objective convergence is fundamental and unfixable by prompting

**V2:** 16 agents, seed list [7,42,...,999] in prompt, no reflection → all chose `log_gap, seed=314, ε=0.01`
**V3:** 8 agents, seeds externally overridden, diversity instructions → all chose `log_gap, ε=0.1, balanced`

Across three runs with different prompts, the LLM always converges to the same "safe" answer.
Adding seed lists, diversity instructions, banned seeds, and explicit unexplored-areas sections
all failed to create objective diversity.

**Root cause:** The LLM reasons from the same knowledge (best-known result = log_gap, ε=0.01)
and the same greedy logic ("replicate what works"). This is rational but anti-exploratory.

**Implication:** Don't ask the LLM to choose strategies blind. It should only make choices
when it has *differential data* to reason about (i.e., actual trajectory results).

---

## Conclusion 4 — 35 steps is too few; 100 steps is necessary

**V2 at 35 steps:** log_gap=0.339 (seed=314, ε=0.01)
**V3 at 100 steps:** log_gap=0.454 (same seed=314, ε=0.1 which is worse than 0.01)

Even with an inferior ε, 100 steps recovers more than the short-run with the right ε.
The ISM trajectory typically doesn't plateau until ~70–80 rounds for log_gap objectives.

---

## Conclusion 5 — seed=73 is a promising unexplored basin

V3's best result (seed=73, ε=0.1, log_gap=0.972) used a suboptimal ε.

**Untested:** seed=73 + ε=0.01. Given the 5× ε effect seen on seed=42, this combination
could plausibly reach log_gap ~1.1–1.3, potentially matching or beating the baseline.
This is the highest-value single experiment to run next.

---

## What the AutoDesign system has and hasn't solved

| Problem | Status |
|---------|--------|
| Running ISM on GPU nodes | ✓ Solved (SLURM routing, AGENTICCRE_EXECUTION_MODE=direct) |
| Seed diversity across evals | ✓ Solved (flock counter override) |
| Automated reporting + baseline comparison | ✓ Solved (report_run.py) |
| Objective diversity | ✗ Not solved — LLM always converges |
| LLM making data-driven decisions | ✗ Not yet — agents run blind |
| Dynamic strategy (objective switches mid-run) | ✗ Not built |
| Knowing when to stop | ✗ No Pareto coverage check yet |

---

## V4 Design Direction: Dynamic Strategy During ISM

*(see v4_design.md for full write-up)*

The most interesting unexplored idea: **let agents change the objective function mid-run**
based on what the trajectory is doing.

Currently ISM commits to one objective for all 100 steps. But the optimal strategy might be
time-dependent:

```
Early rounds (1–30):   high ε or simple_gap  →  bootstrap activity quickly
Mid rounds  (30–70):   log_gap ε=0.01        →  sharpen specificity
Late rounds (70–100):  min_gap top_k=1        →  suppress worst off-targets
```

The `two_phase` objective already implements a hardcoded 2-stage switch. What V4 adds:
an LLM agent that *observes the trajectory at checkpoints* and decides whether/when to switch.

This gives the LLM a task it can actually do well: **look at a trajectory, diagnose what's
happening, and recommend a targeted intervention** — rather than guessing blind.
