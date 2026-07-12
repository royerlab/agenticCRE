# Executive Summary

## Bottom line

AgenticCRE is a capable, fast-moving research system with more engineering depth than most manuscript-oriented codebases: a 1,417-test suite, explicit MCP tool boundaries, SLURM routing, role reports, construct handling, rich audit logs, and carefully preserved negative-result experiments.

It is not yet ready to support a strong claim of a model-agnostic, data-agnostic, scientifically reproducible framework without qualification.

The primary risks are scientific semantics and provenance, not ordinary code style:

- a live, role-mandated Polygraph path silently replaces missing biological references with unseeded synthetic data;
- a live ATAC path can similarly return simulated peaks;
- values called log_gap differ across Decima, gReLU, prediction, QC, CLI, and Pareto layers;
- default Decima improvement subtracts scores in different units;
- model/data/environment/run identity is not sufficient to regenerate manuscript results;
- human approval is prompt policy rather than a code-enforced invariant.

The software is best described as a strong alpha research platform with a credible architecture direction, not yet a publication-grade reproducibility package.

The review baseline is commit 7fa971c on analysis/notochord-temporal-daniocell, not the owner-reported obj-functions branch. That baseline decision must be confirmed before this audit is treated as the final manuscript-code review.

## Health snapshot

| Area | Assessment | Why |
|---|---|---|
| Unit/component engineering | Good | 1,410 non-E2E tests passed, with strong schema, routing, report, hook, construct, and wrapper coverage. |
| End-to-end workflow confidence | Mixed | Integration tests are largely mocked compositions; three E2E tests assert smoke-level completion rather than pinned science. |
| Scientific correctness controls | High risk | Objective identity drifts, improvement mixes units, production ISM semantics are uncharacterized, and live missing-data paths synthesize evidence. |
| Reproducibility | Not publication-ready | No immutable environment lock, complete run manifest, verified data/model release, or self-contained one-command manuscript regeneration. |
| Architecture | Promising but leaky | MCP is a useful seam, but workflow state, metrics, result extraction, data paths, model dispatch, and provider support are not stable contracts. |
| Security | Mixed | No credential was detected and subprocess/YAML practices are sound; LLM-controlled paths, raw Bash/Write, executable assets, and full env inheritance need hardening. |
| Documentation/onboarding | Mixed | Main docs are readable but materially stale; CODEBASE.md/ONBOARDING.md are absent and CLAUDE.md is ignored. |
| Deprecation hygiene | Mixed | CODA is appropriately excluded from defaults, but live stale tools, duplicate agent generations, placeholders, and broken launchers remain. |

## Top findings, ranked

### 1. Live scientific QC can fabricate its reference population — P0 if used

The active comp-biologist requires polygraph_score at src/agenticcre/sdk_agents.py:656 and 800-805, and the MCP server exposes it at src/agenticcre/mcp/analysis_server.py:392-428. When absent reference files cannot load, src/agenticcre/sdk/tools/polygraph_tools.py:218-225 and 300-334 generate unseeded synthetic references and return a normal-looking score.

A newer fail-closed, seeded implementation exists at src/agenticcre/polygraph/reference.py:47-101 and scoring.py:27-170 but is not the role's path.

Immediate owner action: determine whether any manuscript or candidate-selection run used the old score; stop the live fallback, validate the new reference corpus, and rerun or label affected evidence.

### 2. The same metric name does not mean the same scientific quantity — P1

Core ISM uses natural log, epsilon 0.1, and mean background at src/agenticcre/tools/zebrafish_decima_tools.py:971-975. decima_predict uses base-2 and a 1e-8 clamp at src/agenticcre/sdk/tools/decima_tools.py:274-294. QC and CLI use epsilon 0.01 at src/agenticcre/sdk/qc.py:359-372 and src/agenticcre/cli/stream.py:667-676. gReLU maps log_gap to raw subtraction with maximum background at src/agenticcre/tools/grelu_tools.py:369-386 and 441-445.

The default Decima wrapper also computes start_score as raw T-B at src/agenticcre/sdk/tools/decima_tools.py:507-524 and subtracts it from an objective-specific best score at 577-590.

Immediate owner action: define a typed ObjectiveSpec and approve a metric migration before comparing models or publishing improvements.

### 3. Missing ATAC data can become randomized peaks — P1

The agent-facing tool is live through src/agenticcre/mcp/discovery_server.py:266-334. Missing BED data triggers a placeholder simulation at src/agenticcre/sdk/tools/atac_tools.py:221-240 and unseeded randomized peaks at 282-318.

