# AgenticCRE Internal Architecture Review

Generated: 2026-05-02

## Scope and evidence

This review combines:

- current worktree files under `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE`
- `origin/main` snapshots via `git show origin/main:<file>` because the current worktree is **51 commits behind `origin/main`**
- active worktree docs, especially `agenticCRE-spatialagent-inspired` and `agenticCRE-auto-design`
- PR history from GitHub CLI, summarized in `docs/analysis/pr-history-timeline-2026-05-02.md`

Important caveat: the current working directory is branch `feat/agent-stream-repl-logdir`, dirty and behind remote main. The canonical architecture should be read as **latest merged state on `origin/main` plus active unmerged worktree experiments**, not only this checkout.

---

## Executive summary

AgenticCRE is now a serious domain-specific scientific agent rather than a thin LLM wrapper. Its strongest differentiator is a **Claude Agent SDK + MCP + SLURM** architecture that connects interactive reasoning to real GPU-backed regulatory-sequence design tools. It has unusually strong domain grounding: Decima/DanioDecima, gReLU/Borzoi/MPRA support on newer branches, CODA legacy support, construct registry, objective-function benchmarking, Pareto/seed analyses, Polygraph OOD scoring, and AutoDesign outer-loop experiments.

The main weakness is not the core loop; it is the **substrate around the loop**: automatic skill matching, observation logs rich enough for post-hoc synthesis, end-of-run report/verification subagents, campaign memory, polished benchmark dashboards, and clean branch hygiene. SpatialAgent and CellVoyager are less specialized for sequence design, but they are stronger examples of productized scientific-agent UX.

Recommended architecture direction: **keep Claude Agent SDK + MCP as the primary orchestration/tool interface**, add a lightweight deterministic campaign layer for long-running benchmarks, and adopt SpatialAgent-style skill matching + observation log + report/verification synthesis. A full LangChain/LangGraph rewrite is not justified.

---

## Current canonical architecture

Latest documented architecture in `README.md`, `CLAUDE.md`, and `docs/architecture/sdk-architecture.md`:

```text
User / CLI / Python SDK
    ↓
AgenticCREAgent
    ↓
Claude Agent SDK / ClaudeSDKClient or query()
    ↓
Orchestrator prompt + Task subagents
    ├── design-specialist
    ├── analysis-specialist
    └── validation-specialist
    ↓
MCP servers over stdio
    ├── prediction_server
    ├── optimization_server
    ├── analysis_server
    └── discovery_server
    ↓
Tool implementations
    ├── Decima / DanioDecima prediction and ISM
    ├── gReLU / Borzoi / MPRA-Gosai on newer main
    ├── CODA/Malinois legacy human MPRA
    ├── Ledidi / FastSeqProp-like optimization
    ├── JASPAR / TF-MoDISco / motif tools
    ├── Polygraph OOD naturalness tools
    ├── ATAC / atlas / promoter / Census discovery tools
    └── construct registry / insertion-site helpers
    ↓
ExecutionRouter / SLURM wrapper
    ├── CPU/discovery/analysis locally
    └── GPU prediction/optimization via SLURM or direct compute-node mode
    ↓
Artifacts
    ├── DesignResult
    ├── ReasoningTrace / ReasoningStep
    ├── tool_calls.jsonl
    ├── optimization trajectory CSVs
    ├── ISM terminal viewer
    └── benchmark / research reports
```

### Key code files

| File | Role |
|---|---|
| `src/agenticcre/agent.py` | Primary SDK-native entry point; builds `ClaudeAgentOptions`, MCP configs, subagents, hooks; extracts `DesignResult` from SDK messages. |
| `src/agenticcre/sdk_agents.py` | Defines `design-specialist`, `analysis-specialist`, `validation-specialist` and orchestrator prompt. |
| `src/agenticcre/hooks.py` | `ReasoningCaptureHooks` and `FileLoggingHooks`; reconstructs reasoning trace from tool calls if SDK hook IPC is incomplete. |
| `src/agenticcre/mcp/*_server.py` | MCP tool surfaces for prediction, optimization, analysis, discovery. |
| `src/agenticcre/sdk/execution.py` | SLURM routing policy and per-tool resource configs. |
| `src/agenticcre/sdk/result.py` | Typed result model: `DesignResult`, `ReasoningTrace`, `ReasoningStep`, session records. |
| `src/agenticcre/cli/stream.py` | Interactive streaming UI, AskUserQuestion turn loop, multi-seed viewer polling. |
| `src/agenticcre/cli/ism_viewer.py` | Domain-specific trajectory visualization. |

---

## What is implemented and working

### 1. Claude Agent SDK migration

PR #26 and follow-up PRs replaced the old custom loop with Claude Agent SDK. Current system uses:

- `ClaudeAgentOptions`
- `ClaudeSDKClient` for interactive mode
- `query()` for one-shot mode in current branch, with direct tool-result parsing fallback
- SDK-native `AgentDefinition` subagents
- MCP server configs via `get_stdio_mcp_configs()`

The migration materially improved maintainability because it removed custom turn-loop and tool-calling code while preserving domain-specific result extraction.

### 2. MCP tool split

The 4-server split is sensible:

| Server | Responsibility | Notes |
|---|---|---|
| prediction | Decima/gReLU/CODA-style prediction + lookup | latest `origin/main` replaces CODA-first human support with gReLU-oriented tools. |
| optimization | ISM, multi-seed, similarity, Ledidi, gReLU optimize | most GPU-heavy; SLURM-routed. |
| analysis | motifs, TF-MoDISco, Polygraph/OOD | core for biological interpretation and QC. |
| discovery | atlas, ATAC, promoters, Census | increasingly important for human/mouse support. |

This is stronger than direct Python dispatch because tools become protocol-level assets usable by other MCP-compatible clients.

### 3. SLURM/HPC execution model

`docs/architecture/execution-model.md` is one of the strongest pieces of the project. It solves a real gap in most scientific-agent examples: long GPU jobs should not run inside the LLM process.

Strengths:

- `AGENTICCRE_EXECUTION_MODE={auto,slurm,direct}`
- login node submits GPU tools to SLURM
- compute node runs direct to avoid nested SLURM jobs
- `decima_optimize_seeds` returns immediately, while CSVs are polled by the UI
- per-tool resource configs exist

Risks:

- defaults still depend on `AGENTICCRE_SLURM_OUTPUT_DIR` being shared NFS
- resource settings need periodic update from `seff` history
- current branch has old `LOCAL_ONLY_TOOLS` naming drift; `origin/main` appears to have addressed part of the CI/tooling cleanup, but verify execution names after rebase.

### 4. Domain-specific scientific backbone

AgenticCRE has stronger scientific specificity than generic bio-agents:

- objective-function benchmark for MHB: log-gap chosen based on per-celltype analysis
- negative ATAC peak seed result: accessibility specificity does not imply Decima expression specificity
- seed exploration / Pareto analyses: seed basin dominates and log-gap/ratio reveal true 2D trade-offs
- Polygraph OOD scoring: distinguishes high model score from natural regulatory sequence plausibility
- construct registry: fluorescent proteins and insertion sites are explicit, not hardcoded
- gReLU/Borzoi/Census branches extend beyond zebrafish toward human/mouse

This is a genuine competitive advantage: most agents orchestrate analyses; AgenticCRE can generate sequence candidates with domain-specific benchmarks behind the choices.

### 5. Observability and UX

Implemented:

- `ReasoningTrace` / `ReasoningStep`
- `DesignResult` score extraction
- `tool_calls.jsonl`
- terminal UI with live ISM viewer
- multi-seed replay and lead-lock visualization
- AutoDesign reports for fanout runs

Missing or incomplete:

- observation log with full args/result summaries and artifact references
- automatic report/verification synthesis as a first-class tool
- cost reporting
- web/literature retrieval in the main loop
- campaign-level database / memory

---

## Current worktree / branch status implications

See `docs/analysis/repo-status-2026-05-02.md` for details. Key points:

- 13 worktrees are active in git.
- Current worktree `agenticCRE` is dirty and 51 commits behind `origin/main`.
- Only one open PR exists: #101 `peaks-parts-list`.
- Many branches have merged PRs but remain as worktrees; several are far behind main.
- `spatialagent-inspired` contains high-value unmerged architecture work: skill matcher, observation log, synthesis server.
- `auto-design` is parked on `wip/v9-archive`; important research findings exist but should not be merged wholesale without separating reusable infrastructure from bulky artifacts.

Immediate process risk: new architecture changes made from the current checkout could be based on stale files. Use a clean `origin/main` worktree or rebase before implementation.

---

## Strengths

### Scientific strengths

1. **Clear domain target**: CRE design, not generic analysis.
2. **Model-backed design loop**: Decima/gReLU/CODA/Borzoi tools connect LLM planning to sequence-to-function models.
3. **Benchmark-driven defaults**: log-gap is not arbitrary; it was selected from an 8-way benchmark with per-celltype analysis.
4. **Negative controls**: ATAC peak seed failure and AdaLead negative result improve credibility.
5. **Regulatory-biology interpretability**: motif tools, TF references, Polygraph naturalness, construct registry.
6. **HPC realism**: SLURM support makes this usable for actual long GPU jobs.

### Engineering strengths

