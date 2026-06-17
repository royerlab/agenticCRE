# Agent Architectures: Comparative Review of Scientific Agents

**Date**: 2026-05-08
**Scope**: 4 published scientific agents reviewed in depth — focus on sub-agent spawning, workflow orchestration, tool management, state, and architectural caveats.

---

## Executive Summary (1-page TL;DR)

**The big picture**: The 4 agents reviewed represent **four fundamentally different architectural philosophies**, not minor variations on a theme. The choice of architecture has more to do with what your problem looks like than which is "best".

### Architecture Spectrum

```
       Single LLM                    True multi-agent
       monolithic                    cooperative
       <---------------------------------------------->
        paper-qa     CellVoyager   SpatialAgent   Virtual Lab
       (RAG agent)   (2-stage    (LangGraph     (separate OpenAI
                     pipeline)   plan-act)      Assistants)
```

### Side-by-Side Comparison

| Aspect | CellVoyager | paper-qa | SpatialAgent | Virtual Lab |
|--------|------------|----------|--------------|-------------|
| **Architecture** | 2-stage pipeline | Monolithic ReAct | LangGraph state machine | Multi-agent meetings |
| **Sub-agents** | Role modes (gen/critic/refine) | None — tool composition | Subagents-as-tools (multi-pass) | True separate Assistants |
| **Framework** | claude-agent-sdk + custom | aviary / ldp / fhaviary | LangGraph + custom | OpenAI Assistants API (raw) |
| **Tool execution** | Jupyter kernel (MCP) | Aviary tool wrapping | Python REPL (direct injection) | None (PubMed only; text artifacts) |
| **State** | Notebook cells + kernel | EnvironmentState (Pydantic) | observation_log.jsonl + LangGraph | Shared OpenAI thread |
| **Communication** | Sequential function returns | Tool messages (aviary) | Internal multi-pass (LLM judges figures) | Sequential turn-taking, single thread |
| **Parallel?** | No | No (concurrency=False) | No | Yes (5 parallel meetings, then merge) |
| **Termination** | max_iterations / convergence | Complete tool / max_timesteps / timeout | Routing function (plan/act/end) | Fixed num_rounds |
| **LLM provider** | Multi (litellm) | Multi (LiteLLM) | Multi (Claude/GPT/Gemini/Bedrock) | OpenAI only |

### What's Most Applicable to AgenticCRE

✅ **Highly applicable** (recommend adopting):

