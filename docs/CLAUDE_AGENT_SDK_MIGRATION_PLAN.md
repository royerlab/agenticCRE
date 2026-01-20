# AgenticCRE: Hybrid Claude Agent SDK Migration Plan

---

## Implementation Log

### Step 1 & 2 Completed (2025-01-20)

**Branch created**: `claude-agent-sdk`

**Files created**:
| File | Description |
|------|-------------|
| `src/agenticcre/sdk/__init__.py` | Package init with exports |
| `src/agenticcre/sdk/agent_definitions.py` | DESIGN_AGENT, ANALYSIS_AGENT, VALIDATION_AGENT definitions |
| `src/agenticcre/sdk/prompts.py` | Orchestrator system prompt + organism-specific context |
| `src/agenticcre/sdk/tools/__init__.py` | Tools package placeholder |

**Key implementation decisions**:
1. Used `@dataclass` for `AgentDefinition` instead of SDK-native class for flexibility
2. Added `to_dict()` and `to_sdk_agent_definition()` conversion methods for future SDK compatibility
3. Included detailed instructions in each agent definition with clear workflows
4. Added organism-specific context (zebrafish, human, mouse) in prompts.py
5. Included helper functions: `get_all_agents()`, `get_orchestrator_prompt()`, `get_available_tools()`

**Differences from original plan**:
- Added more detailed agent instructions than originally planned
- Included example interactions in prompts.py
- Added organism context system for multi-species support
- Created tools/ subdirectory structure early (placeholder for Phase 1)

**Next steps**: Step 3 (Decima Tool Wrappers)

### Step 3 Completed (2025-01-20)

**Files created**:
| File | Description |
|------|-------------|
| `src/agenticcre/sdk/tools/decima_tools.py` | 4 tool functions + schemas + dispatcher |
| `src/agenticcre/sdk/tools/registry.py` | Central ToolRegistry class |
| `src/agenticcre/sdk/tools/__init__.py` | Updated with exports |

**Tool functions implemented**:
| Function | Description |
|----------|-------------|
| `decima_predict(sequence, cargo_seq)` | Predict activity across 304 cell types |
| `decima_filter_tasks(target_celltype, timepoint)` | Get target vs background task indices |
| `decima_optimize(start_sequence, target_celltype, ...)` | Run directed evolution optimization |
| `decima_list_celltypes(timepoint)` | List available cell types (bonus tool!) |

**Key implementation decisions**:
1. **Lazy loading**: Tools instance created only when first tool is called (avoids loading PyTorch at import)
2. **Environment variable config**: `DECIMA_CHECKPOINT_DIR` env var for checkpoint path
3. **Singleton pattern**: Single tools instance reused across calls via `get_tools_instance()`
4. **Error handling**: All functions return error dict on failure instead of raising
5. **Added bonus tool**: `decima_list_celltypes()` to help users discover available cell types
6. **ToolRegistry class**: Central registry that can combine tools from multiple modules

**Differences from plan**:
- Added `decima_list_celltypes` tool (not in original plan, but useful for discoverability)
- Added `reset_tools_instance()` for testing
- Added `ToolRegistry` class for more sophisticated tool management
- Added `get_tools_for_agent()` to get tools specific to an agent
- More detailed error handling with context in error responses

**Tool schemas format**:
Each tool has an Anthropic API-compatible schema with:
- `name`: Tool identifier
- `description`: What the tool does
- `input_schema`: JSON Schema for parameters

**Next steps**: Step 4 (Hooks) or can proceed to Step 5 (SDK Client)

### Step 4 Skipped (Hooks)

**Decision**: Skip hooks for now - they're "nice to have" for production but not essential for the core functionality. Can be added later when needed for:
- Input validation (DNA sequence format)
- Audit logging
- Error recovery/retry logic

### Step 5 Completed (2025-01-20)

**Files created**:
| File | Description |
|------|-------------|
| `src/agenticcre/sdk/result.py` | DesignResult, ToolCallRecord, AgentSession classes |
| `src/agenticcre/sdk/client.py` | AgenticCREClient - main entry point |
| `src/agenticcre/sdk/compat.py` | MetaAgentCompat - backward compatibility |
| `src/agenticcre/sdk/__init__.py` | Updated with all exports |

