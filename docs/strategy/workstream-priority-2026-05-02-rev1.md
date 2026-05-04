> **SUPERSEDED** by `workstream-priority-2026-05-02-master.md`. Kept for revision history only.

# AgenticCRE Workstream Priority — Revision 1

Generated: 2026-05-02 (rev 1, supersedes the 6-week plan in
`workstream-priority-2026-05-02.md`)

> Decisions from PI on top of rev 0:
>
> 1. Target **Nature Methods (Brief Communications)**, **no hard deadline**, but
>    aim to wrap the agent in **2–4 weeks**: MVP in week 1–2, writing in
>    week 3–4.
> 2. **PR #101 is merged.** `peaks-parts-list` worktree is now bookkeeping.
> 3. **`census-de-tools-v2`** — leave as-is, decide later.
> 4. **AutoDesign** — supplementary figure later, no salvage work this cycle.
> 5. **Cross-oracle scope** — Decima only for v1. Borzoi-human / mouse =
>    optional, post-v1.
> 6. **Wet-lab feedback** — same paper, but post-v1.

These decisions remove three big things from the MVP critical path:

- the gReLU/Borzoi smoke test (was Figure 3B)
- AutoDesign salvage work
- any cross-organism scope

Net effect: the MVP shrinks meaningfully and a 2-week target is realistic.

---

## 1. Updated MVP definition

The Minimum Viable Paper Product, scoped to Brief Communications + Decima only:

```
A user types one free-text query. AgenticCRE auto-matches a workflow
template, clarifies, plans, runs Decima ISM on H200, evaluates with QC +
motif + Polygraph OOD, and produces a paper-ready design report and an
adversarial verification report.

Three figures:
  Figure 1 — architecture + canonical interaction
  Figure 2 — objective-function benchmark (already done; just polish)
  Figure 3 — agent decision quality
              Panel A — plan quality vs expert (Eval 1, framework already merged)
              Panel B — reproducibility across N runs of same prompt
              Panel C — ablation: skill matcher on/off OR before-vs-after substrate
```

### Acceptance criteria (gate)

| # | Criterion | Owner | Target week |
|---|---|---|---|
| 1 | One canonical free-text prompt produces a clean E2E run on H200 | scientist | W2 |
| 2 | Skill matcher inlines a workflow without `/slash-command` | scientist | W1 |
| 3 | Run auto-produces: trajectory CSVs, FASTA, motif report, Polygraph OOD report, `design_report.md`, `verification_report.md` | scientist | W2 |
| 4 | Eval 1 plan-quality scores on ≥10 targets | scientist | W2 |
| 5 | 10 reproducibility runs analyzed | scientist | W2 |
| 6 | `git worktree list` ≤ 5 entries, each with a clear job | scientist | W1 |
| 7 | Paper draft + 3 figures | scientist | W4 |

---

## 2. Compressed worktree priority table (post-PI decisions)

Decision codes unchanged from rev 0.

