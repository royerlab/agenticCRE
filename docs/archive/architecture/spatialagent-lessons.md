# SpatialAgent — Architectural Lessons for agenticCRE

**Written:** 2026-05-01.
**Source:** Reading of `/hpc/projects/data.science/yangjoon.kim/github_repos/SpatialAgent/`
(Wang et al., *SpatialAgent: An autonomous AI agent for spatial biology*, biorxiv
2025.04.01.646459).
**Full notes:** in worktree
`agenticCRE-agent-architecture-design/docs/architecture/SpatialAgent_architecture.md`
and `agenticCRE_vs_SpatialAgent.md`.

This file is the punchline — the version we want to remember when planning
future architecture work.

---

## The key lesson

**SpatialAgent treats the agent loop as plumbing and invests its complexity
budget in three things: skills, the observation log, and synthesis subagents.**

Their `spatialagent.py` planner is ~150 lines. The `_plan_node` is small and
dumb on purpose. The intelligence lives in:

1. **Skills as routing + recipes.**
   A markdown library (17 templates) that the agent *auto-matches* against
   the user's query and inlines as a workflow template. The matched skill's
   tool list is also forced into the active tool set. The user gets the
   validated recipe by default — not "the agent figures it out".

2. **Disk-persisted observation log.**
   Every tool call gets a `{step, tool, args, result_summary, success,
   duration}` record in `observation_log.jsonl`. The log — not in-memory
   state — is the source of truth.

3. **Subagents as synthesis tools.**
   `report_subagent` and `verification_subagent` are just MCP tools that
   re-read the log + globbed artifacts (figures, CSVs, JSONs) and produce
   a paper-ready markdown report or an adversarial QC review. They work
   from a clean context window because all substrate is on disk.

The architectural punchline: **artifacts on disk + small skill templates +
small synthesis tools beats a smart in-memory orchestrator**, because the
synthesis surface scales independently of the run.

---

## How agenticCRE differs

We are **stronger on the loop, weaker on the surrounding three layers.**

| Layer | agenticCRE today | SpatialAgent | Verdict |
|-------|------------------|--------------|---------|
| Agent loop | Claude Agent SDK (native sub-agents, hooks, MCP, `ToolUseBlock`) | Hand-rolled LangGraph + tag parsing | **Ours wins.** Keep it. |
| Compute isolation | SLURM router + 4 MCP servers out-of-process | Single process, `signal.SIGALRM` timeout | **Ours wins.** Keep it. |
| Typed results | `DesignResult`, `ReasoningTrace`, `ReasoningStep` | `state["messages"]` dict | **Ours wins.** Keep it. |
| Multi-viewer UX | `ISMViewer`×N with background polling, lead-locking | ANSI-color print | **Ours wins.** Keep it. |
| Construct registry | 11 FPs, typed insertion sites, `build_construct()` | Hardcoded paths in tool fns | **Ours wins.** Keep it. |
| **Skill matching** | 22 `SKILL.md` files, fire only when user types `/skill-name` | Auto-matched per query, tools forced into active set | **They win — gap.** |
| **Observation log** | `tool_calls.jsonl` (event-only, no args/results) | Structured per-step `observation_log.jsonl` | **They win — gap.** |
| **Synthesis subagents** | None; user reads logs themselves | `report_subagent` + `verification_subagent` | **They win — gap.** |
| Vision-LLM in loop | None | Auto-interprets every figure created in `<act>` | They win — P1 gap. |
| JSON-configurable hooks | Programmatic Python only | `.spatialagent/settings.json` bash/prompt hooks | They win — P1 gap. |
| Multi-LLM backend | `_retired/llm/` only | Live: Claude/GPT/Gemini/Bedrock/Azure + local embeds | They win — P2 gap. |
| Cost reporting | None | Per-session input/output/$ via `CostCallback` | They win — P2 gap. |

**One-sentence summary:** we built a strong loop and forgot the substrate.
The substrate is what turns "the agent ran" into "the user got a report they
can hand to a reviewer".

---

## What to do about it

A branch (`agent-architecture-design`, worktree
`agenticCRE-agent-architecture-design`) implements the **three P0 gaps**:

| New module | Purpose | Status |
|------------|---------|--------|
| `src/agenticcre/skills_loader.py` (`SkillRegistry`) | Walks `skills/*/SKILL.md`, parses YAML frontmatter, extracts tools from backticks, matches queries via stopword-filtered keyword overlap. Pluggable LLM matcher hook. | ✅ done, 8 tests |
| `src/agenticcre/agent.py` change | In `_build_options(goal)`: matches a skill, appends body to system prompt under "# Workflow Template". | ✅ done |
| `src/agenticcre/hooks.py` extension | `FileLoggingHooks` writes `observation_log.jsonl` (one structured record per tool call). `rebuild_from_tool_calls` backfills it for `query()` one-shot mode. | ✅ done, 4 tests |
| `src/agenticcre/mcp/synthesis_server.py` | New MCP server with `report_subagent` (multi-pass synthesis writing `design_report.md` from log + figures + CSVs + FASTAs, optional Claude vision interpretation) and `verification_subagent` (heuristic alignment checks + ACCEPT/REVISE/MAJOR REVISION verdict). | ✅ done, 9 tests |

All 21 new tests pass. All 57 existing `test_agent.py` + `test_hooks.py`
tests still pass. The 1 unrelated pre-existing failure in
`test_mcp_servers.py` (analysis tool count) is from PR #83.

### Deferred to follow-up PRs

- **P1.1** `inspect_tool_code` foundry tool — let the agent read its own
  tools' source for adaptation. Useful for the `auto-design` line of work.
- **P1.2** Vision-LLM auto-figure interpretation — every PNG produced by a
  tool gets re-fed to Claude vision and the description appended to the
  next observation. Closes the loop on figure-driven debugging.
- **P1.3** JSON-configurable hooks (`.agenticcre/settings.json`) — bash
  and prompt hooks at lifecycle events. Mirrors Claude Code's settings.json.
- **P1.4** Always-loaded core + retrieval split — only valuable once we
  exceed ~50 tools.
- **P2** Cost reporting, multi-LLM reactivation, skill auto-generation.

---

## Why these specific gaps matter for the paper

Our memory says the NeurIPS 2026 deliverable is "5–10 candidate sequences
+ TF motif reports per tissue type" with "end-to-end pipeline automation
+ autonomous strategy selection".

- **Skill matcher** — when a user runs
  `agenticcre run "make me an MHB enhancer at 16hpf"`, the matched
  `decima-optimize` SKILL.md is now inlined upfront (target_celltype,
  insertion_site, fp_name workflow). That is the difference between
  "agentic improvement" and "the LLM rediscovers the recipe each run".
  Required to make the autonomous claim concrete.
- **Observation log** — gives reviewers a per-step audit trail for every
  designed sequence. Required for the reproducibility/audit story.
- **Synthesis subagents** — `design_report.md` *is* the per-tissue-type
  candidate report we owe Vera. Removes the manual write-up step.

These three together turn agenticCRE from "a tool a person operates" into
"a tool that produces paper-ready outputs". That is the headline change.

---

## What "skill matching" concretely means in agenticCRE

The single biggest gap. Worth its own section because the term is abstract
until you map it onto our actual SKILL.md files.

### What we have today (and don't connect)

- **22 SKILL.md files** under `skills/` with YAML frontmatter + workflow
  body: `decima-optimize`, `decima-predict`, `decima-list-celltypes`,
  `cre-design`, `cre-pipeline`, `atac-peaks`, `atlas-search`, `de-analysis`,
  `jaspar-scan`, `tfmodisco-discover`, `motif-validate`, `polygraph-score`,
  `promoter-extract`, `promoter-pipeline`, `random-sequence`,
  `sequence-analysis`, `sequence-validation`, `similarity-optimize`,
  `multi-init-optimize`, `compute-setup`, `decima-filter-tasks`.
- **The slash-command harness** that fires SKILL.md only when the user
  literally types `/skill-name`.

The agent never picks one. Free-text queries fall through to the generic
orchestrator prompt.

### Before vs. after, with our actual skills

| User says (free text) | Today's behavior | With auto-matching |
|---|---|---|
| `"Design a myotome enhancer at 16hpf"` | Orchestrator decision tree → agent must infer `decima_optimize` is the right tool, what celltype/timepoint/insertion_site params look like, etc. | `cre-design` (or `decima-optimize`) SKILL.md body inlined as `# Workflow Template`; `decima_optimize`, `decima_predict`, `decima_list_celltypes` forced into `allowed_tools`. |
| `"Find ATAC peaks near pax6 TSS"` | Generic | `atac-peaks` SKILL.md inlined; `atac_peaks_near_tss`, `refine_promoter_boundaries` forced in. |
| `"Compute DE genes for hepatocyte"` | Generic | `de-analysis` SKILL.md inlined; `de_analysis`, `atlas_search` forced in. |
| `"Run the full promoter design pipeline"` | Generic | `promoter-pipeline` (orchestration skill) inlined — full multi-step workflow with `extract_promoters` → `atac_peaks_near_tss` → `decima_optimize` → `jaspar_scan` → `validate_motifs`. |
| `"What cell types are in 16hpf?"` | Generic | `decima-list-celltypes` inlined; 1-tool workflow. |
| `"What's for lunch?"` | Generic | No match → no skill injection (verified). |