**AgenticCREClient features**:
- `design(goal)` - Main method: natural language → designed sequence
- `predict(sequence)` - Direct prediction (bypasses agent)
- `optimize(...)` - Direct optimization (bypasses agent)
- `list_celltypes(timepoint)` - Discover available cell types
- Conversation loop with tool calling
- Token usage tracking
- Verbose mode with progress output

**DesignResult properties**:
- `designed_sequence` - The optimized DNA sequence
- `specificity_score` - Target - background activity
- `scores` - Dict of all scores
- `reasoning_trace` - List of agent reasoning steps
- `tool_calls` - Record of all tool calls
- `to_fasta()` - Export as FASTA format
- `summary()` - Human-readable summary

**MetaAgentCompat features**:
- Same interface as original MetaAgent
- `use_sdk=True/False` to switch implementations
- `export_results()` for file output
- Automatic DesignGoal → string conversion

**Key implementation decisions**:
1. **Conversation loop**: Max 20 turns by default, processes tool calls in sequence
2. **Result extraction**: Automatically extracts key results from decima_optimize output
3. **Session tracking**: Optional AgentSession for debugging (return_session=True)
4. **Direct methods**: predict(), optimize() bypass agent for quick operations
5. **Token tracking**: Counts input/output tokens per session

**Differences from plan**:
- Added `AgentSession` class for full debugging/replay capability
- Added direct methods (predict, optimize, list_celltypes) for convenience
- Added token tracking in session
- More detailed result extraction from tool outputs

**Next steps**: Step 6 (Additional Tool Wrappers) or Step 7 (Testing)

---

## Git Branch Strategy

**Branch Name**: `claude-agent-sdk`

```bash
# Create and switch to feature branch
git checkout -b claude-agent-sdk

# All implementation work happens on this branch
# Merge to main only after full testing and validation
```

**Commit Strategy**:
- Commit after each phase completion
- Use conventional commit messages (e.g., `feat(sdk): add agent definitions`)
- Keep commits atomic and reviewable

---

## Overview

Migrate AgenticCRE to a **hybrid architecture** that combines Claude Agent SDK orchestration with your existing domain-specific tools.

**Approach**: Start with simple Python tool wrappers (not MCP). MCP servers can be added later for Claude Code/Desktop integration.

This enables:
- Parallel subagent execution
- Simple tool integration (Python functions + Anthropic API schemas)
- Pre/post execution hooks
- Backward compatibility with existing code
- Future MCP upgrade path when needed

---

## Architecture Diagram

```
User Request ("Design muscle enhancer at 16hpf")
     │
     ▼
┌─────────────────────────────────────────────────────────┐
│  Claude Agent SDK Orchestrator (AgenticCREClient)       │
│  - Uses query() or ClaudeSDKClient                      │
│  - System prompt includes planning logic                │
│  - Hooks for validation, logging, error recovery        │
└─────────────────────────────────────────────────────────┘
     │
     ├──── Python Tool Calls (Simple Wrappers) ───────────┐
     │     │                                              │
     │     ├── decima_tools.py (ZebrafishDecimaTools)     │
     │     │   └── predict, filter_tasks, optimize        │
     │     │                                              │
     │     ├── grelu_tools.py (GReLUTools) [later]        │
     │     │   └── predict, ism, optimize                 │
     │     │                                              │
     │     └── atlas_tools.py (AtlasLoader) [later]       │
     │         └── load, filter, compute_profiles         │
     │                                                    │
     └──── Subagent Handoffs (AgentDefinition) ──────────┤
           │                                              │
           ├── design-agent (sequence optimization)       │
           ├── analysis-agent (motif interpretation)      │
           └── validation-agent (result verification)     │
                                                          │
     ▼                                                    │
DesignResult (sequence, scores, reasoning_trace)  ◄───────┘
```

---

## New Directory Structure

