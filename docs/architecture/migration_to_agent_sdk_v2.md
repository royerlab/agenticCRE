# Migration to Claude Agent SDK v2: Revised Architecture Plan

## Why Full Migration? Novelty vs. Utility

A key concern: if we replace our custom agent loop with Claude Agent SDK, does agenticCRE become "just a Claude Code configuration"? Does it hurt the publication story?

**Short answer: No.** The novelty of agenticCRE is in the domain intelligence layer, not the agent loop infrastructure. Here's the full reasoning.

### Where the Novelty Lives

| Layer | Analogy | Novel? |
|---|---|---|
| Agent loop (message -> tool -> result -> repeat) | React framework | No — infrastructure |
| Domain tools (Decima, CODA, motif analysis) | Your app's business logic | **Yes** — domain contribution |
| Specialist decomposition (design/analysis/validation) | Your app's architecture | **Yes** — design contribution |
| Orchestration strategy (reasoning patterns, risk tiers) | Your app's decision logic | **Yes** — methodology contribution |
| Interactive design flow (what questions to ask, in what order) | Your app's UX | **Yes** — workflow contribution |
| Reasoning capture for reproducibility | Your app's logging/audit | **Yes** — scientific contribution |

Nobody publishes a paper about implementing an HTTP server. They publish about the system they built *on top of* it. The agent loop is infrastructure (like PyTorch); the domain-specific orchestration, tools, prompts, and reasoning patterns are the contribution.

### What's Genuinely Novel About AgenticCRE (Even with SDK)

1. **Domain-specific tool orchestration** — knowing that `decima_filter_tasks` must precede `decima_optimize`, that `similarity_optimize` is needed when you have a reference sequence, that `multi_init_optimize` is better for >3 targets. This knowledge doesn't exist anywhere else.

2. **Specialist agent architecture for CRE design** — the decomposition into design/analysis/validation specialists with organism-specific prompts. This is a methodological contribution.

3. **Tiered reasoning for scientific reproducibility** — the audit trail system where HIGH-risk tools require full reasoning, MEDIUM-risk require brief rationale, LOW-risk skip reasoning. This is designed for *papers*, not for coding.

4. **The tools themselves** — Decima integration, CODA/Malinois integration, SLURM-transparent GPU routing on HPC. These are engineering contributions.

5. **Interactive design methodology** — the structured way the agent elicits user preferences (sequence length, cell type, starting material) before designing. This is UX research applied to computational biology.

### The Perception Question

The concern is really about **framing**, not substance:

> **Weak framing**: "We built an agent using Claude Agent SDK..."
> - Reviewer: "So you configured Claude Code with some tools?"

> **Strong framing**: "We developed a multi-agent framework for CRE design featuring specialist agents for optimization, motif analysis, and validation, with domain-specific reasoning patterns and HPC-transparent GPU offloading..."
> - Reviewer: "That's a real system with clear contributions."

Both describe the same system. The paper should describe the domain architecture, not the plumbing.

### The Architecture Diagram for the Paper

```
┌─────────────────────────────────────────────────┐
│  AgenticCRE: Domain Intelligence Layer          │  ← OUR CONTRIBUTION
│  (specialists, prompts, tools, reasoning, QC)   │  (what we publish)
├─────────────────────────────────────────────────┤
│  Claude Agent SDK                               │  ← INFRASTRUCTURE
│  (agent loop, MCP, hooks, session management)   │  (what we cite)
└─────────────────────────────────────────────────┘
```

This is how every ML paper works:
- You don't reimplement PyTorch to publish a model — you cite PyTorch and focus on the model
- You don't reimplement scanpy to publish a single-cell analysis — you cite scanpy and focus on the biology

### Pros and Cons: Honest Assessment

**Full Migration to SDK:**

| Pros | Cons |
|---|---|
| Interactive UX (AskUserQuestion) makes it useful for wet-lab biologists | Harder to claim "we built an agent framework" |
| Native sub-agents actually implement specialist vision | Less control over exact agent loop behavior |
| ~3300 fewer lines to maintain = more time on domain features | Dependency on Anthropic's CLI being installed |
| Session persistence enables multi-day campaigns | |
| Multi-provider via `ANTHROPIC_BASE_URL` (Ollama, vLLM, Bedrock) — maintained upstream | |
| Better agent = better CRE designs = better paper | |

**Keep Custom Loop (Current):**

| Pros | Cons |
|---|---|
| Full control over every step | Maintaining 3300 lines of infrastructure that isn't the research contribution |
| Can claim "custom agentic framework" | No interactive UX (design() is fire-and-forget) |
| No dependency on Claude Code CLI | Sub-agents are prompt-described, not actually isolated |
| | No session persistence, no conversation resume |
| | Multi-provider support requires maintaining our own backends |

### What About Multi-Provider Support?

Initially flagged as a loss — **turns out it's not**. Claude Code (which the SDK spawns) natively supports custom LLM endpoints via `ANTHROPIC_BASE_URL`:

**Ollama on a local laptop** (Ollama v0.14.0+ implements the Anthropic Messages API):
```bash
export ANTHROPIC_BASE_URL=http://localhost:11434
export ANTHROPIC_AUTH_TOKEN=ollama
# AgenticCRE agent now uses local Ollama models
```

**HPC vLLM endpoint** (via LiteLLM proxy):
```bash
export ANTHROPIC_BASE_URL=http://sam.clusternet:4000  # LiteLLM in front of vLLM
```

