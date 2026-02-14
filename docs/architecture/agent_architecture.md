# AgenticCRE Agent Architecture

## Key Finding: This Doesn't Actually Use the "Claude Agent SDK"

The codebase references "Claude Agent SDK" in comments and naming, but **the actual implementation uses the raw Anthropic Python SDK** (`anthropic.Anthropic`) with the standard messages API and tool use. There's no special agent SDK being used.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                     AgenticCREClient                            │
│  (src/agenticcre/sdk/client.py)                                 │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────────┐    ┌──────────────────────────────────┐   │
│  │  Anthropic API   │    │  System Prompt                   │   │
│  │  messages.create │◄───│  - Decision trees                │   │
│  │  + tool_use      │    │  - Reasoning requirements        │   │
│  └────────┬─────────┘    │  - Deviation guardrails          │   │
│           │              │  - Error recovery patterns       │   │
│           ▼              └──────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │  Conversation Loop (while turn < max_turns)              │   │
│  │  1. Send messages to Claude                              │   │
│  │  2. Parse reasoning blocks from response                 │   │
│  │  3. Execute tool calls → ToolRegistry                    │   │
│  │  4. Append results, continue until end_turn              │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────┐
│                      ToolRegistry                               │
│  (src/agenticcre/sdk/tools/registry.py)                         │
├─────────────────────────────────────────────────────────────────┤
│  decima_predict    │ decima_optimize   │ jaspar_scan           │
│  decima_filter     │ similarity_opt    │ motif_validate        │
│  multi_init_opt    │ polygraph_score   │ ledidi_edit           │
└─────────────────────────────────────────────────────────────────┘
```

## What Makes This Different from LangChain

| Aspect | AgenticCRE | LangChain |
|--------|------------|-----------|
| **Core abstraction** | Simple while loop + native tool use | Chains, Agents, Graphs with complex state |
| **Tool integration** | Native Anthropic tool schemas | Generic function-calling wrappers |
| **Orchestration logic** | Lives in **system prompt** (decision trees, reasoning blocks) | Lives in **code** (AgentExecutor, StateGraph) |
| **Multi-agent** | Conceptual (subagent definitions in prompt, not actual instances) | Actual separate agent instances |
| **State management** | Messages list + DesignResult dataclass | LangGraph StateGraph, memory classes |
| **Observability** | ReasoningParser extracts `[REASONING]` blocks, hooks | LangSmith, callbacks |

## The Core Pattern

The "agentic" behavior comes from three sources:

### 1. System Prompt Engineering (`prompts.py:273-381`)

- Tool selection decision tree tells Claude *when* to use each tool
- Reasoning requirements force Claude to document decisions
- Deviation guardrails allow flexibility with accountability

### 2. Native Tool Calling (Anthropic API)

```python
response = self._client.messages.create(
    model=self.model,
    system=self._system_prompt,  # The orchestration logic
    tools=self._tool_schemas,     # Native tool schemas
    messages=messages,
)
```

### 3. Structured Reasoning Capture (`client.py:146-368`)

- `ReasoningParser` extracts `[REASONING]`, `[TOOL SELECTION]`, `[DEVIATION]` blocks
- Creates audit trails for reproducibility

## Why Not LangChain?

The design philosophy here is:

- **Simpler**: ~1000 lines vs. complex framework with many abstractions
- **Transparent**: All orchestration logic is visible in the system prompt
- **Domain-specific**: Tools and prompts are tightly coupled to biology workflows
- **Native**: Uses Claude's native capabilities rather than generic wrappers

The "AgentDefinition" dataclasses (`agent_definitions.py`) define *conceptual* subagents (design-agent, analysis-agent, validation-agent), but these are included in the system prompt as guidance, not spawned as separate agent instances.

## Key Files

| File | Purpose |
|------|---------|
| `src/agenticcre/sdk/client.py` | Main entry point, conversation loop, reasoning parsing |
| `src/agenticcre/sdk/prompts.py` | System prompts, decision trees, guardrails |
| `src/agenticcre/sdk/agent_definitions.py` | Conceptual subagent definitions |
| `src/agenticcre/sdk/tools/registry.py` | Tool registration and dispatch |
| `src/agenticcre/sdk/result.py` | DesignResult, ReasoningTrace dataclasses |

---

## Claude Agent SDK vs Current Implementation

### What Is the Claude Agent SDK?

The [Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk-python) is Anthropic's official framework for building autonomous agents. It wraps Claude Code's capabilities (file editing, bash execution, web search) into a Python/TypeScript library.

**Key insight**: The Agent SDK is **not** just a thin wrapper around the messages API. It provides:
- A managed agent loop with automatic tool execution
- Built-in tools (Read, Write, Edit, Bash, Glob, Grep, WebSearch, etc.)
- Native subagent orchestration via the `Task` tool
- Session persistence and resumption
- Hooks for observability and control
- MCP (Model Context Protocol) integration

### Side-by-Side Comparison

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    CURRENT: Raw Anthropic API                               │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Your Code                          Anthropic API                           │
│  ┌─────────────────────┐            ┌─────────────────────┐                 │
│  │ while turn < max:   │  ──────►   │ messages.create(    │                 │
│  │   response = api()  │            │   tools=schemas,    │                 │
│  │   for tool in resp: │  ◄──────   │   messages=msgs     │                 │
│  │     result = exec() │            │ )                   │                 │
│  │     msgs.append()   │            └─────────────────────┘                 │
│  └─────────────────────┘                                                    │
│           │                                                                 │
│           ▼                                                                 │
│  ┌─────────────────────┐                                                    │
│  │ YOUR Tool Registry  │  ◄── You implement all tool execution              │
│  │ decima_predict()    │                                                    │
│  │ jaspar_scan()       │                                                    │
│  └─────────────────────┘                                                    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                    CLAUDE AGENT SDK                                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  Your Code                          Agent SDK                 Anthropic API │
│  ┌─────────────────────┐            ┌─────────────────────┐  ┌───────────┐  │
│  │ async for msg in    │  ──────►   │ Agent Loop          │  │ messages  │  │
│  │   query(prompt):    │            │ ┌─────────────────┐ │◄─│ .create() │  │
│  │   print(msg)        │  ◄──────   │ │ Tool Execution  │ │  └───────────┘  │
│  └─────────────────────┘            │ │ (Read,Edit,Bash)│ │                 │
│                                     │ └─────────────────┘ │                 │
│                                     │ ┌─────────────────┐ │                 │
│                                     │ │ Subagent Spawn  │ │                 │
│                                     │ └─────────────────┘ │                 │
│                                     │ ┌─────────────────┐ │                 │
│                                     │ │ Session Mgmt    │ │                 │
│                                     │ └─────────────────┘ │                 │
│                                     └─────────────────────┘                 │
│                                              │                              │
│                                              ▼                              │
│                                     ┌─────────────────────┐                 │
│                                     │ MCP Servers         │                 │
│                                     │ (your custom tools) │                 │
│                                     └─────────────────────┘                 │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Code Comparison

**Current AgenticCRE (Raw API):**
```python
from anthropic import Anthropic

