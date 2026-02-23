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

### [design/](design/) - Design & Planning
Advanced reward function design, optimization strategies, and agent architecture:

- **[REWARD_FUNCTION_DESIGN_DEEP_DIVE.md](design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md)** - Comprehensive exploration of reward function strategies
- **[LOSS_FUNCTIONS.md](design/LOSS_FUNCTIONS.md)** - Overview of implemented loss functions
- **[TIERED_OPTIMIZATION_STRATEGY.md](design/TIERED_OPTIMIZATION_STRATEGY.md)** - Two-stage optimization leveraging developmental hierarchy
- **[PHASE2_MOTIF_ANALYSIS_PLAN.md](design/PHASE2_MOTIF_ANALYSIS_PLAN.md)** - Detailed motif scanning pipeline implementation plan
- **[SLURM_JOB_OFFLOADING.md](design/SLURM_JOB_OFFLOADING.md)** - SLURM job submission architecture
- **[P0_IMPROVEMENT_PLAN.md](design/P0_IMPROVEMENT_PLAN.md)** - Priority improvements from framework comparison

#### [design/orchestration/](design/orchestration/) - Agent Orchestration
Agent architecture and workflow orchestration (from `reasoning-improve` branch):

- **[AGENT_ARCHITECTURE.md](design/orchestration/AGENT_ARCHITECTURE.md)** - Guided workflow vs true agentic behavior
- **[ORCHESTRATION_IMPLEMENTATION.md](design/orchestration/ORCHESTRATION_IMPLEMENTATION.md)** - Orchestration implementation details
- **[ORCHESTRATION_IMPROVEMENT_PLAN.md](design/orchestration/ORCHESTRATION_IMPROVEMENT_PLAN.md)** - Orchestration improvement roadmap
- **[AGENT_IMPROVEMENT_V2.md](design/orchestration/AGENT_IMPROVEMENT_V2.md)** - Agent system v2 improvements
- **[AGENTIC_ARCHITECTURE_PROPOSAL.md](design/orchestration/AGENTIC_ARCHITECTURE_PROPOSAL.md)** - Agentic architecture design proposal
- **[RICH_CLI_DESIGN.md](design/orchestration/RICH_CLI_DESIGN.md)** - Rich CLI interface design
- **[agentic-workflow-debug.md](design/orchestration/agentic-workflow-debug.md)** - Workflow debugging guide

#### [design/loss-functions/](design/loss-functions/) - Loss Function Development
Multi-tissue loss and ISM optimization (from `loss-functions` branch):

- **[MULTI_TISSUE_LOSS_PLAN.md](design/loss-functions/MULTI_TISSUE_LOSS_PLAN.md)** - Multi-tissue targeting with configurable weights
- **[ISM_CAVEATS.md](design/loss-functions/ISM_CAVEATS.md)** - ISM optimization caveats and loss function analysis

#### [design/evaluation/](design/evaluation/) - Evaluation Framework
Scoring and evaluation (from `evaluation-analysis` branch):

- **[EVALUATION_FRAMEWORK_PLAN.md](design/evaluation/EVALUATION_FRAMEWORK_PLAN.md)** - Comprehensive evaluation framework plan
- **[SCORING_FRAMEWORK.md](design/evaluation/SCORING_FRAMEWORK.md)** - Multi-tier scoring framework for synthetic sequences
- **[COMPOSITE_SCORING_PLAN.md](design/evaluation/COMPOSITE_SCORING_PLAN.md)** - Composite scoring implementation plan

#### [design/data-pipeline/](design/data-pipeline/) - Data Pipeline
Data processing and analysis pipelines (from `data-pipeline` branch):

- **[CELLTYPE_CLUSTERING_PLAN.md](design/data-pipeline/CELLTYPE_CLUSTERING_PLAN.md)** - Semantic celltype clustering and re-analysis

