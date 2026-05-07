# Review — Role-Based Agent Refactor (companion to `role-based-agent-refactor.md`)

**Reviewer:** Claude Opus 4.7 (1M context), session 2026-05-06
**Plan author:** Yang Joon Kim (handoff doc dated 2026-05-06)
**Verdict:** **Direction is right; phase ordering needs revision; ~3 of 8 phases need scope cuts before they ship.**

This review is anchored in the current state of `agenticCRE-main` (post PR #109, pre PR #111). I read `sdk_agents.py`, `prompts.py`, the existing `REGULATORY_DESIGN_KNOWLEDGE` block, the deprecation policy on `coda_tools.py`, and surveyed call-site density (795 references to `decima_*` / `coda_*` across src/, scripts/, tests/).

---

## 1. What's right (don't relitigate)

1. **The role-based mental model.** Mapping agents to {biologist → ML scientist → comp biologist} cleanly mirrors a real wet-lab project and gives reviewers a Fig. 1 they can read in 10 seconds. Strong narrative win for the manuscript.
2. **Three discrete reports as the audit substrate.** `BiologistReport` + `MLPredictionReport` + `InterpretationReport` is exactly the right shape for biologist evaluation in M7 — typed, parseable, persistable.
3. **Hard-coded clarification block** for the four orchestration questions (organism / celltype+timepoint / experiment / specificity tolerance). This fixes the "agent guesses the objective function" gap that M6.0 exposed.
4. **Skills tree as the pluggability story.** Adding a model is "drop a SKILL.md" rather than "edit five files." Future-proof.
5. **6-PR slicing, each with its own tests, no dependency stacking.** Standard good engineering. Keep this discipline.
6. **Validation-specialist retirement.** That role was always task-typed and ambiguous; folding QC into comp biologist is correct.
7. **Decision recorded: never use "AI scientist" in publication-facing artifacts.** Important framing discipline. Keep `ai-ml-scientist-agent` as a code-internal name only.

---

## 2. Material concerns (in priority order)

### MAJOR-1 — Phase 3 (tool renames) overlaps with an *already-shipped* deprecation; rewrite Phase 3

The handoff plan proposes "merge `coda_predict` into `predict_activity` with `model="coda"`, alias for one release." But `src/agenticcre/sdk/tools/coda_tools.py` is **already marked deprecated** (header, 2026-04-23) and **already skipped from MCP registration**. The current replacement is `grelu_predict(model="mpra-gosai")`, which is wired up in `prompts.py:646`.

So Phase 3 as written:
- Resurrects something the codebase has just buried.
- Doesn't acknowledge the gReLU multi-model path (`borzoi`, `catlas`, `mpra-gosai`).
- Treats Decima as the universal predictor when the codebase already separates Decima (zebrafish) from gReLU (human/mouse).

**Revision**: rewrite Phase 3 with three changes:
1. **Drop coda_* aliasing entirely.** Anyone still calling `coda_*` is reaching into archived code on purpose; that's fine, no shim needed.
2. **`predict_activity` becomes a thin dispatcher** over Decima (zebrafish via `daniodecima` checkpoint) and gReLU (human/mouse, `model="borzoi"|"catlas"|"mpra-gosai"`). Match the existing prompt taxonomy.
3. **Defer the `decima_optimize` → `optimize_sequence` rename until after the paper.** 795 references is a real migration burden. Aliases cover it but the test/script sweep is days of work for cosmetic gain. The role-based architecture works fine with the existing `decima_*` names; nothing in the agent split *requires* the rename. Park it as a post-paper cleanup.

### MAJOR-2 — Phase 5 (`discover_candidates`) violates the M1-domain anti-recipe contract

PR #104 (M1-domain) explicitly trimmed `Standard Workflow` to remove tool sequences from the orchestrator prompt. Reviewers grade the agent on whether it *reasons* through tool selection. A super-tool that internally chains atlas → DE → ATAC → candidates re-introduces exactly the recipe we removed, just hidden inside one MCP call.

This matters because:
- The biologist agent's reasoning trace becomes "called `discover_candidates`" — a single line. Biologists can't grade what they can't see.
- If the chained logic needs to branch (e.g., "no ATAC peaks → fall back to TSS-proximal"), the agent has no role in the decision; it's hardcoded in Python.

**Revision**: drop `discover_candidates` from Phase 5. Replace with:
1. A `biologist/SKILL.md` that documents the workflow pattern (atlas → DE → ATAC|TSS → candidates) as guidance, not as a chained call.
2. Keep the existing 12 discovery primitives. The biologist agent invokes them one-by-one and emits its reasoning between each call. *That's* the substrate for biologist evaluation.

If the worry is "biologist prompt becomes too long," the right fix is a tighter prompt with reasoning patterns, not a hidden recipe. Net code change: zero new MCP tools; 1 new `SKILL.md`.

### MAJOR-3 — AskUserQuestion in `query()` mode breaks the new clarification block (same bug we just fixed)

Phase 1 puts a 4-question `AskUserQuestion` block at the front of the orchestrator workflow. PR #109 just fixed this exact pattern for `DESIGN_PLAN_CONFIRMATION` by adding a `confirm_design_plan: bool = True` flag. The new clarification block needs the same treatment, or M6 SLURM batch runs hang at the first clarification question.

**Revision**: extend the existing flag pattern with a parallel `clarify_at_start: bool = True` (or rename the existing flag to `interactive_user_questions: bool = True` and gate both blocks). When False, the orchestrator falls back to documented defaults (zebrafish, log_gap, balanced, transgenic reporter) and *says so explicitly in its first reasoning turn* — that becomes part of the M7 audit trail.

Add `M6_CLARIFY=0` env var and `--no-clarify` CLI flag in `submit_m6.sh` / `run_canonical_demo.py`, mirroring the existing `M6_CONFIRM` / `--no-confirm` pattern.

### MAJOR-4 — Hooks IPC and reasoning capture across `Task` boundaries

The current `observation_log.jsonl` (M2) records the orchestrator's tool calls. With the role-based refactor, most of the *interesting* reasoning happens inside the three sub-agents — and `Task`-tool sub-agents have their own message stream that the parent's hooks may not see.

If sub-agent reasoning isn't captured, M7 evaluation evaporates: biologists grade "biologist agent invoked, returned a JSON" with no visibility into the reasoning that produced it.

**Revision**: each sub-agent should write its own `{biologist|ml|comp_biologist}_observation_log.jsonl` to `session_dir/`. The parent orchestrator's observation_log records the `Task` delegation event + the sub-agent's final report. This requires a small SDK investigation:
- Does `claude-agent-sdk` propagate hooks into sub-agents spawned via `Task`?
- If not, can we register hooks on the sub-agent's `AgentDefinition`?

Treat this as a **prerequisite spike** before Phase 1 ships. If hooks don't propagate, the entire reasoning-evaluation premise weakens.

### MAJOR-5 — MasterReport JSON parsing is fragile

Phase 7 assumes the orchestrator can parse JSON-formatted reports out of `Task`-tool results. In practice, sub-agents return mixed text + tool-result blocks; structured JSON-only output is not guaranteed by the SDK contract.

**Revision**: each sub-agent's *last* action is to write its report to a known path:
```
session_dir/biologist_report.json
session_dir/ml_prediction_report.json
session_dir/interpretation_report.json
```
The orchestrator reads from disk via `Read` tool, not from the message stream. This is robust against streaming weirdness and gives the agent a chance to validate the JSON before persisting.

---

## 3. Minor concerns / scope cuts

### MINOR-1 — Stub Skills (Borzoi / Enformer / AlphaGenome) are reviewer red flags
A reviewer reading the manuscript and finding `borzoi/SKILL.md` in the supplementary will ask "is Borzoi integrated?" If the answer is "no, it's a stub," that's a credibility hit.

**Revision**: drop `borzoi/`, `enformer/`, `alphagenome/` Skills directories from Phase 4. Mention them as a single paragraph in `model-selection/SKILL.md` titled "Future model integrations" with one-line status each. Ship `decima/`, `daniodecima/`, and `grelu/` Skills only — these correspond to working code paths.

### MINOR-2 — `classify_tfs` curated YAML is a real maintenance burden

The handoff says "small curated YAML in `tf_roles.yaml` (general activators/repressors, celltype-specific TFs by organism) + PubMed lookup for unknowns." For zebrafish alone with 25 cell types, you're looking at ~hundreds of TF entries. Hand-curating this competes with paper writing.

**Revision for MVP**: limit the YAML to top-50 zebrafish TFs already cited in your benchmark docs (MHB-benchmark.md mentions OTX/EN/GBX/LMX/DMBX/PAX/HER families). Treat anything else as "unknown" — the agent can WebFetch PubMed at run time. Auto-curation is post-paper.

### MINOR-3 — Decision table lives in two places

Phase 1 puts the experiment-vs-objective decision table in the orchestrator clarification block, but `prompts.py` already has `REGULATORY_DESIGN_KNOWLEDGE` with the lightsheet/log_gap rationale (M1-domain). Risk of drift if both are edited independently.

**Revision**: keep the table in `prompts.py` as a constant, reference it from the new clarification block. Single source of truth.

### MINOR-4 — Iteration / feedback loops not specified

The workflow is strictly linear: biologist → ML → comp biologist → master report. What if the comp biologist flags a critical off-target hit that needs redesign? The plan implies a single forward pass.

**Revision**: at the orchestrator's master-report step, define a `revise` branch: if `InterpretationReport.has_blocking_issues`, orchestrator delegates back to ML scientist with the issues annotated. Cap at 2 revision rounds (matches existing DESIGN_PLAN_CONFIRMATION pattern). This is the "responsible agentic design" loop the manuscript is implicitly claiming.

### MINOR-5 — Token cost increase

3 sub-agent `Task` calls per run × full system prompt per call ≈ 4× the prompt-token cost of the current single-agent setup. For M6.1 (1h47m), most cost was in Decima ISM, not LLM tokens — but for evaluation/reproducibility studies (10–100 mock runs), the budget matters.

**Revision**: budget a quick token-cost calculation on a mocked MHB run before Phase 1 ships. If cost is >5×, consider whether comp-biologist needs to be a full sub-agent or can be inlined as a final orchestrator step.

### MINOR-6 — Phase 8 says "update CLAUDE.md at the end"

CLAUDE.md is loaded by the agent itself. If it's stale during Phases 1–7, the agent will hallucinate against the new architecture.

**Revision**: each PR updates the relevant `CLAUDE.md` section. No big-bang doc update at the end.

### NIT-1 — `validation-specialist` removal is irreversible without `_retired/`

Phase 1 says "move to `_retired/` for reference" — good. Make sure both the prompt constants AND the tool-list constants land there together (not just the function).

### NIT-2 — Acceptance criteria for Phase 5/6 use `TEST_MODE=fast` mocks

Good in principle, but the existing mock infrastructure may not cover atlas / ATAC paths. Verify that `tests/conftest.py` mocks the discovery server before declaring Phase 5 done.

---

## 4. Long-horizon concerns

### LH-1 — Skills directory and the bwrap/RHEL8 footgun

Per `feedback_skill_bwrap.md` in memory: Claude Code skills containing `` !`backtick` `` patterns fail on RHEL8 due to `pivot_root: Invalid argument`. The current ships of skills hit this. Every new SKILL.md must use the documented Step 0 explicit-Bash pattern from day one.

This isn't reviewer-visible (manuscript reviewers won't run skills locally), but it bites collaborators trying to reproduce. Add a CI check: any SKILL.md with `` !`...` `` patterns fails to commit.

