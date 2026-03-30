# Agent SDK Architecture

> Current system architecture after the Claude Agent SDK migration (Mar 2026).
> Replaces the custom 1300-line agent loop with `claude-agent-sdk>=0.1.45`.

---

## Overview

```
AgenticCREAgent
  ├── ClaudeSDKClient (manages conversation)
  ├── 4 MCP Servers (stdio transport, 41 tools total)
  │   ├── prediction_server (5 tools)
  │   ├── optimization_server (12 tools, SLURM-routed)
  │   ├── analysis_server (12 tools)
  │   └── discovery_server (12 tools)
  ├── 3 AgentDefinitions (subagents)
  │   ├── design-specialist (15 tools)
  │   ├── analysis-specialist (12 tools)
  │   └── validation-specialist (subset)
  └── 2 Hook Classes (audit trail)
      ├── ReasoningCaptureHooks (in-memory trace)
      └── FileLoggingHooks (disk: session logs + tool_calls.jsonl)
```

---

## Core Classes

### AgenticCREAgent (`agent.py`)

Primary entry point. Wraps `ClaudeSDKClient` with CRE-specific result extraction and reasoning capture.

**Usage:**
```python
# Batch mode
result = await AgenticCREAgent.run("Design a muscle-specific enhancer at 16hpf")

# Interactive mode
async with AgenticCREAgent(organism="zebrafish") as agent:
    await agent.start("Design a muscle-specific enhancer at 16hpf")
    async for msg in agent.stream():
        print(msg)
```

**Key methods:**
| Method | Purpose |
|--------|---------|
| `run()` (classmethod) | One-shot batch execution |
| `start(goal)` / `stream()` | Interactive streaming |
| `get_design_result()` | Extract `DesignResult` from conversation |
| `get_reasoning_trace()` | Return captured `ReasoningTrace` |
| `_process_message(msg)` | Handle SDK messages; detects `ToolResultBlock` in `UserMessage.content` |
| `_parse_tool_output()` | Normalize tool results (dict / JSON string / content-block list) |

**Critical detail:** The SDK delivers tool results in three formats depending on version and run mode. `_parse_tool_output()` normalizes all three. Never use `isinstance(tool_output, dict)` alone.

### Specialist AgentDefinitions (`sdk_agents.py`)

Three `AgentDefinition` subagents the orchestrator can delegate to:

| Specialist | Tools | Scope |
|-----------|-------|-------|
| **Design** | 15 (prediction + optimization) | Sequence optimization, prediction, candidate comparison |
| **Analysis** | 12 (analysis server) | Motif scanning, TFModISCo, naturalness scoring |
| **Validation** | Subset of prediction | QC predictions on designed sequences |

Helper functions: `get_design_specialist(organism)`, `get_analysis_specialist(organism)`, `get_validation_specialist(organism)`, `get_orchestrator_prompt_for_sdk(organism)`.

### Hooks (`hooks.py`)

| Class | Purpose |
|-------|---------|
| `ReasoningCaptureHooks` | Builds `ReasoningTrace` from `pre_tool_use` / `post_tool_use` callbacks |
| `FileLoggingHooks` | Wraps above + writes `tool_calls.jsonl` and session logs to disk |

**IPC workaround:** In `query()` one-shot mode, the IPC socket closes before hook callbacks fire. `rebuild_from_tool_calls()` reconstructs the trace from the persisted `tool_calls.jsonl` file after the agent completes. See `hook-ipc-modes.md` for details.

**Helper:** `_strip_mcp_prefix("mcp__prediction__decima_predict")` → `"decima_predict"` for tool risk lookup.

---

## MCP Server Topology

Four in-process servers, each wrapping a group of tool functions:

| Server | Tools | Count |
|--------|-------|-------|
| **Prediction** | decima_predict, decima_filter_tasks, decima_list_celltypes, coda_predict, coda_list_celltypes | 5 |
| **Optimization** | decima_optimize, decima_optimize_seeds, decima_optimize_seeds_wait, similarity_optimize, get_similarity_weights, multi_init_optimize, compare_candidates, rank_candidates, coda_optimize, ledidi_edit, ledidi_optimize, ledidi_compare_to_ism | 12 |
| **Analysis** | jaspar_scan, get_jaspar_motif_info, summarize_motif_hits, tfmodisco_discover, interpret_tfmodisco_results, validate_motifs, get_known_markers, compare_to_literature, polygraph_score, compare_naturalness, motif_scan, motif_interpret | 12 |
| **Discovery** | atlas_search, atlas_info, atlas_check_local, atlas_download, list_available_species, atac_check_availability, atac_peaks_near_tss, refine_promoter_boundaries, de_analysis, list_available_celltypes, extract_promoters, get_tss_coordinates | 12 |
| **Total** | | **41** |

**Architecture notes:**
- Each server module exports `create_<server>_server()` for the stdio runner
- `server_runner.py` spawns each server as a subprocess (stdio transport)
- All servers use lazy imports (`_get_<module>()`) to defer heavy loading until first tool call
- `slurm_wrapper.py` intercepts optimization tools and routes to SLURM GPU nodes
- MCP tool names follow `mcp__<server>__<tool>` convention

---

## Data Model

### ReasoningTrace / ReasoningStep (`sdk/result.py`)

```python
@dataclass
class ReasoningStep:
    tool_name: str
    tool_input: dict
    tool_output: Any
    category: TaskCategory      # DESIGN, VALIDATION, ANALYSIS, DISCOVERY, EXPLORATION
    risk_tier: str              # HIGH, MEDIUM, LOW
    duration_seconds: float
    reasoning: Optional[str]    # Extracted from assistant text before tool call

@dataclass
class ReasoningTrace:
    session_id: str
    goal: str
    steps: List[ReasoningStep]
    delegations: List[dict]     # Subagent delegation records
```

### DesignResult (`sdk/result.py`)

Accumulates optimization results during a conversation: sequences, scores, metadata. Populated by `AgenticCREAgent._process_message()` as tool results arrive.

---

## Execution Routing

See `execution-model.md` for the full diagram. Key points:

- `ExecutionRouter` in `sdk/execution.py` decides local vs. SLURM execution
- `AGENTICCRE_EXECUTION_MODE` env var: `slurm` (default), `direct`, `auto`
- Optimization tools are SLURM-eligible; prediction/analysis run locally
- `decima_optimize_seeds` manages its own SLURM submission (not in `SLURM_ELIGIBLE_TOOLS`)

---

## Key Files

| File | Purpose |
|------|---------|
| `src/agenticcre/agent.py` | `AgenticCREAgent` — primary entry point |
| `src/agenticcre/sdk_agents.py` | 3 specialist `AgentDefinition`s + orchestrator prompt |
| `src/agenticcre/hooks.py` | `ReasoningCaptureHooks` + `FileLoggingHooks` |
| `src/agenticcre/mcp/server_runner.py` | Stdio transport + server launcher |
| `src/agenticcre/mcp/prediction_server.py` | 5 prediction/lookup tools |
| `src/agenticcre/mcp/optimization_server.py` | 12 optimization tools |
| `src/agenticcre/mcp/analysis_server.py` | 12 motif/naturalness tools |
| `src/agenticcre/mcp/discovery_server.py` | 12 data/atlas/promoter tools |
| `src/agenticcre/sdk/result.py` | `DesignResult`, `ReasoningTrace`, `ReasoningStep` |
| `src/agenticcre/sdk/prompts.py` | Tool risk classification, organism context |