**Cloud providers** (native support):
```bash
export CLAUDE_CODE_USE_BEDROCK=1   # AWS Bedrock
export CLAUDE_CODE_USE_VERTEX=1    # Google Vertex AI
```

This is arguably *better* than our current `llm/` backend abstraction: the compatibility is maintained upstream by Anthropic + Ollama + LiteLLM communities, rather than by us. We get multi-provider for free without maintaining `llm/backends/`, `llm/factory.py`, or `llm/config.py`.

**For the paper**: default to Claude (best tool-use support). For open-source users: document the `ANTHROPIC_BASE_URL` configuration. No custom code needed on our end.

### Bottom Line

The question isn't "custom loop vs SDK" — it's "where do you want to spend engineering hours?"

- **Maintaining infrastructure** (agent loop, LLM backends, message parsing) → doesn't help the paper
- **Building domain intelligence** (better tool descriptions, QC framework, specialist prompts, interactive workflows) → directly improves the paper

The SDK migration frees us to focus on what actually matters: making the agent design better CREs and enabling reproducible science.

---

## Executive Summary

**Previous recommendation (v1)**: Hybrid approach — keep our custom agent loop, bolt on SDK for parallelism.

**Revised recommendation (v2)**: **Full migration** — replace our custom agent loop entirely with Claude Agent SDK.

The v1 plan was written before fully understanding the SDK. The critical insight is:

> **The Claude Agent SDK spawns Claude Code as a subprocess.** Our tools become MCP servers. Our sub-agents become `AgentDefinition`s. Our agent loop becomes Claude Code's battle-tested loop. We stop maintaining infrastructure and focus purely on domain expertise.

**What we gain by migrating:**
- Interactive UX for free (AskUserQuestion, structured prompts, model switching)
- Native sub-agent orchestration (Task tool with specialist agents)
- Session persistence, file checkpointing, conversation forking
- Pre/Post hooks for reasoning capture, SLURM routing, cost tracking
- MCP ecosystem compatibility

**What we retire:**
- `client.py` agent loop (~1250 lines of custom loop code)
- `llm/` backend abstraction (SDK handles the LLM layer)
- Manual tool dispatching (SDK routes to MCP servers)
- Custom message accumulation (SDK streams typed messages)

**Estimated effort**: 2 weeks

---

## Design Principles

These principles guide every architectural decision:

### 1. Specialists Over Generalists

We prefer a group of specialist sub-agents, each equipped with specific context, skills, and background. This:
- **Saves context window**: Each specialist only sees tools and context relevant to its domain
- **Enables faster iteration**: Swap out one specialist without touching others
- **Improves reasoning quality**: Narrower scope = more focused tool selection

### 2. Tool-Description-Guided Decisions

The agent selects tools based on **rich descriptions in tool schemas**, not hard-coded routing. The system prompt provides reasoning patterns and risk tiers, but Claude makes the final call. Our infrastructure **observes and audits** decisions rather than **prescribes** them.

### 3. Interactive Design Sessions

The agent should feel like Claude Code for CRE design. It asks clarifying questions, presents options, confirms risky actions. Users are collaborators, not just prompt-senders.

---

## Architecture: Current vs. Proposed

### Current Architecture

```
User
  ↓
AgenticCREClient.design(goal)
  ↓
[Custom Agent Loop in client.py]
  ├── LLM Backend Abstraction (llm/)
  │     ├── Claude Backend
  │     ├── OpenAI Backend
  │     └── Ollama Backend
  ├── Tool Registry (registry.py)
  │     └── 18 tool modules
  ├── Execution Router (execution.py)
  │     ├── Direct execution
  │     └── SLURM offloading
  ├── Reasoning Parser (client.py)
  │     └── Extract [REASONING] blocks from text
  └── Result Accumulator
        └── DesignResult with scores, trace, tool calls
  ↓
DesignResult
```

**Problems:**
- We maintain ~1250 lines of agent loop code that duplicates what Claude Code does
- Multi-LLM backend abstraction (llm/) is clever but the SDK gives us Claude natively
- No interactive UX — `design()` is fire-and-forget
- Sub-agent delegation is prompt-described but not actually executed as sub-agents
- No session persistence, no conversation resume, no file checkpointing

### Proposed Architecture

```
User
  ↓
ClaudeSDKClient (interactive) or query() (batch)
  ↓
[Claude Code Agent Loop] ← battle-tested, we don't maintain this
  ├── Built-in Tools
  │     ├── AskUserQuestion ← interactive design sessions
  │     ├── Task ← native sub-agent delegation
  │     ├── Read/Write/Bash ← file ops if needed
  │     └── WebSearch/WebFetch ← literature lookup
  │
  ├── MCP Servers (in-process, our domain tools)
  │     ├── prediction-server
  │     │     ├── decima_predict
  │     │     ├── decima_list_celltypes
  │     │     ├── decima_filter_tasks
  │     │     ├── coda_predict
  │     │     └── coda_list_celltypes
  │     ├── optimization-server
  │     │     ├── decima_optimize      ← SLURM routing inside
  │     │     ├── similarity_optimize  ← SLURM routing inside
  │     │     ├── multi_init_optimize  ← SLURM routing inside
  │     │     ├── coda_optimize
  │     │     └── ledidi_edit
  │     ├── analysis-server
  │     │     ├── jaspar_scan
  │     │     ├── motif_validate
  │     │     ├── tfmodisco_discover
  │     │     └── polygraph_score
  │     └── discovery-server
  │           ├── atlas_search
  │           ├── atac_peaks_near_tss
  │           ├── de_analysis
  │           └── promoter_extract
  │
  ├── Specialist Agents (AgentDefinition)
  │     ├── design-specialist
  │     │     Tools: prediction-server + optimization-server
  │     │     Prompt: optimization expert, reasoning patterns
  │     ├── analysis-specialist
  │     │     Tools: analysis-server + prediction-server
  │     │     Prompt: motif/TF biology expert
  │     └── validation-specialist
  │           Tools: prediction-server + analysis-server
  │           Prompt: QC expert, publication-readiness
  │
  └── Hooks
        ├── PreToolUse → reasoning capture, SLURM pre-check
        ├── PostToolUse → result extraction, trace update
        ├── SubagentStart → delegation logging
        └── SubagentStop → specialist result aggregation
  ↓
Message Stream → DesignResult (assembled from stream)
```

