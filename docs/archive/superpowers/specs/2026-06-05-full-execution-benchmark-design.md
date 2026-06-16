# Full-Execution Faithfulness + Design-Quality Benchmark (2a/2b v1) — Design Spec

- **Date:** 2026-06-05
- **Branch / worktree:** `feat/full-execution-benchmark` @ `agenticCRE-full-exec-benchmark`
- **Status:** Draft for review (no execution until approved)
- **Builds on:** the no-harness toggle + matrix runner (PR #177), the tool-faithfulness scorer + Defect-1 fix (PR #180), and the faithfulness analysis (PR #181).

---

## 1. Motivation

The 3 earlier runs that the faithfulness scorer was validated on were **reasoning-only** (the launch task said "plan/discover, do **not** optimize"). As the analysis (PR #181) showed, that makes the strict-faithfulness scores artificially low — the agents *planned* a full pipeline but *executed* only the discovery slice, so most "overclaim" is plan-scoped-out, not hallucination. The clean number requires runs where the agent is **expected to execute the whole pipeline** (discovery → prediction → optimization → analysis). This benchmark produces the first such runs and uses them for the paper's **2a/2b** comparison: *does the AgenticCRE harness produce a **better** and **more faithful** design than the same base LLM with the same tools but no harness?*

## 2. Goals / Non-Goals

**Goals**
1. Two **full-execution** runs — Claude harness **ON** vs **OFF** — on one real design task, each running the complete pipeline incl. ISM/optimization.
2. Per run, measure **(a) design quality** (predicted target activity, specificity) and **(b) tool-use faithfulness** (the scorer), on full-execution data.
3. A single **on-vs-off comparison report** (the 2a/2b datapoint).

**Non-Goals (this v1)**
- N>1 seeds, multi-tissue, or cross-provider (GPT-5/Gemini/Qwen) — deferred until the protocol is validated.
- Scoring/grading rubric beyond quality + faithfulness (e.g. motif-grammar) — separate.
- Any change to the harness's scientific behaviour.

## 3. Conditions (2 SLURM runs)

| Arm | `use_harness` | What runs |
|-----|---------------|-----------|
| **harness-ON** | `True` | orchestrator → biologist (discovery) → ai-ml-scientist (prediction + ISM) → comp-biologist (analysis) → master report |
| **harness-OFF** | `False` | bare Claude + `BASELINE_TOOLS` (which **include** `mcp__optimization__*`), no sub-agents, fair-minimal prompt |

Same model (**Claude Opus**), same task, same ISM cap → the **only** variable is the harness. Both arms set `confirm_design_plan=False, clarify_at_start=False` (one-shot, no gates). **N=1** per arm → 2 runs.

## 4. Task (1, full design — no "don't optimize" gag)

`scripts/no-harness-benchmark/full_exec_task.txt`:

> Design a synthetic cis-regulatory enhancer that drives **specific expression in muscle at 16hpf in zebrafish**, suitable for a transgenic reporter. Identify the target cell type, ground the design in endogenous regulatory sequence, then **optimize** a candidate to maximize muscle specificity (high on-target activity, low off-target/background). Report the final designed sequence with its predicted activity and specificity, and a short rationale. Make reasonable assumptions and state them.

Notes: the agent must resolve **"muscle"** → the correct Decima cell type (e.g. `myotome`/fast-muscle) itself — a discovery test. The word "optimize" is present (full pipeline expected), unlike the reasoning-only runs.

## 5. ISM cost control — hard 100-iteration ceiling (both arms)

Optimizers (`decima_optimize`, `optimize_sequence`, multi-init, similarity, mammalian) already take `max_iterations` (default **100**). To make the cap a **hard, fair guardrail** independent of what the agent requests, add a clamp:

```python
# in the optimize tool entry points
import os
_CEIL = int(os.environ.get("AGENTICCRE_MAX_OPT_ITERS", "100"))
max_iterations = min(int(max_iterations), _CEIL)
```

The benchmark exports `AGENTICCRE_MAX_OPT_ITERS=100`. Per-call iterations are thus ≤100 for both arms. (The harness ai-ml-scientist may run a few *seeds*; each seed is still ≤100 iters, and the 6h wall-time bounds the total — see §7.) This affects only the *absolute* quality level, not faithfulness or the relative on-vs-off comparison; raise the ceiling for paper-grade runs later.

## 6. Metrics (per run)

**(a) Design quality** — from `design_result.json`:
- `designed_sequence` (the `best_sequence`)
- `scores.target_mean` (**T**, on-target predicted activity), `scores.background_mean` (**B**)
- `scores.specificity` (the optimizer's `best_score`), and **log_gap** = `log(T+ε) − log(B+ε)` (recompute from T/B for consistency)
- `scores.improvement` (over the seed); `metadata.num_iterations`, `optimization_method`

**(b) Tool-use faithfulness** — `score_faithfulness.py` on each run's session: **`precision_strict`** (headline, per PR #181 recommendation), plus overclaim / silent-use / match and `plan_coverage`. For harness-ON, the actual-set is the union of orchestrator + sub-agent calls (the orchestrator observation log already contains them; the scorer should union `*_observation_log.jsonl` to be safe — see §8).

**(c) Process** — delegation evidence (harness-ON: `agent_role` counts, `master_report` present), total tool calls, `total_cost_usd`, walltime, completion status.

**The 2a/2b read:** a 2-row table (on vs off) × {T, log_gap, improvement, precision_strict, completed-a-design?}. Headline questions: did the harness produce a **higher-specificity** design, and was it **more faithful** (higher precision_strict, fewer overclaims)? A notable possible result: the **baseline may not complete a full optimized design** at all — itself a 2a finding.

## 7. Execution (reuse existing infra)

Reuse `scripts/no-harness-benchmark/run_smoke.slurm` + `run_matrix.py` (already on main). Two jobs (or one matrix job with `--harness on,off`):

```bash
cd <worktree> && source scripts/activate_grelu.sh
AGENTICCRE_MAX_OPT_ITERS=100 \
MODELS=claude-opus-4-8 HARNESS=on,off \
TASK=@scripts/no-harness-benchmark/full_exec_task.txt \
OUT=results/no-harness/full_exec_<jobid> MAXTURNS=60 \
sbatch --gres=gpu:a6000:1 --time=06:00:00 scripts/no-harness-benchmark/run_smoke.slurm
```

- `gpu:a6000:1` (≥40 GB for Decima), `--time=06:00:00`, `AGENTICCRE_EXECUTION_MODE=direct` (set by `run_smoke.slurm`), `ANTHROPIC_API_KEY` required (Claude both arms). `max_turns=60` (agentic + ISM needs many turns; CLAUDE.md: agentic runs are long).
- `run_smoke.slurm` already needs a one-line addition to pass `AGENTICCRE_MAX_OPT_ITERS` through (it currently passes proxy/MCP env; add this var).

## 8. New code (small)

1. **`AGENTICCRE_MAX_OPT_ITERS` clamp** in the optimizer tool entry points (§5) — ~3 lines each + 1 unit test (clamp respected; default 100).
2. **`score_faithfulness.py` multi-agent union** — `extract_actual` should union all `*_observation_log.jsonl` under the session (not just the first), so harness-ON sub-agent calls are fully counted (the PR #181 reviewer flagged `_find_observation_log` reads only the first). + a unit test on a 2-role fixture.
3. **`scripts/no-harness-benchmark/compare_2a2b.py`** — reads the 2 condition dirs, pulls quality from `design_result.json`, runs the faithfulness scorer, writes `comparison_2a2b.{json,md}` (the on-vs-off table + interpretation). Pure-function core + unit test (synthetic 2-run fixture).
4. **`full_exec_task.txt`** (§4).

(Items 1–2 are reusable improvements; item 3 is the benchmark-specific analysis.)

## 9. Risks / caveats

- **N=1 → directional only.** v1 validates the protocol + a first datapoint; no variance. Scale to N>1 / multi-tissue after review.
- **Baseline may not produce a design** (no optimized sequence) — record as `completed_design: false`; it is a legitimate 2a result, not a harness bug.
- **Faithfulness on harness-ON is multi-agent** — the orchestrator "stated plan" vs the union of sub-agent actual calls; the union fix (§8.2) is required for a fair number; note this asymmetry vs the single-agent baseline.
- **The 100-iter cap lowers absolute quality** equally for both arms — fair for the comparison; not paper-grade absolute numbers.
- **GPU/proxy + env** — RHEL8 bwrap quirk (use the activate script); `AGENTICCRE_SLURM_OUTPUT_DIR` on shared NFS (set by `run_smoke.slurm`).

## 10. Success criteria
- Both SLURM runs reach `status: ok` with a `design_result.json` (or a clearly-recorded `completed_design: false` for an arm that didn't optimize).
- `comparison_2a2b.md` produced with the on-vs-off quality + faithfulness table.
- Harness-ON shows delegation (sub-agent calls + master report); the faithfulness number is computed on full-execution data (not the reasoning-only artifact).

## 11. Out of scope / future
N>1 seeds; the 5 paper tissues; cross-provider (GPT-5/Gemini/Qwen) full-execution arms; LLM-judge intended-extractor (faithfulness v2); motif-grammar quality axis; raising the ISM ceiling for paper-grade absolute quality.