```
src/agenticcre/
├── sdk/                    # NEW - Claude Agent SDK integration
│   ├── __init__.py
│   ├── agent_definitions.py  # Subagent definitions
│   ├── prompts.py            # System prompts
│   ├── hooks.py              # Validation, logging, error hooks
│   ├── client.py             # Main AgenticCREClient
│   ├── compat.py             # Backward compatibility wrapper
│   ├── result.py             # Result types and parsing
│   │
│   └── tools/              # NEW - Simple Python tool wrappers
│       ├── __init__.py
│       ├── decima_tools.py   # Wrap ZebrafishDecimaTools
│       ├── grelu_tools.py    # Wrap GReLUTools (later)
│       ├── atlas_tools.py    # Wrap AtlasLoader (later)
│       └── registry.py       # Tool schemas & dispatcher
│
├── mcp/                    # FUTURE - MCP servers (optional upgrade)
│   └── (add when needed for Claude Code/Desktop integration)
│
├── agents/                 # EXISTING (kept for compatibility)
├── tools/                  # EXISTING (wrapped by sdk/tools/)
├── planning/               # EXISTING (logic moves to SDK prompts)
└── design/                 # EXISTING (loss functions unchanged)
```

---

## Migration Order (Implementation Sequence)

### Step 1: Create Branch
```bash
git checkout -b claude-agent-sdk
```

### Step 2: Agent Definitions (Phase 2 - Do First)

**Files to create:**
- `src/agenticcre/sdk/__init__.py`
- `src/agenticcre/sdk/agent_definitions.py`
- `src/agenticcre/sdk/prompts.py`

**Why first?** This establishes the "shape" of the system - what subagents exist and what they can do.

**Commit:** `feat(sdk): add agent definitions and prompts`

---

### Step 3: Decima Tool Wrappers (Phase 1 - Decima Only)

**Files to create:**
- `src/agenticcre/sdk/tools/__init__.py`
- `src/agenticcre/sdk/tools/decima_tools.py`
- `src/agenticcre/sdk/tools/registry.py`

**Why Decima only?** Most critical tool - get one tool set working end-to-end before adding others.

**Commit:** `feat(sdk): add decima tool wrappers with predict and optimize`

---

### Step 4: Hooks (Phase 3)

**Files to create:**
- `src/agenticcre/sdk/hooks.py`
- `src/agenticcre/sdk/middleware.py`

**Commit:** `feat(sdk): add validation, logging, and error recovery hooks`

---

### Step 5: SDK Client (Phase 4)

**Files to create:**
- `src/agenticcre/sdk/client.py`
- `src/agenticcre/sdk/compat.py`
- `src/agenticcre/sdk/result.py`

**Files to modify:**
- `src/agenticcre/__init__.py` (add exports)
- `pyproject.toml` (add dependencies)

**Commit:** `feat(sdk): add AgenticCREClient and backward compatibility layer`

---

### Step 6: Additional Tool Wrappers (Phase 1b)

**Files to create:**
- `src/agenticcre/sdk/tools/grelu_tools.py`
- `src/agenticcre/sdk/tools/atlas_tools.py`

**Commit:** `feat(sdk): add grelu and atlas tool wrappers`

---

### Step 7: Testing (Phase 5)

**Files to create:**
- `tests/sdk/tools/test_decima_tools.py`
- `tests/sdk/tools/test_grelu_tools.py`
- `tests/sdk/test_client.py`
- `tests/sdk/test_compat.py`
- `tests/e2e/test_design_workflow.py`

**Commit:** `test(sdk): add unit and integration tests`

---

### Step 8 (FUTURE): MCP Upgrade

When you want tools usable in Claude Code/Desktop:
- Create `src/agenticcre/mcp/` directory
- Wrap existing `sdk/tools/` functions as MCP servers
- Add `config/mcp_servers.yaml`

**This step is optional and can be done later.**

---

## Detailed Implementation

### Phase 2: Agent Definitions

