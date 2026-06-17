# Matched compute-budget ladder — ISM / SA / AdaLead (deep-dive task 3)

**Question.** In the merged unified benchmark (E0), the three discrete optimizers were each
run at their own *default* setting — which gave them wildly unequal oracle-call budgets
(ISM ~60k, SA ~8k, AdaLead **~240**). So "ISM 0.99 ≫ AdaLead 0.04" partly compared ISM at 250×
AdaLead's compute. This ladder asks the fair question: **at matched oracle budget, does the
ISM ≫ SA ≫ AdaLead ordering hold, or were SA/AdaLead just starved?**

**Scope.** Discrete-search methods only (ISM, SA, AdaLead) — for these, *oracle forward-pass
count* is a clean shared currency. FastSeqProp/Ledidi are deliberately **excluded**: matching a
gradient method by forward-pass count is apples-to-oranges (one ISM-budget = 60k gradient steps ≈
11 h, a different regime), and their wall-clock efficiency is already in the E0 figure (panel C).

**Figure:** `../figures/budget_vs_score_mhb.{png,pdf}` — best log_gap vs budget (log-x), one
line per method; the ★ stars mark the three *as-benchmarked* operating points used in E0. Styled
via the figure-style skill (17/17 checks, editable PDF).

## Result (best hard-sequence log_gap, ε=0.1; seed42)

| oracle calls | ISM | SA | AdaLead |
|---|---|---|---|
| ~240 | — | — | **0.041** ★ (as benchmarked) |
| ~2k  | 0.020 | 0.144 | **0.328** |
| ~8k  | 0.222 | **0.377** ★ | 0.446 |
| ~20k | 0.720 | **0.794** | 0.776 |
| ~60k | **0.989** ★ | 0.957 | 0.888 |

(`★` = the operating point that fed E0. Nominal oracle calls: ISM = `n_steps`·200·3; SA =
`max_iterations`·`proposals_per_step`(8); AdaLead = `n_generations`·`n_population`(8). Full data:
`../sequences/budget_scores.csv`.)

## Findings

1. **The original ranking was largely a budget artifact.** AdaLead's benchmark 0.04 came from
   ~240 calls; given ISM's 60k budget it reaches **0.89** (a ~20× jump). SA climbs even harder,
   0.38 → **0.96**. **At matched 60k budget the gap to ISM nearly vanishes: ISM 0.989 vs SA 0.957
   (Δ≈0.03) vs AdaLead 0.888** — down from the ~30× apparent gap in E0.
2. **There is a budget crossover, and at mid-budget SA/AdaLead BEAT ISM.** At low budget (≤8k)
   **AdaLead > SA > ISM** — greedy ISM is sample-*inefficient* early (3 steps ≈ 0.02). At the
   matched **20k** tier **SA (0.794) and AdaLead (0.776) slightly exceed ISM (0.720)**. ISM only
   edges ahead at the very top (60k), where it pushes target activity highest (T=1.29 vs ~0.95/1.04).
3. **Honest one-liner:** *ISM wins given a large oracle budget; AdaLead/SA are more
   budget-efficient and fully competitive when oracle calls are limited.* That is a materially
   different (and more useful) conclusion than "ISM dominates."

### Implication for the E0 figure
The merged E0 panel reports the single-operating-point scores (ISM 0.99, SA 0.38, AdaLead 0.04),
which are correct **but not iso-compute** — they should be annotated as such, or E0 should cite
this budget ladder so the AdaLead/SA numbers aren't read as an intrinsic method gap. (Correction
not yet applied to E0 / `docs/manuscript-figure-index.md`; flagged for a follow-up PR.)

## Caveats
- **Single seed42**, single coarse ladder; not replicated.
- **AdaLead's "60k" is approximate** — its true call count per generation includes offspring, so
  it likely spent *more* than ISM's 60k; its high-budget point may be slightly flattered.
- Best = max `specificity` over the trajectory (validated: reproduces the reused points
  ISM 0.99 / SA 0.38 / AdaLead 0.04 exactly).

## Layout & regenerate
- `configs/{ism,sa,ada}_b*.json` — the 10 budget configs (committed). `collect_budget.py` →
  `../sequences/budget_scores.csv`. `make_budget_panel.py` → `../figures/budget_vs_score_mhb.{png,pdf}`.
- Raw `outputs/budget_sweep/<name>/trajectory.csv` are **gitignored**.

```bash
# 1. run the ladder (gpu; ~6h tail for the two 60k jobs) — see job submission in the task-3 workflow,
#    or sbatch run_strategy.py per config; ISM@60k / SA@8k / AdaLead@240 are reused from auto-design.
# 2. collect + plot:
python analysis/mhb-optimizer-benchmark/budget_sweep/collect_budget.py
python analysis/mhb-optimizer-benchmark/budget_sweep/make_budget_panel.py
```

Driver: `agenticCRE-auto-design/scripts/auto-design/run_strategy.py` (config JSON →
`optimize_sequence`/`_sa`/`_adalead`). Matched config frozen per the handoff §3.