1. **Subagents-as-tools pattern (SpatialAgent)** — multi-pass subagents (e.g., a "verification subagent" that checks the agent's plan against gold standard) is cleaner than true multi-agent. Already similar to our `Task` tool subagent invocations.
2. **Skill templates (SpatialAgent)** — the 17 skill .md files map workflows to required tools. We have similar logic in `prompts.py` decision trees but could formalize as data files.
3. **Pluggable backends (CellVoyager)** — legacy executor vs Claude SDK executor with same interface. We could test our agent with Claude Sonnet 4.6 vs Opus 4.6 vs GPT via this pattern.
4. **5-parallel-meetings + merge (Virtual Lab)** — directly applicable to our reproducibility eval. Run same target 5×, merge plans for "consensus answer."
5. **Self-critique loop (CellVoyager)** — Generate → Critique → Refine. Could improve our agent by adding a critique step before plan finalization.
6. **Hallucinated tag recovery (SpatialAgent)** — auto-close unclosed `<think>` / `<act>` tags. We don't use XML tags, but the underlying lesson — graceful parsing — applies.

⚠️ **Partially applicable**:

7. **LangGraph state machine (SpatialAgent)** — Powerful but adds a heavy dependency. We use Claude Agent SDK's built-in state. Adopting LangGraph would be a significant rewrite for marginal gain.
8. **Direct Python REPL injection (SpatialAgent)** — Tools are functions in Python namespace, called from `<act>` blocks. Bypasses LLM tool-calling schema. Faster but loses observability. Our MCP approach is more transparent.

❌ **Not applicable**:

9. **OpenAI Assistants API multi-agent (Virtual Lab)** — Locks you to OpenAI; no streaming; primitive thread management. We're committed to Claude Agent SDK.
10. **True multi-agent meetings (Virtual Lab)** — Adds enormous complexity (coordination, memory, conflict resolution) for unclear benefit in our domain. Our orchestrator + 3 specialists model is sufficient.
11. **Aviary/LDP frameworks (paper-qa)** — Designed for RL-style agent training with rewards. Overkill for our deterministic decision-making task.
12. **Tantivy full-text search index (paper-qa)** — We don't have a corpus to search; our knowledge harness is in prompts and tool defaults.

### Top 5 Architectural Caveats Worth Knowing

1. **Race conditions in parallel tool calls** (paper-qa explicitly warns) — Don't naively `asyncio.gather()` agent steps if they share state. Our seed exploration and OOD trajectory work hit this; we use `concurrency=False` patterns.

2. **Hallucinated XML/JSON tags** (SpatialAgent) — Models close tags unpredictably. Build parser-tolerant pipelines: auto-close, regex extraction, retry on parse error. Don't rely on strict structured output.

3. **Single-thread context window pressure** (Virtual Lab) — When all "agents" share one thread, context grows linearly with turns × agents. With our reasoning trace + tool calls, we should monitor token usage and consider summarization for long sessions.

4. **Vision LLM hallucinations** (SpatialAgent, CellVoyager) — Auto-interpretation of figures looks impressive but is an extra failure surface. We don't use vision yet, but if we add it for paper figures, treat outputs as low-confidence.

5. **LLM-as-judge tool selection has high recall but low precision** (SpatialAgent: 100% recall, 35-42% precision) — Agent will pick all the right tools BUT include many unnecessary ones. We see this in our test run (target 01 made 9 tool calls when 3-4 would have sufficed).

### Recommended AgenticCRE Architecture v2 (Synthesized)

```
                    User goal
                       |
                       v
                 Orchestrator
                 (Claude Agent SDK)
                 - plans, delegates
                 - emits AskUserQuestion
                 - emits design plan
                       |
        +--------------+---------------+
        |              |               |
        v              v               v
  Design specialist  Analysis spec.  Validation spec.
  (subagent)         (subagent)     (subagent)
        |              |               |
        v              v               v
       MCP            MCP             MCP
       prediction    analysis        polygraph + motif
        |              |               |
        v              v               v
  ----- Reasoning trace + tool calls captured -----

  + (NEW from review): self-critique step before finalize
  + (NEW from review): pluggable LLM backend (Claude vs GPT for ablation)
  + (NEW from review): subagent-as-tool pattern for verification
```

**Concrete additions to consider** (in priority order):
1. Add a **plan critique** subagent that reviews the orchestrator's plan before execution
2. Test **pluggable LLM backend** (Claude Opus vs Sonnet vs GPT-4) for ablation (Tier 4 of eval)
3. Add **5-parallel-runs merge** for the reproducibility test (Tier 3)
4. Formalize **skill templates** as YAML files (we have decision trees in prompts.py — extract to data)

---

## Detailed Architecture Reviews

### 1. CellVoyager (Stanford, Zou Group)

**Repo**: `Agents-examples/CellVoyager/`
**Domain**: scRNA-seq analysis proposal generation
**Lines of code**: ~3,500 (Python)

#### Architecture pattern: **Two-stage pipeline with pluggable backend**

```
AnalysisAgentV2 (orchestrator)
    |
    +--- Phase 1: HypothesisGenerator ---+
    |    - Idea Generator                |
    |    - Critic (self-critique loop)   |
    |    - Refinement Agent              |
    |                                    |
    +--- Phase 2: Executor (pluggable) --+
         - IdeaExecutor (legacy)
         - ClaudeJupyterExecutor (claude-agent-sdk + MCP)
```

#### Sub-agent spawning

**No true sub-agents** — instead, role modes (Idea Generator / Critic / Refinement) are **sequential calls** to the same LLM with different prompts:

```python
def get_feedback(self, analysis, ...):
    current_analysis = analysis
    for i in range(iterations):
        feedback = self.critique_step(current_analysis, ...)         # Critic mode
        current_analysis = self.incorporate_critique(...)              # Refinement mode
    return current_analysis
```

The Claude executor **does** use sub-agents — it spawns a Claude Agent SDK session that orchestrates Jupyter via MCP server tools (insert_cell, execute_cell, restart_kernel, etc.).

#### Workflow orchestration

**Plan-Act-Conclude per step, repeated max_iterations times**:
```
for iteration in range(max_iterations):
    code = generate_next_step_code(notebook, hypothesis)   # Plan
    result = execute_cell(code)                            # Act
    interpretation = interpret_results(result, notebook)   # Conclude
    if error_detected:
        for fix_attempt in range(max_fix_attempts):
            code = fix_code(code, error)
            execute_cell(code)
```

**Termination**: `max_iterations` (default 8), `max_fix_attempts` (default 3), or user `__STOP__` signal.

#### Tools

**Legacy mode**: No tool calling — generates Python code as JSON strings, executes via Jupyter kernel.

**Claude mode**: 11 MCP tools for notebook control:
- `use_notebook`, `read_notebook`, `read_cell`, `insert_cell`
- `overwrite_cell_source`, `delete_cell`, `execute_cell`, `insert_execute_code_cell`
- `restart_kernel`, `check_user_stop`, `pause_for_user_review`

#### State

- **Across iterations**: Notebook cells (single source of truth) + Jupyter kernel state
- **Across analyses**: `past_analyses` string passed to hypothesis generator
- **Interactive mode**: File-based signaling (`.cellvoyager_pause_request`, etc.)

#### Caveats

1. **VLM hard-coded to GPT-4o** — vision LLM for plot interpretation, not pluggable
2. **Single-kernel state** — variables persist across cells; bad cell state can corrupt all subsequent cells
3. **JSON parse retries**: Up to 2 retries for malformed responses; can fail silently if both fail
4. **Documentation extraction limited to scanpy** — only `sc.*` calls supported

#### What we can borrow

- **Self-critique loop**: Generate → Critique → Refine pattern. We could add a "critique-the-plan" step before executing.
- **Pluggable executor**: Same interface, different backend. Useful for ablation (legacy vs claude SDK).
- **Past-analyses memory**: Lightweight string-based memory across iterations. We have similar in our reasoning trace.

---

### 2. paper-qa (FutureHouse)

**Repo**: `Agents-examples/paper-qa/`
**Domain**: Scientific literature QA
**Lines of code**: ~5,000+ (Python)

#### Architecture pattern: **Monolithic agent with tool composition (no sub-agents)**

```
PaperQAEnvironment (state container)
    |
    +--- Aviary ToolSelector / LDP Agent / Fake Agent
    |
    +--- Tools (composed sequentially):
         - paper_search
         - gather_evidence
         - gen_answer
         - reset
         - complete
```

#### Sub-agent spawning

**None.** The agent is fundamentally a single LLM with a tool-selection loop. The architecture is **ReAct-style**:

```python
while not done:
    agent_state.messages += observations
    action = await agent(messages, tools)            # LLM picks tool
    observations, reward, done = await env.step(action)  # Execute tool
```

This is simple and clean — one LLM, multiple tools, sequential calls. The **environment** holds state (`Docs`, `PQASession`), not the agent.

#### Workflow orchestration

**ReAct + RAG hybrid**: Agent observes, decides tool, calls tool, observes result, repeats.

The LLM's **autonomy** is in choosing when to:
- Search more papers (`paper_search`)
- Gather more evidence (`gather_evidence`)
- Reset and try again (`reset`)
- Generate the final answer (`gen_answer`)
- Complete (`complete`)

#### Tools

5 tools (default) + optional `clinical_trials_search`:
- Wrapped via `aviary.core.Tool.from_function()`
- Docstrings → tool descriptions
- Type hints → JSON schema
- LLM-agnostic via `LiteLLMModel` abstraction

#### State

`EnvironmentState` (Pydantic):
- `Docs` collection (with embeddings)
- `PQASession` (question, answer, contexts, cost, token counts)
- `tool_history` (list of calls)
- `has_successful_answer` flag (terminal state)

State **persists across tool calls within an episode** but resets between queries.

#### Caveats

1. **`concurrency=False`** explicitly set — tools NOT designed for parallel execution
2. **Race conditions in tool docstrings**: "Do not call `gather_evidence` in parallel with itself — state.session.question swap causes race conditions"
3. **Truncation handling**: If `max_rollout_steps` exceeded without completion, fall back to forced `gen_answer` + `complete`
4. **Index lock acquisition**: Retries up to 1000 times with exponential backoff (Tantivy index)

#### What we can borrow

- **Tool composition pattern**: Simple, clean — we already use this via Claude Agent SDK
- **EnvironmentState pattern**: Centralized state container. Our `DesignResult` is similar.
- **Tool docstrings as descriptions**: We do this; reinforces the pattern.
- ❌ **Aviary/LDP frameworks**: Designed for RL training. Overkill for us.

---

### 3. SpatialAgent (Genentech)

**Repo**: `Agents-examples/SpatialAgent/`
**Domain**: Spatial transcriptomics analysis
**Lines of code**: 8,762 (Python)

#### Architecture pattern: **LangGraph state machine with subagents-as-tools**

```
SpatialAgent (LangGraph)
    |
    +--- _plan_node (LLM reasoning, parses <think>/<act>/<conclude>)
    |       |
    |       v
    +--- routing function
    |       |
    |       +-- act -> _act_node (Python REPL execution)
    |       |              |
    |       |              v
    |       +-- (loop back to _plan_node)
    |
    +-- end -> END

Tools available in REPL namespace (72 total):
    - execute_python (always loaded)
    - execute_bash (always loaded)
    - report_subagent (multi-pass tool, 6 passes internally)
    - verification_subagent (multi-pass tool, 5 passes internally)
    - ... 67 domain-specific tools
```

#### Sub-agent spawning

**Subagents-as-tools** (most novel pattern in the review):

`report_subagent` and `verification_subagent` are LangChain `@tool`-decorated functions that the main agent **calls like any other tool** — but internally each performs **multiple LLM passes**:

```python
@tool
def verification_subagent(query, conclusions, dataset_description, save_path):
    """Verify analysis conclusions against evidence."""
    # Pass 1: Inventory artifacts
    # Pass 2: Vision LLM verification of figures (5 sample figures)
    # Pass 3: Data verification (CSV statistics)
    # Pass 4: Observation extraction
    # Pass 5: Generate verification report with rubric scores
    ...
```

**Communication**: Subagents inherit the main agent's LLM via global config (`get_agent_model()`). Strong coupling but consistent.

**Parallel?**: No — multi-pass is sequential within each subagent.

#### Workflow orchestration

**LangGraph** state machine with explicit nodes:
- `_plan_node`: LLM generates `<think>...</think><act>...</act><conclude>...</conclude>` blocks
- `_act_node`: Executes Python or Bash from `<act>` blocks
- Routing function decides next step based on parsed `next_step`

**Tools/skills retrieval** (hybrid):
1. Skill template matching (LLM ranks query vs 17 skill .md files)
2. LLM-based tool selection (5-20 tools from catalog of 72)
3. Embedding-based fallback (Qwen3-Embedding-0.6B + cosine similarity)

#### Tools

**72 tools** across 7 modules (databases, literature, analytics, interpretation, subagent, coding, foundry).

**Direct Python REPL injection** (most distinctive feature):
- Tools NOT called via LLM tool-calling schema
- Instead: Tools are functions in Python namespace
- LLM writes Python code in `<act>` blocks: `result = my_tool(arg=value)`
- Code executed in stateful REPL (variables persist across steps)

#### State

`AgentState` TypedDict:
- `messages: list[BaseMessage]` (LangGraph)
- `next_step: str | None`

`observation_log.jsonl`:
- One JSON object per step
- Captures: code snippet, result summary, figure interpretations
- Used by report/verification subagents for cross-validation

LangGraph **MemorySaver** checkpointer enables multi-turn conversations with `thread_id`.

#### Caveats

1. **Hallucinated tag recovery**: Models close `<act>`, `<think>`, `<conclude>` tags unpredictably. Auto-close logic + retry on parse error.
2. **Tool retrieval mismatches**: LLM achieves 100% recall but only 35-42% precision (loads many unnecessary tools)
3. **Embedding fallback worse than LLM**: Qwen3 embeddings can't disambiguate domain contexts (e.g., "filter" = data filter or visualization filter?). Recommendation: use LLM-based.
4. **Vision LLM hallucinations**: Auto-interpretation of figures can confidently assert wrong things. Verification subagent partially mitigates by cross-checking against data.
5. **Code execution timeout**: 1800 sec default; SIGALRM-based (Unix only)
6. **Output truncation**: 15,000 char cap on REPL output

#### What we can borrow (HIGH PRIORITY)

- **Subagents-as-tools pattern**: Use a single Claude SDK Task call with a verification subagent prompt to score the agent's plan. Cleanest implementation of post-hoc QC.
- **Skill templates as data files**: Move our decision logic from `prompts.py` to YAML files, one per workflow. More maintainable.
- **Cross-LLM evaluation**: SpatialAgent shows Claude (Sonnet 4.5) and Gemini (3 Pro) both work; framework portability demonstrates generality. Run our eval with both Claude Opus 4.6 and Sonnet 4.6.
- ⚠️ **LangGraph state machine**: Overkill — Claude Agent SDK already provides similar.
- ⚠️ **Direct Python REPL injection**: Faster but harder to debug. Stick with MCP.

---

### 4. Virtual Lab (Stanford, Zou Group)

**Repo**: `Agents-examples/virtual-lab/`
**Domain**: AI scientist team designing nanobodies
**Lines of code**: ~2,500 (Python, lightweight)

#### Architecture pattern: **True multi-agent on OpenAI Assistants API**

```
Meeting orchestration
    |
    +--- Single OpenAI thread (shared context)
    |
    +--- N agents = N OpenAI Assistants
    |    Each has unique system prompt:
    |       - Principal Investigator
    |       - Immunologist
    |       - ML Specialist
    |       - Computational Biologist
    |       - Scientific Critic
    |
    +--- Sequential turn-taking:
         Round 0: PI opens
         Round 1: each member (sequentially)
         Round 1.5: PI synthesizes
         Round 2: each member responds
         ...
         Round N (final): only PI summarizes
```

#### Sub-agent spawning

**True multi-agent** — each role is a **separate OpenAI Assistant** instance:

```python
agent_to_assistant = {
    agent: client.beta.assistants.create(
        name=agent.title,
        instructions=agent.prompt,    # Unique system prompt per role
        model=agent.model,
        tools=[PUBMED_TOOL_DESCRIPTION] if pubmed_search else [],
    )
    for agent in team
}

thread = client.beta.threads.create()  # SHARED thread for all agents
```

**Communication**: Single shared thread — all agents see all prior messages. PI is the synthesizer.

#### Workflow orchestration

**Meeting types**:
- **Team meeting**: N agents, N rounds, PI leads + synthesizes
- **Individual meeting**: 1 agent + Critic, iterative refinement
- **Parallel meetings**: 5× same meeting in `ThreadPoolExecutor`, then merge meeting

**Termination**: Fixed `num_rounds` (default 3); final round only PI/lead responds.

#### Tools

**Just one**: `pubmed_search` (PubMed Central API). No code execution — agents generate Python code as text artifacts that humans then run.

#### State

- **Discussion transcripts**: JSON + Markdown saved per meeting
- **Memory across meetings**: **Explicit context passing** — prior summaries + reference contexts injected as text into next meeting's agenda
- **Stateless agents**: Recreated per meeting; no persistent memory

#### Caveats

1. **Single-thread context window pressure**: All agents share one thread; context grows with rounds × agents. Relies on GPT-4o's 128K context.
2. **No automatic conflict resolution**: PI synthesis is the only mechanism. Critic explicitly designed to disagree, but no voting.
3. **No dynamic agents**: All roles pre-defined; no emergent agent creation.
4. **OpenAI lock-in**: Uses Assistants API directly; no abstraction layer.
5. **Tool execution constraint**: Only PubMed — agents generate code as text, execute manually outside.
6. **Temperature only variance**: CONSISTENT (0.2) vs CREATIVE (0.8) are the only sampling parameters.

#### What we can borrow

- **Parallel-meetings + merge pattern**: Run same target N times in parallel, merge plans. Directly applicable to our reproducibility eval (Tier 3).
- **Explicit memory via summaries**: For long-running campaigns, pass prior decision summaries as context. We have similar via `past_analyses` patterns elsewhere.
- ❌ **OpenAI Assistants lock-in**: Avoid.
- ❌ **True multi-agent**: Adds complexity; our orchestrator + 3 specialists model is simpler and sufficient.

---

## Architectural Caveats: Top 10 Pitfalls Observed

1. **Race conditions in parallel tool calls** (paper-qa) — Tools that read/write shared session state cannot be parallelized naively. Use explicit locks or `concurrency=False`.

2. **Hallucinated structured output** (SpatialAgent, CellVoyager) — XML tags not closed, JSON missing fields. Build forgiving parsers with auto-close + retry on parse error.

3. **Single-thread context window pressure** (Virtual Lab) — Multi-agent on shared thread grows context linearly. Monitor token usage; consider summarization for long sessions.

4. **Vision LLM hallucinations** (SpatialAgent, CellVoyager) — Auto-figure-interpretation is plausible-looking but unreliable. Treat as low-confidence; verify against source data.

5. **Tool retrieval high-recall low-precision** (SpatialAgent: 100% recall, 35-42% precision) — LLM-based tool selection picks all the right tools but loads many unnecessary ones. Token budget and latency increase.

6. **VLM hard-coded** (CellVoyager: gpt-4o only) — Vision provider tightly coupled. Build abstraction or accept lock-in.

7. **Single-kernel state** (CellVoyager) — One bad cell can corrupt all subsequent state. Add restart logic on detected anomalies.

8. **OpenAI Assistants API limitations** (Virtual Lab) — Threads have no streaming, primitive run polling, OpenAI-only. Avoid for cross-LLM portability.

9. **Embedding-based tool retrieval can't disambiguate context** (SpatialAgent) — Same word means different things in different domains. LLM-based selection is more accurate but slower.

10. **No automatic multi-agent conflict resolution** (Virtual Lab) — Relies on PI/synthesizer agent; no voting or formal mechanism. Critics may be ignored.

---

## Recommendations for AgenticCRE

### Architecture changes worth making

1. **Add a plan-critique subagent** (inspired by CellVoyager + SpatialAgent verification subagent)
   - Implementation: New MCP tool `critique_design_plan` that takes the orchestrator's plan and scores it against gold-standard heuristics (oracle correct? objective in benchmark? seed strategy reasonable?)
   - Effort: 1-2 days
   - Benefit: Self-correction before execution; new dimension for our eval rubric

2. **Pluggable LLM backend for ablation** (inspired by CellVoyager pluggable executor + SpatialAgent multi-provider)
   - Implementation: Already supported by Claude Agent SDK; just add Sonnet 4.6 / Opus 4.6 / GPT-4 as eval configurations
   - Effort: 0.5 days
   - Benefit: Tier 4 ablation in our eval framework

3. **Skill templates as YAML files** (inspired by SpatialAgent skill .md files)
   - Implementation: Move decision logic from `prompts.py` into `configs/skills/{mhb_design,adaxial_design,...}.yaml`
   - Effort: 2-3 days
   - Benefit: Easier to maintain; reviewers can see exactly what knowledge is encoded

4. **5-parallel-runs merge** (inspired by Virtual Lab parallel meetings)
   - Implementation: Run agent N times on same target via `asyncio.gather`, then merge plans
   - Effort: 1 day
   - Benefit: Tier 3 reproducibility eval; reveals "consensus answer"

### Architecture choices to AVOID

1. **Don't switch to LangGraph** — Claude Agent SDK already provides state management. The migration cost would be high for marginal benefit.

2. **Don't add true multi-agent meetings** — Virtual Lab's PI-led approach adds enormous complexity. Our orchestrator + 3 specialists is the right scope.

3. **Don't switch to OpenAI Assistants API** — Loses Claude Agent SDK's hooks, MCP integration, streaming. Full vendor lock-in.

4. **Don't adopt direct Python REPL injection** — Faster than MCP but loses observability. Our tool-calling traces are essential for our eval framework.

### Open questions for the team

1. Should we add a vision LLM for figure analysis? **My recommendation: NO** — adds another failure surface (hallucinations) and our outputs are mostly text and CSV, not figures.

2. Should we move to a parallel-then-merge architecture for the actual design (not just eval)? **My recommendation: NOT YET** — our seed exploration already covers this need; merging at the agent level adds complexity without clear benefit.

3. Should we formalize skills as YAML data files? **My recommendation: YES, but defer** — useful for paper transparency but not blocking. Do after first eval results.