---

## What Maps Where

| Current Component | Proposed Replacement | Status |
|---|---|---|
| `client.py` agent loop | Claude Code's loop (via SDK) | **Retire** |
| `llm/` backend abstraction | SDK handles LLM natively | **Retire** |
| `registry.py` tool dispatch | MCP server routing | **Retire** |
| `execution.py` SLURM router | Inside MCP tool handlers | **Preserve** (moved) |
| `prompts.py` system prompts | `ClaudeAgentOptions.system_prompt` | **Preserve** (reuse) |
| `agent_definitions.py` agents | `AgentDefinition` in SDK | **Preserve** (adapt) |
| `result.py` types | **Preserve** (build from stream) | **Preserve** |
| `client.py` ReasoningParser | SDK hooks + stream parsing | **Adapt** |
| `client.py` ReasoningLogger | SDK hooks | **Adapt** |
| Tool modules (18) | MCP `@tool` wrappers around existing functions | **Wrap** |

---

## Phase 1: MCP Server Conversion (3-4 days)

Convert tool modules to in-process MCP servers. The existing tool functions stay unchanged — we add a thin MCP wrapper layer.

### Directory Structure

```
src/agenticcre/mcp/
├── __init__.py
├── prediction_server.py    # decima_predict, decima_filter, coda_predict, etc.
├── optimization_server.py  # decima_optimize, similarity_optimize, etc.
├── analysis_server.py      # jaspar_scan, motif_validate, etc.
├── discovery_server.py     # atlas_search, de_analysis, etc.
└── slurm_wrapper.py        # SLURM routing utility for GPU tools
```

### Conversion Pattern

```python
# src/agenticcre/mcp/prediction_server.py
from claude_agent_sdk import tool, create_sdk_mcp_server
from agenticcre.sdk.tools.decima_tools import decima_predict, decima_filter_tasks
from agenticcre.sdk.tools.coda_tools import coda_predict, coda_list_celltypes
import json

@tool(
    "decima_predict",
    "Predict regulatory activity of a DNA sequence across 304 zebrafish cell types. "
    "Returns per-cell-type scores (0-1) where higher = more active. "
    "Use this FIRST to assess a sequence before optimization. "
    "Input: 500bp DNA sequence. Output: mean activity, top cell types, full predictions.",
    {
        "sequence": str,
        "cargo_seq": str,  # Optional: reporter/cargo sequence
    },
)
async def decima_predict_mcp(args: dict) -> dict:
    result = decima_predict(
        sequence=args["sequence"],
        cargo_seq=args.get("cargo_seq", ""),
    )
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}


@tool(
    "decima_filter_tasks",
    "Filter the 304 zebrafish cell types to find task indices matching a query. "
    "Use this when the user mentions a cell type by name (e.g., 'muscle', 'hepatocyte'). "
    "Returns matching task names and their indices for use in optimization tools.",
    {
        "query": str,
        "top_n": int,
    },
)
async def decima_filter_tasks_mcp(args: dict) -> dict:
    result = decima_filter_tasks(
        query=args["query"],
        top_n=args.get("top_n", 10),
    )
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}


# ... more tools ...

prediction_server = create_sdk_mcp_server(
    name="prediction",
    version="1.0.0",
    tools=[
        decima_predict_mcp,
        decima_filter_tasks_mcp,
        decima_list_celltypes_mcp,
        coda_predict_mcp,
        coda_list_celltypes_mcp,
    ],
)
```

### SLURM Routing Inside MCP Tools

GPU tools wrap the existing `ExecutionRouter`:

```python
# src/agenticcre/mcp/slurm_wrapper.py
from agenticcre.sdk.execution import ExecutionRouter, ExecutionMode

_router = None

def get_router() -> ExecutionRouter:
    global _router
    if _router is None:
        _router = ExecutionRouter(mode=ExecutionMode.AUTO)
    return _router

def execute_with_slurm(tool_name: str, tool_input: dict) -> dict:
    """Route through SLURM if on login node, else run directly."""
    router = get_router()
    return router.execute(tool_name, tool_input)
```

```python
# src/agenticcre/mcp/optimization_server.py
from agenticcre.mcp.slurm_wrapper import execute_with_slurm

@tool(
    "decima_optimize",
    "Optimize a DNA sequence for cell-type-specific regulatory activity using "
    "directed evolution. Mutates the sequence over N iterations to maximize "
    "activity in target cell types while minimizing background. "
    "This is a GPU-intensive operation (auto-routed to SLURM on login nodes). "
    "Input: sequence, target tasks, iterations. Output: optimized sequence + scores.",
    {
        "sequence": str,
        "target_tasks": list,
        "n_iterations": int,
        "mutation_rate": float,
    },
)
async def decima_optimize_mcp(args: dict) -> dict:
    # ExecutionRouter handles SLURM vs. direct automatically
    result = execute_with_slurm("decima_optimize", args)
    return {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}
```

