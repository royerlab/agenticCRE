# AutoDesign — Project Status

**Last updated:** 2026-03-21
**Status:** Paused after Run 3. Infrastructure complete. V4 direction identified but not yet implemented.

> **Start here when resuming.** This document is the single entry point.
> All detailed docs are linked in the References section at the bottom.

---

## What AutoDesign Is

A two-level optimization system for designing 200bp synthetic CRE sequences:

- **Outer loop (fanout):** LLM agents propose ISM strategy configs (objective, seed, hyperparameters)
- **Inner loop (ISM):** Each strategy is evaluated by running in silico mutagenesis on DanioDecima

The goal: discover strategy configurations that produce sequences with high MHB celltype
specificity (T/B ratio) and expression (absolute target activity), automatically.

---

## Infrastructure — What's Built and Working

| Script | Status | Purpose |
|--------|--------|---------|
| `_archive/scripts-2026-05/auto-design/submit_fanout_eval.sh` | ✅ Working | SLURM job wrapper (14h limit, H200) |
| `_archive/scripts-2026-05/auto-design/fanout_run.sh` | ✅ Working | fanout invocation (-p 1, Pareto, 2 evaluators) |
| `_archive/scripts-2026-05/auto-design/eval_strategy.sh` | ✅ Working | Evaluator 1: runs ISM, assigns seed, scores specificity |
| `_archive/scripts-2026-05/auto-design/eval_expression.sh` | ✅ Working | Evaluator 2: reads same trajectory, scores expression |
| `_archive/scripts-2026-05/auto-design/run_strategy.py` | ✅ Working | Calls `get_tools_instance().optimize_sequence()` |
| `_archive/scripts-2026-05/auto-design/score_trajectory.py` | ✅ Working | Computes log_gap from raw T/B columns (not obj column) |
| `_archive/scripts-2026-05/auto-design/report_run.py` | ✅ Working | Auto-generates report.md with baseline comparison |
| `_archive/scripts-2026-05/auto-design/task_mhb.txt` | ✅ Current | MHB @ 16hpf task prompt (seeds externally assigned) |

**Key infrastructure details:**
- Seeds externally assigned via `flock` counter (`AUTODESIGN_SEED_COUNTER_DIR=${LOG_DIR}`)
  → overrides LLM's `seed_value` in each eval's strategy JSON before ISM runs
