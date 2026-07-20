# Module Map

## Scope and status vocabulary

This inventory covers every installable package and every significant runtime, scientific, and research module at review baseline 7fa971c. Small package initializers and purely visual helpers are grouped with their owning package.

Health notes and line references describe that baseline. Review-branch safe fixes subsequently corrected StreamingUI batching, stale motif permissions, sequential session-environment restoration, synthesis-path containment, and DesignResult status serialization; reviews/08_CHANGES_MADE.md is the authoritative post-fix ledger.

Status means:

- core: on the default SDK-native path or a required scientific boundary;
- supported alternative: intentionally callable but not the default;
- experimental: research code without a stable production contract;
- legacy supported: still reachable through a documented compatibility path;
- deprecated: explicitly superseded or retained only for reproduction;
- unclear or broken: advertised or present, but its intended support level cannot be established from working code.

## Runtime and orchestration modules

| Module or package | Purpose and key entry points | Main dependencies | Status | Health notes |
|---|---|---|---|---|
| src/agenticcre/cli/main.py | Typer command surface for design, stream, predict, review, replay, data fetch, and utility commands | cli/stream.py, agent.py, sdk/client.py | core with legacy branches | SDK is the design default, but predict, list-celltypes, dry-run, and legacy engine paths still instantiate AgenticCREClient. Evidence: src/agenticcre/cli/main.py:147-219, 300-369, 438-497, 635-703. |
| src/agenticcre/cli/stream.py | Persistent SDK session and terminal question bridge | Claude SDK messages, AgenticCREAgent, dashboard and theme | core | It reads a singular question even though the SDK payload and system prompt use batched questions, ignores the interactive flag, and does not retain typed clarification provenance. Evidence: src/agenticcre/cli/stream.py:90-100, 188-195, 213-291, 431-461. |
| src/agenticcre/cli/display.py, dashboard.py, banner.py, theme.py, ism_viewer.py | Rich output, dashboard, branding, and optimization progress views | Rich, result/event schemas | core presentation | The viewers recompute log-gap with epsilon 0.01, unlike the production optimizer and report layer at 0.1. Evidence: src/agenticcre/cli/stream.py:667-676; src/agenticcre/cli/ism_viewer.py:196-203. |
| src/agenticcre/cli/review.py and replay.py | Post-run reasoning review and session replay | observation logs and report schemas | core observability | The review command is post-hoc evaluation, not the pre-launch human approval gate. Evidence: src/agenticcre/cli/main.py:1082-1133. |
| src/agenticcre/cli/demo_mode.py, demo_data.py, demo_visualization.py, mock_tools.py | Explicit demo and presentation workflows | CLI display and mock data | supported demo | Simulation is appropriate here; production tools should not silently use similar fallbacks. |
| src/agenticcre/cli/orchestrator.py | Older CLI wrapper around AgenticCREClient | sdk/client.py | legacy supported | Still reachable with the legacy engine. Preserve until that public option is sunset. |
| src/agenticcre/agent.py | Primary AgenticCREAgent: SDK options, message processing, hooks, role registration, result and MasterReport assembly | claude_agent_sdk, sdk_agents.py, six MCP servers, hooks.py | core | A 1,960-line integration object. It directly embeds Claude SDK types, grants the parent every MCP namespace, recognizes concrete result tool names, and depends on optional session logging for role-report handoff. Evidence: src/agenticcre/agent.py:34-65, 137-147, 178-466, 1081-1193, 1748-1960. |
| src/agenticcre/sdk_agents.py | Current biologist, AI/ML scientist, comp-biologist, and orchestrator prompts and AgentDefinitions | sdk/prompts.py, skills loader, MCP tool names | core with legacy residue | The live role pipeline is here. Deprecated specialist factories remain in the same module, and the comp-biologist allowlist names two MCP tools that do not exist. Evidence: src/agenticcre/sdk_agents.py:261-347, 481-572, 789-869, 935-1134, 1274-1435. |
| src/agenticcre/hooks.py | Reasoning capture, observations, cost accounting, and file session logging | Claude SDK hook callbacks, filesystem | core | Essential audit boundary, but session state is process-global through AGENTICCRE_SESSION_DIR and is not restored when a session ends. Evidence: src/agenticcre/hooks.py:520-586, 723-749. |
| src/agenticcre/sdk/result.py | DesignResult, role reports, interpretation records, Pareto ranking, MasterReport | scientific score helpers and JSON serialization | core | This is the closest thing to a normalized result contract. It is not consistently populated by the active generic and multi-seed tools; DesignResult.to_dict also omits status. Evidence: src/agenticcre/sdk/result.py:543-559, 1028-1183. |
| src/agenticcre/sdk/qc.py and subagent_transcript.py | QC recommendations and transcript-to-observation conversion | result schemas and hook records | core | QC still recommends the obsolete polygraph_score path and recomputes log-gap with epsilon 0.01. Evidence: src/agenticcre/sdk/qc.py:359-372, 419-427, 471. |

