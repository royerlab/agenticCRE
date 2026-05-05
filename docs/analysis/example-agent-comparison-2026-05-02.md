# AgenticCRE vs Example Scientific Agents

Generated: 2026-05-02

## Evidence base

Local repositories inspected under:

`/hpc/projects/data.science/yangjoon.kim/github_repos/Agents-examples/`

Included examples:

- `virtual-lab`
- `CellVoyager`
- `SpatialAgent`
- `paper-qa`

Web checks are summarized in `docs/analysis/web-source-check-2026-05-02.md`. Because this pi session exposes no dedicated web-search namespace, web research was done as lightweight HTTP/title/metadata checks plus local repo inspection. Local code/docs are the primary evidence.

---

## High-level comparison

| Agent | Domain | Primary architecture | Tool strategy | UX | Evaluation story | Main lesson for AgenticCRE |
|---|---|---|---|---|---|---|
| AgenticCRE | Regulatory sequence design | Claude Agent SDK + MCP + SLURM + typed results | Curated domain tools; 4 MCP servers; GPU routing | CLI/SDK + terminal ISM viewer | Objective benchmarks, seed/Pareto analyses, E2E tests | Already strongest for CRE design and HPC; needs substrate/reporting polish. |
| Virtual Lab | General scientific collaboration; nanobody design case | OpenAI Assistants, explicit team/individual meetings | PubMed optional; computational pipeline outside agent | Notebook/scripts; meeting transcripts | Nature paper; 92 nanobodies experimentally validated | Multi-agent scientific deliberation + critic + meeting summaries are strong paper narrative. |
| CellVoyager | Single-cell data analysis | Modular hypothesis generator + executor; current Claude Jupyter executor uses custom MCP notebook tools | Notebook cell editing/execution tools | Streamlit GUI + live Jupyter notebook + chat/edit/pause | CellBench | Best UX example: user-editable notebook as artifact and interactive GUI. |
| SpatialAgent | Spatial biology / scRNA / spatial omics | LangGraph Plan-Act-Conclude + LangChain tools | 72 tools, skill matching, tool retrieval, REPL-injected tools | Terminal/notebook style, auto figure interpretation | Tool retrieval benchmark across models | Best substrate: skill matching, observation log, report/verification subagents. |
| PaperQA2 | Scientific literature RAG | Agentic RAG pipeline, LiteLLM provider abstraction | Paper search, evidence gathering, citation-grounded answers | CLI/library | Published scientific QA performance claims | Borrow robust literature retrieval / grounded citation layer. |

---

## Virtual Lab

### What it is

Virtual Lab is a multi-agent scientific collaboration framework. The local README cites the Nature paper *The Virtual Lab of AI agents designs new SARS-CoV-2 nanobodies* and describes human + LLM agent collaboration via team meetings and individual meetings.

### Architecture from local code

Key files:

- `src/virtual_lab/agent.py`
- `src/virtual_lab/run_meeting.py`
- `src/virtual_lab/prompts.py`
- `nanobody_design/workflow.md`

Architecture:

- Simple `Agent` dataclass-like class with `title`, `expertise`, `goal`, `role`, `model`.
- OpenAI Assistants API creates one assistant per agent.
- `run_meeting()` executes either:
  - team meetings: Principal Investigator + multiple experts
  - individual meetings: one expert + Scientific Critic
- Meeting rounds are explicit and scripted.
- Principal Investigator synthesizes and makes recommendations.
- Scientific Critic provides adversarial feedback.
- Meeting transcripts are saved as JSON/Markdown.
- Optional PubMed tool can be attached.

The nanobody workflow itself is largely deterministic after planning: ESM → AlphaFold-Multimer → Rosetta → combine scores → select nanobodies → synthesis prep.

### Strengths

1. **Narratively compelling multi-agent design**: PI, ML specialist, computational biologist, immunologist, critic.
2. **Explicit deliberation**: meetings produce inspectable transcripts.
3. **Human-readable summaries** are core artifacts.
4. **Strong scientific validation story**: local README states 92 nanobodies experimentally validated.
5. **Simple enough to understand**: no complex orchestration framework.

### Weaknesses relative to AgenticCRE

1. Less autonomous tool execution; many computational steps are external scripts.
2. No HPC/SLURM execution architecture comparable to AgenticCRE.
3. Tooling is not protocolized via MCP.
4. Less typed result extraction.
5. Domain pipeline is nanobody-specific and not a general regulatory-design loop.

### Ideas to adopt

