# Active Work — Coordination Surface for Parallel Sessions

> **Read this file first** when starting any Claude Code session that
> contributes to the role-based agent refactor. **Update this file last**
> before opening a PR. This is the only mechanism parallel sessions have
> to know what each other is doing.

**Last updated:** 2026-05-07
**Refactor doc:** `docs/design/role-based-agent-refactor-DECISIONS.md` (source of truth for the spec)
**Curation review queue:** `docs/status/human-curation-review.md` (bias guards + motif-DB defaults)

---

## How to use this file

### When starting a session

1. Read this file top-to-bottom.
2. Read `docs/design/role-based-agent-refactor-DECISIONS.md` for the current spec.
3. Read `docs/status/human-curation-review.md` if your PR touches any
   curated-knowledge artifact (SKILL.md, prompts, `tf_roles.yaml`,
   motif policy, domain-knowledge blocks).
4. Read `CLAUDE.md` for institutional memory.
5. Run `git log --oneline main -20` and `gh pr list --state open` to see what's landed and in flight.
6. Pick a task from the "Available work" table below that has no owner.
7. **Add your session to the "In flight" table** with the files you'll touch.
8. Branch off the latest `main`.

### When ending a session (per PR)

1. Verify your PR's body lists files touched + decisions enforced (D-X) + tests added.
2. **Move your row from "In flight" to "In review" in this file.**
3. Update `CLAUDE.md` "Recently Completed" with a one-liner.
4. Push, open PR, request review.

### Conflict resolution

If two sessions touch the same file:
- Whichever PR is further along wins; the other rebases or rescopes.
- The "File ownership" table below is the lock — if a file is claimed, don't touch it without coordination.

---

## In flight

PRs currently being worked on, with file ownership. Update this row before
starting work; remove or move to "In review" when the PR is opened.

| Session ID | PR | Owner | Files claimed | Status | Started |
|---|---|---|---|---|---|
| _(none yet)_ | | | | | |

## In review

PRs opened and awaiting merge. Update this row when the PR opens.

