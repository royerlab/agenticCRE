# AgenticCRE Documentation

Navigation hub for all project documentation.

---

## Directory Structure

### [guides/](guides/) — How-To Guides
- **[QUICK_START.md](guides/QUICK_START.md)** — SDK-native quick start (env setup, Python API, CLI)
- **[HOW_TO_RUN_EXPERIMENTS.md](guides/HOW_TO_RUN_EXPERIMENTS.md)** — Design regulatory sequences step by step
- **[HOW_TO_RUN_AGENT.md](guides/HOW_TO_RUN_AGENT.md)** — Run the agentic design system
- **[SEQUENCE_EVALUATION_GUIDE.md](guides/SEQUENCE_EVALUATION_GUIDE.md)** — TF motif scanning and biological interpretation
- **[GENOME_WIDE_ANALYSIS.md](guides/GENOME_WIDE_ANALYSIS.md)** — Genome-wide promoter activity prediction
- **[WORKFLOW.md](guides/WORKFLOW.md)** — Complete 3-phase pipeline
- **[SDK_HOOKS.md](guides/SDK_HOOKS.md)** — SDK hooks for customization

### [architecture/](architecture/) — Current System Architecture
- **[sdk-architecture.md](architecture/sdk-architecture.md)** — Agent SDK integration, 6 MCP servers, role sub-agents, hooks, data model
- **[execution-model.md](architecture/execution-model.md)** — Login-node vs SLURM routing
- **[hook-ipc-modes.md](architecture/hook-ipc-modes.md)** — Hook IPC options and workarounds

### [reference/](reference/) — Stable Reference Material
- **[DATA.md](reference/DATA.md)** — External datasets & model checkpoint paths (env vars / `configs/paths.yaml`)
- **[CELLTYPE_TISSUE_GROUPING_VALIDATION.md](reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md)** — 14 zebrafish tissue groups (biological validation)
- **[ORGANISM_NAMING_CLARIFICATION.md](reference/ORGANISM_NAMING_CLARIFICATION.md)** — Zebrafish vs human model naming
- **[decima-checkpoints.md](reference/decima-checkpoints.md)** — DanioDecima model checkpoints
- **[decima_zebrahub_finetuned_checkpoint.md](reference/decima_zebrahub_finetuned_checkpoint.md)** — Zebrahub finetuned checkpoint
- **[ZEBRAFISH_DECIMA_OPTION.md](reference/ZEBRAFISH_DECIMA_OPTION.md)** — Full genomic context approach
- **[census-doc.md](reference/census-doc.md)** — CZ CELLxGENE Census discovery tools
- **[grelu-doc.md](reference/grelu-doc.md)** — gReLU mammalian (Borzoi / ATAC-CATlas / MPRA-Gosai) support
- **[mammalian-caveats.md](reference/mammalian-caveats.md)** — Human/mouse support caveats

### [research/](research/) — Experiment Results & Analysis
- **[MHB-benchmark.md](research/MHB-benchmark.md)** — 8-way objective function comparison
- **[pareto-master-mhb.md](research/pareto-master-mhb.md)** — Pareto-Master MHB: 146 candidates × 4 schemes
- **[fastseqprop-sweep.md](research/fastseqprop-sweep.md)** — FastSeqProp hyperparameter sweep
- **[seed-exploration.md](research/seed-exploration.md)** — Seed strategy analysis
- **[objective-function-for-lightsheet.md](research/objective-function-for-lightsheet.md)** — Lightsheet imaging objectives
- **[objective-function-lit-search.md](research/objective-function-lit-search.md)** — Literature review (13 papers)
- **[sequence-length-report.md](research/sequence-length-report.md)** — Sequence length comparison
- **[objective-functions/](research/objective-functions/)** — Canonical objective function reference (4 files)
- **[reproduce_daniodecima/](research/reproduce_daniodecima/)** — DanioDecima reproduction infrastructure

### [lessons/](lessons/) — Critical Protocols
- **[objective-function-evaluation-protocol.md](lessons/objective-function-evaluation-protocol.md)** — **MANDATORY** per-celltype analysis protocol

### [manuscript/](manuscript/) — Paper Drafts & Audits
- **[README.md](manuscript/README.md)** — Manuscript workspace overview
- **[paper-plan.md](manuscript/paper-plan.md)** — Paper plan
- **[manuscript-code-audit-2026-06-16.md](manuscript/manuscript-code-audit-2026-06-16.md)** — Manuscript-vs-code adversarial audit (authoritative architecture correction source)
- **[figure-provenance.md](manuscript/figure-provenance.md)** — Figure provenance
- **[sections/](manuscript/sections/)** — Draft sections (abstract, intro, methods, results, discussion, supplementary)

### [demos/](demos/) — Worked Examples
- **[mhb-16hpf-biologist-reasoning-trace.md](demos/mhb-16hpf-biologist-reasoning-trace.md)** — Annotated biologist reasoning trace (MHB @ 16hpf)

### [envs/](envs/) — Environment Setup
- **[grelu-decima-hf.md](envs/grelu-decima-hf.md)** — Isolated `gReLu-decima-hf` env for mammalian HF Decima

### [archive/](archive/) — Historical Records
~45 files organized into subfolders:
- `pre-sdk-migration/` — Pre-SDK architecture docs (7 files)
- `resolved-investigations/` — Completed investigations (10 files)
- `superseded-plans/` — Frozen or completed plans (8 files)
- `session-notes/` — Old session notes
- Plus ~23 previously archived files

---

## Quick Navigation

### Design a regulatory sequence
1. [guides/QUICK_START.md](guides/QUICK_START.md) → 2. [guides/HOW_TO_RUN_EXPERIMENTS.md](guides/HOW_TO_RUN_EXPERIMENTS.md) → 3. [guides/SEQUENCE_EVALUATION_GUIDE.md](guides/SEQUENCE_EVALUATION_GUIDE.md)

### Understand objective functions
1. [research/objective-functions/OBJECTIVE_FUNCTION_REFERENCE.md](research/objective-functions/OBJECTIVE_FUNCTION_REFERENCE.md) (all 9 modes)
2. [research/MHB-benchmark.md](research/MHB-benchmark.md) (8-way comparison)
3. [research/objective-functions/MATHEMATICAL_RATIONALE.md](research/objective-functions/MATHEMATICAL_RATIONALE.md) (gradient analysis)
4. [lessons/objective-function-evaluation-protocol.md](lessons/objective-function-evaluation-protocol.md) (**mandatory** protocol)

### Understand the agent architecture
1. [architecture/sdk-architecture.md](architecture/sdk-architecture.md) (current SDK architecture)
2. [architecture/execution-model.md](architecture/execution-model.md) (SLURM routing)

---

## External Resources

- **Main README**: [`../README.md`](../README.md)
- **Contributing**: [`../CONTRIBUTING.md`](../CONTRIBUTING.md)

---

*Last updated: 2026-06*