### LH-2 — The 4-role split locks in a particular wet-lab workflow

What about users who only want prediction (no design)? Or comp-biologist interpretation of an existing literature sequence (no biologist needed)? The architecture currently assumes the full pipeline.

**Future-proofing**: orchestrator can skip stages based on user goal (set in clarification block). Phase 7 master-report assembly should handle missing reports gracefully (e.g., `biologist=None` is valid for "interpret this fixed sequence"). Don't bake "all three agents always run" into the contract.

### LH-3 — Skills proliferation cost

3 model Skills + 4 role Skills = 7 SKILL.md files in v1, growing as you add models. Each needs to be tested. Updating one without breaking another is non-trivial. Consider:
- A single `model-selection/SKILL.md` with all model entries inline, until the count exceeds ~5.
- A pre-commit hook that validates SKILL.md frontmatter against a schema.

### LH-4 — State management as ISM scales

100-round ISM × 3 sub-agents × structured reports = a lot of artifacts per run. Currently no versioning scheme, no checkpoint format. After 100 design runs there's no way to compare report shapes across versions.

**Revision**: bump a `master_report_schema_version` field in `MasterReport`. Audit-friendly post-hoc.

### LH-5 — PubMed MCP not specced

Mentioned in two places, never specced. Rate limits, auth, fallback behavior are all unknowns. Before relying on it for biologist + comp-biologist agents, confirm:
- Hosted vs local? Anthropic-hosted PubMed MCPs have rate limits.
- Fallback if PubMed is down — does the agent fail or proceed with literature-blind reasoning?

