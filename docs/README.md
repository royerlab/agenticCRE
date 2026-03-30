# AgenticCRE Documentation

Navigation hub for all project documentation.

---

## Directory Structure

### [guides/](guides/) — How-To Guides
- **[QUICK_START.md](guides/QUICK_START.md)** — Get started in 5 minutes
- **[HOW_TO_RUN_EXPERIMENTS.md](guides/HOW_TO_RUN_EXPERIMENTS.md)** — Design regulatory sequences step by step
- **[HOW_TO_RUN_AGENT.md](guides/HOW_TO_RUN_AGENT.md)** — Run the agentic design system
- **[SEQUENCE_EVALUATION_GUIDE.md](guides/SEQUENCE_EVALUATION_GUIDE.md)** — TF motif scanning and biological interpretation
- **[GENOME_WIDE_ANALYSIS.md](guides/GENOME_WIDE_ANALYSIS.md)** — Genome-wide promoter activity prediction
- **[WORKFLOW.md](guides/WORKFLOW.md)** — Complete 3-phase pipeline
- **[SDK_HOOKS.md](guides/SDK_HOOKS.md)** — SDK hooks for customization
- **[REASONING_SYSTEM_GUIDE.md](guides/REASONING_SYSTEM_GUIDE.md)** — Meta-Agent reasoning system

### [architecture/](architecture/) — Current System Architecture
- **[sdk-architecture.md](architecture/sdk-architecture.md)** — Agent SDK integration, MCP servers, hooks, data model
- **[execution-model.md](architecture/execution-model.md)** — Login-node vs SLURM routing
- **[hook-ipc-modes.md](architecture/hook-ipc-modes.md)** — Hook IPC options and workarounds
- **[celltype-cli-comp.md](architecture/celltype-cli-comp.md)** — Cell type CLI comparison

### [research/](research/) — Experiment Results & Analysis
- **[MHB-benchmark.md](research/MHB-benchmark.md)** — 8-way objective function comparison
- **[fastseqprop-sweep.md](research/fastseqprop-sweep.md)** — FastSeqProp hyperparameter sweep
- **[seed-exploration.md](research/seed-exploration.md)** — Seed strategy analysis
- **[objective-function-for-lightsheet.md](research/objective-function-for-lightsheet.md)** — Lightsheet imaging objectives
- **[objective-function-lit-search.md](research/objective-function-lit-search.md)** — Literature review (13 papers)
- **[sequence-length-report.md](research/sequence-length-report.md)** — Sequence length comparison
- **[objective-functions/](research/objective-functions/)** — Canonical objective function reference (4 files)
- **[reproduce_daniodecima/](research/reproduce_daniodecima/)** — DanioDecima reproduction infrastructure

### [design/](design/) — Active Plans
- **[P0_IMPROVEMENT_PLAN.md](design/P0_IMPROVEMENT_PLAN.md)** — Priority improvements roadmap
- **[LLM_BACKEND_ABSTRACTION.md](design/LLM_BACKEND_ABSTRACTION.md)** — Multi-provider LLM support
- **[coda_implementation.md](design/coda_implementation.md)** — CODA/Malinois human MPRA model
- **[per-gene-design-plan.md](design/per-gene-design-plan.md)** — Per-gene design strategy
- **[auto-design-brainstorm.md](design/auto-design-brainstorm.md)** — AutoDesign exploration
- **[sequence-optimization-algorithms-survey.md](design/sequence-optimization-algorithms-survey.md)** — Algorithm survey

### [reference/](reference/) — Stable Reference Material
- **[CELLTYPE_TISSUE_GROUPING_VALIDATION.md](reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md)** — 14 zebrafish tissue groups (biological validation)
- **[ORGANISM_NAMING_CLARIFICATION.md](reference/ORGANISM_NAMING_CLARIFICATION.md)** — Zebrafish vs human model naming
- **[decima-checkpoints.md](reference/decima-checkpoints.md)** — DanioDecima model checkpoints
- **[ZEBRAFISH_DECIMA_OPTION.md](reference/ZEBRAFISH_DECIMA_OPTION.md)** — Full genomic context approach
- **[decima_zebrahub_finetuned_checkpoint.md](reference/decima_zebrahub_finetuned_checkpoint.md)** — Zebrahub finetuned checkpoint

### [lessons/](lessons/) — Critical Protocols
- **[objective-function-evaluation-protocol.md](lessons/objective-function-evaluation-protocol.md)** — **MANDATORY** per-celltype analysis protocol

### [slides/](slides/) — Presentations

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
- **Claude Code Guide**: [`../CLAUDE.md`](../CLAUDE.md)

---

*Last updated: March 2026*
