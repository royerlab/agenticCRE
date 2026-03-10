# AgenticCRE Documentation

Welcome to the AgenticCRE documentation! This directory contains all project documentation organized by purpose.

---

## Documentation Structure

### [guides/](guides/) - User Guides
Start here if you want to use AgenticCRE:

- **[QUICK_START.md](guides/QUICK_START.md)** - Get started with the Meta-Agent reasoning system in 5 minutes
- **[REASONING_SYSTEM_GUIDE.md](guides/REASONING_SYSTEM_GUIDE.md)** - Complete guide to the Meta-Agent reasoning system
- **[HOW_TO_RUN_EXPERIMENTS.md](guides/HOW_TO_RUN_EXPERIMENTS.md)** - Step-by-step guide to designing regulatory sequences
- **[HOW_TO_RUN_AGENT.md](guides/HOW_TO_RUN_AGENT.md)** - Running the agentic design system
- **[SEQUENCE_EVALUATION_GUIDE.md](guides/SEQUENCE_EVALUATION_GUIDE.md)** - TF motif scanning and biological interpretation
- **[GENOME_WIDE_ANALYSIS.md](guides/GENOME_WIDE_ANALYSIS.md)** - Genome-wide promoter activity prediction pipeline
- **[WORKFLOW.md](guides/WORKFLOW.md)** - Complete 3-phase pipeline documentation
- **[SDK_HOOKS.md](guides/SDK_HOOKS.md)** - SDK hooks for customization

### [design/](design/) - Design & Planning
Active design documents and planning:

- **[MHB_objective_function_benchmark.md](design/MHB_objective_function_benchmark.md)** - 8-way objective function comparison (Mar 2026)
- **[P0_IMPROVEMENT_PLAN.md](design/P0_IMPROVEMENT_PLAN.md)** - Priority improvements from framework comparison
- **[LLM_BACKEND_ABSTRACTION.md](design/LLM_BACKEND_ABSTRACTION.md)** - Multi-provider LLM support
- **[seed-sequence-exploration.md](design/seed-sequence-exploration.md)** - Seed strategy analysis
- **[coda_implementation.md](design/coda_implementation.md)** - CODA/Malinois human MPRA model

#### [design/objective-functions/](design/objective-functions/) - Objective Functions
Canonical reference for all optimization objective modes:

- **[OBJECTIVE_FUNCTION_REFERENCE.md](design/objective-functions/OBJECTIVE_FUNCTION_REFERENCE.md)** - Consolidated reference for all 9 ISM modes (canonical)
- **[ISM_OPTIMIZATION_CAVEATS.md](design/objective-functions/ISM_OPTIMIZATION_CAVEATS.md)** - Known issues with ISM optimization
- **[TEMPORAL_OBJECTIVE_IMPLEMENTATION.md](design/objective-functions/TEMPORAL_OBJECTIVE_IMPLEMENTATION.md)** - Temporal pattern optimization
- **[MULTI_TISSUE_LOSS_PLAN.md](design/objective-functions/MULTI_TISSUE_LOSS_PLAN.md)** - Multi-tissue targeting

#### [design/orchestration/](design/orchestration/) - Agent Orchestration
Active agent architecture documentation:

- **[AGENT_ARCHITECTURE.md](design/orchestration/AGENT_ARCHITECTURE.md)** - Current agent architecture
- **[ORCHESTRATION_IMPLEMENTATION.md](design/orchestration/ORCHESTRATION_IMPLEMENTATION.md)** - Implementation details
- **[RICH_CLI_DESIGN.md](design/orchestration/RICH_CLI_DESIGN.md)** - Rich CLI interface design

#### [design/evaluation/](design/evaluation/) - Evaluation Framework

- **[EVALUATION_FRAMEWORK_PLAN.md](design/evaluation/EVALUATION_FRAMEWORK_PLAN.md)** - Comprehensive evaluation framework plan
- **[SCORING_FRAMEWORK.md](design/evaluation/SCORING_FRAMEWORK.md)** - Multi-tier scoring framework
- **[COMPOSITE_SCORING_PLAN.md](design/evaluation/COMPOSITE_SCORING_PLAN.md)** - Composite scoring implementation

#### [design/data-pipeline/](design/data-pipeline/) - Data Pipeline

- **[CELLTYPE_CLUSTERING_PLAN.md](design/data-pipeline/CELLTYPE_CLUSTERING_PLAN.md)** - Semantic celltype clustering

### [architecture/](architecture/) - System Architecture

- **[FRAMEWORK_COMPARISON.md](architecture/FRAMEWORK_COMPARISON.md)** - Comparison with protein-design-skills framework
- **[agent_architecture.md](architecture/agent_architecture.md)** - Agent system architecture

