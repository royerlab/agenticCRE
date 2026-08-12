# Parked: agent-architecture-design (substrate ideas reference)

**Worktree:** `../agenticCRE-agent-architecture-design`
**Branch:** `agent-architecture-design`
**Archived code:** `_archive/agent-architecture-design-2026-05/`

> **Correction (2026-08-12).** The branch holds no commits — its HEAD is an
> ancestor of `main`. The implementation below was uncommitted worktree content,
> so "this worktree stays as a reference" gave it no protection. The files that
> exist nowhere else are now committed under
> `_archive/agent-architecture-design-2026-05/`, which also records what `main`
> superseded.

Contains a full SpatialAgent-inspired implementation of:

- `SkillRegistry` (`src/agenticcre/skills_loader.py`)
- observation log extension to `FileLoggingHooks`
- `synthesis_server.py` with `report_subagent` + `verification_subagent`
- 21 new tests

## What we port to v1

For v1 we port only the SUBSET of ideas that **don't bias the reasoning trace**:

| Idea | Ported via | Notes |
|---|---|---|
| Observation log extension | M2 | full args/results + `reasoning` field per tool call |
| Synthesis server (`report_subagent`, `verification_subagent`) | M3 | reads observation log + artifacts, writes design + verification reports |

## What we INTENTIONALLY do NOT port to v1

| Idea | Why not |
|---|---|
| `SkillRegistry` / skill matcher | Recipes / skill matching would short-circuit the LLM reasoning we want biologist colleagues to grade. M1-domain replaces this with **knowledge enrichment** instead (facts, not tool sequences). |

## Resume trigger

Re-evaluate adding the `SkillRegistry` only if **biologist evaluation later
shows** the agent's reasoning consistently misses workflow patterns even
when given domain knowledge. At that point a `SkillRegistry` could be added
without recipe-style prescriptions (e.g. "these are available workflow
templates; pick one if appropriate, else reason from first principles").

This worktree stays as a reference. **Do not rebase or develop here.**
