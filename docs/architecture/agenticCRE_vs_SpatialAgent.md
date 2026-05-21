# agenticCRE vs SpatialAgent — Comparison and Adaptation Plan

Companion to `SpatialAgent_architecture.md`. Compares the two systems
on the dimensions that matter for our NeurIPS 2026 paper and proposes a
prioritized list of patterns to adopt.

The goal is **not** to refactor agenticCRE to look like SpatialAgent. It is
to take the small number of patterns SpatialAgent gets meaningfully right
that we are missing, and graft them in.

---

## TL;DR

| Dimension | agenticCRE | SpatialAgent | Winner |
|-----------|-----------|--------------|--------|
| Agent framework | Claude Agent SDK (native sub-agents, hooks, MCP) | LangGraph + LangChain (custom plan/act loop) | **agenticCRE** |
| GPU/HPC integration | SLURM router, MCP-based out-of-process tools | All in-process | **agenticCRE** |
| Tool calling | Native MCP via SDK | Python REPL injection of LangChain tools | tie (different tradeoffs) |
| Skill / workflow library | 22 SKILL.md slash commands, **not auto-selected** | 17 skills, **LLM-matched per query** | **SpatialAgent** |
| Tool-source introspection | None | `inspect_tool_code` reads + returns source + helpers | **SpatialAgent** |
| End-of-run synthesis | None — user reads logs themselves | `report_subagent` + `verification_subagent` (multi-pass) | **SpatialAgent** |
| Per-step observation log | `tool_calls.jsonl` (only tool calls) | `observation_log.jsonl` (code + result + figure interp) | **SpatialAgent** |
| Vision-LLM in the loop | None | `interpret_figure` auto-runs after every `<act>` that creates an image | **SpatialAgent** |
| Hook system | Programmatic SDK hooks, file logging | JSON-configurable bash/prompt hooks (Claude-Code-shaped) | **SpatialAgent** |
| Multi-LLM backend | `_retired/llm/` (Claude/OpenAI/Ollama) | Live: Claude/OpenAI/Gemini/Bedrock/Azure + local embeddings | **SpatialAgent** |
| Cost reporting | None visible | Per-session input/output/$ summary via `CostCallback` | **SpatialAgent** |
| Reasoning trace | `ReasoningTrace` typed dataclass | Plain message list | **agenticCRE** |
| Result extraction | Typed `DesignResult` with scores, paths | Untyped state dict | **agenticCRE** |
| Interactive UX | `ClaudeSDKClient` turn-loop, multi-viewer terminal | Streaming print only | **agenticCRE** |

We are ahead on **infrastructure** (SDK, SLURM, MCP, typed results); they
are ahead on **agent ergonomics** (skill matching, synthesis, vision,
observability, cost, multi-LLM).

---

## 1. Where SpatialAgent is genuinely better

### 1.1 Skill matcher (highest-impact gap)

We ship 22 SKILL.md files under `skills/` (`atac-peaks`, `decima-optimize`,
`promoter-pipeline`, `cre-design`, …). They are usable as `/skill-name`
slash commands but the agent never *picks* one for the user.

SpatialAgent's `SkillManager.select_skill(query)` runs a single LLM call
with all skills' trigger descriptions and returns the best match (or
`NO_MATCH`). The matched skill's content is then injected as a
`[System Context]` `HumanMessage` and the tool names extracted from
backticks are *forced* into the active tool set.

Why this matters for us:
- New users running `agenticcre run "make me an MHB enhancer at 16hpf"`
  currently get the orchestrator prompt's generic decision tree. With a
  skill matcher, they would get `decima-optimize` SKILL.md's specific
  workflow (target_celltype, n_steps, fp_name, insertion_site) inlined
  upfront. That's the difference between "the agent figures it out" and
  "the agent runs the validated recipe".
- Our skills already contain the hard-won knowledge from prior sessions
  (e.g. `promoter-pipeline`'s steps, `decima-filter-tasks`'s celltype
  mapping). Right now that knowledge only fires if the user explicitly
  runs the slash command. Auto-matching makes it the default.

### 1.2 `report_subagent` / `verification_subagent`

Their pattern: every `<act>` step writes a JSONL entry to
`observation_log.jsonl`. At the end, the agent calls one of two subagent
tools that re-read the log, glob for figures and CSVs, vision-interpret
the figures, and synthesize a structured markdown report (or a critical
verification of stated conclusions).

