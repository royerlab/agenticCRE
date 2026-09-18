# Role-Based Agent Refactor — Final Decisions & Implementation Plan

> **Corrections before you read this.** This is the decision record that shipped code cites as
> the authority for its own behaviour. It is kept for that reason: `src/agenticcre/agent.py`,
> `src/agenticcre/sdk_agents.py`, `src/agenticcre/sdk/prompts.py`, `src/agenticcre/sdk/result.py`,
> `src/agenticcre/mcp/optimization_server.py`, `src/agenticcre/mcp/prediction_server.py`,
> `src/agenticcre/skills/__init__.py` and `tests/integration/test_role_based_workflow.py` all
> cite a numbered decision from it, and two of the MCP servers put the citation into a message
> they return to the caller. Read it as the record of what was decided and why, not as a
> description of the current tree: the decisions are dated, some were superseded by later work,
> and no number in it was re-derived for this release. Where it disagrees with
> [`docs/limitations.md`](../limitations.md), the limitations document is correct.


**Date:** 2026-05-06
**Source:** Interview between the project maintainer and a reviewer agent
**Supersedes:** Conflicting items in `role-based-agent-refactor.md` (handoff)
**Companion:** `role-based-agent-refactor-REVIEW.md` (critical review with concerns)

This document is the **source of truth for implementation**. The handoff
doc is preserved for history; the review doc records concerns. Where this
doc disagrees with either, this doc wins.

---

## 1. Decisions made (interview 2026-05-06)

| # | Question | Decision | Note |
|---|---|---|---|
| D-1 | Phase 3 tool rename (`decima_*` / `coda_*` → `predict_activity` / `optimize_sequence`) | **Do now, paired with agent rename in PR-C** | Accept the ~795 call-site sweep; aliases save no work, only delay. Exception: keep `grelu_*` since gReLU is a *family* of models, not a single oracle. |
| D-2 | Phase 5 `discover_candidates` chained MCP tool | **Drop.** Replace with `biologist/SKILL.md` containing rich human-curated guidance | PI emphasis: biologist sub-agent must reason well, with concrete domain knowledge from the lab. SKILL.md is the substrate. |
| D-3 | Phase 4 stub SKILL.md files for Borzoi / Enformer / AlphaGenome | **Keep with full Skill structure (per handoff)** | Stubs serve as integration blueprints. Each skill must include a `status: not-yet-integrated` frontmatter field so reviewers see the gap clearly. |
| D-4 | Iteration / revise loop in master report | **Yes, max 2 revision rounds** | Comp biologist's `has_blocking_issues` triggers orchestrator to re-delegate to ML scientist. Mirrors existing `DESIGN_PLAN_CONFIRMATION` 2-round pattern. |
| D-5 | Sub-agent report I/O | **Sub-agents write to disk (`session_dir/{role}_report.json`); orchestrator reads via `Read` tool** | Robust against streaming; auditable post-run; aligns with PI's preference for visible reasoning. |
| D-6 | Implementation start order | **Spike first (PR-A), then PR-B schemas** | 0.5-day investigation gates everything; if hooks don't propagate across `Task`, Phase 1 design changes substantially. |
| D-7 | `classify_tfs` TF roles YAML scope | **Top-150 across zebrafish + human + mouse** | Cross-organism coverage at moderate maintenance cost. ~2-3h initial curation. |

### Biologist sub-agent spec (clarifications 2026-05-07)

Refines D-2 with concrete biologist-agent behavior; locked in this
session's interview. See `the biologist skill draft (superseded by `src/agenticcre/skills/biologist/SKILL.md`)` for the
full draft.

