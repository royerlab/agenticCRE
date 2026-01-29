# AgenticCRE Development Context

This file provides context for AI assistants working on this codebase.

## Project Overview

AgenticCRE is an agentic toolkit for cis-regulatory element (CRE) design using Claude AI. It provides:
- **SDK** (`src/agenticcre/sdk/`): Python client for programmatic access
- **Skills** (`src/agenticcre/skills/`): Claude Code slash commands for interactive use
- **Tools**: Decima predictions, motif analysis, sequence optimization

## Key Architecture

```
src/agenticcre/
├── sdk/
│   ├── client.py          # AgenticCREClient - main entry point
│   ├── result.py          # DesignResult, ReasoningStep, ReasoningTrace
│   ├── prompts.py         # System prompts, decision trees, guardrails
│   ├── agent_definitions.py  # Agent configs, coordination patterns
│   └── tools/             # Tool implementations
└── skills/                # Claude Code skills (slash commands)
```

## Environment Setup

```bash
module load anaconda
module load data.science
conda activate gReLu
```

## Running Tests

```bash
python -m pytest tests/ -v
# Or directly:
python tests/test_reasoning.py
```

---

## Current Focus (Jan 2025)

### Recently Completed: Orchestration Improvements

Implemented guided autonomy, better tool selection, and transparent reasoning for reproducibility and paper-ready audit trails.

**Documentation**: `docs/design/ORCHESTRATION_IMPLEMENTATION.md`

**Key additions**:
- `ReasoningStep` / `ReasoningTrace` dataclasses in `result.py`
- `ToolCallHooks`, `ReasoningParser`, `ReasoningLogger` in `client.py`
- Tool selection decision tree and deviation guardrails in `prompts.py`
- Coordination patterns (`should_delegate`, `select_agent_for_task`) in `agent_definitions.py`
- Comprehensive test suite in `tests/test_reasoning.py`

### Priority Tasks (P0)

1. **Integration tests for ReasoningParser** - Test with actual Claude responses, not just synthetic examples
2. **Wire hooks into design() loop** - Currently infrastructure exists but needs integration in the main agent loop
3. **End-to-end test** - Run full design workflow and verify reasoning trace captures all steps

### Next Up (P1)

1. **Interactive deviation approval** - Pause for user confirmation on high-risk deviations
2. **Reasoning quality scoring** - Automatically score completeness of reasoning blocks
3. **Dashboard/visualization** - Web UI for exploring reasoning traces

### Key Files to Know

| File | Purpose |
|------|---------|
| `src/agenticcre/sdk/result.py` | ReasoningStep, ReasoningTrace, TaskCategory, Confidence enums |
| `src/agenticcre/sdk/client.py` | ToolCallHooks, ReasoningParser, ReasoningLogger |
| `src/agenticcre/sdk/prompts.py` | TOOL_SELECTION_DECISION_TREE, REASONING_REQUIREMENTS |
| `src/agenticcre/sdk/agent_definitions.py` | should_delegate(), select_agent_for_task(), create_handoff() |
| `tests/test_reasoning.py` | Comprehensive test suite for reasoning infrastructure |

### Development Notes

- Pattern matching in `select_agent_for_task()` is order-sensitive - check validation patterns before design patterns
- ReasoningParser uses regex to extract `[REASONING]`, `[TOOL SELECTION]`, `[EXPECTED]`, `[DEVIATION]` blocks
- File-based logging creates session directories under `logs/session_YYYYMMDD_HHMMSS_{id}/`