| Session ID | PR | Files touched | Decisions enforced | Status |
|---|---|---|---|---|
| Track 1 / SKILL.md | [#114](https://github.com/royerlab/agenticCRE/pull/114) | `docs/design/skill-drafts/biologist.md`, `docs/design/role-based-agent-refactor-DECISIONS.md` | D-2, D-8 to D-15 | Awaiting PI curation |

## Recently merged (since 2026-05-04)

| PR | Theme | Notes |
|---|---|---|
| [#108](https://github.com/royerlab/agenticCRE/pull/108) | M6 canonical E2E | Headline reasoning trace; agent autonomously diagnosed SLURM bug |
| [#109](https://github.com/royerlab/agenticCRE/pull/109) | confirm_design_plan flag | Pattern for `query()`-mode AskUserQuestion gates |
| [#110](https://github.com/royerlab/agenticCRE/pull/110) | Pareto-master MHB | Manuscript-relevant motif analysis |
| [#111](https://github.com/royerlab/agenticCRE/pull/111) | M6 foundational SLURM fixes | data.science retirement + LD_LIBRARY_PATH + AGENTICCRE_REPO_ROOT |
| [#112](https://github.com/royerlab/agenticCRE/pull/112) | Agent eval lit review | Background reading for M7 |
| [#113](https://github.com/royerlab/agenticCRE/pull/113) | Role-based refactor docs | Handoff + review + decisions |

---

## Available work

The technical refactor (Track 2 + Track 3 — code changes) decomposes into
the PRs below. Track 1 (SKILL.md curation) runs in parallel sessions
elsewhere; this file does NOT manage that track. Each PR is sized to land
in 0.5–3 days of one session.

### Phase 1 — fully parallelizable (no inter-PR blocking)

These three PRs touch no overlapping files. **Spawn up to 3 sessions
concurrently.**

#### PR-A — Hook-propagation spike (~0.5 day)

**Goal:** confirm whether `claude-agent-sdk` propagates hooks across the
`Task` sub-agent boundary. Determines whether sub-agents need to write
their own observation logs as their last action.

**Files (claim these on start):**
- `docs/architecture/hook-propagation.md` (new)
- `tests/integration/test_hook_propagation.py` (new)

**Decisions enforced:** D-6 (this PR gates Phase 1 design)

**Commit themes (5 commits):**
1. `docs(arch): scaffold hook-propagation.md investigation doc`
2. `test: add failing integration test for sub-agent hook capture`
3. `chore: trace claude-agent-sdk source for hook propagation logic`
4. `docs(arch): document findings — hooks {do/don't} propagate across Task`
5. `test: passing test for the chosen capture mechanism`

**Acceptance:**
- `docs/architecture/hook-propagation.md` lands with a clear answer.
- One integration test passes (or is documented as expected-to-fail).

---

#### PR-B — Workflow schemas in `result.py` (~0.5 day)

**Goal:** add the dataclasses that all subsequent PRs depend on.

**Files (claim these on start):**
- `src/agenticcre/sdk/result.py` (additions only — do not modify existing classes)
- `tests/unit/test_workflow_schemas.py` (new)

**Decisions enforced:** D-4 (revise_history field), D-5 (disk-based I/O), D-8 to D-14 (biologist spec applied to schemas)

**Commit themes (6 commits):**
1. `feat(schemas): add CandidateSequence dataclass + round-trip test`
2. `feat(schemas): add BiologistReport dataclass with provenance fields`
3. `feat(schemas): add MLPredictionReport dataclass`
4. `feat(schemas): add InterpretationReport with has_blocking_issues field`
5. `feat(schemas): add MasterReport with revise_history field`
6. `test: integration round-trip across all schemas`

**Acceptance:**
- Each dataclass has `to_json()` / `from_json()` methods.
- `BiologistReport.candidates[].provenance` includes the composite-rank
  fields per D-12 (de_rank_norm, literature_support_norm,
  atac_strength_norm, rank_score, literature_citations).
- `MasterReport.revise_history: list[dict]` exists per D-4.
- Round-trip tests pass.

---

#### PR-E.1 — TF roles YAML curation (~2-3 hours)

**Goal:** curate the data file for `classify_tfs` (D-7: top-150 TFs across zebrafish + human + mouse).

**Files (claim these on start):**
- `src/agenticcre/data/tf_roles.yaml` (new)
- `docs/design/tf-roles-schema.md` (new — schema reference)

**Decisions enforced:** D-7

**Commit themes (4 commits):**
1. `data: add TF roles YAML schema + zebrafish entries (top-50)`
2. `data: add human TF roles (top-50)`
3. `data: add mouse TF roles (top-50)`
4. `docs: add tf-roles-schema.md reference`

**Acceptance:**
- 150 TF entries total (50 per organism), each with: tf, organism,
  class (general | celltype-specific | unknown), celltypes (list),
  citations (list of PMIDs).
- Schema doc explains classification methodology.
- Sources include curated lab marker lists, MHB-benchmark.md, peak-seed-analysis.md.

---

### Phase 2 — single-session sweep (no parallelism)

Once PR-B is merged, this PR begins. **Only one session at a time** —
the rename touches every script and test.

#### PR-C — Agent rename + tool rename + clarify_at_start flag (~2-3 days)

**Goal:** retire task-typed specialists, introduce role-based agents,
rename Decima/CODA tools to model-agnostic names, add the `clarify_at_start`
flag.

**Blocks on:** PR-B merged.

**Files (claim these on start):**
- `src/agenticcre/sdk_agents.py`
- `src/agenticcre/agent.py`
- `src/agenticcre/sdk/prompts.py`
- `src/agenticcre/mcp/prediction_server.py`
- `src/agenticcre/mcp/optimization_server.py`
- `src/agenticcre/_retired/` (new — for old specialists)
- `scripts/m6_canonical/submit_m6.sh`
- `scripts/m6_canonical/run_canonical_demo.py`
- `tests/unit/test_sdk_agents.py`
- `tests/unit/test_agent.py`
- `tests/unit/test_mcp_servers.py`
- Sweep: `scripts/**/*.py`, `scripts/**/*.sh`, `tests/**/*.py` for tool-name updates

**Decisions enforced:** D-1 (tool rename now), D-3 (validation-specialist retirement), D-6 (clarify_at_start flag)

**Commit themes (~14 commits):**
1. `refactor(sdk_agents): retire {design,analysis,validation}-specialist to _retired/`
2. `feat(sdk_agents): add biologist-agent definition + prompt`
3. `feat(sdk_agents): add ai-ml-scientist-agent definition + prompt`
4. `feat(sdk_agents): add comp-biologist-agent definition + prompt`
5. `feat(prompts): add 4-question clarification block + decision table`
6. `feat(agent): add clarify_at_start flag (mirrors confirm_design_plan)`
7. `feat(scripts/m6): add M6_CLARIFY env var + --no-clarify flag`
8. `feat(mcp): add predict_activity dispatcher (model=decima|grelu-*)`
9. `feat(mcp): add optimize_sequence dispatcher (model=, objective=)`
10. `feat(mcp): add filter_celltypes + list_celltypes dispatchers`
11. `chore: deprecation aliases for decima_predict, decima_optimize, etc.`
12. `chore: sweep src/ to use new tool names`
13. `chore: sweep scripts/ + tests/ to use new tool names`
14. `docs: update CLAUDE.md with new tool taxonomy`

**Acceptance:**
- M6 SLURM run with `M6_CLARIFY=0 M6_CONFIRM=0` produces a designed sequence end-to-end via the new role-based pipeline.
- `grep -r "decima_predict\b\|decima_optimize\b" src/ scripts/ tests/ | grep -v "alias\|deprecation"` returns no hits.
- Existing tests pass with deprecation warnings.

---

### Phase 3 — fully parallelizable

Once PR-C is merged, two PRs can run concurrently.

#### PR-E.2 — Comp-biologist MCP tools (~1 day)

**Blocks on:** PR-B + PR-E.1 merged.

**Files (claim these on start):**
- `src/agenticcre/mcp/analysis_server.py` (additions only)
- `tests/unit/test_fimo_scan.py` (new)
- `tests/unit/test_classify_tfs.py` (new)

**Decisions enforced:** D-7

**Commit themes (5 commits):**
1. `feat(mcp/analysis): add fimo_scan tool with JASPAR/HOCOMOCO support`
2. `test: fimo_scan integration test against synthetic motifs`
3. `feat(mcp/analysis): add classify_tfs tool reading tf_roles.yaml`
4. `test: classify_tfs deterministic for known TFs`
5. `feat(mcp/analysis): add WebFetch fallback for unknown TFs`

#### PR-D — Skills tree wiring (~1.5 days)

**Blocks on:** PR-C merged + Track 1 SKILL.md drafts curated.

**Files (claim these on start):**
- `src/agenticcre/skills/**` (entire directory — new)
- `src/agenticcre/sdk_agents.py` (only the `tools` field of each AgentDefinition + skill loading)
- `.github/workflows/skill-bwrap-check.yml` (new)
- Move: `docs/design/skill-drafts/*.md` → `src/agenticcre/skills/*/SKILL.md`

**Decisions enforced:** D-2 (biologist SKILL.md replaces discover_candidates), D-3 (stub Skills with full structure)

**Commit themes (~14 commits):** see "PR-D — skills tree" in the response that produced this doc.

---

### Phase 4 — final assembly

#### PR-F — Master report + revise loop (~1.5 days)

**Blocks on:** PR-B + PR-C + PR-E.2 + PR-D merged.

**Files (claim these on start):**
- `src/agenticcre/agent.py` (master-report assembly + revise loop)
- `tests/integration/test_role_based_workflow.py` (new)

**Decisions enforced:** D-4 (revise loop), D-5 (disk-based I/O)

**Commit themes (7 commits):**
1. `feat(agent): add session_dir/{role}_report.json read paths`
2. `feat(agent): assemble MasterReport from sub-agent disk reports`
3. `feat(agent): add revise loop (max 2 rounds on has_blocking_issues)`
4. `feat(agent): persist master_report.json to session_dir`
5. `feat(agent): generate user-facing summary_markdown`
6. `test: integration test for revise branch (mock sub-agents)`
7. `docs: update CLAUDE.md "Recently Completed" with role-based architecture`

---

## File ownership matrix (the lock)

When you claim work, mark the relevant files. **Don't touch files claimed by another in-flight PR.**

| File / Path | Owned by | Notes |
|---|---|---|
| `src/agenticcre/sdk/result.py` | PR-B | Additions only; no modifications to existing classes |
| `src/agenticcre/sdk/prompts.py` | PR-C | Big rewrite |
| `src/agenticcre/sdk_agents.py` | PR-C, then PR-D | PR-C lands first; PR-D adds `skills` wiring |
| `src/agenticcre/agent.py` | PR-C, then PR-F | PR-C adds clarify_at_start; PR-F adds master report |
| `src/agenticcre/mcp/prediction_server.py` | PR-C | Tool rename |
| `src/agenticcre/mcp/optimization_server.py` | PR-C | Tool rename |
| `src/agenticcre/mcp/analysis_server.py` | PR-E.2 | Additions only |
| `src/agenticcre/data/tf_roles.yaml` | PR-E.1 | New file |
| `src/agenticcre/skills/**` | PR-D | Entire tree is new |
| `docs/architecture/hook-propagation.md` | PR-A | New file |
| `docs/design/role-based-agent-refactor-DECISIONS.md` | (anyone) | Append-only when adding new D-X entries |
| `CLAUDE.md` | (every PR appends) | "Recently Completed" updates per PR |

---

## Decision log handover

Source of truth: `docs/design/role-based-agent-refactor-DECISIONS.md`.

If a session needs to make a new architecture decision NOT covered there:
1. Make a local decision; document inline in the relevant PR body.
2. Append to DECISIONS.md as a new D-N entry **in the same PR**.
3. Note in this status file under the PR row that DECISIONS.md was extended.

This way no decision lives only in commit messages or session memory.

---

## Worked example — how a typical session looks

> **Setup (90 seconds):** Read this file. See PR-B is unowned. Read DECISIONS.md
> sections D-4, D-5, D-8 to D-14. Read CLAUDE.md. Branch off main.
>
> **Claim (30 seconds):** Add row to "In flight" table:
> `| sess-2026-05-07-PR-B | PR-B | this-claude | result.py + test_workflow_schemas.py | started | 2026-05-07 14:30 |`
>
> **Work (4-6 hours):** Implement the 6 commits. Run tests after each.
>
> **Hand-off (5 minutes):**
> - Move row to "In review" table.
> - Update CLAUDE.md "Recently Completed".
> - Open PR with the "Files touched + Decisions enforced" body template.
>
> If at any point a decision needs to be made that conflicts with DECISIONS.md or this status file, **stop and ask the PI**, don't drift.
