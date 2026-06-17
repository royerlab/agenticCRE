# AgenticCRE Master Priority Plan

Generated: 2026-05-02. **Updated: 2026-05-04** (PI feedback round 2).

> Single source of truth. Supersedes the rev 0 (`../archive/superseded-plans/workstream-priority-2026-05-02.md`)
> and rev 1 (`../archive/superseded-plans/workstream-priority-2026-05-02-rev1.md`) drafts (archived 2026-06).
>
> Re-framed around **verifiable milestone gates** rather than calendar days,
> because most implementation will run through AI coding agents (Claude Code,
> Pi Agent with GPT 5.5 / Claude Opus 4.7). Wall-clock estimates are kept as a
> sanity check, but the gating signal is "did the verification check pass",
> not "is it Wednesday".

## Updates 2026-05-04 — PI feedback round 2

The goal narrowed: **get to a working zebrafish prototype (M6) as fast as
possible**, defer everything else, and separate development from evaluation.

Key changes from rev 1:

1. **No worktree or branch deletions.** Replace deletions with a living
   tracking doc: `docs/strategy/worktree-tracking.md`. Worktrees/branches
   stay on disk; their status (ACTIVE / EXPLORATORY / PARKED / DONE) is
   updated as work progresses.
2. **M1 (skill matcher) is deprioritized.** Implement the *idea* — "free-text
   query inherits a validated workflow recipe" — via the **simplest possible
   mechanism**: enrich the orchestrator system prompt with inline workflow
   patterns (M1'). Defer the full `SkillRegistry` infrastructure and the
   recall benchmark.
3. **Development and evaluation are separated.** No recall benchmarks gate
   any merge. M5 polishes skills as documentation; M7/M8 evaluation runs
   later, against an independently acquired benchmark/questionnaire.
4. **M6 is the primary goal — zebrafish only.** Mouse/human enhancer design
   is reclassified as **EXPLORATORY**, owned by a colleague, in a separate
   worktree (`agenticCRE-support-mammalian` already exists), not on the
   v1 critical path.
5. **Figure 3C ablation removed** (was already a stretch).
6. **No mechanical deletions in Appendix A.** Replaced with worktree
   tracking doc creation + status updates.

## Updates 2026-05-04 — PI feedback round 3 (reasoning vs. recipes)

Key insight from PI: **the evaluation goal is to grade the LLM's reasoning
about tool selection** — biologist colleagues will read traces and judge
whether Opus 4.7 thinks like a domain expert. Pre-baked recipes (M1' as
originally scoped) would turn the trace into recipe execution, defeating
the evaluation.

Key changes from round 2:

1. **M1' (recipe injection) is dropped.** It would bias the agent toward
   pre-written tool sequences, making the reasoning trace meaningless for
   evaluation.
2. **M1-domain replaces M1'.** Enrich the orchestrator prompt with **domain
   knowledge** — facts and constraints drawn from existing benchmark docs —
   not tool sequences. The agent reasons about tool choice from facts +
   tool descriptions; it does not pattern-match against a recipe.
3. **Trim the existing recipe-y `## Standard Workflow` section** in
   `get_orchestrator_prompt_for_sdk()`. Replace numbered tool prescriptions
   ("call `decima_filter_tasks`, then call `decima_optimize`") with
   structural guidance only ("clarify → plan → execute → validate →
   synthesize"). Specific tool names live in tool descriptions, not in the
   workflow.
4. **M2 strengthened to require a `reasoning` field per tool call.** The
   observation log captures the LLM's rationale immediately preceding each
   tool call — the substrate for biologist evaluation.
5. **Distinction enforced throughout: knowledge ≠ recipes.** Domain facts
   ("log-gap is empirically best for lightsheet imaging") give the agent
   things to reason *about*. Recipes ("for MHB, call X then Y") give the
   agent answers to recite.

New critical path (rounds 2 + 3):

```
M0 → M2 (with reasoning capture) → M4 → M3 → M6
        ↓
        └── M1-domain  (orchestrator prompt: knowledge + trimmed workflow;
                          parallel, not blocking)
```

M5 (skills polish), M7 (Eval 1), M8 (reproducibility), M9 (manuscript) are
all **post-prototype**. They are still in the roadmap below for context,
but they do not gate the v1 prototype.

---

## 1. Decisions baked in (from PI)

These are settled and should not be re-litigated:

1. **Submission target:** Nature Methods Brief Communications. **No hard
   deadline**, but aim for ~2 weeks of agent work + ~2 weeks of writing.
2. **PR #101** (`peaks-parts-list`) is **merged**. Worktree → archive.
3. **`census-de-tools-v2`** local branch — leave for now, decide later.
4. **AutoDesign** — supplementary figure later, no salvage work for v1.
5. **Cross-oracle scope** — **Decima only** for v1. Borzoi-human / mouse =
   post-v1.
6. **Wet-lab feedback** — same paper, post-v1.
7. **Implementation labour** — primarily AI coding agents (Claude Code,
   Pi Agent). Plan around verifiable success/failure rather than calendar.

---

## 2. Strategic posture (one paragraph)

AgenticCRE's architectural strengths — Claude Agent SDK + MCP + SLURM + typed
results + benchmark-grounded design defaults — are already ahead of any of the
example agents (Virtual Lab, CellVoyager, SpatialAgent, PaperQA2) for
regulatory-sequence design specifically. The remaining gap is **substrate
around the loop**: skill matching, observation log, synthesis subagents, QC
framework. Closing that gap is the entire MVP. **Keep Claude Agent SDK + MCP**
as the orchestration layer — do not migrate to LangGraph. Treat AutoDesign,
gReLU/Borzoi cross-oracle, campaign DB, GUI, and wet-lab loop as **explicitly
deferred**.

---

## 3. Minimum Viable Paper Product

```
A user types one free-text query. AgenticCRE auto-matches a workflow
template, clarifies, plans, runs Decima ISM on H200, evaluates with QC +
motif + Polygraph OOD, and produces a paper-ready design report and an
adversarial verification report.

Three figures, ≤3,000 words, ≤30 references:
  Figure 1 — architecture + canonical interaction
  Figure 2 — objective-function benchmark (already done; just polish)
  Figure 3 — agent decision quality
              Panel A — plan quality vs expert (Eval 1, framework merged in #89)
              Panel B — reproducibility across N runs of same prompt
              Panel C — ablation (stretch): skill matcher on/off
```

### v1 prototype acceptance criteria (the gate)

The v1 zebrafish prototype is "done" when **all 6** are true:

| # | Criterion | Verified by |
|---|---|---|
| 1 | One canonical free-text prompt produces a clean E2E run on H200 for **zebrafish** | M6 |
| 2 | Run auto-produces: trajectory CSVs, FASTA, motif report, Polygraph OOD report, `design_report.md`, `verification_report.md` | M3 + M6 |
| 3 | Observation log with full args/results recorded for every tool call | M2 |
| 4 | **Reasoning sentence captured for every tool call** in the observation log | M2 |
| 5 | **Orchestrator prompt has a domain-knowledge section AND no recipe-style tool prescriptions in `Standard Workflow`** | M1-domain |
| 6 | Worktree tracking doc reflects current state | M0 |

Deferred (still in roadmap, post-prototype):

| # | Criterion | Verified by | When |
|---|---|---|---|
| 7 | Top-6 skills polished with sample outputs | M5 | Post-prototype |
| 8 | Eval 1 plan-quality on ≥10 targets (independent benchmark) | M7 | After biologist colleagues curate questionnaire |
| 9 | Reproducibility study | M8 | Post-prototype |
| 10 | Paper draft + 3 figures | M9 | After M6 + iteration |

Explicitly **not** doing for v1:

- ~~M1' inline workflow recipes~~ — would defeat reasoning evaluation
- ~~SkillRegistry infrastructure~~ — same reason
- Anything that prescribes tool sequences to the agent

---

## 4. Workstream priority — forced ranking

> **2026-05-04 update:** No worktree or branch deletions. Categorize and
> track in `docs/strategy/worktree-tracking.md`. The doc is the source of
> truth for current status; this section is the **policy** that drives it.

Decision codes (used in the tracking doc too):

| Code | Meaning |
|---|---|
| **ACTIVE** | Being worked on this cycle. |
| **EXPLORATORY** | A colleague's side investigation; may or may not feed v1 critical path. |
| **PARKED** | Has unique value but no active work this cycle. Resume notes required. |
| **DONE** | PR merged into `origin/main`; worktree retained for reference. |
| **STALE** | No activity in >30 days, no clear plan; review at next sync. |

### 4.1 Worktrees (14 currently — categorize, do not delete)

Full, continuously-updated state lives in
`docs/strategy/worktree-tracking.md`. The table below is the snapshot at
2026-05-04 plus the policy decision per worktree.

| Workstream | Branch | Status | Action |
|---|---|---|---|
| `agenticCRE-main` (new) | `main` | **ACTIVE** | Create as fresh worktree off `origin/main`; primary dev surface |
| `agenticCRE` (current) | `feat/agent-stream-repl-logdir` | **PARKED** | Commit and push the REPL feature; do not delete |
| `manuscript-drafts` | `manuscript-drafts` | **ACTIVE (slow burn)** | Continuous commits to `docs/manuscript/`; do not merge to main |
| `agent-architecture-design` | `agent-architecture-design` | **PARKED** | Substrate ideas live here. We will *port the ideas* (M2, M3, M1') into clean small PRs from `agenticCRE-main`, not rebase this branch. Worktree stays as a reference. |
| `auto-design` | `wip/v9-archive` | **PARKED** | Supplementary figure later. No work this cycle. |
| `ISM-design-daniocell` | `ISM-design-daniocell` | **PARKED** | Resume note added to tracking doc. |
| `support-mammalian` | `support-mammalian` | **EXPLORATORY** | Owner: colleague. Mouse/human via gReLU/Borzoi. Off the v1 critical path. |
| `peaks-parts-list` | `peaks-parts-list` | **DONE** | PR #101 merged. Worktree kept for reference. |
| `census` | `census-integration` | **DONE** | PR #91 merged. Reference. |
| `census-de` | `census-de-tools` | **DONE** | PR #92 merged. Reference. |
| `docs-update` | `docs/mammalian-census-claude-md` | **DONE** | PR #95 merged. Reference. |
| `polygraph` | `polygraph` | **DONE** | PR #88 merged. Reference. |
| `design-seq-examples` | `design-seq-examples` | **DONE** | PR #86 merged. Reference. |
| `seed-exploration` | `seed-exploration-pareto` | **DONE** | PR #87 merged. Reference. |
| `eval-plan-quality` | `eval-plan-quality` | **DONE** | PR #89 merged. Framework available on main; resurface for M7. |

### 4.2 Local-only branches without worktrees

No deletions. All retained for reference. Tracking doc records status.

| Branch | PR | Status |
|---|---|---|
| `auto-design` | #82 merged, upstream gone | **DONE** (reference only) |
| `census-de-tools-v2` | none | **PARKED** (PI decision; revisit later) |
| `chore/consolidate-ci-tooling` | #84 merged | **DONE** |
| `feat/motif-scan-plots` | #93 merged | **DONE** |
| `feat/motif-scan-tool` | #81 merged | **DONE** |
| `feat/tf-dense-regions` | #94 merged | **DONE** |
| `fix/slurm-unique-job-dirs` | #85 merged | **DONE** |
| `manual-run` | #46 merged | **DONE** |
| `seed-seq-init` | #18 merged, upstream gone | **DONE** |

### 4.3 Worktree layout after M0 (no removals)

All 14 worktrees stay on disk. Their **status** changes, captured in the
tracking doc. M0 is about *categorization*, not cleanup.

Day-to-day dev focuses on:

```
agenticCRE-main              ACTIVE         (primary dev, fresh off origin/main)
agenticCRE-manuscript-drafts ACTIVE         (paper writing, slow burn)
agenticCRE-support-mammalian EXPLORATORY    (colleague — mouse/human)
```

Everything else is PARKED or DONE; the tracking doc records why each one
is there and how to resume.

---

## 5. Milestone-driven plan

Each milestone has:

- **Scope** — what is in / out
- **Inputs** — prerequisites (other milestones, PI decisions)
- **Pass criteria** — verifiable, testable, automatable
- **Fail criteria** — explicit grounds for declaring not-done
- **Agent-suitable** — work AI coding agents can do unattended
- **Human-only** — work requiring PI judgment
- **Estimate** — agent wall-time + human review time (rough)

> Convention: each milestone should have a corresponding shell verifier
> (`scripts/verify/check_m<N>_<name>.sh`) returning 0 on pass, non-zero on
> fail. The AI agent runs this to know when it's done. Verifiers are
> themselves agent-buildable as part of each milestone.

### Critical path (2026-05-04 round 3)

```
M0  Repo hygiene + tracking doc
 │
 ├─► M2 Observation log + reasoning capture ─┐
 │                                          │
 ├─► M4 QC framework ───────────────────┼─► M3 Synthesis server ──► M6 Zebrafish E2E demo
 │                                          │                                  │
 └─► M1-domain  Domain knowledge in prompt ┘                                  │
     + trim recipe-y "Standard Workflow"                                       ▼
     (parallel, not blocking)                                            [v1 PROTOTYPE]
                                                                                │
                                                                manual iteration / QA
                                                                                │
             ┌───────────────────────────────────────────────────────────────┘
             ▼
         (deferred, run independently with curated benchmarks)
         M5  skills polish (documentation only)
         M7  Eval 1 plan quality   ←  graded on reasoning traces from M2
         M8  reproducibility study
         M9  manuscript
```

M6 (zebrafish prototype) is the v1 finish line. Everything to the right of
it is post-prototype iteration and evaluation. Note that M7 evaluation
depends on M2's reasoning capture — biologists grade the traces.

---

### M0 — Repo hygiene + worktree tracking doc

**Scope (in):** create fresh `agenticCRE-main` worktree off `origin/main`;
preserve analysis + strategy docs as a small PR; create and populate
`docs/strategy/worktree-tracking.md` (the living tracking doc); commit any
uncommitted scientific work in the current `agenticCRE` worktree onto its
own branch so nothing is lost.

**Scope (out):** any worktree removal; any branch deletion; any code
changes.

**Inputs:** PI confirmation that Section 4 decisions are correct.

**Pass criteria (run all):**

```bash
# 1. agenticCRE-main worktree exists and is on main
test -d ../agenticCRE-main
[ "$(git -C ../agenticCRE-main rev-parse --abbrev-ref HEAD)" = "main" ]

# 2. Analysis + strategy docs preserved on a branch off origin/main
git -C ../agenticCRE-main log --oneline --all \
  | grep -q 'preserve.*analysis'

# 3. Worktree tracking doc exists and lists every current worktree
test -s ../agenticCRE-main/docs/strategy/worktree-tracking.md
for wt in agenticCRE-main agenticCRE manuscript-drafts \
          agent-architecture-design auto-design ISM-design-daniocell \
          support-mammalian peaks-parts-list census census-de \
          docs-update polygraph design-seq-examples seed-exploration \
          eval-plan-quality; do
  grep -q "$wt" ../agenticCRE-main/docs/strategy/worktree-tracking.md \
    || { echo "missing in tracking doc: $wt"; exit 1; }
done

# 4. Current worktree's uncommitted work is captured on a branch
#    (no silent loss; safe to switch dev surfaces)
[ -z "$(git -C ../agenticCRE status --porcelain)" ] || \
  git -C ../agenticCRE log -1 --format=%s | grep -q "feat/agent-stream-repl-logdir"
```

**Fail criteria:** any of the above checks returns non-zero; any worktree
or branch is missing from the tracking doc; any uncommitted scientific
work lost.

**Agent-suitable:**
- create the new main worktree
- write the tracking doc by enumerating `git worktree list` and
  `git for-each-ref refs/heads/`
- stage analysis docs into a PR off origin/main
- write a small verifier script

**Human-only:**
- approve the analysis-preservation PR
- confirm no scientific work is at risk before switching dev surfaces

**Estimate:** 30 min agent + 15 min PI review.

---

### M1-domain — Domain knowledge enrichment (no recipes)

> **2026-05-04 round 3 update:** Replaces M1' (which would have inlined
> recipes). The evaluation goal demands genuine reasoning, so the prompt
> must give the agent **knowledge to reason about**, not **answers to
> recite**. This milestone has two halves: add a domain-knowledge section,
> and trim recipe-style content out of the existing `Standard Workflow`.

**Scope (in) — part A: add domain knowledge to the prompt.**

Add a `## Regulatory sequence design context` block to
`get_orchestrator_prompt_for_sdk()` (or, cleaner, a new constant in
`src/agenticcre/sdk/prompts.py` that the function composes). Required
facts, all sourced from existing benchmark/research docs on `origin/main`:

| Fact | Source |
|---|---|
| Decima predicts expression across 304 cell types × developmental timepoints; standard element length 200bp; input window 524kb | `docs/architecture/sdk-architecture.md` + `CLAUDE.md` |
| log-gap (`log(T+ε) - log(B+ε)`) is the empirically-validated default objective for **lightsheet imaging** — cleanest per-celltype profile (4/24 off-targets >50% of target on MHB) | `docs/research/MHB-benchmark.md` |
| CODA-style bent objectives collapsed in the many-off-target regime; min-gap variants are too aggressive for greedy ISM | `docs/research/MHB-benchmark.md` |
| ATAC accessibility specificity does **not** transfer to Decima expression specificity (negative result) — motivates expression-model-guided optimization | `docs/design/peak-seed-analysis.md` |
| Polygraph OOD scoring distinguishes high-model-score sequences that resemble natural regulatory DNA from those exploiting model extrapolation | `docs/design/polygraph-ood-analysis.md` |
| Per-celltype evaluation principle: aggregate gap/ratio metrics can be deeply misleading; always inspect per-celltype profile | `docs/lessons/objective-function-evaluation-protocol.md` |
| Insertion site catalog: MHB chr4 default, pIGLET14a (chr14:32826253), pIGLET24b (chr24:26386749) | `CLAUDE.md` Construct Registry |
| Standard fluorescent protein cargos available via `fp_name` parameter | `CLAUDE.md` Construct Registry |

Each fact must include a citation back to the source doc so reviewers can
trace claims.

**Scope (in) — part B: trim recipe-y content from `## Standard Workflow`.**

The current section in `get_orchestrator_prompt_for_sdk()` reads
(approximately):

```text
### For Design Tasks
1. Resolve ambiguity with AskUserQuestion
2. Call `decima_filter_tasks` to verify cell type and get task counts
3. Present design plan for user confirmation
4. Delegate to design-specialist for optimization
5. Delegate to analysis-specialist for motif interpretation
6. Delegate to validation-specialist for QC
7. Synthesize results and present to user
```

Replace with **structural guidance only** — no specific MCP tool names in
numbered steps:

```text
### For Design Tasks (structural pattern, not a prescription)
1. **Clarify** any ambiguity in the request (target celltype, timepoint,
   construct context). Use AskUserQuestion when stakes are high.
2. **Plan**: reason through which tools serve the goal, in what order, and
   why. Cite the domain context above when picking objectives or seeds.
   Present the plan for user confirmation when stakes are high.
3. **Execute**: call tools with explicit reasoning at each step. Capture
   *why* this tool, *why* now, *what you expect*.
4. **Validate**: verify outputs against expectations before proceeding.
   Re-evaluate the plan if a step fails or surprises you.
5. **Synthesize**: produce the final design + verification reports.
```

Specific tool names belong in the tool descriptions (already provided by
MCP), not in the workflow.

**Scope (out):**
- Pre-baked tool sequences ("call X, then Y, then Z")
- Recipe matching ("if user says X, do Y")
- New scientific claims — use facts already established on main
- `SkillRegistry` infrastructure or recall benchmarks

**Inputs:** M0 complete. Existing benchmark docs already on `origin/main`.

**Pass criteria:**

```bash
# 1. Domain knowledge section is present with required facts
python -c "
from agenticcre.sdk_agents import get_orchestrator_prompt_for_sdk
p = get_orchestrator_prompt_for_sdk('zebrafish')

assert any(h in p for h in [
    '## Regulatory sequence design context',
    '## Domain Knowledge',
    '## Domain knowledge',
]), 'missing domain knowledge section'

required_facts = ['log_gap', 'lightsheet', '200bp', 'Polygraph', 'ATAC',
                  'pIGLET14a', 'MHB', '524kb']
missing = [f for f in required_facts if f not in p]
assert not missing, f'missing facts: {missing}'

assert any(s in p for s in ['MHB-benchmark', 'peak-seed-analysis',
                            'polygraph-ood-analysis',
                            'objective-function-evaluation-protocol']
                          ), 'missing source citations'
"

# 2. Standard Workflow section trimmed: numbered steps must NOT name MCP tools
python -c "
import re
from agenticcre.sdk_agents import get_orchestrator_prompt_for_sdk
p = get_orchestrator_prompt_for_sdk('zebrafish')

m = re.search(r'## Standard Workflow.*?(?=\n## |\Z)', p, re.DOTALL)
assert m, 'standard workflow section missing'
workflow = m.group(0)

# Heuristic: no numbered step line should name a specific MCP tool
bad = re.findall(
    r'^\s*\d+\.[^\n]*?(decima_\w+|jaspar_\w+|coda_\w+|polygraph_\w+|ledidi_\w+|tfmodisco_\w+)',
    workflow, re.M)
assert not bad, f'workflow still prescribes specific tools: {bad[:3]}'
"

# 3. Existing tests still pass
pytest tests/unit/test_sdk_agents.py -q
```

**Fail criteria:** any required fact missing; specific tool names still
appear in numbered workflow steps; existing tests regress.

**Agent-suitable:**
- Drafting the domain knowledge section by extracting facts from existing
  benchmark docs (no new science required)
- Trimming the Standard Workflow section
- Building the verifier script

**Human-only:**
- Approve the wording (these are scientific claims)
- Confirm no important fact is missing
- After M6, spot-check a sample reasoning trace to confirm the agent
  *reasons* rather than recites

**Estimate:** 1–2h agent + 30 min PI review.

**Why this is on the critical path (in parallel with M2/M4):** without
domain context, the agent has no basis to pick log-gap over simple-gap,
no reason to validate with Polygraph, no awareness of the ATAC negative
result. The reasoning trace would be impoverished. M1-domain gives the
agent things to reason *about*; M2 captures that reasoning.

---

### M2 — Observation log + reasoning capture (PR-B)

> **2026-05-04 round 3 update:** Strengthened to explicitly require a
> `reasoning` field per tool call. This is the substrate for biologist
> evaluation in M7. If the field is missing or empty, the trace cannot be
> graded.

**Scope (in):** extend `FileLoggingHooks` to emit `observation_log.jsonl`
with one structured record per tool call:

```json
{
  "step": 1,
  "timestamp": "2026-05-04T12:34:56",
  "tool": "decima_filter_tasks",
  "args_summary": "celltype=midbrain_hindbrain_boundary, timepoint=16hpf",
  "result_summary": "target_count=3, target_tasks=[12,45,78]",
  "reasoning": "User asked for MHB at 16hpf. Before optimizing, I need to
               verify this celltype exists in Decima and get its task
               indices. decima_filter_tasks is the lookup that returns
               both pieces of information.",
  "risk_tier": "LOW",
  "success": true,
  "duration_s": 0.4,
  "artifacts": []
}
```

The `reasoning` field captures the LLM's textual rationale immediately
preceding the tool call — extract from `AssistantMessage.content` `TextBlock`
entries that appear between the previous `ToolResultBlock` and the current
`ToolUseBlock`. This is already partially captured by
`ReasoningCaptureHooks._extract_reasoning_for_tool_call()` in the existing
code — the new requirement is to make it a first-class log field and
enforce non-empty for HIGH-risk tools.

Backfill via `rebuild_from_tool_calls()` if hook IPC fails (the existing
fallback path).

**Scope (out):** changes to `tool_calls.jsonl` schema (keep as-is for
backward compat); UI/viewer consumption (M3 will read it); semantic
quality grading of reasoning text (that's M7).

**Inputs:** M0 complete.

**Pass criteria:**

```bash
# 1. Tests pass
pytest tests/unit/test_observation_log.py -q

# 2. A mock agent run produces a non-empty observation_log.jsonl
python scripts/verify/run_mock_agent.py --log-dir /tmp/m2_test
test -s /tmp/m2_test/observation_log.jsonl

# 3. Every line is valid JSON with required fields
python -c "
import json
with open('/tmp/m2_test/observation_log.jsonl') as f:
    for line in f:
        rec = json.loads(line)
        for k in ('step','timestamp','tool','reasoning','risk_tier',
                  'success','duration_s'):
            assert k in rec, f'missing field: {k}'
"

# 4. HIGH-risk tool calls (decima_optimize, ledidi_optimize, etc.) must
#    have non-empty reasoning. LOW-risk lookups can be empty.
python -c "
import json
HIGH = {'decima_optimize','similarity_optimize','multi_init_optimize',
        'coda_optimize','ledidi_edit','ledidi_optimize'}
for line in open('/tmp/m2_test/observation_log.jsonl'):
    rec = json.loads(line)
    if rec['tool'] in HIGH:
        assert rec.get('reasoning'), \
            f'HIGH-risk tool {rec[\"tool\"]} has empty reasoning'
"

# 5. rebuild_from_tool_calls() produces equivalent output when run on
#    a tool_calls.jsonl from a query() one-shot run
pytest tests/unit/test_observation_log.py::test_rebuild_equivalence -q
```

**Fail criteria:** any required field missing from any record; HIGH-risk
tool calls with empty reasoning; rebuild path drops records.

**Agent-suitable:** all of it.

**Human-only:** approve PR; spot-check a real M6 trace later to confirm
reasoning fields are biologically substantive, not boilerplate.

**Estimate:** 1–2h agent + 20 min PI review.

---

### M3 — Synthesis server (PR-C)

**Scope (in):** `src/agenticcre/mcp/synthesis_server.py` with two MCP tools:
`report_subagent` (writes `design_report.md`) and `verification_subagent`
(returns `ACCEPT|REVISE|MAJOR_REVISION` with rationale). Wire into
`get_stdio_mcp_configs()`.

**Scope (out):** vision LLM figure interpretation (post-v1); web/literature
retrieval (post-v1).

**Inputs:** M2 complete (synthesis reads observation log).

**Pass criteria:**

```bash
# 1. MCP server registers
python -c "
from agenticcre.mcp import get_stdio_mcp_configs
cfg = get_stdio_mcp_configs()
assert 'synthesis' in cfg
"

# 2. Tests pass
pytest tests/unit/test_synthesis_server.py -q

# 3. Given a real fixture trajectory (we have several), report_subagent
#    produces design_report.md with required sections
python scripts/verify/run_report_subagent.py \
  --trajectory tests/fixtures/sample_trajectory.csv \
  --observation-log tests/fixtures/sample_observation_log.jsonl \
  --out /tmp/m3_report.md

for section in 'Executive Summary' 'Methods' 'Results' 'Motifs' 'QC'; do
  grep -q "$section" /tmp/m3_report.md || exit 1
done

# 4. verification_subagent on the same fixture returns one of the 3 verdicts
python scripts/verify/run_verification_subagent.py \
  --report /tmp/m3_report.md > /tmp/m3_verdict.json
python -c "
import json
v = json.load(open('/tmp/m3_verdict.json'))
assert v['verdict'] in ('ACCEPT','REVISE','MAJOR_REVISION')
assert v.get('rationale')
"
```

**Fail criteria:** any required section missing from `design_report.md`;
verification verdict not one of the 3 allowed values.

**Agent-suitable:** all of it. The report template is a markdown file with
placeholders; the agent fills it from the observation log + artifacts.

**Human-only:** approve PR; spot-check that the generated `design_report.md`
on the canonical demo (M6) reads as paper-ready.

**Estimate:** 4-6h agent + 1h PI review.

---

### M4 — QC framework

**Scope (in):** `src/agenticcre/sdk/qc.py` defining `CREQualityReport`
dataclass with composite score; threshold defaults derived from existing
benchmarks (log-gap thresholds from `MHB-benchmark.md`, naturalness from
Polygraph PR #88, GC/homopolymer/repeat heuristics). Wire into
`validation-specialist` and `report_subagent`.

**Scope (out):** synthesis-complexity scoring (post-v1); motif-preservation
scoring (post-v1; use simple presence/absence for now).

**Inputs:** M0; benefits from M3 to be wired into the report.

**Pass criteria:**

```bash
# 1. Tests pass
pytest tests/unit/test_qc.py -q

# 2. Schema check: every required field present
python -c "
from agenticcre.sdk.qc import CREQualityReport, compute_qc
r = compute_qc(
    sequence='A'*200,
    target_mean=1.5, background_mean=0.5,
    naturalness=0.6,
    motif_hits=['Sox','TCF'],
)
required = ('overall_status','composite_score','metrics','blocking_issues','recommendations')
for k in required:
    assert hasattr(r, k), f'missing {k}'
assert 0.0 <= r.composite_score <= 1.0
assert r.overall_status in ('PASS','WARN','FAIL')
"

# 3. validation-specialist actually consumes QC output
pytest tests/unit/test_sdk_agents.py::test_validation_specialist_uses_qc -q

# 4. design_report.md from M3 includes a QC table when input has QC data
grep -q '## Quality Control' /tmp/m3_report.md
```

**Fail criteria:** any required field missing; composite score out of [0,1];
QC table missing from canonical report.

**Agent-suitable:** all of it.

**Human-only:** confirm threshold defaults match scientific judgment;
approve weighting in composite score; approve PR.

**Estimate:** 3-4h agent + 1h PI review (mostly threshold sanity check).

---

### M5 — Skills polish (post-prototype, documentation only)

> **2026-05-04 update:** Demoted to post-prototype. Recall benchmark gate
> removed — that's an evaluation artifact, not a development gate.

**Scope (in):** for the **6 prototype-path skills** — `cre-design`,
`decima-optimize`, `decima-list-celltypes`, `jaspar-scan`, `polygraph-score`,
`sequence-validation` — add to frontmatter:

```yaml
related_skills: [list, of, sibling, skill, names]
next_steps:
  - condition or follow-on action
sample_outputs: ./samples/<skill>-output.json
```

Plus a 2-3 paragraph "Sample Output + Interpretation" section at the bottom
of each `SKILL.md`.

**Scope (out):** the remaining 15 skills (later unless trivial); recall
benchmark (run independently as M5-eval if needed); `triggers:` field
(skipped because no skill matcher consumes it in v1).

**Inputs:** M6 complete (so we know what the canonical run actually
produces and can write accurate sample outputs).

**Pass criteria:**

```bash
# 1. All 6 skills have required frontmatter
for skill in cre-design decima-optimize decima-list-celltypes \
             jaspar-scan polygraph-score sequence-validation; do
  python scripts/verify/check_skill_frontmatter.py "skills/$skill/SKILL.md"
done

# 2. Each skill has a sample-outputs file
for skill in cre-design decima-optimize decima-list-celltypes \
             jaspar-scan polygraph-score sequence-validation; do
  test -f "skills/$skill/samples/output.json" || \
  test -f "skills/$skill/samples/output.md"
done
```

**Fail criteria:** any of the 6 skills missing required frontmatter or
sample outputs.

**Agent-suitable:** writing frontmatter and sample outputs (the latter
directly from the M6 canonical run artifacts).

**Human-only:** spot-check the sample outputs for biological correctness.

**Estimate:** 1-2h agent + 30 min PI review.

---

### M6 — Canonical E2E demo

**Scope (in):** one full agent run with a free-text prompt on H200, all
artifacts saved into `examples/canonical_mhb_3seeds/`. This is the bundle
that becomes Figure 1 source material.

**Scope (out):** anything beyond MHB 16hpf 3 seeds.

**Inputs:** M1-M5 complete.

**Pass criteria:**

```bash
# 1. Bundle directory exists with all expected artifacts
DIR=examples/canonical_mhb_3seeds
test -d "$DIR"
for f in trajectory_seed1.csv trajectory_seed2.csv trajectory_seed3.csv \
         best_design.fasta motif_report.md polygraph_ood_report.md \
         design_report.md verification_report.md observation_log.jsonl \
         tool_calls.jsonl prompt.txt replay.sh; do
  test -s "$DIR/$f" || { echo "missing: $f"; exit 1; }
done

# 2. replay.sh runs without manual edits (smoke test only — replays the
#    *analysis* not the GPU optimization, which uses cached trajectories)
bash "$DIR/replay.sh" --analysis-only --out /tmp/m6_replay
diff -q "$DIR/design_report.md" /tmp/m6_replay/design_report.md

# 3. The prompt in prompt.txt is genuinely free-text (no slash command)
! grep -q '^/' "$DIR/prompt.txt"

# 4. Final QC verdict is at least WARN (not FAIL)
python -c "
import re
content = open('$DIR/design_report.md').read()
m = re.search(r'overall_status:\s*(\w+)', content, re.I)
assert m and m.group(1) in ('PASS','WARN'), m
"

# 5. design_report.md contains specificity, motifs, naturalness, QC,
#    methods, and a reproducibility block
for s in 'Specificity' 'Motifs' 'Naturalness' 'Quality Control' \
         'Methods' 'Reproducibility'; do
  grep -q "$s" "$DIR/design_report.md" || exit 1
done
```

**Fail criteria:** any artifact missing; replay needs hand-editing; final
QC = FAIL; design_report missing required sections.

**Agent-suitable:** building the SLURM submission, packaging artifacts,
writing `replay.sh` and the verifier.

**Human-only:** approve the prompt phrasing (so it's defensibly "free
text"); decide what to do if QC = FAIL (re-run with different seeds /
different objective).

**Estimate:** 1h agent setup + 2-3h GPU runtime (mostly Decima ISM) +
1h PI sanity-check.

---

### M7 — Eval 1 (plan quality, run independently after M6)

> **2026-05-04 update:** Demoted from prototype-gating. Runs **after** M6
> with an independently curated benchmark questionnaire from PI + biologist
> colleagues. Decoupling development from evaluation prevents the eval from
> being self-fulfilling.

**Scope (in):** ≥10 design targets across cell types and timepoints. For
each, capture the agent's plan (oracle, objective, seed strategy) before
launching ISM. Score each plan against the PI's expected prescription on 3
binary axes. Report aggregate accuracy with a 95% CI.

**Scope (out):** evaluating the actual sequences produced (M6 + M8 cover
final-output quality); evaluating clarifying questions (Eval 2 from the
positioning doc, post-v1 if time-constrained).

**Inputs:** M1-M5 complete; PI provides the expert ground-truth
prescriptions.

**Pass criteria:**

```bash
# 1. Results CSV with at least 10 rows
DIR=examples/eval1_plan_quality
test -s "$DIR/results.csv"
python -c "
import csv
n = sum(1 for _ in csv.DictReader(open('$DIR/results.csv')))
assert n >= 10, f'only {n} targets'
"

# 2. Each row scored on 3 axes
python scripts/verify/check_eval1_schema.py "$DIR/results.csv"

# 3. Aggregate accuracy + 95% CI computed and saved
test -s "$DIR/aggregate.json"
python -c "
import json
a = json.load(open('$DIR/aggregate.json'))
for k in ('accuracy_oracle','accuracy_objective','accuracy_seed',
         'ci_low','ci_high','n'):
    assert k in a, k
"

# 4. Figure 3A renderable
test -s "$DIR/figure3A.pdf" || test -s "$DIR/figure3A.png"
```

**Fail criteria:** N<10; missing scores on any axis; no CI.

**Agent-suitable:** target generation (with PI-curated celltype/timepoint
list), running the agent on each target, parsing plans, computing accuracy,
plotting.

**Human-only:**
- the **expert ground-truth table** itself (PI's expected prescription per
  target); this is the gold standard the eval depends on
- the 10+ celltype/timepoint targets (PI must approve)
- approve the Figure 3A panel before locking it for the manuscript

**Estimate:** ~1h agent setup + ~30 min × 10 targets (Claude API + Decima
plan output) ≈ 5h wall-time, parallelizable to ~2h with seed-level
parallelism + 1-2h PI review of ground truth.

---

### M8 — Reproducibility study

**Scope (in):** 10 independent runs of the canonical M6 prompt. For each
run, capture: plan (oracle, objective, seed strategy), final sequence,
final specificity score. Compute: plan-step Jaccard similarity, sequence
pairwise edit distance distribution, specificity variance. Report all 3.

**Scope (out):** runs across multiple targets (single-target is enough for
v1); model-comparison runs (post-v1).

**Inputs:** M6 complete.

**Pass criteria:**

```bash
DIR=examples/reproducibility_canonical
# 1. 10 successful runs
test "$(ls -1 $DIR/run_*.json 2>/dev/null | wc -l)" -eq 10

# 2. Analysis CSV with required columns
python scripts/verify/check_reproducibility.py "$DIR"

# 3. Figure 3B renderable
test -s "$DIR/figure3B.pdf" || test -s "$DIR/figure3B.png"

# 4. Summary stats computed
python -c "
import json
s = json.load(open('$DIR/summary.json'))
for k in ('plan_jaccard_mean','seq_edit_distance_median',
         'specificity_mean','specificity_std'):
    assert k in s, k
"
```

**Fail criteria:** <10 successful runs; any required column missing.

**Agent-suitable:** all of it. Submit as 10 independent SLURM jobs (or 5
parallel × 2 sequential) using `decima_optimize_seeds` with different
random initializers.

**Human-only:** decide whether high variance (if observed) is a finding to
report or a bug to fix; approve Figure 3B.

**Estimate:** ~30 min agent setup + 10× canonical run (with parallelism, 4-6h
GPU wall-time) + 1h analysis + 1h PI review.

---

### M9 — Manuscript

**Scope (in):** `docs/manuscript/main.md` (Brief Communications format,
≤3,000 words main text, ≤30 references); 3 figures placed in
`docs/manuscript/figures/`; supplementary skeleton with placeholders for
AutoDesign, cross-oracle, ISM-DanioCell.

**Scope (out):** copy-editing pass beyond first draft; submission system
formatting (LaTeX/Word target picked at submission time).

**Inputs:** M6, M7, M8 complete.

**Pass criteria:**

```bash
# 1. Manuscript file structure
test -s docs/manuscript/main.md
test -d docs/manuscript/figures
ls docs/manuscript/figures/figure[1-3].* >/dev/null 2>&1

# 2. All required sections
for s in '# Title' '# Abstract' '# Introduction' '# Methods' '# Results' \
         '# Discussion' '# References'; do
  grep -q "$s" docs/manuscript/main.md || exit 1
done

# 3. Word count ≤ 3,000 (main text only, excluding refs/captions)
python scripts/verify/wordcount.py docs/manuscript/main.md --max 3000

# 4. References resolve
python scripts/verify/check_refs.py docs/manuscript/main.md
```

**Fail criteria:** any section empty; word count over; broken references.

**Agent-suitable:** drafting Methods (which is mostly mechanical from the
codebase), drafting Results (which follow directly from M6/M7/M8), figure
captions, reference compilation.

**Human-only:**
- Title, Abstract, Introduction, Discussion (these are scientific
  positioning calls)
- senior advisor review
- final scientific accuracy pass
- author list and acknowledgments

**Estimate:** 4-8h agent draft + 4-8h PI revision + 1-2h advisor pass.

---

## 6. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Substrate rebase blows up against merged motif/census/grelu changes | **Medium** | **High** | Substrate is mostly *new files* (`skills_loader.py`, `synthesis_server.py`, observation-log additions). Cherry-pick fallback if rebase fails. |
| Skill matcher misroutes free-text queries | Medium | Medium | M5 explicitly verifies recall ≥80% on a 10-query benchmark. PI owns the benchmark queries. |
| QC threshold defaults are too strict (everything FAILs) or too loose (everything PASSes) | Medium | Medium | M4 calibration round on the canonical demo + 2 alternative targets before locking. |
| E2E canonical run fails on H200 | Low | High | Decima zebrafish is the most-tested path. PR #50 fixed result extraction. Backup celltype: adaxial. |
| Eval 1 reveals plan quality is mediocre | Medium | High | This is itself a finding, not a failure. Report honestly with caveats; ablation in M5/M3C may explain. Worst case, deepen M5 polish and re-run. |
| Reproducibility study reveals high variance | Medium | Medium | Variance is reportable. If extreme, lower temperature, add seed-control, or document as a known limitation. |
| AI agent loops on a milestone without converging | Medium | Medium | The verifier scripts are the convergence signal. If a milestone fails verification 3 times, escalate to PI. |
| Hook IPC bugs resurface | Low | Medium | `rebuild_from_tool_calls()` fallback already exists (PR #50 lessons). |
| PI bandwidth for ground-truth labels (M7) | Medium | High | M7 needs PI judgment on the 10+ targets; book this time early. |

---

## 7. Stop list

These have real upside but are explicitly **not in v1**:

- ❌ Migrate to LangGraph or LangChain
- ❌ Build Streamlit GUI
- ❌ Campaign run database
- ❌ Active-learning / wet-lab feedback loop
- ❌ New model backends (Enformer, AlphaGenome)
- ❌ Borzoi cross-oracle / gReLU smoke test on H200
- ❌ AutoDesign V9 postmortem + supplementary figure (revisit week 5+)
- ❌ ISM-DanioCell cross-atlas
- ❌ Vision-LLM figure interpretation
- ❌ Full multi-LLM backend reactivation
- ❌ Refactor SDK / MCP / SLURM layer

Each is tracked in `docs/strategy/agenticcre-competitive-roadmap-2026-05-02.md`
under P1 / P2.

---

## 8. PI decision queue

After the 2026-05-04 simplification, only these remain on the PI's plate.
Most are post-prototype.

**Pre-M6 (none required to start the prototype):**
- (nothing strictly blocking — just kick off M0 → M2/M4 → M3 → M6)

**Post-M6 (start collecting now in parallel; do not block prototype):**

1. **Eval 1 ground-truth questionnaire** — PI + biologist colleagues curate
   ≥10 targets and prescribe expected oracle / objective / seed strategy.
   Required before M7.
2. **Co-authors and acknowledgments** — needed by M9.
3. **Public GitHub repo state at submission** — strip private docs?
   Squash experimental branches in a release tag?
4. **bioRxiv preprint timing** relative to Nature Methods submission.

**Removed from the queue:**
- ~~10 benchmark queries for skill matcher~~ — not needed; M1' is a prompt
  edit, no benchmark.
- ~~Figure 3C ablation target~~ — dropped per PI decision.

Everything else is on the TPM (this doc) and on the AI agents.

---

## 9. RACI snapshot

| Activity | Responsible | Accountable | Consulted | Informed |
|---|---|---|---|---|
| M0 cleanup | AI agent | PI | — | team |
| M1-M3 substrate | AI agent | PI | TPM (this doc) | team |
| M4 QC framework | AI agent | PI | TPM | team |
| M5 skills polish | AI agent | PI | — | — |
| M6 E2E demo | AI agent | PI | — | team |
| M7 Eval 1 | AI agent | PI | domain reviewer (PI) | team |
| M8 reproducibility | AI agent | PI | — | team |
| M9 manuscript | AI agent (drafts) + PI (revision) | PI | senior advisor | — |

---

## 10. Submission strategy (sketch)

- **Internal advisor review** at end of M9 first draft.
- **bioRxiv preprint** simultaneous with submission, unless advisor
  recommends otherwise.
- **Code release**: GitHub repository with the canonical demo bundle
  (`examples/canonical_mhb_3seeds/`) and a one-page README pointing to it.
  The example acts as the "Try it yourself" entry point that example agents
  like CellVoyager and SpatialAgent provide via demos.
- **Data release**: trajectory CSVs, eval CSVs, reproducibility CSVs all
  in the GitHub repo; large model checkpoints stay on HPC scratch.

---

## 11. One-paragraph summary (2026-05-04 round 3)

> Goal: zebrafish E2E prototype (M6) as fast as possible, with reasoning
> traces good enough for biologist colleagues to grade. Critical path:
> **M0 → M2 (with reasoning capture) → M4 → M3 → M6**, with **M1-domain
> (knowledge enrichment + trimmed recipe-y workflow)** in parallel. The
> agent gets *facts to reason about*, not *recipes to execute*. No
> worktree or branch deletions — track status in
> `docs/strategy/worktree-tracking.md`. Mouse/human is **EXPLORATORY** by
> a colleague, not on the v1 path. SkillRegistry infrastructure, recipe
> injection, Eval 1, reproducibility, skills polish, and the manuscript
> are all post-prototype, decoupled from development so evaluation can be
> fair. Stop list unchanged: LangGraph, GUI, campaign DB, wet-lab loop,
> Borzoi cross-oracle, AutoDesign salvage, vision LLMs. Nature Methods
> Brief Communications, no hard deadline.

---

## Appendix A — Mechanical commands for M0 (no deletions)

When you're ready, run these in order. Safe by design — nothing is removed.

```bash
# A.1 Refresh remote tracking
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
git fetch origin --prune

# A.2 Capture any uncommitted scientific work in the current worktree
#     onto its own branch so we never lose it
if [ -n "$(git status --porcelain)" ]; then
  git add -A
  git commit -m "chore: snapshot pre-M0 working state on feat/agent-stream-repl-logdir"
  git push -u origin feat/agent-stream-repl-logdir
fi

# A.3 Create the canonical primary-dev worktree off origin/main
git worktree add ../agenticCRE-main main
cd ../agenticCRE-main

# A.4 Preserve analysis + strategy + parked notes onto a small PR
git checkout -b chore/preserve-analysis-2026-05-02
mkdir -p docs/analysis docs/strategy docs/parked
cp ../agenticCRE/docs/analysis/*-2026-05-02.* docs/analysis/ 2>/dev/null || true
cp ../agenticCRE/docs/strategy/*-2026-05-02*.md docs/strategy/ 2>/dev/null || true

# A.5 Build the worktree tracking doc (the new source of truth)
#     The AI agent populates this from `git worktree list` +
#     `git for-each-ref refs/heads/` + `gh pr list --state all`.
#     Template: docs/strategy/worktree-tracking.md

# A.6 Add resume notes for PARKED worktrees (optional but recommended)
mkdir -p docs/parked
cat > docs/parked/auto-design.md <<'EOF'
# Parked: AutoDesign

Worktree: ../agenticCRE-auto-design  (branch: wip/v9-archive)

V8 (PR #74) achieved log_spec=2.184 (+18% above baseline). V9 underperformed
V8 and is parked. Resume by reviewing docs/auto-design/STATUS.md and
docs/auto-design/v4_design.md. Supplementary figure target.
EOF

cat > docs/parked/ISM-design-daniocell.md <<'EOF'
# Parked: ISM-design-daniocell

Worktree: ../agenticCRE-ISM-design-daniocell  (branch: ISM-design-daniocell)

13 unique commits exploring ISM design against the DanioCell atlas as an
alternative reference set. Not on v1 critical path. Resume by reviewing
the worktree's commit log and the latest session wrap-up note.
EOF

cat > docs/parked/agent-architecture-design.md <<'EOF'
# Parked: agent-architecture-design (substrate ideas)

Worktree: ../agenticCRE-agent-architecture-design
Branch:   agent-architecture-design

Contains a full implementation of:
  - SkillRegistry (src/agenticcre/skills_loader.py)
  - observation log extension to FileLoggingHooks
  - synthesis_server.py with report_subagent + verification_subagent
  - 21 new tests

For v1 we are porting only the SUBSET of ideas that don't bias the
reasoning trace:
  - observation log extension       → ported in M2
  - synthesis server                → ported in M3
  - SkillRegistry / skill matcher   → INTENTIONALLY NOT PORTED for v1.
      Recipes/skill matching would short-circuit the LLM reasoning we want
      biologists to grade. Re-evaluate post-prototype.

M1-domain replaces the original skill-matcher idea with a much smaller
change: enrich the orchestrator prompt with domain *knowledge* (facts,
not tool sequences) and trim the existing recipe-y Standard Workflow.

This worktree stays as a reference. Do not rebase or develop here.
EOF

# A.7 Commit and open PR
git add docs/analysis docs/strategy docs/parked
git commit -m "docs: preserve 2026-05-02 analysis + master priority plan + parked notes"
git push -u origin chore/preserve-analysis-2026-05-02
gh pr create --fill

# A.8 Verify M0
bash scripts/verify/check_m0_repo_hygiene.sh
```

The verifier `scripts/verify/check_m0_repo_hygiene.sh` is an M0 deliverable
built by the AI agent from the pass-criteria block in §M0.

**Nothing is deleted.** Worktrees and branches are kept; their status lives
in `docs/strategy/worktree-tracking.md`.