### Terminology — "skill matcher" vs "LLM matcher"

These are **not two different things**. "Skill matcher" is the *role*; the
matcher inside it is one of several possible *implementations*.

```
            ┌──────────────────────────────────────────┐
            │ SkillRegistry.match(query) → Skill | None│   ← the role
            └────────────────┬─────────────────────────┘
                             │ delegates to one of:
        ┌────────────────────┴───────────────────┐
        ▼                                        ▼
┌───────────────────┐                  ┌──────────────────────┐
│ keyword scorer    │  ← what we ship  │ LLM matcher          │
│ (default)         │     today        │ (pluggable, future)  │
│                   │                  │                      │
│ tokenize, stop-   │                  │ one Claude call,     │
│ word filter,      │                  │ skill list in prompt,│
│ overlap-score     │                  │ returns picked name  │
│ vs. each skill    │                  │                      │
│ description.      │                  │ Set via              │
│                   │                  │ set_llm_matcher(fn). │
│ Sub-millisecond.  │                  │ 1-3s per query.      │
└───────────────────┘                  └──────────────────────┘
```

So **today: yes, it's keyword-based, not LLM-driven.** That is a deliberate
choice, not a limitation:

| Property | Keyword scorer (today) | LLM matcher (future option) |
|----------|------------------------|------------------------------|
| Latency before first agent turn | sub-millisecond | 1–3 seconds |
| Determinism | same query → same skill, every time | depends on temperature, model version |
| Failure mode when query is unrelated | no match → no injection → today's behavior | risk of *confidently* injecting the wrong skill |
| Ceiling on # of skills before mis-matches | ~50 | ~hundreds |
| Reproducibility for paper runs | trivial | needs frozen model + seed |

SpatialAgent uses an LLM matcher (their `SkillManager.select_skill` calls
the LLM with a hand-written routing table). At their 17-skill count it works.
At our 22-skill count + tight latency budget + paper-reproducibility need,
the keyword scorer is the right default. The hook to swap it is already
there (`SkillRegistry.set_llm_matcher(fn)`) — no code change needed beyond
writing the LLM matcher itself.

### Mechanically, what the matcher does

For each `start(goal)` call:

1. `SkillRegistry.match(goal)` scores 21 skills via stopword-filtered
   keyword overlap between `goal` and each skill's
   `name + description + triggers`. Min-score threshold rejects unrelated
   queries.
2. If a match wins, `_build_options()` appends the SKILL.md body to the
   system prompt under `# Workflow Template: <name>`.
3. The skill's `tools` list (parsed from backticks like
   `` `decima_optimize` `` in the body) is the "must include" set —
   analogous to SpatialAgent's `skill_tools=` forced into the retriever.

### The concrete win for the paper

Right now, `agenticcre run "design a muscle enhancer at 16hpf"` and
`/decima-optimize target_celltype=myotome timepoint=16hpf` produce
**different** runs because the slash-command path has the workflow recipe
and the natural-language path doesn't.

With auto-matching, the natural-language path inherits the recipe. The
two paths collapse into one. That's the substrate that makes "the agent
autonomously picked the right strategy" a real claim instead of "the
user picked the right slash command".

> **Skill matching is how a free-text user query becomes a guided run.**
> That's the gap SpatialAgent had closed and we hadn't.

---

## How to implement it

> **Correction (2026-08-12).** The implementation was never committed to the
> branch. It existed only as uncommitted files in the
> `agenticCRE-agent-architecture-design` worktree, whose HEAD (`dcabaee`,
> 2026-04-14) is an ancestor of `main` with no unique commits. The files that
> exist nowhere else are now committed under
> `_archive/agent-architecture-design-2026-05/`. Read that directory's `README.md`
> for what is unique and what `main` superseded. The paths named below are the
> original worktree paths, not paths on `main`.

The implementation is in the worktree `agenticCRE-agent-architecture-design`
(uncommitted) and archived under `_archive/agent-architecture-design-2026-05/`.
Below is a tour of what exists and what's left to integrate / verify before
merging.

### Files added (in `agent-architecture-design`)

