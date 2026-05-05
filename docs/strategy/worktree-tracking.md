# AgenticCRE Worktree & Branch Tracking

**Last updated:** 2026-05-04
**Maintained by:** PI + AI coding agents (update on every state change)
**Companion plan:** `docs/strategy/workstream-priority-2026-05-02-master.md`

> **Purpose:** single, living source of truth for which worktrees and
> branches are alive, parked, exploratory, or done. **No deletions.**
> Categorize, don't remove. Resume notes are required for any PARKED entry.

## Status legend

| Code | Meaning | Triggers / criteria |
|---|---|---|
| **ACTIVE** | Being worked on this cycle. | Touched in last 7 days, on critical path. |
| **EXPLORATORY** | A colleague's side investigation. May or may not feed v1. | Owned by someone other than the v1 driver. |
| **PARKED** | Has unique value but no active work this cycle. | Resume note exists in `docs/parked/<name>.md`. |
| **DONE** | PR merged into `origin/main`; retained for reference. | `gh pr` shows merged; not edited since. |
| **STALE** | No activity in >30 days, no clear plan. | Review at next sync. Move to PARKED or DONE. |

## How to update this doc

When you change a worktree or branch state:

1. Update its row's `Status` and `Last activity`.
2. If moving to **PARKED**, add or update `docs/parked/<name>.md` with one
   paragraph: what's there, why parked, how to resume.
3. If moving to **DONE**, set the PR link.
4. Add a one-line entry to the Update log at the bottom.

AI agents: when you archive a worktree, revive a parked branch, or open a
new exploratory worktree, **update this doc in the same commit**.

---

## 1. Active workstreams

| Worktree | Branch | Status | Owner | Last activity | Notes |
|---|---|---|---|---|---|
| `agenticCRE-main` *(to create in M0)* | `main` | ACTIVE | PI + AI agents | (M0) | Primary v1 dev surface. Created fresh off `origin/main`. |
| `agenticCRE-manuscript-drafts` | `manuscript-drafts` | ACTIVE (slow burn) | PI | 2026-05-02 | Paper writing. Do not merge to main until camera-ready. |

## 2. Exploratory workstreams (colleagues / side investigations)

| Worktree | Branch | Status | Owner | Last activity | Notes |
|---|---|---|---|---|---|
| `agenticCRE-support-mammalian` | `support-mammalian` | EXPLORATORY | colleague (TBD) | 2026-04-29 | Mouse/human enhancer design via gReLU/Borzoi/MPRA. PR #90 already merged the core; smoke test pending on real GPU. **Off the v1 critical path.** Reactivate as v1.1 when zebrafish prototype lands. |

## 3. Parked workstreams (resume later)

| Worktree | Branch | Last activity | Resume how | Resume note |
|---|---|---|---|---|
| `agenticCRE` (current) | `feat/agent-stream-repl-logdir` | 2026-05-01 | Snapshot to a branch in M0; revisit if REPL/log-dir feature is desired in v1.1. | (created in M0) |
| `agenticCRE-agent-architecture-design` | `agent-architecture-design` | 2026-04-?? | **Reference only.** Porting **only** observation log (-> M2) and synthesis server (-> M3) into clean small PRs from `agenticCRE-main`. **`SkillRegistry` is intentionally NOT ported to v1** -- recipes/skill matching would short-circuit the LLM reasoning we want biologists to grade (M1-domain replaces it with knowledge enrichment instead). | `docs/parked/agent-architecture-design.md` |
| `agenticCRE-auto-design` | `wip/v9-archive` | 2026-03-22 | See `docs/auto-design/STATUS.md` and `docs/auto-design/v4_design.md`. Supplementary figure target. | `docs/parked/auto-design.md` |
| `agenticCRE-ISM-design-daniocell` | `ISM-design-daniocell` | 2026-04-30 | Cross-atlas exploration with DanioCell atlas. 13 unique commits. Resume when broadening reference-set scope. | `docs/parked/ISM-design-daniocell.md` |

## 4. Done (PR merged into `origin/main`; worktrees retained for reference)

