# Deprecation, Dead-Code, and Stale-Surface Audit

## Executive disposition

The repository does not have one category called dead code. It has four materially different classes:

1. unsafe or misleading behavior still exposed on a live agent path;
2. compatibility code still reachable through public flags or imports;
3. failed scientific experiments required to reproduce manuscript conclusions;
4. internal prototypes and broken launchers with no functioning repository consumer.

These classes need different treatment. In particular, CODA-style bending objectives should not be deleted merely because they failed to transfer: they are evidence for a scientific negative result. They should be quarantined and labeled benchmark-only. By contrast, silent synthetic reference generation must not remain on a production analysis path.

No scientific or numerical implementation was deleted during this audit. Repository reference search cannot disprove external notebook use, and several apparently dead modules expose public import paths. The safe-fix phase is limited to removing unambiguous stale registrations or documentation, adding tests, and fixing non-scientific defects.

Post-audit status: review-branch commit 7df6144 removes the two nonexistent current-role motif permissions identified in DEP-03. The legacy placeholders and all scientific/reproduction code remain unchanged pending owner decisions.

## Method

The audit combined:

- repository-wide symbol and import searches;
- MCP and ToolRegistry registration tracing;
- CLI and prompt call-path tracing;
- tracked symlink validation;
- source-versus-archive comparison;
- test reference searches;
- git log and blame around migrations and deletions;
- scientific benchmark and lesson documents.

A module is not classified as dead merely because the default agent does not call it. Direct scripts, notebooks, public Python imports, and manuscript-reproduction value all count as use.

## Live stale or unsafe surfaces

### DEP-01 — Obsolete Polygraph scoring fabricates a reference baseline

Severity: P0 for any manuscript or decision-making run that invokes it
Disposition: stop exposing now; quarantine old implementation

The current comp-biologist prompt and allowlist require polygraph_score at src/agenticcre/sdk_agents.py:656 and src/agenticcre/sdk_agents.py:800-805. The analysis MCP server actively exposes it at src/agenticcre/mcp/analysis_server.py:392-428.

The implementation expects local pickles at src/agenticcre/sdk/tools/polygraph_tools.py:32-36. Those reference assets are absent from the tracked tree. FileNotFoundError is caught at src/agenticcre/sdk/tools/polygraph_tools.py:218-225 and replaced with unseeded random synthetic reference embeddings generated at src/agenticcre/sdk/tools/polygraph_tools.py:300-334. The tool returns an ordinary-looking naturalness score rather than an error or explicit simulation result. Tests normalize the fallback as acceptable behavior at tests/test_phase2_tools.py:378-400.

The same module has two further problems:

- it deserializes pickle at src/agenticcre/sdk/tools/polygraph_tools.py:139-167;
- it computes its naturalness percentile threshold from the query batch itself at src/agenticcre/sdk/tools/polygraph_tools.py:278-281, making a one-sequence classification self-referential.

A newer implementation already exists. It fails closed when reference files are missing and uses seeded sampling at src/agenticcre/polygraph/reference.py:47-101 and src/agenticcre/polygraph/scoring.py:27-170. The MCP server exposes it as quick_ood_score at src/agenticcre/mcp/analysis_server.py:466-505, but the live role agent does not allow or request it.

Recommended action:

1. prevent the old tool from running in production;
2. validate the new implementation against the intended reference corpus;
3. wire the role agent to quick_ood_score or its successor;
4. keep the old code only in a labeled historical benchmark area if a past result depends on it;
5. record reference identity, hash, and sampling seed in every OOD result.

Changing the live scientific fallback is not treated as an unreviewed safe fix here; the owner should explicitly approve the cutover and re-evaluate affected results.

### DEP-02 — ATAC discovery silently simulates missing peaks

Severity: P1 scientific correctness
Disposition: fail closed in production; keep simulation only in demo fixtures

The agent-facing ATAC tool is registered through src/agenticcre/mcp/discovery_server.py:266-334 and allowed to the biologist at src/agenticcre/sdk_agents.py:204 and src/agenticcre/sdk_agents.py:279-280.

The loader describes itself as a placeholder and falls back when a BED file is missing at src/agenticcre/sdk/tools/atac_tools.py:221-240. The fallback generates randomized simulated peaks without a seed at src/agenticcre/sdk/tools/atac_tools.py:282-318. A real-data request can therefore appear successful while returning invented loci.

Recommended action: reject missing or invalid atlas assets on live paths. If simulation is useful for demos or tests, require an explicit simulation flag, deterministic seed, and structured simulated_data provenance.

### DEP-03 — Current comp-biologist allowlist names nonexistent motif tools

Severity: P2 workflow reliability
Disposition: remove stale names now; retain placeholder module only for compatibility

