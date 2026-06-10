> **SUPERSEDED** by `workstream-priority-2026-05-02-master.md`. Kept for revision history only.

# AgenticCRE Workstream Priority — TPM View

Generated: 2026-05-02

> Role of this doc: act as a Technical Program Manager. Force-rank the existing
> worktrees / branches against the **Minimum Viable Paper Product** (MVPP),
> prescribe a concrete action per workstream, and sequence the work over the
> next 4–6 weeks.

---

## 1. Defining the MVPP

The Minimum Viable Paper Product for the NeurIPS 2026 deliverable, given
`docs/project-positioning-strategy.md` and the SpatialAgent comparison:

```
A user types one free-text query. AgenticCRE clarifies, plans,
runs GPU-backed Decima ISM, evaluates the design with QC + motif + OOD,
and produces a paper-ready design report and an adversarial verification report.

Plus three figures:
  Figure 1 — architecture + interaction
  Figure 2 — objective-function benchmark (DONE, MHB 8-way + log_gap winner)
  Figure 3 — agent decision quality (Eval 1: plan quality), reproducibility,
             cross-oracle demo
```

**Anything not on the path to those three figures is not MVPP.**
That is the lens used below.

### MVPP gate criteria

Concrete acceptance for "MVPP achieved":

| # | Criterion |
|---|---|
| 1 | One free-text prompt produces a clean E2E run on H200 with `agenticcre stream`. |
| 2 | Skill matcher inlines a validated workflow without `/slash-command`. |
| 3 | Run produces, automatically: trajectory CSV(s), FASTA, motif report, Polygraph OOD report, `design_report.md`, `verification_report.md`. |
| 4 | Eval 1 (plan quality) reports accuracy on ≥10 targets. |
| 5 | Cross-oracle demo: same prompt against Decima vs gReLU/Borzoi runs without code change. |
| 6 | One `git worktree list` is reviewable in <30s — no >10 stale entries. |

---

## 2. Workstream inventory (one row per worktree / branch)

Counts:

- 14 active worktrees
- 1 open PR (#101 `peaks-parts-list`)
- 9 worktrees whose PR is already merged (just bookkeeping)
- 1 worktree with high-value unmerged substrate (`agent-architecture-design`)
- 1 worktree with private exploration commits (`ISM-design-daniocell`, 13 ahead)
- 1 worktree with private experiment archive (`auto-design` on `wip/v9-archive`)

> Source data: `docs/analysis/repo-status-2026-05-02.md`,
> `docs/analysis/worktree-detail-2026-05-02.json`,
> `docs/analysis/pr-history-timeline-2026-05-02.md`.

Decision codes used below:

| Code | Meaning |
|---|---|
| **MVPP-CRITICAL** | Blocks MVPP gate criterion 1–6. Active work this week. |
| **POST-MVPP** | Useful but not blocking. Plan after MVPP closes. |
| **PARK** | Has unique value (data, ideas, drafts) but not active work. Preserve, do not develop further. |
| **ARCHIVE-WORKTREE** | Already in `origin/main`; just remove the worktree. |
| **CLOSE/MERGE-PR** | Open PR needs a decision. |
| **DELETE-BRANCH** | Local branch with no unique value. |

### 2.1 Worktree ranking

| # | Workstream | Branch | Decision | Action | Effort | Why this priority |
|---|---|---|---|---|---|---|
| 1 | `agenticCRE` (current) | `feat/agent-stream-repl-logdir` | **MVPP-CRITICAL** | Commit/park the REPL+log-dir work as a small scoped PR, then **switch all dev to a new clean `main` worktree**. Do not start substrate work from this checkout. | 0.5 day | 51 commits behind main; building from here is risk. |
| 2 | `agenticCRE-agent-architecture-design` | `agent-architecture-design` | **MVPP-CRITICAL** | This is the rebranded `spatialagent-inspired` work (skill matcher + observation log + `synthesis_server.py`). Rebase on `origin/main`, split into **3 small PRs**: (a) skill matcher, (b) observation log, (c) synthesis server. | 3–5 days | Single highest-leverage merge for MVPP. Closes substrate gap to SpatialAgent. |
| 3 | (new) `qc-framework` | (to be created) | **MVPP-CRITICAL** | New branch off main. Build `src/agenticcre/sdk/qc.py` with composite QC report. Wire into validation specialist + `report_subagent`. | 3 days | Required for `verification_report.md` and for autonomous iterate-vs-finalize decisions. |
| 4 | (new) `skills-polish` | (to be created) | **MVPP-CRITICAL** | Add `triggers:`, `related_skills:`, `next_steps:` and sample outputs to the top 6 skills used by MVPP path: `cre-design`, `decima-optimize`, `decima-list-celltypes`, `jaspar-scan`, `polygraph-score`, `sequence-validation`. | 2 days | Skill matcher works only as well as the skill metadata. Required for natural-language MVPP. |
| 5 | `agenticCRE-eval-plan-quality` | `eval-plan-quality` | **MVPP-CRITICAL (use, don't develop)** | Already merged via PR #89. Worktree is bookkeeping. Use the framework on main to run **Eval 1** for Figure 3. Then `git worktree remove`. | 0 dev / 1 day to run | Provides Figure 3 panel A. The work already exists on main. |
| 6 | (E2E demo) | runs on main | **MVPP-CRITICAL** | After 1–4 land, execute one canonical run: `agenticcre stream "Design a midbrain-hindbrain-boundary enhancer at 16hpf with 3 seeds"` → archive the full artifact bundle as the canonical demo. | 1 day GPU + writeup | This *is* Figure 1 and the headline quote of the paper. |
| 7 | `agenticCRE-peaks-parts-list` | `peaks-parts-list` | **POST-MVPP** + **CLOSE/MERGE-PR decision** | PR #101 is open. Decide: (a) merge as scripts/docs only, or (b) close and archive the docs. **Recommendation: scripts-only PR, then archive the worktree.** | 0.5 day | Marker-gene peak query is useful but not on the MVPP critical path. Don't grow scope here. |
| 8 | `agenticCRE-ISM-design-daniocell` | `ISM-design-daniocell` | **PARK** | 13 unique commits, no PR. Likely cross-atlas exploration. Tag the commit, write a 1-page status note in `docs/research/`, then `worktree remove` and keep the branch on origin. | 0.5 day | Has unique scientific value but unclear whether it informs MVPP figures. Park, don't develop. |
| 9 | `agenticCRE-auto-design` | `wip/v9-archive` | **PARK + salvage** | V9 underperformed V8 (PR #74). Salvage: scoring-bug fix in `score_trajectory.py`, V4 design doc, report scripts. Write `docs/auto-design/V9_postmortem.md`, then archive the worktree. **Don't merge bulky logs.** | 1 day | AutoDesign is a P2 paper story, not MVPP. Preserve the lessons, not the artifacts. |
| 10 | `agenticCRE-manuscript-drafts` | `manuscript-drafts` | **MVPP-CRITICAL (slow burn)** | Treat as the persistent paper-writing worktree. Commit `docs/manuscript/` regularly. Don't merge into main until paper is camera-ready. | continuous | This is where the paper itself lives. Important. Just don't pollute main with it. |
| 11 | `agenticCRE-census` | `census-integration` | **ARCHIVE-WORKTREE** | PR #91 merged. Worktree adds nothing. `git worktree remove`. | 1 min | Already in main. |
| 12 | `agenticCRE-census-de` | `census-de-tools` | **ARCHIVE-WORKTREE** | PR #92 merged. Same as above. | 1 min | Already in main. |
| 13 | `agenticCRE-docs-update` | `docs/mammalian-census-claude-md` | **ARCHIVE-WORKTREE** | PR #95 merged. Remove worktree. | 1 min | Already in main. |
| 14 | `agenticCRE-support-mammalian` | `support-mammalian` | **ARCHIVE-WORKTREE** *with caveat* | PR #90 merged but the **gReLU smoke test plan + Borzoi 524kb input helper has not yet been validated on a real GPU**. Save `docs/reference/grelu-smoke-test-plan.md` to main if not already, run smoke test as a P1 task, then remove worktree. | 2 days (smoke test only) | Cross-oracle demo (Figure 3 panel B) depends on a real Borzoi run succeeding. |
| 15 | `agenticCRE-polygraph` | `polygraph` | **ARCHIVE-WORKTREE** | PR #88 merged. Remove. | 1 min | Already in main. |
| 16 | `agenticCRE-design-seq-examples` | `design-seq-examples` | **ARCHIVE-WORKTREE** | PR #86 merged. Remove. | 1 min | Already in main. |
| 17 | `agenticCRE-seed-exploration` | `seed-exploration-pareto` | **ARCHIVE-WORKTREE** | PR #87 merged. Remove. | 1 min | Already in main. |

### 2.2 Local-only branches without worktrees

| Branch | Status | Decision |
|---|---|---|
| `auto-design` | upstream gone (deleted on origin), PR #82 merged | **DELETE-BRANCH** |
| `census-de-tools-v2` | local-only, no PR, no upstream | **DECIDE**: ask scientist whether `census_browse` improvements here are unique vs `census-de-tools`. If duplicate, **DELETE-BRANCH**. |
| `chore/consolidate-ci-tooling` | PR #84 merged | **DELETE-BRANCH** |
| `feat/motif-scan-plots` | PR #93 merged | **DELETE-BRANCH** |
| `feat/motif-scan-tool` | PR #81 merged, 2 unique commits behind | **DELETE-BRANCH** (commits superseded by #93/#94) |
| `feat/tf-dense-regions` | PR #94 merged | **DELETE-BRANCH** |
| `fix/slurm-unique-job-dirs` | PR #85 merged | **DELETE-BRANCH** |
| `manual-run` | PR #46 merged | **DELETE-BRANCH** |
| `seed-seq-init` | PR #18 merged, upstream gone | **DELETE-BRANCH** |

### 2.3 What this looks like after cleanup

Target state in 1 week:

```
git worktree list

agenticCRE                                main           (clean, primary dev)
agenticCRE-manuscript-drafts              manuscript-drafts
agenticCRE-agent-architecture-design      agent-architecture-design   (active until 3 PRs land)
agenticCRE-auto-design                    wip/v9-archive              (PARK)
agenticCRE-ISM-design-daniocell           ISM-design-daniocell        (PARK)
```

Five entries, each with a clear job. Down from 14.

---

## 3. Sequencing — what to do, in order

### Week 1: Cleanup + canonical main worktree

This week's only job is to make subsequent work safe and fast. No scientific
features yet.

**Day 1 — Repo hygiene**

1. **Preserve current analysis docs** (this file, `docs/analysis/*-2026-05-02.md`,
   `docs/strategy/*`) into a small standalone PR off `origin/main`.
2. **Decide fate of `feat/agent-stream-repl-logdir` REPL feature**:
   - if shippable: small scoped PR
   - if WIP: park on a feature branch, do not block MVPP
3. **Create clean main worktree**:
   ```bash
   git worktree add ../agenticCRE-main main
   ```
   Make this the new working directory for all MVPP work.

**Day 2 — Worktree cleanup pass**

Run, after confirming each PR is in `origin/main`:

```bash
for wt in census census-de docs-update support-mammalian \
          polygraph design-seq-examples seed-exploration; do
  git worktree remove "../agenticCRE-${wt}"
done
```

Then delete merged local branches:

```bash
for b in auto-design chore/consolidate-ci-tooling \
         feat/motif-scan-plots feat/motif-scan-tool feat/tf-dense-regions \
         fix/slurm-unique-job-dirs manual-run seed-seq-init; do
  git branch -D "$b"
done
```

This removes 7 worktrees and 8 stale branches in ~10 minutes.

**Day 3 — Decisions on parked work**

For each of `peaks-parts-list (#101)`, `ISM-design-daniocell`,
`auto-design wip/v9-archive`, write a 1-page status note in `docs/parked/`
explaining what's there and what we'd do if we resume. Then close PR #101 or
merge it as scripts-only.

**Day 4–5 — Rebase substrate**

Rebase `agent-architecture-design` onto fresh `origin/main`. Split into 3
draft PRs:

- PR-A: `SkillRegistry` + matcher hook in `agent.py`
- PR-B: `observation_log.jsonl` extension to `FileLoggingHooks`
- PR-C: `synthesis_server.py` with `report_subagent` + `verification_subagent`

Each ≤ 800 LOC, each with tests. None depends on the others to merge except
that PR-C uses the observation log added in PR-B.

### Week 2: Substrate lands

- Land PR-A, PR-B, PR-C in order.
- Add MCP `synthesis` server to `mcp_servers` in `_build_options`.
- Verify on H200: hooks fire, `observation_log.jsonl` populates,
  `report_subagent` produces a `design_report.md` from a previous trajectory CSV.

### Week 3: QC framework + skills polish

- Land `qc-framework` PR.
- Land `skills-polish` PR for the top 6 skills.
- Update `validation-specialist` to consume `CREQualityReport`.
- Verify QC dictionary appears in `design_report.md`.

### Week 4: Canonical E2E demo

- Run the canonical command on H200.
- Confirm artifacts: trajectory CSVs, FASTA, motif report, Polygraph OOD report,
  `design_report.md`, `verification_report.md`, replay command.
- Capture this run as **Figure 1**.
- Archive in `examples/canonical_mhb_3seeds/`.

### Week 5: Eval 1 + cross-oracle

- Use the eval framework from PR #89 to run Eval 1 across 10 design targets.
- Plot accuracy panel for **Figure 3A**.
- Run cross-oracle demo: MHB 16hpf with Decima, then again with gReLU/Borzoi
  human neural. Plot side-by-side for **Figure 3B**.
- Run reproducibility test: 10 runs of the same prompt for **Figure 3C**.

### Week 6: Buffer / paper figures / smoke-test gReLU

- Borzoi smoke test (T1/T2/T3 from `grelu-smoke-test-plan.md`) if not done.
- Generate final figure assets in `docs/manuscript/figures/`.
- One full paper-draft pass.

---

## 4. Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Substrate PRs get bigger than planned and stall | Medium | High | Force ≤800 LOC limit per PR. Split aggressively. |
| `agent-architecture-design` rebase has conflicts with merged motif/census/grelu changes | Medium | Medium | Allocate full day for rebase (Day 4). Cherry-pick if needed instead of rebase. |
| Borzoi smoke test fails on real GPU (model load, 524kb input, OOM) | Medium | Medium | Keep cross-oracle demo as P1, not MVPP-blocking. Decima-only is acceptable for first paper. |
| Eval 1 accuracy is low (<70%) | Low | High | Iterate prompts; ablation on skill matcher on/off. Eval framework already exists. |
| Hook IPC bugs resurface in synthesis flow | Medium | Medium | Lean on `rebuild_from_tool_calls()` fallback. Already handled this in PR #50. |
| User accidentally develops on stale `feat/agent-stream-repl-logdir` worktree | High | High | Day 1 task is to make a new clean main worktree and physically rename the old one to `agenticCRE-old/`. |
| AutoDesign V9 work feels "wasted" if archived without merging | Medium | Low | Write the postmortem doc; the science already exists in PR #74. The archive is documentation, not deletion. |

---

## 5. Decisions only the scientist can make

These are explicitly on the user's plate, not the TPM's:

1. **NeurIPS submission deadline?** Sequencing assumes ~6 weeks. If shorter, drop cross-oracle and gReLU smoke test from MVPP.
2. **Open-source / public demo required?** Affects whether `manuscript-drafts` should ever merge to main.
3. **PR #101 (peaks-parts-list)** — merge as scripts-only or close?
4. **`census-de-tools-v2`** — anything in here that isn't in #92? If no, delete.
5. **`auto-design` paper story** — is it in the MVPP paper at all? If yes, "Figure 4" supplement; if no, archive.
6. **Cross-oracle scope** — Decima vs Borzoi-human, or also Borzoi-mouse?
7. **Wet-lab feedback loop** — for this paper, or future?

---

## 6. RACI snapshot

For this campaign:

| Activity | Responsible | Accountable | Consulted | Informed |
|---|---|---|---|---|
| Repo cleanup (Week 1) | TPM (this doc) | scientist | — | team |
| Substrate PRs (A/B/C) | scientist + Claude Code | scientist | TPM | team |
| QC framework | scientist | scientist | TPM | team |
| Skills polish | scientist | scientist | — | — |
| E2E demo | scientist | scientist | TPM | team |
| Eval 1 | scientist | scientist | domain reviewer | team |
| Paper figures | scientist | scientist | senior advisor | — |

---

## 7. Stop list

Things AgenticCRE should explicitly **not** do during MVPP:

- ❌ Migrate to LangGraph or LangChain.
- ❌ Build a Streamlit GUI like CellVoyager.
- ❌ Add a campaign database (defer to P1).
- ❌ Build the active-learning wet-lab loop (P2).
- ❌ Add new model backends (Enformer, AlphaGenome, additional MPRA).
- ❌ Open new research worktrees before the existing 14 are triaged.
- ❌ Refactor the SDK / MCP / SLURM layer.

Each of these has a real upside. None is on the MVPP critical path.

---

## 8. One-paragraph summary

> Pause every workstream that isn't on the path to the three paper figures.
> Keep one main dev worktree, one manuscript worktree, and one substrate
> worktree. Land 3 small substrate PRs (skill matcher, observation log,
> synthesis subagents), 1 QC framework PR, and 1 skills-polish PR. Run one
> canonical E2E demo. Run Eval 1 with the framework that's already merged.
> Park AutoDesign and ISM-DanioCell with one-page postmortems instead of
> developing them. Decide PR #101 in week 1. Treat everything else as P2.
