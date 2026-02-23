# Migration to Claude Agent SDK: Analysis & Plan

## Executive Summary

Migrating AgenticCRE to the Claude Agent SDK would require **moderate effort** with significant benefits for multi-agent orchestration, but introduces complexity around HPC/SLURM integration and reasoning capture.

**Estimated effort**: 2-3 weeks for a full migration
**Recommendation**: Consider a **hybrid approach** - use Agent SDK for orchestration while preserving current SLURM routing and reasoning capture

---

## Current Architecture Inventory

### Components to Migrate

| Component | Files | Lines | Complexity |
|-----------|-------|-------|------------|
| **Tools** | 15 tool modules | ~3000 | Medium - straightforward conversion |
| **Client/Loop** | `client.py` | ~1100 | High - core logic replacement |
| **Reasoning Capture** | `client.py`, `result.py` | ~600 | High - must preserve via hooks |
| **SLURM Routing** | `execution.py`, `slurm_executor.py` | ~500 | High - no SDK equivalent |
| **Agent Definitions** | `agent_definitions.py` | ~800 | Low - direct mapping |
| **Prompts** | `prompts.py` | ~700 | Low - reusable as-is |

### Tools Requiring Conversion (15 total)

```
Core Prediction:
├── decima_predict          (GPU)
├── decima_filter_tasks     (CPU)
├── decima_list_celltypes   (CPU)
└── decima_optimize         (GPU)

Optimization Variants:
├── similarity_optimize     (GPU)
├── multi_init_optimize     (GPU)
└── ledidi_edit             (GPU)

Analysis:
├── jaspar_scan             (CPU)
├── motif_validate          (CPU)
├── tfmodisco_discover      (GPU)
└── polygraph_score         (CPU)

Data Discovery:
├── atlas_search            (CPU)
├── atac_peaks_near_tss     (CPU)
├── de_analysis             (CPU)
└── promoter_extract        (CPU)
```

---

## Migration Challenges

### Challenge 1: SLURM Integration (Critical)

**Current behavior**: `ExecutionRouter` automatically offloads GPU tools to SLURM when running on login nodes.

```python
# Current: Automatic SLURM routing
if self._node_type == NodeType.LOGIN and tool in SLURM_ELIGIBLE_TOOLS:
    return self.slurm_executor.execute(tool_name, tool_input)
```

**Agent SDK**: No built-in SLURM support. The SDK assumes tools run locally or via MCP servers.

**Solution Options**:

1. **MCP Server with SLURM wrapper** (Recommended)
   ```python
   @tool("decima_optimize", "Optimize sequence for cell type specificity", {...})
   async def decima_optimize(args):
       router = get_execution_router()
       # Route through SLURM if on login node
       return router.execute("decima_optimize", args)
   ```

2. **Pre-execution hook to submit SLURM jobs**
   ```python
   async def slurm_routing_hook(input_data, tool_use_id, context):
       tool_name = input_data["tool_name"]
       if should_use_slurm(tool_name):
           job_id = submit_slurm_job(tool_name, input_data["tool_input"])
           return {"decision": "block", "reason": f"Submitted SLURM job {job_id}"}
   ```

3. **External MCP server running on compute node**
   - Run MCP server on a persistent compute allocation
   - Agent SDK connects to it remotely

### Challenge 2: Reasoning Capture (Important)

**Current behavior**: `ReasoningParser` extracts structured reasoning from Claude's responses:
- `[REASONING]` blocks with task category, goal
- `[TOOL SELECTION]` with rationale, alternatives, confidence
- `[DEVIATION]` records for non-standard workflows

**Agent SDK**: No built-in reasoning extraction. Must use hooks.

**Solution**:
```python
async def capture_reasoning(input_data, tool_use_id, context):
    """PostToolUse hook to capture reasoning from Claude's response."""
    # Access the conversation history from context
    messages = context.get("messages", [])

    # Find the assistant message before this tool call
    for msg in reversed(messages):
        if msg["role"] == "assistant":
            text = extract_text(msg)
            reasoning_step = ReasoningParser.parse_reasoning_block(text, step_number)
            reasoning_trace.add_step(reasoning_step)
            break

    return {}

options = ClaudeAgentOptions(
    hooks={
        "PostToolUse": [
            HookMatcher(matcher=".*", hooks=[capture_reasoning])
        ]
    }
)
```