The role allowlist includes mcp__analysis__motif_scan and mcp__analysis__motif_interpret at src/agenticcre/sdk_agents.py:800-808. The current analysis server explicitly notes that these placeholders were removed and registers neither tool at src/agenticcre/mcp/analysis_server.py:568-572.

The remaining Python implementations are placeholders that return status not_configured at src/agenticcre/sdk/tools/motif_tools.py:1-24 and src/agenticcre/sdk/tools/motif_tools.py:29-126. The legacy ToolRegistry still registers them by default at src/agenticcre/sdk/tools/registry.py:440-445.

Recommended action: remove nonexistent names from the current role allowlist and remove placeholder tools from the legacy default registry. Direct users needing compatibility can receive an explicit deprecation error. Use the registered FIMO/JASPAR/TFMoDISco and motif-window tools instead.

### DEP-04 — Advertised active workflow launchers are broken

Severity: P1 onboarding and reproducibility
Disposition: restore and test, or archive and correct all callers

Two tracked symlinks have missing targets:

- scripts/design/design_all_celltypes.py points to absent scripts/design_all_celltypes.py;
- scripts/design/slurm/submit_all_celltypes.sh points to absent scripts/slurm_scripts/submit_all_celltypes.sh.

Current SLURM wrappers and the workflow guide still invoke them, including scripts/slurm/submit_all_celltypes.sh:138 and docs/guides/WORKFLOW.md:58-78, 277, and 319. Git history shows commit d90119b deleted the substantive design script during reorganization but retained the symlink.

The genome-wide path is also broken:

- scripts/genome-wide/run_genome_wide_prediction.py:66-72 imports four helpers not present in the installable predictor;
- the only located implementations are archived under _archive/scripts-2026-06/inspection/sanity_check_gtf.py:104, 129, 249, and 287;
- scripts/genome-wide/analyze_promoter_clusters.py:67 imports nonexistent agenticcre.analysis.clustering_analyzer;
- scripts/genome-wide/submit_genome_wide_prediction.sh:123-129 and 155-160 use pre-reorganization paths.

These launchers are broken rather than proven dead. The owner needs to choose whether to restore the prior implementation or formally retire the workflow.

### DEP-05 — Unknown objectives silently select simple scoring in the real ISM loop

Severity: P1 correctness and stale validation path
Disposition: validate at the public boundary after owner review

A recent helper rejects unknown objective modes at src/agenticcre/tools/zebrafish_decima_tools.py:1168-1179, and tests cover that helper at tests/unit/test_objective_sweep.py:20-25. The production greedy loop has its own dispatch and uses a generic final else to compute simple target-minus-background at src/agenticcre/tools/zebrafish_decima_tools.py:981-985. The public Python wrapper accepts arbitrary strings.

This is a duplicated implementation where a newer fail-loud behavior did not reach the production path. Add a boundary validation test against optimize_sequence itself. Because the mode validation can turn a previously successful but mislabeled run into an error, the audit records it for explicit scientific approval rather than silently changing behavior.

## Deprecation and stale-code register

