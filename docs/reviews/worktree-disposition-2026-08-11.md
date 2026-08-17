# Worktree disposition, 2026-08-11

Scope: engineering and git state of every worktree, for the V1 preprint (Nature Methods
Brief Communication, ~2026-08-31).

**This document deletes nothing and authorizes nothing.** It is a decision record. The user
executes the pruning as one reviewed batch. `compbio-v1` rules on scientific value;
`mlopt-audit` rules on the optimizer worktrees. Their holds are folded in below and are
treated as authoritative. My own authority is docs only: no `src/` edits, no deletions.

## Snapshot time and the standing rule

**The inventory is a snapshot taken 2026-08-11 between 21:20Z and 21:40Z. It counted 69
worktrees** — the root plus 68 siblings, from `git worktree list --porcelain`. The count is
already out of date by design. Worktrees created after the snapshot, all active and PROTECTED:

- `agenticCRE-notochord-land` [`analysis/notochord-offtarget-land`] — confirmed present, landing
  the off-target audit. The count is 70 as of this revision.
- `agenticCRE-ledidi-fix` [`fix/ledidi-encoding`] — `mlopt-audit`, fixing a confirmed bug. Not
  yet present when I last checked.
- possibly one more from `compbio-v1` for a prompt-vocabulary fix.

Read every count below as "at snapshot time", and re-run `git worktree list` and
`squeue -u $USER` before executing anything.

### Status of the never-delete-worktrees rule

Project memory carries `feedback_never_delete_worktrees.md` as a hard rule. **It no longer
governs.** The user was shown that rule verbatim in a three-option question at the start of
this session and chose "prune for real" over "report only" and over "prune only
fully-merged". Both other teammates raised the rule unprompted, so it is recorded here to
stop anyone re-litigating it.

The reason nothing is deleted in this session is separate and downstream: the permission
classifier blocked delegating irreversible deletion to a subagent, and the PI accepted that
rather than working around it. So the prune list below is a proposal for the user to execute.
It is not a rule violation, and it is not a rule I may act on myself.

## Method

- Worktree list from `git worktree list --porcelain`.
- Ahead test: `git log origin/main..HEAD`. Empty output means nothing ahead. I did not use
  `git rev-list --left-right --count`, which over-reports for merge-commit-merged branches.
- Merged test: `git merge-base --is-ancestor HEAD origin/main`.
- Path-presence test: `git cat-file -e <treeish>:<path>` before any `rev-parse`.
- Data size: `du -sk` on `results/`, `logs/`, `outputs/`, and `analysis/*/outputs/` per worktree.
- PR state: `gh pr list --state all --limit 300`, newest PR per head branch.
- `origin` fetched at the start of the session.

## Corrections to the brief

| Brief said | Measured |
|---|---|
| 71 worktrees | **69 at snapshot time** — root plus 68 siblings. I re-ran `git worktree list --porcelain` to confirm. Two more have been created since |
| PR #235 open | **Merged** 2026-08-11 21:10Z; branch now contained in main |
| 5 open PRs: #235/#234/#233/#221/#220 | 5 open at snapshot, different set: **#236**/#234/#233/#221/#220. #236 (`cre-designbench`) was not in the brief. **#237** (`analysis/notochord-offtarget-land`) opened during this session, acting on this report's top recommendation — 6 open now |
| credb array has 4 PENDING (18, 22, 25, 29) | **3 PENDING** (22, 25, 29). Task 18 COMPLETED. WorkDir confirmed as `agenticCRE-cre-designbench` |
| `results/notochord_16hpf/` is gitignored live data | **Does not exist** in any of the 69 worktrees |

## Headline findings

**An unmerged negative result contradicts a recommendation `main` still carries.**
`agenticCRE-notochord-design` is one commit ahead of main:
`86475fc analysis(notochord): off-target audit FAILS both pIGLET14a designs` (2026-07-06).
It adds a 242-line `offtarget_audit.json`, the audit script, and 15 lines of lessons. No PR
exists.

`compbio-v1` reviewed it and ruled: land it. Their reason is sharper than mine was. Main's
`analysis/notochord-16hpf/multisite/README.md` states the audits "were NOT run here", while the
branch states both pIGLET14a designs FAIL and "overturns the earlier 'ship
col2a1b_pIGLET14a' recommendation". So `main` currently carries a shipping recommendation that
the unmerged branch falsifies. The audit numbers, quoted from `compbio-v1`'s ledger:

| Design | T | Cell types above 50% of target | Worst off-target |
|---|---|---|---|
| `ihhb_pIGLET14a` | 3.2709 | 20 | brain, 64.9% |
| `col2a1b_pIGLET14a` | 3.0987 | 12 | head mesenchyme, 59.5% |

**Notochord raw results are not in any worktree, and the committed bundle is incomplete.**
A glob of `agenticCRE*/results/notochord*` returns nothing, so no worktree holds them and
`notochord-design` has 108 KB of logs and no `results/`.

I first concluded from this that the committed `analysis/notochord-16hpf/` bundle was the
complete evidence of record. **That was wrong.** `compbio-v1` found the run output on scratch,
and I confirmed it:

```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf/
  job_34656296/session_20260701_234910_3be1390a/
    interpretation_report.json          99,384 B   Jul  2 08:56
    interpretation_report.round_0.json  96,700 B   Jul  2 08:50
```

`git ls-tree -r origin/main -- analysis/notochord-16hpf/` returns 12 files and no
interpretation report. `git ls-tree -r origin/main | grep -c interpretation_report` returns
**0** — no file of that name is committed anywhere in the repo. So the 3→0 self-correction
result, which `compbio-v1` calls the strongest asset in the paper, survives on `main` as prose
only. The structured data behind it is 196 KB sitting outside git on a scratch filesystem.

This is not a worktree risk and it changes no prune verdict. It is recorded here because a
scratch filesystem is the wrong place for the only copy of a headline result.

**The Fig 2a second oracle was never merged, and its experiment is mis-specified.** `crested`
is 17 commits and 3,229 insertions across 22 files — `oracles/crested.py`,
`crested_server.py`, SDK tools, a SKILL.md, and six test files. None of it is on main. No PR
was ever opened. Last commit 2026-06-04.

`compbio-v1` separately found that the cross-oracle experiment inside that worktree designed
for `midbrain` at 14 hpf and scored against `midbrain hindbrain boundary` at 16 hpf — different
labels, and the design target has no head at 14 hpf at all. Their conclusion, which I adopt:
the plumbing is worth landing and the result is not worth citing. Push the branch as
preservation, not endorsement. That splits FINISH item 0 (push, 3 minutes, do it now) from item
12 (rebase and land the code, 3–6 hours, optional for V1).

**`ledidi_tools.py` carries two independent defects, and one is confirmed.**

The confirmed one is `mlopt-audit`'s, verified by the PI: the file decodes one-hot as
`['A','T','C','G']` while the installed gReLU encodes `['A','C','G','T']`. C and T swap on
every decode, corrupting 74.5% of sequence. That invalidates the Ledidi arm of the benchmark
behind PR #235. The user chose to fix and rerun. Work is under way in
`agenticCRE-ledidi-fix`.

The second is mine, and `mlopt-audit` has now settled its provenance — **the direction is the
opposite of what I flagged.** `agenticCRE-mhb-optimizer-benchmark` has one dirty tracked file,
the same `ledidi_tools.py`, with an uncommitted patch adding a `cargo_seq` parameter so the
insert becomes `sequence + cargo_seq`. I reported that `origin/main` has no `cargo_seq` and
still inserts bare `sequence` at lines 387-389, and raised the possibility that Ledidi alone was
scored in a cargo-free construct. I could not establish which binary produced the published
−0.02.

They established it, from `analysis/mhb-optimizer-benchmark/outputs/ledidi/`: the patch mtime is
2026-06-16 11:20:46; job 34270118 failed at 11:26 on a **pro6000 sm_120** node with the CUDA
"no kernel image" crash this project documents; job 34270362 succeeded at 11:37 and logged
`final log_gap=-0.0174`, the published value. The decisive point is that
`run_optimizer.py:177` passes `cargo_seq=cargo`, so an unpatched binary would have raised
`TypeError: unexpected keyword argument`. No TypeError appears and the run completed.

So **the published run used the patched file, and there is no cargo-free confound in the
−0.02.** My concern does not apply to that number. Two things survive from it:

- The patch was **incomplete**, and that half of the confound was live. It changed the sequence
  to element+cargo at `:389` but left the wrapper mask element-only at `:316`
  (`element_length = 200`). The model saw a 917 bp insert with 200 bp marked — 717 positions of
  mask mismatch during optimisation, against a `predict_activity` that masks the full span.
  That is `mlopt-audit`'s defect L4, and the provenance work is what pins it to the published run.
- The published Ledidi arm is a **rerun after a node-type failure**, which is worth knowing when
  reading the wall-clock numbers in SI-3.

`mlopt-audit` is folding the cargo patch into `fix/ledidi-encoding` together with the base-order
fix and the mask fix. All three must land together: cargo alone leaves the mask mismatch, and
base-order alone leaves Ledidi in a different construct from ISM. **Do not clean or remove
`agenticCRE-mhb-optimizer-benchmark` until they confirm the branch carries the patch.**