Immediate owner action: fail closed in production and keep simulation only in explicit seeded demo/test mode.

### 4. Manuscript results are not clean-host reproducible — P1

The data manifest is explicitly draft and leaves checkpoint locations, hashes, licenses, public records, and genome decisions unresolved at src/agenticcre/data/data_manifest.yaml:1-34 and 126-230. Packaging has broad lower bounds and no lock at pyproject.toml:29-53. Run metadata records goal/model/time/cost but not code, environment, checkpoint, data, seed, metric, or construct identity at src/agenticcre/hooks.py:566-595 and 723-749.

The benchmark guide reuses outputs from another worktree and unequal budgets at analysis/mhb-optimizer-benchmark/README.md:37-74; figure provenance remains TBD at docs/manuscript/figure-provenance.md:16-35.

Immediate owner action: fund one publication-reproducibility workstream covering immutable artifacts, environments, run manifests, raw trajectories, and one command per figure/table.

### 5. Human approval is not an enforced invariant — P1

The parent can call every MCP namespace at src/agenticcre/agent.py:137-147. Approval exists as prompt prose at src/agenticcre/sdk/prompts.py:373-427, can be skipped for specific requests, and headless paths auto-answer every AskUserQuestion at src/agenticcre/agent.py:595-617. There is no Plan, Approval, or Launch state or approval token.

Immediate owner action: add a typed plan and code gate before expensive/high-risk tools; retain headless mode as an explicit, auditable policy rather than an implicit exception.

### 6. Optimizer orchestration has result-affecting contract bugs — P1

The multi-seed schema has no RNG seed, omitted starts all use generator seed 42, and the wait tool reads final_score while Decima returns best_score at src/agenticcre/mcp/optimization_server.py:221-300 and src/agenticcre/sdk/tools/decima_tools.py:501-505, 577-590.

The production greedy loop never scores the current sequence and always applies the best neighbor even when all mutations are worse at src/agenticcre/tools/zebrafish_decima_tools.py:834-856 and 997-1058. Unknown modes silently become simple in that loop at 981-985 despite a fail-loud helper elsewhere.

Immediate owner action: characterize current trajectories first, then approve seed, winner, validation, and stay-put semantics as scientific changes.

### 7. The model-/data-agnostic claim is only partial — P1/P2

The provider-neutral LLMBackend is real at src/agenticcre/llm/backend.py:25-170, but only AgenticCREClient consumes it. The primary role-based AgenticCREAgent imports Claude SDK types directly at src/agenticcre/agent.py:34-45 and constructs ClaudeAgentOptions at 442-466.

Prediction and optimization are closed dispatch maps at src/agenticcre/mcp/prediction_server.py:287-343 and optimization_server.py:899-1015. Adding an oracle also touches prompts, schemas, routing, registry, result extraction, construct/data logic, and tests. Two path resolvers disagree at src/agenticcre/paths.py:1-19 and src/agenticcre/data/paths.py:31-95.

Recommended claim today: one framework supports multiple concrete models and a legacy multi-provider loop; stable plug-in contracts and provider-neutral role orchestration are future work.

### 8. Default role handoff and result assembly can silently degrade — P1

Role reports require a session directory, but default CLI/API runs may not create one; master assembly then returns None at src/agenticcre/agent.py:1774-1778. Result extraction recognizes concrete legacy tool names rather than several active generic/multi-seed/mammalian tools at src/agenticcre/agent.py:1081-1159. Any tool activity can still imply completed/success at 1949-1958.

Immediate owner action: allocate a workspace for every run and require normalized result validity for success.

### 9. Security authority exceeds the workflow's needs — P1/P2

All roles receive Read, Write, and Bash at src/agenticcre/sdk_agents.py:261-274, 481-491, and 789-799, while the SDK uses bypassPermissions at src/agenticcre/agent.py:442-465. Every MCP server receives the entire parent environment at src/agenticcre/mcp/server_runner.py:52-64. Checkpoints/references cross executable trust boundaries through weights_only=False, external sys.path, pickle, and trust_remote_code.

The review branch fixes the concrete synthesis path traversal in commit 0d12e08. The larger least-privilege and asset-verification work remains.

### 10. Deprecation and documentation need explicit ownership — P2

CODA/Malinois is explicitly deprecated and active MCP schemas exclude bending, while benchmark scripts still need it. That is the correct preserve-but-quarantine disposition, supported by src/agenticcre/tools/zebrafish_decima_tools.py:675-726 and docs/research/MHB-benchmark.md:267-292.