| ID | Item | Evidence | Classification | Recommended action |
|---|---|---|---|---|
| D01 | Original agents package, planner, and tool discovery | Primary runtime is AgenticCREAgent. MetaAgent execution is a mock that reports completion at src/agenticcre/agents/meta_agent.py:393-432. | legacy prototype | Quarantine behind a clearly documented legacy namespace. Preserve until examples and external imports are checked. |
| D02 | WorkflowCoordinator | Class and self-demo exist at src/agenticcre/agents/coordinator.py:175 and 411; no repository consumer was found despite the module claim. | dead internal prototype, external use uncertain | Delete after a compatibility notice or owner confirmation. |
| D03 | Conflicting get_all_agents APIs | Current roles come from src/agenticcre/sdk_agents.py:1384-1404. The sdk package lazily exports the legacy function at src/agenticcre/sdk/__init__.py:43-76. | conflicting generations | Keep compatibility, deprecate the legacy export, and add an unambiguous current-role API. |
| D04 | Deprecated specialist factories and shim | Duplicate factory bodies remain at src/agenticcre/sdk_agents.py:935, 1013, and 1088; get_all_specialists shim is at 1407-1435. | deprecated compatibility | Keep shim through a documented window, then remove duplicate bodies from live core. |
| D05 | Standalone CODA/Malinois tools | Explicit deprecation at src/agenticcre/sdk/tools/coda_tools.py:1-6 and src/agenticcre/tools/coda_tools.py:1-6; explicit-only registration at src/agenticcre/sdk/tools/registry.py:384-404 and exclusion at 467-474. | deprecated reproduction-only | Keep in a clearly named benchmark or legacy extra; do not restore to defaults. |
| D06 | CODA-style bending objectives | Implemented at src/agenticcre/tools/zebrafish_decima_tools.py:500-523, 675-726, and 916-943. Negative benchmark evidence is in docs/research/MHB-benchmark.md:9-22 and 267-292. Active MCP enum omits them at src/agenticcre/mcp/optimization_server.py:132-143. | failed experiment required for reproduction | Quarantine and label failed-transfer/benchmark-only. Preserve direct benchmark scripts and expected outputs. |
| D07 | Temporal special objective modes | temporal_log_gap and baseline_temporal_log_gap are low-level/research-only at src/agenticcre/tools/zebrafish_decima_tools.py:740-810 and 944-970; one defaults to a specific result file at 778-784. | experimental and data-coupled | Keep outside production selection; require explicit baseline input and hash. |
| D08 | SA, stochastic hill climbing, AdaLead, FastSeqProp | Implementations begin at src/agenticcre/tools/zebrafish_decima_tools.py:1188, 1424, 1612, and 2034 and are not MCP-exposed. | research optimizers | Preserve as benchmark implementations; eventually separate from the production oracle class. |
| D09 | Incomplete FastSeqProp surface | batch_size is documented as unused at src/agenticcre/tools/zebrafish_decima_tools.py:2049 and 2085; actual input is batch one at 2203-2206; objective support differs between differentiable and hard evaluators at 1985-2032 and 2243-2259. | experimental incomplete | Quarantine. Preserve parameters for compatibility but reject unsupported modes consistently and remove false capability claims. |
| D10 | Placeholder motif tools | Placeholder results at src/agenticcre/sdk/tools/motif_tools.py:1-126; default legacy registration at src/agenticcre/sdk/tools/registry.py:440-445; current MCP removal at src/agenticcre/mcp/analysis_server.py:568-572. | superseded placeholder | Remove from live allowlists/default registration now; retain a deprecation stub only if external callers require it. |
| D11 | Old Polygraph generation | Missing assets and synthetic fallback at src/agenticcre/sdk/tools/polygraph_tools.py:32-36, 218-225, and 300-334; active exposure at src/agenticcre/mcp/analysis_server.py:392-428. | superseded and unsafe | Stop exposure; quarantine and document any historical outputs that used it. |
| D12 | ZebrafishSpecificityLoss | Its demonstration states equality with SimpleLoss(lambda=1) at src/agenticcre/design/zebrafish_loss.py:209-226; no imports/tests found; not exported at src/agenticcre/design/__init__.py:56-90. | duplicate/dead | Delete after checking external/public references and updating two documentation references. |
| D13 | TFBS similarity option | Listed but raises NotImplementedError at src/agenticcre/similarity/similarity_computer.py:233-265. | unimplemented feature flag | Remove from advertised valid methods or label unavailable. |
| D14 | atac_peaks seed strategy | Included as valid, then raises NotImplementedError at src/agenticcre/utils/explore.py:435-470. | stale feature flag | Remove from advertised choices until implemented. |
| D15 | Jupytext notebook inside installable package | Import-time directory creation and data loading at src/agenticcre/analysis/gene_similarity_analysis.py:67-76 and 102-124. | misplaced research script | Move to notebooks or scripts after preserving its environment and outputs. Do not import as library code. |
| D16 | Genome-wide pipeline | Missing imports and obsolete submission paths described in DEP-04. | broken/unclear | Quarantine unless owner confirms it is active; restoration requires smoke tests. |
| D17 | Design workflow symlinks | Missing targets plus live guide and wrapper references described in DEP-04. | broken, not dead | Owner decision: restore predecessor implementation and test it, or archive every caller and update docs. |
| D18 | AutoDesign V4-V8 generations and jobs | V8 status ambiguity at auto_design/v8/program_mhb.md:12-24; jobs call removed scripts in a hard-coded worktree at auto_design/benchmark/seed42_mhb/job_sa.sh:8-19. | historical research artifacts | Preserve prompts/configs/results; archive stale launch wrappers and add an immutable chronology README. |
| D19 | Stale scripts map | scripts/README.md:33-55 describes directories archived in June; archive record is at _archive/scripts-2026-06/README.md:7-15. | stale documentation | Safe documentation correction. |
| D20 | One-off design scripts | Hard-coded checkpoints/loci at scripts/design/design_muscle_enhancer_similarity_weighted.py:54-65 and zebrafish counterpart at 41-60; older DesignAgent use remains. | legacy experiments | Quarantine and document as historical, not onboarding entry points. |
| D21 | Two path resolver generations | src/agenticcre/paths.py:1-19 claims single-source status; runtime imports data/paths.py, including src/agenticcre/agent.py:47 and src/agenticcre/sdk/tools/decima_tools.py:37. | incomplete migration | Keep both until a tested migration; do not call either dead. |
| D22 | Legacy LLMBackend runtime | The primary agent bypasses it, but --engine legacy still reaches AgenticCREClient at src/agenticcre/cli/main.py:483-497. | legacy supported | Do not delete. Decide whether provider neutrality or the role-based harness is the long-term product, then publish a migration plan. |
| D23 | Hard-coded version surfaces | CLI advertises 0.1.0 while sdk.__version__ is 0.2.0 and installed metadata resolved as 0.0.0 during review. | stale duplicated metadata | Derive all version surfaces from package metadata after fixing build/version configuration. |
| D24 | Empty regression tier | tests/regression contains only __init__.py. | stale structure or unimplemented intent | Populate with benchmark-safe numerical contracts or remove the advertised distinction from test docs. |

