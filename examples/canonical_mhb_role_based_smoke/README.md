# Canonical M6.3 Smoke-Test Bundle — MHB Enhancer Design

> **Job 32573335**, run on 2026-05-09, gpu-f-1, wall time 22:17.
> First clean end-to-end run of the **role-based agent pipeline** with
> `master_report.json` produced from biologist + ML scientist + comp
> biologist reports.

## What this is

The first canonical artifact bundle from the AgenticCRE role-based
architecture (PR-A through PR-F + #131 motif-DB priority + #132 P0
fixes). Use as the reference example for:

- **Manuscript Fig. 1**: pipeline trace from prompt → master report
- **M7 reasoning evaluation**: biologist colleagues grading the agent's
  reasoning quality on MHB design
- **Reproducibility study (M8)**: re-run with same prompt to measure
  variance
- **Onboarding**: new contributors reading the bundle to understand the
  workflow shape

## What this is NOT

- **Not publication-grade output**. ISM ran for 1 iteration only
  (M6_ISM_ROUNDS=1). The comp-biologist correctly emitted
  `has_blocking_issues=True` with a REJECT verdict — this is a smoke
  test, not a real design.
- **Not a hand-authored reference**. The `master_report.md` is what
  the agent itself produced. Its measurements have not been edited. On
  2026-09-17 a retraction banner was added at the top and the three
  naturalness lines were marked retracted in place; the withdrawn wording
  is quoted verbatim in `master_report.json` under
  `retraction_2026_09_17.withdrawn_verbatim`, so the record still shows
  what the agent concluded.

## Run parameters

| Parameter | Value |
|---|---|
| Prompt | "Design a midbrain-hindbrain-boundary (MHB) enhancer for zebrafish at 16 hours post fertilization. Target ~200bp output. Time budget: limit each ISM run to 1 iteration..." |
| Model | claude-sonnet-4-5 |
| Organism | zebrafish (GRCz11) |
| Target celltype | midbrain hindbrain boundary @ 16hpf |
| Confirmation gate | suppressed (`M6_CONFIRM=0`) |
| Clarification gate | suppressed (`M6_CLARIFY=0`) |
| ISM iterations | 1 (smoke test; full = 100–200) |
| ISM seeds | 1 random (smoke test; full = 1–3 random per revised D-13) |
| GPU | NVIDIA L40S (gpu-f-1) |
| Wall time | 22:17 |

## Bundle inventory

| File | Size | Purpose |
|---|---|---|
| `master_report.json` | 107 KB | Full audit JSON (biologist + ml + interpretation + audit_json + revise_history) |
| `master_report.md` | 6.3 KB | **User-facing narrative** with verdict + recommendations |
| `biologist_report.json` | 24.7 KB | 20 endogenous candidates with atlas provenance + composite ranking (D-12) |
| `ml_prediction_report.json` | 17.3 KB | Forward-pass on all 20 candidates + 1 random-seed ISM run (revised D-13) |
| `interpretation_report.json` | 14.5 KB | Motif scan + classify_tfs + Polygraph naturalness + has_blocking_issues=True (D-4 signal) |
| `qc_report.json` | 1.5 KB | QC composite=0.239 (FAIL) — expected for 1-iteration ISM |
| `metadata.json` | <1 KB | Session ID, prompt, model, started_at |
| `methods_summary.md` | 1.8 KB | Auto-generated methods section |
| `observation_log.jsonl` | 101 KB | **82 tool calls with reasoning, args, results, success, durations** (M2; orchestrator-level) |
| `tool_calls.jsonl` | 24.5 KB | Live event stream (start/end per tool) |
| `reasoning_trace.json` | 46.8 KB | Legacy structured trace (per-tool ReasoningStep) |
| `transcript.md` | 22.1 KB | Human-readable narrative |
| `result_summary.txt` | <1 KB | Top-line scores |
| `ml_scientist_ism_random_seed_001.csv` | <1 KB | ISM trajectory (1 row: round=1, position=7, base→G, log_gap=0.074) |