For us, the analogous output would be a **per-design summary report** at
the end of `decima_optimize_seeds_wait`:
- Designed sequence + score
- Trajectory plot interpretation
- TF motif analysis (we have `tfmodisco-discover` and `jaspar-scan`)
- Off-target celltype profile
- A "supports / contradicts the design goal" verification pass

This is exactly what we want for the paper's automated outputs (the "5-10
candidate sequences + TF motif reports per tissue type" deliverable in
our memory). Right now, generating that report is manual.

### 1.3 `inspect_tool_code` (the foundry pattern)

The agent can call:
```python
inspect_tool_code({"tool_name": "decima_optimize"})
```
…and gets back the full source of `optimize_sequence` plus its private
helpers. The agent can then write an *adapted* version inline — say, with
a custom objective or warm-start. We currently have this knowledge
locked in `src/agenticcre/sdk/tools/decima_tools.py`; the agent has to
guess at the implementation.

This would help us with the `auto-design` line of work (LLM agents
proposing ISM strategy variations) — they could *read* the optimizer
source instead of inferring it from prompt text.

### 1.4 Vision-LLM in the loop

`SpatialAgent._display_figures()` runs after every Python `<act>` that
creates an image. It feeds the image + code-derived context to a vision
LLM via `interpret_figure`, and pastes the interpretation into the
`<observation>` block the planner sees next.

For agenticCRE, the equivalent is: after `decima_optimize_seeds` writes a
trajectory PNG, the agent reads it and says "specificity plateaued at
round 60, off-targets are dominated by liver and intestine". This closes
the loop on figure-driven debugging — currently the agent is blind to its
own plots.

### 1.5 JSON-configurable hooks

Our hooks are Python objects (`FileLoggingHooks`, `ReasoningCaptureHooks`)
constructed at agent init. SpatialAgent's hooks load from
`.spatialagent/settings.json` and accept `bash` or `prompt` hook types.
A user without modifying any code can add:

```json
{
  "hooks": {
    "PreAct": [{
      "type": "prompt",
      "prompt": "Review this code for safety: $CODE\nRespond {decision, reason}.",
      "matcher": {"code_type": "bash"}
    }]
  }
}
```

For us this maps cleanly to Claude Code's settings.json model (which we
already lean on). This is a small, valuable add.

### 1.6 Always-loaded core + retrieval split

At 39 tools we don't *need* retrieval, but we should keep the
distinction for when we hit ~80+. Right now everything is `allowed_tools`
in `ClaudeAgentOptions` — there is no notion of "core 5 + domain N".

Tagging `Read`, `Task`, `AskUserQuestion`, plus a small set of
discovery/search MCP tools as core, and the rest as domain-retrievable,
costs us nothing and prepares for scale.

### 1.7 Cost reporting

`CostCallback.print_summary()` at the end of each run prints input/output
tokens and total $. For agenticCRE this would be a single SDK hook
listening to `ResultMessage` and printing the same. Valuable for
budgeting paper-figure runs and for showing reviewers the cost of
end-to-end agentic design.

### 1.8 Multi-LLM backend (parked, but worth noting)

We have an `_retired/llm/` directory with Claude/OpenAI/Ollama. SpatialAgent
treats Claude/Gemini/GPT/Bedrock as first-class via LangChain. For the
paper we don't need this, but in the longer term it's the cleanest way
to test "does the agentic improvement we claim depend on the LLM?".

---

## 2. Where agenticCRE is genuinely better

### 2.1 SDK over LangGraph

The Claude Agent SDK gives us:
- Native sub-agents via the `Task` tool (we use `design_agent`,
  `analysis_agent`, `validation_agent`).
- Native interactive mode via `ClaudeSDKClient` with `AskUserQuestion`.
- Native MCP tool plumbing — every tool gets a stable JSON schema
  without us writing one.

SpatialAgent's tag-parsing loop (`<act>`, `<conclude>`) needs explicit
defensive code (auto-close, hallucinated-tag stripping, parsing-error
retry with hard-stop). The SDK gives us `ToolUseBlock` / `ToolResultBlock`
structurally — there is nothing to parse.

### 2.2 SLURM / GPU routing

`AGENTICCRE_EXECUTION_MODE`, `slurm_wrapper.py`, `ExecutionRouter` — we
can run heavy tools (`decima_optimize`, `decima_optimize_seeds`) in
isolated SLURM jobs while the orchestrator stays on the login node.
SpatialAgent runs everything in one process and just sets a
`signal.SIGALRM(act_timeout=1800)`. For 30-minute ISM jobs that's fine;
for our 14-hour autodesign runs it would be a non-starter.