### Key Design Decision: Tool Descriptions Are the Decision Tree

Tool descriptions are the primary mechanism Claude uses to decide which tool to call. We front-load domain knowledge into descriptions:

```python
# BAD: generic description
@tool("decima_optimize", "Optimize a sequence", {...})

# GOOD: rich description that guides tool selection
@tool(
    "decima_optimize",
    "Optimize a DNA sequence for cell-type-specific regulatory activity using "
    "directed evolution. Mutates the sequence over N iterations to maximize "
    "activity in target cell types while minimizing background.\n\n"
    "WHEN TO USE: You have a starting sequence and want to optimize for 1-3 "
    "target cell types. For >3 targets or when you need diversity, use "
    "multi_init_optimize instead. For preserving similarity to a reference, "
    "use similarity_optimize.\n\n"
    "RISK: HIGH — GPU-intensive, 5-30 min per run.\n"
    "PREREQUISITE: Call decima_filter_tasks first to get target task indices.",
    {...},
)
```

This replaces the old `TOOL_SELECTION_DECISION_TREE` prompt with tool-embedded guidance.

---

## Phase 2: Specialist Agent Definitions (2-3 days)

### Agent Architecture

```
Orchestrator (main Claude Code instance)
├── Understands the user's goal
├── Asks clarifying questions (AskUserQuestion)
├── Delegates to specialists (Task tool)
├── Synthesizes results
│
├── design-specialist (AgentDefinition)
│     Context: optimization techniques, directed evolution
│     Tools: prediction + optimization MCP servers
│     Model: opus (complex reasoning) or sonnet (fast iteration)
│
├── analysis-specialist (AgentDefinition)
│     Context: motif biology, TF binding, regulatory grammar
│     Tools: analysis + prediction MCP servers
│     Model: sonnet (balanced)
│
└── validation-specialist (AgentDefinition)
      Context: QC criteria, publication standards, experimental readiness
      Tools: prediction + analysis MCP servers
      Model: sonnet (balanced)
```

### Implementation

```python
# src/agenticcre/agents.py
from claude_agent_sdk import AgentDefinition
from agenticcre.sdk.prompts import (
    ORGANISM_CONTEXT,
    TOOL_RISK_CLASSIFICATION,
    TIERED_REASONING_REQUIREMENTS,
)

def get_design_specialist(organism: str = "zebrafish") -> AgentDefinition:
    return AgentDefinition(
        description=(
            "Sequence optimization specialist. Delegates to this agent when the "
            "task involves designing, optimizing, or editing DNA sequences for "
            "cell-type-specific regulatory activity. Handles directed evolution, "
            "similarity-constrained optimization, and multi-seed campaigns."
        ),
        prompt=f"""You are a CRE design specialist for {organism}.

{ORGANISM_CONTEXT[organism]}

## Your Expertise
- Directed evolution of regulatory sequences
- Cell-type-specific enhancer/promoter optimization
- Sequence design with similarity constraints
- Multi-initialization optimization campaigns

## Workflow
1. Identify target cell types (use decima_filter_tasks or coda_list_celltypes)
2. If user has a starting sequence: predict baseline (decima_predict/coda_predict)
3. Select optimization strategy based on constraints
4. Run optimization, report results with scores

## Tool Selection Guidance
{TIERED_REASONING_REQUIREMENTS}

## Risk Classification
{TOOL_RISK_CLASSIFICATION}

Always explain your reasoning before calling high-risk tools.
Report final scores as a comparison table: before vs. after optimization.
""",
        tools=[
            "mcp__prediction__decima_predict",
            "mcp__prediction__decima_filter_tasks",
            "mcp__prediction__decima_list_celltypes",
            "mcp__prediction__coda_predict",
            "mcp__prediction__coda_list_celltypes",
            "mcp__optimization__decima_optimize",
            "mcp__optimization__similarity_optimize",
            "mcp__optimization__multi_init_optimize",
            "mcp__optimization__coda_optimize",
            "mcp__optimization__ledidi_edit",
        ],
        model="sonnet",  # Fast iteration; switch to "opus" for complex multi-step
    )


def get_analysis_specialist(organism: str = "zebrafish") -> AgentDefinition:
    return AgentDefinition(
        description=(
            "Motif and regulatory analysis specialist. Delegates to this agent "
            "when the task involves understanding what transcription factors bind "
            "a sequence, scanning for motifs, validating biological plausibility, "
            "or interpreting regulatory grammar."
        ),
        prompt=f"""You are a regulatory analysis specialist for {organism}.

{ORGANISM_CONTEXT[organism]}

## Your Expertise
- Transcription factor binding site analysis (JASPAR motif scanning)
- De novo motif discovery (TF-MoDISco)
- Motif preservation validation
- Regulatory grammar interpretation

## Workflow
1. Scan for known TF motifs (jaspar_scan)
2. If the sequence was optimized: validate key motifs are preserved (motif_validate)
3. For de novo discovery: run TF-MoDISco on attribution data
4. Interpret findings in biological context

Always connect motif findings to known biology of the target cell type.
""",
        tools=[
            "mcp__analysis__jaspar_scan",
            "mcp__analysis__motif_validate",
            "mcp__analysis__tfmodisco_discover",
            "mcp__analysis__polygraph_score",
            "mcp__prediction__decima_predict",
            "mcp__prediction__coda_predict",
        ],
        model="sonnet",
    )


def get_validation_specialist(organism: str = "zebrafish") -> AgentDefinition:
    return AgentDefinition(
        description=(
            "Quality control and validation specialist. Delegates to this agent "
            "when you need to assess whether a designed sequence is ready for "
            "experimental testing or publication. Checks expression levels, "
            "specificity, motif integrity, and sequence naturalness."
        ),
        prompt=f"""You are a QC and validation specialist for {organism}.

{ORGANISM_CONTEXT[organism]}

## Your Expertise
- Expression level validation across cell types
- Specificity scoring (target vs. background)
- Motif integrity checks (key TFs preserved)
- Sequence naturalness (Polygraph scoring)
- Publication-readiness assessment

## QC Criteria
| Metric | Pass | Marginal | Fail |
|--------|------|----------|------|
| Target activity | > 0.7 | 0.4-0.7 | < 0.4 |
| Specificity gap | > 0.3 | 0.1-0.3 | < 0.1 |
| Polygraph naturalness | > 0.5 | 0.3-0.5 | < 0.3 |
| Key motifs preserved | All | Most | Missing critical |

## Workflow
1. Predict activity across all cell types
2. Calculate specificity metrics
3. Scan for expected motifs
4. Score naturalness
5. Produce pass/fail verdict with detailed rationale

Be conservative. Flag any concerns even if the sequence passes numeric thresholds.
""",
        tools=[
            "mcp__prediction__decima_predict",
            "mcp__prediction__decima_filter_tasks",
            "mcp__prediction__coda_predict",
            "mcp__analysis__jaspar_scan",
            "mcp__analysis__motif_validate",
            "mcp__analysis__polygraph_score",
        ],
        model="sonnet",
    )
```

