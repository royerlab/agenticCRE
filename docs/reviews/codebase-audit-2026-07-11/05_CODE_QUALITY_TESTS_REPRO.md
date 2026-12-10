# Code Quality, Tests, and Scientific Reproducibility

## Overall assessment

The repository has an unusually broad unit-test surface for research software: 1,417 tests collect, and the non-E2E suite completes in under a minute in the documented HPC environment. That breadth is valuable, especially around schemas, CLI behavior, report assembly, MCP registration, routing, and mocked wrappers.

It does not yet provide strong confidence in the manuscript-level scientific claims. Most tests verify plumbing or mocked shape contracts. The exact objective formulas, production greedy loop, missing-data failure modes, cross-model metric equivalence, checkpoint/data identity, and one-command benchmark reproduction are not locked down.

The most urgent issue is not conventional style debt. It is semantic duplication: the same scientific concept is independently implemented in the oracle, SDK wrapper, gReLU adapter, QC, CLI, Pareto ranking, and benchmark scripts. Tests often validate each local implementation without asserting that the meanings agree.

Unless explicitly labeled post-fix, results and line references in this document describe baseline commit 7fa971c.

After the safe fixes, the audited non-E2E command passes 1,427 tests with 3 skipped, 4 deselected, and 17 warnings in 45.94 seconds. Commit f92d26e makes the NO_COLOR test hermetic, and commit 9e2dfa3 adds exact characterization tests for the current objective formulas; neither changes scientific numerics.

## Verification performed

### Environment and import

The documented HPC activation helper succeeds:

    source scripts/activate_grelu.sh

It activates Python 3.10.16 from the shared gReLU environment and prepends the current checkout's src directory. Importing agenticcre and displaying the package CLI help succeed.

Direct conda activation without the helper is insufficient on this host: an R-provided libstdc++ shadows the conda library and SciPy requires GLIBCXX_3.4.30. The helper's module and LD_LIBRARY_PATH ordering at scripts/activate_grelu.sh:21-42 is therefore operationally required, not optional setup polish.

### Test results

Collection:

- 1,417 tests collected in 7.05 seconds.

Audited non-E2E command:

    env -u NO_COLOR PYTHONDONTWRITEBYTECODE=1 TEST_MODE=fast pytest tests -m "not e2e and not slow" -q -p no:cacheprovider

Result:

- 1,410 passed;
- 3 skipped;
- 4 deselected;
- 17 warnings;
- 41.95 seconds.

An earlier unit-only run under the review shell's ambient NO_COLOR variable produced 1 failure, 1,106 passes, and 1 skip. tests/unit/test_theme.py:153-156 assumes color autodetection while src/agenticcre/cli/theme.py:100-119 intentionally honors NO_COLOR. Unsetting the environment variable makes the test pass. This is a non-hermetic test, not a product failure.

The fast-feedback time remains reasonable, but published expectations are stale: pyproject.toml:149 calls unit tests less than ten seconds, Makefile:151-162 advertises fast tests below one second, and tests/README.md:8-24 advertises units below ten seconds.

### Build and environment checks

- python -m build --no-isolation fails because the documented active environment lacks the declared build dependency setuptools_scm[toml]>=3.4 from pyproject.toml:1-6.
- pip check reports unrelated concord-sc dependency gaps in the shared environment. This does not establish an AgenticCRE defect, but it proves the shared environment is not a clean reproducibility artifact.
- Package version surfaces disagree: CLI 0.1.0, sdk 0.2.0, distribution metadata 0.0.0, and no agenticcre.__version__.

## Test architecture assessment

### What is well covered

| Area | Evidence of useful coverage | Confidence |
|---|---|---|
| CLI routing and SDK/legacy selection | tests/unit/test_cli_design_engine.py and tests/test_cli.py | good for command dispatch |
| MCP registration and schemas | tests/unit/test_mcp_servers.py, test_schema_utils.py, test_synthesis_server.py | good for enumerated schema behavior |
| SLURM routing/path translation | tests/unit/test_execution_routing.py, test_slurm_executor_paths.py, test_slurm_tool_configs.py | good mocked boundary coverage |
| Result/report coercion and Pareto assembly | tests/unit/test_master_report_coercion.py, test_master_report_pareto.py, tests/integration/test_role_based_workflow.py | good serialization/report coverage |
| Hooks, reasoning, transcript partitioning | tests/unit/test_hooks.py, test_reasoning_capture.py, test_subagent_transcript.py, tests/integration/test_hook_propagation.py | good observability coverage |
| Construct and Borzoi context | tests/unit/test_construct_registry.py, test_scaffold_registry.py, test_borzoi_context.py | good deterministic domain-helper coverage |
| Wrapper availability and optional dependencies | broad unit tests under tests/unit | useful, though often shape-only |