| File | What it does |
|------|--------------|
| `src/agenticcre/skills_loader.py` | `Skill` dataclass + `SkillRegistry`. Walks `skills/*/SKILL.md`, parses YAML frontmatter, extracts tool names from backticks (filtered against `_TOOL_PREFIXES` and `_TOOL_BLOCKLIST`), keyword-scores against queries with stopword filter. Pluggable LLM matcher via `set_llm_matcher()`. |
| `tests/unit/test_skills_loader.py` | 8 tests: load, parse, match, miss, cache, LLM-override, real-tree smoke test. |

### Files changed

| File | Change |
|------|--------|
| `src/agenticcre/agent.py` | New constructor args `skill_matching=True` and `skills_dir=None`. In `_build_options(goal)`: runs `registry.match(goal)`, appends the matched skill body to `system_prompt` as `# Workflow Template`, logs to stderr. Stores `self._matched_skill` for downstream introspection. |

### How a user would invoke it

No API change. Existing entry points just work:

```python
from agenticcre.agent import AgenticCREAgent

# Skill matching is on by default.
async with AgenticCREAgent(organism="zebrafish", log_dir="logs/") as agent:
    await agent.start("Design a myotome-specific enhancer at 16hpf")
    # → matcher picks `cre-design`, prompt extended.
    # → orchestrator now sees the workflow template upfront.
    async for msg in agent.stream():
        print(msg)
```

To opt out (e.g., for an ablation):

```python
agent = AgenticCREAgent(organism="zebrafish", skill_matching=False)
```

To force a specific skills dir (e.g., for tests or experiments):

```python
agent = AgenticCREAgent(skills_dir="/path/to/custom/skills")
```

### What still needs to happen before merge

1. **Verify on a real GPU run.** The unit tests pass (8 + 4 + 9 = 21 new,
   57 existing untouched), but a clean E2E run with `decima_optimize_seeds`
   on H200 has not been done yet on this branch.
2. **Review skill descriptions.** A few of our SKILL.md descriptions are
   too short for keyword matching to be reliable (e.g., `cre-pipeline` vs.
   `promoter-pipeline` look similar). When tightening: emphasize the
   *triggering* nouns (cell type names, file types, action verbs) in
   `description` and add a `triggers:` list in the frontmatter when the
   description doesn't carry enough signal.
3. **Decide on tie-breaking.** When two skills score equal (e.g.,
   "design enhancer" → `cre-design` and `decima-optimize` both score 1.15),
   we currently pick the first by iteration order. Should be deterministic
   on skill name when scores tie.
4. **Open the PR.** ~~Branch is `agent-architecture-design`, off `main`,
   commits not yet pushed.~~ Superseded: no commits were ever made on that
   branch. The code is archived at `_archive/agent-architecture-design-2026-05/`.
   `SkillRegistry` was then parked by decision — see
   `docs/archive/parked/agent-architecture-design.md`.

### When this is no longer enough

The keyword matcher works at 22 skills. At ~50 it will start mis-matching.
At that point swap in an LLM matcher (≤2s per query) by calling
`SkillRegistry.set_llm_matcher(fn)` where `fn(query, candidates)` runs a
single Claude call with the candidate list and returns the picked skill.
The hook is already there — no code change needed beyond the matcher
implementation itself.

### Why a keyword matcher instead of LLM-from-day-1

- **Latency.** An LLM call before the user's first turn is 1–3s of dead
  time. Keyword matching is sub-millisecond.
- **Determinism.** Same query → same skill, every time. Easier to
  reproduce paper runs.
- **Failure mode is loud.** When the matcher misses, no skill is
  injected and the agent falls back to the generic prompt — same as
  today's behavior. With an LLM matcher, a wrong match injects the wrong
  workflow and the agent confidently runs the wrong recipe.

The LLM matcher is the right answer eventually; the keyword matcher is
the right answer now.

---

## When revisiting this doc

Three questions to ask before adding architectural complexity:

1. **Does the new thing live as an artifact on disk, or as in-memory state?**
   Prefer disk. SpatialAgent's `observation_log.jsonl` is the existence
   proof.
2. **Can it be a markdown template instead of code?**
   Skills are markdown. They are easier to author, easier to read, easier
   to LLM-summarize, and they double as "did the agent know the recipe?"
   evidence.
3. **Is this synthesis (offline, multi-pass, re-reads everything)?**
   If yes, build it as an MCP tool the orchestrator calls at the end.
   Don't try to do it in the live loop.

The temptation is always to make the planner smarter. SpatialAgent's
counterargument: a small planner + rich substrate + synthesis tools beats
a smart planner with no substrate.