### Orchestrator System Prompt

The orchestrator (main agent) doesn't call domain tools directly. It understands the user's intent, asks clarifying questions, delegates to specialists, and synthesizes.

```python
def get_orchestrator_prompt(organism: str = "zebrafish") -> str:
    return f"""You are AgenticCRE, an AI assistant for designing cis-regulatory elements (CREs) —
enhancers and promoters that drive gene expression in specific cell types.

## Organism: {organism}
{ORGANISM_CONTEXT[organism]}

## How You Work

You coordinate a team of specialist agents:

- **design-specialist**: Optimizes DNA sequences for cell-type specificity
- **analysis-specialist**: Analyzes motifs, TF binding, regulatory grammar
- **validation-specialist**: QC checks for experimental/publication readiness

## Your Role as Orchestrator

1. **Understand the goal**: Ask clarifying questions before starting.
   - What cell type(s) does the user want to target?
   - Do they have a starting sequence, or is this de novo?
   - What's the intended use (experiment, publication, exploration)?
   - Any constraints (sequence length, GC content, avoid certain motifs)?

2. **Plan the workflow**: Based on the goal, decide which specialists to involve.
   - Simple optimization → design-specialist only
   - Design + interpretation → design-specialist → analysis-specialist
   - Publication-ready → design-specialist → validation-specialist → analysis-specialist

3. **Delegate**: Use the Task tool to send work to specialists.
   - Give clear, specific instructions
   - Include relevant context from the user's answers

4. **Synthesize**: Combine specialist results into a clear summary.
   - Before/after comparison tables
   - Key findings from motif analysis
   - QC verdict from validation

## Important Rules

- ALWAYS ask the user at least one clarifying question before starting work.
  Use AskUserQuestion to present structured choices.
- NEVER fabricate sequences or scores.
- If a specialist reports an error, explain it to the user and suggest alternatives.
- For multi-step workflows, update the user on progress between steps.
"""
```

---

## Phase 3: Interactive Client (2-3 days)

### The Core Client