1. **Claude Agent SDK-native** instead of homegrown loop.
2. **MCP protocol boundary** for tools.
3. **Typed results** make downstream automation feasible.
4. **Unit/integration/E2E test hierarchy** exists.
5. **Interactive terminal UI** is unusually tailored to the domain.
6. **Branch history shows rapid iteration and bug documentation**, especially around SDK tool-result formats.

---

## Weaknesses / gaps

### P0 productization gaps

1. **Skill knowledge is not automatically used** on main. There are 21–22 `SKILL.md` recipes, but natural-language runs fall through to the generic orchestrator unless skill matching branch is merged.
2. **No canonical observation log** equivalent to SpatialAgent's `{step, tool/code, args, result_summary, artifacts, success, duration}` JSONL.
3. **No first-class synthesis subagents** producing a final design report and adversarial verification report from artifacts.
4. **QC framework is still underdeveloped** relative to the P0 plan. Polygraph helps, but a composite wet-lab-readiness score is not yet the central decision interface.
5. **Real full E2E validation remains a recurring risk**: many bugs were fixed, but each new branch should be validated on a clean GPU + Claude run.

### P1 architecture gaps

1. **Campaign memory/database** is missing. Runs live as CSV/log folders rather than queryable experiments.
2. **Tool retrieval / scaling strategy** is not needed yet but will matter beyond ~50 tools.
3. **Cost reporting** is missing.
4. **Vision-in-loop** for trajectory plots and motif figures is missing.
5. **Web/literature grounding** is limited compared with PaperQA/SpatialAgent.
6. **Multi-LLM backend exists mostly in retired/legacy form**; current primary path is Claude-specific.

### Repo/process gaps

1. Worktree sprawl and stale branches obscure the canonical state.
2. Current checkout is behind `origin/main`.
3. Some documentation is ahead/behind different branches; architecture docs need consolidation.
4. Example outputs in skills remain a known gap.

---

## Claude Agent SDK vs LangChain / LangGraph

### Recommendation

Keep **Claude Agent SDK + MCP** as the main architecture. Add selected LangGraph-like concepts only where useful: deterministic campaign graphs, artifact logs, and synthesis nodes. Do **not** rewrite the interactive agent loop in LangGraph.

### Rationale

| Dimension | Claude Agent SDK + MCP | LangChain / LangGraph | AgenticCRE implication |
|---|---|---|---|
| Claude-native subagents | Strong via `Task` and `AgentDefinition` | Possible but custom | Keep SDK. |
| Tool protocol | Strong MCP support | LangChain tools, not MCP-first | MCP is better for portability to Claude/Desktop/other clients. |
| Structured tool messages | SDK gives `ToolUseBlock` / `ToolResultBlock` | often tag/parser or LangChain abstractions | SDK reduces parsing fragility. |
| Deterministic workflows | Moderate | Strong with graphs | Add separate campaign layer, not full rewrite. |
| Provider portability | Claude-centric | Stronger | Preserve MCP/Python tool boundary so another orchestrator can be added later. |
| HPC integration | Custom either way | Custom either way | Existing SLURM router is already strong. |
| Complexity | Lower | Higher | Avoid unnecessary framework churn. |

SpatialAgent demonstrates LangGraph can work well, but its own architecture notes show substantial custom defensive code: tag parsing, auto-closing, hallucinated observation stripping, parsing-error recovery. AgenticCRE gets structured SDK events instead.

---

## Strategic architecture target

The most competitive next architecture is a **hybrid three-layer system**:

```text
Layer 1 — Interactive agent
    Claude Agent SDK + MCP + AskUserQuestion + Task subagents

Layer 2 — Scientific tools
    Stable Python APIs exposed as MCP tools; SLURM-aware execution; typed outputs

Layer 3 — Campaign substrate
    Disk-first observation logs, run database, deterministic benchmark/campaign workflows,
    report_subagent, verification_subagent, cost summary, figure interpretation
```

This preserves what AgenticCRE already does better than the examples while adopting the substrate that makes SpatialAgent and CellVoyager feel polished.

---

## Recommended immediate implementation sequence

1. **Sync/rebase to `origin/main` or create clean main worktree.** Do not build from the current stale checkout.
2. **Merge/adapt `spatialagent-inspired` P0 work**:
   - `SkillRegistry`
   - skill matching in `_build_options(goal)`
   - `observation_log.jsonl`
   - `synthesis_server.py` with `report_subagent` and `verification_subagent`
3. **Implement QC framework** around existing metrics:
   - expression
   - log-gap specificity
   - off-target threshold profile
   - Polygraph naturalness
   - synthesis complexity
   - motif plausibility
4. **Create a canonical demo**: MHB enhancer, 3 seeds, final design report, verification report, replayable viewer.
5. **Add campaign database** for all design runs and benchmarks.
6. **Run cross-agent benchmark tasks** against AgenticCRE and example agents where applicable.