### [reference/](reference/) - Reference Documentation

- **[CELLTYPE_TISSUE_GROUPING_VALIDATION.md](reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md)** - Biological validation of 14 zebrafish tissue groups
- **[SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md](reference/SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md)** - How similarity-weighted penalties work
- **[WEIGHT_COMPUTATION_EXPLAINED.md](reference/WEIGHT_COMPUTATION_EXPLAINED.md)** - RNA-seq to similarity weights pipeline
- **[DIRECTED_EVOLUTION_COMPARISON.md](reference/DIRECTED_EVOLUTION_COMPARISON.md)** - Comparison with Mathias Voges' directed evolution
- **[MATHIAS_DIRECTED_EVOLUTION_RESULTS_ANALYSIS.md](reference/MATHIAS_DIRECTED_EVOLUTION_RESULTS_ANALYSIS.md)** - Detailed trajectory analysis
- **[SIMPLE_VS_WEIGHTED_ANALYSIS_REPORT.md](reference/SIMPLE_VS_WEIGHTED_ANALYSIS_REPORT.md)** - Simple vs weighted comparison
- **[MUSCLE_EXPERIMENT_COMPARISON.md](reference/MUSCLE_EXPERIMENT_COMPARISON.md)** - Muscle experiment comparison
- **[ORGANISM_NAMING_CLARIFICATION.md](reference/ORGANISM_NAMING_CLARIFICATION.md)** - Zebrafish vs human model naming
- **[ZEBRAFISH_DECIMA_OPTION.md](reference/ZEBRAFISH_DECIMA_OPTION.md)** - Full genomic context approach
- **[decima_zebrahub_finetuned_checkpoint.md](reference/decima_zebrahub_finetuned_checkpoint.md)** - DanioDecima checkpoint reference

### [technical/](technical/) - Technical Architecture

- **[ARCHITECTURE.md](technical/ARCHITECTURE.md)** - Complete technical architecture and implementation details

### [lessons/](lessons/) - Critical Lessons

- **[objective-function-evaluation-protocol.md](lessons/objective-function-evaluation-protocol.md)** - **MANDATORY** per-celltype analysis protocol

### [development/](development/) - Active Development

- **[EXPERIMENT_LOG.md](development/EXPERIMENT_LOG.md)** - Active experiment tracking and results

### [archive/](archive/) - Historical Records
Completed, superseded, or historical documentation (23 files). See `archive/` directory for full listing.

---

## Quick Navigation by Task

### I want to design a regulatory sequence
1. Start with **[guides/QUICK_START.md](guides/QUICK_START.md)**
2. Follow **[guides/HOW_TO_RUN_EXPERIMENTS.md](guides/HOW_TO_RUN_EXPERIMENTS.md)**
3. Evaluate results with **[guides/SEQUENCE_EVALUATION_GUIDE.md](guides/SEQUENCE_EVALUATION_GUIDE.md)**

### I want to understand objective functions
1. Reference: **[design/objective-functions/OBJECTIVE_FUNCTION_REFERENCE.md](design/objective-functions/OBJECTIVE_FUNCTION_REFERENCE.md)** - all 9 modes
2. Caveats: **[design/objective-functions/ISM_OPTIMIZATION_CAVEATS.md](design/objective-functions/ISM_OPTIMIZATION_CAVEATS.md)**
3. Benchmark: **[design/MHB_objective_function_benchmark.md](design/MHB_objective_function_benchmark.md)** - 8-way comparison
4. Evaluation protocol: **[lessons/objective-function-evaluation-protocol.md](lessons/objective-function-evaluation-protocol.md)** (mandatory)

### I want to understand the agent architecture
1. **[design/orchestration/AGENT_ARCHITECTURE.md](design/orchestration/AGENT_ARCHITECTURE.md)** - Current architecture
2. **[design/orchestration/ORCHESTRATION_IMPLEMENTATION.md](design/orchestration/ORCHESTRATION_IMPLEMENTATION.md)** - Implementation
3. **[architecture/FRAMEWORK_COMPARISON.md](architecture/FRAMEWORK_COMPARISON.md)** - Framework comparison

### I want to run genome-wide analysis
1. Guide: **[guides/GENOME_WIDE_ANALYSIS.md](guides/GENOME_WIDE_ANALYSIS.md)**
2. Full workflow: **[guides/WORKFLOW.md](guides/WORKFLOW.md)**

---

## External Resources

- **Main README**: `../README.md` - Project overview and setup
- **Claude Code Guide**: `../CLAUDE.md` - Development instructions for Claude Code
- **Security**: `../SECURITY.md` - API key security and best practices
- **Data**: `../data/` - Validated tissue groupings and similarity matrices

---

**Last Updated**: March 2026