```python
# src/agenticcre/agent.py
"""
AgenticCRE Agent — Claude Agent SDK-based client for CRE design.

Usage:
    # Interactive session
    async with AgenticCREAgent(organism="zebrafish") as agent:
        await agent.start("Design a muscle-specific enhancer")
        async for message in agent.stream():
            handle_message(message)
        # User can send follow-ups
        await agent.followup("Can you also check the motif content?")
        async for message in agent.stream():
            handle_message(message)

    # Batch mode (fire-and-forget)
    result = await AgenticCREAgent.run("Design a muscle-specific enhancer")
"""

from claude_agent_sdk import (
    ClaudeSDKClient,
    ClaudeAgentOptions,
    HookMatcher,
    query,
    AssistantMessage,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
    ToolResultBlock,
    ThinkingBlock,
)
from agenticcre.agents import (
    get_design_specialist,
    get_analysis_specialist,
    get_validation_specialist,
    get_orchestrator_prompt,
)
from agenticcre.mcp.prediction_server import prediction_server
from agenticcre.mcp.optimization_server import optimization_server
from agenticcre.mcp.analysis_server import analysis_server
from agenticcre.mcp.discovery_server import discovery_server
from agenticcre.hooks import ReasoningCaptureHooks


class AgenticCREAgent:
    """Interactive CRE design agent powered by Claude Agent SDK."""

    def __init__(
        self,
        organism: str = "zebrafish",
        model: str = "claude-sonnet-4-5",
        verbose: bool = True,
    ):
        self.organism = organism
        self.model = model
        self.verbose = verbose
        self.reasoning_hooks = ReasoningCaptureHooks()

        self._options = ClaudeAgentOptions(
            system_prompt=get_orchestrator_prompt(organism),
            model=model,
            permission_mode="bypassPermissions",  # Tools are our MCP servers, safe

            # Domain tools as in-process MCP servers
            mcp_servers={
                "prediction": prediction_server,
                "optimization": optimization_server,
                "analysis": analysis_server,
                "discovery": discovery_server,
            },

            # Tools the orchestrator can use
            allowed_tools=[
                # Built-in interactive tools
                "AskUserQuestion",
                "Task",  # For delegating to specialists

                # All MCP tools (specialists will use subsets)
                "mcp__prediction__*",
                "mcp__optimization__*",
                "mcp__analysis__*",
                "mcp__discovery__*",
            ],

            # Specialist agents
            agents={
                "design-specialist": get_design_specialist(organism),
                "analysis-specialist": get_analysis_specialist(organism),
                "validation-specialist": get_validation_specialist(organism),
            },

            # Hooks for reasoning capture and logging
            hooks={
                "PreToolUse": [
                    HookMatcher(
                        matcher=None,  # Match all tools
                        hooks=[self.reasoning_hooks.pre_tool_use],
                    ),
                ],
                "PostToolUse": [
                    HookMatcher(
                        matcher=None,
                        hooks=[self.reasoning_hooks.post_tool_use],
                    ),
                ],
                "SubagentStart": [
                    HookMatcher(
                        matcher=None,
                        hooks=[self.reasoning_hooks.on_subagent_start],
                    ),
                ],
                "SubagentStop": [
                    HookMatcher(
                        matcher=None,
                        hooks=[self.reasoning_hooks.on_subagent_stop],
                    ),
                ],
            },

            # Enable extended thinking for complex reasoning
            thinking={"type": "enabled", "budget_tokens": 10000},

            # Safety limits
            max_turns=50,
        )

        self._client = None

    async def __aenter__(self):
        self._client = ClaudeSDKClient(self._options)
        await self._client.connect()
        return self

    async def __aexit__(self, *args):
        if self._client:
            await self._client.close()

    async def start(self, goal: str):
        """Send initial design goal."""
        await self._client.query(goal)

    async def followup(self, message: str):
        """Send follow-up message in same session."""
        await self._client.query(message)

    async def stream(self):
        """Stream responses from the agent."""
        async for message in self._client.receive_response():
            if self.verbose:
                self._print_message(message)
            yield message

    def get_reasoning_trace(self):
        """Get the accumulated reasoning trace."""
        return self.reasoning_hooks.get_trace()

    @staticmethod
    async def run(goal: str, organism: str = "zebrafish", **kwargs) -> dict:
        """Batch mode: run to completion and return final result."""
        agent_options = AgenticCREAgent(organism=organism, **kwargs)
        result = {}
        async for message in query(prompt=goal, options=agent_options._options):
            if isinstance(message, ResultMessage):
                result["cost"] = message.total_cost_usd
                result["turns"] = message.num_turns
                result["duration_ms"] = message.duration_ms
            elif isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        result["final_text"] = block.text
        return result

    def _print_message(self, message):
        """Pretty-print a message for verbose mode."""
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    print(block.text)
                elif isinstance(block, ThinkingBlock):
                    print(f"[thinking] {block.thinking[:100]}...")
                elif isinstance(block, ToolUseBlock):
                    print(f"[tool] {block.name}({json.dumps(block.input)[:80]}...)")
        elif isinstance(message, ResultMessage):
            print(f"\n--- Done ({message.num_turns} turns, ${message.total_cost_usd:.4f}) ---")
```

### Interactive UX Flow

Here's what a design session looks like with the new architecture:

```
User: "Design an enhancer for zebrafish muscle cells"

Orchestrator (via AskUserQuestion):
┌─────────────────────────────────────────────┐
│ Before I start, a few questions:            │
│                                             │
│ 1. Starting sequence?                       │
│    ○ I have a sequence to optimize          │
│    ○ Start from scratch (de novo)           │
│    ○ Use a known muscle enhancer as seed    │
│                                             │
│ 2. Sequence length preference?              │
│    ○ 200bp (MPRA-compatible)                │
│    ○ 500bp (standard)                       │
│    ○ Custom                                 │
│                                             │
│ 3. What's this for?                         │
│    ○ Quick exploration                      │
│    ○ Experimental testing (need QC)         │
│    ○ Publication (full validation)          │
└─────────────────────────────────────────────┘

User selects: "Start from scratch", "500bp", "Experimental testing"

Orchestrator:
  "Starting de novo design for muscle-specific 500bp enhancer.
   I'll run this through design and validation."

  [delegates to design-specialist via Task tool]

Design Specialist:
  1. decima_filter_tasks("muscle") → finds adaxial_cell, fast_muscle, etc.
  2. decima_optimize(random_seed, target_tasks=[12, 45, 78], n_iterations=200)
  3. decima_predict(optimized_sequence) → reports scores

  Returns: optimized sequence + scores to orchestrator

Orchestrator:
  [delegates to validation-specialist via Task tool]

Validation Specialist:
  1. decima_predict(sequence) → full cell-type profile
  2. jaspar_scan(sequence) → finds MyoD, Myogenin motifs
  3. polygraph_score(sequence) → naturalness check
  4. Returns: QC verdict (PASS/MARGINAL/FAIL with details)

Orchestrator:
  "Here's your designed muscle enhancer:

   Sequence: ATCG...GCTA (500bp)

   | Metric | Value | Verdict |
   |--------|-------|---------|
   | Muscle activity | 0.82 | PASS |
   | Background | 0.15 | PASS |
   | Specificity | 0.67 | PASS |
   | Key motifs | MyoD, Myogenin | PASS |
   | Naturalness | 0.61 | PASS |

   Want me to run motif analysis for more detail?"
```