```python
# src/agenticcre/sdk/agent_definitions.py
from anthropic.agents import AgentDefinition

DESIGN_AGENT = AgentDefinition(
    name="design-agent",
    description="Sequence optimization specialist. Use for ISM, directed evolution, and regulatory element design.",
    instructions="""You are a regulatory sequence design specialist.

Your expertise: Sequence optimization, directed evolution, ISM
Your goal: Design regulatory sequences with precise spatiotemporal control

When designing:
1. Start by predicting baseline activity with decima_predict
2. Identify target vs background cell types
3. Run optimization with decima_optimize
4. Validate final sequence

Always explain your reasoning before tool calls.""",
    tools=["decima_predict", "decima_filter_tasks", "decima_optimize"],
    model="claude-sonnet-4-5-20250929"
)

ANALYSIS_AGENT = AgentDefinition(
    name="analysis-agent",
    description="Motif and regulatory analysis specialist. Use for interpreting designed sequences.",
    instructions="""You analyze designed sequences for biological insights.

Your expertise: Motif analysis, TF binding, regulatory grammar
Your goal: Explain why designed sequences work

When analyzing:
1. Run ISM to identify important positions
2. Search for known TF motifs
3. Compare to cell-type marker genes
4. Generate biological interpretation""",
    tools=["grelu_ism", "atlas_get_markers"],  # Added in Phase 1b
    model="claude-sonnet-4-5-20250929"
)

VALIDATION_AGENT = AgentDefinition(
    name="validation-agent",
    description="Result verification specialist. Use to validate design quality.",
    instructions="""You validate designed sequences for biological plausibility.

Your expertise: Quality control, experimental design validation
Your goal: Ensure designs are ready for wet-lab testing

When validating:
1. Re-predict with different models
2. Check for off-target activity
3. Verify sequence composition
4. Flag any concerns""",
    tools=["decima_predict", "atlas_compute_profiles"],  # atlas added in Phase 1b
    model="claude-sonnet-4-5-20250929"
)
```

---

### Phase 1: Simple Python Tool Wrappers

```python
# src/agenticcre/sdk/tools/decima_tools.py
"""
Simple Python tool wrappers for ZebrafishDecimaTools.

These are used directly with the Anthropic API tool calling feature.
No MCP required - just Python functions + schemas.
"""
import json
from typing import Any, Dict, Optional
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# Lazy-loaded singleton
_tools_instance: Optional[ZebrafishDecimaTools] = None

def get_tools_instance(**kwargs) -> ZebrafishDecimaTools:
    """Get or create ZebrafishDecimaTools instance."""
    global _tools_instance
    if _tools_instance is None:
        _tools_instance = ZebrafishDecimaTools(
            checkpoint_dir=kwargs.get("checkpoint_dir", "/path/to/checkpoint"),
            genome=kwargs.get("genome", "GRCz11"),
            tss_location=kwargs.get("tss_location", ("4", 29480218))
        )
    return _tools_instance


# Simple Python wrapper functions (no MCP decorators needed)

def decima_predict(sequence: str, cargo_seq: str = "") -> Dict[str, Any]:
    """
    Predict regulatory activity across 304 zebrafish cell types.

    Args:
        sequence: DNA sequence (e.g., 200bp enhancer)
        cargo_seq: Optional cargo sequence for validation

    Returns:
        Dict with predictions summary
    """
    tools = get_tools_instance()
    predictions = tools.predict_activity(sequence, cargo_seq)
    return {
        "predictions": predictions.tolist(),
        "shape": list(predictions.shape),
        "mean": float(predictions.mean()),
        "max": float(predictions.max()),
        "min": float(predictions.min())
    }


def decima_filter_tasks(target_celltype: str, timepoint: str = "16hpf") -> Dict[str, Any]:
    """
    Filter Decima tasks by cell type and timepoint.

    Args:
        target_celltype: Target cell type name (e.g., 'myotome')
        timepoint: Developmental timepoint (e.g., '16hpf')

    Returns:
        Dict with target and background task indices
    """
    tools = get_tools_instance()
    target_tasks, background_tasks = tools.filter_celltypes(target_celltype, timepoint)
    return {
        "target_count": len(target_tasks),
        "background_count": len(background_tasks),
        "target_indices": target_tasks.index.tolist(),
        "background_indices": background_tasks.index.tolist()
    }


def decima_optimize(
    start_sequence: str,
    target_celltype: str,
    timepoint: str = "16hpf",
    max_iterations: int = 50,
    cargo_seq: str = ""
) -> Dict[str, Any]:
    """
    Optimize DNA sequence for target cell type specificity.

    Args:
        start_sequence: Starting DNA sequence
        target_celltype: Target cell type (e.g., 'myotome')
        timepoint: Developmental timepoint
        max_iterations: Maximum optimization rounds
        cargo_seq: Optional cargo sequence

    Returns:
        Dict with optimized sequence, score, and history
    """
    tools = get_tools_instance()
    result = tools.optimize_sequence(
        start_sequence=start_sequence,
        target_celltype=target_celltype,
        timepoint=timepoint,
        max_iterations=max_iterations,
        cargo_seq=cargo_seq
    )
    return {
        "best_sequence": result["best_sequence"],
        "best_score": float(result["best_score"]),
        "num_iterations": result["num_iterations"],
        "target_mean": float(result["target_mean"]),
        "background_mean": float(result["background_mean"])
    }


# Tool schemas for Anthropic API (used in client.py)
DECIMA_TOOL_SCHEMAS = [
    {
        "name": "decima_predict",
        "description": "Predict regulatory activity across 304 zebrafish cell types",
        "input_schema": {
            "type": "object",
            "properties": {
                "sequence": {"type": "string", "description": "DNA sequence"},
                "cargo_seq": {"type": "string", "description": "Optional cargo sequence"}
            },
            "required": ["sequence"]
        }
    },
    {
        "name": "decima_filter_tasks",
        "description": "Filter Decima tasks by cell type and timepoint",
        "input_schema": {
            "type": "object",
            "properties": {
                "target_celltype": {"type": "string", "description": "Target cell type"},
                "timepoint": {"type": "string", "description": "Timepoint (e.g., '16hpf')"}
            },
            "required": ["target_celltype"]
        }
    },
    {
        "name": "decima_optimize",
        "description": "Optimize DNA sequence for target cell type specificity",
        "input_schema": {
            "type": "object",
            "properties": {
                "start_sequence": {"type": "string", "description": "Starting sequence"},
                "target_celltype": {"type": "string", "description": "Target cell type"},
                "timepoint": {"type": "string", "description": "Timepoint"},
                "max_iterations": {"type": "integer", "description": "Max iterations"},
                "cargo_seq": {"type": "string", "description": "Cargo sequence"}
            },
            "required": ["start_sequence", "target_celltype"]
        }
    }
]

# Tool dispatcher - maps tool names to functions
TOOL_FUNCTIONS = {
    "decima_predict": decima_predict,
    "decima_filter_tasks": decima_filter_tasks,
    "decima_optimize": decima_optimize
}

def handle_tool_call(tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """Dispatch tool call to appropriate function."""
    if tool_name not in TOOL_FUNCTIONS:
        raise ValueError(f"Unknown tool: {tool_name}")
    return TOOL_FUNCTIONS[tool_name](**tool_input)
```

