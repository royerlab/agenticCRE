# Executive Summary

## Bottom line

AgenticCRE is a capable, fast-moving research system with more engineering depth than most manuscript-oriented codebases: more than 1,400 tests, explicit MCP tool boundaries, SLURM routing, role reports, construct handling, rich audit logs, and carefully preserved negative-result experiments.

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
| Unit/component engineering | Good | 1,427 post-fix non-E2E tests passed, with strong schema, routing, report, hook, construct, and wrapper coverage. |
| End-to-end workflow confidence | Mixed | Integration tests are largely mocked compositions; three E2E tests assert smoke-level completion rather than pinned science. |
| Scientific correctness controls | High risk | Objective identity drifts, improvement mixes units, production ISM semantics are uncharacterized, and live missing-data paths synthesize evidence. |
| Reproducibility | Not publication-ready | No immutable environment lock, complete run manifest, verified data/model release, or self-contained one-command manuscript regeneration. |
| Architecture | Promising but leaky | MCP is a useful seam, but workflow state, metrics, result extraction, data paths, model dispatch, and provider support are not stable contracts. |
| Security | Mixed | No credential was detected and subprocess/YAML practices are sound; LLM-controlled paths, raw Bash/Write, executable assets, and full env inheritance need hardening. |
| Documentation/onboarding | Mixed | Main docs are readable but materially stale; CODEBASE.md/ONBOARDING.md are absent and CLAUDE.md is ignored. |
| Deprecation hygiene | Mixed | CODA is appropriately excluded from defaults, but live stale tools, duplicate agent generations, placeholders, and broken launchers remain. |

## Top findings, ranked

| Rank | Severity | Finding | Evidence and decision |
|---:|---|---|---|
| 1 | P0 | The active old Polygraph path can replace absent biological references with unseeded synthetic embeddings and return an ordinary-looking score. | `src/agenticcre/sdk/tools/polygraph_tools.py:218-225,300-334`; active role wiring at `src/agenticcre/sdk_agents.py:656,800-805`. Cut over to the fail-closed implementation and audit historical runs. |
| 2 | P1 | `log_gap` is not one metric: implementations differ by formula, log base, epsilon, and background aggregation, while default Decima improvement mixes raw-gap and log-gap units. | `src/agenticcre/sdk/tools/decima_tools.py:507-590`; `src/agenticcre/tools/zebrafish_decima_tools.py:971-975`; `src/agenticcre/tools/grelu_tools.py:369-386,441-445`. Establish a versioned objective contract before comparing runs. |
| 3 | P1 | A live ATAC tool silently generates random simulated peaks when its BED asset is absent. | `src/agenticcre/sdk/tools/atac_tools.py:221-240,282-318`. Fail closed in production and label simulation explicitly. |
| 4 | P1 | Manuscript results cannot be regenerated from a clean host with immutable model, data, environment, and run identity. | `src/agenticcre/data/data_manifest.yaml:1-34,126-230`; `src/agenticcre/hooks.py:566-595,723-749`; `analysis/mhb-optimizer-benchmark/README.md:37-76`. Build a release manifest and one-command figure pipeline. |
| 5 | P1 | Human approval is prompt policy, not a code-enforced boundary; headless execution can auto-approve. | `src/agenticcre/agent.py:137-147,595-617`; `src/agenticcre/sdk/prompts.py:373-427`. Represent approval as typed state and gate costly tools in code. |
| 6 | P1 | The optimizer contract is scientifically underspecified: production greedy ISM must mutate even when all neighbors are worse, unknown objectives can fall back silently, seed omission duplicates seed 42, and result fields are inconsistent. | `src/agenticcre/mcp/optimization_server.py:221-300`; `src/agenticcre/sdk/tools/decima_tools.py:501-590`; `src/agenticcre/tools/zebrafish_decima_tools.py:834-1058`. Characterize, decide, and version these semantics before changing them. |
| 7 | P1 | The claimed model/provider/data agnosticism is partial: the primary role runtime bypasses `LLMBackend`, and oracle/optimizer/model selection uses closed dispatch plus model-specific results. | `src/agenticcre/llm/backend.py:25-170`; `src/agenticcre/agent.py:34-45,442-466`; `src/agenticcre/mcp/prediction_server.py:287-412`; `src/agenticcre/mcp/optimization_server.py:891-1015`. Narrow the paper claim or introduce tested protocols. |
| 8 | P1 | Role completion and result extraction can degrade silently: session workspaces are optional, missing reports can become `None`, and generic tool activity can imply success. | `src/agenticcre/agent.py:1081-1159,1774-1778,1949-1958`. Require a run workspace and validate typed terminal results. |
| 9 | P1 | The LLM execution boundary is over-privileged: role agents receive raw file/shell tools under permission bypass, and MCP children inherit the full environment. | `src/agenticcre/sdk_agents.py:261-274,481-491,789-799`; `src/agenticcre/agent.py:442-465`; `src/agenticcre/mcp/server_runner.py:52-64`. Apply least privilege and explicit environment allowlists. |
| 10 | P2 | Migration/deprecation state is unclear: CODA negative-result code must be preserved for provenance, while stale agent generations, placeholders, and broken launchers remain discoverable as if current. | `docs/research/MHB-benchmark.md:273-292`; `src/agenticcre/sdk/agent_definitions.py:1-20`; `scripts/slurm/submit_all_celltypes.sh:138`; `scripts/genome-wide/run_genome_wide_prediction.py:66-72`. Publish a support matrix and quarantine research artifacts. |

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
9. Run the fast audit command with NO_COLOR unset. The reviewed post-fix result is 1,427 passed, 3 skipped, and 4 deselected; see reviews/00_PROGRESS.md for the exact command.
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
