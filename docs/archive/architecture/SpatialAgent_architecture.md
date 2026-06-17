# SpatialAgent Architecture

A reading-based architectural analysis of the SpatialAgent codebase
(`/hpc/projects/data.science/yangjoon.kim/github_repos/SpatialAgent/`,
biorxiv:2025.04.01.646459, Wang et al.). Compiled from `spatialagent/` (~12K
LoC), accompanying `docs/`, and the `main.ipynb` quick-start.

The aim is to give us — agenticCRE — a clear picture of what an
"autonomous bio-domain agent" looks like outside our own walls so we can decide
which patterns are worth borrowing.

---

## 1. Bird's-eye view

```
                   ┌──────────────────────────────────────────┐
                   │  User query (string + thread_id)         │
                   └────────────────┬─────────────────────────┘
                                    │
                       ┌────────────▼─────────────┐
                       │   SkillManager           │   (LLM-matched
                       │   (17 markdown templates)│    workflow template;
                       └────────────┬─────────────┘    extracts `tool_name`s)
                                    │ skill_tools
                       ┌────────────▼─────────────┐
                       │   LLMToolSelector  /     │   (picks 5-20 tools
                       │   EmbedToolRetriever     │    from 72 catalog,
                       │   (always-loaded core 5) │    + skill_tools forced in)
                       └────────────┬─────────────┘
                                    │ active_tools (≤20)
                                    ▼
                       ┌──────────────────────────┐
                       │  LangGraph state machine │
                       │       plan → act         │   (loops until
                       │       ↑       │          │    <conclude> or
                       │       └───────┘          │    recursion_limit=50)
                       └────────────┬─────────────┘
                                    │
                       ┌────────────▼─────────────┐
                       │  Stateful Python REPL    │   (single namespace,
                       │  + Bash subprocess       │    pre-imports sc/sq/np/pd,
                       │  + figure capture        │    auto-injects all 72
                       │  + vision LLM            │    tools as callables)
                       │    interpretation        │
                       └────────────┬─────────────┘
                                    │ <observation>
                                    ▼
                              [back to plan]
                                    │
                                    │ at any point:
                                    ▼
                       ┌──────────────────────────┐
                       │  Subagent tools          │
                       │   • report_subagent (6)  │   (multi-pass synthesis
                       │   • verification (5)     │    of saved artifacts)
                       └──────────────────────────┘
```

The whole thing is glued together by **LangGraph** (a `StateGraph` with two
nodes: `plan` and `act`) and **LangChain** (`@tool` decorators, `ChatPromptTemplate`,
`BaseMessage` types). LangGraph supplies the cycle and the message buffer
(`AgentState["messages"]`); everything else is custom.

---

## 2. The Plan-Act-Conclude loop

`spatialagent/agent/spatialagent.py` is 997 lines. The control flow is
intentionally simple: no separate "router" or "tool-call dispatcher" agent.

### `_plan_node` (the LLM turn)

1. **Detect new user turn** by counting `HumanMessage`s. On a new turn:
   - Call `SkillManager.select_skill(query)` → up to `num_skills` matched
     skill templates (markdown). These are then `format_skill_guidance()`-ed
     and forwarded to the LLM as a *single* `[System Context]` `HumanMessage`
     (so it lives in the conversation, not the system prompt — same context
     window, but enables turn-aware caching and avoids re-sending on every
     subsequent tick).
   - From the matched skill, regex-extract `` `tool_name` `` backticks and
     pass them as `skill_tools=` to either `LLMToolSelector.select(...)` or
     `EmbedToolRetriever.select(...)`. The selected set is the union of:
     - `ALWAYS_LOADED_TOOLS` (5 core: `execute_python`, `execute_bash`,
       `inspect_tool_code`, `query_pubmed`, `web_search`)
     - skill-extracted tools
     - LLM/embedding-picked tools (capped at `max_tools=20`)
   - Render the active set as `**name**: description` plus parameter list,
     and inject as part of the `[System Context]` message.
