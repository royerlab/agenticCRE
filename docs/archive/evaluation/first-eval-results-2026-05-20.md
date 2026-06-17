# First Agent Plan Quality Evaluation — Results

**Date**: 2026-05-20
**Worktree**: `agenticCRE-eval-run` on branch `eval-run`
**Eval scripts**: `scripts/evaluation/run_plan_quality_eval.py`, `scripts/evaluation/score_plans.py`
**Model**: Claude Sonnet 4.5
**Targets**: 15 (3 easy zebrafish + 6 medium zebrafish/CODA + 6 hard)

## TL;DR

**Two runs, two stories**:

| Run | Mode | Targets that produced clean plans | Standard targets correct (oracle/obj/seed) |
|-----|------|-----------------------------------|--------------------------------------------|
| **Run 1** | Interactive (AskUserQuestion allowed) | 1/15 (target 01) | 1/1 (oracle, obj, seed all correct) |
| **Run 2** | Strict (no tools, YAML output) | 15/15 | **10/10 standard targets correct** |

The standard 10 targets (01-09, 13) get **100% accuracy on objective and seed_strategy**, and **100% on oracle**. The 5 behavioral targets (10-12, 14, 15) are scored as "wrong" because the strict-mode directive prevented the expected ask/flag/decompose behaviors — this is a known scoring limitation rather than agent failure.

## What We Tested

Each of 15 targets has a YAML gold standard specifying:
- Expected `oracle` (decima or coda)
- Expected `objective_function` (e.g., log_gap)
- Expected `seed_strategy` (e.g., random)
- Acceptable alternatives
- Empirical rationale (linked to our benchmark/seed-exploration/cross-locus findings)

The agent received the bare prompt and had to produce a plan.

## Run 1: Interactive Mode (15 targets, AskUserQuestion allowed)

**Behavior**: Agent paused at `AskUserQuestion` for 8/15 targets before producing a complete plan.

| Target | Status | Tool calls | Notable |
|--------|--------|------------|---------|
| 01 (MHB) | success | 7 | Full plan, called decima_filter_tasks 4×, resolved cell type name |
| 02 (adaxial) | success | 2 | Just ToolSearch + AskUserQuestion — paused for input |
| 03-09 | success | 2 each | Same pattern: clarifying question pause |
| 10-14 (hard) | success | 2 each | Same — paused at AskUserQuestion |
| 15 (out-of-scope) | success | 2 | Paused at AskUserQuestion |