### TEST_MODE does less than its documentation claims

tests/config.py:1-8 and 26-36 describes FAST, STANDARD, and FULL as global fidelity modes in which external tools are automatically mocked or passed through. The implementation creates a MockToolRegistry only when a test explicitly requests that fixture at tests/conftest.py:450-505. The pytest hook at tests/conftest.py:556-580 merely adds skip markers.

Production code does not consult TEST_MODE. Tests that import or instantiate a real wrapper without requesting the fixture can still reach external libraries, files, or services. tests/README.md:20-32 and CONTRIBUTING.md:85 therefore overstate isolation.

Recommended action: either install a session-level, explicit dependency-injection fixture that all relevant tests use, or rewrite the docs to say TEST_MODE controls marker skipping and the optional mock registry, not global interception.

### Integration tests are mostly component compositions

- tests/integration/test_agent_loop.py:1-10 and 302-343 exercises the legacy/custom parser and mocked data flow.
- tests/integration/test_sdk_full_workflow.py:25-89 manually invokes mocked MCP and hooks rather than executing a real Claude SDK plus stdio MCP loop.
- tests/integration/test_role_based_workflow.py thoroughly tests report assembly, but constructs reports on disk rather than exercising the LLM-driven handoff.
- tests/integration/test_hook_propagation.py includes a real SDK-marked path, but the normal non-E2E suite does not establish a complete live agent workflow.

These tests are valuable. Their names should not be interpreted as proof that the default clarify-to-launch runtime works end to end.

### E2E coverage is smoke-only

The only E2E file contains three tests at tests/e2e/test_muscle_enhancer.py:45-134. It is gated on both ANTHROPIC_API_KEY and CUDA at tests/e2e/test_muscle_enhancer.py:24-43. That gate ignores Claude CLI authentication supported elsewhere. tests/run_e2e_slurm.sh:45-68 and 82-92 uses the mutable shared environment and may skip without a key.

The E2E assertions check broad completion, presence of a sequence, and tool-name substrings. They do not pin or assert:

- model/checkpoint identity;
- data snapshot/hash;
- objective specification;
- seed/start sequence;
- exact score;
- allowed score tolerance;
- approval event;
- structured clarifications;
- expected role reports;
- output manifest completeness.

No E2E test currently protects the manuscript claims from semantic drift.

### Regression tier is empty

tests/regression contains only __init__.py. This is an important gap for a research codebase whose acceptable refactor criterion is unchanged benchmark numerics.

## Scientific correctness findings

### CQ-01 — Default Decima improvement mixes incomparable units

Severity: P1

decima_optimize defaults to objective_mode log_gap at src/agenticcre/sdk/tools/decima_tools.py:353-380. Before calling the optimizer, it always computes start_score as raw target mean minus background mean at src/agenticcre/sdk/tools/decima_tools.py:507-524. The optimizer returns its selected objective score, and the wrapper reports improvement as best_score minus start_score at src/agenticcre/sdk/tools/decima_tools.py:577-590.

For the default, this subtracts a raw expression gap from a logarithmic gap. The value is dimensionally invalid and can misstate both sign and magnitude.

No wrapper-level contract test catches it. The correction changes reported scientific output, so this audit does not apply it as a safe fix. Owner-approved remediation should:

1. compute initial and final scores with one shared ObjectiveSpec;
2. retain raw target/background/gap under explicit names;
3. persist formula, epsilon, background aggregation, and log base;
4. add a regression fixture covering current and corrected output migration.

### CQ-02 — gReLU log_gap is not the Decima log-gap objective

Severity: P1