client = Anthropic()
messages = [{"role": "user", "content": goal}]

# YOU manage the agent loop
while turn < max_turns:
    response = client.messages.create(
        model="claude-sonnet-4-5-20250929",
        system=system_prompt,      # Your orchestration logic
        tools=tool_schemas,        # Your tool definitions
        messages=messages,
    )

    # YOU execute tools
    for block in response.content:
        if block.type == "tool_use":
            result = handle_tool_call(block.name, block.input)  # Your code
            messages.append({"role": "user", "content": [tool_result]})
```

**Claude Agent SDK:**
```python
from claude_agent_sdk import query, ClaudeAgentOptions, AgentDefinition

# SDK manages the loop, tool execution, and subagents
async for message in query(
    prompt="Design a muscle-specific enhancer at 16hpf",
    options=ClaudeAgentOptions(
        allowed_tools=["Read", "Bash", "Task"],  # Built-in tools
        mcp_servers={
            "decima": decima_mcp_server,  # Your domain tools via MCP
        },
        agents={
            "design-agent": AgentDefinition(
                description="Sequence optimization specialist",
                prompt="You optimize regulatory sequences...",
                tools=["mcp__decima__predict", "mcp__decima__optimize"],
            ),
            "analysis-agent": AgentDefinition(
                description="Motif analysis specialist",
                prompt="You analyze TF binding sites...",
                tools=["mcp__decima__jaspar_scan"],
            ),
        },
    ),
):
    print(message)