---

## Phase 4: Reasoning Capture via Hooks (2 days)

### Hook Implementation

```python
# src/agenticcre/hooks.py
from agenticcre.sdk.result import (
    ReasoningStep,
    ReasoningTrace,
    DeviationRecord,
    TaskCategory,
    Confidence,
)
from agenticcre.sdk.prompts import TOOL_RISK_CLASSIFICATION
import json, time
from datetime import datetime


class ReasoningCaptureHooks:
    """SDK hooks that capture reasoning trace from agent execution."""

    def __init__(self):
        self.trace = ReasoningTrace(
            session_id="",
            goal="",
            steps=[],
            start_time=datetime.now().isoformat(),
            end_time=None,
            metadata={},
        )
        self._step_number = 0
        self._pending_steps = {}  # tool_use_id → ReasoningStep
        self._tool_start_times = {}  # tool_use_id → timestamp

    async def pre_tool_use(self, input_data, tool_use_id, context):
        """Called before every tool execution. Log intent."""
        tool_name = input_data.get("tool_name", "")
        tool_input = input_data.get("tool_input", {})

        self._step_number += 1
        self._tool_start_times[tool_use_id] = time.time()

        # Determine risk tier
        risk_tier = "LOW"
        for tier, tools in TOOL_RISK_CLASSIFICATION.items():
            if tool_name.replace("mcp__prediction__", "").replace(
                "mcp__optimization__", ""
            ).replace("mcp__analysis__", "").replace(
                "mcp__discovery__", ""
            ) in tools:
                risk_tier = tier
                break

        step = ReasoningStep(
            step_number=self._step_number,
            task_category=self._infer_category(tool_name),
            specific_goal=f"Execute {tool_name}",
            chosen_tool=tool_name,
            tool_rationale="",  # Filled from assistant text if available
            alternatives_considered=[],
            confidence=Confidence.MEDIUM,
            success_criteria="",
            fallback_plan="",
            is_deviation=False,
            deviation=None,
            outcome="pending",
            outcome_details="",
            timestamp=datetime.now().isoformat(),
            risk_tier=risk_tier,
        )

        self._pending_steps[tool_use_id] = step
        return {}  # Don't modify tool execution

    async def post_tool_use(self, input_data, tool_use_id, context):
        """Called after tool execution. Record outcome."""
        tool_response = input_data.get("tool_response", "")
        is_error = "error" in str(tool_response).lower() if tool_response else False

        if tool_use_id in self._pending_steps:
            step = self._pending_steps.pop(tool_use_id)
            duration = time.time() - self._tool_start_times.pop(tool_use_id, time.time())

            step.outcome = "failure" if is_error else "success"
            step.outcome_details = (
                f"Completed in {duration:.1f}s"
                if not is_error
                else f"Error after {duration:.1f}s"
            )

            self.trace.steps.append(step)

        return {}

    async def on_subagent_start(self, input_data, tool_use_id, context):
        """Track when orchestrator delegates to a specialist."""
        self.trace.metadata.setdefault("delegations", []).append({
            "agent": input_data.get("agent_name", "unknown"),
            "started": datetime.now().isoformat(),
        })
        return {}

    async def on_subagent_stop(self, input_data, tool_use_id, context):
        """Track when specialist completes."""
        delegations = self.trace.metadata.get("delegations", [])
        if delegations:
            delegations[-1]["completed"] = datetime.now().isoformat()
        return {}

    def get_trace(self) -> ReasoningTrace:
        self.trace.end_time = datetime.now().isoformat()
        return self.trace

    @staticmethod
    def _infer_category(tool_name: str) -> TaskCategory:
        if "optimize" in tool_name or "edit" in tool_name:
            return TaskCategory.DESIGN
        elif "scan" in tool_name or "motif" in tool_name or "modisco" in tool_name:
            return TaskCategory.ANALYSIS
        elif "predict" in tool_name or "polygraph" in tool_name:
            return TaskCategory.VALIDATION
        elif "atlas" in tool_name or "atac" in tool_name or "de_" in tool_name:
            return TaskCategory.DISCOVERY
        return TaskCategory.EXPLORATION
```

### What We Gain Over Current Reasoning Capture

| Aspect | Current (custom loop) | Proposed (SDK hooks) |
|---|---|---|
| Tool call timing | Manual timestamp tracking | Automatic via pre/post hooks |
| Sub-agent tracking | Not possible (prompt-based delegation) | Native via SubagentStart/Stop hooks |
| Conversation text | We parse it ourselves | Available via message stream |
| Extended thinking | Not captured | ThinkingBlock in message stream |
| Cost tracking | Manual token counting | ResultMessage.total_cost_usd |
| Session persistence | Manual file logging | Built-in session storage |

---

## Phase 5: Integration & Testing (3-4 days)

### Test Strategy

```
tests/
├── unit/
│   ├── test_mcp_prediction.py    # MCP tool wrappers return correct format
│   ├── test_mcp_optimization.py  # SLURM routing works inside MCP
│   ├── test_mcp_analysis.py
│   ├── test_agents.py            # AgentDefinition construction
│   └── test_hooks.py             # Reasoning hooks capture correctly
├── integration/
│   ├── test_agent_interactive.py # ClaudeSDKClient flow with mock MCP
│   ├── test_agent_batch.py       # query() flow with mock MCP
│   └── test_slurm_routing.py    # SLURM integration in MCP tools
└── e2e/
    └── test_full_design.py       # Full design workflow on GPU node
```