## Key findings (from `master_report.md`)

- **20 endogenous candidates** discovered from POU/SOX TF marker genes
  (pou3f3a, pou3f3b, sox19a, sox21a) via Zebrahub atlas (667 MHB cells,
  24 background celltypes at 16hpf)
- **All TSS-proximal** (ATAC unavailable for 16hpf); composite ranking
  per D-12 (0.5·DE + 0.3·literature + 0.2·ATAC strength)
- **Pre-screening**: max activity 0.28–0.48 across the 20 candidates
- **Single ISM run** from random 200bp seed: log_gap 0.0036 → 0.0738
  in 1 iteration (single A→G mutation at position 7)
- **Comp-biologist verdict: REJECT** — 269/304 tasks (88.5%) exceed
  50% of MHB target; missing all expected MHB driver motifs
  (OTX2/EN2/GBX2/PAX2/LMX1); MyoD motif inappropriately present
- ~~**Naturalness 0.924** — sequence is biologically plausible despite
  poor specificity (i.e., the failure is real, not an OOD artifact)~~
  **RETRACTED 2026-09-17.** The 0.924 is invalid (pre-fix polygraph scorer,
  see "Retracted numbers" below) and so is the plausibility reading drawn
  from it. The failure being real does not depend on it: the blocking
  issues are the off-target rate, the missing MHB driver motifs and the
  MyoD hit, and `compute_qc` sets REJECT from those and not from the
  composite (`src/agenticcre/sdk/qc.py:506-512`).

## Retracted numbers