```

### Feature Comparison

| Feature | Current (Raw API) | Claude Agent SDK |
|---------|-------------------|------------------|
| **Agent loop** | You implement (`while` loop) | SDK manages automatically |
| **Tool execution** | You implement each tool | Built-in tools + MCP for custom |
| **Subagents** | Conceptual (in prompt only) | Real instances via `Task` tool |
| **Session persistence** | Not implemented | Built-in with `resume` |
| **Hooks** | Custom (`ToolCallHooks`) | Native (`PreToolUse`, `PostToolUse`, etc.) |
| **Context management** | Manual message list | SDK handles compaction |
| **Tool permissions** | Manual validation | `allowed_tools`, `permission_mode` |
| **Parallel execution** | Not supported | Subagents run in parallel |

### What Would Migration Look Like?

To migrate AgenticCRE to the Claude Agent SDK:

1. **Convert tools to MCP servers**:
   ```python
   from claude_agent_sdk import tool, create_sdk_mcp_server

   @tool("decima_predict", "Predict activity across cell types", {
       "sequence": str,
       "cargo_seq": str,
   })
   async def decima_predict(args):
       # Existing decima_predict logic
       result = predict_with_decima(args["sequence"], args.get("cargo_seq", ""))
       return {"content": [{"type": "text", "text": json.dumps(result)}]}

   decima_server = create_sdk_mcp_server(
       name="decima",
       tools=[decima_predict, decima_optimize, decima_filter_tasks, ...]
   )
   ```

2. **Define subagents as AgentDefinition**:
   ```python
   agents = {
       "design-agent": AgentDefinition(
           description="Sequence optimization for cell-type specific enhancers",
           prompt=DESIGN_AGENT_INSTRUCTIONS,  # From agent_definitions.py
           tools=["mcp__decima__predict", "mcp__decima__optimize", ...],
       ),
       "analysis-agent": AgentDefinition(
           description="Motif analysis and biological interpretation",
           prompt=ANALYSIS_AGENT_INSTRUCTIONS,
           tools=["mcp__decima__jaspar_scan", "mcp__decima__motif_validate"],
       ),
   }
   ```

3. **Replace the client**:
   ```python
   # Before
   client = AgenticCREClient(organism="zebrafish")
   result = client.design("Design muscle enhancer at 16hpf")

   # After
   async for message in query(
       prompt="Design muscle enhancer at 16hpf",
       options=ClaudeAgentOptions(
           system_prompt=get_orchestrator_prompt("zebrafish"),
           mcp_servers={"decima": decima_server},
           agents=agents,
           allowed_tools=["Task", "mcp__decima__*"],
       ),
   ):
       # Process messages
   ```

### Pros and Cons

**Current Approach (Raw API):**
- ✅ Full control over the agent loop
- ✅ Simpler debugging (all logic visible)
- ✅ No additional dependencies
- ✅ Reasoning capture is explicit in code
- ❌ You implement everything (tools, loop, state)
- ❌ No real subagent parallelism
- ❌ No session persistence
- ❌ Context management is manual

**Claude Agent SDK:**
- ✅ Built-in agent loop with tool execution
- ✅ Real subagent orchestration (parallel, isolated context)
- ✅ Session persistence and resumption
- ✅ Automatic context compaction
- ✅ Native hooks for observability
- ✅ MCP ecosystem for integrations
- ❌ Less control over agent loop internals
- ❌ Additional dependency (bundles Claude Code CLI)
- ❌ Reasoning must be captured via hooks (not as explicit)
- ❌ Debugging is more opaque

### Recommendation

The Agent SDK would be beneficial for AgenticCRE if you need:
- **Real multi-agent parallelism** (e.g., optimize multiple sequences simultaneously)
- **Session persistence** (resume long-running design sessions)
- **MCP integrations** (connect to external databases, APIs)

The current approach is better if you need:
- **Maximum transparency** (paper-ready audit trails)
- **Fine-grained control** (custom reasoning capture)
- **Minimal dependencies**

A **hybrid approach** is also possible: use the Agent SDK for orchestration but keep the explicit reasoning capture via hooks.

---

## Summary: The Fundamental Difference

**Current AgenticCRE**: You build the agent yourself
- You write the `while` loop
- You execute each tool
- You manage the conversation state
- Subagents are just prompt instructions (not real instances)

**Claude Agent SDK**: The SDK *is* the agent
- SDK runs the loop internally
- SDK executes built-in tools (Read, Edit, Bash)
- SDK manages sessions, context compaction
- Subagents are real parallel instances via the `Task` tool

### The Killer Feature: Real Subagents

The most significant difference is subagent handling:

```python
# Agent SDK: Actually spawns parallel agents
agents={
    "design-agent": AgentDefinition(..., tools=["decima_optimize"]),
    "analysis-agent": AgentDefinition(..., tools=["jaspar_scan"]),
}
# These run in isolated contexts, can execute in parallel
```

vs

```python
# Current: Just words in a prompt
ORCHESTRATOR_PROMPT = """
## Available Subagents
1. **design-agent**: Sequence optimization specialist...
"""
# Claude pretends to "delegate" but it's all the same context
```

### Your Custom Tools via MCP

Your biology tools (decima_predict, jaspar_scan) would become MCP servers:

```python
@tool("decima_predict", "Predict activity", {"sequence": str})
async def decima_predict(args):
    return existing_predict_logic(args["sequence"])