### 2.3 Typed results

`DesignResult`, `ReasoningTrace`, `ReasoningStep` give downstream code
(scripts, tests, the autodesign pipeline) something stable to consume.
SpatialAgent returns `state["messages"]` — the consumer has to re-parse.

### 2.4 Multi-viewer terminal UI

`ISMViewer` × N with background polling, lead-locking after round 10 —
this is bespoke for our domain and goes beyond what SpatialAgent's
ANSI-color print loop offers.

### 2.5 Construct registry

11 fluorescent proteins + 3+ insertion sites in a typed registry, used
by every prediction tool. SpatialAgent has nothing like this — they
hardcode reference paths in tool functions.

---

## 3. What is essentially equivalent

### 3.1 Tool catalogs

SpatialAgent: 72 tools spread across 7 modules (`databases`, `analytics`,
`literature`, `interpretation`, `subagent`, `coding`, `foundry`).
agenticCRE: 39 MCP tools across 4 servers (`prediction`, `optimization`,
`analysis`, `discovery`). They're different domains; the count delta is
domain breadth, not architectural quality.

### 3.2 The plan-act loop itself

Both are "LLM proposes, harness executes, result feeds back". SpatialAgent
does it with custom tags and LangGraph state; we do it with the SDK's
turn loop. Same shape, different machinery.

### 3.3 Skill markdown templates

Their skills look like our skills: a goal, required tools, step-by-step
workflow with code, error recovery, output files. The format is
basically the same — they just have a discovery layer on top.

---

## 4. What we should NOT adopt

- **LangGraph / LangChain dependency.** We've already paid the cost of
  migrating off our own custom client to the SDK. Going to LangGraph is
  a regression.
- **Tag-based message parsing.** The defensive code (auto-close, hallu-
  cinated tags, parsing-error retry) is *only* needed because LangGraph
  doesn't give them structured tool-use blocks. The SDK does.
- **All-in-process tool execution.** Our SLURM separation is a feature.
- **Vendoring `utag` (or any third-party package) into `resource/`.**
  Their setup is a self-contained conda env; ours leans on shared HPC
  modules. Different deployment models.
- **Hand-written skill routing table inside the matcher prompt.** At 17
  skills it works; at 22 it might still; at 50 it's brittle. Use the
  SKILL.md frontmatter (which we already have) instead.

---

## 5. Prioritized adaptation plan

Ordered by value × ease. Each item lists where the change lives.

### P0 — In this branch

#### P0.1 Skill matcher
- New: `src/agenticcre/skills_loader.py`
  - `SkillRegistry.load_skills(skills_dir)` — walks `skills/*/SKILL.md`,
    parses YAML frontmatter (`name`, `description`, `triggers`, `tools`,
    `related_skills`), stores body.
  - `SkillRegistry.match(query, llm)` — single LLM call, returns
    matched `Skill` or `None`.
  - `SkillRegistry.extract_tools(skill)` — already-parsed `tools` field
    from frontmatter (more reliable than regex on backticks).
- Changed: `src/agenticcre/agent.py`
  - In `_build_options`, after computing the system prompt, run
    `match = registry.match(goal, llm)`. If matched, append the skill
    body to the system prompt under a `# Workflow Template` heading.
  - Force the matched skill's `tools` into `allowed_tools`.
- Cost: ~250 lines + 1 LLM call per `start()`.

#### P0.2 `observation_log.jsonl` + per-step structured logging
- Changed: `src/agenticcre/hooks.py`
  - Extend `FileLoggingHooks` to write `observation_log.jsonl` in
    addition to `tool_calls.jsonl`. Each entry: `{step, ts, tool,
    args, result_summary, success, duration_s}`. Truncate result to
    2000 chars.
- Cost: ~50 lines.

#### P0.3 `report_subagent` and `verification_subagent`
- New: `src/agenticcre/mcp/synthesis_server.py`
  - `report_subagent(goal, save_path)` — reads
    `observation_log.jsonl`, globs figures + CSVs, calls vision LLM on
    figures, generates a markdown report. Output:
    `{save_path}/design_report.md`.
  - `verification_subagent(goal, conclusions, save_path)` — same but
    adversarial.
- Changed: `src/agenticcre/agent.py`
  - Register the new MCP server.
- Cost: ~400 lines for the server + 30 lines of registration.

### P1 — Worth doing soon