For MVP: prefer WebFetch over PubMed MCP to avoid the dependency. Spec PubMed MCP as a Phase 6 follow-up if the WebFetch path is insufficient.

### LH-6 — Manuscript Fig. 1 must match the *renamed* roles

Once Phase 1 lands, "design-specialist / analysis-specialist / validation-specialist" disappear from the codebase. Any in-flight manuscript figures using the old names must be updated. Plan owns this transition by flagging the manuscript worktree (good); make sure that flag actually triggers an action item.

---

## 5. Recommended phase reordering

Original order (handoff §8):
> PR1 schemas → PR2 (agent rename + tool aliases) → PR3 Skills → PR4 discover_candidates → PR5 fimo_scan/classify_tfs → PR6 master report

**Revised order:**

| PR | Scope | Why |
|---|---|---|
| **PR-A** | **Spike: hook propagation across `Task` boundaries** (no production code) | Resolves MAJOR-4. Without this, Phase 1 is built on sand. |
| **PR-B** | Phase 2 schemas (`result.py` dataclasses + JSON round-trip tests) | Pure addition, zero risk; useful even if other phases slip. |
| **PR-C** | Phase 1 agent rename + retire validation-specialist + new clarification block + `clarify_at_start` flag | Roles + clarification together; tests stay green. **Drop the tool-rename pairing here** — addresses MAJOR-3, MAJOR-1. |
| **PR-D** | Phase 4 Skills tree (decima, daniodecima, grelu only — drop stubs) + `model-selection/SKILL.md` | No code logic; pure pluggability. Drops MINOR-1. |
| **PR-E** | Phase 6 `fimo_scan` + `classify_tfs` (with limited TF YAML) | Adds comp-biologist's distinct capability over the old analysis-specialist. |
| **PR-F** | Phase 7 master report + iteration branch (MINOR-4) + Phase 8 cleanup | Final assembly + audit trail. |
| **DEFERRED** | Phase 3 tool renames (`decima_*` → `predict_activity`); Phase 5 `discover_candidates` | Park to post-paper. The role-based architecture works without these. |

