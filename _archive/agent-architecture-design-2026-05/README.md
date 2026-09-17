# Archive: agent-architecture-design (2026-05)

Reference code from the `agent-architecture-design` branch, rescued on 2026-08-12.

Two docs on `main` point at this work as if it lived in a branch:

- the SpatialAgent lessons note at line 233 (not in this repository; see docs/README.md) — "The implementation is
  **already in the branch** `agent-architecture-design`".
- the parked agent-architecture design note (not in this repository; see docs/README.md) — "Contains a full
  SpatialAgent-inspired implementation of ... 21 new tests ... This worktree stays
  as a reference."

**Both pointers were wrong.** The code was never committed. It existed only as
uncommitted files in the worktree working tree, so a `git clean` or a worktree
removal would have destroyed it. Verified:

```
$ git -C agenticCRE-agent-architecture-design merge-base --is-ancestor HEAD origin/main && echo "no unique commits"
no unique commits
$ git log --all --oneline -- src/agenticcre/skills_loader.py | wc -l
0
```

Branch HEAD was `dcabaee` (2026-04-14, PR #83), 648 commits behind `main`. The
files were edited 2026-05-01 to 2026-05-03.

This directory holds the files that exist nowhere else. It is archived code, not
live code. Nothing here is imported by the package.

## Contents

| File | Lines | Status on `main` |
|------|-------|------------------|
| `skills_loader.py` | 359 | Absent. `grep -rn SkillRegistry src/ tests/` returns 0 hits. |
| `test_skills_loader.py` | 130 | Absent. `main`'s `tests/unit/test_skills_loader.py` shares the filename but tests the `agenticcre.skills` package, not `SkillRegistry`. |
| `synthesis_server_draft.py` | 655 | Mostly superseded by `src/agenticcre/mcp/synthesis_server.py` (779 lines). Three functions are unique — see below. |
| `agent_skillregistry_wiring.patch` | 83 | The `AgenticCREAgent` integration point for `SkillRegistry`. Absent from `main`. |

All four are byte-identical copies of the worktree files.

### What in `synthesis_server_draft.py` is unique

`main` rewrote this server and renamed most helpers (`_build_design_report`,
`_load_observation_log`, `_list_artifacts`, `_verify_design`, `record_step_mcp`).
Three functions have no counterpart on `main`:

- **`_vision_interpret` (lines 155-246)** — sends run figures to Anthropic vision
  and returns `{filename: interpretation}`. `grep -rnE "media_type|_vision_interpret" src/`
  on `main` returns 0 hits, so this is the only implementation that exists.
  It handles the 5 MB per-image API limit by downscaling with PIL at
  `sqrt(4_500_000 / len(data))`, skips PDF and SVG because Claude vision accepts
  PNG/JPEG/WEBP/GIF, returns `{}` when `ANTHROPIC_API_KEY` is unset, and wraps the
  blocking client call in `asyncio.to_thread`.
- **`_summarize_csv` (lines 84-116)** and **`_summarize_json` (lines 117-128)** —
  preview file contents for the report. `main`'s `_list_artifacts` inventories
  paths only; it does not read artifact contents.

I did not run any of this code. It was written against the 2026-04-14 tree and
has not been executed against current `main`.

## Why it is archived rather than merged

the parked agent-architecture design note (not in this repository; see docs/README.md) records the decision, and that
decision still stands: `SkillRegistry` was deliberately not ported to v1 because
"recipes / skill matching would short-circuit the LLM reasoning we want biologist
colleagues to grade." `main` instead loads a skill body per role through
`load_skill(role)` in `src/agenticcre/sdk_agents.py`.

`skills_loader.py` would also not work as-is. Its `_default_skills_dir()` resolves
to a root-level `skills/` directory, which was archived to
`_archive/plugin-skills-2026-01/` on 2026-05-19. Against current `main` it loads
zero skills.

The observation-log extension from this branch **was** ported, as M2. `main`'s
`hooks.py` carries it and has since added per-role log splitting and reasoning
backfill. The synthesis server was ported as M3.

## If you resume this work

the parked agent-architecture design note (not in this repository; see docs/README.md) states the resume trigger:
re-evaluate `SkillRegistry` only if biologist evaluation shows the agent's
reasoning consistently misses workflow patterns even when given domain knowledge.

the SpatialAgent lessons note (not in this repository; see docs/README.md) carries the design rationale
that outlives the code: why a keyword scorer is the default matcher rather than an
LLM matcher (no pre-turn latency, same query gives the same skill across runs, and
a miss falls back to the generic prompt instead of injecting the wrong skill), and
the ~50-skill point at which to swap in an LLM matcher through
`set_llm_matcher()`.

Vision figure interpretation is listed there as gap **P1.2**. `_vision_interpret`
in this directory is a starting point, but wiring it into `main`'s rewritten
report builder is a behavior change to production report output and needs a test
plan plus an API key.

## Draft test files (added 2026-08-14)

`test_observation_log_draft.py` and `test_synthesis_server_draft.py` were the last two
files in the `agent-architecture-design` worktree whose bytes existed nowhere in git.
They are archived here so the worktree could be removed without losing them.

Both are **superseded** by `main`'s versions at the same original paths, verified by
comparing behaviours rather than hashes (the drafts differ from main's files):

| draft | tests | superseded by |
|---|---|---|
| `test_observation_log_draft.py` | 4 | `tests/unit/test_observation_log.py`, 11 tests |
| `test_synthesis_server_draft.py` | 9 | `tests/unit/test_synthesis_server.py`, 27 tests, incl. path-traversal and symlink-escape coverage the drafts lack |

They test private helpers of the draft `synthesis_server.py`, which is itself preserved
byte-for-byte here as `synthesis_server_draft.py`.

**One assertion did not carry over.** The draft's
`test_format_observation_history_includes_failures` pins a `✗` failure marker. No test on
`main` asserts that marker, and the glyph changed: `synthesis_server.py:264` renders
`"✅" if rec.get("success") else "❌"`. The behaviour survives; only the assertion on the
character was dropped. Reinstating it means asserting `❌`, not `✗`.

Do not run these files. They import against the 2026-05 tree and will fail on current `main`.