---

### Phase 3: Hooks

```python
# src/agenticcre/sdk/hooks.py
import logging
from datetime import datetime
from typing import Any, Dict, Optional

logger = logging.getLogger("agenticcre.sdk")


class ValidationHook:
    """Pre-tool hook for input validation."""

    VALID_DNA_CHARS = set("ATCGatcgNn")

    def __call__(self, tool_name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
        # Validate DNA sequences
        for key in ["sequence", "start_sequence", "element_sequence"]:
            if key in tool_input:
                seq = tool_input[key]
                if not set(seq).issubset(self.VALID_DNA_CHARS):
                    invalid = set(seq) - self.VALID_DNA_CHARS
                    raise ValueError(
                        f"Invalid DNA sequence in '{key}': contains characters {invalid}"
                    )

        # Validate parameter bounds
        if "max_iterations" in tool_input:
            max_iter = tool_input["max_iterations"]
            if not (1 <= max_iter <= 500):
                raise ValueError(f"max_iterations must be 1-500, got {max_iter}")

        if "timepoint" in tool_input:
            valid_timepoints = ["10hpf", "14hpf", "16hpf", "18hpf", "24hpf"]
            if tool_input["timepoint"] not in valid_timepoints:
                raise ValueError(
                    f"timepoint must be one of {valid_timepoints}, got {tool_input['timepoint']}"
                )

        return tool_input


class LoggingHook:
    """Audit trail for all tool calls."""

    def __call__(
        self,
        tool_name: str,
        tool_input: Dict[str, Any],
        tool_output: Optional[Any] = None
    ) -> Optional[Any]:
        timestamp = datetime.now().isoformat()

        if tool_output is None:
            # Pre-tool logging
            logger.info(f"[{timestamp}] CALL {tool_name}")
            logger.debug(f"  Input: {tool_input}")
        else:
            # Post-tool logging
            logger.info(f"[{timestamp}] DONE {tool_name}")
            if isinstance(tool_output, dict) and "error" in tool_output:
                logger.error(f"  Error: {tool_output['error']}")

        return tool_output


class ErrorRecoveryHook:
    """Post-tool hook for error handling and recovery."""

    def __init__(self, max_retries: int = 2):
        self.max_retries = max_retries
        self.retry_counts: Dict[str, int] = {}

    def __call__(
        self,
        tool_name: str,
        tool_input: Dict[str, Any],
        tool_output: Any
    ) -> Any:
        if isinstance(tool_output, dict) and "error" in tool_output:
            error_msg = tool_output["error"]
            logger.error(f"Tool {tool_name} failed: {error_msg}")

            # Track retries
            key = f"{tool_name}:{hash(str(tool_input))}"
            self.retry_counts[key] = self.retry_counts.get(key, 0) + 1

            if self.retry_counts[key] <= self.max_retries:
                logger.info(f"Retry {self.retry_counts[key]}/{self.max_retries} for {tool_name}")
                # Return special marker for retry
                tool_output["should_retry"] = True
            else:
                logger.error(f"Max retries exceeded for {tool_name}")
                tool_output["should_retry"] = False

        return tool_output
```

