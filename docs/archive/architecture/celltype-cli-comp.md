# celltype-cli vs agenticCRE: Architecture Comparison & Improvement Roadmap

**Date**: February 2025
**Purpose**: Analyze the celltype-cli agent architecture and identify concrete improvements for agenticCRE

---

## Executive Summary

[celltype-cli](https://github.com/celltype/cli) is an autonomous drug discovery research agent built on the **Claude Agent SDK** with an in-process MCP server. agenticCRE is a CRE design agent built on the **raw Anthropic API** with direct tool calling. Both are single-agent systems that use Claude to orchestrate domain-specific tools, but celltype-cli is more mature in its infrastructure layer while agenticCRE has stronger reasoning capture and scientific specificity.

| Dimension | celltype-cli | agenticCRE |
|-----------|-------------|------------|
| **Agent Loop** | Claude Agent SDK (`ClaudeSDKClient`) | Raw Anthropic API (`messages.create`) |
| **Tool Serving** | In-process MCP server | Direct Python function dispatch |
| **Tool Count** | 190+ across 28 modules | ~25 across 14 modules |
| **Tool Registration** | `@registry.register()` decorator | Manual dataclass registration |
| **System Prompt** | Multi-section builder (~1500 lines) | Single builder with decision trees (~700 lines) |
| **Reasoning Capture** | Implicit (no structured parsing) | Explicit (`ReasoningParser`, `ReasoningTrace`) |
| **LLM Backends** | Anthropic, OpenAI, local, GlueLM | Anthropic, OpenAI, Ollama |
| **Execution** | Local only | Local + SLURM offloading |
| **Config** | `~/.ct/config.json` (100+ settings) | YAML + env vars (modest) |
| **Interactive UI** | Full REPL with completions, @mentions | Basic CLI via Typer |
| **Multi-Agent** | `Orchestrator` with parallel threads | Conceptual roles (not instantiated) |
| **Streaming** | Async streaming via SDK | Synchronous responses |
| **Sandbox** | Persistent Python/R sandbox | None (tools run in-process) |
| **Testing** | 60+ test files, mocked loaders | Good mock infra, test modes |

**Key Takeaway**: celltype-cli demonstrates what agenticCRE could evolve into by adopting the Claude Agent SDK, MCP protocol, decorator-based tool registration, and interactive terminal -- while retaining agenticCRE's superior reasoning infrastructure and SLURM integration.

---

## Part 1: celltype-cli Architecture Deep Dive

### 1.1 Core Agent Loop (Claude Agent SDK)

celltype-cli uses the `claude-agent-sdk` package to run its agentic loop, rather than implementing its own `while` loop against the Anthropic API.

```python
# runner.py - simplified
from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions

options = ClaudeAgentOptions(
    system_prompt=system_prompt,
    model=model,
    max_turns=30,
    mcp_servers={"ct-tools": server},
    allowed_tools=[f"mcp__ct-tools__{name}" for name in tool_names],
    permission_mode="bypassPermissions",
)

async with ClaudeSDKClient(options=options) as client:
    await client.query(user_prompt)
    async for message in client.receive_response():
        # Handle AssistantMessage, ToolResultBlock, StreamEvent, ResultMessage
```

**What this buys you**:
- The SDK manages the message loop, tool dispatch, retries, and streaming
- You write handlers for events rather than managing conversation state
- `permission_mode` controls whether tool calls need approval
- `can_use_tool` hook enables plan-preview mode

**Contrast with agenticCRE**:
```python
# agenticCRE client.py - simplified
while turn < max_turns:
    response = self._backend.chat(messages, system=system_prompt, tools=tools)
    for block in response.content:
        if block.type == "tool_use":
            result = self._registry.handle_tool_call(block.name, block.input)
            messages.append(tool_result_message(result))
    turn += 1
```

The raw API approach gives full control but requires manually handling:
- Token counting and truncation
- Retry logic for transient errors
- Streaming (not implemented)
- Permission gating (not implemented)

### 1.2 MCP Server Architecture

celltype-cli's most distinctive pattern is its **in-process MCP server**:

```python
# mcp_server.py
from claude_agent_sdk import create_sdk_mcp_server, SdkMcpTool

sdk_tools = []
for tool_obj in registry.tools.values():
    schema = build_json_schema(tool_obj.parameters)
    handler = make_async_handler(tool_obj)
    sdk_tools.append(SdkMcpTool(
        name=tool_obj.name,
        description=tool_obj.description,
        input_schema=schema,
        handler=handler,
    ))

server = create_sdk_mcp_server(
    name="ct-tools",
    version="1.0.0",
    tools=sdk_tools,
)
```

Each tool handler:
1. Receives arguments from Claude
2. Coerces types (string -> int/float/bool)
3. Injects session context and prior results
4. Runs the tool function via `asyncio.to_thread()`
5. Formats and caps output at 8000 chars

**Why MCP matters**: Tools become protocol-compliant services. This means:
- Tools can be served to any MCP-compatible client (Claude Desktop, other agents)
- Clean separation between tool implementation and tool serving
- Standard JSON Schema for parameter validation

### 1.3 Tool Registration Pattern

celltype-cli uses a **decorator-based registry** that is cleaner and more declarative than agenticCRE's manual registration:

```python
# celltype-cli pattern
@registry.register(
    name="target.neosubstrate_score",
    description="Score proteins as potential neosubstrate targets",
    category="target",
    parameters={"proteomics_path": "Path to data", "top_n": "Number of results"},
    requires_data=["proteomics"],
    usage_guide="Use when discovering new degradation targets",
)
def neosubstrate_score(proteomics_path: str = None, top_n: int = 50, **kwargs) -> dict:
    from ct.data.loaders import load_proteomics
    # ... implementation ...
    return {"summary": "Top targets found", "top_targets": [...]}
```

Key conventions:
- **Name prefix MUST match category**: `target.neosubstrate_score` is in `target` category
- **Always accept `**kwargs`**: For forward-compatibility with session injection
- **Always return dict with `"summary"` key**: Standardized output format
- **Lazy imports**: Data loaders imported inside function body
- **`requires_data`**: Declarative data dependency (could enable pre-loading or availability checks)

**Contrast with agenticCRE**:
```python
# agenticCRE pattern - manual registration in each module
TOOLS = [
    ToolRegistration(
        name="decima_predict",
        description="Predict cell-type specific expression...",
        function=decima_predict,
        schema={"type": "object", "properties": {...}, "required": [...]},
        module="decima",
    )
]
```

The decorator pattern is superior because:
- Registration lives next to implementation (single source of truth)
- Less boilerplate per tool
- Category is enforced by naming convention
- Metadata like `requires_data` and `usage_guide` are declarative

### 1.4 System Prompt Architecture

celltype-cli builds its system prompt dynamically from multiple sections:

```python
# system_prompt.py
def build_system_prompt(session, available_tools, data_context):
    sections = [
        build_identity_preamble(),        # Role, operating mode
        build_tool_catalog(available_tools), # Brief tool reference
        build_workflow_guides(),           # Common research patterns
        build_knowledge_primer(),          # Domain expertise (200+ lines)
        build_codegen_hints(),            # Bioinformatics best practices
        build_synthesizer_primer(),        # Synthesis rules
        build_synthesis_instructions(),    # Banned phrases, checklist
        build_data_context(data_context),  # Available datasets
        build_session_history(session),    # Prior conversation
    ]
    return "\n\n".join(sections)
```

Notable sub-components:
- **`KNOWLEDGE_PRIMER`** (~200 lines): Encodes domain reasoning patterns like "target -> compound -> disease" cross-disciplinary thinking
- **`SYNTHESIZER_PRIMER`**: Rules for final synthesis including banned phrases ("further research is needed") and accuracy requirements
- **Workflow guides**: Common research patterns (e.g., "target validation workflow")
- **Data context**: Dynamically tells Claude what datasets/files are available

**agenticCRE's approach** is similar in spirit (decision trees, reasoning requirements, organism-specific context) but implemented as a single monolithic builder. The modular section approach is more maintainable.

### 1.5 Configuration System

celltype-cli has a comprehensive configuration system:

```python
# config.py
class Config:
    DEFAULTS = {
        "llm.provider": "anthropic",
        "llm.model": "claude-sonnet-4-5-20250929",
        "agent.max_iterations": 30,
        "agent.synthesis_max_tokens": 16384,
        "data.depmap_path": "~/.ct/data/depmap",
        # ... 100+ settings
    }

    PROFILES = {
        "research": {...},      # Permissive, fast
        "enterprise": {...},    # Audit trails, blocked tools
        "pharma": {...},        # Regulatory compliance
    }
```

Features:
- **Profile presets**: One-command switch between research/enterprise/pharma modes
- **Validation**: Type checks, range checks, interdependency warnings
- **Environment variable mapping**: `ANTHROPIC_API_KEY` -> `llm.anthropic_api_key`
- **`llm_preflight_issue()`**: Checks readiness before running

### 1.6 Interactive Terminal

celltype-cli has a rich REPL (`terminal.py`, ~1457 lines):

```
ct> @depmap.crispr What are the top dependencies for AML cell lines?

Planning: Identifying AML cell lines and running CRISPR dependency analysis...
[benzene_breathing spinner]

Using target.coessentiality with params: {"gene": "...", "cell_lines": [...]}
...

## Summary
The top genetic dependencies for AML cell lines are:
1. MYC (effect score: -1.2)
...
```

Features:
- **Slash commands**: `/help`, `/tools`, `/model`, `/usage`, `/export`, `/sessions`, `/resume`
- **@ mention completion**: `@depmap`, `@prism`, `@l1000` for data references
- **Ghost text suggestions**: Tab to accept
- **Session persistence**: Resume prior conversations
- **Shell passthrough**: `!ls` executes shell commands
- **Model switching**: `/model claude-opus-4-6` mid-session

### 1.7 Multi-Agent Orchestration

celltype-cli has an actual `Orchestrator` class for complex queries:

```python
# orchestrator.py
class Orchestrator:
    def run(self, query):
        # 1. Meta-planner decomposes query into research threads
        threads = self.plan_threads(query)  # LLM call

        # 2. Parallel execution
        with ThreadPoolExecutor() as pool:
            futures = [pool.submit(self.run_thread, t) for t in threads]

        # 3. Merge via EvidenceBoard
        board = EvidenceBoard()
        for f in futures:
            board.add_evidence(f.result())

        return board.synthesize()
```

This is a real multi-agent pattern (parallel Claude sessions sharing findings), unlike agenticCRE's conceptual agent definitions.

### 1.8 Sandboxed Code Execution

celltype-cli provides `run_python` and `run_r` as special tools:

```python
# sandbox.py
BLOCKED_MODULES = {"subprocess", "shutil", "socket", "ctypes", ...}
WHITELISTED_COMMANDS = {"bwa", "samtools", "bedtools", "blastp", ...}

# Pre-imported in sandbox namespace:
# pandas, numpy, matplotlib, scipy, sklearn, rpy2
# + lazy-loaded datasets: crispr, prism, l1000
```

This allows Claude to write and execute analysis code during a session, with safety guardrails. agenticCRE doesn't have this -- code execution is baked into specific tools.

---

## Part 2: Architecture Comparison

### 2.1 What celltype-cli Does Better

| Area | celltype-cli | agenticCRE Gap |
|------|-------------|----------------|
| **SDK Integration** | Claude Agent SDK handles loop, retries, streaming | Manual while loop, no streaming |
| **MCP Protocol** | In-process MCP server for all tools | No MCP support (`mcp_servers/` is empty) |
| **Tool Registration** | `@registry.register()` decorator with rich metadata | Manual dataclass registration |
| **Tool Count** | 190+ tools covering broad drug discovery | ~25 tools focused on CRE design |
| **Interactive Terminal** | Full REPL with completions, sessions, @mentions | Basic Typer CLI |
| **Config Management** | 100+ settings, profiles, validation | Modest YAML + env vars |
| **Code Execution** | Persistent sandbox with scientific libraries | No general code execution |
| **Multi-Agent** | Orchestrator with parallel research threads | Conceptual only |
| **Output Formatting** | 8000-char cap, structured formatting | Raw dict returns |
| **Session Management** | Resume, history, trajectory persistence | Minimal |

### 2.2 What agenticCRE Does Better

| Area | agenticCRE | celltype-cli Gap |
|------|-----------|-----------------|
| **Reasoning Capture** | `ReasoningParser`, `ReasoningStep`, `ReasoningTrace` with structured blocks | Implicit -- no structured reasoning extraction |
| **Reasoning Prompts** | Decision trees, deviation guardrails, error recovery patterns | General workflow guides |
| **SLURM Integration** | `ExecutionRouter` auto-offloads GPU tools to SLURM | Local execution only |
| **Observability Hooks** | `ToolCallHooks` with pre/post/reasoning/deviation callbacks | Basic event processing |
| **LLM Backend Abstraction** | Clean `LLMBackend` ABC with Claude/OpenAI/Ollama backends | Tightly coupled to Anthropic (other providers exist but less clean) |
| **Scientific Domain Depth** | Deep CRE design expertise (loss functions, similarity matrices, multi-init) | Broad but shallower per-tool |
| **Plugin System** | 22 Claude Code skills for interactive use | None |
| **Test Mock Infrastructure** | `MockToolRegistry`, `MockAnthropicClient`, test modes | Mocked loaders but less structured |
| **Documentation** | Extensive docs/, CLAUDE.md, design docs | README + CLAUDE.md |

### 2.3 Shared Patterns

Both repos share several good practices:
- Single-agent architecture (Claude orchestrates tools)
- Tool registry with schema generation
- System prompt with domain knowledge
- Multi-provider LLM support
- Lazy data loading
- Dict-based tool returns with summary keys
- Typer for CLI
- Rich for terminal output

---

## Part 3: Concrete Improvement Recommendations for agenticCRE

### Priority 1: Adopt Claude Agent SDK

**Why**: The SDK handles the agentic loop, streaming, retries, and permission gating. Your current manual `while` loop in `client.py` reimplements what the SDK provides.

**What to change**:

1. Add `claude-agent-sdk>=0.1` to dependencies
2. Refactor `AgenticCREClient.design()` to use `ClaudeSDKClient`:

```python
# New pattern
from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions

class AgenticCREClient:
    async def design(self, goal: str) -> DesignResult:
        server = self._build_mcp_server()
        options = ClaudeAgentOptions(
            system_prompt=self._build_prompt(goal),
            model=self._model,
            max_turns=self._max_turns,
            mcp_servers={"cre-tools": server},
            allowed_tools=self._get_tool_names(),
        )

        async with ClaudeSDKClient(options=options) as client:
            await client.query(goal)
            async for message in client.receive_response():
                self._handle_message(message)  # reasoning parsing, hooks

        return self._build_result()
```

3. Keep your `ReasoningParser` and hooks -- they add value on top of the SDK loop
4. Keep your `LLMBackend` abstraction for non-Claude providers; use the SDK only for Claude

**Estimated scope**: Refactor `client.py` (~300 lines change), add `mcp_server.py` (~200 lines new)

**Note**: You already have a `CLAUDE_AGENT_SDK_MIGRATION_PLAN.md` -- this validates that direction.

### Priority 2: Implement MCP Server for Tools

**Why**: MCP makes your tools available to Claude Desktop, other agents, and any MCP client. It also standardizes tool serving.

**What to change**:

1. Create `src/agenticcre/sdk/mcp_server.py`:

```python
from claude_agent_sdk import create_sdk_mcp_server, SdkMcpTool

def build_mcp_server(registry: ToolRegistry):
    sdk_tools = []
    for tool in registry.all_tools():
        sdk_tools.append(SdkMcpTool(
            name=tool.name,
            description=tool.description,
            input_schema=tool.schema,
            handler=make_handler(tool, registry),
        ))

    return create_sdk_mcp_server(
        name="agenticcre-tools",
        version="1.0.0",
        tools=sdk_tools,
    )
```

2. Wire into `AgenticCREClient` as the tool serving layer
3. The SLURM `ExecutionRouter` can be integrated into the handler layer

### Priority 3: Decorator-Based Tool Registration

**Why**: Reduces boilerplate, keeps registration next to implementation, enables richer metadata.

**What to change**:

Replace current manual registration:
```python
# Current
TOOLS = [ToolRegistration(name="decima_predict", description="...", function=decima_predict, schema={...}, module="decima")]
```

With decorator pattern:
```python
# New
@registry.register(
    name="decima.predict",
    description="Predict cell-type specific expression for a DNA sequence",
    category="decima",
    parameters={
        "sequence": "DNA sequence (2114bp for Decima)",
        "timepoint": "Developmental timepoint (e.g., 24hpf)",
    },
    requires_gpu=True,
    slurm_eligible=True,
)
def decima_predict(sequence: str, timepoint: str = "24hpf", **kwargs) -> dict:
    from agenticcre.tools.decima import DecimaPredictor
    # ... implementation ...
    return {"summary": "Predicted expression across N cell types", ...}
```

Add metadata fields relevant to agenticCRE:
- `requires_gpu`: For SLURM routing decisions
- `slurm_eligible`: Whether tool can be offloaded
- `organism`: Which organisms this tool supports
- `requires_data`: Declarative data dependencies

### Priority 4: Streaming Support

**Why**: Long-running design tasks (multi-init optimization can take minutes) benefit from progressive output. Users currently see nothing until the full response returns.

**What to change**:

1. If adopting Claude Agent SDK: streaming comes free via `async for message in client.receive_response()`
2. If staying with raw API: use `anthropic.messages.stream()`:

```python
with self._client.messages.stream(
    model=self._model,
    messages=messages,
    system=system_prompt,
    tools=tools,
    max_tokens=4096,
) as stream:
    for event in stream:
        if event.type == "content_block_delta":
            yield event.delta.text  # Progressive output
```

3. Wire streaming into the CLI with Rich Live display

### Priority 5: Interactive Terminal Mode

**Why**: celltype-cli's REPL is a major UX advantage for iterative research. Currently agenticCRE is single-shot (one design goal per invocation).

**What to change**:

Create `src/agenticcre/cli/terminal.py` with:
- REPL loop using `prompt_toolkit`
- Session persistence (save/resume conversations)
- Slash commands: `/tools`, `/model`, `/usage`, `/export`
- @ mentions for datasets and tools
- History with up-arrow navigation

Start minimal (50-100 lines), expand as needed:
```python
from prompt_toolkit import PromptSession

class InteractiveTerminal:
    def run(self):
        session = PromptSession()
        while True:
            goal = session.prompt("cre> ")
            if goal.startswith("/"):
                self.handle_command(goal)
            else:
                result = self.client.design(goal)
                self.display_result(result)
```

### Priority 6: Modular System Prompt Builder

**Why**: celltype-cli's section-based prompt builder is more maintainable than a monolithic prompt string.

**What to change**:

Refactor `prompts.py` from one large function to composable sections:

```python
def build_system_prompt(organism, tools, context):
    return "\n\n".join([
        build_identity(organism),
        build_decision_tree(tools),           # Already have this
        build_reasoning_requirements(),        # Already have this
        build_deviation_guardrails(),          # Already have this
        build_error_recovery(),                # Already have this
        build_domain_knowledge(organism),      # New: like celltype-cli's KNOWLEDGE_PRIMER
        build_available_data(context),         # New: dynamic data context
        build_synthesis_instructions(),        # New: output quality rules
    ])
```

### Priority 7: Enhanced Configuration

**Why**: celltype-cli's profile system (research/enterprise/pharma) is useful for different deployment contexts.

**What to change**:

1. Define profiles for agenticCRE's use cases:

```yaml
profiles:
  development:
    model: claude-sonnet-4-5-20250929
    max_turns: 10
    dry_run: true
  production:
    model: claude-opus-4-6
    max_turns: 30
    slurm_enabled: true
  benchmark:
    model: claude-opus-4-6
    max_turns: 50
    log_reasoning: true
```

2. Add `agenticcre config set/get/show` commands (celltype-cli pattern)
3. Add validation with warnings for misconfiguration

### Priority 8: Persistent Code Sandbox (Lower Priority)

**Why**: celltype-cli's sandbox allows Claude to write custom analysis code during a session. This is powerful for exploratory research but less critical for agenticCRE's focused design workflows.

**Consider if**: Users need to run custom analyses (e.g., "plot the expression profile and cluster by tissue") that don't map to existing tools.

---

## Part 4: Architecture Diagrams

### celltype-cli Architecture

```
User Query
    │
    ▼
┌──────────────────────────────────────────────────────┐
│  AgentRunner (runner.py)                             │
│  Uses ClaudeSDKClient for agentic loop               │
│                                                      │
│  ┌─────────────┐     ┌──────────────────────────┐   │
│  │ System      │     │ ClaudeSDKClient           │   │
│  │ Prompt      │────▶│  - async streaming        │   │
│  │ Builder     │     │  - event-based processing │   │
│  └─────────────┘     │  - auto retry             │   │
│                      └────────────┬───────────────┘   │
│                                   │                   │
│                      ┌────────────▼───────────────┐   │
│                      │ In-Process MCP Server      │   │
│                      │  - 190+ SdkMcpTools        │   │
│                      │  - run_python sandbox      │   │
│                      │  - run_r sandbox           │   │
│                      │  - type coercion           │   │
│                      │  - output capping (8K)     │   │
│                      └────────────┬───────────────┘   │
│                                   │                   │
│                      ┌────────────▼───────────────┐   │
│                      │ Tool Registry              │   │
│                      │  @registry.register()      │   │
│                      │  28 modules, 190+ tools    │   │
│                      └────────────────────────────┘   │
└──────────────────────────────────────────────────────┘
    │
    ▼
ExecutionResult (plan + summary + raw_results + metadata)
```

### agenticCRE Current Architecture

```
User Query
    │
    ▼
┌──────────────────────────────────────────────────────┐
│  AgenticCREClient (client.py)                        │
│  Manual while loop with Anthropic API                │
│                                                      │
│  ┌─────────────┐     ┌──────────────────────────┐   │
│  │ System      │     │ LLMBackend               │   │
│  │ Prompt      │────▶│  - Claude / OpenAI / Ollama│  │
│  │ (monolithic)│     │  - synchronous calls      │   │
│  └─────────────┘     └────────────┬───────────────┘   │
│                                   │                   │
│  ┌─────────────┐     ┌────────────▼───────────────┐   │
│  │ Reasoning   │◄────│ Tool Registry              │   │
│  │ Parser      │     │  Manual registration       │   │
│  │ (unique     │     │  14 modules, ~25 tools     │   │
│  │  strength)  │     └────────────┬───────────────┘   │
│  └─────────────┘                  │                   │
│                      ┌────────────▼───────────────┐   │
│  ┌─────────────┐     │ ExecutionRouter            │   │
│  │ ToolCall    │     │  - Direct execution        │   │
│  │ Hooks       │     │  - SLURM offloading        │   │
│  │ (pre/post)  │     │  (unique strength)         │   │
│  └─────────────┘     └────────────────────────────┘   │
└──────────────────────────────────────────────────────┘
    │
    ▼
DesignResult (reasoning_trace + designed_sequence + tool_calls)
```

### Proposed agenticCRE Architecture (Post-Improvements)

```
User Query
    │
    ▼
┌──────────────────────────────────────────────────────────┐
│  AgenticCREClient (refactored)                           │
│                                                          │
│  ┌──────────────┐     ┌──────────────────────────────┐   │
│  │ Modular      │     │ ClaudeSDKClient              │   │
│  │ Prompt       │────▶│  (for Claude backend)        │   │
│  │ Builder      │     │                              │   │
│  │              │     │ LLMBackend                   │   │
│  │ Sections:    │     │  (for OpenAI/Ollama)         │   │
│  │ - identity   │     └──────────────┬───────────────┘   │
│  │ - decisions  │                    │                   │
│  │ - reasoning  │     ┌──────────────▼───────────────┐   │
│  │ - guardrails │     │ In-Process MCP Server        │   │
│  │ - knowledge  │     │  - SdkMcpTool wrappers       │   │
│  │ - synthesis  │     │  - SLURM-aware handlers      │   │
│  └──────────────┘     └──────────────┬───────────────┘   │
│                                      │                   │
│  ┌──────────────┐     ┌──────────────▼───────────────┐   │
│  │ Reasoning    │◄────│ Tool Registry                │   │
│  │ Parser       │     │  @registry.register()        │   │
│  │ + Trace      │     │  + requires_gpu, organism    │   │
│  └──────────────┘     └──────────────┬───────────────┘   │
│                                      │                   │
│  ┌──────────────┐     ┌──────────────▼───────────────┐   │
│  │ ToolCall     │     │ ExecutionRouter              │   │
│  │ Hooks        │     │  - Direct / SLURM routing    │   │
│  └──────────────┘     └──────────────────────────────┘   │
│                                                          │
│  ┌──────────────────────────────────────────────────┐    │
│  │ Interactive Terminal (new)                        │    │
│  │  - REPL with prompt_toolkit                      │    │
│  │  - /commands, @mentions, session persistence     │    │
│  └──────────────────────────────────────────────────┘    │
└──────────────────────────────────────────────────────────┘
    │
    ▼
DesignResult (reasoning_trace + designed_sequence + tool_calls + streaming)
```

---

## Part 5: Implementation Roadmap

### Phase 1: Foundation (Claude Agent SDK + MCP)

| Task | Files to Change | Depends On |
|------|----------------|------------|
| Add `claude-agent-sdk` dependency | `pyproject.toml` | -- |
| Create MCP server wrapper | `src/agenticcre/sdk/mcp_server.py` (new) | -- |
| Refactor client to use SDK | `src/agenticcre/sdk/client.py` | MCP server |
| Keep reasoning parser as post-processor | `src/agenticcre/sdk/reasoning.py` | Client refactor |
| Integrate SLURM routing in MCP handlers | `src/agenticcre/sdk/mcp_server.py` | MCP server |
| Update tests | `tests/` | All above |

### Phase 2: Tool Registration Modernization

| Task | Files to Change | Depends On |
|------|----------------|------------|
| Add `@registry.register()` decorator to `ToolRegistry` | `src/agenticcre/sdk/tools/registry.py` | -- |
| Convert tool modules to decorator pattern | All files in `src/agenticcre/sdk/tools/` | Registry update |
| Add `requires_gpu`, `organism`, `slurm_eligible` metadata | Registry + tool files | Registry update |
| Enforce `**kwargs` and `{"summary": ...}` return pattern | All tool functions | -- |

### Phase 3: UX Improvements

| Task | Files to Change | Depends On |
|------|----------------|------------|
| Add streaming support | `client.py`, `cli/main.py` | Phase 1 |
| Create interactive terminal | `src/agenticcre/cli/terminal.py` (new) | Phase 1 |
| Modularize system prompt | `src/agenticcre/sdk/prompts.py` | -- |
| Add config profiles | `configs/` + `src/agenticcre/cli/` | -- |

### Phase 4: Advanced Features (Optional)

| Task | Files to Change | Depends On |
|------|----------------|------------|
| Multi-agent orchestrator | `src/agenticcre/sdk/orchestrator.py` (new) | Phase 1 |
| Code execution sandbox | `src/agenticcre/sdk/sandbox.py` (new) | Phase 1 |
| Session persistence/resume | `src/agenticcre/sdk/session.py` (new) | Phase 3 |

---

## Appendix: Key File Mapping

| Concept | celltype-cli | agenticCRE |
|---------|-------------|------------|
| Agent loop | `src/ct/agent/runner.py` | `src/agenticcre/sdk/client.py` |
| MCP server | `src/ct/agent/mcp_server.py` | (not implemented) |
| Tool registry | `src/ct/tools/__init__.py` | `src/agenticcre/sdk/tools/registry.py` |
| System prompt | `src/ct/agent/system_prompt.py` | `src/agenticcre/sdk/prompts.py` |
| Domain knowledge | `src/ct/agent/knowledge.py` | (embedded in prompts.py) |
| Config | `src/ct/agent/config.py` | `src/agenticcre/llm/config.py` + YAML |
| LLM client | `src/ct/models/llm.py` | `src/agenticcre/llm/backends/` |
| Session | `src/ct/agent/session.py` | (minimal in client.py) |
| Sandbox | `src/ct/agent/sandbox.py` | (not implemented) |
| Multi-agent | `src/ct/agent/orchestrator.py` | `src/agenticcre/sdk/agent_definitions.py` (conceptual) |
| Interactive UI | `src/ct/ui/terminal.py` | `src/agenticcre/cli/main.py` (basic) |
| CLI entry | `src/ct/cli.py` | `src/agenticcre/cli/main.py` |
| Data loaders | `src/ct/data/loaders.py` | `src/agenticcre/data/` |
| Types | `src/ct/agent/types.py` | `src/agenticcre/sdk/result.py` |
| Reasoning | (implicit) | `src/agenticcre/sdk/reasoning.py` |
| SLURM execution | (not implemented) | `src/agenticcre/sdk/execution.py` |
| Hooks | (implicit in runner.py) | `src/agenticcre/sdk/client.py` (ToolCallHooks) |