**A worktree that looked finished produced a published number that was wrong.** That is the
general lesson from the Ledidi bug, and it changes how this report classifies. A SUNSET
verdict asserts that a worktree's outputs need no further scrutiny. Five worktrees produced
numbers that appear in a committed figure or doc and have had no verification pass, so they
are listed under KEEP — UNVERIFIED PUBLISHED NUMBER rather than SUNSET. `mhb-optimizer-benchmark` is the
worked example of why.

**`crested` — RESOLVED.** This was the report's top item for most of the session: 17 commits
and 3,229 lines of the Fig 2a second oracle existed only on one disk, with no `origin/crested`
ref. It is now pushed. `origin/crested` carries **18** commits, local and remote in sync, and the
extra commit `cb70424` promoted the cross-oracle output out of gitignored `results/` into
`analysis/crested-cross-oracle/` (`decima_crossval.json` plus a README, 163 lines). That file was
the only cross-oracle output in existence and it is now tracked. No PR is open for the branch,
which is correct — preservation was the goal, not merging, and `compbio-v1` has ruled the
experiment mis-specified and its numbers not citable. The code remains the only second-oracle
implementation.

One unmerged branch still has a stale remote: `mhb-agent-demo`, 131 local commits not on origin.
`artifact-backfill` also shows 4, but those are superseded, so only `mhb-agent-demo` needs a
push.

**No single-copy scientific artifact remains at risk.** The three that were — the notochord
interpretation reports, the reproducibility per-run data, and the CREsted cross-oracle output —
are all now in git.

**Disk is not a reason to prune.** 50 of 69 worktrees hold zero bytes of gitignored data.
The total is about 1.26 GB, and 83% of it sits in the PROTECTED root worktree.

**Stashes are safe.** Seven stashes exist in the shared git directory and appear from every
worktree. Removing a worktree does not lose them.

## What promotion cannot save

`finish-worktree` and `scripts/sync_worktree_artifacts.py` copy committed-artifact classes:
curated figures, docs, and small design bundles. Heavy gitignored data is by design **not**
promoted — that is the rule, not a gap in the tooling.

So running promotion first does not make a data-heavy worktree safe to remove. Where a
worktree's only remaining value is its gitignored `results/`, `logs/`, or
`analysis/*/outputs/`, promotion is irrelevant to the decision and the only alternative to
keeping the directory is a GPU rerun. The user has not approved any GPU run. Nothing in this
report should be read as "promote, then delete safely" for those worktrees.

This is why the `du` figures below are load-bearing rather than decoration. Both teammates
are reasoning about irreversible loss. **Every worktree in a prune batch that holds non-empty
`results/`, `logs/`, or `analysis/*/outputs/` carries an explicit justification line**, and
worktrees whose data exists in no other copy are held out of the batches entirely.

## Verdict counts

At snapshot time, 69 worktrees.

Verdict labels as they appear in the table below, which partition all 69:

| Verdict | Count |
|---|---|
| SUNSET | 35 |
| KEEP | 14 |
| FINISH | 7 |
| PROTECTED | 8 |
| KEEP — UNVERIFIED PUBLISHED NUMBER | 5 — produced a published number, never verified |
| ESCALATE | 0 — all resolved |

35 + 14 + 7 + 8 + 5 = 69. Nothing is removable except the 35 SUNSET; the other 34 are keeps.

The FINISH-ONE-THING table further down lists 13 steps, more than the 7 rows labelled FINISH,
because several steps belong to PROTECTED worktrees with open PRs, and `crested` moved to KEEP
once its branch was pushed.
`mlopt-audit`'s 7 remaining holds also cut across labels: `si3-optimizer-figure` is PROTECTED,
`mhb-optimizer-benchmark` and `auto-design` are FINISH, and the rest are KEEP. They released
`wrap-optimizer-followups`.

`compbio-v1` cleared three worktrees after the first draft, moving all into SUNSET:
`design-seq-examples` (was ESCALATE), `eval-plan-quality` (was KEEP as one of the four eval
worktrees), and `mhb-demo-followup` (was ESCALATE). No ESCALATE items remain.

## Teammate holds, as received

**`mlopt-audit` — 7 worktrees after their sign-off.** Settling whether AdaLead (~0.05) and
Ledidi (−0.02) are buggy needs the raw trajectory CSVs and SLURM logs that live gitignored
inside these directories. If they go, the only route back is an unapproved GPU rerun.

`optimizer-deep-dive`, `mhb-optimizer-benchmark`, `si3-optimizer-figure`,
`full-exec-benchmark`, `auto-design` [`wip/v9-archive`], `crested`, `pareto-mhb`.

They answered my two questions and released one:

- **`wrap-optimizer-followups` — signed off, dropped from the hold list.** 0 bytes gitignored,
  merged as PR #205, branch content is enough. It is the one of the five they do not need live.
  It remains KEEP for other reasons, not their hold.
- **`full-exec-benchmark` — directory must stay live.** 1.2 MB under `results/`, only copy.
  Branch content is not enough.
- **`si3-optimizer-figure`** — hold until their correction PR lands, since it corrects merged
  material that came from there.
- **`auto-design`** — `harmonize.py:98` reads it **by absolute path** for the seed42 ISM, SA and
  AdaLead trajectories. Removing the directory breaks regeneration of the benchmark table. That
  is a code dependency, not a preference, and it is a second live path dependency in this repo
  alongside `ISM-design-daniocell`.

**`compbio-v1`** independently holds `crested` and `pareto-mhb`, so those two are double-held.

## Inventory

Ordered by commits ahead of `origin/main`, then by date. `AH` = commits ahead. `MRG` = HEAD
is an ancestor of `origin/main`. `DATA` = gitignored bytes under `results/`, `logs/`,
`analysis/*/outputs/`. `D/U` = dirty tracked files / untracked files.