**Limitation**: Hooks in Agent SDK receive limited context. May need to maintain state externally.

### Challenge 3: Session State & Results (Medium)

**Current behavior**: `DesignResult` accumulates results across tool calls:
- `designed_sequence`
- `scores` dict
- `tool_calls` list
- `reasoning` trace

**Agent SDK**: Streams messages. No built-in result aggregation.

**Solution**: Build result from streamed messages:
```python
result = DesignResult()
async for message in query(prompt=goal, options=options):
    if isinstance(message, ToolResultBlock):
        extract_results(message, result)
    elif isinstance(message, ResultMessage):
        result.final_response = message.result
```

---

## Migration Plan

### Phase 1: Tool Conversion (1 week)

Convert all tools to MCP format using `@tool` decorator:

```python
# Before: decima_tools.py
def decima_predict(sequence: str, cargo_seq: str = "") -> Dict[str, Any]:
    tools = get_tools_instance()
    predictions = tools.predict_activity(sequence, cargo_seq)
    return {"mean": float(np.mean(predictions)), ...}

# After: decima_mcp.py
from claude_agent_sdk import tool, create_sdk_mcp_server

@tool("decima_predict", "Predict activity across 304 zebrafish cell types", {
    "sequence": str,
    "cargo_seq": str,
})
async def decima_predict_mcp(args):
    # Wrap existing function
    result = decima_predict(args["sequence"], args.get("cargo_seq", ""))
    return {"content": [{"type": "text", "text": json.dumps(result)}]}

# Create server
decima_server = create_sdk_mcp_server(
    name="decima",
    version="1.0.0",
    tools=[decima_predict_mcp, decima_optimize_mcp, ...]
)
```

**Files to create**:
- `src/agenticcre/mcp/decima_server.py`
- `src/agenticcre/mcp/analysis_server.py`
- `src/agenticcre/mcp/discovery_server.py`

### Phase 2: SLURM Integration (3-4 days)

Option A: Wrap SLURM routing inside MCP tools:

```python
@tool("decima_optimize", "Optimize sequence via directed evolution", {...})
async def decima_optimize_mcp(args):
    router = ExecutionRouter(mode=ExecutionMode.AUTO)
    result = router.execute("decima_optimize", args)
    return {"content": [{"type": "text", "text": json.dumps(result)}]}
```

Option B: Run MCP server on compute node (better for long jobs):

```bash
# On compute node (via salloc or sbatch)
python -m agenticcre.mcp.server --port 8080

# Client connects remotely
options = ClaudeAgentOptions(
    mcp_servers={
        "decima": {"type": "sse", "url": "http://compute-node:8080/sse"}
    }
)
```

### Phase 3: Client Replacement (3-4 days)

Replace `AgenticCREClient` with Agent SDK wrapper:

```python
# src/agenticcre/sdk/agent_client.py
from claude_agent_sdk import query, ClaudeAgentOptions, AgentDefinition
from agenticcre.sdk.prompts import get_orchestrator_prompt
from agenticcre.mcp.decima_server import decima_server

class AgenticCREAgentClient:
    """Agent SDK-based client for regulatory element design."""

    def __init__(self, organism: str = "zebrafish"):
        self.organism = organism
        self.options = ClaudeAgentOptions(
            system_prompt=get_orchestrator_prompt(organism),
            allowed_tools=["Task", "mcp__decima__*", "mcp__analysis__*"],
            mcp_servers={
                "decima": decima_server,
                "analysis": analysis_server,
            },
            agents={
                "design-agent": AgentDefinition(
                    description="Sequence optimization specialist",
                    prompt=DESIGN_AGENT.instructions,
                    tools=["mcp__decima__predict", "mcp__decima__optimize"],
                ),
                "analysis-agent": AgentDefinition(
                    description="Motif analysis specialist",
                    prompt=ANALYSIS_AGENT.instructions,
                    tools=["mcp__analysis__jaspar_scan"],
                ),
            },
            hooks={
                "PostToolUse": [HookMatcher(matcher=".*", hooks=[capture_reasoning])],
            },
        )

    async def design(self, goal: str) -> DesignResult:
        result = DesignResult(goal=goal, organism=self.organism)

        async for message in query(prompt=goal, options=self.options):
            self._process_message(message, result)

        return result
```