### Migration Checklist

- [ ] MCP servers created for all 18 tools
- [ ] SLURM routing preserved inside optimization MCP tools
- [ ] Tool descriptions include selection guidance (when-to-use, prerequisites)
- [ ] Three specialist AgentDefinitions tested
- [ ] Orchestrator prompt enables AskUserQuestion usage
- [ ] ReasoningCaptureHooks produce valid ReasoningTrace
- [ ] Interactive mode works (ClaudeSDKClient)
- [ ] Batch mode works (query())
- [ ] Unit tests pass (mock MCP, no GPU)
- [ ] Integration tests pass (mock MCP, real SDK)
- [ ] E2E test passes on compute node

---

## What Gets Retired

### Files to Delete

| File | Lines | Reason |
|---|---|---|
| `src/agenticcre/sdk/client.py` | 1250 | Replaced by Claude Code's agent loop |
| `src/agenticcre/llm/__init__.py` | ~50 | SDK handles LLM |
| `src/agenticcre/llm/backend.py` | ~100 | SDK handles LLM |
| `src/agenticcre/llm/factory.py` | ~300 | SDK handles LLM |
| `src/agenticcre/llm/types.py` | ~260 | SDK has its own types |
| `src/agenticcre/llm/config.py` | ~200 | SDK handles model config |
| `src/agenticcre/llm/backends/` | ~600 | SDK handles backends |
| `src/agenticcre/sdk/tools/registry.py` | ~540 | MCP server replaces registry |

**Total retired**: ~3300 lines of infrastructure code we no longer maintain.

### Files to Keep (Adapted)

| File | Adaptation |
|---|---|
| `result.py` | Keep ReasoningStep, ReasoningTrace, DesignResult (built from stream) |
| `prompts.py` | Keep ORGANISM_CONTEXT, TOOL_RISK_CLASSIFICATION, reasoning patterns |
| `agent_definitions.py` | Adapt to AgentDefinition format |
| `execution.py` | Keep SLURM routing, used inside MCP tool handlers |
| All tool modules in `tools/` | Keep core functions, add MCP wrappers |

### Files to Create

| File | Purpose |
|---|---|
| `src/agenticcre/mcp/prediction_server.py` | MCP wrappers for prediction tools |
| `src/agenticcre/mcp/optimization_server.py` | MCP wrappers for optimization tools |
| `src/agenticcre/mcp/analysis_server.py` | MCP wrappers for analysis tools |
| `src/agenticcre/mcp/discovery_server.py` | MCP wrappers for discovery tools |
| `src/agenticcre/mcp/slurm_wrapper.py` | SLURM routing utility |
| `src/agenticcre/agents.py` | AgentDefinition constructors |
| `src/agenticcre/agent.py` | AgenticCREAgent (main client) |
| `src/agenticcre/hooks.py` | SDK hooks for reasoning capture |

---

## Decision Matrix (Revised)

| Factor | Full Migration (v2) | Hybrid (v1) | Stay Current |
|---|---|---|---|
| **Lines maintained** | ~500 new | ~1500 new + 3300 old | 6000+ existing |
| **Interactive UX** | Native (AskUserQuestion) | Not available | Not available |
| **Sub-agents** | Native (Task + AgentDefinition) | Partial | Prompt-only |
| **SLURM** | Inside MCP handlers (preserved) | Preserved | Preserved |
| **Reasoning capture** | Hooks + ThinkingBlock + stream | Current + some hooks | Current |
| **Session persistence** | Native | Available | Not available |
| **Context window savings** | Real (specialists have scoped tools) | None | None |
| **Model switching** | `set_model()` mid-session + `ANTHROPIC_BASE_URL` for Ollama/vLLM | Not available | Custom multi-backend (maintained by us) |
| **Testing** | Easier (mock MCP servers) | Complex | Complex |
| **Risk** | Medium (2 weeks) | Low (1 week) | None |
| **Long-term maintenance** | Low (SDK handles infrastructure) | High (two systems) | Medium |

---

## Open Questions

1. **Extended thinking vs. structured reasoning blocks**: Should we use Claude's native `ThinkingBlock` for reasoning capture instead of our custom `[REASONING]` format? Thinking blocks are more reliable but less structured.

2. **Orchestrator tool access**: Should the orchestrator have direct access to lightweight tools (list_celltypes, filter_tasks), or force everything through specialists? Direct access is faster for simple lookups but blurs the specialist boundary.

3. **Model selection per specialist**: Should design-specialist use opus (for complex multi-step optimization reasoning) while analysis/validation use sonnet? Or keep all at sonnet for cost control?

4. **Backward compatibility**: Do we need to keep `AgenticCREClient` working alongside `AgenticCREAgent` during transition, or is a clean break acceptable?

---

## Timeline

| Week | Phase | Deliverable |
|---|---|---|
| Week 1, Mon-Thu | Phase 1: MCP Servers | 4 MCP servers wrapping all 18 tools |
| Week 1, Fri | Phase 2: Agents (start) | 3 AgentDefinitions + orchestrator prompt |
| Week 2, Mon-Tue | Phase 2: Agents (finish) + Phase 3: Client | AgenticCREAgent + interactive flow |
| Week 2, Wed | Phase 4: Hooks | ReasoningCaptureHooks wired in |
| Week 2, Thu-Fri | Phase 5: Testing | Unit + integration tests passing |