**Every polygraph naturalness value in this bundle is invalid. Do not cite one.**
`0.924` in `master_report.md` and `master_report.json`, and `0.9239` in
`result_summary.txt`, all came from the pre-fix polygraph scorer, which fabricated a
synthetic reference set and returned a near-constant around 0.92 regardless of input.
Commit `b5ddc41` (PR #228, 2026-07-23) dropped the synthetic path and made
`polygraph_score` fail closed. This bundle is job 32573335 from 2026-05-09, so it
predates the fix. The defective scorer itself was never measured. The AUROCs on record —
pooled 0.7644 for `polygraph_score` against the natural zebrafish CRE catalog and 0.7503 for
`quick_ood_score` against DanioDecima training windows
(`analysis/polygraph-validation/README.md:80-83`) — belong to the real-reference
implementation that replaced it, and both fall below this project's own stated bar of about
0.8. There is no AUROC for the value printed here.

**The QC composite `0.239` is invalid too**, because `naturalness` carries weight 0.15
in it (`src/agenticcre/sdk/qc.py:327-334`).

**The REJECT verdict is not affected and is still quotable.** `compute_qc` decides
`overall_status` from the blocking-issue and warning lists rather than from the
composite (`src/agenticcre/sdk/qc.py:506-512`). The blocking issues in this bundle are
the off-target rate (269 of 304 tasks above 50% of target), the absent MHB driver
motifs and the MyoD hit. None of them reads polygraph.

The full retraction record, including the withdrawn interpretation quoted verbatim, is
the `retraction_2026_09_17` object at the top of `master_report.json`. The same defect
is annotated for the sibling campaigns in `analysis/notochord-16hpf/README.md` item 0
and `analysis/scaffold-campaigns/notochord_report.md`.

## Cross-validation entry points

For evaluating the agent's reasoning quality, look at:

1. **`master_report.md` § "Verdict"** — the agent's own framing of
   why this run "failed" and what would be needed for a publication-
   grade run. The reasoning is biologically coherent.
2. **`observation_log.jsonl`** — every tool call with the reasoning
   text emitted by the orchestrator immediately before that call.
   Filter to orchestrator-level tool calls; sub-agent tool calls
   (steps from biologist / ml-scientist / comp-biologist) are empty
   in this bundle because it predates PR #134. Bundles regenerated
   after PR #134 carry per-role `{role}_observation_log.jsonl` with
   `reasoning` fields spliced in from each sub-agent's `record_step`
   calls. Readers wanting biology-graded reasoning should run
   `agenticcre review <session_dir>` to produce the per-role
   markdown/CSV grading artifacts.
3. **`biologist_report.json` § candidates[].provenance** — for each
   candidate, the agent records DE rank + literature support + ATAC
   strength + the composite rank_score. Audit by checking that the
   weights match D-12.
4. **`interpretation_report.json` § blocking_issues** — structured
   list of why the comp-biologist said REJECT.

## Reproducing this run

```bash
cd <agenticCRE-main worktree>
M6_ISM_ROUNDS=1 sbatch --export=ALL scripts/m6_canonical/submit_m6.sh
```

The wall-clock will vary with GPU class (L40S ≈ 22 min, A6000 ≈ 28 min).
The structural shape (20 candidates, 3 sub-agent delegations,
`has_blocking_issues=True`, etc.) is reproducible. Specific candidate
gene rankings depend on the SDK's stochastic seed selection in the
biologist's reasoning.

## Bug history

This bundle is the third attempt at M6.3. Three P0 regressions were
fixed in flight (see PR #132 commit messages):

1. **Attempt 1 (job 32571043)**: orchestrator couldn't see role-based
   agents; `agent.py:245` was calling `get_all_specialists()` (legacy
   compat shim) instead of `get_all_agents()`.
2. **Attempt 2 (job 32571783)**: role agents fired but reports landed
   in the worktree root; `${SESSION_DIR}` was a literal placeholder.
3. **Attempt 3 (job 32573335; this bundle)**: clean end-to-end with
   reports in `session_dir`.

Plus one bug surface that didn't block this run but is worth tracking:

- **Sub-agent reasoning capture** (closed by PR #134, merged
  2026-05-11): the SDK's `query()` mode still strips sub-agent
  text/thinking blocks from the parent stream, but the gap is now
  closed by an explicit-write protocol. A new MCP tool
  `mcp__synthesis__record_step(role, reasoning, intended_tool,
  intended_args_summary)` is called by each sub-agent immediately
  before every non-trivial tool call; the prompt protocol is
  injected per role via `_step_log_protocol(role)` in
  `src/agenticcre/sdk_agents.py`. At session end,
  `FileLoggingHooks.finalize_subagent_observation_logs()` splits
  `observation_log.jsonl` into `{role}_observation_log.jsonl` and
  splices the recorded reasoning into each sibling tool call. A
  per-role `{role}_reasoning.jsonl` is also written as untruncated
  source-of-truth. `agenticcre review <session_dir>` then produces
  `{role}_reasoning_review.md` (5-axis Likert rubric per call),
  `reasoning_summary.md` (coverage + tool distribution + gap
  report), and `reasoning_grading.csv`. Validated on dry-run job
  32644217 (2026-05-11): biologist 7/8, ai-ml-scientist 4/4,
  comp-biologist 8/9 compliance; 16/20 gradable calls carry
  biology-grade reasoning. THIS bundle (job 32573335) was generated
  before PR #134 landed, so its sub-agent `reasoning` fields in
  `observation_log.jsonl` are still empty. Readers wanting
  reasoning-bearing artifacts should consult job 32644217's
  session_dir or trigger a fresh production M6 run with
  `M6_ISM_ROUNDS=100`.

- **fimo_scan didn't use CisBP default**: agent explicitly passed
  `motif_db="hocomoco_v12"` (env var unset → 0 matches) then
  `motif_db="jaspar_2024"` instead of letting it auto-resolve to
  `cisbp` per PR #131. The `master_report.md` even notes "CisBP
  would provide higher resolution (unavailable in this environment)"
  — the agent thought CisBP wasn't available. Curation gap in
  `comp-biologist/SKILL.md` (PI's other session).
