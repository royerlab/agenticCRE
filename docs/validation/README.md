# Validation evidence

This directory holds dated records of validation runs. Each record describes the code and data at its date. Later changes do not update a record.

## Dated directories

| Directory | Date | What it records |
|---|---|---|
| [installation-2026-10-08/](installation-2026-10-08/README.md) | 2026-10-08 | Installation and pretrained CPU inference evidence on macOS and Linux |
| [census-2026-10-16/](census-2026-10-16/README.md) | 2026-10-16 | Latency profile of the Census expression path for issue #99, with a sample kept for offline audit |
| [biologist-expression-eval-2026-11-25/](biologist-expression-eval-2026-11-25/README.md) | 2026-11-25 | Direct calls to the Zebrahub differential-expression tool, and one paired live review of heart versus myotome at 16 hpf |
| [hpc-install-2026-12-02/](hpc-install-2026-12-02/README.md) | 2026-12-02 | Installation of AgenticCRE 0.1.0 on an HPC host, and Ledidi validation on CPU and GPU |
| [ledidi-cassette-objectives-2026-12-02/](ledidi-cassette-objectives-2026-12-02/README.md) | 2026-12-02 | Two Ledidi objectives, simple gap and log gap, on a fixed zebrafish reporter |

## Loose files

| File | Date | What it records |
|---|---|---|
| [census-expression-cap-2026-10-01.json](census-expression-cap-2026-10-01.json) | 2026-10-01 | Census T cell expression query with a 100,000-cell cap; aborted at a resource limit |
| [census-expression-1gib-probe-2026-10-01.json](census-expression-1gib-probe-2026-10-01.json) | 2026-10-01 | Census expression probe with a reduced TileDB memory budget; the query failed on that budget |
| [census-expression-bounded-retry-2026-10-01.json](census-expression-bounded-retry-2026-10-01.json) | 2026-10-01 | Bounded retry of the Census expression probe; the watchdog stopped it at the memory limit |
| [census-expression-correctness-probe-2026-10-01.json](census-expression-correctness-probe-2026-10-01.json) | 2026-10-01 | Census expression correctness probe with a larger TileDB budget; the watchdog stopped it at the memory limit |
| [census-expression-reader-budget-probes-2026-10-01.json](census-expression-reader-budget-probes-2026-10-01.json) | 2026-10-01 | Census expression trials with reader budgets; no trial produced mean or variance |
| [biologist-census-de-2026-11-21.json](biologist-census-de-2026-11-21.json) | 2026-11-21 | Recorded calls and results of agent sessions that ran Census differential expression |
| [orchestrator-expression-2026-11-23.json](orchestrator-expression-2026-11-23.json) | 2026-11-23 | Three `AgenticCREAgent.run` sessions (human, mouse, zebrafish) that compare expression between two groups |
| [zebrahub-discover-2026-11-23.json](zebrahub-discover-2026-11-23.json) | 2026-11-23 | Direct Discover tool comparisons on Zebrahub datasets: two largest labels, 40-cell budget, three ranked genes |
| [biologist-zebrahub-handoff-2026-11-24.json](biologist-zebrahub-handoff-2026-11-24.json) | 2026-11-24 | One SDK session: public RNA differential expression, a linked peak, a DNA handoff between agents, and a DanioDecima-DanioCell forward score. Two earlier sessions checked the handoff and the score separately |
| [census-mouse-heart-promoters-2026-11-24.json](census-mouse-heart-promoters-2026-11-24.json) | 2026-11-24 | Mouse heart promoters from a Census differential-expression comparison of cardiac muscle cells and fibroblasts (issue #98) |
| [container-base-2026-12-02.json](container-base-2026-12-02.json) | 2026-12-02 | Private Linux amd64 base CLI packaging and offline CPU acceptance |
| [provider-smoke-2026-12-03.json](provider-smoke-2026-12-03.json) | 2026-12-03 | Smoke test of LLM providers through a gateway, with one fixed `pareto_rank` tool call |