### [architecture/](architecture/) - System Architecture
SDK architecture and framework design (from `claude-agent-sdk` branch):

- **[migration_to_agent_sdk.md](architecture/migration_to_agent_sdk.md)** - Claude Agent SDK migration analysis
- **[agent_architecture.md](architecture/agent_architecture.md)** - Agent system architecture
- **[CLAUDE_AGENT_SDK_MIGRATION_PLAN.md](architecture/CLAUDE_AGENT_SDK_MIGRATION_PLAN.md)** - Hybrid SDK migration implementation plan
- **[FRAMEWORK_COMPARISON.md](architecture/FRAMEWORK_COMPARISON.md)** - Comparison with protein-design-skills framework

### [reference/](reference/) - Reference Documentation
Detailed technical references and explanations:

- **[CELLTYPE_TISSUE_GROUPING_VALIDATION.md](reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md)** - Biological validation of 14 zebrafish tissue groups
- **[SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md](reference/SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md)** - How similarity-weighted penalties work
- **[WEIGHT_COMPUTATION_EXPLAINED.md](reference/WEIGHT_COMPUTATION_EXPLAINED.md)** - RNA-seq → similarity matrix → dissimilarity weights pipeline
- **[ORGANISM_NAMING_CLARIFICATION.md](reference/ORGANISM_NAMING_CLARIFICATION.md)** - Clarification on zebrafish vs human model naming
- **[ZEBRAFISH_DECIMA_OPTION.md](reference/ZEBRAFISH_DECIMA_OPTION.md)** - Alternative approach using full genomic context
- **[DIRECTED_EVOLUTION_COMPARISON.md](reference/DIRECTED_EVOLUTION_COMPARISON.md)** - Comparison with Mathias Voges' directed evolution

### [technical/](technical/) - Technical Architecture
Deep dives into system architecture and implementation:

- **[ARCHITECTURE.md](technical/ARCHITECTURE.md)** - Complete technical architecture and implementation details
- **[core_architecture_design.md](technical/core_architecture_design.md)** - Core architecture design decisions and rationale

### [development/](development/) - Active Development
Current experiments and implementation tracking:

- **[EXPERIMENT_LOG.md](development/EXPERIMENT_LOG.md)** - Active experiment tracking and results

### [session_notes/](session_notes/) - Session Notes
Development session notes and learnings:

- **[2025-02-12_animated_cot_demo.md](session_notes/2025-02-12_animated_cot_demo.md)** - Animated chain-of-thought demo session

### [archive/](archive/) - Historical Records
Completed implementation reports and historical documentation:

- **[priority3_completion.md](archive/priority3_completion.md)** - Minimal agent system implementation (Nov 18)
- **[priority3.5_completion.md](archive/priority3.5_completion.md)** - Similarity-weighted loss implementation (Nov 26)
- **[dissimilarity_fix_nov26.md](archive/dissimilarity_fix_nov26.md)** - Bug fix for dissimilarity penalization
- **[organism_naming_clarification.md](archive/organism_naming_clarification.md)** - Historical organism naming updates
- **[muscle_jobs_nov21.md](archive/muscle_jobs_nov21.md)** - Muscle enhancer design job submissions
- **[claude_dev_guide_v1.md](archive/claude_dev_guide_v1.md)** - Legacy development guide (superseded by CLAUDE.md)
- **[genome_wide_implementation_ready.md](archive/genome_wide_implementation_ready.md)** - Genome-wide prediction implementation (completed)
- **[refactoring_v1_figures.md](archive/refactoring_v1_figures.md)** - Figures directory refactoring (completed)

---

## Quick Navigation by Task

### I want to design a regulatory sequence
1. Start with **[guides/QUICK_START.md](guides/QUICK_START.md)**
2. Follow **[guides/HOW_TO_RUN_EXPERIMENTS.md](guides/HOW_TO_RUN_EXPERIMENTS.md)**
3. Evaluate results with **[guides/SEQUENCE_EVALUATION_GUIDE.md](guides/SEQUENCE_EVALUATION_GUIDE.md)**