---

### Phase 4: SDK Client

```python
# src/agenticcre/sdk/client.py
from typing import Any, Dict, List, Optional
from anthropic import Anthropic
from anthropic.agents import query

from agenticcre.sdk.agent_definitions import DESIGN_AGENT, ANALYSIS_AGENT, VALIDATION_AGENT
from agenticcre.sdk.hooks import ValidationHook, LoggingHook, ErrorRecoveryHook
from agenticcre.sdk.result import DesignResult
from agenticcre.mcp.decima_server import decima_server


class AgenticCREClient:
    """
    Main SDK client for regulatory element design.

    This is the new entry point that uses Claude Agent SDK for orchestration.

    Usage:
        client = AgenticCREClient(organism="zebrafish")
        result = client.design("Design muscle enhancer at 16hpf")
        print(result.designed_sequence)
    """

    def __init__(
        self,
        organism: str = "zebrafish",
        model: str = "claude-sonnet-4-5-20250929",
        enable_hooks: bool = True,
        verbose: bool = True
    ):
        self.organism = organism
        self.model = model
        self.verbose = verbose
        self.client = Anthropic()

        # Load MCP servers (Decima only initially)
        self.mcp_servers = {
            "decima": decima_server
        }

        # Initialize hooks
        self.hooks = []
        if enable_hooks:
            self.hooks = [
                ValidationHook(),
                LoggingHook(),
                ErrorRecoveryHook()
            ]

        # Register subagents
        self.subagents = [DESIGN_AGENT, ANALYSIS_AGENT, VALIDATION_AGENT]

    def _build_orchestrator_prompt(self) -> str:
        """Build system prompt for the orchestrator agent."""
        return f"""You are the AgenticCRE orchestrator for {self.organism} regulatory element design.

Your role is to coordinate specialized subagents to design regulatory sequences:

1. **design-agent**: Use for sequence optimization and directed evolution
2. **analysis-agent**: Use for motif interpretation and biological insights
3. **validation-agent**: Use for quality control and validation

Workflow:
1. Parse the user's goal to understand target cell type, timepoint, specificity requirements
2. Delegate to design-agent for the main optimization
3. Delegate to analysis-agent to interpret the result
4. Delegate to validation-agent to verify quality
5. Synthesize findings into a clear response

Always explain your reasoning and provide the final designed sequence clearly."""

    def design(
        self,
        goal: str,
        max_turns: int = 20,
        parallel_subagents: bool = True
    ) -> DesignResult:
        """
        Design regulatory element from natural language goal.

        Args:
            goal: Natural language design goal
            max_turns: Maximum conversation turns
            parallel_subagents: Enable parallel subagent execution

        Returns:
            DesignResult with sequence, scores, and reasoning trace
        """
        if self.verbose:
            print("=" * 70)
            print("AGENTICCRE SDK CLIENT")
            print("=" * 70)
            print(f"Goal: {goal}")
            print(f"Organism: {self.organism}")
            print()

        result = query(
            client=self.client,
            model=self.model,
            system=self._build_orchestrator_prompt(),
            messages=[{"role": "user", "content": goal}],
            tools=self._get_mcp_tools(),
            subagents=self.subagents if parallel_subagents else None,
            hooks=self.hooks,
            max_turns=max_turns
        )

        return self._parse_result(result)

    def _get_mcp_tools(self) -> List[str]:
        """Get list of available MCP tools."""
        tools = []
        for server_name, server in self.mcp_servers.items():
            # Each server exposes tools as mcp__{server}__{tool}
            for tool_def in server.tools:
                tools.append(f"mcp__{server_name}__{tool_def.name}")
        return tools

    def _parse_result(self, raw_result: Any) -> DesignResult:
        """Parse SDK result into DesignResult."""
        # Extract information from the SDK result
        # This will depend on the actual SDK result format
        return DesignResult(
            designed_sequence=raw_result.get("sequence"),
            scores=raw_result.get("scores", {}),
            reasoning_trace=raw_result.get("messages", []),
            success=True
        )
```