gReLU maps objective log_gap to compare_func subtract at src/agenticcre/tools/grelu_tools.py:369-386. It aggregates targets by mean and off-targets by maximum at 378-385. The final pooled target/background calculations repeat mean/max at 441-445. That is raw T minus max(B), not log(T+epsilon) minus log(mean(B)+epsilon).

The SDK wrapper nevertheless presents log_gap as the shared objective at src/agenticcre/sdk/tools/grelu_tools.py:121-176. tests/unit/test_grelu_tools.py:411-436 enshrines the subtract mapping and contains a weak assertion that passes when the attribute merely exists.

This is a central failure of the model-agnostic claim: benchmark values with the same label are not comparable across oracles. Do not silently change gReLU numerics. Introduce explicit names or one cross-backend metric adapter, validate both against stored predictions, and update manuscript tables that combine them.

### CQ-03 — log-gap definitions drift across the codebase

Severity: P1

| Consumer | Formula semantics | Evidence |
|---|---|---|
| Core DanioDecima ISM | natural log, epsilon 0.1, mean background | src/agenticcre/tools/zebrafish_decima_tools.py:971-975 |
| Interpretation and Pareto | natural log, epsilon 0.1 | src/agenticcre/sdk/result.py:1159-1183; src/agenticcre/sdk/tools/pareto_tools.py:13-14, 69-81 |
| decima_predict wrapper | base-2 log ratio, clamp 1e-8 | src/agenticcre/sdk/tools/decima_tools.py:274-294 |
| QC | natural log, epsilon 0.01 | src/agenticcre/sdk/qc.py:359-372, 419-427 |
| CLI viewers | natural log, epsilon 0.01 | src/agenticcre/cli/stream.py:667-676; src/agenticcre/cli/ism_viewer.py:196-203 |
| gReLU primary path | raw subtract, max background | src/agenticcre/tools/grelu_tools.py:369-386, 441-445 |
| gReLU trajectory fallback | log ratio, epsilon 1e-6 | src/agenticcre/tools/grelu_tools.py:589-594 |
| FastSeqProp default | epsilon 0.01 | src/agenticcre/tools/zebrafish_decima_tools.py:2056 |

Downstream code should not recompute an unlabeled score. Persist a typed specification such as formula, log_base, epsilon, target_aggregation, background_aggregation, locus, and prediction_scale with every score.

### CQ-04 — Greedy ISM always takes the best neighbor, even when it is worse

Severity: P1 owner decision

The production loop initializes the best mutation at negative infinity and evaluates only alternative bases at src/agenticcre/tools/zebrafish_decima_tools.py:834-856. It does not score the current sequence as a candidate. After enumeration it always applies the best neighbor, then uses subsequent history for early stopping at src/agenticcre/tools/zebrafish_decima_tools.py:997-1058.

This may be an intentional forced walk, but it conflicts with the common hill-climbing meaning of greedy and can make a locally optimal sequence worse. There is no direct characterization test for no-improvement, ties, or whether staying put is allowed. First add a fake-oracle test that locks current behavior; then the scientific owner must choose the desired algorithm because a change will alter benchmark trajectories.

### CQ-05 — Production objective validation is duplicated and inconsistent

Severity: P1

The pure helper rejects unknown modes, and tests cover it at tests/unit/test_objective_sweep.py:6-25. The real ISM loop has a separate dispatch whose final else silently computes simple scoring at src/agenticcre/tools/zebrafish_decima_tools.py:981-985.

Test public optimize_sequence behavior, not only the helper. Longer term, delete duplicate dispatch by making the loop call one objective implementation after benchmark characterization.

### CQ-06 — Numerical warnings are tolerated rather than specified

Severity: P2

The non-E2E suite emits invalid-log warnings from src/agenticcre/tools/zebrafish_decima_tools.py:2248-2249 in mocked FastSeqProp tests. The test suite globally suppresses all DeprecationWarning at pyproject.toml:155-157, which can also hide dependency migrations.

Define the accepted prediction domain and behavior for zero/negative values. Do not silence the runtime warning without deciding whether clamp, error, or signed behavior is scientifically intended.

## Code-quality and reliability findings

### Global mutable state crosses sessions