## CODA and bending-function conclusion

The owner hypothesis is confirmed with an important qualification.

CODA/Malinois integration is explicitly deprecated. CODA-inspired bending objectives remain directly callable in the low-level DanioDecima optimizer and are exercised by benchmark scripts such as scripts/run-ISM/run_mhb_bent_min_gap.py:123-138. Repository benchmark evidence concludes that the bent variants collapsed target activity or failed to transfer in the many-background setting at docs/research/MHB-benchmark.md:9-22 and 267-292 and docs/lessons/objective-function-evaluation-protocol.md:79-86.

The current primary agent cannot select those modes because active MCP schemas expose only the non-bent objective set at src/agenticcre/mcp/optimization_server.py:132-143. CLAUDE.md:173 saying all bent modes are available is therefore true only for direct low-level Python use.

Disposition:

- production: exclude;
- manuscript reproduction: preserve;
- documentation: label failed-transfer and benchmark-only;
- code organization: eventually extract from the production oracle/ISM class after exact regression tests;
- deletion: not recommended.

The evidence supports log_gap as the empirical default, not an architectural universal. Even that name has incompatible implementations across Decima, gReLU, CLI, and QC, as detailed in the reproducibility review.

## Dependency candidates

Static reference search found candidates for dependency restructuring, not immediate deletion:

| Dependency or group | Evidence | Recommendation |
|---|---|---|
| jupytext | No runtime source import; used as notebook tooling | Move to a notebook/development extra after verifying contributor workflows. |
| h5py | No direct source import found | Verify whether external model stacks require it before removal. |
| anthropic and openai | Used by legacy provider backends at src/agenticcre/llm/backends/claude.py:97 and src/agenticcre/llm/backends/openai.py:93 | Keep while legacy multi-provider engine is supported; later move to a provider extra. |
| pytorch-lightning versus lightning | pyproject.toml:34 declares pytorch-lightning, while src/agenticcre/tools/zebrafish_decima_tools.py:197 imports lightning | Test a clean DanioDecima environment; declare the actual direct package rather than relying on ambient installs. |
| gReLU, Decima, Polygraph, plotting, sklearn, requests, Biopython, pyfaidx, editdistance | Source modules import these but the main project metadata does not model them coherently | Define capability extras and test each extra in a clean environment. Do not simply add mutable latest dependencies. |

Unused-dependency removal is deferred because model libraries often import assets and plugins dynamically and because the documented HPC environment is shared rather than isolated.

## Git-history signal

History supports the classifications:

- commit 2feb064 made AgenticCREAgent primary and described the custom client as legacy;
- the legacy custom client last received substantial work in March 2026, while agent.py and sdk_agents.py changed through June 2026;
- agents/coordinator.py is largely dormant since December 2025;
- commit 4869d8d already removed an older retired generation, showing intentional infrastructure retirement;
- bent modes entered in commit 7e6c8d6 on 2026-03-03;
- log-gap became default in commit dca2dba on 2026-03-16;
- commit d90119b introduced the broken design symlink state;
- commit f6b1e55 archived dormant AutoDesign runners without reconciling all live benchmark wrappers.

Dormancy is supporting evidence, not the sole reason for deletion.

## Immediate disposition summary

### Remove from live exposure after focused tests

- nonexistent motif_scan and motif_interpret allowlist entries;
- placeholder motif tools from the legacy default registry;
- obsolete Polygraph scoring after the real-reference path is validated;
- simulated ATAC fallback from production discovery;
- stale advertised methods that immediately raise NotImplementedError.

### Quarantine and preserve

- CODA/Malinois integration;
- CODA-inspired bent objectives;
- temporal research modes;
- SA, stochastic hill climbing, AdaLead, and FastSeqProp;
- AutoDesign prompt/config/result generations;
- the original agents/planning/discovery stack until public compatibility is decided;
- broken genome-wide and design workflows until the owner chooses restoration or retirement.

### Delete only after compatibility confirmation

- WorkflowCoordinator;
- ZebrafishSpecificityLoss;
- stale AutoDesign launch/retry wrappers that reference only removed runners and worktrees.

The highest-leverage deprecation rule is simple: preserve failed scientific evidence, but never let benchmark scaffolding, placeholder tools, or synthetic fallbacks masquerade as production biology.
