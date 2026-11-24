
# AgenticCRE Agent Architecture — As Implemented

**Date:** 2026-06-24
**Scope:** The SDK-native `AgenticCREAgent` runtime (`src/agenticcre/agent.py` and collaborators) on `main`.
**Purpose:** A code-grounded reference describing how the agent is actually built — the runtime stack, how tools are called and orchestrated, how sub-agents are coordinated, how provenance is captured, and the policy layer. Doubles as source material for the manuscript Methods section.
**Provenance:** Produced by a 5-stream source-tracing pass (75 file reads) over agent.py, hooks.py, sdk_agents.py, sdk/prompts.py, the six `mcp/` servers, sdk/execution.py, sdk/slurm_executor.py, mcp/slurm_wrapper.py, mcp/server_runner.py, sdk/result.py, and cli/stream.py. Every claim carries a `file:line` citation; see the Source Map appendix. This is "as-built," not aspirational — where the code diverges from the paper or the obvious mental model, that is flagged in §8.

> Companion document: `docs/manuscript/manuscript-code-audit-2026-06-16.md` (manuscript ↔ code divergences). This file is the authoritative description of the *current* implementation that the corrected Methods should match.

---

## Contents

1. [Runtime stack — four kinds of process](#1-runtime-stack--four-kinds-of-process)
2. [Session lifecycle (the loop)](#2-session-lifecycle-the-loop)
3. [How a single tool call executes (end-to-end)](#3-how-a-single-tool-call-executes-end-to-end)
4. [Orchestration — how the agents are coordinated](#4-orchestration--how-the-agents-are-coordinated)
5. [Provenance capture (the reasoning trace)](#5-provenance-capture-the-reasoning-trace)
6. [The policy / knowledge-harness layer](#6-the-policy--knowledge-harness-layer)
7. [Cost attribution](#7-cost-attribution)
8. [Where the implementation differs from the naive model](#8-where-the-implementation-differs-from-the-naive-model)
9. [Source map (file:line index)](#9-source-map-fileline-index)
10. [Open questions / not fully traced](#10-open-questions--not-fully-traced)

---

## 1. Runtime stack — four kinds of process

The system is not a single process. At run time there are four tiers, and a tool call crosses all of them.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ TIER 1  Python parent: AgenticCREAgent (agent.py)                             │
│  • builds ClaudeAgentOptions, drives the message stream, captures reasoning,  │
│    assembles DesignResult + MasterReport, writes the audit log                │
└───────────────┬───────────────────────────────────────────────────────────────┘
                │ spawns (claude_agent_sdk)
┌───────────────▼───────────────────────────────────────────────────────────────┐
│ TIER 2  Claude CLI subprocess = the LLM agent loop                            │
│  • orchestrator (system_prompt) + 3 role sub-agents (AgentDefinition)         │
│  • decides which tool to call; emits tool_use blocks                          │
└───────────────┬───────────────────────────────────────────────────────────────┘
                │ stdio (one pipe per server)
┌───────────────▼───────────────────────────────────────────────────────────────┐
│ TIER 3  Six MCP server subprocesses                                           │
│  python -m agenticcre.mcp.server_runner {prediction|optimization|analysis|    │
│   discovery|synthesis|mammalian}                                              │
│  • each @tool coroutine is a thin shim that routes to the execution layer     │
└───────────────┬───────────────────────────────────────────────────────────────┘
                │ execute_with_slurm (GPU)            │ execute_direct (CPU)
┌───────────────▼──────────────────────────┐  ┌───────▼───────────────────────────┐
│ TIER 4  SLURM GPU job                     │  │ in-process thread                  │
│  slurm_tool_runner.sh →                   │  │  registry.handle_tool_call(...)    │
│  registry.handle_tool_call(...)           │  │  (same registry, no Slurm)         │
└────────────────────────────────────────────┘  └─────────────────────────────────────┘
```

Two structural facts matter most:

- **MCP servers run as separate stdio subprocesses, not in-process.** `_build_options()` sets `mcp_servers=get_stdio_mcp_configs()`, launching each as `python -m agenticcre.mcp.server_runner <name>` with `PYTHONPATH` forced to the current worktree `src/` (`agent.py:408`, `server_runner.py:30-67`). The in-process `create_all_servers()` exists and is documented but is **not on the live path** — moved off because of an SDK in-process race (server_runner docstring cites GitHub #176/#266).
- **The real tool implementation entry point is the registry, not the MCP layer.** Both the MCP coroutine and the SLURM GPU job ultimately call `registry.handle_tool_call(tool_name, tool_input) → tool.function(**input)` (`registry.py:504-536`). On a GPU node the MCP server is bypassed — `slurm_tool_runner.sh` imports the registry directly (`slurm_tool_runner.sh:208-225`).

---

## 2. Session lifecycle (the loop)

Entry point: **`AgenticCREAgent`** (`agent.py:203`). Default model `claude-opus-4-7`; `max_turns=50`. An 8-char session id is generated via `uuid4`.

### 2.1 `_build_options()` — `agent.py:298-431`

1. **Start the hooks session** → resolves the on-disk `session_dir` (`logs/session_<ts>_<id>/`).
2. **Build `env`:** clear `CLAUDECODE` (so the SDK can spawn a nested CLI), export `SESSION_DIR`, optionally inject `ANTHROPIC_BASE_URL/AUTH_TOKEN/SMALL_FAST_MODEL` (cross-provider proxy routing for the no-harness baseline), and pass through ~22 `AGENTICCRE_*` vars so MCP subprocesses inherit genome paths, Slurm dirs, execution mode, census version.
3. **Branch on `use_harness`:** harness → orchestrator system prompt (`get_orchestrator_prompt_for_sdk`) + `get_all_agents()` (3 role agents) + `allowed_tools=HARNESS_TOOLS`; baseline → vanilla prompt, no agents, `BASELINE_TOOLS`.
4. **Interpolate `${SESSION_DIR}`** into the orchestrator prompt and every role-agent prompt — the `Read`/`Write` tools take literal path strings and do not shell-expand env vars (`agent.py:393-403`). (Skipping this wrote reports to cwd — the M6.3 bug.)
5. **Construct `ClaudeAgentOptions`**: `system_prompt`, `model`, `mcp_servers=get_stdio_mcp_configs()` (6 stdio servers), `agents`, `hooks`, `allowed_tools`, `max_turns`, `permission_mode='bypassPermissions'`, `env`, `cli_path`.

`HARNESS_TOOLS = [Task, AskUserQuestion, Read, mcp__prediction__*, mcp__optimization__*, mcp__analysis__*, mcp__discovery__*, mcp__synthesis__*, mcp__mammalian__*]` (`agent.py:134-156`). `BASELINE_TOOLS` drops `Task`, `AskUserQuestion`, and the synthesis server (harness scaffolding) for the vanilla-LLM benchmark arm.

### 2.2 Two driver modes

- **One-shot / batch — `run_once()` (`agent.py:501`):** `async for msg in query(prompt=goal, options=options)`. The static `run()` wrapper forces `enable_sdk_hooks=False` (`agent.py:586`) to avoid the SDK "Stream closed" hook-IPC errors; reasoning is reconstructed from the message stream instead (§5).
- **Interactive / bidirectional — `StreamingUI.run_agent` (`stream.py:111`):** `async with ClaudeSDKClient(options) as client`, with a turn-loop so `AskUserQuestion` answers can be injected back via `client.query(answer)`. The only mode where the human gates function (§6).

### 2.3 `_process_message()` — `agent.py:735`

- **`AssistantMessage`:** `parent_tool_use_id` set ⇒ a sub-agent message (route text/thinking into a per-parent reasoning buffer, role tagged); else orchestrator. `TextBlock`/`ThinkingBlock` accumulate into the buffer; a `ToolUseBlock` snapshots the buffer **once per message** (the "CARRY" semantics so parallel-batch followers aren't recorded with empty reasoning), appends a `tool_calls` record `{tool_name, tool_input, tool_use_id, reasoning, agent_role, agent_id}`, and starts an observation.
- **`UserMessage`:** where `ToolResultBlock`s actually arrive (`agent.py:885`) — paired to the originating call by `tool_use_id`, output stored, observation finalized.
- **`ResultMessage`:** terminal metadata (`total_cost_usd`, `num_turns`, `usage`). The run is "done" when the message stream exhausts.

`_parse_tool_output()` (`agent.py:938`) normalizes the three SDK result shapes: `dict` (as-is), `str` (JSON, most common in real `query()` — `json.loads`), or `list` of content blocks (`[{'type':'text','text':'...JSON...'}]`).

### 2.4 Result assembly — `get_design_result()` (`agent.py:1807`)

Maps known tool outputs into `DesignResult` fields (`decima_optimize`/`ledidi_optimize` set `designed_sequence`/`scores`; `decima_predict`/`jaspar_scan`/`polygraph_score`/`compute_qc_score` populate metadata), regex-greps a fallback `[ATCG]{100,}` sequence from the final text, rebuilds the reasoning trace, and calls `_assemble_master_report()` (§4).

---

## 3. How a single tool call executes (end-to-end)

### Example A — GPU-bound optimization (`mcp__optimization__optimize_sequence`)

1. The model (usually the ML-coordinator sub-agent) emits a `tool_use` for `mcp__optimization__optimize_sequence` with a JSON args object.
2. The SDK routes by **server name** (`optimization`) to that stdio subprocess, then by **bare tool name** to the decorated coroutine, calling `await fn(args)`.
3. The coroutine (a model-agnostic dispatcher that renames `objective→objective_mode` and selects decima vs grelu) calls `await execute_with_slurm('decima_optimize', args)` → `asyncio.to_thread(ExecutionRouter.execute, …)` (`slurm_wrapper.py:123`).
4. `ExecutionRouter.should_use_slurm_for_tool()` (`execution.py:248`): tool is in `SLURM_ELIGIBLE_TOOLS`, mode AUTO and host is a LOGIN node with Slurm → **submit a job**.
5. `SLURMToolExecutor` (`slurm_executor.py:243`): `mkdtemp` a job dir on shared-NFS `AGENTICCRE_SLURM_OUTPUT_DIR` (never renamed — absolute paths are baked into sbatch args), write `input.json`, build the sbatch command from `SLURM_TOOL_CONFIGS` (e.g. `decima_optimize` = 32G/1 GPU/6h, optional `--constraint`/`--exclude` from env to avoid pro6000 sm_120 nodes), submit `slurm_tool_runner.sh`, parse the job id.
6. Poll `sacct` every 30s until terminal state (`max_wait_time` 4h). On the GPU node, `slurm_tool_runner.sh` activates the gReLu conda env (deliberately **not** `module load data.science`, which would mask conda's libstdc++) and calls `registry.handle_tool_call(tool, input)` → writes `output.json`.
7. `_read_results()` loads `output.json`, adds `_slurm_job_id`/`_slurm_elapsed_seconds`; the dict bubbles back up.
8. The coroutine wraps it as `{'content':[{'type':'text','text': json.dumps(result, indent=2, default=str)}]}` and returns it as a `ToolResultBlock`.
9. `_process_message` pairs it by `tool_use_id`, stores the output, writes the observation line.

### Example B — lightweight discovery tool (`mcp__discovery__de_analysis`)

Identical through step 3, but the coroutine calls `execute_direct(impl_fn, **args)` (`slurm_wrapper.py:141`) — runs the Python function in a thread inside the stdio server process; no job dir, no Slurm. Same JSON-content-block envelope back.

### Routing rules and special cases

- **Compute-node self-guard:** if the agent itself runs inside a Slurm allocation (`SLURM_JOB_ID` set, no `AGENTICCRE_EXECUTION_MODE`), `get_router()` forces `mode='direct'` (`slurm_wrapper.py:60`) so GPU tools run in-process on the already-allocated GPU rather than submitting an inner job whose node-local `/tmp` the inner job couldn't read.
- **`decima_optimize_seeds`** is deliberately absent from `SLURM_ELIGIBLE_TOOLS`: it fires N parallel `asyncio.create_task(execute_with_slurm('decima_optimize', …))` (one Slurm job per seed), stores them in a module-global dict, and returns `{status:'submitted'}` immediately so the UI can launch live ISM viewers. `decima_optimize_seeds_wait(run_id)` `gather`s them later (`optimization_server.py:190-235, 385-409`).
- **`registry.handle_tool_call` never raises** — unknown/unavailable tool and any exception come back as a result dict with an `'error'` key. Callers must inspect `'error'`.
- **Serialization** uses `json.dumps(..., default=str)` everywhere, so numpy/dataclass values are stringified; the model receives a single pretty-printed JSON text block, not structured fields.

### `@tool` registration pattern

Each tool is an `async def fn(args: Dict) -> Dict` decorated with `claude_agent_sdk.tool(name, enrich_description(...), input_schema)` (`prediction_server.py:55-78`). `enrich_description` appends the risk tier (from `TOOL_RISK_CLASSIFICATION`), `when_to_use`, and `prerequisites` to the model-facing description — purely descriptive text, no gating (`schema_utils.py:36-71`). The per-server `tools=[...]` list is hand-written in each `create_<name>_server()` factory (`prediction_server.py:530-551`). The SDK exposes each as `mcp__<server>__<tool>`.

---

## 4. Orchestration — how the agents are coordinated

The model layer is **one orchestrator + three role sub-agents**, and the orchestrator is a *relay*, not a doer.

### 4.1 The orchestrator never calls domain tools

Its system prompt (`get_orchestrator_prompt_for_sdk`, `sdk_agents.py:1164` — the live assembler; the `prompts.py` `get_orchestrator_prompt()` builder is legacy/dead) mandates a fixed pipeline where it only delegates via the SDK **`Task` tool**:

```
Step 1  Clarify   → ONE AskUserQuestion (4 questions), echo answers          [gated]
Step 2  Task(subagent_type='biologist-agent')       → Read biologist_report.json
Step 3  Task(subagent_type='ai-ml-scientist-agent') → Read ml_prediction_report.json
Step 4  Task(subagent_type='comp-biologist-agent')  → Read interpretation_report.json
Step 5  Revise loop (≤2 rounds) if has_blocking_issues, then assemble
```

### 4.2 Sub-agent wiring and tool scoping

`get_all_agents(organism)` returns three `AgentDefinition`s — `biologist-agent`, `ai-ml-scientist-agent`, `comp-biologist-agent` — bound into `ClaudeAgentOptions(agents=…)` (`agent.py:384`, `sdk_agents.py:1384-1404`). Each carries `model='opus'` (overridable via `role_agent_model`) and a **hand-scoped `tools` list**, which is how role boundaries are enforced:

| Role (code-internal) | Public name | Scoped tools | Cannot touch |
|---|---|---|---|
| `biologist-agent` | Biologist | discovery server + read-only prediction dispatchers + `score_motif_windows` (signal counts only) + mammalian read-only | **optimization server (none)** |
| `ai-ml-scientist-agent` | **ML coordinator** | prediction + the **full** optimization server + mammalian predict/optimize | analysis/discovery (none) |
| `comp-biologist-agent` | Comp biologist | analysis server (motifs, TF-MoDISco, Polygraph, QC) + read-only prediction + mammalian read-only | **optimization (read-only by design)** |

All three carry `mcp__synthesis__record_step` but not `report_subagent`/`verification_subagent` (orchestrator-scoped). (`sdk_agents.py:261-309, 481-526, 789-821`.)

> A historical wiring bug: `agents=` previously fed `get_all_specialists()` (the deprecated shim returning the retired `design/analysis/validation` specialists), so the SDK only ever saw the legacy agents; the fix switched to `get_all_agents()` (`agent.py:409-418`).

### 4.3 Reports flow back via disk, not return values

Each sub-agent's mandated last action is `Write ${SESSION_DIR}/<role>_report.json`; the orchestrator `Read`s it (`sdk_agents.py:244-258`). The SDK strips sub-agent text/thinking from the parent stream in `query()` mode, so the orchestrator sees only the sub-agent's tool calls and its written file. This disk-first contract lets the pipeline be reconstructed even after the process ends.

```
biologist_report.json ──▶ ml_prediction_report.json ──▶ interpretation_report.json
   (10–20 candidates)        (forward pred + ISM)          (motif/QC + has_blocking_issues)
```

### 4.4 Revise loop and report assembly

- **Revise loop** (`prompts.py:440`): if `interpretation_report.has_blocking_issues` and < 2 rounds, re-delegate ML coordinator → comp-biologist (each snapshots its prior report to `round_N.json`), capped at 2. `has_blocking_issues` is a **deterministic gate** computed by the comp-biologist (a HIGH-severity blocking issue a redesign could fix), not re-judged by the orchestrator. The "uniform endogenous weakness" pattern records as `model_resolution_uniform` MEDIUM and does **not** fire the gate.
- **MasterReport is assembled in Python, not by the LLM.** `_assemble_master_report()` (`agent.py:1654`) reads the three role JSONs, reconstructs `revise_history` from `round_N.json`, runs `rank_pareto` over the candidate union, and writes `master_report.json` + `master_report.md` + `ranked_candidates.csv` + `final_sequences.fasta`. The orchestrator contributes only `summary_markdown` (its final text, including the Pareto top-3 narrative — its one sanctioned cross-population judgement). The prompt says "don't write the master report yourself" (`prompts.py:527`).

### 4.5 `record_step` — sub-agent reasoning capture

Because the SDK strips sub-agent reasoning from the parent stream, each role is required to call the **`record_step`** MCP tool (synthesis server) before each non-trivial tool call, appending untruncated `{role, reasoning, intended_tool, intended_args_summary}` to `{role}_reasoning.jsonl` (`synthesis_server.py:602-683`, protocol at `sdk_agents.py:81-139`). Tight-loop exemption: identical-args repeated calls need only one `record_step`; per-candidate iteration over different sequences is **not** a tight loop and needs one per candidate.

> `report_subagent`/`verification_subagent` (the synthesis-server "M3" tools) exist and are orchestrator-scoped, but the role-based workflow does **not** wire them in; the MasterReport is the Python path above.

---

## 5. Provenance capture (the reasoning trace)

Two independent capture paths; which is live depends on the driver mode.

- **SDK hooks** (`hooks.py:502`): register `PreToolUse/PostToolUse/PostToolUseFailure/SubagentStart/SubagentStop`. Every callback **returns `{}` — never mutates or blocks the call.** In one-shot `query()` mode the hook IPC channel typically dies with "Stream closed," so these usually do not fire. `ReasoningCaptureHooks.pre_tool_use` sets `tool_rationale` to a literal placeholder (`'Tool call via SDK (risk: <tier>)'`), never the model's reasoning.
- **Message-stream reconstruction** (the real path in batch mode): `_process_message` captures genuine model text/thinking into `tool_calls[*]['reasoning']`; `rebuild_from_tool_calls()` (`hooks.py:449`) builds one `ReasoningStep` per call whose rationale **is** the captured text (`build_trace_from_live_tool_calls`). Only if no call carried any reasoning does it fall back to a boilerplate string.

**Files produced per run** (under `session_dir`):

| File | Written by | Content |
|---|---|---|
| `tool_calls.jsonl` | FileLoggingHooks (streamed) | one event per `tool_start`/`tool_end`/`tool_failure` |
| `reasoning_trace.json` | `save_trace` | structured `ReasoningTrace` |
| `reasoning_trace.md` / `transcript.md` | `save_trace` | byte-identical human render |
| `methods_summary.md` | `save_trace` | steps grouped by category into prose |
| `observation_log.jsonl` | `write_observation` (live) | richest per-call record (incl. `agent_role`, `args_summary`, `result_summary`) |
| `{role}_observation_log.jsonl` | `_split_observation_log_by_role` | per-role log, with `record_step` reasoning spliced into the next real call |
| `{role}_reasoning.jsonl` | `record_step` MCP tool | untruncated sub-agent rationale |
| `master_report.json` / `.md` | `_assemble_master_report` | structured + summary |
| `metadata.json`, `cost_breakdown.json`, `final_text.md`, `result_summary.txt` | `end_session` | run metadata + outputs |

> `is_deviation`/`DeviationRecord` and most rich `ReasoningStep` fields (`alternatives_considered`, `confidence` ≠ default, `success_criteria`, `fallback_plan`) are **dead in the SDK path** — never set by a live run. The deviation-rendering code is reachable only by loading externally-authored traces.

---

## 6. The policy / knowledge-harness layer

Encoded in the assembled system prompt (`sdk_agents.py:1222`), composed of named blocks imported from `prompts.py`.

- **Risk tiers** (`TOOL_RISK_CLASSIFICATION`, `prompts.py:35`): HIGH = GPU optimization; MEDIUM = prediction/analysis; LOW = lookups. They drive *tiered reasoning depth* (HIGH-risk → state goal/alternatives/success-criteria/fallback before calling, `prompts.py:167`) and *UI color* in `stream.py` — **not** gating.
- **Deviation guardrails** (`prompts.py:542`): allowed-with-explanation / requires-confirmation / never-allowed (no fabricated sequences, no false "optimization performed," no hidden errors). Reinforced by Banned Patterns and `ERROR_RECOVERY_PHILOSOPHY`.
- **`log_gap` default** wired in four reinforcing places: `EXPERIMENT_OBJECTIVE_TABLE` (`prompts.py:267`), `AMBIGUITY_TRIGGERS` defaults, the `DESIGN_PLAN_CONFIRMATION` default table, and `_default_clarifications()` (`agent.py:1562`). Plus the **mandatory per-cell-type evaluation** principle (`REGULATORY_DESIGN_KNOWLEDGE`, `prompts.py:632`).
- **Two human-in-the-loop gates:**
  - *Clarification at start* (`clarify_at_start`, default True): one batched 4-question `AskUserQuestion` (organism / celltype+timepoint / downstream experiment / specificity tolerance), echoed into the first reasoning turn. Disabled → documented defaults (zebrafish / transgenic reporter / balanced / log_gap).
  - *Design-plan confirmation* (`confirm_design_plan`, default True): a filled plan table before any HIGH-risk optimization, via `AskUserQuestion` Proceed/Modify, capped at 2 rounds.
  - `AMBIGUITY_TRIGGERS` is **always on** (independent of both gates) and can fire one clarification for genuine ambiguity.
- **Interactive gate implementation** (`stream.py:111-285`): a bidirectional `ClaudeSDKClient` turn-loop detects an `AskUserQuestion` `ToolUseBlock`, stops the live display, prompts the user via Rich, and injects the answer back via `client.query(answer)` to continue the same turn cycle. A background `asyncio` task refreshes ISM viewers every 2s because the SDK yields no messages during long blocking Slurm calls.

---

## 7. Cost attribution

The SDK bills only an aggregate in one-shot `query()` mode, so per-role cost is **estimated**: `_tally` accumulates per-role output/result tokens (`tokens ≈ chars/4`) during `_process_message`; `_compute_cost_breakdown` weights output ×5 + result-input ×1 (Opus price ratio) to apportion the exact `total_cost_usd` into per-role `volume_share` (`agent.py:674-733`). Only `total_cost_usd` from the `ResultMessage` is exact.

---

## 8. Where the implementation differs from the naive model

These are the points where a naive reading — or the current Methods draft — gets it wrong. They are the highest-value items for adversarial review and for an accurate Methods section.

1. **There is no real permission gate.** `permission_mode='bypassPermissions'` and there is **no `can_use_tool` callback** anywhere (`agent.py:425`). Tool access is controlled solely by the `allowed_tools` allowlist + per-agent `tools` lists. **Risk tiers are observational** — logged, never enforced; high-risk tools are not blocked or escalated. The only human interrupt is the prompt-driven `AskUserQuestion`, and only in interactive (`ClaudeSDKClient`) mode; in `query()` mode it returns empty, so batch runs fall back to documented defaults.
2. **Hooks are a secondary path in batch mode.** The audit trail is reconstructed from the message stream, not from live hooks. The `[REASONING]/[TOOL SELECTION]/[EXPECTED]` block-parsing and `DeviationRecord` machinery described in older docs belong to the retired pre-SDK `AgenticCREClient` and are dead here.
3. **Inter-agent communication is file-based** (`<role>_report.json` on `${SESSION_DIR}`), not `Task` return values.
4. **MCP servers are stdio subprocesses**, and the real dispatch is `registry.handle_tool_call`, not the MCP shim — which is why a GPU job runs the identical tool path with no MCP layer.
5. **`report_subagent`/`verification_subagent` are not wired into the role workflow.** The MasterReport is assembled in Python by `_assemble_master_report`, not by the LLM.
6. **Naming:** `ai-ml-scientist` is a code-internal identifier the repo forbids in publications (`sdk_agents.py:1229`); the public name is **"ML coordinator."**
7. **The runtime system prompt is `get_orchestrator_prompt_for_sdk()` in `sdk_agents.py`**, not `get_orchestrator_prompt()` in `prompts.py` (the latter targets the retired specialists and is dead for the SDK path; `prompts.py` is consumed only as a library of named block constants).

---

## 9. Source map (file:line index)

| Mechanism | Primary citations |
|---|---|
| Entry, session state, defaults | `agent.py:203-284` |
| `_build_options` / `ClaudeAgentOptions` | `agent.py:298-431` |
| `HARNESS_TOOLS` / `BASELINE_TOOLS` | `agent.py:134-156` |
| Drivers (query vs ClaudeSDKClient) | `agent.py:437-495, 501-588` |
| `_process_message` | `agent.py:735-936` |
| `_parse_tool_output` | `agent.py:938-985` |
| Result + MasterReport assembly | `agent.py:1654-1775, 1807-1866` |
| Cost attribution | `agent.py:674-733` |
| Stdio MCP wiring | `mcp/server_runner.py:30-104` |
| `@tool` pattern + serialization | `mcp/prediction_server.py:55-93, 530-551`; `mcp/schema_utils.py:36-71` |
| Slurm wrapper (execute_with_slurm/direct) | `mcp/slurm_wrapper.py:60-154` |
| ExecutionRouter / SLURM_ELIGIBLE_TOOLS | `sdk/execution.py:52-62, 248-333` |
| SLURMToolExecutor (submit/poll/read) | `sdk/slurm_executor.py:178-559` |
| GPU-node runner | `scripts/slurm/slurm_tool_runner.sh:108-254` |
| `decima_optimize_seeds` (non-blocking) | `mcp/optimization_server.py:190-235, 344-409` |
| Role AgentDefinitions + tool scoping | `sdk_agents.py:261-309, 312-347, 481-526, 529-572, 789-821, 824-869` |
| `get_all_agents` / Task dispatch | `sdk_agents.py:1274-1318, 1384-1404`; `agent.py:378-418` |
| Orchestrator system prompt assembler | `sdk_agents.py:1164-1377` |
| `record_step` / synthesis tools | `mcp/synthesis_server.py:285-338, 495-580, 602-683` |
| Hooks (live + fallback) | `hooks.py:216-274, 389-447, 449-517, 520-808, 937-1000` |
| Schemas (ReasoningStep/Trace/DesignResult) | `sdk/result.py:108-526` |
| Risk classification + tiered reasoning | `sdk/prompts.py:35-80, 167-197` |
| Deviation guardrails / log_gap defaults | `sdk/prompts.py:267-276, 440-535, 542-591, 632-705` |
| Interactive gate (turn-loop) | `cli/stream.py:111-285, 418-450` |

---

## 10. Open questions / not fully traced

- Whether the SDK delivers `SubagentStart`/`SubagentStop` hooks in interactive `ClaudeSDKClient` mode (registered, but `query()` mode does not fire them reliably).
- Whether `max_turns=50` counts orchestrator turns only or includes sub-agent turns (depends on SDK Task accounting).
- `max_wait_time` is hardcoded 14400s (4h) in `SLURMToolExecutor`, but `decima_optimize`/`grelu_optimize` request 6h in `SLURM_TOOL_CONFIGS` — whether the wrapper overrides the poll ceiling for those tools was not confirmed.
- Full bodies of `_reconstruct_revise_history`, `_build_candidate_union`, and `rank_pareto` (call sites and outputs confirmed; implementations not read end-to-end).
- Whether `report_subagent`/`verification_subagent` are ever invoked at runtime in the role-based pipeline (orchestrator-scoped but not referenced by the 4-step workflow prompt).