| # | Workstream | Branch | NEW decision | Action | Why this changed |
|---|---|---|---|---|---|
| 1 | `agenticCRE` (current) | `feat/agent-stream-repl-logdir` | **MVP-CRITICAL** | Park the REPL feature on a feature branch, switch dev to a fresh `agenticCRE-main` worktree | unchanged |
| 2 | `agent-architecture-design` | `agent-architecture-design` | **MVP-CRITICAL** | Rebase + 3 PRs (skill matcher, observation log, synthesis server) | unchanged |
| 3 | new `qc-framework` PR | — | **MVP-CRITICAL** | Build `src/agenticcre/sdk/qc.py` | unchanged |
| 4 | new `skills-polish` PR | — | **MVP-CRITICAL** | Add triggers / related_skills / sample outputs to top 6 skills | unchanged |
| 5 | `eval-plan-quality` worktree | `eval-plan-quality` | **MVP-CRITICAL (use, don't dev)** | Already merged via #89. Run Eval 1 on main, then archive worktree | unchanged |
| 6 | canonical E2E demo | runs on main | **MVP-CRITICAL** | One MHB 3-seed run on H200, captured as Figure 1 | unchanged |
| 7 | reproducibility study | runs on main | **MVP-CRITICAL** *(promoted)* | 10 runs of the same prompt; analyze plan stability + sequence similarity + score variance | replaces cross-oracle as Figure 3B |
| 8 | `manuscript-drafts` worktree | `manuscript-drafts` | **MVP-CRITICAL (slow burn)** | Continuous commits to `docs/manuscript/`; do not merge to main | unchanged |
| 9 | `peaks-parts-list` worktree | `peaks-parts-list` | **ARCHIVE-WORKTREE** *(updated)* | PR #101 now merged. `git worktree remove ../agenticCRE-peaks-parts-list` | PR is in main as of today |
| 10 | `support-mammalian` | `support-mammalian` | **POST-V1** *(downgraded from MVP-critical)* | Already merged. Borzoi smoke test deferred to v1.1. Archive worktree, keep `grelu-smoke-test-plan.md` for later | cross-oracle removed from v1 |
| 11 | `auto-design wip/v9-archive` | `wip/v9-archive` | **PARK (no-op)** *(simplified)* | Leave as-is. No postmortem needed for MVP. Revisit when writing the supplementary figure | scope reduction |
| 12 | `ISM-design-daniocell` | `ISM-design-daniocell` | **PARK** | Write a 1-paragraph status note, archive worktree | unchanged |
| 13 | `census`, `census-de`, `docs-update`, `polygraph`, `design-seq-examples`, `seed-exploration` | various | **ARCHIVE-WORKTREE × 6** | All merged. `git worktree remove` × 6 | unchanged |
| 14 | local-only branches | 8 merged, 1 deferred (`census-de-tools-v2`) | **DELETE 8, KEEP 1** | Delete merged-and-tracked branches. Leave `census-de-tools-v2` per PI decision. | per PI decision (3) |

### Target end-of-week-1 worktree state

```
agenticCRE-main                           main                       (primary dev)
agenticCRE-manuscript-drafts              manuscript-drafts          (paper)
agenticCRE-agent-architecture-design      agent-architecture-design  (substrate, until 3 PRs land)
agenticCRE-auto-design                    wip/v9-archive             (PARK, no-op)
agenticCRE-ISM-design-daniocell           ISM-design-daniocell       (PARK)
```

5 entries. `agenticCRE` (the stale current one), 7 merged, and `peaks-parts-list` are gone.

---

## 3. 2-week MVP sprint

### Week 1 — substrate

| Day | Task | Owner | Effort | Output |
|---|---|---|---|---|
| 1 (Mon) | Repo cleanup: archive 7 merged worktrees + `peaks-parts-list`. Delete 8 merged local branches. Create fresh `agenticCRE-main`. Park current REPL work on a branch. | scientist | 0.5 day | `git worktree list` shows 5 entries |
| 1 (PM) | Park `ISM-design-daniocell` and `auto-design` with 1-paragraph notes in `docs/parked/`. | scientist | 0.5 day | 2 status notes |
| 2 (Tue) | Rebase `agent-architecture-design` onto fresh `origin/main`. Resolve conflicts (most likely against motif/census/grelu changes). | scientist | 1 day | clean rebased branch |
| 3 (Wed) | Split into 3 draft PRs and open PR-A (`SkillRegistry` + agent integration). | scientist | 1 day | PR-A open |
| 4 (Thu) | Land PR-A. Open PR-B (observation log extension to `FileLoggingHooks`). | scientist | 1 day | PR-A merged, PR-B open |
| 5 (Fri) | Land PR-B. Open PR-C (`synthesis_server.py` with `report_subagent` + `verification_subagent`). Land PR-C. Wire `synthesis` server into `_build_options`. | scientist | 1 day | substrate fully landed |

**Week 1 gate:** acceptance criteria 2 and 6 met. Free-text prompt visibly
matches a skill in stderr/log; `observation_log.jsonl` written; `synthesis`
MCP server discoverable.

### Week 2 — QC + skills + canonical demo + evals

| Day | Task | Owner | Effort | Output |
|---|---|---|---|---|
| 6 (Mon) | New PR `qc-framework`: `src/agenticcre/sdk/qc.py` with `CREQualityReport`, composite score, threshold defaults derived from existing benchmarks. Wire into `validation-specialist` and `report_subagent`. | scientist | 1 day | qc PR open |
| 7 (Tue) | Land `qc-framework`. New PR `skills-polish`: add `triggers:`, `related_skills:`, `next_steps:`, sample outputs to `cre-design`, `decima-optimize`, `decima-list-celltypes`, `jaspar-scan`, `polygraph-score`, `sequence-validation`. Land same day. | scientist | 1 day | both PRs merged |
| 8 (Wed) | **Canonical E2E demo:** `agenticcre stream "Design a midbrain-hindbrain-boundary enhancer at 16hpf with 3 seeds"` on H200. Archive full artifact bundle into `examples/canonical_mhb_3seeds/`. | scientist | 1 day GPU | acceptance criteria 1, 3 met; Figure 1 source material |
| 9 (Thu) | **Eval 1 (plan quality):** prepare ≥10 design targets across cell types/timepoints, run agent on each, score plan against expert prescription on 3 axes (oracle / objective / seed strategy). Use framework from PR #89. | scientist | 1 day | acceptance criterion 4 met; Figure 3A |
| 10 (Fri) | **Reproducibility study:** 10 runs of the canonical prompt. Analyze: plan-step stability, final-sequence pairwise similarity, specificity score variance. | scientist | 1 day | acceptance criterion 5 met; Figure 3B |

**Week 2 gate:** all 6 agent acceptance criteria met. MVP complete.

### Optional W2 stretch goal (only if everything above lands clean)

- Ablation panel for Figure 3C: skill-matcher on/off, OR substrate-on/off
  comparison on the same target. Pick whichever is more compelling.

---

## 4. 2-week writing sprint (week 3–4)

### Week 3 — figures + first draft

| Day | Task |
|---|---|
| 11 (Mon) | Polish Figure 2 (objective benchmark — already done). Pick the 4–5 strongest panels. |
| 12 (Tue) | Build Figure 3 from W2 outputs (Eval 1 + reproducibility ± ablation). |
| 13 (Wed) | Build Figure 1 from canonical demo (architecture + interaction trace). |
| 14 (Thu) | Methods + Results draft in `docs/manuscript/main.md`. |
| 15 (Fri) | Internal review with senior advisor. |

### Week 4 — revise + submit

| Day | Task |
|---|---|
| 16 (Mon) | Discussion + Introduction. |
| 17 (Tue) | Author/affiliation list, references, supplementary skeleton. |
| 18 (Wed) | Figure polish, reference manager pass. |
| 19 (Thu) | Formatting to Brief Communications constraints (≤3,000 words main text, ≤3 main figures, ≤30 refs typical). |
| 20 (Fri) | Final read-through + submission. |

### Brief Communications scope reminder

Brief Communications at Nature Methods are typically:

- **3,000 words** main text (varies; check current author guidelines at submission time)
- **3 figures** maximum
- **~30 references**
- A clear methodological advance with **brief but rigorous validation**
- Supplementary materials are allowed and used to host extended methods,
  benchmarks, AutoDesign, cross-oracle, etc.

This format fits AgenticCRE's three-figure plan with no padding.

---

## 5. Updated risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Substrate rebase blows up against merged motif/census/grelu changes | **Medium** | **High** | Day 2 is reserved entirely for the rebase. If conflicts are deep, fall back to cherry-picking the 3 substrate modules onto a fresh branch off main. The substrate is mostly *new files* — should be tractable. |
| QC framework scope creeps | Medium | Medium | Define `CREQualityReport` minimum fields up front; everything else is post-v1. |
| E2E canonical run fails on H200 | Low | High | Decima zebrafish path is the most-tested. PR #50 fixed result extraction. Have a backup target celltype (adaxial) if MHB has trouble. |
| Eval 1 needs more than 10 targets to be statistically meaningful | Medium | Medium | Brief Communications tolerates N=10 with clear caveat in supplementary. Don't grow N during MVP. |
| Reproducibility runs reveal high variance and require re-seeding strategy | Medium | Medium | Variance is itself reportable. If extreme, fix temperature / seed; document. |
| W3–W4 slipping into reviewer feedback territory | Low | Low | Senior-advisor review on day 15 is the gate. |

---

## 6. What's explicitly **deferred to v1.1 / supplementary**

These are real workstreams worth landing eventually, just not now:

- gReLU/Borzoi smoke test → v1.1, supplementary
- Borzoi-human and Borzoi-mouse cross-oracle → v1.1, supplementary
- AutoDesign V9 postmortem + supplementary figure → revisit week 5+
- ISM-DanioCell cross-atlas exploration → revisit when broadening scope
- Campaign run database → v1.1
- Wet-lab feedback / active-learning loop → v1.1
- Streamlit/notebook GUI → v2
- LangGraph migration → never (decided, see internal review)

---

## 7. Decisions still on the PI's plate

After the rev-1 decisions, only a handful remain:

1. **Target celltype for Figure 3 ablation** — if we do an ablation panel C,
   should it be MHB (matches Figure 2) or a different celltype to demonstrate
   generality?
2. **Co-authors / acknowledgments** — needed by week 4.
3. **Code/data release** — public GitHub repo state for submission?
4. **Submission strategy** — bioRxiv preprint timing relative to Nature
   Methods submission?

Everything else is on the TPM (this doc).

---

## 8. One-paragraph summary

> Two weeks of agent work, two weeks of paper writing. Land 3 small substrate
> PRs (skill matcher, observation log, synthesis), 1 QC PR, 1 skills-polish
> PR. Run one canonical E2E demo on H200. Run Eval 1 from the framework
> already merged in #89. Run a 10× reproducibility study. Three figures:
> architecture + objective benchmark + decision quality (no cross-oracle).
> Borzoi, AutoDesign, cross-oracle, wet-lab loop, GUI, campaign DB are all
> v1.1 / supplementary / future. Submission target: Nature Methods Brief
> Communications, no hard deadline but aim for week 4.