- Add a **Scientific Critic / Wet-lab Reviewer** specialist or synthesis tool.
- Use explicit **team-meeting style reports** for major design decisions: objective choice, seed strategy, QC verdict.
- Keep meeting transcripts / recommendations as paper artifacts.
- Frame final agent outputs as a deliberated decision, not just a sequence.

---

## CellVoyager

### What it is

CellVoyager is a single-cell transcriptomics analysis agent with a GUI-first workflow. The README emphasizes Streamlit UI, dataset upload, live Jupyter notebook generation, user feedback, DeepResearch, and CellBench evaluation.

### Architecture from local code

Key files:

- `cellvoyager/agent.py`
- `cellvoyager/hypothesis.py`
- `cellvoyager/execution/claude.py`
- `gui/app.py`
- `gui/common.py`

Architecture:

```text
User / GUI / CLI
    ↓
AnalysisAgentV2
    ├── dataset/paper summary loading
    ├── optional DeepResearch background
    ├── HypothesisGenerator
    └── Executor
        ├── legacy IdeaExecutor
        └── ClaudeJupyterExecutor
            └── custom MCP Jupyter tools
                ├── use_notebook
                ├── read_notebook / read_cell
                ├── insert / overwrite / delete cells
                └── execute cells in long-lived kernel
```

The current Claude execution path uses a custom MCP server controlling a Jupyter notebook and kernel. The GUI lets users edit cells, pause, continue, finish, kill cells, and chat with the agent based on notebook state.

### Strengths

1. **Best UX among inspected examples**: Streamlit GUI + live notebook + edit/feedback loop.
2. **Notebook is the artifact**: user can inspect, edit, re-run, and resume.
3. **Clear phase split**: hypothesis generation vs execution.
4. **Human-in-the-loop design is practical**, not just conversational.
5. **Benchmark surface exists**: CellBench.
6. **Provider flexibility for hypothesis generation** via LiteLLM/OpenAI/Anthropic/Kimi-style model naming.

### Weaknesses relative to AgenticCRE

1. General code-execution analysis agent, not sequence-design-specific.
2. Less formal typed result model.
3. No SLURM/GPU job routing comparable to AgenticCRE.
4. Notebook execution can be fragile for long jobs unless externalized.
5. Scientific correctness depends on generated code and notebook state.

### Ideas to adopt

- Build an **AgenticCRE notebook/report mode** that writes a live design notebook or markdown report alongside terminal UI.
- Add a GUI or minimal web dashboard for design campaigns.
- Make user feedback/editing a first-class mid-run mechanism.
- Treat each design run as a resumable artifact, not just logs.

---

## SpatialAgent

### What it is

SpatialAgent is an autonomous agent for spatial transcriptomics, scRNA-seq, and molecular biology. Local README describes Plan-Act-Conclude architecture, 72 tools, 17 skill templates, and Claude/GPT/Gemini support.

### Architecture from local code/docs

Key files:

- `spatialagent/agent/spatialagent.py`
- `spatialagent/agent/tool_system.py`
- `spatialagent/agent/skills.py`
- `spatialagent/tool/subagent.py`
- `docs/architecture.md`
- `docs/hooks.md`
- `docs/tool_retrieval_evaluation.md`

Architecture:

```text
User query
    ↓
SkillManager selects markdown workflow
    ↓
Tool selector retrieves 5–20 tools from 72-tool catalog
    ↓
LangGraph state machine
    plan → act → plan → ... → conclude
    ↓
Stateful Python/Bash execution
    ↓
observation_log.jsonl + figures/CSVs
    ↓
report_subagent / verification_subagent
```

Core ideas:

- LangGraph `StateGraph` with `plan` and `act` nodes.
- LLM emits `<think>`, `<act>`, `<conclude>` tags.
- Python REPL has tools injected as callable functions.
- Skills are markdown workflow templates selected per query.
- Tool selection can be LLM-based, embedding-based, or all tools.
- Core tools always loaded: Python, Bash, tool-code inspection, PubMed, web search.
- Every action logs to `observation_log.jsonl`.
- Report and verification subagents read artifacts from disk and synthesize final outputs.
- Hooks are JSON-configurable bash/prompt hooks.
- Auto figure interpretation uses vision LLM.
- Tool retrieval evaluation reports Claude/Gemini reaching 100% recall on 8 tasks.

### Strengths

1. **Skill matching**: validated workflow templates are automatically inserted.
2. **Tool retrieval**: scales to 72 tools without overwhelming prompt/tool context.
3. **Observation log**: disk-persisted, rich enough for synthesis.
4. **Synthesis subagents**: final report and verification are first-class tools.
5. **Figure interpretation**: visual outputs feed back into planning.
6. **Configurable hooks**: user-level safety/logging without code changes.
7. **Multi-provider model support** through LangChain.
8. **Cost reporting**.