## Tool transport and execution modules

| Module or package | Purpose and key entry points | Main dependencies | Status | Health notes |
|---|---|---|---|---|
| src/agenticcre/mcp/server_runner.py | Creates the six stdio MCP subprocess configurations | prediction, optimization, analysis, discovery, synthesis, mammalian servers | core | It copies the entire parent environment into each subprocess rather than an allowlist. Evidence: src/agenticcre/mcp/server_runner.py:30-67. |
| src/agenticcre/mcp/prediction_server.py | Eight prediction and cell-type discovery tools | sdk/tools wrappers, SLURM wrapper | core | Generic predict_activity is a closed model dispatch map, not an Oracle interface. Evidence: src/agenticcre/mcp/prediction_server.py:287-412, 530-550. |
| src/agenticcre/mcp/optimization_server.py | Thirteen optimization, multi-seed, wait, and scaffold tools | execution router and sdk/tools wrappers | core | Generic optimize_sequence is also closed dispatch. Multi-seed random starts can duplicate and wait selects a nonexistent final_score key. Evidence: src/agenticcre/mcp/optimization_server.py:132-143, 166-409, 899-1047. |
| src/agenticcre/mcp/analysis_server.py | Seventeen motif, TF, OOD, Pareto, and validation tools | sdk/tools and agenticcre/polygraph | core with unsafe legacy exposure | It exposes both obsolete polygraph_score and the newer real-reference quick_ood_score; removed placeholder motif tools are still named by the role agent. Evidence: src/agenticcre/mcp/analysis_server.py:392-505, 568-572, 914-937. |
| src/agenticcre/mcp/discovery_server.py | Fifteen Census, DE, ATAC, atlas, promoter, and peak tools | sdk/tools discovery wrappers | core | The active ATAC path can silently generate randomized simulated peaks when the real BED is missing. Evidence: src/agenticcre/mcp/discovery_server.py:266-334, 679-704; src/agenticcre/sdk/tools/atac_tools.py:221-240, 282-318. |
| src/agenticcre/mcp/synthesis_server.py | Three report, verification, and reasoning-record tools | result schemas and session filesystem | core | LOW-risk schemas permit arbitrary output paths; record_step interpolates an unconstrained role into a filename, permitting path traversal. Evidence: src/agenticcre/mcp/synthesis_server.py:285-328, 496-575, 602-700. |
| src/agenticcre/mcp/mammalian_server.py | Four mammalian prediction/optimization/context tools | sdk/tools/mammalian_tools.py | core but capability-limited | Mammalian prediction is real; optimization remains explicitly unavailable in part of the wrapper surface. Evidence: src/agenticcre/mcp/mammalian_server.py:282-292; src/agenticcre/sdk/tools/mammalian_tools.py:264-300. |
| src/agenticcre/mcp/schema_utils.py | Shared MCP schema validation helpers | JSON schema-like mappings | core | Small and appropriately scoped. |
| src/agenticcre/mcp/slurm_wrapper.py | Direct-versus-SLURM choice for expensive tools | sdk/execution.py and tool registry | core | Concrete tool-name enumeration leaks model additions into execution infrastructure. Evidence: src/agenticcre/mcp/slurm_wrapper.py:38-141. |
| src/agenticcre/sdk/execution.py, slurm_executor.py, environment.py | Resource catalog, SLURM submission/polling, environment detection | subprocess, cluster configuration | core | Uses argv subprocess calls rather than shell evaluation, a positive security property. Tool eligibility and resources remain concrete dispatch configuration. Evidence: src/agenticcre/sdk/execution.py:51-115, 248-333; src/agenticcre/sdk/slurm_executor.py:178-241, 287-303. |
| src/agenticcre/sdk/tools/registry.py | Direct Python ToolRegistry used by legacy and local/SLURM execution paths | almost every sdk/tools wrapper | core compatibility boundary | Registers placeholder motif tools in the default legacy registry and contains explicit-only deprecated CODA registration. Evidence: src/agenticcre/sdk/tools/registry.py:384-474, 504-536. |