```

This lets the SDK's agent loop call your domain tools alongside its built-in tools.

### When to Consider Migrating

| If you need... | Recommendation |
|----------------|----------------|
| Paper-ready audit trails | Stay with current (explicit reasoning capture) |
| Parallel optimization runs | Agent SDK (real subagents) |
| Resume long sessions | Agent SDK (session persistence) |
| Maximum control | Stay with current |
| Connect to external APIs | Agent SDK (MCP ecosystem) |

---

## Migration Analysis: What Would It Take?

### Estimated Effort: 2-3 weeks for full migration

### The Three Big Challenges

| Challenge | Difficulty | Why |
|-----------|------------|-----|
| **SLURM Routing** | Critical | Agent SDK has no HPC/SLURM support. GPU tools need to submit SLURM jobs on login nodes. |
| **Reasoning Capture** | Important | `ReasoningParser` extracts `[REASONING]` blocks explicitly. SDK would need hooks (less clean). |
| **Async Nature** | Medium | SDK is async-first (`async for message`). Current code is synchronous. |

### What Would Change

```
Current                          Agent SDK
───────────────────────────────  ──────────────────────────────
AgenticCREClient.design()    →   async query() + message stream
ToolRegistry + handle_tool() →   MCP servers with @tool decorator
ReasoningParser              →   PostToolUse hooks (less explicit)
ExecutionRouter (SLURM)      →   Custom wrapper inside MCP tools
agent_definitions.py         →   AgentDefinition objects (easy)
prompts.py                   →   Reusable as system_prompt
```

### Components to Migrate

| Component | Files | Complexity |
|-----------|-------|------------|
| **Tools** | 15 tool modules | Medium - straightforward conversion to MCP |
| **Client/Loop** | `client.py` | High - core logic replacement |
| **Reasoning Capture** | `client.py`, `result.py` | High - must preserve via hooks |
| **SLURM Routing** | `execution.py`, `slurm_executor.py` | High - no SDK equivalent |
| **Agent Definitions** | `agent_definitions.py` | Low - direct mapping |
| **Prompts** | `prompts.py` | Low - reusable as-is |

### SLURM Challenge (Critical for HPC)

**Current behavior**: `ExecutionRouter` automatically offloads GPU tools to SLURM when running on login nodes.

```python
# Current: Automatic SLURM routing
if self._node_type == NodeType.LOGIN and tool in SLURM_ELIGIBLE_TOOLS:
    return self.slurm_executor.execute(tool_name, tool_input)
