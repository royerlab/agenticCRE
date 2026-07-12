# Architecture and End-to-End Data Flow

## Review scope and verdict

This document reconstructs the system at review baseline 7fa971c on branch review/codex-audit-20260711. It describes what the current code executes, not the simpler architecture hypothesized in the owner brief.

Line references and findings in this document describe that baseline. Review-branch commit 7746c66 fixes the batched-question and batch-mode defects in ARCH-02; it does not add the typed clarification or approval provenance required by ARCH-01 and ARCH-03.

The claimed three-layer design is directionally visible, but it is not implemented as three stable interfaces:

1. The interaction layer is Typer plus StreamingUI around the Claude Agent SDK.
2. The coordination layer is Claude reasoning over a large prompt, with Task-based delegation to three role agents.
3. The knowledge/science layer is spread across prompt constants, role prompts, MCP schemas, construct configuration, data resolvers, and concrete tool modules.

The most stable boundary is MCP transport with role-scoped tool lists. The least stable boundaries are human approval, scientific metric semantics, optimizer result normalization, report handoff, and provider/oracle plug-in contracts.

Two orchestration systems coexist:

- Primary path: AgenticCREAgent plus ClaudeAgentOptions and ClaudeSDKClient.
- Legacy path: AgenticCREClient plus the provider-neutral LLMBackend abstraction.

OpenAI and Ollama support exists only in the legacy path. The primary role-based system remains Claude-Agent-SDK-specific.

## Public entry points

| Entry point | Actual route | Default behavior | Evidence |
|---|---|---|---|
| agenticcre design | Typer → StreamingUI → AgenticCREAgent | SDK engine, rich UI | src/agenticcre/cli/main.py:70-219, 419-481 |
| agenticcre design --no-ui | Typer → AgenticCREAgent.run | Disables clarification and plan confirmation | src/agenticcre/cli/main.py:523-577 |
| agenticcre stream | Typer → StreamingUI.run_agent | Persistent SDK session / REPL | src/agenticcre/cli/main.py:833-919 |
| AgenticCREAgent.run | Static one-shot API → run_once | Headless auto-answer enabled by constructor default | src/agenticcre/agent.py:561-682 |
| AgenticCREAgent context manager | start / followup / stream | Lower-level bidirectional SDK use | src/agenticcre/agent.py:474-532 |
| --engine legacy | CLIOrchestrator or AgenticCREClient | Custom provider-neutral loop | src/agenticcre/cli/main.py:483-497, 579-596 |
| predict / list-celltypes CLI | AgenticCREClient convenience methods | Concrete Decima calls underneath | src/agenticcre/cli/main.py:635-703; src/agenticcre/sdk/client.py:1227-1244, 1278-1289 |

The console script is declared at pyproject.toml:77-78.

Git history confirms that these paths are separate migrations: the LLM backend abstraction arrived in d3d3be9 (2026-02-18), the Agent SDK runtime in d3edd99 (2026-03-04), and the role-based runtime was layered on during May–June 2026.

## Real three-layer picture

### 1. Interaction and transport

StreamingUI owns terminal rendering and the AskUserQuestion workaround. AgenticCREAgent owns prompt construction, SDK options, message normalization, observation logging, and result assembly.

- AgenticCREAgent imports Claude SDK message and client classes directly at src/agenticcre/agent.py:34-45.
- StreamingUI drives client.query and receive_response at src/agenticcre/cli/stream.py:213-248.
- AgenticCREAgent normalizes AssistantMessage, UserMessage-contained tool results, and ResultMessage at src/agenticcre/agent.py:829-1030.
- Six MCP servers are configured as external stdio subprocesses, not in-process servers, at src/agenticcre/mcp/server_runner.py:30-67.

### 2. Coordination

Coordination is not a Python workflow engine. It is an LLM following prompt instructions and using the Claude SDK Task tool.

The live roles registered by get_all_agents are:

| Role | Scope | Main handoff |
|---|---|---|
| biologist-agent | atlas/DE/ATAC discovery plus read-only prediction | biologist_report.json |
| ai-ml-scientist-agent | prediction and optimization | ml_prediction_report.json |
| comp-biologist-agent | uniform re-score, motif/OOD analysis, blocking decision | interpretation_report.json |

Evidence: src/agenticcre/sdk_agents.py:312-347, 529-572, 824-869, 1384-1404.

Role tool lists are meaningfully scoped at src/agenticcre/sdk_agents.py:261-309, 481-526, and 789-821. The parent orchestrator is nevertheless allowed Task, AskUserQuestion, Read, and every MCP namespace at src/agenticcre/agent.py:137-147. Its instruction not to call domain tools directly is therefore prompt-enforced, not permission-enforced (src/agenticcre/sdk_agents.py:1274-1278).

### 3. Knowledge and scientific execution

The effective harness is distributed across:

- src/agenticcre/sdk/prompts.py: risk tiers, organism context, objective defaults, clarification and confirmation prose;
- src/agenticcre/sdk_agents.py: orchestration and role workflows;
- src/agenticcre/mcp/*.py: schemas, model dispatch, and risk descriptions;
- src/agenticcre/construct/: insertion-site and reporter-scaffold assumptions;
- src/agenticcre/data/paths.py and src/agenticcre/paths.py: two competing data-location authorities;
- src/agenticcre/sdk/tools/ and src/agenticcre/tools/: wrappers and model/optimizer implementations.

The runtime skill claim is overstated. load_skill returns content only for production frontmatter at src/agenticcre/skills/__init__.py:77-107. The four role/model-selection skills requested from sdk_agents.py are scaffold-pending-curation, while several production model skills are not loaded by that code path. The active harness is predominantly Python prompt constants, not twelve automatically applied skills.

## MCP topology and execution boundary

The actual registered MCP inventory is 60 tools:

| Server | Actual count | Execution role | Factory evidence |
|---|---:|---|---|
| prediction | 8 | Decima/gReLU prediction and dispatch | src/agenticcre/mcp/prediction_server.py:530-550 |
| optimization | 13 | optimizer dispatch and multi-seed control | src/agenticcre/mcp/optimization_server.py:1022-1047 |
| analysis | 17 | motif, OOD, QC, Pareto analysis | src/agenticcre/mcp/analysis_server.py:914-938 |
| discovery | 15 | atlas, ATAC, DE, promoter, Census, peaks | src/agenticcre/mcp/discovery_server.py:679-705 |
| synthesis | 3 | report, verification, reasoning record | src/agenticcre/mcp/synthesis_server.py:691-701 |
| mammalian | 4 | high-level human/mouse wrappers | src/agenticcre/mcp/mammalian_server.py:282-294 |

This contradicts the 58-tool counts in README.md and docs/architecture/sdk-architecture.md and the 41-tool inventory in CONTRIBUTING.md.

GPU-capable calls route through ExecutionRouter:

- mode and singleton construction: src/agenticcre/mcp/slurm_wrapper.py:38-93;
- async wrapper: src/agenticcre/mcp/slurm_wrapper.py:123-138;
- concrete eligibility and resource maps: src/agenticcre/sdk/execution.py:51-147;
- direct versus SLURM decision: src/agenticcre/sdk/execution.py:248-333.

## Zebrafish oracle and optimizer path

There is no formal Oracle or Optimizer protocol. The zebrafish path is a chain of concrete wrappers:

1. Prediction/optimization MCP model switch.
2. ToolRegistry or direct Decima wrapper dispatch.
3. Module-global ZebrafishDecimaTools instance.
4. Checkpoint and task metadata load.
5. 524,288-bp genomic-context prediction.
6. Greedy exhaustive ISM.
7. CSV/result dictionaries returned through MCP.

Key evidence:

- role-agnostic prediction switch: src/agenticcre/mcp/prediction_server.py:287-343;
- role-agnostic optimizer switch: src/agenticcre/mcp/optimization_server.py:995-1015;
- Decima wrapper singleton: src/agenticcre/sdk/tools/decima_tools.py:63-64, 94-163;
- checkpoint load: src/agenticcre/tools/zebrafish_decima_tools.py:171-217;
- genomic-context prediction: src/agenticcre/tools/zebrafish_decima_tools.py:270-316;
- ISM mutation enumeration and selection: src/agenticcre/tools/zebrafish_decima_tools.py:834-1003;
- per-round persistence and final result: src/agenticcre/tools/zebrafish_decima_tools.py:1016-1082.

The singleton is invalidated only for a locus change, not a checkpoint, genome, or device change (src/agenticcre/sdk/tools/decima_tools.py:129-157). A second caller can therefore request a different model configuration and silently receive the existing instance.

## End-to-end clarify → plan → review → launch trace

1. A caller enters through Typer or AgenticCREAgent.run.
2. AgenticCREAgent builds ClaudeAgentOptions containing the orchestrator prompt, role definitions, six stdio MCP subprocesses, hooks, and tool allowlists (src/agenticcre/agent.py:329-468).
3. Prompt policy requests one batched four-question clarification before delegation (src/agenticcre/sdk/prompts.py:301-366).
4. StreamingUI sends the user's answer back as the next untyped user turn (src/agenticcre/cli/stream.py:231-248).
5. The orchestrator delegates to the biologist and expects biologist_report.json (src/agenticcre/sdk_agents.py:1288-1294).
6. A separate prompt block asks the model to present a design plan through AskUserQuestion before optimization (src/agenticcre/sdk/prompts.py:373-427).
7. On a model-interpreted Proceed answer, the orchestrator delegates to the ML role.
8. The active ML prompt requests forward predictions plus a two-seed by three-objective Decima sweep (src/agenticcre/sdk_agents.py:380-434).
9. decima_optimize_seeds launches background per-seed calls and returns a run ID plus CSV paths; the role later calls the wait tool (src/agenticcre/mcp/optimization_server.py:166-235, 330-409).
10. Each Decima call reaches the concrete oracle and greedy ISM loop above.
11. The comp-biologist re-scores the combined population, scans motifs/OOD, and writes interpretation_report.json with has_blocking_issues (src/agenticcre/sdk_agents.py:588-675).
12. Prompt logic can repeat ML and comp-biologist work up to twice (src/agenticcre/sdk/prompts.py:442-479).
13. get_design_result parses recognized tool results, searches final prose for DNA as a fallback, rebuilds reasoning, and invokes disk-backed master-report assembly (src/agenticcre/agent.py:1901-1960).
14. Parent-side assembly reads role reports, reconstructs revisions, Pareto-ranks candidates, and writes MasterReport/FASTA artifacts (src/agenticcre/agent.py:1748-1869).

There is no typed Plan, Approval, or Launch state in Python. The pre-compute review is an AskUserQuestion prompt convention. The separate agenticcre review command at src/agenticcre/cli/main.py:1082-1133 is post-run reasoning grading, not plan approval.

## Flow diagram

~~~mermaid
flowchart TD
    U[User or Python caller] --> CLI[Typer CLI or AgenticCREAgent.run]
    CLI -->|default UI| UI[StreamingUI]
    CLI -->|no UI| BATCH[Headless AgenticCREAgent]
    UI <--> SDK[ClaudeSDKClient]
    BATCH <--> SDK

    SDK --> OPTS[ClaudeAgentOptions]
    OPTS --> PROMPT[Orchestrator prompt and defaults]
    OPTS --> ROLES[Three role AgentDefinitions]
    OPTS --> MCP[Six stdio MCP subprocesses]
    OPTS --> HOOKS[Reasoning and file logging]

    PROMPT --> CLARIFY[AskUserQuestion clarification]
    CLARIFY --> BIO[Task biologist]
    BIO --> DISC[Discovery and read-only prediction]
    DISC --> BR[biologist_report.json]

    BR --> PLAN[Prompt-generated plan]
    PLAN --> APPROVAL[AskUserQuestion Proceed or Modify]
    APPROVAL --> ML[Task ML coordinator]
    ML --> PRED[Prediction MCP]
    ML --> OPMCP[Optimization MCP]

    OPMCP --> ROUTER[ExecutionRouter]
    ROUTER -->|login node| SLURM[SLURMToolExecutor]
    ROUTER -->|compute node| DIRECT[Direct tool registry]
    SLURM --> DIRECT
    DIRECT --> WRAP[Decima, gReLU, or mammalian wrapper]
    WRAP --> ORACLE[Concrete oracle]
    ORACLE --> ISM[Objective-specific greedy ISM]
    ISM --> CSV[Trajectory and result]
    CSV --> MR[ml_prediction_report.json]

    MR --> CB[Task comp-biologist]
    CB --> ANALYSIS[Uniform re-score, motif, Polygraph]
    ANALYSIS --> IR[interpretation_report.json]
    IR -->|blocking and fewer than two revisions| ML
    IR -->|accepted or cap reached| FINAL[Final LLM summary]

    FINAL --> ASSEMBLE[AgenticCREAgent assembly]
    ASSEMBLE --> DR[DesignResult]
    ASSEMBLE --> MASTER[MasterReport and Pareto ranking]
~~~

## Staff-level architecture findings

### ARCH-01 — Human approval is not a runtime invariant (P1)

The parent has access to all MCP namespaces (src/agenticcre/agent.py:137-147), while approval exists only as prompt prose (src/agenticcre/sdk/prompts.py:373-427). The prompt permits skipping confirmation for a highly specific request and proceeding after two Modify rounds (src/agenticcre/sdk/prompts.py:421-426). Headless run_once auto-answers every AskUserQuestion with the same no-human sentinel without distinguishing clarification from approval (src/agenticcre/agent.py:595-617). Plain CLI mode removes both gates (src/agenticcre/cli/main.py:565-566).

Recommendation: introduce a typed WorkflowPlan and ApprovalRecord. Reject HIGH-risk MCP calls in code until an approval token for the current plan hash exists.

### ARCH-02 — The interactive question bridge drops the SDK's batched structure (P1)

The code's own test constructs canonical AskUserQuestion input with a questions array (tests/unit/test_headless_sentinel.py:44-49), and the prompt requires a four-question batch (src/agenticcre/sdk/prompts.py:304-309). StreamingUI reads only a singular question key, ignores options and multi-select semantics, and returns one free-text answer (src/agenticcre/cli/stream.py:443-461). Canonical calls therefore show a generic fallback rather than the actual questions.

The StreamingUI interactive flag is stored but never consulted (src/agenticcre/cli/stream.py:90-100). AgenticCREAgent is constructed with interactive=True unconditionally at src/agenticcre/cli/stream.py:188-195, so stream --batch does not select true headless behavior.

### ARCH-03 — Clarification and approval provenance is not structured (P1)

The UI sends an untyped answer string into conversation state (src/agenticcre/cli/stream.py:245-246) and finishes with get_design_result() without clarifications or the original goal (src/agenticcre/cli/stream.py:285-291). No code maps answers to question IDs.

MasterReport therefore substitutes defaults whenever no dict is passed (src/agenticcre/agent.py:1789-1796), using transgenic_reporter, balanced, and log_gap at src/agenticcre/agent.py:1649-1661. A user can choose MPRA and strict tolerance while the scientific record says otherwise. There is no approved plan hash, answer, actor, or timestamp.

### ARCH-04 — The role workflow silently depends on log_dir (P1)

FileLoggingHooks exists only when log_dir is supplied (src/agenticcre/agent.py:308-315). SESSION_DIR substitution occurs only for that hook (src/agenticcre/agent.py:337-351, 430-440), and master assembly returns None without it (src/agenticcre/agent.py:1774-1778).

Default design and stream commands allow no output/log directory (src/agenticcre/cli/main.py:92-96, 869-874). The nominal role workflow can therefore start without a valid disk handoff directory and cannot produce the promised MasterReport.

Recommendation: create a temporary session workspace for every harness run; make durable persistence optional, not the workspace itself.

### ARCH-05 — Active model-neutral tool outputs do not reach DesignResult (P1)

The live workflow prefers decima_optimize_seeds, its wait tool, optimize_sequence, and mammalian wrappers. Result extraction recognizes concrete legacy names such as decima_optimize, similarity_optimize, multi_init_optimize, and retired coda_optimize, but not the active dispatcher/wait/mammalian names (src/agenticcre/agent.py:1081-1159).

A run with any tool calls is later marked completed and successful even without a sequence (src/agenticcre/agent.py:1949-1958). DNA extraction from final prose is the fallback (src/agenticcre/agent.py:1167-1178).

Recommendation: define PredictionResult and OptimizationResult schemas and normalize them at MCP boundaries, not with tool-name conditionals in the agent.

### ARCH-06 — log_gap is several incompatible metrics (P1 scientific correctness)

The shared name is used for different values:

| Surface | Definition | Evidence |
|---|---|---|
| ISM objective | natural log, epsilon 0.1 | src/agenticcre/tools/zebrafish_decima_tools.py:971-975 |
| interpretation/Pareto | natural log, epsilon 0.1 | src/agenticcre/sdk/result.py:1159-1183; src/agenticcre/sdk/tools/pareto_tools.py:69-81 |
| streaming UI | natural log, epsilon 0.01 | src/agenticcre/cli/stream.py:667-676; src/agenticcre/cli/ism_viewer.py:196-203 |
| decima_predict output | base-2 log ratio, clamp 1e-8 | src/agenticcre/sdk/tools/decima_tools.py:274-294 |

decima_optimize also computes start_score as simple T minus B regardless of selected objective, then subtracts it from a potentially log-gap best_score (src/agenticcre/sdk/tools/decima_tools.py:521-523, 577-585).

Recommendation: make base, epsilon, target/background aggregation, task set, locus, and model/checkpoint first-class metric metadata. Do not compare unlabeled values across surfaces.

### ARCH-07 — Parallel random seeds are duplicate seed-42 sequences (P1)

decima_optimize_seeds advertises multiple random seeds but exposes no RNG seed in each seed record (src/agenticcre/mcp/optimization_server.py:242-300). When start_sequence is absent, decima_optimize calls generate_random_sequence without a seed (src/agenticcre/sdk/tools/decima_tools.py:501-504), whose default is 42 (src/agenticcre/sdk/tools/decima_tools.py:67-91). General multi-seed basin exploration therefore repeats the same starting DNA.

The wait tool ranks on final_score (src/agenticcre/mcp/optimization_server.py:221-225), while Decima returns best_score (src/agenticcre/sdk/tools/decima_tools.py:577-590). Successful seeds compare as zero and the first wins.

The active objective sweep deliberately needs an identical sequence across objectives, but that special case does not make the general random-seed contract correct.

### ARCH-08 — Primary orchestration bypasses LLMBackend (P1 claim gap)

LLMBackend and its Claude/OpenAI/Ollama factories are real (src/agenticcre/llm/backend.py:25-170; src/agenticcre/llm/factory.py:26-123). AgenticCREClient uses them in a provider-neutral loop (src/agenticcre/sdk/client.py:637-727, 916-980).

AgenticCREAgent instead imports and constructs Claude SDK types directly (src/agenticcre/agent.py:34-45, 442-466). Its base_url/auth_token support injects Anthropic-compatible proxy variables (src/agenticcre/agent.py:362-370); it is not the LLMBackend contract.

Verdict: provider portability exists in the legacy runtime; the role-based primary framework is Claude-Agent-SDK-specific.

### ARCH-09 — Oracle and optimizer agnosticism is a closed dispatch convention (P2)

There is no Oracle or Optimizer ABC/Protocol. Supported models live in switch statements and enums, role prompts encode Decima-specific multi-seed workflows, SLURM routing lists concrete tool names, and result assembly knows concrete tool names.

Adding an oracle currently requires coordinated edits to schemas, dispatch maps, registration, prompts, routing, result extraction, construct logic, and data configuration. MCP offers a useful facade but not a plug-in contract.

### ARCH-10 — There are two data-path authorities (P2)

src/agenticcre/paths.py implements env → cache → legacy resolution (lines 1-19 and 100-139). Core Decima and the agent use the separate src/agenticcre/data/paths.py module, with env → configs/paths.yaml → default and a different key namespace (lines 31-50 and 70-95).

Path portability has improved, but the project does not have one source of truth for external assets. Data semantics are also fixed to known organisms, task-column aliases, atlas/report schemas, and construct assumptions.

## Prompt and documentation drift that changes behavior

- AMBIGUITY_TRIGGERS limits the session to one question, while the assembled prompt also requires a four-question start gate, plan confirmation, and possibly Census disambiguation (src/agenticcre/sdk/prompts.py:235-240).
- The ML prompt first claims candidate prediction and ISM are orthogonal/no warm-start, then explicitly uses the top candidate as Seed E (src/agenticcre/sdk_agents.py:364-376, 396-414).
- The orchestrator summary says three to five warm-starts plus two controls, while the active role workflow is one random and one endogenous start crossed with three objectives (src/agenticcre/sdk_agents.py:1254-1259 versus 396-414).
- MLPredictionReport documentation still describes one to three random-only runs (src/agenticcre/sdk/result.py:1028-1082).
- CODA bending functions remain callable in low-level Python but are excluded from the primary MCP schemas. They are experimental/reproducibility code, not live agent options (src/agenticcre/tools/zebrafish_decima_tools.py:675-726, 916-943; src/agenticcre/mcp/optimization_server.py:132-143).
- DanioDecima is not a named Oracle class. The active object is ZebrafishDecimaTools; src/agenticcre/oracles contains only the mammalian Decima loader.
- The prompt still says Borzoi flank synthesis is unavailable, although current mammalian wrappers call build_borzoi_context to construct the 524,288-bp context (src/agenticcre/sdk/prompts.py:940-946; src/agenticcre/sdk/tools/mammalian_tools.py:241-260, 302-335; src/agenticcre/construct/borzoi_context.py:149-203).

## Model-/data-agnostic assessment

| Claim | Verdict | Why |
|---|---|---|
| LLM-agnostic | Partial, legacy only | OpenAI/Ollama work through AgenticCREClient, not the primary role workflow |
| Oracle-agnostic | Partial facade | Generic MCP names wrap closed model switches and nonuniform results |
| Optimizer-agnostic | Not at workflow level | Decima/ISM assumptions leak into prompts, UI, routing, and reports |
| Data-agnostic | Limited | Path overrides exist, but two resolvers and fixed dataset/task semantics remain |
| Human-in-the-loop | Best effort, not guaranteed | Prompt convention without a code-enforced approval state |
| Reproducible scientific boundary | Not yet | metric identity, seed identity, checkpoint identity, and approvals are incompletely recorded |

## Recommended target contracts

A credible path to the manuscript claim is to define typed, versioned contracts for:

- Oracle and OracleSpec;
- Optimizer and OptimizerSpec;
- ObjectiveSpec including formula/base/epsilon/aggregation;
- PredictionResult and OptimizationResult;
- WorkflowPlan and ApprovalRecord;
- RunManifest including model/checkpoint/data hashes, seeds, environment, and command.

MCP and LLM integrations should become adapters around these contracts. This is an architectural proposal, not a safe fix for this review branch.