### Phase 4: Reasoning Capture (2-3 days)

Implement hooks to preserve reasoning trace:

```python
class ReasoningCaptureHook:
    """Hook to capture reasoning from Claude's responses."""

    def __init__(self):
        self.trace = ReasoningTrace()
        self.step_number = 0

    async def pre_tool_use(self, input_data, tool_use_id, context):
        """Capture reasoning before tool execution."""
        # Parse reasoning from recent assistant messages
        # (Need to access conversation state)
        pass

    async def post_tool_use(self, input_data, tool_use_id, context):
        """Update reasoning step with outcome."""
        tool_output = input_data.get("tool_result", {})
        if self.trace.steps:
            self.trace.steps[-1].outcome = "success" if "error" not in tool_output else "failure"
        return {}
```

**Challenge**: Agent SDK hooks have limited access to conversation history. May need to:
1. Use `ClaudeSDKClient` (interactive mode) instead of `query()`
2. Maintain external state for reasoning capture

### Phase 5: Testing & Validation (3-4 days)

1. **Unit tests** for MCP tool wrappers
2. **Integration tests** for SLURM routing
3. **E2E tests** comparing results with current implementation
4. **Reasoning trace validation** - ensure audit trails match

---

## Hybrid Approach (Recommended)

Instead of full migration, consider keeping the current architecture but adding Agent SDK capabilities:

```python
class HybridAgenticCREClient:
    """
    Hybrid client that uses:
    - Current implementation for core loop and SLURM routing
    - Agent SDK for subagent delegation when parallelism needed
    """

    def __init__(self, organism: str = "zebrafish"):
        # Keep current client for primary orchestration
        self.current_client = AgenticCREClient(organism=organism)

        # Add Agent SDK for parallel subagent execution
        self.agent_sdk_options = ClaudeAgentOptions(
            mcp_servers={"decima": decima_server},
            agents={"design-agent": ..., "analysis-agent": ...},
        )

    def design(self, goal: str) -> DesignResult:
        # Use current implementation (preserves SLURM, reasoning)
        return self.current_client.design(goal)

    async def parallel_optimize(self, sequences: List[str], target: str) -> List[DesignResult]:
        """Use Agent SDK for parallel optimization via subagents."""
        # Spawn multiple subagents in parallel
        async for message in query(
            prompt=f"Optimize these {len(sequences)} sequences in parallel for {target}",
            options=self.agent_sdk_options,
        ):
            # Process results
            pass
```

**Benefits**:
- Preserves SLURM routing (critical for HPC)
- Preserves reasoning capture (critical for papers)
- Adds parallelism when needed
- Lower migration risk

---

## Decision Matrix

| Factor | Full Migration | Hybrid Approach | Stay Current |
|--------|---------------|-----------------|--------------|
| **Effort** | 2-3 weeks | 1 week | 0 |
| **SLURM support** | Requires custom solution | Preserved | Preserved |
| **Reasoning capture** | Via hooks (less explicit) | Preserved | Preserved |
| **Parallel subagents** | Native | Available | Not available |
| **Session persistence** | Native | Available | Not available |
| **MCP ecosystem** | Full access | Available | Not available |
| **Debugging** | More opaque | Mixed | Transparent |
| **Risk** | Medium-High | Low | None |

---

## Recommendation

**Start with the hybrid approach**:

1. Keep the current `AgenticCREClient` as the primary interface
2. Add Agent SDK for specific use cases:
   - Parallel optimization campaigns
   - Long-running sessions that need resume capability
   - Integration with external tools via MCP

3. Evaluate full migration later based on:
   - How often parallel subagents are needed
   - Whether MCP ecosystem has useful integrations
   - Community adoption of Agent SDK patterns

This preserves your investment in reasoning capture and SLURM routing while gaining the key benefits of the Agent SDK.