- Pareto selection across 2 objectives: specificity = sigmoid(log_gap), expression = sigmoid(T−1.0)
- Both evaluators share one ISM trajectory (eval_expression.sh reads eval_strategy.sh's CSV)
- `report_run.py` runs automatically after fanout finishes; output at `LOG_DIR/report.md`
- `report_run.py` matches strategies to evals via final-sequence index (handles missing workspace files)

**To submit a new run:**
```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design
./_archive/scripts-2026-05/auto-design/submit_fanout_eval.sh              # 8 agents, 1 round, 100 steps, 14h
./_archive/scripts-2026-05/auto-design/submit_fanout_eval.sh --agents 4   # override agents
./_archive/scripts-2026-05/auto-design/submit_fanout_eval.sh --rounds 2   # override rounds
```

**To re-generate a report for a completed run:**
```bash
python _archive/scripts-2026-05/auto-design/report_run.py \
    --log-dir logs/auto-design/run_YYYYMMDD_HHMMSS
```

---

## Run History

### ISM Baseline (agenticCRE-obj-functions, not AutoDesign)

| Objective | Seed | Steps | log_gap | T/B | T |
|-----------|------|-------|---------|-----|---|
| **log_gap, ε=0.01** | **42** | **100** | **1.324** | **3.82×** | **1.682** |
| hybrid_ratio, ε=0.1 | 42 | 100 | 1.290 | 3.69× | 1.722 |
| two_phase | 42 | 100 | 0.943 | 2.59× | 2.242 |
| min_gap, top_k=1 | 42 | 100 | 0.386 | 1.49× | 0.426 |

### AutoDesign Runs

| Run | Job | Agents×Rounds | Seeds | Objective | Steps | Best log_gap | vs baseline |
|-----|-----|--------------|-------|-----------|-------|-------------|-------------|
| V1 | 28679196 | 6×1 | all 137 (converged) | min_gap | 45 | 0.288 | 22% |
| V2 | 28684762 | 8×2=16 | all 314 (converged) | log_gap, ε=0.01 | 35 | 0.339 | 26% |
| V3 | 28696842 | 8×1 | 7,42,73,108,256,314,512,999 (enforced) | log_gap, ε=0.1 (converged) | 100 | **0.972** | **73%** |

### V3 Per-Seed Results (all log_gap, ε=0.1, 100 steps)

| Seed | log_gap | T/B | T | B |
|------|---------|-----|---|---|
| **73** | **0.972** | **2.74×** | 0.455 | 0.166 |
| 512 | 0.596 | 1.88× | 0.251 | 0.134 |
| 314 | 0.454 | 1.64× | 0.153 | 0.093 |
| 999 | 0.395 | 1.54× | 0.134 | 0.087 |
| 108 | 0.334 | 1.43× | 0.187 | 0.131 |
| 256 | 0.328 | 1.42× | 0.172 | 0.121 |
| 7   | 0.294 | 1.38× | 0.129 | 0.093 |
| 42  | 0.251 | 1.29× | 0.377 | 0.291 |

---

## Key Findings (V1–V3)

**1. Seed basin is the dominant variable.**
Same objective, different seeds → 4× spread in log_gap (0.25→0.97). This is larger than
the spread across different objective functions in the baseline benchmark.

**2. ε=0.01 is critical for log_gap.**
Same seed=42: ε=0.1 → log_gap=0.251; ε=0.01 → log_gap=1.324. 5× difference.
The LLM consistently chooses ε=0.1 ("balanced") when it should choose ε=0.01.

**3. LLM objective convergence is fundamental — prompting cannot fix it.**
Across all three runs with different prompt strategies, LLM agents always converge to
one strategy. The LLM needs *observed trajectory data* to make non-trivial choices.

**4. Seed enforcement works; objective enforcement does not.**
External seed assignment (flock counter) successfully created 4× diversity in log_gap.
But objective diversity requires pre-assignment or data-driven reasoning — not prompting.

**5. The most valuable next single experiment:**
Run seed=73 with ε=0.01 (100 steps). V3's best seed, with the better-known ε.
Could plausibly reach log_gap ~1.1–1.3, challenging the baseline.

---

## Bug History / Scoring Gotchas

These bugs have been fixed but are recorded here to explain historical results and
prevent regressions.

### Scoring bug (fixed before V3): `specificity` column ≠ log_gap

**Affected runs:** V1, V2 (results may be understated)
**Symptom:** `score_trajectory.py` read the `specificity` CSV column directly as log_gap.
**Root cause:** For log_gap objectives, `specificity` ≈ log_gap. But for `min_gap`,
`bent_*`, and other objectives, `specificity` stores the raw objective value (e.g.,
T − max(B_top_k)), not the T/B log-ratio. Cross-objective comparison was invalid.
**Fix:** `score_trajectory.py` now always computes:
  `log_gap = log(target_mean + 0.01) − log(background_mean + 0.01)`
from the `target_mean` and `background_mean` columns, regardless of objective.

### Seed display bug (fixed before V3): report showed seed=0

**Symptom:** `report_run.py` displayed `seed=0` for all agents.
**Root cause:** Report read `strategy_original.json` (LLM's proposal, never updated)
instead of `strategy.json` (the seeded config after flock override).
**Fix:** `eval_strategy.sh` now copies the seeded `strategy.json` to the fanout workspace.
**Note:** `strategy_original.json` will **always** show `seed=0` — this is expected.
The real seed used is always in `strategy.json`.

---

## What's NOT Working / Not Yet Built

| Gap | Description |
|-----|-------------|
| Objective diversity | LLM always converges; need external assignment or data-driven prompting |
| Dynamic strategy | No mechanism to change objective mid-ISM based on trajectory |
| Pareto coverage check | No hypervolume or stopping criterion |
| Seed pre-screening | No fast "20-step warmup" filter before full 100-step runs |
| Celltype generalization | Only MHB @ 16hpf tested; no adaxial or other celltypes |

---

## V4 Direction (Ideas, Not Implemented)

The core insight: **agents should observe trajectory data and reason about what to try next**,
rather than guessing blind from a task prompt.

**Two promising directions:**

**A. Phase 1 screening + data-driven Phase 2**
1. Run 16 seeds for 20 steps each (~4.5h) — cheap wide exploration
2. Inject Phase 1 trajectory summaries into Phase 2 agent prompts
3. Each agent sees "your seed is rising steeply at step 20" → can make an informed
   choice of objective (e.g., "push harder with ε=0.01" vs "switch to simple_gap")

**B. Dynamic strategy switching during ISM**
Instead of committing to one objective for all 100 steps, check at step 25/50/75:
- An LLM agent reads the current trajectory snapshot
- Decides: continue current objective, switch to a different one, or stop early
- ISM resumes with the new objective from the current sequence state

This is analogous to `two_phase` (already implemented) but LLM-controlled and adaptive.
The LLM's task becomes: "given this trajectory, what intervention will help most?"

**Known unknowns before implementing V4:**
- Does step-20 rank predict step-100 rank? (Probably not reliably — endogenous seeds
  sometimes show steep early rise but are overtaken by random seeds later)
- What trajectory features are diagnostic? (Slope, plateau detection, B/T ratio trend)
- Does seed=73 + ε=0.01 actually beat the baseline? (Cheapest V4 validation experiment)

---

## Log & Workspace Locations

```
agenticCRE-auto-design/
├── _archive/scripts-2026-05/auto-design/          # All pipeline scripts
├── docs/auto-design/             # This file + all design docs
├── logs/auto-design/             # SLURM job logs (one dir per run)
│   └── run_YYYYMMDD_HHMMSS/
│       ├── stdout.log            # fanout output + ISM progress
│       ├── report.md             # auto-generated post-run report ← read this
│       ├── seed_counter.txt      # flock counter (which seed each eval got)
│       └── job.sh                # SLURM job script
├── results/auto-design/          # ISM trajectory CSVs (one dir per eval)
│   └── run_YYYYMMDD_HHMMSS_PID/
│       ├── trajectory.csv
│       ├── strategy.json         # seeded config (actual seed used)
│       └── strategy_original.json # LLM's proposal (seed=0 placeholder)
└── .fanout/workspace/            # fanout internal state
    └── {run_id}/{sol_id}/
        ├── output.json           # raw LLM proposal
        ├── trajectory.csv        # copy from results dir
        └── strategy.json         # copy from results dir (Run 4+)
```

---

## References

| Doc | Contents |
|-----|----------|
| `docs/auto-design/plan.md` | Original design plan and infrastructure architecture |
| `docs/auto-design/v2_v3_conclusions.md` | Detailed findings from Runs 2 and 3 |
| `docs/auto-design/v4_brainstorm.md` | Initial V4 ideas (raw brainstorm) |
| `docs/auto-design/v4_design.md` | Phase 1/2/3 pipeline design for V4 |
| `docs/auto-design/autodesign_run_report_v2.md` | Full Run 2 post-mortem |
| `logs/auto-design/run_20260319_160254/report.md` | Run 3 auto-generated report |
| `logs/auto-design/run_20260319_160254/designs_v3.md` | Run 3 design summary + system diagram |