| Worktree | Branch | PR | Merged date | Notes |
|---|---|---|---|---|
| `agenticCRE-peaks-parts-list` | `peaks-parts-list` | [#101](https://github.com/royerlab/agenticCRE/pull/101) | 2026-05-02 | Marker-gene peak query pipeline. |
| `agenticCRE-census` | `census-integration` | [#91](https://github.com/royerlab/agenticCRE/pull/91) | 2026-05-01 | CZ CELLxGENE Census atlas tissue/celltype discovery. |
| `agenticCRE-census-de` | `census-de-tools` | [#92](https://github.com/royerlab/agenticCRE/pull/92) | 2026-05-01 | `census_validate_expression` + `census_de_genes`. |
| `agenticCRE-docs-update` | `docs/mammalian-census-claude-md` | [#95](https://github.com/royerlab/agenticCRE/pull/95) | 2026-05-02 | gReLU + Census + mammalian sites docs in CLAUDE.md. |
| `agenticCRE-polygraph` | `polygraph` | [#88](https://github.com/royerlab/agenticCRE/pull/88) | 2026-04-22 | DanioDecima reference sets, OOD trajectory tracking, statistical validation. |
| `agenticCRE-design-seq-examples` | `design-seq-examples` | [#86](https://github.com/royerlab/agenticCRE/pull/86) | 2026-04-22 | DRL gene tiling + example notebooks. |
| `agenticCRE-seed-exploration` | `seed-exploration-pareto` | [#87](https://github.com/royerlab/agenticCRE/pull/87) | 2026-04-22 | Pareto MHB analysis + slide generation. |
| `agenticCRE-eval-plan-quality` | `eval-plan-quality` | [#89](https://github.com/royerlab/agenticCRE/pull/89) | 2026-04-29 | Agent plan quality evaluation framework (Eval 1 ground truth). |

## 5. Local-only branches (no worktree)

| Branch | Status | PR | Notes |
|---|---|---|---|
| `census-de-tools-v2` | PARKED | none | Local-only follow-on to `census-de-tools`. PI decision: revisit later to see if anything is unique vs PR #92. |
| `auto-design` | DONE | [#82](https://github.com/royerlab/agenticCRE/pull/82) | Upstream gone. Reference only. |
| `chore/consolidate-ci-tooling` | DONE | [#84](https://github.com/royerlab/agenticCRE/pull/84) | CI + tool naming + placeholder cleanup. |
| `feat/motif-scan-plots` | DONE | [#93](https://github.com/royerlab/agenticCRE/pull/93) | Motif scanner with TF cross-reference. |
| `feat/motif-scan-tool` | DONE | [#81](https://github.com/royerlab/agenticCRE/pull/81) | Reusable motif scanner. |
| `feat/tf-dense-regions` | DONE | [#94](https://github.com/royerlab/agenticCRE/pull/94) | TF-dense region finder. |
| `fix/slurm-unique-job-dirs` | DONE | [#85](https://github.com/royerlab/agenticCRE/pull/85) | Unique SLURM job dirs per seed. |
| `manual-run` | DONE | [#46](https://github.com/royerlab/agenticCRE/pull/46) | Parallel seed ISM + MCP subprocess env fixes. |
| `seed-seq-init` | DONE | [#18](https://github.com/royerlab/agenticCRE/pull/18) | Seed sequence exploration framework. Upstream gone. |

## 6. Open PRs

| PR | Branch | Status | Updated |
|---|---|---|---|
| _(none currently open)_ | | | PR #101 was merged 2026-05-02. |

---

## 7. Snapshot health metrics

Updated mechanically by the AI agent at each state change:

| Metric | Value | Notes |
|---|---|---|
| Total worktrees | 14 (will be 15 after `agenticCRE-main` is created) | All retained, none deleted. |
| ACTIVE | 2 (3 after M0) | `main`, `manuscript-drafts`, (`main` worktree post-M0). |
| EXPLORATORY | 1 | `support-mammalian` (mouse/human, colleague-owned). |
| PARKED | 4 | REPL feature, agent-architecture-design substrate, auto-design, ISM-DanioCell. |
| DONE | 8 | All have merged PRs. |
| Local-only branches | 9 | 1 PARKED, 8 DONE. |
| Open PRs | 0 | |

---

## 8. Update log

| Date | Author | Change |
|---|---|---|
| 2026-05-02 | PI + TPM | Initial categorization. 13 worktrees identified, plus 9 local-only branches. |
| 2026-05-04 | PI feedback round 2 | Policy change: **no deletions**. Created this living tracking doc. M1 (skill matcher) deprioritized; replaced by lightweight M1' (orchestrator-prompt edit). Mouse/human reclassified as EXPLORATORY (colleague-owned). M5/M7/M8/M9 demoted to post-prototype. M6 (zebrafish E2E) is the v1 finish line. |
| 2026-05-04 | PI feedback round 3 (reasoning vs. recipes) | M1' (recipe injection) **dropped** -- it would bias the reasoning trace and defeat the evaluation goal. Replaced by **M1-domain**: enrich the orchestrator prompt with domain *knowledge* (facts from existing benchmark docs, with citations) and trim the recipe-y `Standard Workflow` section. M2 strengthened to require a `reasoning` field per tool call (HIGH-risk tools must have non-empty reasoning). Acceptance criteria 4 (reasoning capture) and 5 (no recipe prescriptions) added to the v1 gate. The `agent-architecture-design` worktree's `SkillRegistry` is intentionally **not** ported to v1. |

---

## 9. Decision triggers

When to revisit each parked workstream:

- **`feat/agent-stream-repl-logdir`** — if a user asks for the
  REPL/log-dir feature, or post-prototype UX iteration.
- **`agent-architecture-design`** -- only if biologist evaluation later
  shows the agent's reasoning consistently misses workflow patterns even
  when given domain knowledge. At that point a `SkillRegistry` could be
  added without recipe-style prescriptions (e.g. "these are the available
  workflow templates; pick one if appropriate, else reason from first
  principles").
- **`auto-design`** — when writing the supplementary figure or pursuing
  the AutoDesign paper story.
- **`ISM-design-daniocell`** — when broadening reference-set scope
  beyond DanioDecima.
- **`support-mammalian`** — when the zebrafish prototype is solid and we
  want to demonstrate cross-organism generality (likely v1.1 or
  supplementary).
- **`census-de-tools-v2`** — next time we touch census-related code.