This drops 1 phase entirely (Phase 3 deferred), rewrites Phase 5 to live in a SKILL.md (no new MCP tool), and inserts a 0.5-day investigation spike (PR-A) that de-risks the whole effort.

---

## 6. Tactical edits to apply *to the handoff doc itself* before implementation begins

In priority order. None of these are large.

1. **§3.3 (biologist tools)**: change "PubMed MCP" → "PubMed MCP *or WebFetch*". Don't lock in the dependency.
2. **§3.3 (ai-ml-scientist tools)**: replace `coda_predict` / `coda_optimize` references with the gReLU equivalent (`grelu_predict(model="mpra-gosai")`). Reflect the existing deprecation.
3. **§4.1 / Phase 1**: add to "Acceptance" — `clarify_at_start: bool = True` flag exists on `AgenticCREAgent.__init__` and `submit_m6.sh` honors `M6_CLARIFY=0`.
4. **§4.3 / Phase 3**: rewrite to drop `coda_*` aliases entirely; cut `decima_optimize` rename; redirect to a "Future cleanup: tool name unification" appendix.
5. **§4.4 / Phase 4**: remove `borzoi/`, `enformer/`, `alphagenome/` SKILL.md files from the tree. Replace with a single paragraph in `model-selection/SKILL.md`.
6. **§4.5 / Phase 5 (`discover_candidates`)**: delete this phase. Replace with "biologist/SKILL.md documents the workflow pattern; no new MCP tool."
7. **§4.7 / Phase 7**: change "parse JSON from Task-tool results" → "read JSON from `session_dir/{role}_report.json`" (sub-agents persist; orchestrator reads from disk).
8. **§5 (decisions)**: strike #7 (tool rename decision) and replace with "Tool rename deferred to post-paper; not on critical path."
9. **§7 (definition of done)**: strike `coda_*` alias requirement. Add: "sub-agent observation logs persist under `session_dir/`."
10. **§8 (PR slicing)**: replace with the revised 6-PR list from §5 above.

---

## 7. Definition of *spike* (PR-A) before any other PR ships

Time-box: 0.5 day.

1. Write a tiny integration test that runs `AgenticCREAgent.run()` with a single sub-agent (using existing `design-specialist` is fine) and confirms whether the sub-agent's tool calls appear in:
   - The parent's `observation_log.jsonl`, AND
   - A separate `subagent_observation_log.jsonl` if hooks are registered on `AgentDefinition`.
2. Read `claude-agent-sdk`'s docs on hook propagation (or grep its source).
3. Document findings in `docs/architecture/hook-propagation.md`.

If hooks don't propagate at all: PR-C (Phase 1) needs to invent a manual report-persistence mechanism (each sub-agent writes its own log file as its last act before returning). That's doable but non-trivial.

If hooks propagate cleanly: minor wiring change, proceed as planned.

This single spike de-risks the entire refactor.

---

## 8. Bottom line

The architecture is right. The phasing has 4 issues that need to be fixed before code lands:

1. Drop coda alias work (MAJOR-1).
2. Drop `discover_candidates`; use a Skill instead (MAJOR-2).
3. Add `clarify_at_start` flag to handle `query()` mode (MAJOR-3).
4. De-risk hook propagation across `Task` boundaries before Phase 1 (MAJOR-4).

If those four are addressed, this refactor delivers a paper-worthy architecture in 5–6 small PRs over ~2 weeks of focused work, and leaves a foundation that can absorb Borzoi / Enformer / iteration loops / experience-based learning as post-paper additions.

The single most important risk to triage *first* is hook propagation (PR-A). Do not start Phase 1 until that's resolved.