- apply_celltype_resolution_mode rewrites the shared ORGANISM_CONTEXT dictionary at src/agenticcre/sdk/prompts.py:1198-1226. Concurrent agents with different modes can influence one another.
- FileLoggingHooks.start_session sets process-global AGENTICCRE_SESSION_DIR at src/agenticcre/hooks.py:580-586. end_session at src/agenticcre/hooks.py:723-769 does not restore or clear it.
- Decima and gReLU wrappers cache module-level model/tool instances. The Decima singleton is invalidated for locus changes but not all checkpoint/genome/device configuration.

Use immutable per-run configuration and context-owned dependencies. Global caches can remain for performance only when keyed by every behavior-affecting input and isolated from mutable request state.

### Success can be inferred from activity rather than result validity

The result extractor knows a list of concrete legacy tool names at src/agenticcre/agent.py:1081-1159 but not several active generic/multi-seed/mammalian tools. If it finds no recognized designed sequence, any nonempty tool-call list still produces completed/success at src/agenticcre/agent.py:1949-1958. This can turn an analysis-only, failed-extraction, or stale-tool run into apparent success.

A normalized OptimizationResult with required fields and explicit failure states should replace name-based parsing.

### Error handling often favors continuity over truth

Research-friendly resilience becomes dangerous at scientific boundaries:

- missing Polygraph and ATAC data generate synthetic results;
- unknown ISM modes silently select simple;
- any tool activity can imply success;
- best-seed selection defaults missing final_score values to zero;
- several file writes catch OSError and continue without surfacing incomplete provenance, for example src/agenticcre/hooks.py:743-747 and 754-762.

Continuing is appropriate for optional presentation artifacts, not for an oracle, reference corpus, objective, or primary audit trail. Establish fail-closed versus best-effort policy by boundary.

### Module and authority sprawl

The module map documents six very large hotspots and duplicate authorities for orchestration, providers, tool registration, paths, metrics, and knowledge. This raises change risk even when individual functions are readable. Architectural refactoring is recommended only after characterization tests because current duplication encodes benchmark behavior.

## Reproducibility assessment

### Current run metadata is insufficient

FileLoggingHooks initially records only session_id, goal, model, and start time at src/agenticcre/hooks.py:566-595. End-of-run updates add end time, status, cost, and usage at src/agenticcre/hooks.py:723-749.

A scientifically reproducible run manifest also needs:

| Category | Required fields |
|---|---|
| Code | git SHA, branch, dirty diff indicator, package version |
| Environment | Python, OS, CUDA, driver, GPU, direct dependency versions, lockfile identity |
| LLM | provider, exact model/version if available, SDK version, system-prompt hash, role/skill hashes, temperature and token settings |
| Oracle | implementation, checkpoint path plus immutable hash/revision, genome build/hash, task-table hash |
| Data | atlas/peak/reference identifiers and hashes, Census snapshot, filters |
| Construct | insertion locus/build, promoter, cargo, scaffold version |
| Objective | formula/name, log base, epsilon, target/background aggregation, weights |
| Optimizer | implementation version, start sequence/hash, RNG seed(s), budget, stopping criteria |
| Workflow | structured clarifications, approved plan hash, approval event/time, role reports |
| Results | raw predictions, trajectory, normalized metrics, artifact hashes |

### Model selection is mutable

- Zebrafish checkpoint discovery recursively glob-sorts and takes the first epoch checkpoint at src/agenticcre/tools/zebrafish_decima_tools.py:217-242. Adding a file can silently change the model.
- Mammalian model revision defaults to None at src/agenticcre/oracles/mammalian_decima.py:110-140 and 175-185.
- gReLU loads named model files without persisting a revision/hash at src/agenticcre/tools/grelu_tools.py:59-94 and 139-147.
- torch.load uses weights_only=False for a config-selected checkpoint at src/agenticcre/tools/zebrafish_decima_tools.py:171-184.

Exact checkpoint/revision and hash should be configuration inputs and result fields, not a console message.

### Determinism is not a controlled mode