| # | Question | Decision |
|---|---|---|
| D-8 | Number of biologist candidates | **10–20** (was 5–10 in original handoff) |
| D-9 | Candidate sequence length when ATAC available | **Center on peak summit ± 500 bp = 1000 bp window** (matches endogenous-fallback length for downstream comparability) |
| D-10 | Candidate sequence length without ATAC | **1000 bp upstream of TSS** (was 200 bp in original handoff — 200 bp is the ISM *output*, not the candidate input) |
| D-11 | Biologist `predict_activity` pre-screening | **Removed.** Activity prediction is the ML scientist's exclusive domain. Biologist's role is biological selection, not predicted-activity ranking. |
| D-12 | Biologist ranking signal | **Composite: 0.5 DE rank + 0.3 literature support + 0.2 ATAC strength.** Stored per-candidate in `BiologistReport.candidates[].provenance` so reviewers can audit and Comp Bio can re-rank. |
| D-13 | ML scientist's strategy (revised 2026-05-07 — supersedes earlier D-13) | **Forward-pass biologist's candidates (report only) + 1–3 separate random-seed ISM runs.** Biologist's candidates are *evaluated*, not optimized: ML scientist calls `predict_activity` on each and reports `target_mean` / `background_mean` / `log_gap` / off-targets. ISM is a *separate* path: 1–3 runs from random 200 bp seeds, no warm-start coupling to the candidates. Comp-biologist receives **both** the evaluated endogenous candidates AND the ISM-designed random-seed sequences and decides which to recommend. **Why decoupled:** keeps biological grounding (endogenous candidates) and design-space exploration (random-seed ISM) as orthogonal evidence streams; avoids biasing ISM toward endogenous basins (per AutoDesign V9 finding that random `seed_008` beat endogenous `en2a` for MHB). Number of ISM runs (1–3) is configurable via the orchestrator's clarification block based on the user's time budget. |
| D-14 | Random-seed candidates in biologist output | **None.** Random seeds are exclusively the ML scientist's responsibility. Biologist output is endogenous-anchored only — clean role split, clean audit trail. |
| D-15 | SKILL.md curation flag | **Every PR introducing or modifying a SKILL.md must label `[SKILL.md REVIEW REQUESTED]` and list each file in a checklist in the PR body** so the PI can review reasoning traces carefully before merge. |

#### Simplified communication chain (revised 2026-05-07 per D-13 update)

```
Biologist (10-20 endogenous-anchored candidates with composite ranking)
     ↓
ML scientist                                                   (TWO orthogonal outputs)
   ├── Forward-pass on all biologist candidates → predictions only (no ISM warm-start)
   └── 1–3 separate random-seed ISM runs (200 bp seeds, no biological anchor)
     ↓
Comp biologist (sees BOTH; motif scan + TF cross-check + off-target flag on the union)
     ↓
Orchestrator (master report; revise loop if blocking issues — re-delegates to ML scientist)
```

No `predict_activity` calls from the biologist. No warm-start coupling
between biologist's candidates and ISM. Each role does exactly one job
and hands off via disk-persisted JSON reports.

---

## 2. Implementation plan (revised PR ordering)

Replaces handoff doc §8.

### PR-A — Hook propagation spike (0.5 day, no production code)

**Goal:** answer two questions before Phase 1 ships.

1. Does `claude-agent-sdk` propagate hooks (PreToolUse, PostToolUse) from
   the parent agent into sub-agents spawned via the `Task` tool?
2. If yes, do those sub-agent hook events end up in the parent's
   `observation_log.jsonl`, or in a separate stream?

**Deliverables:**
- `an internal hook-propagation note (not in the public release)` documenting the answer.
- `tests/integration/test_hook_propagation.py` — single test that runs
  `AgenticCREAgent.run()` with a mock sub-agent making one tool call,
  asserts hook event presence/absence in the right log files.

**Decision points after the spike:**
- If hooks propagate cleanly → PR-C wires sub-agent reasoning into
  per-role observation logs, no SDK workarounds needed.
- If hooks don't propagate → PR-C must add a manual mechanism (each
  sub-agent's last action is to dump its own `{role}_observation_log.jsonl`
  alongside its report).

### PR-B — Phase 2 schemas (zero risk; pure additions)

**File:** `src/agenticcre/sdk/result.py`

Add dataclasses with `to_json()` / `from_json()`:
- `CandidateSequence`
- `BiologistReport`
- `MLPredictionReport`
- `InterpretationReport`
- `MasterReport` (with `revise_history: list[dict]` field for D-4)

Per D-4, `InterpretationReport` includes `has_blocking_issues: bool` and
`blocking_issues: list[dict]` with structured items the orchestrator can
inspect to decide whether to revise.

**Tests:** `tests/unit/test_workflow_schemas.py` — round-trip JSON +
schema validity for each dataclass.

### PR-C — Phase 1 (agent rename) + Phase 3 (tool rename) + `clarify_at_start` flag