By contrast, placeholder motif tools, three agent generations, two get_all_agents APIs, broken design symlinks, missing genome-wide helpers, stale AutoDesign wrappers, and an import-side-effect notebook remain ambiguous live surfaces. Public docs previously reported four/41 or six/58 tools, linked missing/ignored onboarding files, and overstated test mocking and capabilities.

The review branch corrects the highest-confidence public text and removes nonexistent active motif permissions; architecture retirement still needs a published compatibility plan.

## If you fix only three things

### 1. Establish a scientific trust boundary

Stop synthetic Polygraph/ATAC behavior on live paths, inventory affected historical runs, define one ObjectiveSpec, correct score-unit reporting, and explicitly decide production ISM/seed semantics.

This is the minimum required to trust rankings and manuscript numbers.

### 2. Build the publication reproduction package

Publish immutable model/data records and environment locks, record a complete run manifest, retain raw trajectories, and make each figure/table reproducible from a documented command on a clean host.

This is the minimum required for external scientific scrutiny.

### 3. Enforce workflow contracts in code

Create typed Plan/Approval, Oracle/Optimizer result, and session workspace contracts. Gate expensive tools on approval, normalize results, and make success/report provenance explicit.

This is the minimum required for the agent layer to be reliable rather than prompt-cooperative.

## What is working well

- Six stdio MCP servers provide a useful transport and permission-naming seam.
- Role separation is conceptually clear and role reports/MasterReport are valuable audit artifacts.
- SLURM routing uses argv subprocesses and has focused path/resource tests.
- The construct registry and Borzoi context builder are concrete reusable domain boundaries.
- Dated Census access is a good reproducibility choice.
- The test suite is broad and fast enough for daily development.
- Benchmark documents are unusually candid about negative results, unequal budgets, and limitations.
- The repository preserves failed experiments instead of rewriting scientific history.

These strengths make the recommended remediation realistic; this is not a rewrite recommendation.

## Onboarding TL;DR for a new engineer

1. Confirm the intended baseline. This review started from 7fa971c on analysis/notochord-temporal-daniocell, not obj-functions.
2. On the reviewed HPC host, run source scripts/activate_grelu.sh. A bare shell and direct conda activation are insufficient.
3. The default path is CLI → StreamingUI → AgenticCREAgent → Claude Agent SDK → three Task roles → six stdio MCP servers → wrappers/router → oracle/optimizer.
4. The older AgenticCREClient is still supported and is the only path using LLMBackend/OpenAI/Ollama.
5. tools/zebrafish_decima_tools.py contains the real DanioDecima plus greedy ISM implementation; sdk/tools/decima_tools.py is its public wrapper.
6. Always provide a run/log directory for role-based work until every run gets an automatic workspace.
7. Treat score names as untrusted without formula/epsilon/aggregation metadata. The optimizer's canonical Decima log-gap is natural log with epsilon 0.1.
8. Do not use old polygraph_score or accept ATAC results without confirming real reference assets.
9. Run the fast audit command with NO_COLOR unset. The reviewed post-fix expectation is established during final verification in reviews/00_PROGRESS.md.
10. Read reviews/02_ARCHITECTURE.md, 03_MODULE_MAP.md, and 04_DEPRECATION_AUDIT.md before changing prompts, tools, objectives, or agent registration.

## Safe fixes on this branch

The review branch contains conservative fixes only:

- synthesis path containment and traversal tests;
- hermetic NO_COLOR testing;
- removal of nonexistent active motif permissions;
- sequential session environment restoration;
- canonical batched-question and real batch-mode handling;
- factual public documentation corrections;
- additive DesignResult status serialization;
- exact tests for current objective formulas.

See reviews/08_CHANGES_MADE.md for commit hashes and verification. None changes scientific numerics.

## Immediate owner questions

1. Did any manuscript/candidate-selection run use old polygraph_score or simulated ATAC output?
2. Is forced-worse greedy ISM intentional, and what is the canonical objective specification?
3. Which DanioDecima checkpoint, data snapshots, raw trajectories, and figure outputs are manuscript-canonical?
4. Is provider-neutral role-based orchestration part of the current paper claim, or only future scope?
5. Should the broken design/genome-wide workflows be restored or formally archived?
6. Is 7fa971c the intended audit baseline?

The full 60-item backlog is in reviews/07_RECOMMENDATIONS.md.
