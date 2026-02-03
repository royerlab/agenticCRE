# AgenticCRE Documentation

Welcome to the AgenticCRE documentation! This directory contains all project documentation organized by purpose.

---

## 📚 Documentation Structure

### 🚀 [guides/](guides/) - User Guides
Start here if you want to use AgenticCRE:

- **[QUICK_START.md](guides/QUICK_START.md)** - Get started with the Meta-Agent reasoning system in 5 minutes
- **[REASONING_SYSTEM_GUIDE.md](guides/REASONING_SYSTEM_GUIDE.md)** - Complete guide to the Meta-Agent reasoning system
- **[HOW_TO_RUN_EXPERIMENTS.md](guides/HOW_TO_RUN_EXPERIMENTS.md)** - Step-by-step guide to designing regulatory sequences
- **[SEQUENCE_EVALUATION_GUIDE.md](guides/SEQUENCE_EVALUATION_GUIDE.md)** - TF motif scanning and biological interpretation

### 🎨 [design/](design/) - Design & Planning
Advanced reward function design, optimization strategies, and agent architecture:

- **[AGENT_ARCHITECTURE.md](design/AGENT_ARCHITECTURE.md)** - ⭐ **NEW** Agent architecture: guided workflow vs true agentic behavior, turn-based loop explained
- **[REWARD_FUNCTION_DESIGN_DEEP_DIVE.md](design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md)** - Comprehensive exploration of reward function strategies (threshold-based, hierarchical, similarity-weighted)
- **[LOSS_FUNCTIONS.md](design/LOSS_FUNCTIONS.md)** - Overview of implemented loss functions (SimpleLoss, SimilarityWeightedLoss)
- **[TIERED_OPTIMIZATION_STRATEGY.md](design/TIERED_OPTIMIZATION_STRATEGY.md)** - Two-stage optimization leveraging developmental hierarchy
- **[PHASE2_MOTIF_ANALYSIS_PLAN.md](design/PHASE2_MOTIF_ANALYSIS_PLAN.md)** - Detailed motif scanning pipeline implementation plan

### 📖 [reference/](reference/) - Reference Documentation
Detailed technical references and explanations:

- **[CELLTYPE_TISSUE_GROUPING_VALIDATION.md](reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md)** - Biological validation of 14 zebrafish tissue groups (60+ pages with literature support)
- **[SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md](reference/SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md)** - How similarity-weighted penalties work
- **[WEIGHT_COMPUTATION_EXPLAINED.md](reference/WEIGHT_COMPUTATION_EXPLAINED.md)** - RNA-seq → similarity matrix → dissimilarity weights pipeline
- **[ORGANISM_NAMING_CLARIFICATION.md](reference/ORGANISM_NAMING_CLARIFICATION.md)** - Clarification on zebrafish vs human model naming
- **[ZEBRAFISH_DECIMA_OPTION.md](reference/ZEBRAFISH_DECIMA_OPTION.md)** - Alternative approach using full genomic context

### 🔧 [technical/](technical/) - Technical Architecture
Deep dives into system architecture and implementation:

- **[ARCHITECTURE.md](technical/ARCHITECTURE.md)** - Complete technical architecture and implementation details
- **[core_architecture_design.md](technical/core_architecture_design.md)** - Core architecture design decisions and rationale

### 🧪 [development/](development/) - Active Development
Current experiments and implementation tracking:

- **[EXPERIMENT_LOG.md](development/EXPERIMENT_LOG.md)** - Active experiment tracking and results
  - Muscle promoter experiment (Nov 19-21)
  - 25 celltype comparison (Dec 2-7)
  - Simple vs similarity-weighted analysis

### 📦 [archive/](archive/) - Historical Records
Completed implementation reports and historical documentation:

- **[priority3_completion.md](archive/priority3_completion.md)** - Minimal agent system implementation (Nov 18)
- **[priority3.5_completion.md](archive/priority3.5_completion.md)** - Similarity-weighted loss implementation (Nov 26)
- **[dissimilarity_fix_nov26.md](archive/dissimilarity_fix_nov26.md)** - Bug fix for dissimilarity penalization
- **[organism_naming_clarification.md](archive/organism_naming_clarification.md)** - Historical organism naming updates
- **[muscle_jobs_nov21.md](archive/muscle_jobs_nov21.md)** - Muscle enhancer design job submissions

---

## 🎯 Quick Navigation by Task

