# AgenticCRE documentation

Start with [**limitations.md**](limitations.md). It lists the claims in this repository that a
reader can misread, states what is true instead, and gives the command that produces each
number. Read it before you quote any figure or score from `analysis/`.

---

## Get running

| File | What it covers |
|---|---|
| [guides/QUICK_START.md](guides/QUICK_START.md) | Environment setup, Python API, CLI |
| [reference/desktop-install.md](reference/desktop-install.md) | Install on a laptop and fetch the checkpoint |
| [reference/external-data-setup.md](reference/external-data-setup.md) | External datasets and where they go |
| [reference/DATA.md](reference/DATA.md) | Dataset and checkpoint paths, env vars, `configs/paths.yaml` |
| [envs/grelu-decima-hf.md](envs/grelu-decima-hf.md) | The isolated `gReLu-decima-hf` env for mammalian HF Decima |

## Design a sequence

1. [guides/HOW_TO_RUN_EXPERIMENTS.md](guides/HOW_TO_RUN_EXPERIMENTS.md) — design a regulatory sequence step by step
2. [guides/HOW_TO_RUN_AGENT.md](guides/HOW_TO_RUN_AGENT.md) — run the agentic system
3. [guides/SEQUENCE_EVALUATION_GUIDE.md](guides/SEQUENCE_EVALUATION_GUIDE.md) — motif scanning and interpretation
4. [lessons/objective-function-evaluation-protocol.md](lessons/objective-function-evaluation-protocol.md) — the per-cell-type protocol, mandatory after any run

Also: [guides/GENOME_WIDE_ANALYSIS.md](guides/GENOME_WIDE_ANALYSIS.md),
[guides/SDK_HOOKS.md](guides/SDK_HOOKS.md),
[demos/mhb-16hpf-biologist-reasoning-trace.md](demos/mhb-16hpf-biologist-reasoning-trace.md)
(an annotated run).

## Objective functions

The code implements nine objective modes. The reference for them is
[research/objective-functions/](research/objective-functions/):

- [OBJECTIVE_FUNCTION_REFERENCE.md](research/objective-functions/OBJECTIVE_FUNCTION_REFERENCE.md) — all modes, with their formulas
- [MATHEMATICAL_RATIONALE.md](research/objective-functions/MATHEMATICAL_RATIONALE.md) — gradient behaviour
- [TEMPORAL_OBJECTIVE_IMPLEMENTATION.md](research/objective-functions/TEMPORAL_OBJECTIVE_IMPLEMENTATION.md) — the temporal variant
- [reference/objective-harness.md](reference/objective-harness.md) — what the harness computes and which choices are policy
- [research/objective-functions/README.md](research/objective-functions/README.md) — directory index, and why the term is "objective function"

Two objective definitions coexist in the code and they disagree. Read
[limitations.md §2](limitations.md) before you compare one `log_gap` to another.

The benchmark behind the default choice is
[research/MHB-benchmark.md](research/MHB-benchmark.md). It ran once per objective on the legacy
scaffold; its own header states the bounds.

## Architecture

| File | What it covers |
|---|---|
| [architecture/sdk-architecture.md](architecture/sdk-architecture.md) | Agent SDK integration, MCP servers, role sub-agents, hooks, data model |
| [reference/agent-harness.md](reference/agent-harness.md) | Shared infrastructure versus role-specific guidance; evaluation evidence |
| [architecture/execution-model.md](architecture/execution-model.md) | Login-node versus SLURM routing |
| [architecture/hook-ipc-modes.md](architecture/hook-ipc-modes.md) | Hook IPC options and their workarounds |
| [architecture/headless-delegation.md](architecture/headless-delegation.md) | One-shot runs: synchronous sub-agents, and a hook that rejects background launches |
| [architecture/hook-propagation.md](architecture/hook-propagation.md) | Hook propagation across Task sub-agents; spec for two tests, numbers not re-derived |

Server and tool counts, with the command that reproduces them, are in the
[top-level README](../README.md).

## Oracles and cell-type vocabularies