**Files:** `src/agenticcre/sdk_agents.py`, `src/agenticcre/agent.py`,
`src/agenticcre/mcp/prediction_server.py`,
`src/agenticcre/mcp/optimization_server.py`,
`src/agenticcre/sdk/prompts.py`,
`scripts/m6_canonical/submit_m6.sh`,
`scripts/m6_canonical/run_canonical_demo.py`,
`tests/**/*.py` (sweep).

**Changes:**

1. **Retire** `design-specialist`, `analysis-specialist`,
   `validation-specialist` to `_retired/` (with their prompts AND tool
   constants together — see review NIT-1).
2. **Add** `biologist-agent`, `ai-ml-scientist-agent`,
   `comp-biologist-agent` (note: `ai-ml-scientist-agent` is a code-only
   name; never use in publication-facing artifacts per PI directive).
3. **Add** the 4-question clarification block to the orchestrator prompt.
   The decision table (experiment → objective) lives in `prompts.py` as a
   constant referenced from the clarification block (review MINOR-3:
   single source of truth).
4. **Add** `clarify_at_start: bool = True` to
   `AgenticCREAgent.__init__` and `AgenticCREAgent.run()`. When False,
   orchestrator falls back to documented defaults and *says so explicitly
   in its first reasoning turn*. Mirrors PR #109's `confirm_design_plan`
   pattern.
5. **Tool rename sweep**:
   - `decima_predict` → `predict_activity` (with `model="decima"` default
     for zebrafish; `model="grelu-borzoi"|"grelu-catlas"|"grelu-mpra-gosai"`
     for human/mouse).
   - `decima_filter_tasks` → `filter_celltypes`.
   - `decima_list_celltypes` → `list_celltypes`.
   - `decima_optimize` → `optimize_sequence`.
   - `coda_*` aliases: **dropped entirely**. The `coda_tools.py` file
     stays on disk for benchmark reproducibility (already deprecated).
     New code uses `predict_activity(model="grelu-mpra-gosai")`.
   - One-release deprecation shim emits `DeprecationWarning` for old
     names; tests cover both paths.
6. **`submit_m6.sh`**: add `M6_CLARIFY=0` env var → `--no-clarify` CLI
   flag; default 0 in batch.

**Tests:**
- `tests/unit/test_sdk_agents.py`: verify three new agent names + retired
  ones gone.
- `the predict-activity unit test (since renamed)`: dispatch-by-`model=` works for
  decima, grelu-borzoi, grelu-catlas, grelu-mpra-gosai.
- Update `tests/unit/test_mcp_servers.py` to expect the new tool names.
- Existing tests using `decima_*` names emit `DeprecationWarning` but
  still pass (alias shim verified).

**Acceptance:**
- `grep -r "decima_predict\b\|decima_optimize\b" src/ scripts/ tests/ |
  grep -v "alias\|deprecation"` returns no hits.
- M6 SLURM run with `M6_CLARIFY=0 M6_CONFIRM=0` produces a designed
  sequence end-to-end via the new role-based pipeline.

### PR-D — Phase 4 Skills tree

**File tree:**
```
src/agenticcre/skills/
├── biologist/SKILL.md                        # rich human-curated guidance (D-2)
├── comp-biologist/SKILL.md                   # FIMO + JASPAR/HOCOMOCO + TF cross-check
├── ai-ml-scientist/
│   ├── SKILL.md                              # delegation guide
│   ├── decima/SKILL.md                       # DEFAULT for zebrafish (DanioDecima)
│   ├── grelu-borzoi/SKILL.md                 # human/mouse RNA + regulatory
│   ├── grelu-catlas/SKILL.md                 # human ATAC accessibility
│   ├── grelu-mpra-gosai/SKILL.md             # human MPRA (replaces CODA)
│   ├── borzoi/SKILL.md                       # status: not-yet-integrated (stub)
│   ├── enformer/SKILL.md                     # status: not-yet-integrated (stub)
│   └── alphagenome/SKILL.md                  # status: not-yet-integrated (stub)
└── model-selection/SKILL.md                  # decision tree + worked examples
```

**Per D-3**, each stub Skill has the full structure (Inputs / Outputs /
Default Parameters / Tool Workflow Integration) with a `status:
not-yet-integrated` frontmatter field marking sections as TODO.