### I want to understand the reward functions
1. Overview: **[design/LOSS_FUNCTIONS.md](design/LOSS_FUNCTIONS.md)**
2. Deep dive: **[design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md](design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md)**
3. Multi-tissue: **[design/loss-functions/MULTI_TISSUE_LOSS_PLAN.md](design/loss-functions/MULTI_TISSUE_LOSS_PLAN.md)**
4. ISM caveats: **[design/loss-functions/ISM_CAVEATS.md](design/loss-functions/ISM_CAVEATS.md)**

### I want to understand the agent architecture
1. **Agent architecture**: **[design/orchestration/AGENT_ARCHITECTURE.md](design/orchestration/AGENT_ARCHITECTURE.md)** - Guided workflow vs true agent
2. Orchestration: **[design/orchestration/ORCHESTRATION_IMPLEMENTATION.md](design/orchestration/ORCHESTRATION_IMPLEMENTATION.md)**
3. SDK migration: **[architecture/CLAUDE_AGENT_SDK_MIGRATION_PLAN.md](architecture/CLAUDE_AGENT_SDK_MIGRATION_PLAN.md)**
4. Framework comparison: **[architecture/FRAMEWORK_COMPARISON.md](architecture/FRAMEWORK_COMPARISON.md)**

### I want to understand the evaluation framework
1. Framework plan: **[design/evaluation/EVALUATION_FRAMEWORK_PLAN.md](design/evaluation/EVALUATION_FRAMEWORK_PLAN.md)**
2. Scoring framework: **[design/evaluation/SCORING_FRAMEWORK.md](design/evaluation/SCORING_FRAMEWORK.md)**
3. Composite scoring: **[design/evaluation/COMPOSITE_SCORING_PLAN.md](design/evaluation/COMPOSITE_SCORING_PLAN.md)**

### I want to run genome-wide analysis
1. Guide: **[guides/GENOME_WIDE_ANALYSIS.md](guides/GENOME_WIDE_ANALYSIS.md)**
2. Full workflow: **[guides/WORKFLOW.md](guides/WORKFLOW.md)**

---

## Branch-to-Folder Mapping

| Git Branch | Primary Folder | Purpose |
|------------|----------------|---------|
| `loss-functions` | `design/loss-functions/` | Multi-tissue loss development |
| `evaluation-analysis` | `design/evaluation/` | Scoring and evaluation framework |
| `reasoning-improve` | `design/orchestration/` | Agent orchestration improvements |
| `claude-agent-sdk` | `architecture/` | SDK migration work |
| `data-pipeline` | `design/data-pipeline/` | Data processing pipelines |

---

## External Resources

- **Main README**: `../README.md` - Project overview and setup
- **Claude Code Guide**: `../CLAUDE.md` - Development instructions for Claude Code
- **Security**: `../SECURITY.md` - API key security and best practices
- **Examples**: `../examples/` - Working code examples
- **Reports**: `../reports/` - Experimental analysis reports
- **Data**: `../data/` - Validated tissue groupings and similarity matrices

---

## Contributing to Documentation

When adding new documentation:

1. **Choose the right directory**:
   - User-facing guides → `guides/`
   - Design/planning → `design/` (use subdirs for branch-specific work)
   - SDK/framework architecture → `architecture/`
   - Reference material → `reference/`
   - Technical details → `technical/`
   - Active experiments → `development/`
   - Completed work → `archive/`

2. **Update this README**: Add your document to the appropriate section above

3. **Use branch-aligned subdirs**: If working on a feature branch, place docs in the corresponding subdir

4. **Keep it current**: Move documents to `archive/` when they become historical

---

**Last Updated**: February 17, 2026

**Questions?** See the main [README.md](../README.md) or check [guides/QUICK_START.md](guides/QUICK_START.md) to get started!
