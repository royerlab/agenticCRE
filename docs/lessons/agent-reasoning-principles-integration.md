# Agent Reasoning Principles — integration plan for AgenticCRE

**Status:** Plan / proposal.
**Source:** `zebrahub-multiome-analysis/scripts/utils/AGENT_REASONING_LESSONS.md`
(14 principles distilled from the pax2a synthetic-enhancer session, where
each principle corresponds to a specific failure mode caught and corrected
mid-analysis).

This document covers two questions:

1. **What** are the 14 principles (briefly).
2. **How** to embed them as durable "memory" the AgenticCRE agent
   consistently applies — not just docs that exist on disk.

---

## The problem with documentation-as-memory

Writing principles down once is necessary but not sufficient. Concrete
failure modes:

- Doc lives in `/docs/lessons/` → agent never reads it during a session.
- Principle is mentioned in CLAUDE.md once → buried under thousands of
  lines of project context, not surfaced at the moment it's relevant.
- Agent reads the principles but applies them inconsistently across
  sessions.

Effective memory has to be:

- **Always-loaded** for foundational rules (the agent should never not
  know them).
- **Triggered at the right moment** for situational rules (loaded when
  you're about to make the kind of decision the rule covers).
- **Verified at completion** so the agent can self-check before
  declaring done.

---

## The 14 principles (1-line each)

Full version: `zebrahub-multiome-analysis/scripts/utils/AGENT_REASONING_LESSONS.md`.

```
At analysis start
  ① Re-ask "what metric answers what question?"
  ③ Don't hard-code tissue/context biology
  ⑥ Bonuses for context-match, not penalties for "off-target"

During the algorithm
  ④ Layer evidence; don't trust a single signal
  ⑤ Real-world constraints shape the algorithm, not just filter
  ⑦ Make scoring transparent; preserve every component
  ⑧ Defaults for the 80% case + documented opt-out

At edge cases
  ② Verify annotations against the QUESTION, not the database default
  ⑩ Iterate on edge cases; don't paper over them

At each output step
  ⑨ State caveats next to the output (not on request)
  ⑭ Communicate decisions, not just results

At completion
  ⑪ Build for the next gene, not just this one
  ⑫ Cleanup as part of the workflow
  ⑬ Ask the user when reversibility is at stake
```

---

## Four-layer integration

### Layer A — Always-loaded baseline (CLAUDE.md addition)

The 14 one-liners go into the **AgenticCRE CLAUDE.md**, in a
high-visibility section near the top (after Project Overview, before
Architecture). The agent loads CLAUDE.md on every invocation, so this is
the floor — no session can avoid these rules.

**Suggested CLAUDE.md section** (~30 lines):

```markdown
## Agent Reasoning Principles (mandatory)

These 14 principles are distilled from past mistakes during analytical
pipeline development. Apply at the indicated stage:

### At analysis start
1. Re-ask "what metric answers what question?" Specificity ≠ activity.
   Surface multiple metrics as separate columns; pick the ranking
   metric that matches user intent.
3. Don't hard-code tissue/context biology. Externalize via CLI args or
   agent-driven literature lookups that fill structured tables.
6. Bonuses for context-match, not penalties for "off-target". Multi-
   tissue genes are opportunities for dissection.

### During the algorithm
4. Layer evidence; don't trust a single signal. ATAC ∩ RNA → validated.
5. Real-world constraints shape the algorithm. Bake cost/size limits
   into scoring as continuous multipliers, not hard filters.
7. Make scoring transparent. Preserve every component (rank_*,
   peak_type_factor, etc.) in the output CSV.
8. Defaults for the 80% case + documented opt-out. State why the
   default is the default.

### At edge cases
2. Verify annotations against the QUESTION. "Exonic" relative to the
   nearest gene ≠ exonic relative to the gene of interest. GTF lookup.
10. Iterate on edge cases. When an algorithm produces a degenerate
    result, fix the assumption (e.g., iterate the parameter), don't
    add a special-case if.

### At each output step
9. State caveats next to the output. Write INTERPRETATION.md alongside
   figures. Anti-pattern: "the model says X is an enhancer".
14. Communicate decisions, not just results. Pair every metric/filter
    with a one-sentence "why".

### At completion
11. Build for the next input, not just this one. Wrap multi-step work
    in a single-command driver; sanity-test on a different input.
12. Cleanup as part of the workflow. Inventory output, consolidate
    duplicates, write a README.
13. Ask the user when reversibility is at stake. Auto-mode = action on
    REVERSIBLE operations. Destructive ops require explicit approval.

Full version with concrete examples:
`zebrahub-multiome-analysis/scripts/utils/AGENT_REASONING_LESSONS.md`
```

### Layer B — Triggered context loads (skills)

For each principle group, create or extend an **AgenticCRE skill** that
loads the detailed principle when the agent begins relevant work. The
skill prompt/description triggers on the right kind of task.

Mapping principles → AgenticCRE skills:

| Principle | Skill that should reference it | Trigger |
|---|---|---|
| ① ⑦ | `cre-design`, `decima-optimize` | When scoring or ranking sequences |
| ③ ⑥ | `de-analysis`, `atlas-search` | When picking target/permissive celltypes |
| ② ⑩ | `atac-peaks` | When working with peak annotations / coords |
| ④ | `de-analysis`, `decima-predict` | When validating findings |
| ⑤ ⑧ | `cre-pipeline`, `cre-design` | When picking algorithm parameters |
| ⑨ ⑭ | All skills that produce outputs | At write-out time |
| ⑪ ⑫ | `cre-pipeline` | At session end |
| ⑬ | All skills with destructive ops | Before any rm / overwrite |

Each skill's `SKILL.md` (or equivalent prompt) should include a section:

```markdown
## Apply these reasoning principles
- Principle X: <one-liner>
- Principle Y: <one-liner>
For details: ../../docs/lessons/agent-reasoning-principles-integration.md
```

This is **lightweight** — adds ~3-5 lines per skill — but ensures the
agent loads the relevant principles at the moment it begins the work.

### Layer C — Workflow gates (hooks / explicit checkpoints)

Some principles can't be passive memory — they need to fire at specific
moments. Use Claude Code hooks (`settings.json`) or in-skill prompts
to enforce:

| Gate | Hook / check |
|---|---|
| Before any `Write`/`Edit` of output figures or tables | Inject §9, §14 reminder: "Did you write the rationale alongside the output?" |
| Before any `rm`, force-push, or delete operation | §13: "Confirm the user approved this destructive action." |
| Before declaring a multi-step pipeline complete | §11, §12: "Did you write a one-command driver? Did you cleanup duplicates?" |
| When using a hardcoded celltype/tissue list | §3, §6: "Should this be parameterized?" |
| At session end | Run a self-reflection pass on §11–§14 |

Implementation note: Claude Code's `Stop` hook can run at session end
to remind the agent to verify cleanup. Specific tool-use hooks
(`PreToolUse`) can inject reminders before destructive ops.

### Layer D — Self-reflection prompts

After a major task completes, prompt the agent (or have it self-prompt)
to verify against the principles. A simple template that lives in
`docs/lessons/`:

```
## Pre-completion self-review

Before declaring this analysis done:

[ ] §1  — is the ranking metric the right one for the user's question?
[ ] §2  — did I verify any categorical labels against the question?
[ ] §3  — is anything tissue-specific that should be parameterized?
[ ] §4  — am I relying on a single signal where multiple are available?
[ ] §5  — are downstream constraints in the scoring, not just filters?
[ ] §7  — are all scoring components in the output?
[ ] §9  — is there an INTERPRETATION.md / caveat document?
[ ] §11 — does a single-command driver exist? tested on second input?
[ ] §12 — has the output dir been inventoried for duplicates?
[ ] §13 — were destructive ops user-approved?
[ ] §14 — does every result come with its "why"?
```

Skills that produce final outputs should include this checklist as a
required step.

---

## Implementation ordering

If we want to roll this out incrementally:

**Phase 1 (immediate, low effort):**
- Add the principles section to AgenticCRE's CLAUDE.md (Layer A).
- Copy `AGENT_REASONING_LESSONS.md` (or symlink) into
  `docs/lessons/agent-reasoning-lessons.md` for in-repo reference.
- Done in <30 min.

**Phase 2 (next session):**
- Add a 3–5 line "apply these principles" block to each existing
  skill's SKILL.md (Layer B).
- Add the self-review checklist (Layer D) as a required step in
  `cre-pipeline`'s wrap-up.

**Phase 3 (when needed):**
- Implement Claude Code hooks for destructive-operation gates (Layer C).
- Set up the `Stop` hook for session-end self-reflection.

---

## How principles evolve

When a new failure mode is caught:

1. Articulate as a one-line principle + the concrete moment + the
   operational rule.
2. Append to `agent-reasoning-lessons.md` (full doc) and update the
   quickref.
3. If always-applicable: update CLAUDE.md too.
4. If situational: identify which skill should reference it, add the
   one-liner to that skill's SKILL.md.
5. If gate-worthy: implement a hook.

This document plus the lessons file together form a living **principles
registry**. Treat them as code — version-controlled, reviewed, evolving.

---

## What this is NOT

- A static prompt-engineering document. The principles are operational
  rules, applied at specific moments, not background tone.
- A one-time fix. New analyses surface new failure modes; the registry
  grows.
- A substitute for runtime reasoning. The principles guide *how* to
  reason, not what conclusion to reach.

---

## Cross-references

- Long-form principles with examples:
  `zebrahub-multiome-analysis/scripts/utils/AGENT_REASONING_LESSONS.md`
- 1-page quickref:
  `zebrahub-multiome-analysis/scripts/utils/AGENT_REASONING_QUICKREF.md`
- User memory for Claude Code sessions in zebrahub-multiome:
  `~/.claude/.../memory/feedback_agent_reasoning_principles.md`
- Source session writeup:
  `zebrahub-multiome-analysis/notebooks/EDA_peak_parts_list/outputs/V3/marker_gene_queries/pax2a/tf_function_analysis/INTERPRETATION.md`
  (one of the artifacts these principles produced)