## Scientific model, optimizer, and data modules

| Module or package | Purpose and key entry points | Main dependencies | Status | Health notes |
|---|---|---|---|---|
| src/agenticcre/tools/zebrafish_decima_tools.py | DanioDecima loading, 524-kb context prediction, greedy ISM, objective functions, and research optimizers | Torch, Lightning/Decima, genome assets | core oracle and ISM; mixed experimental tail | The 2,379-line module combines model loading, context construction, production ISM, objectives, persistence, SA, stochastic HC, AdaLead, and FastSeqProp. Unknown production-loop modes fall back to simple; greedy ISM never scores staying put; checkpoint choice is first glob-sorted epoch. Evidence: src/agenticcre/tools/zebrafish_decima_tools.py:171-242, 270-316, 675-1082, 1188-1241, 1424-1465, 1612-1672, 2034-2259. |
| src/agenticcre/sdk/tools/decima_tools.py | Public DanioDecima wrapper, construct placement, random sequence creation, result normalization | ZebrafishDecimaTools, path resolver, construct registry | core | The default is log_gap, but baseline score is always raw target-minus-background and improvement mixes units. A module singleton is invalidated only for locus changes, not checkpoint, genome, or device. Evidence: src/agenticcre/sdk/tools/decima_tools.py:63-163, 353-599. |
| src/agenticcre/tools/grelu_tools.py and sdk/tools/grelu_tools.py | gReLU prediction and sequence optimization | external gReLU, Torch | core mammalian path | The value called log_gap maps to gReLU subtract with max background, not the Decima log/mean formula, while SDK documentation claims parity. Evidence: src/agenticcre/tools/grelu_tools.py:305-324, 369-425, 465-485, 537-605; src/agenticcre/sdk/tools/grelu_tools.py:121-176. |
| src/agenticcre/oracles/mammalian_decima.py | Hugging Face mammalian Decima model loading | Transformers/model hub | core optional oracle | Revision defaults to mutable None; model revision and hash are not persisted. Evidence: src/agenticcre/oracles/mammalian_decima.py:110-140, 175-185. |
| src/agenticcre/sdk/tools/mammalian_tools.py | Mammalian model dispatch and Borzoi context preparation | gReLU, mammalian Decima, construct/borzoi_context.py | core | Contrary to stale prompt text, the Borzoi path now synthesizes genomic context automatically. Evidence: src/agenticcre/sdk/tools/mammalian_tools.py:241-335. |
| src/agenticcre/construct/registry.py and borzoi_context.py | Reporter scaffold registry, placement, and 524-kb mammalian context materialization | FASTA/genome paths | core | A clear domain boundary, though construct defaults are duplicated in docs/prompts. Evidence: src/agenticcre/construct/borzoi_context.py:149-203. |
| src/agenticcre/data/atlas_loader.py, profile_computer.py, mammalian_atlases.py | Atlas validation, cell-type resolution, and expression profiles | AnnData/Census assets | core | Census snapshot pinning is one of the stronger reproducibility choices. Evidence: src/agenticcre/data/mammalian_atlases.py:19, 90-95. |
| src/agenticcre/data/paths.py | Runtime environment/config/default path resolver | configs/paths.yaml | core current resolver | Used by AgenticCREAgent and core wrappers. Evidence: src/agenticcre/data/paths.py:31-95. |
| src/agenticcre/paths.py and cli/fetch_data.py | Manifest/cache artifact resolver and download CLI | data_manifest.yaml, network | experimental incomplete migration | This module claims single-source-of-truth status, but runtime tools use data/paths.py, so fetched cache assets need not be visible to execution. Downloads verify checksums only when a non-TBD hash is available. Evidence: src/agenticcre/paths.py:1-19, 100-139; src/agenticcre/cli/fetch_data.py:106-153, 211-247. |
| src/agenticcre/tools/census_tools.py and sdk/tools/census_tools.py | Dated Census discovery and wrapper surface | cellxgene-census | core | Snapshot date is explicit, a positive reproducibility control. Evidence: src/agenticcre/tools/census_tools.py:30-32, 200-233. |
| src/agenticcre/sdk/tools/atac_tools.py, atlas_tools.py, de_tools.py, promoter_tools.py, peaks_parts_list_tools.py | Candidate discovery and atlas-derived evidence | lab data assets and scientific Python stack | core with uneven fail-closed behavior | ATAC simulation fallback is unacceptable on the live scientific path; other tools are optional-data-heavy and need explicit availability contracts. |
| src/agenticcre/sdk/tools/pareto_tools.py | Pareto scoring and ranking | NumPy, score dictionaries | core | Uses natural log and epsilon 0.1, consistent with the core Decima optimizer but inconsistent with CLI/QC recomputations. Evidence: src/agenticcre/sdk/tools/pareto_tools.py:13-14, 69-81. |
| src/agenticcre/sdk/tools/ledidi_tools.py, multi_init_tools.py, similarity_optimize_tools.py | Alternative optimization strategies and wrappers | Decima/gReLU or objective helpers | supported experimental | Callable and tested in parts, but not the default manuscript path; metric naming and provenance should be normalized before cross-model comparison. |
| src/agenticcre/sdk/tools/motif_validate_tools.py, motif_window_tools.py, jaspar_tools.py, tfmodisco_tools.py, comp_bio_tools.py | Current motif, TF, off-target, and interpretation analyses | FIMO/JASPAR/TFMoDISco and prediction tools | core optional analysis | These are the intended replacements for placeholder motif calls; dependency availability is not consistently represented as package extras. |
| src/agenticcre/polygraph/reference.py, scoring.py, analysis.py | Real-reference Polygraph OOD scoring | Genentech Polygraph/reference sequences | intended core QC | Fails closed on missing references and uses seeded sampling. The role prompt is not wired to this implementation. Evidence: src/agenticcre/polygraph/reference.py:47-101; src/agenticcre/polygraph/scoring.py:27-170. |
| src/agenticcre/sdk/tools/polygraph_tools.py | Older embeddings-based naturalness score | pickle, DNABERT, expected local reference files | superseded and unsafe | Missing assets trigger unseeded synthetic references and a normal-looking score; it also loads pickle and enables remote model code. Evidence: src/agenticcre/sdk/tools/polygraph_tools.py:32-36, 94-116, 139-167, 218-225, 278-334. |
| src/agenticcre/similarity/similarity_computer.py | Expression-based cell-type similarity matrices | NumPy, pandas, plotting stack | core for similarity research | The advertised TFBS method raises NotImplementedError. Evidence: src/agenticcre/similarity/similarity_computer.py:233-265. |
| src/agenticcre/design/simple_loss.py | Original target-minus-background loss | NumPy | legacy library API | Production ISM embeds separate objective math. |
| src/agenticcre/design/similarity_weighted_loss.py | Similarity-weighted loss | similarity matrices | supported alternative | Preserve as a non-default scientific alternative. |
| src/agenticcre/design/temporal_objective.py | Temporal pattern objective machinery | profile/timepoint data | experimental supported | Used by temporal research workflows; requires stronger baseline/data provenance. |
| src/agenticcre/design/multi_tissue_loss.py | Multi-tissue objective | NumPy/profile data | experimental | Exported, but no production consumer was found. |
| src/agenticcre/design/zebrafish_loss.py | Fixed-lambda duplicate specificity loss | simple loss semantics | deprecated duplicate | Its demonstration states equivalence to SimpleLoss with lambda 1; it is neither exported nor referenced. Evidence: src/agenticcre/design/zebrafish_loss.py:209-226; src/agenticcre/design/__init__.py:56-90. |

