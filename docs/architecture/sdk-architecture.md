# Agent SDK Architecture

> Current system architecture after the Claude Agent SDK migration (Mar 2026).
> Replaces the custom 1300-line agent loop with `claude-agent-sdk>=0.1.45`.

---

## Overview

```
AgenticCREAgent
  ├── ClaudeSDKClient (manages conversation)
  ├── 6 MCP Servers (stdio transport, 68 tools total)
  │   ├── prediction_server (9 tools)
  │   ├── optimization_server (13 tools, SLURM-routed)
  │   ├── analysis_server (17 tools)
  │   ├── discovery_server (20 tools)
  │   ├── synthesis_server (5 tools: 3 own tools plus the 2 session-report tools it imports)
  │   └── mammalian_server (4 tools)
  ├── 3 role AgentDefinitions (subagents)
  │   ├── biologist-agent        → discovery + (read-only) prediction
  │   ├── ai-ml-scientist-agent  → prediction + optimization
  │   └── comp-biologist-agent   → analysis + (read-only) prediction
  │       (orchestrator assembles their reports into a MasterReport)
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

### Role AgentDefinitions (`sdk_agents.py`)

Three role-based `AgentDefinition` subagents the orchestrator can delegate to via the Task tool. Each produces a structured per-role report; the orchestrator assembles all three into a single `MasterReport` persisted to the session dir.

| Role agent | Tools | Scope | Report |
|-----------|-------|-------|--------|
| **biologist-agent** | discovery + (read-only) prediction | Atlas/Census discovery, DE genes, peaks, candidate biology | `BiologistReport` |
| **ai-ml-scientist-agent** | prediction + optimization | Forward-pass prediction, sequence optimization, candidate comparison | `MLPredictionReport` |
| **comp-biologist-agent** | analysis + (read-only) prediction | Motif scanning, TFModISCo, naturalness/QC scoring, interpretation | `InterpretationReport` |

The three reports (`biologist_report.json` / `ml_prediction_report.json` / `interpretation_report.json`) are combined into the final `MasterReport`. The default orchestrator model is `claude-opus-4-7`.

### Hooks (`hooks.py`)

| Class | Purpose |
|-------|---------|
| `ReasoningCaptureHooks` | Builds `ReasoningTrace` from `pre_tool_use` / `post_tool_use` callbacks |
| `FileLoggingHooks` | Wraps above + writes `tool_calls.jsonl` and session logs to disk |

**IPC workaround:** In `query()` one-shot mode, the IPC socket closes before hook callbacks fire. `rebuild_from_tool_calls()` reconstructs the trace from the persisted `tool_calls.jsonl` file after the agent completes. See `hook-ipc-modes.md` for details.

**Helper:** `_strip_mcp_prefix("mcp__prediction__decima_predict")` → `"decima_predict"` for tool risk lookup.

---

## MCP Server Topology

Six in-process servers, each wrapping a group of tool functions:

| Server | Representative tools | Count |
|--------|---------------------|-------|
| **Prediction** | decima_predict, grelu_predict, predict_activity, list_celltypes (3 Decima + 2 gReLU + 3 dispatchers) | 8 |
| **Optimization** | optimize_sequence (dispatcher), decima_optimize, decima_optimize_seeds[_wait], grelu_optimize, ledidi_optimize, multi_init_optimize, compare_candidates, rank_candidates | 13 |
| **Analysis** | fimo_scan, jaspar_scan, tfmodisco_discover, interpret_tfmodisco_results, polygraph_score, compare_naturalness, compute_qc_score, score_motif_windows | 16 |
| **Discovery** | census_browse, census_validate_expression, census_de_genes, atlas_search, atac_peaks_near_tss, peaks_from_de_genes, extract_promoters, get_tss_coordinates | 14 |
| **Synthesis** | report_subagent, verification_subagent, record_step | 3 |
| **Mammalian** | mammalian_predict, mammalian_optimize, mammalian_list_celltypes, mammalian_known_cres | 4 |
| **Total** | | **58** |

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
| `src/agenticcre/sdk_agents.py` | 3 role `AgentDefinition`s (biologist / ai-ml-scientist / comp-biologist) + orchestrator prompt |
| `src/agenticcre/hooks.py` | `ReasoningCaptureHooks` + `FileLoggingHooks` |
| `src/agenticcre/mcp/server_runner.py` | Stdio transport + server launcher |
| `src/agenticcre/mcp/prediction_server.py` | 9 prediction/lookup tools |
| `src/agenticcre/mcp/optimization_server.py` | 13 optimization tools |
| `src/agenticcre/mcp/analysis_server.py` | 17 motif/naturalness/QC tools |
| `src/agenticcre/mcp/discovery_server.py` | 20 data/atlas/Census/promoter tools |
| `src/agenticcre/mcp/synthesis_server.py` | 5 tools: 3 own sub-agent report/verification/record_step tools plus the 2 session-report tools it imports |
| `src/agenticcre/mcp/mammalian_server.py` | 4 human/mouse (Borzoi + HF Decima) tools |
| `src/agenticcre/sdk/result.py` | `DesignResult`, `MasterReport`, `ReasoningTrace`, `ReasoningStep` |
| `src/agenticcre/sdk/prompts.py` | Tool risk classification, organism context |

Recount with `grep -rh '@tool(' src/agenticcre/mcp/*.py | wc -l`; `session_reports.py` is not a `*_server.py` file.