**`biologist/SKILL.md` content** (per D-2; this is the user's emphasis):
- Role description (detail-oriented zebrafish/mouse/human biologist).
- **Workflow patterns** (not chained tool):
  - "When designing for a known cell type at a specific timepoint:
    consult the atlas; compute DE genes; check ZFIN/literature for
    function; if ATAC peaks available, prefer distal enhancers; otherwise
    use 200–1000 bp upstream of TSS."
  - "When 'celltype' is ambiguous (e.g., 'brain'): ask for clarification
    via the orchestrator; do NOT guess."
  - "Pre-screening: optionally call `predict_activity` on each candidate
    to rank by predicted target activity before handoff to ML scientist."
- **Domain knowledge** (curated from lab benchmarks):
  - MHB-specific TFs (OTX2, EN1/2, GBX1/2, LMX1, PAX2, etc.)
  - "Random seeds beat endogenous in many cases" (per AutoDesign V9)
  - Insertion site catalog (chr4 vs pIGLET14a vs pIGLET24b — locus-aware)
  - "ATAC accessibility ≠ Decima expression specificity" (peak-seed-analysis.md)
- **Anti-recipe disclaimer**: "These patterns guide reasoning. They are
  NOT a recipe; deviate when the data warrants it."

**Critical**: every SKILL.md must avoid `` !`backticks` `` patterns
(per `feedback_skill_bwrap.md` memory — RHEL8 bwrap fails on those).
Use explicit Bash tool calls in a Step 0 "Gather Context" instructions
block instead.

**Acceptance:**
- All Skill files parse as valid Markdown with frontmatter.
- CI check: `grep -l "^\!\`" src/agenticcre/skills/**/*.md` returns no
  hits (bwrap protection).
- `biologist/SKILL.md` contains at least one citation to existing lab
  benchmark docs.

### PR-E — Phase 6 comp-biologist tools

**Files:** `src/agenticcre/mcp/analysis_server.py`,
`src/agenticcre/data/tf_roles.yaml` (new).

**Changes:**

1. **`fimo_scan`** MCP tool: FIMO scan with JASPAR or HOCOMOCO v12.
   Wraps an existing FIMO binary or a Python equivalent. Returns
   matches with positions and p-values.

2. **`classify_tfs`** MCP tool: classify each TF as
   {general, celltype-specific, unknown}. Reads
   `src/agenticcre/data/tf_roles.yaml` (top-150 TFs across zf/hu/mo
   per D-7) + WebFetch PubMed for unknowns.

3. **`tf_roles.yaml` curation**: hand-build from existing benchmark
   docs + canonical literature. Schema:
   ```yaml
   - tf: GATA1
     organism: zebrafish
     class: celltype-specific
     celltypes: [erythroid, hematopoietic]
     citations: [PMID:12345678]
   - tf: SP1
     organism: any
     class: general-activator
     ...
   ```

**Tests:**
- `tests/unit/test_classify_tfs.py`: deterministic output for known TFs;
  mocked WebFetch for unknowns.
- `tests/unit/test_fimo_scan.py`: known motifs in synthetic sequences.

### PR-F — Phase 7 master report + Phase 8 cleanup

**Changes:**

1. **Master report assembly** (per D-5: disk-based):
   - Each sub-agent's last instruction in its prompt: "write your
     `{Role}Report` to `${SESSION_DIR}/{role}_report.json` then return."
   - Orchestrator's master step: `Read` each report file, validate
     against schema, populate `MasterReport`.

2. **Revise loop** (per D-4):
   - If `InterpretationReport.has_blocking_issues` and
     `revise_history.length < 2`: orchestrator delegates to ML scientist
     with the issues annotated, increments revise counter, re-runs comp
     biologist.
   - Cap at 2 revisions; emit final master report regardless.

3. **`master_report.json`** persisted to `session_dir/` on every run.
   Includes `revise_history` field with per-iteration deltas.

4. **`get_master_report()`** method on `AgenticCREAgent` (returns
   `MasterReport` dataclass).

5. **CLAUDE.md** updates (continuous, not big-bang per review MINOR-6):
   each PR updates its own section.

**Tests:**
- `tests/integration/test_role_based_workflow.py`: mock all sub-agents,
  run MHB @ 16 hpf, validate `MasterReport` shape including
  `revise_history`.
- Test the revise branch: comp biologist returns `has_blocking_issues=True`,
  orchestrator delegates back, second pass produces clean report.

---

## 3. Cross-cutting concerns (still apply)

These survive from the review and are not negotiable:

1. **Anti-recipe contract** (M1-domain, PR #104): preserved by D-2 (no
   `discover_candidates`). Every Skill must end with the "facts inform
   reasoning, not a recipe" disclaimer.

2. **Confirmation gate pattern** (PR #109): extended by D-7 to also
   cover `clarify_at_start`. M6 SLURM batch always runs with both flags
   off.

3. **Hook IPC fragility** (M2): PR-A spike resolves whether sub-agents
   need a manual logging fallback or whether SDK propagation works.

4. **bwrap/RHEL8 footgun** for Skills (`feedback_skill_bwrap.md`): every
   new SKILL.md uses explicit Bash tool calls; CI guard added in PR-D.

5. **Manuscript Fig. 1**: roles named "biologist", "ML coordinator" (or
   similar non-"scientist" framing), "computational biologist". Code may
   use `ai-ml-scientist-agent` internally; manuscript and any
   user-facing artifact MUST NOT.

6. **Token cost accounting** (review MINOR-5): no preemptive measurement;
   accept ~4× token cost increase for the first 5 paper-grade runs. If
   evaluation/reproducibility becomes prohibitive, inline comp-biologist
   in a follow-up.

---

## 4. Non-goals for v1

Strictly out of scope until after the paper:

- Auto-learning loop that updates `model-selection/SKILL.md` from session logs.
- Real Borzoi / Enformer / AlphaGenome integrations (Skills shipped as
  full-structure stubs per D-3, but no code path).
- ZFIN MCP (use WebFetch on demand if needed).
- Public API breakage of `AgenticCREAgent.run()` — keep the signature.
- Manuscript Fig. 1 SVG — owned by `manuscript-agentic-reg-seq-design`
  worktree.
- More than 2 revision rounds per design (D-4 cap).

---

## 5. Definition of done (final)

A run of `M6_CLARIFY=0 M6_CONFIRM=0 sbatch submit_m6.sh` with the canonical
MHB @ 16 hpf prompt produces:

```
session_dir/
├── observation_log.jsonl              # parent (orchestrator) tool calls
├── biologist_observation_log.jsonl    # sub-agent (if hooks propagate)
├── ml_scientist_observation_log.jsonl
├── comp_biologist_observation_log.jsonl
├── biologist_report.json              # BiologistReport (schema-valid)
├── ml_prediction_report.json          # MLPredictionReport (schema-valid)
├── interpretation_report.json         # InterpretationReport (schema-valid)
├── master_report.json                 # MasterReport (schema-valid)
├── master_report.md                   # user-facing summary
├── qc_report.json                     # if comp-biologist invoked compute_qc_score
├── design_report.md                   # synthesis subagent output
├── verification_report.md             # synthesis subagent output
├── trajectory_*.csv                   # ISM trajectory (in scratch dir per PR #111)
└── final_design.fasta                 # the designed sequence
```

Plus:
- `tests/ -m "not e2e and not slow"` passes.
- All milestone verifiers (M0-M4 + new PR-A through PR-F) pass.
- `CLAUDE.md` "Recently Completed" describes the refactor.
- No `decima_predict` / `decima_optimize` references outside the
  one-release alias shim.
- `examples/canonical_mhb_role_based/` holds the first run's bundle as
  the new canonical example for the manuscript.

---

## 6. Implementation timeline (estimate)

| PR | Estimate | Notes |
|---|---|---|
| PR-A | 0.5 day | Investigation + 1 test |
| PR-B | 0.5 day | Pure schemas; trivial |
| PR-C | 2-3 days | Big sweep; tool rename + agent rename + flag + tests |
| PR-D | 1-1.5 days | 9 Skill files; biologist/SKILL.md is the deepest |
| PR-E | 1-1.5 days | TF YAML curation + 2 new MCP tools |
| PR-F | 1-2 days | Master report + revise loop + integration test |
| **Total** | **~7-9 days** | One PR/day cadence is realistic with clean tests |

Compatible with NeurIPS 2026 timeline (6 weeks); leaves ~5 weeks for
M6.3 canonical run + 4 additional tissue designs + manuscript writing.

---

**Status:** ready to begin PR-A (hook propagation spike) on a fresh branch
off `main`. Docs branch `docs/role-based-refactor-handoff` carries this
file + the handoff + the review.