## Legacy, prototype, and research surfaces

| Module or package | Purpose | Status | Health notes |
|---|---|---|---|
| src/agenticcre/sdk/client.py, agent_definitions.py, compat.py | Pre-Agent-SDK custom tool loop and specialist taxonomy | legacy supported | This is the only runtime that consumes LLMBackend and therefore the only OpenAI/Ollama-capable orchestration path. Still reachable by --engine legacy. Evidence: src/agenticcre/sdk/client.py:637-727, 916-980; src/agenticcre/sdk/compat.py:55-110. |
| src/agenticcre/llm/ | Provider-neutral chat/tool abstraction and Claude, OpenAI, Ollama adapters | legacy supported | A coherent abstraction, but absent from the primary role-based path. Evidence: src/agenticcre/llm/backend.py:25-170; src/agenticcre/llm/factory.py:26-123. |
| src/agenticcre/agents/, planning/task_planner.py, tools/tool_discovery.py | Original BiologicalAgent, DesignAgent, MetaAgent, planner, and discovery stack | legacy prototype | MetaAgent reports mock completion instead of executing a real tool; WorkflowCoordinator has no repository consumer. Evidence: src/agenticcre/agents/meta_agent.py:393-432; src/agenticcre/agents/coordinator.py:175-411. |
| src/agenticcre/_retired/specialists.py | Archived task-typed specialist generation | deprecated archive | Keep out of runtime imports; its comment about test imports is stale. |
| src/agenticcre/sdk/tools/coda_tools.py and src/agenticcre/tools/coda_tools.py | CODA/Malinois integration | deprecated reproduction-only | Explicit deprecation headers and explicit-only registry registration make its intent relatively clear. Evidence: src/agenticcre/sdk/tools/coda_tools.py:1-6; src/agenticcre/tools/coda_tools.py:1-6; src/agenticcre/sdk/tools/registry.py:384-404, 467-474. |
| Bent objective branches in zebrafish_decima_tools.py | Failed-transfer CODA-style benchmark objectives | experimental reproduction-only | Not exposed by active MCP schemas, but retained for manuscript benchmark scripts. Evidence: src/agenticcre/tools/zebrafish_decima_tools.py:500-523, 675-726, 916-943; src/agenticcre/mcp/optimization_server.py:132-143. |
| SA, stochastic hill climbing, AdaLead, FastSeqProp in zebrafish_decima_tools.py | Alternative optimizer experiments | experimental reproduction-only | Not active agent tools. Preserve benchmark evidence, but separate from the production oracle/ISM module over time. |
| src/agenticcre/sdk/tools/motif_tools.py | Placeholder motif scan/interpret functions | deprecated placeholder | Returns not_configured and is absent from current MCP registration, yet remains in the legacy registry and current role allowlist by name. Evidence: src/agenticcre/sdk/tools/motif_tools.py:1-24, 29-203. |
| src/agenticcre/analysis/gene_similarity_analysis.py | Jupytext analysis notebook | experimental, misplaced | Importing it creates directories and reads large results; it should not live in the importable library boundary. Evidence: src/agenticcre/analysis/gene_similarity_analysis.py:67-76, 102-124. |
| src/agenticcre/analysis/genome_wide_predictor.py | Batch genome-wide prediction | unclear or broken | Active runners import helpers that exist only in the archive. |
| src/agenticcre/annotations/ | Known-CRE and gene-coordinate helpers | core optional | Useful analysis boundary, but optional direct dependencies should be explicit extras. |
| src/agenticcre/utils/explore.py | Seed exploration utilities | experimental incomplete | Advertises atac_peaks then raises NotImplementedError. Evidence: src/agenticcre/utils/explore.py:435-470. |
| scripts/run-ISM/, scripts/evaluation/, scripts/pareto_master_mhb/, scripts/peaks_parts_list/ | Research and manuscript workflows | reproduction artifacts | Preserve, but distinguish canonical reproduction commands from one-off lab/HPC jobs. |
| scripts/design/ and scripts/genome-wide/ | Older launch workflows | broken legacy | Tracked symlinks have absent targets; genome-wide imports and submission paths are stale. Evidence: docs/guides/WORKFLOW.md:58-78, 277-319; scripts/genome-wide/run_genome_wide_prediction.py:66-72. |
| auto_design/ | V4 through V8 prompts, outputs, and benchmark jobs | historical research artifacts | Preserve immutable results/configs. Several live wrappers point to an archived runner and obsolete worktree. Evidence: auto_design/benchmark/seed42_mhb/job_sa.sh:8-19; auto_design/v8/program_mhb.md:12-24. |