| File | What it covers |
|---|---|
| [reference/decima-checkpoints.md](reference/decima-checkpoints.md) | The DanioDecima checkpoints |
| [reference/decima_zebrahub_finetuned_checkpoint.md](reference/decima_zebrahub_finetuned_checkpoint.md) | The Zebrahub-finetuned checkpoint |
| [reference/daniodecima-zenodo-checkpoint-mismatch.md](reference/daniodecima-zenodo-checkpoint-mismatch.md) | Why the superseded deposit must not be used |
| [reference/grelu-doc.md](reference/grelu-doc.md) | gReLU: Borzoi, ATAC-CATlas, MPRA-Gosai |
| [reference/custom-models.md](reference/custom-models.md) | Registering a checkpoint outside the built-in four |
| [reference/mammalian-caveats.md](reference/mammalian-caveats.md) | Human and mouse support caveats |
| [reference/census-doc.md](reference/census-doc.md) | CZ CELLxGENE Census discovery tools |
| [reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md](reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md) | Literature validation of 14 proposed tissue groupings over 154 cell types |
| [reference/optimizer-routing-map.md](reference/optimizer-routing-map.md) | Which optimizer each entry point reaches |

The zebrafish checkpoint carries 304 task heads, not 304 cell types. See
[limitations.md §10](limitations.md). One timepoint the registry still offers has no head at
all: [limitations.md §9](limitations.md).

## Evaluation and benchmarks

| File | What it covers |
|---|---|
| [Biologist data retrieval](../scripts/biologist_eval/retrieval.md) | Cases, acceptance criteria, and commands for reviewing atlas retrieval and the agent’s public answer |
| [manuscript/cre-designbench-scoring-spec.md](manuscript/cre-designbench-scoring-spec.md) | What the benchmark scorer reads and who may fill each column |
| [evaluation/mammalian-celltype-resolution-eval.md](evaluation/mammalian-celltype-resolution-eval.md) | The resolution-mode evaluation behind the agent's grounding rule |
| [reviews/optimizer-implementation-audit-2026-08-11.md](reviews/optimizer-implementation-audit-2026-08-11.md) | Optimizer correctness audit; its own ranking was later retired, see its header |
| [design/polygraph-ood-analysis.md](design/polygraph-ood-analysis.md) | Polygraph out-of-distribution scoring of designed sequences; header states its bounds and a removed fallback |
| [reference/design-acceptance.md](reference/design-acceptance.md) | Opt-in check of a real design run; may incur LLM charges |
| [reference/mcp-acceptance.md](reference/mcp-acceptance.md) | Stdio transport tests for the registered MCP tools; not model accuracy |
| [validation/README.md](validation/README.md) | Index of the dated validation records |

Benchmark item counts from different runs are not interchangeable:
[limitations.md §13](limitations.md).

## Research proposals

These public proposals describe possible extensions, not implemented capabilities.

| File | What it covers |
|---|---|
| [research/dna-diffusion-integration.md](research/dna-diffusion-integration.md) | Optional diffusion generation, zebrafish training requirements, integration points, and evaluation milestones |

## Operational notes

| File | What it covers |
|---|---|
| [lessons/agentic-headless-run-gotchas.md](lessons/agentic-headless-run-gotchas.md) | Headless-run failure modes |
| [lessons/async-ism-fire-and-forget.md](lessons/async-ism-fire-and-forget.md) | Submitting ISM without blocking |
| [research/seed-exploration.md](research/seed-exploration.md) | Start-sequence choice; see its header for the bounds |
| [manuscript-figure-index.md](manuscript-figure-index.md) | Where each committed analysis figure lives |
| [design/peak-seed-analysis.md](design/peak-seed-analysis.md) | ATAC peak seeds for DanioDecima ISM; negative result, legacy-scaffold numbers |
| [reference/pypi-release.md](reference/pypi-release.md) | Beta validation, owner checklist and TestPyPI rehearsal |
| [pypi.md](pypi.md) | Package index description and offline checks |
| [reference/ci-test-coverage.md](reference/ci-test-coverage.md) | Which tests run on the hosted CI runner and on the HPC login node |
| [reference/ledidi-zero-edits-diagnosis.md](reference/ledidi-zero-edits-diagnosis.md) | Why Ledidi returned the input unchanged: the edit penalty; header marks it fixed |
| [reference/trusting-test-results.md](reference/trusting-test-results.md) | Check which source tree a test run used before you believe its failures |

## Not in this repository

Internal working records — session notes, dated handoffs, plans, reviews, retrospectives and
unpublished manuscript drafts — are not part of the public release. Every correction they
carried that still governs something you can read here is in
[limitations.md](limitations.md).

One dated review record remains tracked under `docs/reviews/`: the optimizer implementation
audit of 2026-08-11. It describes the code at its date.

Retired guides, reference pages and scripts are in [`_archive/`](../_archive/README.md). Each
page archived in 2026-12 opens with a note that says what is stale in it.

## Elsewhere

- [Top-level README](../README.md)
- [CONTRIBUTING](../CONTRIBUTING.md)
- [SECURITY](../SECURITY.md)