2. **Invoke the LLM** with `[SystemMessage] + state["messages"]`.
3. **Parse the response** for `<think>`, `<act>`, `<conclude>` tags.
   - Auto-close unclosed tags (defensive against truncation).
   - Strip hallucinated `<observation>` tags (a common Claude failure mode
     they've seen).
   - Route: `<conclude>` → END; `<act>` → `act` node; otherwise loop back
     to plan.
   - **Parsing-error recovery**: if no tag is found, append a corrective
     `HumanMessage`. If this happens twice, hard-stop with a terminal
     `AIMessage`. (Avoids infinite loops on safety-blocked outputs.)

### `_act_node` (executes one block)

1. Extract code from `<act>...</act>`.
2. Detect Bash vs Python by `#!BASH` / `# Bash` prefix.
3. Execute via `ToolExecutor.execute_tool("execute_python"|"execute_bash", ...)`
   under a `signal.SIGALRM(act_timeout=1800s)` timeout. The result is wrapped
   in `<observation>...</observation>` and pushed back into `state["messages"]`.
4. **Auto-figure interpretation** (Python only): scans `save_path` and
   `sc.settings.figdir` for new images, displays them (Jupyter `IPython.display`
   if available), then optionally calls `interpret_figure(image_path, context, focus)`
   — a vision-LLM tool. The interpretation text is appended to the
   `<observation>` block, so the planning LLM sees what its own figure
   actually looked like.
5. **Observation logging**: every step is appended to a JSONL file
   (`save_path/observation_log.jsonl`) with `{step, timestamp, code_snippet,
   result_summary, figure_interpretations}`. This is the audit trail and the
   raw material for the `report_subagent`.

### `run` (the outer driver)

- `app.stream(initial_state, stream_mode="values")` — LangGraph yields the
  full state on each transition, so the driver can print only new messages
  via `prev_message_count`.
- Multi-turn support is via LangGraph's `MemorySaver` checkpointer keyed by
  `thread_id` (UUID by default; user can pass an explicit one).
- Two termination conditions: `<conclude>` tag *or* `recursion_limit=50`.
- The driver is also responsible for the colored terminal display
  (`<act>` red, `<observation>` blue, `<conclude>` rendered as Markdown via
  `rich`).

---

## 3. Tool system

`spatialagent/agent/tool_system.py` (531 lines).

### `Tool` dataclass

A provider-neutral abstraction: `name`, `description`, `function`,
`input_schema`, `examples`. Has `to_claude_format()`, `to_openai_format()`,
`to_gemini_format()`, and `to_text()` (used as input for embedding-based
retrieval).

### `ToolRegistry`

- Stores `Dict[str, Tool]`.
- Lazy-builds normalized embeddings (Qwen3-0.6B local by default, see
  `make_llm.py::LOCAL_EMBEDDING_MODELS` — also supports PubMedBERT,
  BiomedBERT). `build_embeddings()` runs once on first retrieval and
  caches.
- `register_langchain_tool()` is the bridge — it accepts a vanilla LangChain
  `@tool` and pulls `args_schema.model_json_schema()` to populate
  `input_schema`. This is how all 72 tools get into the registry without
  ever being decorated by SpatialAgent itself.

### Two retrievers (interchangeable)

| Class | Mechanism | When to use |
|-------|-----------|-------------|
| `LLMToolSelector` | Builds a "Available tools" catalog with one-line descriptions, asks the LLM to return a JSON array of 5-20 names | Default. Best F1 (Claude/Gemini hit 100% recall on the published 8-task benchmark). |
| `EmbedToolRetriever` | Cosine similarity between query embedding and `tool.to_text()` embeddings | Fast, no LLM call. Lower precision. |

Both share the `ALWAYS_LOADED_TOOLS` + `skill_tools=` contract, so the
selection layer never has to learn that `execute_python` is essential.

### `ToolExecutor`

Thin: `execute_tool(name, **kwargs)` looks up the function, calls it, traps
exceptions and returns `{"error": ..., "tool": ...}`. The agent's main
execution path actually goes through the **REPL namespace injection**
described next, not through this executor — `ToolExecutor` is used for the
two coding tools (`execute_python`, `execute_bash`) only.

### Programmatic tool calling via REPL namespace

This is the architectural punch-line and what differentiates SpatialAgent
from a "tool-use" agent in the OpenAI/Anthropic sense.

```python
# in SpatialAgent.__init__ (lines 142-189):
def make_tool_wrapper(langchain_tool, ws_model=None):
    def wrapper(*args, **kwargs):
        # Accept BOTH dict-style and kwarg-style calls
        if len(args) == 1 and isinstance(args[0], dict):
            input_dict = args[0]
        else:
            input_dict = kwargs
        return langchain_tool.invoke(input_dict)
    return wrapper

inject_tools_into_repl({tool.name: make_tool_wrapper(tool) for tool in tools})
```

The REPL (`_StatefulPythonREPL` in `tool/coding.py`) holds a single
`namespace` dict that becomes both globals and locals at `exec` time. Tools
are stored as `namespace[tool_name] = wrapper`. The LLM then writes:

```python
result = search_panglao({"cell_types": "T cell", "organism": "Hs", "tissue": "liver"})
```

…which is just a normal Python call. There is **no JSON-schema tool-use
round-trip**. The LLM emits Python; Python calls the wrapper; the wrapper
calls `langchain_tool.invoke()`; the result lands in `stdout`, gets captured
into `<observation>`, and the next plan turn reads it.

This buys two things:
- **Cross-model parity**: Claude prefers `{"a": 1}`; Gemini/GPT prefer
  `a=1`. The wrapper accepts both and there is exactly one LLM-facing
  protocol (Python source).
- **Composability**: the LLM can write `dfs = [search_panglao(...) for ct
  in cell_types]`, store intermediate state in REPL variables, and chain
  tools without round-tripping through the harness.

The cost is that every tool runs in the agent's process (no isolation), and
the LLM has to learn one extra thing: tools are *already imported*, do not
`import tools` (the system prompt has a long warning about this).

### Always-loaded core (`ALWAYS_LOADED_TOOLS`)

```python
["execute_python", "execute_bash", "inspect_tool_code",
 "query_pubmed", "web_search"]
```

These five give the agent a baseline competency: run code, run shell,
read its own tool sources (for adaptation), search literature, search the
web. Domain-specific tools layer on top via retrieval. The "always-loaded"
quota is *separate* from the 5-20 retrieval quota, so the LLM doesn't waste
slots on them.

### `inspect_tool_code` (the foundry pattern)

`spatialagent/tool/foundry.py` is small (242 lines) but conceptually big.
The LLM can call:

```python
inspect_tool_code({"tool_name": "search_panglao"})
```

…and gets back the *full source code* of the tool plus all of its private
helpers (collected via AST + recursive `_get_module_functions`). The intent
is that when a stock tool doesn't quite fit, the LLM reads the source and
writes an inline adapted version inside its next `<act>`. This makes the
tool catalog *extensible at runtime* without code changes — the agent
"forks" tools.

---

## 4. Skill system

`spatialagent/agent/skills.py` (449 lines) + `spatialagent/skill/*.md` (17
templates).

A skill is a markdown file. SpatialAgent ships:
`annotation, cell_cell_communication, cell_deconvolution, cellphonedb_analysis,
database_query, gene_imputation, liana_analysis, ligand_receptor_discovery,
mapping_validation, multimodal_integration, panel_design, sequence_analysis,
spatial_deconvolution, spatial_domain_detection, spatial_mapping,
squidpy_analysis, trajectory_inference`.

### Selection

`SkillManager.select_skill(task_query, num_skills=1)` ships a single LLM
call with:
- A long system prompt that lists every skill name with a 1-2 sentence
  *trigger description* (when to use, when not to use). This is a
  hand-written routing table, not a learned embedding.
- A `NO_MATCH` escape hatch for "general questions, simple queries".
- A "verbose response" retry — if the LLM responds with prose instead of a
  bare skill name, a second pass with a stricter prompt is fired.
- A fallback that scans the response text for any literal skill name (so
  even a chatty answer can still resolve).
- An MCQ-options stripper: removes `\nOptions: A. ... B. ...` before
  matching, because the multi-choice clutter confuses the matcher.

### Tool extraction

`extract_tools_from_skill(content)` regex-pulls tool names from
`` `backticks` `` and `**Tool**: ...` markers in the markdown. A prefix
filter (`query_`, `search_`, `tangram_`, `cellphonedb_`, etc.) keeps it
from grabbing `cell_type` or `save_path`. The matched tool names are the
"forced" set passed to the retriever — meaning whatever the retriever
selects, the skill's tools are *guaranteed* to be present.

### Skill content (e.g. `panel_design.md`)

The 372-line `panel_design.md` is representative. Sections:
1. **Goal** — one-sentence success criterion ("exactly N genes, balanced
   representation").
2. **Required Tools** — table mapping each tool to purpose and required
   parameters.
3. **Critical / gotchas** — `extract_czi_markers` requires `organism=` or
   silently returns 0 cell types. Hard-won knowledge from past failures.
4. **Strategy** — domain reasoning the LLM should apply (e.g., "allocate
   more genes to abundant cell types").
5. **Step-by-step workflow** — 7 numbered steps with concrete code
   examples. Each step has rationale + a code block + a sanity check.
6. **Error recovery table** — symptom → cause → fix.
7. **Output files** — what the skill must produce.
8. **Validation checklist** — final boolean checks before declaring done.

The system prompt explicitly says "Follow these steps systematically. You
may adapt or extend the workflow…" — so skills are guidance, not a fixed
plan. The agent can deviate but starts from a known-good template.

### Skill auto-generation (`generate_skill_from_memory`)

A round-trip mechanism: after a successful run, the LLM is asked to
distill the agent's `<act>` history into a new markdown skill template,
which is then dumped into `skills_dir`. Not deeply integrated (no
quality-gate, no human review step), but the scaffolding is there to grow
the skill library from successful trajectories.

---

## 5. Hooks system

`spatialagent/hooks.py` (396 lines).

This is **deliberately Claude-Code-shaped**: the hook event names mirror
Claude Code's `Start`, `Stop`, `PreToolUse`, `PostToolUse`, plus
agent-loop-specific ones (`PrePlan`, `PostPlan`, `PreAct`, `PostAct`,
`PreRoute`, `PreConclusion`).

### Loading

- Reads `<package_root>/.spatialagent/settings.json`.
- Schema:
  ```json
  {
    "hooks": {
      "<EventName>": [
        {
          "matcher": {"code_type": "bash"},
          "type": "bash" | "prompt",
          "command": "...",   // for bash
          "prompt": "...",    // for prompt
          "timeout": 30
        }
      ]
    }
  }
  ```
- Supports a nested `{"hooks": [...]}` shape inside the matcher block (for
  Claude-Code-format compatibility).

### Two hook types

| Type | Mechanism | Decision protocol |
|------|-----------|-------------------|
| `bash` | `subprocess.run(command, shell=True, env=context)` | Exit 0 = approve. Or output `{"decision": "approve\|block", "reason": "..."}` JSON. |
| `prompt` | `llm.invoke(prompt_with_$VAR_substitution)` | LLM must respond with `{"decision": ..., "reason": ...}` JSON. Falls back to keyword search ("block", "deny"). |

Variables `$QUERY`, `$CODE`, `$CODE_TYPE`, `$RESULT`, etc. are substituted
into both `command` and `prompt`. `$ARGUMENTS` gets the entire context as
JSON.

### Decision aggregation

`HooksManager.execute(event, context)` runs all matching hooks for the
event. **Any blocked hook short-circuits** the whole chain — no later
hooks run, the `HookResult` returns `decision=block`, and the agent
surface receives an error. Exception during hook → default approve (fail
open).

### Why this design

The same JSON config can wire up: input logging, code-safety LLM review
before `PreAct`, query auditing on `Start`, conclusion sanity-checking on
`PreConclusion`. It reuses Claude Code's mental model so users who already
know that surface get hooks for free.

---

## 6. Subagent tools

`spatialagent/tool/subagent.py` (757 lines). Two tools:

### `report_subagent`

A 6-pass synthesis pipeline that turns the agent's saved artifacts into a
publication-quality markdown report:

1. **Inventory** — read `observation_log.jsonl`, glob figures (`.png|.jpg|.svg`),
   CSVs, JSONs.
2. **Vision-interpret** up to 15 figures with the main agent's LLM (vision
   mode), capped at 4MB after `_resize_image_if_needed`.
3. **CSV summary** — shape, column names, numeric stats, head(3).
4. **JSON summary** — read up to 5 JSON sidecar files.
5. **Observation narrative** — format up to 20 logged steps as a story.
6. **Generate** — one big LLM call (`max_tokens=16384`) with a structured
   template (Executive Summary → Introduction → Methods → Results →
   Discussion → Conclusions → Limitations → Future Directions → Methods
   Details). Saves both `.md` and a styled `.html`.

### `verification_subagent`

A 5-pass adversarial check on a stated set of conclusions:

1. Inventory artifacts.
2. Vision-verify a *strategic sample* of figures (first/middle/last/3rd/2nd-3rd
   indices) — explicitly tells the vision LLM "answer if this contradicts
   the conclusions, find unmentioned patterns".
3. Read CSVs to verify quantitative claims (extract min/max/mean,
   categorical distributions).
4. Re-summarize the last 10 observations.
5. Generate a verification report scored on Query Alignment, Evidence
   Support, Completeness, Scientific Rigor, with `ACCEPT / REVISE / MAJOR
   REVISION NEEDED` verdict.

### Why the subagent pattern is interesting

Each subagent is *just another `@tool`* registered in the catalog, so the
main agent calls it the same way it calls `search_panglao`. But each
subagent owns its own multi-LLM workflow with full vision capability,
artifact-aware logic, and structured output. The main agent can now
delegate "write the paper" or "audit my conclusions" without holding all
the figures in its own context window. The pattern works because all
artifacts persist on disk (`save_path` + `observation_log.jsonl`) — the
subagent can re-read them from a clean slate.

Both subagents inherit the main agent's model via `get_agent_model()` from
`spatialagent/agent/__init__.py::_agent_config`, with a `DEFAULT_MODEL`
fallback. So if the main agent is on Opus, the report is also written by
Opus.

---

## 7. Multi-model abstraction (`make_llm.py`)

654 lines. Supports **Azure OpenAI, OpenAI, Anthropic Claude, Google
Gemini, AWS Bedrock**. Each provider gets a thin wrapper that:

- Returns a LangChain `BaseChatModel` (so everything downstream is
  uniform).
- Knows per-model capability flags (`supports_temp`, `supports_stop`).
- Threads in a `CostCallback` (also a `BaseCallbackHandler`) that logs
  every (input_tokens, output_tokens) pair, computes per-model cost from
  `COST_RATES`, and prints a session summary at the end of `run()`.
- For Bedrock: profile-based AWS auth, region defaults, even an
  (commented-out) extended-thinking helper.

Default stop sequences: `["</act>", "</conclude>"]` — keeps the LLM from
running its mouth past the end of an action block. GPT-5 doesn't support
stops, so for those models the `make_llm` factory returns an LLM with
`stop_sequences=[]` and the agent relies on response parsing alone.

The **model-name resolution** in `SpatialAgent.__init__` is robust to
LangChain's inconsistency: tries `deployment_name → model_id → model_name
→ model` in order. The resolved name is stored in
`_agent_config["model"]` and used by every subcomponent (subagents, tool
selectors) via `get_agent_model()`. This means there is *one* concept of
"the agent's model" and it propagates uniformly.

Local embeddings are first-class (Qwen3-0.6B / PubMedBERT / BiomedBERT) —
you can run end-to-end without any embedding-API keys, which matters on
HPC where outbound calls to OpenAI's embedding endpoint are often
firewalled. Toggled via `USE_LOCAL_EMBEDDINGS=true|false`.

---

## 8. Observability

The agent persists two parallel records:

- **`observation_log.jsonl`** in `save_path/`. One line per `<act>` step:
  `{step, timestamp, code_snippet, result_summary, figure_interpretations}`.
  Streamed-write via `open(...'a')`. Read by the report and verification
  subagents.
- **In-process `self.observation_log`** (a list, mirror of the JSONL) for
  single-session in-memory access.

The terminal output uses ANSI color codes per tag (`<act>` red,
`<observation>` blue, `<conclude>` rendered as Markdown via `rich`). It's
the only frontend — there is no web UI, dashboard, or live-updating panel.
The Jupyter `main.ipynb` shows it works inline because the REPL detects
IPython and uses `display(Image(...))`.

Cost reporting: `CostCallback.print_summary()` is called at the end of
each `run()` and prints `{model, input_tokens, output_tokens, total_cost}`.

---

## 9. Data assets

`data/`:
- `Cell_marker_All.csv` (CellMarker 2.0 dump)
- `cell_type_ontology.json`
- `czi_census_datasets_v4_short.csv` (CZI CELLxGENE catalog)
- `PanglaoDB_markers_27_Mar_2020.tsv`

These are *checked into the repo*, so the agent never needs to download
reference data on a fresh clone. The retrieval tools (`search_panglao`,
`search_cellmarker2`, `extract_czi_markers`) read these files directly.

`resource/` ships a vendored copy of `utag` (a third-party unsupervised
spatial clustering tool) plus `requirements.txt`. So the package is mostly
self-contained — `setup_env.sh` creates a fresh `spatial_agent` conda env
and installs everything.

---

## 10. Design principles (as I read them)

1. **One LLM, many roles** — the same model name reaches every layer
   (planner, skill matcher, tool selector, subagent, hook). Switching
   model is a single argument; no per-component config.

2. **Tools are Python functions, not JSON schemas** — the agent writes
   Python that calls functions injected into a stateful REPL. There is no
   tool-use round-trip, no schema validation per call, no "the LLM picked
   tool X with args Y" message. Just code.

3. **Skills are markdown, not code** — domain workflows live in
   human-readable templates that double as LLM context and as the source
   of "must include" tool lists. Easy to author, easy to read, easy to
   regenerate.

4. **Always-loaded core + retrieval** — the LLM gets a baseline of 5
   universal tools no matter what, plus 5-20 task-relevant ones. Token
   budget stays bounded; capability stays high.

5. **Observation log is the source of truth** — every action is persisted
   as JSONL on disk. Subagents work from disk, not from in-memory state.
   This is what makes "summarize my whole analysis" actually feasible
   without context-window engineering.

6. **Vision is part of the loop** — figures aren't just outputs; they're
   re-fed to the planning LLM as text descriptions, so the agent "sees"
   what it produced. This is rarer than it should be in agent
   architectures.

7. **Small, focused planner; complex tools** — `_plan_node` is ~150
   lines. Most of the cleverness lives in the tools (3.8K-line
   `analytics.py` for the spatial bio surface, 1.2K `databases.py`,
   757 `subagent.py`). The planner is essentially a stable parser around
   LangGraph.

---

## 11. What we should NOT copy from SpatialAgent

To keep this honest:

- **LangGraph + LangChain dependency** — heavyweight, opinionated,
  introduces its own bug surface. We're already using the Claude Agent
  SDK, which gives us interactive UX and sub-agents natively. Migrating
  back would be a regression.
- **Tag-based parsing (`<act>`, `<conclude>`)** — works, but the SDK's
  `ToolUseBlock` / `ToolResultBlock` is structurally cleaner. Their
  parsing-error retry path exists *because* the LLM sometimes drops a tag.
- **Single-process tool execution** — they accept that any tool can crash
  the whole agent. We already have SLURM routing for heavy lifters; that
  isolation is worth keeping.
- **Skill-matching with hand-written routing table** — works at 17 skills,
  doesn't scale. Embedding-based matching with a learned threshold is
  probably right at our scale.
- **The full 72-tool retrieval system** — we have 39 tools. At 39, "load
  all" is feasible (we already do it). Retrieval becomes worth it past
  ~50.

---

## 12. Reading-order map (for revisiting)

Listed by descending architectural density:

1. `spatialagent/agent/spatialagent.py` (997 lines) — the main loop.
2. `spatialagent/agent/tool_system.py` (531 lines) — registry, retrievers,
   executor.
3. `spatialagent/agent/skills.py` (449 lines) — skill loading / matching /
   tool extraction.
4. `spatialagent/hooks.py` (396 lines) — hook event model, JSON-config
   loader.
5. `spatialagent/agent/make_prompt.py` (170 lines) — single
   `SYSTEM_PROMPT` template.
6. `spatialagent/tool/coding.py` (350 lines) — stateful REPL + figure
   capture.
7. `spatialagent/tool/subagent.py` (757 lines) — report and verification
   subagents.
8. `spatialagent/tool/foundry.py` (242 lines) — `inspect_tool_code` AST
   walker.
9. `spatialagent/skill/panel_design.md` (372 lines) — skill template
   anatomy.
10. `spatialagent/agent/make_llm.py` (654 lines) — multi-provider LLM
    factory + cost callback.

---

*Compiled 2026-05-01 from SpatialAgent commit at the time of reading. See
also accompanying `docs/architecture/agenticCRE_vs_SpatialAgent.md` for
the comparison and proposed adaptations.*