### I want to design a regulatory sequence
1. Start with **[guides/QUICK_START.md](guides/QUICK_START.md)**
2. Follow **[guides/HOW_TO_RUN_EXPERIMENTS.md](guides/HOW_TO_RUN_EXPERIMENTS.md)**
3. Evaluate results with **[guides/SEQUENCE_EVALUATION_GUIDE.md](guides/SEQUENCE_EVALUATION_GUIDE.md)**

### I want to understand the reward functions
1. Overview: **[design/LOSS_FUNCTIONS.md](design/LOSS_FUNCTIONS.md)**
2. Deep dive: **[design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md](design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md)**
3. Implementation details: **[reference/SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md](reference/SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md)**

### I want to understand the tissue groupings
1. Main validation: **[reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md](reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md)**
2. Usage in rewards: **[design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md](design/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md)** (Sections 3.1.3, 4.4, Appendix A)
3. Code examples: `../examples/tissue_grouping_reward_functions.py`

### I want to understand the system architecture
1. **Agent architecture**: **[design/AGENT_ARCHITECTURE.md](design/AGENT_ARCHITECTURE.md)** - Guided workflow vs true agent, turn-based loop
2. High-level overview: **[technical/ARCHITECTURE.md](technical/ARCHITECTURE.md)**
3. Design decisions: **[technical/core_architecture_design.md](technical/core_architecture_design.md)**
4. Implementation history: **[archive/priority3_completion.md](archive/priority3_completion.md)** and **[archive/priority3.5_completion.md](archive/priority3.5_completion.md)**

### I want to understand guided workflow vs true agent
1. **Start here**: **[design/AGENT_ARCHITECTURE.md](design/AGENT_ARCHITECTURE.md)** - Complete explanation with examples
2. Example scripts:
   - Guided Workflow: `scripts/eye_enhancer_24hpf_SDK_v4/`
   - True Agent: `scripts/eye_enhancer_24hpf_SDK_v5/`
3. Diagnosis example: `results/eye_enhancer_24hpf_SDK_v4/summary_diagnosis.md`

### I want to see experimental results
1. Current experiments: **[development/EXPERIMENT_LOG.md](development/EXPERIMENT_LOG.md)**
2. Analysis reports: `../reports/` directory
3. Example results: `../examples/hematopoietic_vasculature_promoter/RESULTS.md`

---

## 📝 Documentation Standards

### File Naming Conventions
- **Guides**: Descriptive names (e.g., `HOW_TO_RUN_EXPERIMENTS.md`)
- **Technical**: Descriptive names (e.g., `ARCHITECTURE.md`)
- **Archive**: Include date or milestone (e.g., `priority3_completion.md`, `dissimilarity_fix_nov26.md`)

### Cross-References
When referencing other documentation:
- Use relative paths: `[Guide](../guides/QUICK_START.md)`
- Include section links when relevant: `[Tissue Groups](reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md#neural-group)`

### Document Metadata
All major documents should include:
```markdown
**Date**: YYYY-MM-DD
**Status**: [Active/Reference/Archived]
**Version**: X.Y (if applicable)
```

---

## 🔗 External Resources

- **Main README**: `../README.md` - Project overview and setup
- **Claude Code Guide**: `../claude.md` - Comprehensive development guide for Claude Code
- **Security**: `../SECURITY.md` - API key security and best practices
- **Examples**: `../examples/` - Working code examples
- **Reports**: `../reports/` - Experimental analysis reports
- **Data**: `../data/` - Validated tissue groupings and similarity matrices

---

## 🤝 Contributing to Documentation

When adding new documentation:

1. **Choose the right directory**:
   - User-facing guides → `guides/`
   - Design/planning → `design/`
   - Reference material → `reference/`
   - Technical details → `technical/`
   - Active experiments → `development/`
   - Completed work → `archive/`

2. **Update this README**: Add your document to the appropriate section above

3. **Add metadata**: Include date, status, and version at the top of your document

4. **Cross-reference**: Link to related documents

5. **Keep it current**: Move documents to `archive/` when they become historical

---

## 📊 Documentation Statistics

**Total Documents**: 28 markdown files
- Guides: 4 files
- Design/Planning: 4 files
- Reference: 5 files
- Technical: 2 files
- Development: 1 file
- Archive: 5 files
- Examples: 2 files (in `../examples/`)
- Reports: 4 files (in `../reports/`)
- Root: 3 files (README, SECURITY, claude.md)

**Last Updated**: December 9, 2025

---

**Questions?** See the main [README.md](../README.md) or check [guides/QUICK_START.md](guides/QUICK_START.md) to get started!