---

### Backward Compatibility Layer

```python
# src/agenticcre/sdk/compat.py
from typing import Any, Optional
from agenticcre.sdk.client import AgenticCREClient


class MetaAgentCompat:
    """
    Drop-in replacement for existing MetaAgent usage.

    This allows gradual migration - existing code continues to work:

        # Old code (still works):
        from agenticcre.agents.meta_agent import MetaAgent
        meta = MetaAgent(organism="zebrafish")
        result = meta.design("Design muscle enhancer")

        # New code (same interface):
        from agenticcre.sdk.compat import MetaAgentCompat
        meta = MetaAgentCompat(organism="zebrafish")
        result = meta.design("Design muscle enhancer")

        # Or explicitly choose:
        meta = MetaAgentCompat(organism="zebrafish", use_sdk=True)   # SDK
        meta = MetaAgentCompat(organism="zebrafish", use_sdk=False)  # Legacy
    """

    def __init__(
        self,
        organism: str = "zebrafish",
        model: str = "claude-sonnet-4-5-20250929",
        use_sdk: bool = True,
        verbose: bool = True,
        **kwargs
    ):
        self.use_sdk = use_sdk
        self.verbose = verbose

        if use_sdk:
            self._client = AgenticCREClient(
                organism=organism,
                model=model,
                verbose=verbose,
                **kwargs
            )
        else:
            # Fall back to original MetaAgent
            from agenticcre.agents.meta_agent import MetaAgent
            self._client = MetaAgent(
                organism=organism,
                model=model,
                verbose=verbose,
                **kwargs
            )

    def design(self, goal_or_text: Any, **kwargs):
        """Design regulatory element (compatible interface)."""
        return self._client.design(goal_or_text, **kwargs)

    def export_results(self, result, output_dir, **kwargs):
        """Export results (compatible interface)."""
        if self.use_sdk:
            # SDK export implementation
            raise NotImplementedError("SDK export not yet implemented")
        else:
            return self._client.export_results(result, output_dir, **kwargs)
```

---

## Critical Files Reference

**Files that will be wrapped (do not modify, only wrap):**
| Source File | Wraps As |
|-------------|----------|
| `src/agenticcre/tools/zebrafish_decima_tools.py` | `mcp/decima_server.py` |
| `src/agenticcre/tools/grelu_tools.py` | `mcp/grelu_server.py` |
| `src/agenticcre/data/atlas_loader.py` | `mcp/atlas_server.py` |

**Files to reference for patterns:**
| File | What to Extract |
|------|-----------------|
| `src/agenticcre/agents/meta_agent.py:170-391` | Orchestration logic for SDK system prompt |
| `src/agenticcre/planning/task_planner.py` | Planning prompts for agent instructions |

---

## Dependencies to Add

```toml
# pyproject.toml additions
[project.dependencies]
anthropic = ">=0.40.0"
# anthropic-agents-sdk = ">=0.1.0"  # When available
```

---

## Success Criteria

1. **Functional Parity**: `AgenticCREClient.design()` produces equivalent results to `MetaAgent.design()`
2. **MCP Reusability**: MCP tools callable independently (reusable outside AgenticCRE)
3. **Hook Coverage**: Hooks intercept all tool calls for validation/logging
4. **Backward Compatibility**: Existing scripts work unchanged with `MetaAgentCompat(use_sdk=False)`
5. **Parallel Execution**: Subagents run in parallel when independent

---

## Testing Checklist

- [ ] Decima MCP server starts and responds to tool calls
- [ ] Agent definitions load without errors
- [ ] Hooks intercept and validate tool inputs
- [ ] AgenticCREClient.design() completes a simple task
- [ ] MetaAgentCompat(use_sdk=False) matches original MetaAgent behavior
- [ ] E2E test: "Design myotome enhancer at 16hpf" produces valid sequence