- Decima enables medium float32 matmul precision, cuDNN benchmark, and TF32 at src/agenticcre/sdk/tools/decima_tools.py:135-142.
- gReLU seeds Torch CPU and NumPy only when a seed is provided at src/agenticcre/tools/grelu_tools.py:331-357.
- SA, stochastic hill climbing, and AdaLead accept optional seeds defaulting to None at src/agenticcre/tools/zebrafish_decima_tools.py:1188-1241, 1424-1465, and 1612-1672.
- The Decima random-start helper defaults to 42 at src/agenticcre/sdk/tools/decima_tools.py:67-91 and is called without recording that seed at 501-505.
- Multi-seed MCP inputs have no RNG seed field, so omitted starts become identical.

The project should offer two explicit modes: performance and deterministic reproduction. Both must log all flags, seeds, and known nondeterministic operations.

### Data distribution is a draft, not a reproducible release

The data manifest labels itself DRAFT and leaves DanioDecima source, hashes, sizes, licenses, Zenodo records, several URLs, and genome compatibility decisions as TBD at src/agenticcre/data/data_manifest.yaml:1-34, 43-54, 67-78, and 126-230. fetch-data has a SHA helper but verification depends on a real manifest checksum at src/agenticcre/cli/fetch_data.py:106-153 and 211-247.

The manifest resolver is also not the resolver used by most runtime tools. A release-quality data bundle requires immutable public records, verified checksums, licenses, and a fetch-to-runtime integration test.

### Environment is not pinned

pyproject.toml:29-53 specifies broad lower bounds for behavior-sensitive NumPy, Torch, Lightning, Scanpy, Census, and Claude SDK packages. There is no root lockfile or environment YAML. scripts/envs/create_grelu_decima_hf.sh:29-64 installs mutable latest packages and then installs AgenticCRE editable with no dependencies.

For publication, create a resolved immutable environment for each supported accelerator stack, export package and driver versions with every run, and test installation from a clean environment. Keep capability-specific extras separate so the lightweight CLI does not pretend to install every oracle.

### Manuscript regeneration is not one command

analysis/mhb-optimizer-benchmark/README.md:37-74 documents a useful benchmark but reuses trajectories from another worktree, gitignores raw outputs, uses unequal default oracle budgets, and gives only non-ISM methods one matched seed. The caveats are admirably explicit; they also mean this is not a self-contained one-command regeneration.

The figure-provenance log still contained TBD producing commits, the manuscript methods draft still had a checkpoint-hash TODO, and the DanioDecima reproduction note depended on an external repository and absolute scratch paths. All three are not in this repository; see docs/README.md.

Verdict: a reader cannot currently reproduce manuscript benchmark tables and figures from a fresh clone plus documented public assets.

## Recommended test and reproducibility roadmap

### Immediate, behavior-preserving tests

1. Make the NO_COLOR test hermetic.
2. Add exact pure tests for simple, log_gap, target_only, and supported composite objectives, including epsilon and invalid-domain behavior.
3. Add a fake-oracle characterization of the production ISM loop covering no-improvement, tie ordering, forced-worse movement, early stopping, and output schema.
4. Add multi-seed tests for distinct/random starts and best_score selection.
5. Add result-extraction tests for every currently registered prediction/optimization tool.
6. Add synthesis path-containment tests.
7. Add fail-closed characterization around missing scientific assets before changing production behavior.
8. Generate coverage as a report first; set a threshold only after excluding generated/research artifacts intentionally.

### Owner-approved scientific corrections

1. Resolve Decima start/improvement metric units.
2. Decide whether greedy ISM may stay at the current sequence.
3. Define cross-backend objective identity and rename incompatible metrics.
4. Make unknown objective modes fail before any oracle work.
5. Remove synthetic Polygraph/ATAC fallback from live scientific paths and re-evaluate affected results.

### Publication gate

Before treating results as manuscript-ready:

- one immutable code tag;
- clean environment lock and container or equivalent;
- public, checksummed model/data records;
- complete run manifest;
- exact benchmark configs and seeds;
- raw trajectories retained or archived;
- one command or workflow per table/figure;
- numerical regression tolerances reviewed by a scientific owner;
- independent clean-host reproduction of the headline benchmark.

## Bottom line

The codebase is test-rich but evidence-light at the exact points that make a scientific framework trustworthy. The next testing dollar should not go to more mocked wrapper counts. It should go to objective identity, production optimizer semantics, fail-closed data boundaries, normalized result contracts, and immutable end-to-end provenance.