### Weaknesses relative to AgenticCRE

1. LangGraph/tag parsing requires defensive code that SDK structured messages avoid.
2. All-in-process execution is less suitable for multi-hour GPU sequence optimization.
3. No MCP-native protocol boundary.
4. Typed domain result model is weaker.
5. Less domain-specific design benchmark depth for CREs.

### What AgenticCRE should adopt

This is the most directly useful comparison. Adopt:

- skill matching
- observation log
- `report_subagent`
- `verification_subagent`
- optional figure interpretation
- cost reporting
- JSON-configurable hooks
- inspect-tool-source pattern for AutoDesign

Do **not** adopt:

- full LangGraph rewrite
- tag-based parsing
- all tools in one REPL process
- loss of SLURM isolation

---

## PaperQA2

### What it is

PaperQA2 is a scientific literature RAG package focused on citation-grounded answers over papers and metadata. Local README describes paper search, evidence gathering, answer generation, LiteLLM model support, local/cached indexes, and CLI/library use.

### Architecture from README

Default workflow:

1. paper search from LLM-generated keyword query
2. chunk/embed/add candidate papers
3. gather evidence by vector search
4. contextual summarize chunks
5. LLM re-ranks/selects summaries
6. generate answer with citations

Features include metadata awareness, citation/retraction checks, multiple providers via LiteLLM, and persistent local indexes.

### Strengths

1. **Grounded scientific citations**.
2. **Persistent searchable literature index**.
3. **Provider abstraction via LiteLLM**.
4. **Reusable CLI/library**.
5. **Scientific QA benchmark narrative**.

### Weaknesses relative to AgenticCRE

1. Literature QA, not experimental design/optimization.
2. No sequence-design tools or wet-lab construct semantics.
3. Not an HPC/GPU workflow orchestrator.

### Ideas to adopt

- Integrate PaperQA-style literature retrieval for motif/TF interpretation.
- Require final design reports to cite sources for biological claims.
- Cache literature retrieval per target celltype/TF/tissue.
- Use citation-grounded summaries as inputs to the Biologist/Analysis specialist.

---

## Architecture comparison: AgenticCRE vs examples

| Dimension | AgenticCRE | Virtual Lab | CellVoyager | SpatialAgent | PaperQA2 |
|---|---|---|---|---|---|
| Core framework | Claude Agent SDK + MCP | OpenAI Assistants | Modular custom + Claude MCP notebook executor | LangGraph/LangChain | Agentic RAG / LiteLLM |
| Multi-agent | SDK subagents | Meeting agents | Mostly modular phases | Synthesis subagents/tools | Tool-using RAG agent |
| Tool interface | MCP stdio servers | OpenAI tools + scripts | MCP notebook tools | LangChain tools injected into REPL | RAG tools |
| HPC/GPU | Strong SLURM routing | External scripts | Notebook/kernel | In-process timeout | N/A |
| Typed outputs | Strong `DesignResult` | Meeting transcripts | Notebook | State/messages + logs | Answers/citations |
| Skill templates | Present, not merged auto-match | Prompt roles | Prompt templates | Strong auto skill matching | Settings/prompts |
| Observation log | Partial `tool_calls.jsonl` | transcripts | notebooks/logs | Strong JSONL | indexes/answers |
| Final report | Partial/manual | meeting summaries | notebooks | strong report subagent | grounded answer |
| Human-in-loop | AskUserQuestion, CLI | human researcher meetings | strongest GUI edit loop | terminal config/hooks | query interaction |
| Literature | limited | PubMed optional | DeepResearch | PubMed/web | strongest |
| Domain specificity | strongest for CRE design | nanobody case | scRNA analysis | spatial biology | literature QA |

---

## Competitive interpretation

AgenticCRE does **not** need to imitate these agents wholesale. It has a better regulatory-design backend than any of them. Its risk is that users/reviewers may perceive it as less polished because the final artifact story is weaker.

To become competitive:

1. Keep the CRE-specific scientific engine.
2. Add SpatialAgent's substrate.
3. Add CellVoyager's artifact-first UX where feasible.
4. Add Virtual Lab's deliberation/critic narrative for scientific decisions.
5. Add PaperQA's citation-grounding for biological claims.

If implemented, AgenticCRE can be differentiated as:

> A domain-specialized scientific design agent that not only analyzes biological data, but proposes regulatory DNA sequences, runs model-backed optimization on HPC, validates biological plausibility, and produces reviewer-ready design reports.