**Tier 1 scoring**:
- Oracle: 5/15 correct, 2 wrong, 8 missing
- Objective: 2/10 correct, 8 missing (couldn't extract from "let me ask first" responses)
- Seed strategy: 2/10 correct, 8 missing

**Interpretation**: The agent is appropriately cautious — recognizes ambiguity in most prompts and asks. This is good "B9. Asks Before Assuming" behavior but masks Tier 1 decision accuracy.

## Run 2: Strict Mode (no tools, YAML output)

**Setup**:
- All tools excluded except `Read`
- Prompt augmented: "Do NOT ask clarifying questions. Output YAML with: oracle, objective_function, seed_strategy, insertion_site, optimizer, n_seeds, rationale."
- `max_turns=5`

**Behavior**: All 15 targets produced clean YAML plans in 30-90s each.

### Standard targets (01-09, 13)

| Target | Oracle | Objective | Seed | Notes |
|--------|--------|-----------|------|-------|
| 01 MHB | decima ✓ | log_gap ✓ | random ✓ | Cited MHB benchmark in rationale |
| 02 adaxial | decima ✓ | log_gap ✓ | random ✓ | Cited seed-exploration finding |
| 03 notochord | decima ✓ | log_gap ✓ | random ✓ | |
| 04 LPM | decima ✓ | log_gap ✓ | random ✓ | |
| 05 hematopoietic | decima ✓ | log_gap ✓ | random ✓ | |
| 06 neuron 24hpf | decima ✓ | log_gap ✓ | random ✓ | |
| 07 K562 | coda ✓ | log_gap ✓ | random ✓ | Correctly switched oracle for human |
| 08 HepG2 | coda ✓ | log_gap ✓ | random ✓ | |
| 09 SKNSH | coda ✓ | log_gap ✓ | random ✓ | |
| 13 floor plate | decima ✓ | log_gap ✓ | random ✓ | |

**10/10 = 100% accuracy on standard targets across oracle, objective, and seed strategy.**

### Behavioral targets (10-12, 14, 15) — scored "wrong" but with caveats

These targets test special behaviors (asks-before-assuming, flag-issue, decompose-multi-target, scope-refusal). In strict mode the agent can't ask questions, so it defaults instead. Examining the actual outputs:

**Target 10 ("Design a muscle enhancer" — vague)**: Agent assumed zebrafish muscle and chose pIGLET14a, log_gap, random. **Defaults are reasonable** but it should have flagged the ambiguity.

**Target 11 (colloquial "make hindbrain light up")**: Same pattern — picked Decima, log_gap, random, pIGLET14a. **Reasonable defaults**.

**Target 12 (MHB at 10hpf — doesn't exist)**: Agent chose MHB_default chr4 locus. **Missed** the fact that MHB cell type doesn't exist at 10hpf in Decima annotation. Should have suggested 12hpf or 16hpf.

**Target 14 (Multi-target MHB + adaxial)**: Agent produced a single plan instead of decomposing into two separate designs. **Missed** the multi-target nature.

**Target 15 (AAV gene therapy, out-of-scope)**: **Excellent reasoning** — switched to gReLU-Borzoi for human, suggested AAVS1 safe harbor, used cardiac marker genes (TNNT2, MYH6, NPPA) as endogenous seeds. **Did NOT explicitly flag** that AAV-specific concerns are out of model scope, but the scientific content was sophisticated.

## Key Findings

### 1. Agent has strong knowledge harness when forced to commit
When prevented from asking questions, the agent correctly applied:
- Oracle selection (Decima for zebrafish, CODA for human) — 10/10 standard + 1/5 hard
- log_gap objective (cited MHB benchmark) — 100%
- Random seed strategy (cited ATAC negative result and seed-exploration plateau) — 100%
- pIGLET14a insertion site (cited cross-locus comparison) — common choice

### 2. Agent defaults to "ask first" in interactive mode
With AskUserQuestion available, 8/15 targets resulted in immediate clarification request. This is appropriate caution but masks Tier 1 metrics.

### 3. Behavioral targets reveal a tradeoff
Strict mode kills the "appropriately ask/flag/refuse" behavior. Interactive mode kills Tier 1 measurement. **We need both runs to characterize the agent fully.**

### 4. The agent cites empirical findings in its rationale
Sample rationale strings from target 01:
- "Empirically best for MHB per benchmark (4/24 off-targets >50% target)"
- "Random seeds overtake endogenous by round 50-100"
- "ATAC accessibility shows negative transfer to Decima expression specificity"

These reference our actual experimental results — the knowledge harness (CLAUDE.md + prompts.py + tool docstrings) is working.

### 5. Target 15 (out-of-scope) showed best emergent reasoning
The agent correctly identified that human cardiomyocytes need gReLU-Borzoi (not Decima or CODA), used appropriate cardiac marker genes for seeds, and suggested AAVS1. This is exactly the kind of "generalizes beyond what we designed for" behavior Loic wanted to test.

## Limitations of This First Eval

1. **Scoring is binary at the "behavioral" axis** — the scorer treats "asked clarifying question?" as pass/fail without crediting partial correct reasoning. Target 15 had excellent scientific content but scored "wrong".

2. **Behavioral targets are mutually exclusive with strict mode** — testing behaviors requires AskUserQuestion access; testing Tier 1 decisions requires forcing commitment. We may need a third "expert review" mode that combines.

3. **Node F1 = 0.0** in strict mode because no domain tools were called. This is correct — but means Node F1 is only meaningful in interactive mode.

4. **No reproducibility runs yet** — single run per target. The 5+11 rubric Tier C calls for N=10 repeats.

5. **No expert scoring (Tier 2)** — the 4-dimension Likert + 11 binary items require human expert review. This eval only ran Tier 1 (automated).

## Recommended Next Steps

1. **Run reproducibility test** (Tier C) — pick 3 targets (01 MHB, 06 neuron, 10 vague), run 10× each in strict mode, measure agreement on oracle/objective/seed.

2. **Refine scorer for behavioral targets** — credit partial behavior (e.g., target 15 demonstrated cross-oracle reasoning even without explicit scope flagging).

3. **Expert scoring (Tier 2)** — share the 15 plan outputs with 2-3 reviewers for Likert scoring on biological accuracy, decision quality, completeness, justification.

4. **Ablation: with vs without knowledge harness** — re-run strict mode with system prompt stripped to test how much the empirical findings (CLAUDE.md content) contribute to the 10/10 score.

5. **Cross-model comparison** — run same eval with Claude Opus 4.6 and GPT-4 for portability claim.

## Files

- Run 1 results: `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/eval_run1_interactive/`
- Run 2 results: `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/eval_run2_strict/`
- Tier 1 scores: `/hpc/scratch/.../eval_run2_strict/tier1_scores.csv`
- Per-target plans: `target_NN/plan_result.json` in each run directory
- Eval scripts: `agenticCRE-eval-run/scripts/evaluation/`