```

**Agent SDK**: No built-in SLURM support.

**Solution**: Wrap SLURM routing inside MCP tools:
```python
@tool("decima_optimize", "Optimize sequence via directed evolution", {...})
async def decima_optimize_mcp(args):
    router = ExecutionRouter(mode=ExecutionMode.AUTO)
    result = router.execute("decima_optimize", args)  # Routes to SLURM if needed
    return {"content": [{"type": "text", "text": json.dumps(result)}]}
```

### Reasoning Capture Challenge

**Current**: Explicit parsing of structured reasoning blocks
```python
# ReasoningParser extracts these from Claude's response:
# [REASONING] Task Category: DESIGN ...
# [TOOL SELECTION] Chosen Tool: decima_optimize ...
# [DEVIATION] Standard Workflow Step: ...
```

**Agent SDK**: Must use hooks (less explicit):
```python
async def capture_reasoning(input_data, tool_use_id, context):
    # Parse reasoning from conversation history
    # Less direct access to Claude's reasoning text
    return {}

options = ClaudeAgentOptions(
    hooks={"PostToolUse": [HookMatcher(matcher=".*", hooks=[capture_reasoning])]}
)
```

### Recommended Approach: Hybrid

**Don't do a full migration.** Instead:

1. **Keep current implementation** for core orchestration
   - Preserves SLURM routing (critical for HPC)
   - Preserves reasoning capture (critical for papers)

2. **Add Agent SDK** only for specific use cases:
   - Parallel optimization campaigns (real subagents)
   - Long sessions needing resume capability
   - MCP integrations with external tools

```python
class HybridAgenticCREClient:
    def __init__(self, organism: str = "zebrafish"):
        # Keep current client for primary orchestration
        self.current_client = AgenticCREClient(organism=organism)
        # Add Agent SDK for parallel execution
        self.agent_sdk_options = ClaudeAgentOptions(...)

    def design(self, goal: str) -> DesignResult:
        # Use current implementation (preserves SLURM, reasoning)
        return self.current_client.design(goal)

    async def parallel_optimize(self, sequences: List[str], target: str):
        # Use Agent SDK for parallel optimization via subagents
        async for message in query(prompt=..., options=self.agent_sdk_options):
            ...
```

### Decision Matrix

| Factor | Full Migration | Hybrid Approach | Stay Current |
|--------|---------------|-----------------|--------------|
| **Effort** | 2-3 weeks | 1 week | 0 |
| **SLURM support** | Requires custom solution | Preserved | Preserved |
| **Reasoning capture** | Via hooks (less explicit) | Preserved | Preserved |
| **Parallel subagents** | Native | Available | Not available |
| **Session persistence** | Native | Available | Not available |
| **Risk** | Medium-High | Low | None |

### Bottom Line

The hybrid approach gets you the key benefits of the Agent SDK (parallel subagents, session persistence) while preserving your investment in SLURM routing and reasoning capture. Full migration has medium-high risk for limited additional gain.

See `docs/architecture/migration_to_agent_sdk.md` for the detailed migration plan.

---

## References

- [Claude Agent SDK Python](https://github.com/anthropics/claude-agent-sdk-python)
- [Agent SDK Overview](https://platform.claude.com/docs/en/agent-sdk/overview)
- [Building Agents with Claude Agent SDK](https://claude.com/blog/building-agents-with-the-claude-agent-sdk)