## Coupling and ownership observations

### Largest integration hotspots

Six modules contain about one quarter of all package source lines: zebrafish_decima_tools.py, agent.py, prompts.py, sdk_agents.py, result.py, and client.py. Their size is not merely cosmetic:

- agent.py mixes transport, SDK lifecycle, event normalization, tool-result parsing, report assembly, and persistence;
- sdk_agents.py mixes current roles, the parent workflow, scientific protocol, and deprecated factories;
- zebrafish_decima_tools.py mixes the oracle, production optimizer, every objective, storage, and four research optimizers;
- client.py preserves a second complete orchestration engine;
- result.py combines schemas with scientific score calculation and ranking;
- prompts.py is both an active knowledge harness and a legacy system prompt.

Changes to a metric, model, or workflow consequently cross several owners and are easy to implement inconsistently.

### Duplicate authorities

| Concern | Competing authorities | Consequence |
|---|---|---|
| Orchestration | agent.py/sdk_agents.py versus sdk/client.py/agent_definitions.py versus agents/ | Three agent taxonomies and two real execution loops. |
| LLM provider | Direct Claude Agent SDK versus LLMBackend | Model neutrality is true only for legacy behavior. |
| Tool exposure | MCP servers versus ToolRegistry | Registration and deprecation can drift; motif placeholders demonstrate this. |
| Data paths | data/paths.py versus paths.py/data_manifest.yaml | A successful fetch need not make an asset visible to runtime. |
| Objective math | oracle loop, wrappers, gReLU, QC, CLI, Pareto | Identically named scores differ in base, epsilon, background aggregation, or even formula. |
| Agent list | sdk_agents.get_all_agents versus sdk.get_all_agents | The same public name returns different generations. |
| Knowledge | prompts.py, sdk_agents.py, skills, MCP descriptions, docs | Defaults and capability claims disagree. |

## Staff-level assessment

The codebase has substantial engineering depth: a broad test suite, explicit MCP boundaries, SLURM routing, structured reports, rich observability, and preserved benchmark history. The central problem is not absence of abstractions; it is that migrations stopped at several halfway points.

The default runtime is understandable only by following prompt prose, Claude SDK behavior, disk handoffs, MCP dispatch maps, wrapper conventions, and concrete result names together. Scientific semantics are especially vulnerable because score definitions and missing-data behavior are not typed contracts. The highest-leverage ownership change is to define one authoritative workflow state, one objective specification, one normalized oracle/optimizer result, and one data/provenance resolver, then treat the existing systems as adapters around those contracts.

The accompanying deprecation audit distinguishes code that is unsafe on a live path from failed scientific experiments that must remain available for manuscript reproduction.