#### P1.1 `inspect_tool_code` tool
- New: in an existing MCP server (probably `optimization` since
  that's where the customizable code lives).
  - `inspect_tool_code(tool_name)` returns the source of the named SDK
    tool function plus its private helpers via AST walking.
- Cost: ~150 lines.

#### P1.2 Vision-LLM figure interpretation
- New: `mcp__analysis__interpret_figure(image_path, context)` —
  base64-encodes, calls Claude vision, returns text.
- Hook: extend `FileLoggingHooks.PostToolUse` to detect when a tool
  output references a `.png` path and auto-call `interpret_figure`,
  appending the interpretation to the next `<observation>` the
  orchestrator sees.
- Cost: ~150 lines + careful tool-output parsing.

#### P1.3 JSON-configurable hooks
- New: `src/agenticcre/hooks_config.py`
  - Loads `<repo>/.agenticcre/settings.json`.
  - Schema mirrors SpatialAgent's: `{hooks: {Event: [{type, command|prompt,
    matcher, timeout}]}}`.
  - Wires up bash hooks (`subprocess.run`) and prompt hooks (calls back
    to the user-configured LLM).
- Cost: ~300 lines.

#### P1.4 Always-loaded core + retrieval split
- Pure config change in `src/agenticcre/agent.py`:
  - Define `CORE_TOOLS = ["Read", "Task", "AskUserQuestion",
    "mcp__analysis__list_celltypes", ...]`.
  - Domain tools loaded only if the matched skill or LLM selector
    asks for them.
- Cost: ~50 lines, only valuable once we exceed ~50 tools.

### P2 — Defer until paper is in

#### P2.1 Multi-LLM backend reactivation
- Un-retire `src/agenticcre/_retired/llm/` and adapt to the SDK's
  `model=` argument.
- Useful for the "agentic ablation" baseline (#69).
- Cost: ~500 lines.

#### P2.2 Cost reporting
- New SDK hook reading `ResultMessage.usage` and printing per-session
  $ summary.
- Cost: ~30 lines.

#### P2.3 Skill auto-generation from successful runs
- New: `src/agenticcre/skills_synth.py` — distills a successful
  trajectory into a new SKILL.md candidate. Needs a quality gate.
- Cost: ~200 lines + ongoing curation.

---

## 6. Risk and dependency notes

- **The skill matcher needs an LLM call before the agent's first turn.**
  This adds ~1-3 seconds of latency. Cache by exact-string match (we
  already see this in `SkillManager.select_skill`'s self-caching).
- **Subagents need `observation_log.jsonl` to exist.** P0.3 depends on
  P0.2.
- **Vision-LLM auto-interpretation is the biggest token-cost change.**
  Every figure → vision call → ~1-3K tokens. For a typical decima
  optimization run with 5 trajectory PNGs that's 5-15K extra tokens. Worth
  the cost; should be opt-out via `auto_interpret_figures=False`.
- **The `inspect_tool_code` pattern needs source-file access at runtime.**
  In our SLURM-shipped MCP servers this is fine (the Python source is on
  the same filesystem); not a problem.

---

## 7. What this work is NOT

- **Not a rewrite.** The Claude Agent SDK stays. The SLURM router stays.
  The MCP servers stay. The construct registry stays.
- **Not a refactor of the optimizer code.** Decima tools, ISM tools,
  motif tools — untouched.
- **Not a UI change.** `StreamingUI`, `ISMViewer`, multi-viewer logic —
  untouched.

The diff is additive: new skill-matcher module, new synthesis MCP server,
extended hooks. Nothing existing should change behavior.

---

## 8. Implementation order in this branch

This branch (`spatialagent-inspired`) implements P0.1, P0.2, P0.3 as the
minimal valuable slice. P1 items are listed for the follow-up PR.

1. ✅ `docs/architecture/SpatialAgent_architecture.md` — the reading
2. ✅ `docs/architecture/agenticCRE_vs_SpatialAgent.md` — this doc
3. ⬜ `src/agenticcre/skills_loader.py` — SkillRegistry
4. ⬜ Wire matcher into `agent.py`
5. ⬜ Extend `hooks.py` to write `observation_log.jsonl`
6. ⬜ `src/agenticcre/mcp/synthesis_server.py` — report + verification
7. ⬜ Register synthesis server in `mcp/server_runner.py`
8. ⬜ Tests: `tests/unit/test_skills_loader.py`,
   `tests/unit/test_observation_log.py`,
   `tests/unit/test_synthesis_server.py`

Each item is small and verifiable on its own; the branch can be opened
for partial review at any point.

---

*Compiled 2026-05-01.*
