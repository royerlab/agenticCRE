# Handoff — Embed agent reasoning principles into AgenticCRE memory

*For: a fresh Claude Code session in this worktree
(`agenticCRE-peaks-parts-list`).*
*Branch:* `peaks-parts-list`.
*Source session:* `zebrahub-multiome-analysis` branch `peak-parts-list`,
PR [#16](https://github.com/czbiohub-sf/zebrahub-multiome-analysis/pull/16),
commits `28a7bde` (lessons doc) + `00b20b5` (quickref).
*Status:* plan complete, implementation not started.

## What was done already

In a sister session (zebrahub-multiome-analysis, on the
`peak-parts-list` branch), an end-to-end synthetic-enhancer pipeline
was built going from a gene name (`pax2a`) → ranked synthesis-ready
≤500 bp DNA elements. Throughout that session, ~14 distinct failure
modes were caught and corrected mid-analysis. They were distilled into
a **set of 14 reasoning principles** for analytical pipelines.

Two source-of-truth docs already exist (read-only references for this
session):

- **Long-form lessons** (340 lines, with concrete examples per principle):
  `~/zebrahub_multiome/zebrahub-multiome-analysis/scripts/utils/AGENT_REASONING_LESSONS.md`
- **1-page quickref** (a quick lookup table):
  `~/zebrahub_multiome/zebrahub-multiome-analysis/scripts/utils/AGENT_REASONING_QUICKREF.md`

A **planning document** for the AgenticCRE-side integration was also
committed in this very repo (read it first):

- `docs/lessons/agent-reasoning-principles-integration.md`
  → covers the 4-layer integration model and a 3-phase rollout

## Mission for this session

**Implement Phase 1 of the integration plan** (low-effort, high-value).
Phase 2 and 3 are explicitly deferred unless the user asks otherwise.

Phase 1 goal: ensure the 14 principles are **always loaded** into the
AgenticCRE agent's context on every invocation, and discoverable by
future contributors.

Concretely:
1. Add a `## Agent Reasoning Principles` section to AgenticCRE's
   root `CLAUDE.md` with the 14 one-liners (~30 lines of content).
2. Copy the long-form lessons doc into this repo's `docs/lessons/`
   so it's locally accessible (no cross-repo path dependency).
3. Add a short pointer in `README.md` (if relevant) so new contributors
   find the principles.
4. Sanity-check by reading CLAUDE.md after the edit to ensure the
   section is well-placed (high visibility).

## The 14 principles (one-line each)

If you don't have time to read the full lessons doc, this is the floor.

```
At analysis start
  ① Re-ask "what metric answers what question?"
     (specificity ≠ activity ≠ synthesizability)
  ③ Don't hard-code tissue/context biology;
     externalize via CLI args or agent-driven literature lookups
  ⑥ Bonuses for context-match, not penalties for "off-target"
     (multi-tissue genes are opportunities for dissection)

During the algorithm
  ④ Layer evidence; don't trust a single signal
     (ATAC ∩ RNA → validated; one signal alone → candidate)
  ⑤ Real-world constraints shape the algorithm, not just filter
     (IDT 500 bp cap → continuous synthesis_length_factor)
  ⑦ Make scoring transparent; preserve every component
     (every rank_*, factor, bonus column emitted in the output)
  ⑧ Defaults for the 80% case + documented opt-out
     (JASPAR2024 default but `--motif-db h12core` available)

At edge cases
  ② Verify annotations against the QUESTION, not the database default
     (the −10.7 kb peak was "exonic" relative to CT025909.4, not pax2a;
     direct GTF lookup caught this)
  ⑩ Iterate on edge cases; don't paper over them
     (36 bp degenerate stitching was fixed by iterating gap_threshold
     80→40→20→10, not by special-casing)

At each output step
  ⑨ State caveats next to the output (not on request)
     (every figure has an INTERPRETATION.md alongside it)
  ⑭ Communicate decisions, not just results
     (one-sentence "why" per metric/filter at output time)

At completion
  ⑪ Build for the next gene, not just this one
     (gene_locus_explore.py orchestrator, sanity-tested on sox10
     immediately after pax2a)
  ⑫ Cleanup as part of the workflow
     (32 MB / 32 entries → 20 MB / 3 entries; README written)
  ⑬ Ask the user when reversibility is at stake
     (auto-mode = action on REVERSIBLE operations only;
      destructive ops require explicit approval)
```

## Why these matter operationally

Each principle maps to a **specific failure mode** caught and corrected
mid-session. Without them, the analysis would have shipped:

- Without ① — locus-view figure with z-score height (misleading; z-score
  and accessibility are r=−0.12 for real peaks)
- Without ② — a synthesis candidate that's actually CT025909.4's exon
  (wrong gene's exon)
- Without ⑥ — optic_cup peaks penalized as "off-target" when in fact
  they're alternative pax2a-driven tissues
- Without ⑩ — 36 bp degenerate "stitched" designs presented as real

These aren't abstractions — they're real mistakes corrected by direct
reasoning, distilled into rules so this session (and any future
analytical pipeline session) doesn't re-discover them.

## Step-by-step instructions for this session

### Step 1 — Read the integration plan first

```
cat docs/lessons/agent-reasoning-principles-integration.md
```

This is the architectural blueprint — the 4-layer model (always-loaded,
triggered, gated, verified) and the 3-phase rollout. Phase 1 is what
this session implements.

### Step 2 — Inspect the current CLAUDE.md

```
head -100 CLAUDE.md
```

Identify a good insertion point. The principles section should be
**near the top** (after Project Overview, before Architecture) so it's
high-visibility. Don't bury it under thousands of lines.

### Step 3 — Add the principles section to CLAUDE.md

Insert this section into `CLAUDE.md`:

````markdown
## Agent Reasoning Principles (mandatory)

These 14 principles are distilled from past mistakes during analytical
pipeline development (see `docs/lessons/agent-reasoning-lessons.md`
for the long-form version with concrete examples). Apply at the
indicated stage:

### At analysis start
1. **Re-ask "what metric answers what question?"** Specificity ≠
   activity ≠ synthesizability. Surface multiple metrics as separate
   columns; pick the ranking metric that matches user intent.
3. **Don't hard-code tissue/context biology.** Externalize via CLI
   args or agent-driven literature lookups that fill structured
   tables (curated lists don't scale to new tissues).
6. **Bonuses for context-match, not penalties for "off-target".**
   Multi-tissue genes are opportunities for dissection. Use additive
   bonuses so off-target peaks remain visible and re-rankable.

### During the algorithm
4. **Layer evidence; don't trust a single signal.** Default to the
   intersection when multiple data modalities are available. Treat
   single-source results as candidates, multi-source as validated.
5. **Real-world constraints shape the algorithm.** Bake cost/size
   limits into scoring as continuous multipliers, not hard filters
   (e.g., IDT 500 bp cap → `synthesis_length_factor ∈ [0.4, 1.0]`).
7. **Make scoring transparent.** Preserve every component (all
   `rank_*`, `peak_type_factor`, etc.) in the output CSV. Use
   percentile-rank components for cross-feature comparability.
8. **Defaults for the 80% case + documented opt-out.** State why
   the default is the default, not just what it is.

### At edge cases
2. **Verify annotations against the QUESTION.** Categorical labels
   (peak_type, "exonic") are computed relative to the *nearest
   gene*, not necessarily the gene of interest. Verify against
   ground-truth source (the GTF) when the spatial relationship
   looks suspicious.
10. **Iterate on edge cases.** When an algorithm produces a clearly
    nonsensical result on a specific input, fix the assumption (e.g.,
    iterate the parameter), don't add a special-case `if`.

### At each output step
9. **State caveats next to the output.** Every classifier has
   assumptions. Write `INTERPRETATION.md` (or equivalent caveat
   note) alongside figures. Anti-pattern: "the model says X is an
   enhancer".
14. **Communicate decisions, not just results.** Pair every metric
    /filter with a one-sentence "why" at output time, not just on
    request.

### At completion
11. **Build for the next input, not just this one.** Wrap multi-step
    work in a single-command driver; sanity-test on a different
    input before declaring complete.
12. **Cleanup as part of the workflow.** Inventory output dir,
    consolidate duplicates, write a README.
13. **Ask the user when reversibility is at stake.** Auto-mode =
    action on REVERSIBLE operations only. Destructive ops (delete,
    force-push, overwrite) require explicit approval.

**Long-form with concrete examples:** `docs/lessons/agent-reasoning-lessons.md`
**Quickref:** `docs/lessons/agent-reasoning-quickref.md`
````

### Step 4 — Copy the lessons docs into this repo

```bash
SRC=/hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/zebrahub-multiome-analysis/scripts/utils
DST=docs/lessons

cp $SRC/AGENT_REASONING_LESSONS.md  $DST/agent-reasoning-lessons.md
cp $SRC/AGENT_REASONING_QUICKREF.md $DST/agent-reasoning-quickref.md
```

(Use `cp` not symlink — sister repo paths can change; embed the
content here so this repo is self-contained.)

Edit the top of each copied file to add a header line indicating the
source:

```
> Imported from `zebrahub-multiome-analysis/scripts/utils/`
> (commits 28a7bde + 00b20b5). Update at the source first; sync here.
```

### Step 5 — Verify the integration

After committing, simulate a fresh Claude Code invocation by reading
`CLAUDE.md` end-to-end. Check:

- [ ] The principles section appears before line 200 (within first
      auto-loaded chunk)
- [ ] All 14 principles are present (count by `grep -c "^[0-9]\+\." CLAUDE.md`)
- [ ] The pointers to `docs/lessons/agent-reasoning-{lessons,quickref}.md`
      resolve
- [ ] No section header collision with existing CLAUDE.md content

### Step 6 — Commit and push

```bash
git add CLAUDE.md docs/lessons/agent-reasoning-lessons.md \
        docs/lessons/agent-reasoning-quickref.md
git commit -m "docs: integrate agent reasoning principles (Phase 1)

Adds 14 principles (distilled from the pax2a synthetic-enhancer
session in zebrahub-multiome) to CLAUDE.md so they auto-load on every
invocation. Imports the long-form lessons + quickref docs from the
sister repo into docs/lessons/ for local reference.

Source: zebrahub-multiome-analysis@28a7bde + @00b20b5.
Plan:    docs/lessons/agent-reasoning-principles-integration.md.

Phase 2 (skill-level integration) and Phase 3 (workflow gates via
hooks) are deferred until the user requests them.
"
git push origin peaks-parts-list
```

If this PR (or branch) already has an open pull request, this commit
appends to it; otherwise create a new PR with title
`docs: integrate agent reasoning principles into agent context`.

## What this session should NOT do (Phase 2 and Phase 3 — deferred)

These are documented in
`docs/lessons/agent-reasoning-principles-integration.md` but should
**not** be implemented in this session unless explicitly requested:

- **Phase 2 (skills):** Adding "apply these principles" blocks to each
  AgenticCRE skill's SKILL.md. Requires inspecting all
  `src/agenticcre/skills/` and extending each one — too invasive for
  this session.
- **Phase 3 (hooks):** Implementing `PreToolUse` / `Stop` hooks in
  `settings.json` to gate destructive ops and run session-end
  self-reflection. Requires familiarity with the agent's runtime
  loop.

## Background context (read-only references)

If you want the full story of the source session that generated these
principles:

| What | Path |
|---|---|
| Source session PR | https://github.com/czbiohub-sf/zebrahub-multiome-analysis/pull/16 |
| Source session worktree | `~/zebrahub_multiome/zebrahub-multiome-analysis/` (branch `peak-parts-list`) |
| Pipeline that produced the principles | `~/zebrahub_multiome/zebrahub-multiome-analysis/scripts/utils/gene_locus_explore.py` |
| Worked example (pax2a → MHB synthetic enhancers) | `~/zebrahub_multiome/zebrahub-multiome-analysis/notebooks/EDA_peak_parts_list/outputs/V3/marker_gene_queries/pax2a/` |
| Full lessons doc | `~/zebrahub_multiome/zebrahub-multiome-analysis/scripts/utils/AGENT_REASONING_LESSONS.md` |
| Quickref | `~/zebrahub_multiome/zebrahub-multiome-analysis/scripts/utils/AGENT_REASONING_QUICKREF.md` |

The pax2a session connects to AgenticCRE because the synthetic-enhancer
candidates produced there are intended to be tested via AgenticCRE's
ISM and Decima validation tools. So the principles distilled there
apply directly to AgenticCRE's own analytical agents.

## Self-check before declaring this handoff session done

Apply principles ⑪–⑭ to your own work in this session:

- ⑪ Did you make the integration generic enough that future principle
  updates can flow through cleanly? (Yes if `cp` + a sync note are in
  place.)
- ⑫ Did you check `git status` for stray files / inadvertent dups
  before committing?
- ⑬ Did any step delete files? Confirm reversibility before any `rm`.
- ⑭ Does your commit message communicate *why*, not just *what*?

## Open questions for the user (if you hit them)

- The integration plan suggests editing root `CLAUDE.md`. If there are
  additional CLAUDE.md files for sub-packages or skills, the user
  should clarify whether the principles should propagate to them too.
- The plan's Phase 2 mentions adding 3-5 line blocks to each existing
  skill's SKILL.md. The user did not request Phase 2 in this session;
  ask before proceeding.
- The plan's Phase 3 requires writing Claude Code hooks. The user did
  not request Phase 3 in this session; ask before proceeding.

## Concrete success criteria for this session

A new `git log` shows a commit on this branch that:
1. Adds a "Agent Reasoning Principles" section to root `CLAUDE.md`
2. Adds two new files in `docs/lessons/`: `agent-reasoning-lessons.md`
   and `agent-reasoning-quickref.md`
3. Has a clear commit message citing the source session and the plan
   doc

Pushed to `peaks-parts-list` (or whatever branch the user wants).