| Worktree (`agenticCRE-`…) | Branch | Last commit | AH | MRG | PR | DATA | D/U | Verdict | Rationale |
|---|---|---|---|---|---|---|---|---|---|
| *(root)* `agenticCRE` | `main` | 2026-08-11 | 0 | YES | — | 1051 MB | 0/5 | **PROTECTED** | Main-tracking worktree |
| `cre-designbench` | `cre-designbench` | 2026-08-11 | 17 | NO | 236 OPEN | 92 MB | 0/0 | **PROTECTED** | 3 PENDING credb tasks; Fig 2a evidence |
| `human-mouse-v2` | `agent-human-mouse-v2` | 2026-08-11 | 19 | NO | 234 OPEN | 1 MB | 0/0 | **PROTECTED** | Open PR; mammalian track |
| `si-figures` | `si-figures` | 2026-08-11 | 9 | NO | 233 OPEN | 0 | 0/0 | **PROTECTED** | Open PR; tests green |
| `checkpoint-paths` | `fix/checkpoint-paths-propagation` | 2026-07-05 | 1 | NO | 221 OPEN | 0 | 0/0 | **PROTECTED** | Open PR |
| `async-ism-guard` | `fix/async-ism-guard` | 2026-07-05 | 1 | NO | 220 OPEN | 0 | 0/0 | **PROTECTED** | Open PR |
| `ISM-design-daniocell` | `ISM-design-daniocell` | 2026-05-18 | 1 | NO | 138 M | 0 | 0/0 | **PROTECTED** | CLAUDE.md PYTHONPATH dependency (V3 DanioCell task schema) |
| `si3-optimizer-figure` | `si3-optimizer-figure` | 2026-08-11 | 0 | YES | 235 M | 0 | 0/0 | **PROTECTED** | Single-copy data nearly lost once; `mlopt-audit` hold |
| `crested` | `crested` | 2026-06-04 | 18 | NO | — | 0.1 MB | 0/0 | **KEEP** | Only second-oracle implementation; 3,229 lines still unmerged to main. Held by **both** teammates. Branch now **pushed** — `cb70424` also tracked the cross-oracle output |
| `notochord-design` | `notochord-design` | 2026-07-06 | 1 | NO | 217 M | 0.1 MB | 0/10 | **FINISH** | Off-target audit failure unmerged; 10 untracked run scripts |
| `biologist-peaks-distal` | `biologist-peaks-distal` | 2026-05-27 | 4 | NO | 166 M | 0 | 0/0 | **FINISH** | Fig 1 ceiling-panel validation docs unmerged |
| `mhb-optimizer-benchmark` | `docs/figure-index-optimizer-benchmark` | 2026-06-16 | 0 | YES | 199 M | 0.2 MB | 1/0 | **FINISH** | Uncommitted Ledidi cargo patch; `mlopt-audit` hold |
| `eval-v2` | `docs/eval-v2-hard-benchmark` | 2026-05-29 | 3 | NO | 169 M | 0 | 0/0 | **FINISH** | 3 doc commits unmerged (hard-benchmark design) |
| `peaks-parts-list` | `peaks-parts-list` | 2026-05-06 | 2 | NO | 102 M | 9 MB | 0/0 | **FINISH** | 2 doc commits unmerged (agent-reasoning plan) |
| `mhb-agent-demo` | `mhb-agent-demo` | 2026-07-01 | 1 | NO | 183 M | 4 MB | 0/0 | **FINISH** | Un-archives demo to `scripts/demos/mhb_16hpf/` |
| `auto-design` | `wip/v9-archive` | 2026-04-22 | 1 | NO | — | 8 MB | 0/0 | **FINISH** | V9 parked archive, 118 files unmerged. `mlopt-audit` hold — 8 MB of trajectory data it needs for the AdaLead question |
| `mhb-demo-followup` | `mhb-demo-followup` | 2026-06-11 | 1 | NO | 186 M | 0 | 0/0 | SUNSET | **Cleared by `compbio-v1`.** 0 bytes, merged. Abandon its unmerged commit (16,660 lines of raw logs); summaries already committed at `examples/mhb_16hpf_demo_run/` |
| `optimizer-deep-dive` | `optimizer-deep-dive` | 2026-06-17 | 0 | YES | 201 M | 8 MB | 0/0 | **KEEP** | `mlopt-audit` hold |
| `full-exec-benchmark` | `fix/opt-inits-cap` | 2026-06-12 | 0 | YES | 194 M | 1 MB | 1/0 | **KEEP** | `mlopt-audit` hold; 1-line uncommitted spec edit |
| `wrap-optimizer-followups` | `wrap-optimizer-followups` | 2026-06-24 | 0 | YES | 205 M | 0 | 0/0 | **KEEP** | `mlopt-audit` **released** this one: 0 bytes, branch content is enough. Keep for browsability only |
| `pareto-mhb` | `pareto-master-mhb` | 2026-05-05 | 0 | YES | 110 M | 0 | 0/3 | **KEEP** | Held by **both** teammates; 3 untracked files already on main |
| `seed-exploration` | `seed-exploration-pareto` | 2026-04-14 | 0 | YES | 87 M | 14 MB | 0/0 | **KEEP** | Scientific record |
| `no-harness-baseline` | `no-harness-baseline` | 2026-06-04 | 0 | YES | 177 M | 0.4 MB | 0/0 | **KEEP** | Paper 2a/2b record |
| `mlscientist-scaffold` | `mlscientist-scaffold-defaults` | 2026-07-03 | 0 | YES | 218 M | 0 | 0/0 | **KEEP** | Scaffold-defaults record |
| `eval-run` | `eval-run` | 2026-05-23 | 0 | YES | 153 M | 0 | 1/2 | **KEEP** | Eval record; uncommitted scorer edit + plot script |
| `eval-plan-quality` | `eval-plan-quality` | 2026-05-06 | 0 | YES | 89 M | 0 | 0/0 | SUNSET | **Cleared by `compbio-v1`.** Its 1 ahead commit is a duplicate — the lit review is on main at `docs/archive/evaluation/` |
| `eval-reasoning-traces` | `eval-reasoning-traces` | 2026-07-20 | 0 | YES | — | 0 | 0/0 | **KEEP** | Eval record |
| `polygraph` | `polygraph` | 2026-04-21 | 0 | YES | 88 M | 0 | 0/0 | **KEEP** | Contamination evidence trail |
| `polygraph-failclose` | `fix/polygraph-fail-closed` | 2026-07-23 | 0 | YES | 228 M | 0 | 0/0 | **KEEP** | Contamination evidence trail |
| `polygraph-references` | `feat/polygraph-real-references` | 2026-07-27 | 0 | YES | 229 M | 0 | 0/0 | **KEEP** | Contamination evidence trail |
| `polygraph-followups` | `chore/polygraph-followups` | 2026-07-27 | 0 | YES | 230 M | 0 | 0/0 | **KEEP** | Contamination evidence trail |
| `design-seq-examples` | `design-seq-examples` | 2026-04-14 | 0 | YES | 86 M | 0 | 0/0 | SUNSET | **Cleared by `compbio-v1`.** Source artifacts on main via PR #86. Adaxial was a weak target anyway — the checkpoint exposes `adaxial cell` at 2 of 10 timepoints against `notochord` at 8 of 10 |
| `pr-b-schemas` | `feat/pr-b-workflow-schemas` | 2026-05-07 | 0 | YES | 118 M | 0 | 0/0 | SUNSET | Merged refactor PR; `compbio-v1` cleared |
| `pr-c-rename` | `feat/pr-c-role-based-rename` | 2026-05-07 | 0 | YES | 123 M | 0 | 0/0 | SUNSET | Merged refactor PR; `compbio-v1` cleared |
| `pr-d-skills-tree` | `feat/pr-d-skills-tree` | 2026-05-08 | 0 | YES | 128 M | 0 | 0/1 | SUNSET | Merged; 1 untracked stray CSV |
| `pr-e1-tf-yaml` | `feat/pr-e1-tf-roles-yaml` | 2026-05-07 | 0 | YES | 117 M | 0 | 0/0 | SUNSET | Merged refactor PR; `compbio-v1` cleared |
| `pr-e2-comp-bio` | `feat/pr-e2-comp-bio-tools` | 2026-05-08 | 0 | YES | 127 M | 0 | 0/0 | SUNSET | Merged refactor PR; `compbio-v1` cleared |
| `pr-f-master-report` | `feat/pr-f-master-report` | 2026-05-08 | 0 | YES | 130 M | 0 | 0/0 | SUNSET | Merged refactor PR; `compbio-v1` cleared |
| `docs-agent-board` | `docs/agent-board-m1-design` | 2026-07-30 | 0 | YES | 232 M | 0 | 0/0 | SUNSET | Merged docs; `compbio-v1` cleared |
| `docs-claudemd-pr166` | `docs/claudemd-pr166` | 2026-05-30 | 0 | YES | 171 M | 0 | 0/0 | SUNSET | Merged docs; `compbio-v1` cleared |
| `docs-update` | `docs/mammalian-census-claude-md` | 2026-05-01 | 0 | YES | 95 M | 0 | 0/0 | SUNSET | Merged docs; `compbio-v1` cleared |
| `fix-kwargs` | `fix/agent-duplicate-kwargs` | 2026-06-04 | 0 | YES | 179 M | 0 | 0/0 | SUNSET | Merged fix; `compbio-v1` cleared |
| `fix-stale-tests` | `fix/stale-tests` | 2026-06-05 | 0 | YES | 178 M | 0 | 0/0 | SUNSET | Merged fix; `compbio-v1` cleared |
| `ci-fix` | `fix/test-paths-hpc-robust` | 2026-07-06 | 0 | YES | 224 M | 0 | 0/0 | SUNSET | Merged fix; `compbio-v1` cleared |
| `main` | `chore/main-root-cleanup` | 2026-05-19 | 0 | YES | 143 M | 0 | 0/0 | SUNSET | Soft-retired since 2026-05-19; `compbio-v1` cleared |
| `ui-redesign` | `ui-redesign` | 2026-07-01 | 0 | YES | 219 M | 15 MB | 0/9 | SUNSET | Merged; extract 68 KB biologist session first |
| `skill-review-gpt55` | `review/gpt55-skill-curation` | 2026-05-08 | 0 | YES | — | 0 | 1/1 | SUNSET | Review landed at `docs/archive/design/skill-reviews/` |
| `artifact-backfill` | `artifact-backfill` | 2026-06-12 | 4 | NO | 190 M | 0 | 0/0 | SUNSET | Fully superseded — see below |
| `artifact-promotion` | `chore/flatten-figure-subfolders` | 2026-06-15 | 0 | YES | 196 M | 0 | 0/0 | SUNSET | Merged |
| `census` | `census-integration` | 2026-04-30 | 0 | YES | 91 M | 0 | 0/0 | SUNSET | Merged |
| `census-de` | `census-de-tools` | 2026-04-30 | 1 | NO | 92 M | 0 | 0/0 | SUNSET | Ahead commit is the pre-squash original of PR #92 |
| `census-clarification` | `feature/census-clarification` | 2026-05-30 | 0 | YES | 172 M | 0.3 MB | 0/1 | **KEEP-UNVERIFIED** | Produced the 4 pre-ISM dry-run validations cited for the PR #172 gate. 356 KB of logs is the only copy |
| `agent-architecture-design` | `agent-architecture-design` | 2026-04-14 | 0 | YES | 0 | 3/7 | 3/7 | SUNSET | Pre-refactor originals; see the salvage table |
| `agent-eval-lit` | `agent-eval-lit-review` | 2026-05-06 | 0 | YES | 112 M | 0 | 0/0 | SUNSET | Merged |
| `agent-replay` | `feat/agent-replay-cli` | 2026-05-14 | 0 | YES | 136 M | 0 | 0/0 | SUNSET | Merged |
| `code-review-2026-05-30` | `debug/agent-code-review-2026-05-30` | 2026-06-02 | 0 | YES | 176 M | 44 MB | 0/0 | **KEEP-UNVERIFIED** | Produced the "all 4 PASS" 3-prompt rerun result. 44 MB of agent logs is the only evidence for it |
| `curation-review` | `docs/human-curation-review-queue` | 2026-05-07 | 0 | YES | 119 M | 0 | 0/0 | SUNSET | Merged |
| `faithfulness` | `docs/faithfulness-analysis` | 2026-06-05 | 0 | YES | 181 M | 1 MB | 0/1 | **KEEP-UNVERIFIED** | Produced the tool-faithfulness F1 numbers in `docs/research/` (PRs #180/#181). 1.3 MB of results is the only copy |
| `headless-grounding` | `feat/eval-resolution-tooling` | 2026-06-27 | 0 | YES | 212 M | 16 MB | 0/0 | **KEEP-UNVERIFIED** | Produced the N=15 / 120-run resolution eval in `docs/evaluation/`. 16 MB of logs is the only copy and memory says do not re-run |
| `m6.3-bundle` | `docs/canonical-m6.3-bundle` | 2026-05-09 | 0 | YES | 133 M | 0 | 0/0 | SUNSET | Merged |
| `m6.3-canonical` | `chore/m6.3-canonical-run` | 2026-05-09 | 0 | YES | 132 M | 0 | 0/10 | **KEEP-UNVERIFIED** | Produced the canonical M6.3 bundle numbers (job 32573335) committed under `examples/`. 10 untracked analysis scripts are the only record of how |
| `mammalian` | `feature/mammalian-design` | 2026-05-30 | 0 | YES | — | 0.1 MB | 0/0 | SUNSET | Superseded by PRs #150–#164 and #234 |
| `manuscript-drafts` | `manuscript-drafts` | 2026-05-01 | 0 | YES | — | 0 | 0/9 | SUNSET | Main is a superset; one file differs |
| `motif-db-priority` | `refactor/motif-db-priority` | 2026-05-08 | 0 | YES | 131 M | 0 | 0/0 | SUNSET | Merged |
| `slim-examples` | `docs/mhb-demo-handoff` | 2026-07-02 | 0 | YES | 216 M | 0 | 0/0 | SUNSET | Merged |
| `strategy-simplify` | `refactor/ml-scientist-strategy` | 2026-05-08 | 0 | YES | 129 M | 0 | 0/0 | SUNSET | Merged |
| `subagent-prompt-review` | `review/subagent-prompt-expert-review` | 2026-05-19 | 0 | YES | — | 0 | 0/1 | SUNSET | Review landed at `docs/archive/design/` |
| `subagent-reasoning` | `docs/claude-md-m6-review-pipeline` | 2026-05-20 | 0 | YES | 159 M | 0 | 0/0 | SUNSET | Merged |
| `support-mammalian` | `support-mammalian` | 2026-04-25 | 0 | YES | 90 M | 0 | 0/0 | SUNSET | Merged. Check the editable install first (see ESCALATE) |

### Four branches report "ahead" but carry nothing new

Each of these looks unfinished and is not. I verified every file.

| Worktree | AH | Why it is superseded |
|---|---|---|
| `artifact-backfill` | 4 | 264 files in the diff; 101 appear absent from main. All 101 exist on main under PR #196's flattened `dir__basename` names — for example `analysis/autodesign-mhb/figures/benchmark/ism_adalead_mhb/fig2_ism_vs_adalead.png` is on main as `…/benchmark/ism_adalead_mhb__fig2_ism_vs_adalead.png`. The one non-figure file, `docs/design/subagent-prompt-expert-review-2026-05-19.md`, is on main at `docs/archive/design/`. |
| `census-de` | 1 | `docs/reference/census-doc.md` and `tests/unit/test_census_tools.py` are both on main via PR #92. |
| `eval-plan-quality` | 1 | The 353-line `agent-eval-literature-review.md` reached main via PR #112 and now sits at `docs/archive/evaluation/`. PR #200 moved it. |
| `ISM-design-daniocell` | 1 | Only `scripts/slides/generate_slides.py` (310 lines) is new. Worth landing, but the worktree is PROTECTED for another reason. |

## FINISH-ONE-THING

Each item names the single remaining step. Hours are my estimate of hands-on engineering
time and exclude any GPU run. **I submitted no SLURM job and none of these needs one**,
except where marked.

| # | Worktree | The one remaining step | Hours |
|---|---|---|---|
| 0 | `crested` | **DONE.** Pushed; `origin/crested` carries 18 commits, and `cb70424` also promoted the only cross-oracle output into `analysis/crested-cross-oracle/`. | — |
| 1 | `notochord-design` | **DONE — PR #237 is open** on `analysis/notochord-offtarget-land`, carrying `040a70e` (the off-target audit) and `e3ab64a` (the Methods-grade goal prompt I flagged as an extraction item). Remaining: add the two interpretation reports, prepared and waiting — see PROMOTION REQUIRED. | 0.25 left |
| 2 | `si-figures` (PR #233) | Merge it. Tests pass on 3.10/3.11/3.12; only `claude-review` fails, which fails repo-wide. | 0.5 |
| 3 | `async-ism-guard` (PR #220) | `git rebase origin/main` and force-push. See the CI note below. | 0.5 |
| 4 | `checkpoint-paths` (PR #221) | `git rebase origin/main` and force-push. Same CI note. | 0.5 |
| 5 | `mhb-optimizer-benchmark` | **In progress by `mlopt-audit`** — they are folding the `ledidi_tools.py` cargo patch onto `fix/ledidi-encoding` with the base-order and mask fixes. Nothing for anyone else to do except leave the worktree alone until they confirm. | — |
| 6 | `eval-v2` | Open a PR for 3 doc commits (hard-benchmark design, Vera/Gordon agenda). Docs only. | 0.25 |
| 7 | `peaks-parts-list` | Open a PR for 2 doc commits (agent-reasoning integration plan and handoff, 603 lines). Docs only. | 0.25 |
| 8 | `mhb-agent-demo` | Open a PR for `67f2a7a`, which un-archives the MHB demo to `scripts/demos/mhb_16hpf/`. 5 files. | 0.25 |
| 9 | `ISM-design-daniocell` | Open a PR for the 310-line `scripts/slides/generate_slides.py`. | 0.25 |
| 10 | `biologist-peaks-distal` | Open a PR for 4 commits (DanioDecima validation, Pareto overlay, agent trace, LD_LIBRARY_PATH runner fix). 1,141 lines, docs and scripts. | 1 |
| 11 | `auto-design` | Open a PR for `8c967ae`, the parked V9 archive (118 files). Label it archive-only; V9 did not beat V8. | 0.5 |
| 12 | `crested` | Rebase 17 commits over ~2 months of main, then get CI green. Largest item. Landing the code does not run the oracle — a Fig 2a run would need GPU time and your approval. | 3–6 |

## KEEP — UNVERIFIED PUBLISHED NUMBER

Five worktrees are engineering-clear (fully merged, nothing unique in git), yet each produced
a number that now appears in a committed figure, doc, or example bundle, and none has had a
verification pass. The Ledidi encoding bug is the precedent: it survived in a worktree that
everyone treated as finished, and it invalidated a published arm of PR #235.

**The criterion that catches this class**, from `mlopt-audit`: not "did a PR merge" but **"has
anyone recomputed the number from the artifact since it was published"**. PR #235 merged with a
fully green test suite and the invalid Ledidi datum went through, because every test checked that
the plumbing ran, not that the number was real. Green CI is orthogonal to whether a published
number is true.

**These five are KEEP, permanently, and verification does not change that.** `compbio-v1`
ruled on the framing and I had it wrong. I had coupled two decisions that are independent:
whether to verify, and whether to keep. Verification costs hours; preservation costs 62 MB.
Their rule, which this section now follows:

> For a paper under review, if a number is published where a reviewer can read it and its
> supporting data exists in exactly one place, that data stays. "We lacked time to verify it"
> is not a reason to delete the only copy — it is a reason the copy matters more.

So none of these appears in a prune batch, and **none of them becomes removable once verified**.
An earlier draft of this document called the class "VERIFY BEFORE SUNSET", which implied
removal after verification. That name was wrong and is gone.

| Worktree | Number it produced | The one verification step | Hours |
|---|---|---|---|
| `mhb-optimizer-benchmark` | The 6-method benchmark behind PR #197 and SI-3 | Already in progress under `mlopt-audit`. Ledidi confirmed corrupt; AdaLead (~0.05) still open | — |
| `headless-grounding` | N=15, 120-run celltype-resolution eval in `docs/evaluation/` | Confirm the 120 runs made zero predict/optimize calls, as memory asserts. If true, the doc must not be cited as pipeline evidence. 16 MB of logs is the only way to check | 1–2 |
| `faithfulness` | Tool-faithfulness F1 in `docs/research/` (PRs #180/#181) | Re-derive F1 from the 1.3 MB of committed-adjacent results and confirm it matches the doc | 1–2 |
| `code-review-2026-05-30` | "All 4 PASS" on the 3-prompt rerun harness | Confirm the passes were not fixture luck. Memory's own rule says a check that cannot fail is not evidence. 44 MB of logs is the only record | 1–2 |
| `m6.3-canonical` | Canonical M6.3 bundle numbers (job 32573335) under `examples/` | Confirm the 10 untracked ad-hoc scripts reproduce the committed bundle. If not, the bundle has no method | 1 |
| `census-clarification` | The 4 pre-ISM dry-runs cited for the PR #172 gate | Confirm the gate fired for the stated reason on each. 356 KB of logs is the only copy | 0.5 |

That is six rows for five worktrees: `mhb-optimizer-benchmark` is listed for continuity but
is already counted under KEEP and is being handled.

I am not asserting any of these numbers is wrong. I am recording that none of them has been
checked, and that the data needed to check them exists in exactly one place.

### Which one to verify: `faithfulness`, not `headless-grounding`

I recommended `headless-grounding` and `compbio-v1` reversed it with evidence. They are right
and I have adopted their ranking.

**Verify `faithfulness`.** It is on the V1 critical path.
`docs/manuscript/v1-plan-2026-08-03.md:63` marks Tool faithfulness **"quotable now
(spot-checked 4/4 exact)"** and carries the numbers into the plan: `precision_strict 0.40 /
0.75 / 0.33 / 0.75`, "zero clean hallucinations across 4 runs", caveat "N=1 per cell". I read
the line to confirm. A row marked quotable is a row someone will quote, and its supporting data
is 1.3 MB in one place. That is where an unverified number can reach the paper. 1–2 hours.

**Skip `headless-grounding`.** It has no row in the plan's evidence table. The concern I raised
from project memory is already recorded as a rule — those 120 runs were planning-only by
construction, so never cite them as pipeline evidence — and `compbio-v1` confirmed the eval doc
makes no predict or optimize claim to begin with. So the residual risk is a future
mis-citation, and a caveat line closes it. Verification would confirm something nobody is
claiming.

`compbio-v1` also flagged a trap in this area that they caught by checking twice. The plan's
reproducibility row reads "Sonnet 12/15 axes perfect, Opus 15/15", and the resolution-eval doc
contains "15/15" four times — but they are unrelated quantities. In the resolution doc, 15/15
means a correct label grounded in 15 of 15 replicate runs for one cell type. The plan's "12/15
axes" counts axes of a plan schema. Same fraction, different measurements. A string match would
have produced the opposite conclusion.

### The cost of keeping all five

About 62 MB, on a filesystem where the root worktree alone holds 1,051 MB. `compbio-v1` has
released the three log-heavy directories to my judgement — `ui-redesign` (15 MB of UI
screenshots), `code-review-2026-05-30` (44 MB), `headless-grounding` (16 MB) — as engineering
artifacts. My judgement is to keep all of them. Deleting them buys 0.06% of the repo's
footprint and forecloses ever checking a published number.

### Why #3 and #4 should go green on a rebase alone

PRs #220 and #221 are each one commit and 105 commits behind main. Both fail on the same
three test files:

```
tests/test_slurm_offloading.py::TestDisplay::test_slurm_job_display_dataclass
tests/unit/test_no_harness_toggle.py::TestRunOnce::test_run_once_populates_instance
tests/unit/test_optimizer_benchmark_harmonize.py::test_make_panel_render_smoke
```

PR #222, "green the CI test matrix (3 stale/env-fragile unit tests)", changed exactly those
three files and merged 2026-07-06T05:56Z — after #220 and #221 opened. The failures are
stale-assertion and environment problems, not defects in either fix: one asserts
`[cyan]` where the UI redesign now emits `[agcre.info]`, one needs an API key CI does not
have, and one cannot import `figure_helpers`. Rebasing picks up #222 and #224.

I did not run the test suite myself. This is a prediction from matching PR #222's file list
against the failure logs, not a verified pass.

GitHub keeps showing a stale merge-conflict indicator until you force-push, so rebase
locally and then force-push.

## How to test whether a worktree is manuscript-facing

`compbio-v1` corrected their own method here and the correction is worth following.

**Use `docs/manuscript/v1-plan-2026-08-03.md` §1 as the routing document. Treat the `.tex` as a
lagging indicator.** The live manuscript is frozen at `e48a795`, seven weeks and 164 code
commits behind, so absence from it proves nothing about V1 exposure. `compbio-v1` first grepped
the `.tex` for all five KEEP-UNVERIFIED worktrees, got zero hits on every term
(`fetch_all`, `substring`, `faithfulness`, `hallucin`, `m6.3`, `120 run`, `N=15`), and nearly
cleared all five on that basis.

## Located: the reproducibility panel's evidence base

`compbio-v1` could not find the source for the plan's "Sonnet 12/15 axes perfect, Opus 15/15;
0 wrong decisions in 60 runs" row, which holds a Figure 2 panel slot. My inventory found it.

**The doc is on `main`, at `docs/archive/evaluation/cross-model-reproducibility-2026-05-20.md`.**
Their grep missed it because it searched `docs/evaluation/`. PR #200 (commit `7403397`,
"chore(preprint): archive internal docs") moved it to `docs/archive/evaluation/` — the same
archive move that relocated the agent-eval literature review. Two sibling docs and the runner
went with it:

```
docs/archive/evaluation/cross-model-reproducibility-2026-05-20.md
docs/archive/evaluation/reproducibility-results-2026-05-20.md
docs/archive/evaluation/reproducibility-v2-results-2026-05-20.md
scripts/evaluation/run_reproducibility_eval.py
```

The originating commit is `50fe795`, 2026-05-20, "docs: cross-model reproducibility — Sonnet
4.5 vs Opus 4.7", on branch `eval-run` (PR #153, "Tier 1 + Tier 3 reproducibility +
cross-model"). So **`eval-run` is the source worktree**, which independently confirms the KEEP
verdict it already had.

**The raw data is on scratch, and it exists.** The doc cites elided paths; I resolved and
counted them:

```
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/reproducibility_v2     660 KB, 30 plan_result.json   (Sonnet)
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/reproducibility_opus   660 KB, 30 plan_result.json   (Opus)
/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/reproducibility_v1     (earlier run)
```

30 + 30 = the 60 runs. This is the same failure mode as the notochord reports: a headline
number whose only structured evidence sits on scratch, outside git and outside every worktree.

### The apparent discrepancy was not one — resolved

I reported the plan's 15/15 and 12/15 as conflicting with the doc's 30/30 and 27/30.
`compbio-v1` reconciled it: the doc carries **both**, counting different units.

| Unit | Sonnet | Opus | Source |
|---|---|---|---|
| 100%-agreement **axes** (3 targets × 5 axes = 15) | 12 of 15 | 15 of 15 | doc line 51 |
| **Runs** in agreement (3 targets × 10 repeats = 30) | 27 of 30 | 30 of 30 | doc lines 10, 70 |
| Total measurements | 150 | 150 | doc line 50 |

So `v1-plan-2026-08-03.md:66` quotes line 51 correctly and labels it "axes" correctly. Nothing
is halved and neither source is wrong. Both give 3 misses because Sonnet's variance was 1–2/10
in `seed_strategy` and 1/10 in `insertion_site` — 3 deviating runs touching 3 axis-instances.
That coincidence is what made two framings look like one measurement with two denominators.

Escalating rather than guessing was the right call: either choice would have had even odds of
putting the wrong unit in the panel caption.

**A script then found the doc's run-level figure is off by one.** PR #238 commits a derivation
that reads only the two committed summaries. It reproduces 12/15 and 15/15 exactly, but gets
Sonnet **26/30**, not 27/30. There are four deviations in four distinct runs — target 01 run 4
`seed_strategy`, 01 run 9 `insertion_site`, 06 run 0 and run 9 `seed_strategy` — and no run
deviates twice, so four deviations means four deviating runs. The doc's "3 variance points" looks
like its own prose, "seed_strategy (1-2/10) and insertion_site (1/10)", read as 2+1 rather than
1+2+1. **The v1 plan quotes the axis figures, so no paper-facing number changes**; only the
archived doc's headline needs correcting. This is what recomputation buys that a merged PR does
not — see `mlopt-audit`'s criterion above.

### The real problem: n = 3 targets, not 15

Doc line 5 reads "3 targets × 10 repeats per model = 60 total runs", and line 84 lists "Expand
to all 15 targets" as future work. So "12/15" counts axis-instances drawn from **3 targets**. A
reader, including a reviewer, will read it as 12 of 15 targets. **A panel captioned "15 targets"
would be false.** `compbio-v1` found no record carrying that caveat.

The plan's existing caveat — strict-mode, no tools, YAML-only, plan determinism rather than
pipeline — is correct and stays. The target count has to be added to it.

## PROMOTION REQUIRED, independent of any removal

One item belongs here that no prune decision touches. `compbio-v1` asked for it to be recorded
where a promotion step would be read.

Both rows are now **DONE**.

| What | Where it was | Where it went | Size | Status |
|---|---|---|---|---|
| `interpretation_report.json`, `interpretation_report.round_0.json` | scratch: `.../notochord_16hpf/job_34656296/session_20260701_234910_3be1390a/` | `analysis/notochord-16hpf/` | 196 KB | PR #237, `6a2f5ed` |
| 2 × `reproducibility_summary.json` + a derived CSV and script | scratch: `.../reproducibility_v2/` and `.../reproducibility_opus/` | `analysis/reproducibility-cross-model/` | 84 KB + 35 KB | PR #238, `5e8968c` |

The 60 raw `plan_result.json` were **deliberately not committed**. `compbio-v1` ruled that they
are the raw class, not the summary class: each carries `reasoning_trace` and `tool_calls`, which
the public-repo rule excludes by name. The notochord precedent does not extend to them. The two
summaries already hold every per-run decision under `all_results[target].runs`, so the analysis
loses nothing and the script reads only committed data.

The first pair is the structured evidence for the 3→0 self-correction result. Nothing of that
name is committed anywhere in the repo. They belong in PR #237, which already carries the
off-target audit.

The second is the evidence base for the reproducibility Figure 2 panel, located above. Same
failure mode, same fix.

### The interpretation reports carry fabricated polygraph values — annotate before committing

`compbio-v1` set a condition on this promotion and it holds. Both files are stamped
`generated_utc 2026-07-02`, three weeks before the 2026-07-23 fail-closed fix in PR #228, and
both carry naturalness values from the fabricated synthetic reference. Committing them
unannotated would move fabricated numbers from scratch into a public repository, which is worse
than leaving them on scratch.

I verified the claim and it is broader than reported. **Six fields are affected, and two are
derived:**

```
naturalness_per_sequence                            both files
per_sequence[].polygraph_naturalness                both files
final_recommendation.polygraph_naturalness = 0.9241 round-1 only
qc_composite_top3.*.component_scores.naturalness    round-0 only
qc_composite_top3.*.composite_score                 DERIVED from the above
revise_delta_summary item (3)                       DERIVED — see below
```

So the option of stripping `naturalness_per_sequence` alone is **insufficient**: it would leave
three contaminated fields, including a composite score that silently inherits the value.
Annotation is the right choice, and stripping properly would gut legitimate structure.

**The proof is in the run's own records.** The round-1 `polygraph_small_reference` issue reads
verbatim: `polygraph_score returned n_natural=1, n_synthetic=2 for zebrafish_enhancers reference
set`. The reference set held 3 sequences and 2 were synthetic, so fabricated sequences
outnumbered real ones 2:1. A naturalness score against that reference is meaningless regardless
of whether the output varies. Commit `b5ddc41`, 2026-07-23, "drop synthetic path", against the
run's `generated_utc 2026-07-02`, dates the gap. I verified both.

**A wrong inference I made, recorded so nobody repeats it.** I first offered the bit-identical
`0.9238879313950026` across `ism_seed_A/B/C` as positive proof of a fabricated constant.
`compbio-v1` caught that it is not. All three are the **same** 200 bp sequence
(sha256 `e78e9c4c8712`) — the documented round-0 seed collapse — and a deterministic scorer
returns one value for one input. I confirmed the hashes. My follow-on claim that round-1's
varying values made the constant "visible in round-0 and not round-1" was backwards for the same
reason: three distinct sequences giving three distinct values is what a working scorer does. Both
claims are struck, and the committed annotation carries a `not_evidence` field stating this.

**One sub-conclusion of the notochord run is void, and it appears twice.**
`revise_delta_summary` item (3) reads: "NATURALNESS: 0.90-0.92 across R1 designs, statistically
indistinguishable from R0 (0.924). Warm-starting from endogenous did not improve Polygraph score,
refuting the hypothesis." The same claim recurs inside the `polygraph_small_reference` issue
description: "warm-starting from endogenous did NOT improve naturalness further, contradicting
the hypothesis that endogenous warm-start pushes toward more natural distributions." Both compare
values from the contaminated scorer, so the refutation is unsupported rather than reversed. Do not
restate either. `compbio-v1` caught the second occurrence.

**The pipeline finding is the more valuable part.** The `polygraph_small_reference` issue is rated
**LOW** severity with "this is a caveat only" — the comp-biologist detected the 3-sequence
reference, described it accurately, and then drew a conclusion from the numbers anyway. The QC
layer caught the problem and under-weighted it. The contamination was recorded and dismissed,
never hidden. That failure mode is citable and is worth more to the paper than the contamination
itself.

What remains valid is the whole reason to commit these files: `per_sequence` activity and
off-target values, `blocking_issues` and their severities, `blocking_issues_summary_by_type`,
`has_blocking_issues`, `per_sequence_verdicts`, `verified_ism_off_target_resolution`. Verified
against the files: round-0 is `has_blocking_issues=true` with `{HIGH: 3, MEDIUM: 42}` and HIGH
ids `ism_seed_A/B/C`; round-1 is `false` with `{MEDIUM: 22, LOW: 1}`.

### DONE — pushed as `6a2f5ed`

`compbio-v1` authorized the content and asked me to push. Commit `6a2f5ed` is on
`analysis/notochord-offtarget-land` and in PR #237: both reports plus the README caveat,
3 files, +4,900/−1. Staged scope verified against the commit message before committing.

Each JSON gained one top-level `_contamination_warning` key carrying the status, the
`n_natural=1, n_synthetic=2` evidence, the `b5ddc41` timeline, all five affected fields including
the derived composite, both void conclusions, the LOW-severity pipeline finding, the
`not_evidence` correction, and what remains valid. Both round-trip parse with
`has_blocking_issues` intact.

README caveat 0 was extended rather than duplicated, since it already warned about
`reasoning_trace.html` alone. The boolean error `compbio-v1` flagged (`has_blocking_issues` 3→0
for a boolean field) **was already fixed on this branch** — it reads "HIGH-severity count 3→0".
It remains wrong on `main` and PR #237 carries the corrected text.

The reproducibility evidence landed separately as PR #238 (`5e8968c`), in the form `compbio-v1`
specified: the two summaries plus a script and CSV, not the 60 raw files.

Two reasons this is more urgent than its size suggests. Scratch filesystems are subject to
purge policies, so "it exists on scratch" is not a durable state. And 196 KB is far below the
threshold at which the public-repo hygiene rule would object — this is exactly the class of
small structured summary that rule expects to see committed, not the raw log class it excludes.

The wider scratch tree is 7.4 MB with the session directory at 2.5 MB. I am not proposing to
commit all of it, only the two interpretation reports.

## Extract before removing

The repo's worktree-knowledge-hygiene rule applies to five worktrees. Everything else in the
SUNSET list has no unique content — I checked each path against `origin/main`.

| Worktree | What is unique | Why it matters |
|---|---|---|
| `notochord-design` | `notochord_multisite_goal.txt` (15 lines) | **Methods-grade.** The exact agent goal prompt for the Fig 1 multisite run: both warm-start sequences with their prior T_mean values, `objective_mode=min_gap`, `element_length=200`, `max_iterations=100`, and both insertion sites. Nothing on main records it. |
| `notochord-design` | `submit_notochord_16hpf.sh`, `submit_notochord_multisite.sh`, `monitor_array.sh`, `monitor_notochord.sh`, `RUNBOOK.md` | No equivalent on main. `run_one_ism.py` and `submit_multisite_ism_array.sh` are already on main. |
| `m6.3-canonical` | 10 untracked root-level scripts (`batch_predict.py`, `extract_200bp_windows.py`, `analyze_ism_full.py`, `predict_all_candidates.py`, …) | No equivalent basename on main. They are the only record of how the committed M6.3 bundle numbers were produced, which is why this worktree is KEEP-UNVERIFIED rather than SUNSET. |
| `ui-redesign` | `analysis/mhb-biologist-session/` (68 KB: `biologist_report.json`, 2 candidate CSVs) | Small and untracked. The sibling `analysis/ui-dashboard-check/` is 15 MB of regenerable UI screenshots — no need to keep. |
| `eval-run` | `scripts/evaluation/plot_eval_team_summary.py`; +37/−20 uncommitted in `run_plan_quality_eval.py` | Neither is on main. |
| `mhb-optimizer-benchmark` | The `ledidi_tools.py` patch | Covered as FINISH item #5. |

Checked and found already safe, so no extraction needed: `agent-architecture-design`
(`skills_loader.py` became `skills/__init__.py` on main; its 3 untracked tests are on main),
`skill-review-gpt55` and `subagent-prompt-review` (both landed, then PR #200 moved them to
`docs/archive/`), `pareto-mhb` (all 3 untracked files are on main via PR #195),
`manuscript-drafts` (main is a superset; only `figure-provenance.md` differs).

## PROPOSED PRUNE LIST

**Not authorized. Not executed. The user runs this.** Ordered safest-first.

`git worktree remove` refuses a worktree with dirty or untracked files unless you add
`--force`. That is a safety feature. If a command below fails, read the reason before
overriding it.

**Every worktree in these batches holds 0 bytes of gitignored data, with two exceptions that
carry a justification line at the point of use** (`mammalian`, 132 KB; `ui-redesign`, 15 MB).
Worktrees whose data exists in no other copy are not in any batch — they are KEEP-UNVERIFIED
or KEEP. Re-read the promotion limit above before overriding a refusal:
promotion cannot save gitignored data, so `--force` on a data-bearing worktree is
irreversible.

Re-run `git worktree list` and `squeue -u $USER` first. The count was 69 at snapshot time and
at least two worktrees have been created since.

Run from the root worktree. Set the prefix once:

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
P=/hpc/projects/data.science/yangjoon.kim/github_repos
```

### Batch 1 — cleared by `compbio-v1`, zero data, zero unique content (15)

`design-seq-examples`, `eval-plan-quality` and `mhb-demo-followup` were cleared explicitly after
the first draft. For `mhb-demo-followup`, abandon its unmerged commit rather than trimming it.

```bash
for w in pr-b-schemas pr-c-rename pr-e1-tf-yaml pr-e2-comp-bio pr-f-master-report \
         docs-agent-board docs-claudemd-pr166 docs-update \
         fix-kwargs fix-stale-tests ci-fix main \
         design-seq-examples eval-plan-quality mhb-demo-followup; do
  git worktree remove "$P/agenticCRE-$w"
done
```

### Batch 2 — cleared by `compbio-v1`, needs `--force` for one stray file (2)

```bash
# pr-d-skills-tree holds one stray untracked CSV; skill-review-gpt55 holds a modified
# SKILL.md and a docs/design/skill-reviews/ copy that is already on main at docs/archive/.
git worktree remove --force "$P/agenticCRE-pr-d-skills-tree"
git worktree remove --force "$P/agenticCRE-skill-review-gpt55"
```

### Batch 3 — engineering-clear, superseded or merged, zero unique content (16)

`compbio-v1` did not name these either way. See ESCALATE. Two former members of this batch,
`census-clarification` and `faithfulness`, moved to KEEP — UNVERIFIED PUBLISHED NUMBER because each produced
a published number and holds the only copy of the data behind it.

```bash
# All zero-data except mammalian. Justification for mammalian: its 132 KB of logs come from
# the superseded feature/mammalian-design track, which PRs #150-#164 and the open #234
# replaced wholesale. No figure or doc cites it. If you want to be conservative, copy the
# logs first — they are 132 KB.
for w in artifact-backfill artifact-promotion census census-de \
         agent-architecture-design agent-eval-lit agent-replay curation-review \
         m6.3-bundle mammalian manuscript-drafts; do
  git worktree remove --force "$P/agenticCRE-$w"
done
for w in strategy-simplify subagent-prompt-review; do
  git worktree remove "$P/agenticCRE-$w"
done
# motif-db-priority, slim-examples, subagent-reasoning — zero data, zero untracked:
for w in motif-db-priority slim-examples subagent-reasoning; do
  git worktree remove "$P/agenticCRE-$w"
done
```

### Batch 4 — extract first, then decide (2)

`m6.3-canonical`, `code-review-2026-05-30` and `headless-grounding` were in this batch and are
now under KEEP — UNVERIFIED PUBLISHED NUMBER. What remains is `ui-redesign` and `support-mammalian`, plus an
extraction-only step for `eval-run`, which is a KEEP.

Do not run a removal until the copy above it succeeds.

```bash
# 4b. ui-redesign — keep the 68 KB biologist session, drop the 15 MB of UI screenshots.
#     Justification for the 15 MB: analysis/ui-dashboard-check/outputs/ is UI dashboard
#     screenshots from PR #219, regenerable by re-running the dashboard. No figure or doc in
#     the manuscript cites it. The 68 KB mhb-biologist-session is the part worth keeping.
cp -r "$P/agenticCRE-ui-redesign/analysis/mhb-biologist-session" \
      "$P/agenticCRE/analysis/"
git worktree remove --force "$P/agenticCRE-ui-redesign"

# 4c. eval-run — extraction only. I do NOT propose removing this one: compbio-v1 lists
#     eval-run among the four eval worktrees kept as supporting record, so its verdict in
#     the table above is KEEP. Run the two copies regardless, because both files are
#     uncommitted and would be lost by any future accident.
cp "$P/agenticCRE-eval-run/scripts/evaluation/plot_eval_team_summary.py" \
   "$P/agenticCRE/scripts/evaluation/"
git -C "$P/agenticCRE-eval-run" diff > "$P/agenticCRE/_archive/eval-run-uncommitted.patch"

# 4d. support-mammalian — merged (PR #90), 0 ahead, 0 bytes, nothing unique.
#     CLAUDE.md warns that the gReLu env's editable agenticcre install points here. I checked
#     and it no longer does — `pip show agenticcre` reports
#     Location: /hpc/.../github_repos/agenticCRE/src, the root worktree. The install has been
#     refreshed and CLAUDE.md's note is stale. Safe to remove:
git worktree remove "$P/agenticCRE-support-mammalian"
```

Batch arithmetic: 15 + 2 + 16 + 2 = **35 removals**, which is every SUNSET worktree. Nothing
in the SUNSET class is held back, because the five worktrees I would otherwise have held back
are now classified KEEP — UNVERIFIED PUBLISHED NUMBER and are outside the batches by construction.

Removing 35 of the 69 worktrees at snapshot time leaves 34, plus whatever has been created
since: 8 PROTECTED, 7 FINISH, 14 KEEP, 5 KEEP-UNVERIFIED.

### Never remove

`agenticCRE` (root), `cre-designbench`, `human-mouse-v2`, `si-figures`, `checkpoint-paths`,
`async-ism-guard`, `ISM-design-daniocell`, `si3-optimizer-figure`, `optimizer-deep-dive`,
`mhb-optimizer-benchmark`, `full-exec-benchmark`, `wrap-optimizer-followups`, `crested`,
`notochord-design`, `biologist-peaks-distal`, `peaks-parts-list`, `pareto-mhb`,
`seed-exploration`, `auto-design`, `mhb-agent-demo`, `mhb-demo-followup`,
`no-harness-baseline`, `mlscientist-scaffold`, `eval-run`, `eval-reasoning-traces`,
`eval-v2`, all four `polygraph*`.

Plus the five under KEEP — UNVERIFIED PUBLISHED NUMBER, which are not removable until verified:
`headless-grounding`, `faithfulness`, `code-review-2026-05-30`, `m6.3-canonical`,
`census-clarification`.

Plus the two created after the snapshot: `ledidi-fix` and any new `compbio-v1` worktree.

Removing `cre-designbench` kills 3 PENDING credb tasks. Check `squeue -u $USER` again
immediately before you run any batch — the queue changed twice during this session.

## BRANCH-DELETION CANDIDATES

**The user has not cleared any branch deletion. Nothing below is authorized.** I list these
separately because a worktree and its branch are separate objects, and removing a directory
leaves the branch behind.

`git branch -d` refuses a branch that is not merged into HEAD, which makes it a safe default.
Never use `-D` here.

Merged into `origin/main`, so `-d` would succeed. These 31 correspond one-to-one with the 34
worktrees in the prune batches, less the three whose branches are unmerged
(`artifact-backfill`, `census-de-tools`, `eval-plan-quality`). Add `design-seq-examples` to
the list below:

```
feat/pr-b-workflow-schemas           feat/pr-c-role-based-rename
feat/pr-d-skills-tree                feat/pr-e1-tf-roles-yaml
feat/pr-e2-comp-bio-tools            feat/pr-f-master-report
docs/agent-board-m1-design           docs/claudemd-pr166
docs/mammalian-census-claude-md      fix/agent-duplicate-kwargs
fix/stale-tests                      fix/test-paths-hpc-robust
chore/main-root-cleanup              ui-redesign
review/gpt55-skill-curation          chore/flatten-figure-subfolders
census-integration                   agent-architecture-design
agent-eval-lit-review                feat/agent-replay-cli
docs/human-curation-review-queue     docs/canonical-m6.3-bundle
feature/mammalian-design             manuscript-drafts
refactor/motif-db-priority           docs/mhb-demo-handoff
refactor/ml-scientist-strategy       review/subagent-prompt-expert-review
docs/claude-md-m6-review-pipeline    support-mammalian
design-seq-examples
```

Five branches that were on this list in an earlier draft are **off it**, because their
worktrees moved to KEEP — UNVERIFIED PUBLISHED NUMBER: `feature/census-clarification`,
`docs/faithfulness-analysis`, `debug/agent-code-review-2026-05-30`,
`feat/eval-resolution-tooling`, `chore/m6.3-canonical-run`. Do not delete those branches
until the verification step for each is done.

Not merged, so `-d` refuses them. Do not force. Four of them carry only pre-squash
duplicates, but `artifact-backfill` and `census-de-tools` still hold reachable history:

```
artifact-backfill    census-de-tools    eval-plan-quality
```

`eval-run` is also off the list. `-d` would succeed on it, but its verdict is KEEP.

CLAUDE.md's warning that the gReLu environment's editable `agenticcre` install points at
`support-mammalian` is stale: I ran `pip show agenticcre` and it reports
`Location: …/github_repos/agenticCRE/src`, the root worktree.

Do not delete `crested` under any circumstance until it is pushed. It is unmerged, so `-d`
refuses it — but that safety depends on nobody reaching for `-D`.

## ESCALATE

1. **`mhb-demo-followup`'s commit should be abandoned, and the worktree is clear either way.**
   The worktree holds 0 bytes of gitignored data and its branch merged as PR #186, so nothing is
   at risk. The issue is only its one unmerged commit, which adds 16,660 lines: `master_report.json`
   (4,285), `transcript.md` (2,163), `reasoning_trace.json` (2,117), `reasoning_grading.csv`
   (1,117), `tool_calls.jsonl` (252), `observation_log.jsonl` (103), plus small summaries. That is
   the file class the public-repo hygiene rule excludes. Since the committed
   `examples/mhb_16hpf_demo_run/` bundle already carries the summary artifacts and `compbio-v1`
   has audited it, my recommendation is to abandon the commit rather than land a trimmed version.
   Sent to `compbio-v1`; on their confirmation this moves to SUNSET and the count becomes 35.

2. **RESOLVED — `design-seq-examples` and `eval-plan-quality` are cleared.** `compbio-v1`
   ruled on both after the first draft. Both moved to SUNSET and into Batch 1.

3. **15 worktrees in Batch 3 have no ruling from `compbio-v1`.** They are engineering-clear:
   fully merged or superseded, zero unique content, zero data. `compbio-v1`'s list named
   neither keeping nor sunsetting them. Someone should confirm before the batch runs.

4. **Five worktrees produced published numbers that nobody has checked.** See KEEP —
   UNVERIFIED PUBLISHED NUMBER. All five are permanent keeps per `compbio-v1`. Verify
   `faithfulness` only (1–2 h, it is marked quotable in the v1 plan); a caveat line closes the
   `headless-grounding` risk without any log analysis.

5. **CLAUDE.md is stale about the editable install.** It tells readers that
   `pip show agenticcre` may resolve to a non-`main` worktree, naming
   `agenticCRE-support-mammalian`. It now resolves to `…/agenticCRE/src`. Worth correcting in
   CLAUDE.md, because the current text implies a dependency that no longer exists.

6. **The Ledidi construct question is `mlopt-audit`'s to close.** I established that main
   inserts the element without cargo and that an uncommitted patch adds cargo. I did not
   establish which code produced the published −0.02, so I make no claim about whether SI-3
   needs a correction.

7. **`crested` needs a decision before the 3–6 hours goes in.** Merging the code is
   engineering work. Producing a Fig 2a second-oracle result needs a GPU run, which the user
   must clear personally. If no one will run it before 2026-08-31, landing the code still has
   value as a record but does not add a figure.

## Loose ends closed after the main report

### Two redundant probe files removed from the root worktree

Authorized by the user. Both preconditions were verified before deleting.

| File | Bytes | Precondition checked |
|---|---|---|
| `tests/unit/test_ledidi_encoding_probes.py` | 8,915 | Committed **nowhere** — `git cat-file -e` against every ref under `refs/heads` and `refs/remotes` found no copy, and `git log --all` shows 0 commits touching the path. Its content is preserved in `docs/reviews/optimizer-implementation-audit-2026-08-11.md` §3 "Ledidi: the four fatal defects" (L1–L4), committed on `fix/ledidi-encoding`. |
| `tests/unit/test_optimizer_mock_probes.py` | 32,859 | **Byte-identical** to the committed copy — sha256 `9b110021b41b5bec…` matches on the root copy, `refs/heads/fix/ledidi-encoding`, and `refs/remotes/origin/fix/ledidi-encoding`. |

The audit doc had already recorded the plan at its line 304: the bug-documenting probes "should be
deleted when the fix merges; its content is preserved in section 3". The probes assert that the
base-order permutation **exists**, so they invert once the fix lands. Their successor
`tests/unit/test_ledidi_encoding.py` (PR #239) asserts correct behaviour instead.

One nuance worth recording: because the probes file was never committed, no CI run could have
failed on it. The risk was a human running `pytest tests/unit` in the root worktree after the fix
merged and reading a deliberate red as a regression.

### `CLAUDE.md` checkpoint ambiguity fixed — and every number verified first

The heading read "DanioDecima Model Checkpoint (Zebrafish)" above a path containing
`zebrahub-decima`. The heading and the path disagreed, which is how three agents in this session
conflated the two checkpoints; one shipped "DanioCell" into a public-bound README and corrected it
at `0b72b9a`.

**`CLAUDE.md` is gitignored** (`.gitignore:293`, from PR #200). The edit is local-only, lands in no
PR, and gets no review, so the replacement text is written to stand alone.

I verified every figure against the checkpoint rather than relaying it, by reading
`data_out_..._Human_Decima_0.h5ad` in that directory:

- `obs` columns are `timepoint` + `zebrafish_anatomy_ontology_class_fine` → **V2 Zebrahub**. The V3
  DanioCell tell is `identity.super` + `stage.group`.
- `n_obs = 304`, with **154** unique anatomy labels and **10** timepoints. 154 × 10 = 1540, so 304
  is a count of realised pairs and occupancy is **19.7%**.
- Heads per timepoint: 10hpf 12, 12hpf 23, 14hpf 25, 16hpf 25, 19hpf 27, 24hpf 32, 2dpf 41,
  3dpf 36, 5dpf 38, 10dpf 45. Sums to 304.
- **No 18hpf head exists.**

The replacement block names Zebrahub, gives the schema tell as a runnable three-line check, tables
the per-timepoint counts, warns that 304 is not a product, and cross-references the DanioCell
section by its exact heading. It asserts nothing about DanioCell's head counts, since nobody has
read them.

### Out of my scope, recorded so it is not lost: `src/agenticcre/sdk/prompts.py`

I did not touch these — `src/` is outside my authority. Four sites are wrong in three distinct
ways, and one commonly-cited site is actually right.

| Line | Text | Problem |
|---|---|---|
| 108 | "304 celltypes @ 10–24hpf timepoints" | Wrong twice. 304 counts pairs, not celltypes (there are 154). And "10–24hpf" omits 2dpf/3dpf/5dpf/10dpf, which hold 160 of the 304 heads — **53% of the head space is hidden**. |
| 649 | "304 cell type × developmental timepoint pairs" | **Correct.** Do not change this one. |
| 855 | `"timepoints": ["10hpf","14hpf","16hpf","18hpf","24hpf"]` | Offers phantom `18hpf` and omits six real timepoints. The five listed cover 94 real heads, **31% of 304**. |
| 869 | "Available timepoints: 10hpf, 14hpf, 16hpf, 18hpf, 24hpf" | Same list in prose. |
| 870 | "304 cell type predictions available per timepoint" | 304 is the total across all timepoints. 16hpf has **25**. |
| 1385 | "activity across all 304 cell types" | 304 pairs, not cell types. |

Line 870 is the one the PI flagged; 108, 855 and 1385 are the same error class and should be fixed
in the same pass.

## Recurring failure mode: SIGPIPE under `set -o pipefail`

**This codebase has now been bitten by the SIGPIPE class three times.** Recording the pattern
here so the next person recognises it in one step instead of three.

| Date | Instance |
|---|---|
| 2026-07-28 | `bbb7489` "a SIGPIPE test that certified nothing" |
| 2026-07-28 | `f84ba61` "the BrokenPipeError handler is unreachable on POSIX" |
| 2026-08-11 | `1f6fd63` this report's prune script — 22 of 35 targets silently skipped |

### The shape

A short-circuiting consumer at the end of a pipeline, under `pipefail`:

```bash
set -o pipefail
producer | transform | grep -q "$needle"      # <-- the trap
```

`grep -q` exits the moment it matches. If a producer upstream still has bytes to write, it takes
SIGPIPE and exits 141. `pipefail` makes the pipeline's status that 141, so a **successful match
reports failure**. The caller reads "not found". Nothing prints, and the exit status is a plausible
1, so it looks like a legitimate negative result.

Any early-exiting consumer does this: `grep -q`, `head -n1`, `read` in a while loop that breaks.

### What it cost here, and the reproduction

`registered()` derived the worktree list per target as
`git worktree list --porcelain | awk '/^worktree /{print $2}' | grep -qxF "$path"`. Measured on
a 75-line list:

```
match at line 24  -> pipeline reports FAILURE   (docs-update)
match at line 38  -> pipeline reports FAILURE   (main)
match at line 39  -> pipeline reports FAILURE   (mammalian)
match at line 56  -> pipeline reports SUCCESS   (pr-b-schemas)
```

The same four paths all match correctly with `grep -xF` against a *file*. So 22 of 35 valid
targets reported "directory exists but git does not track it as a worktree", and the script would
have looked like a near-no-op while removing nothing.

### Why it is hard to catch

Three properties, each of which defeats a normal debugging reflex:

1. **Silent.** No error, no stderr, exit 0 overall. The wrong answer is a plausible one.
2. **Position-dependent.** It fails for some inputs and not others in the same run, which reads
   like data variation rather than a bug.
3. **The minimal reproduction can pass.** My first isolated test of the exact same pipeline
   returned success, because the timing that produces the SIGPIPE depends on buffering and on how
   many stages are in the pipe. Concluding "the bug was imaginary" at that point would have been
   the natural move and would have been wrong.

### The fix

Capture once, then match without a pipe. This is also cheaper when the check runs per item:

```bash
LIST=$(producer | transform)          # one call, status checked here
while IFS= read -r line; do
  [ "$line" = "$needle" ] && return 0
done <<< "$LIST"
return 1
```

The capture-then-match form is the one I verified: it fixed all 22 false negatives and the script
has been correct since. I did **not** establish which alternative pipeline terminators are safe —
a 5,000-line synthetic pipe did not misfire under `grep -qx`, `grep -cx`, or `grep -m1`, so I have
no measurement to support recommending one over another. Do not pipe into a short-circuiting
consumer under `pipefail` at all; that is the rule the evidence supports.

### One live instance of the same shape, not demonstrated to misfire

`scripts/envs/create_grelu_decima_hf.sh:26` has the pattern — the script sets `set -euo pipefail`
at line 6 and then runs:

```bash
if conda env list | awk '{print $1}' | grep -qx "${ENV_NAME}"; then
```

A false negative there would make the script try to `conda create` an environment that already
exists. **I could not make it misfire.** With a 91-line `conda env list` and the name matching at
line 9, the pipeline still reported success. So this is a latent risk of the same shape, not a
demonstrated bug, and I am not claiming otherwise. Worth hardening the next time that file is
touched; not worth a fix on its own. It is in `scripts/`, outside the docs-only scope I held.

I did not audit the Python side for the same class. `bbb7489` and `f84ba61` were both Python
SIGPIPE issues, so that is where a systematic sweep would start.

## What I did not do

- I deleted nothing and ran no destructive git command. My authority in this session was docs
  only: no `src/` edits, no deletions.
- I submitted no SLURM or GPU job.
- I ran no rebase. A worktree had queued jobs throughout, and rebasing a worktree with active
  jobs destroys `results/`.
- I promoted no artifacts. Every headline `analysis/` theme is already committed on
  `origin/main`, so the promotion step this report was expected to need turned out to be
  unnecessary. The five extraction items above are what remains, and they are copies for the
  user to run. Promotion would not have helped the data-heavy worktrees in any case — see
  the promotion limit above.
- I did not run the test suite, so the CI prediction for PRs #220 and #221 is unverified.
- I did not verify any of the five KEEP — UNVERIFIED PUBLISHED NUMBER numbers. I established only that they
  are unchecked and that the data behind each exists in one place.
- I did not confirm which binary produced the published Ledidi −0.02, so the cargo-context
  effect is unquantified. The base-order corruption is `mlopt-audit`'s finding, confirmed by
  the PI, not mine.

## Verification of this document

Counts cross-checked by script against the inventory rather than by hand:

- Verdict tallies from the table: PROTECTED 8, FINISH 7, KEEP 14, KEEP-UNVERIFIED 5,
  SUNSET 35, ESCALATE 0. Sum 69, matching the worktree count at snapshot time.
- The prune batches name exactly 35 worktrees. Set-differenced against the 35 SUNSET rows in
  both directions: no worktree in SUNSET is missing from a batch, and no worktree in a batch
  is anything other than SUNSET.
- Forbidden-pattern pass run over the finished draft.
