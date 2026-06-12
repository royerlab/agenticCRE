# AgenticCRE Markdown Corpus Map

Generated: 2026-05-02 14:59

Total markdown files indexed: **220** (excluding `.git`, `logs`, `.pytest_cache`, `__pycache__`).

## Directory Counts

| Group | Count |
|---|---:|
| `(top-level)` | 8 |
| `.claude` | 1 |
| `agent_test` | 4 |
| `auto_design` | 7 |
| `benchmarks` | 1 |
| `docs/README.md` | 1 |
| `docs/analysis` | 2 |
| `docs/architecture` | 5 |
| `docs/archive` | 52 |
| `docs/auto-design` | 10 |
| `docs/consolidation-plan-2026-04-14.md` | 1 |
| `docs/design` | 10 |
| `docs/guides` | 8 |
| `docs/lessons` | 1 |
| `docs/project-positioning-strategy.md` | 1 |
| `docs/reference` | 5 |
| `docs/research` | 14 |
| `docs/slides` | 1 |
| `docs/weekly` | 8 |
| `examples` | 5 |
| `figures` | 1 |
| `prediction` | 1 |
| `results` | 48 |
| `scripts` | 1 |
| `skills` | 23 |
| `tests` | 1 |

## High-Priority Corpus

| File | Title / first heading | Notes / first content line |
|---|---|---|
| `CLAUDE.md` | AgenticCRE Development Context | This file provides context for AI assistants working on this codebase. |
| `CONTRIBUTING.md` | Contributing to AgenticCRE | This guide covers the project internals for developers and collaborators. |
| `ONBOARDING.md` | Welcome to Royer Lab | Based on yangjun9095's usage over the last 30 days: |
| `README.md` | AgenticCRE | **Agentic toolkit for data-driven cis-regulatory element design using Claude AI.** |
| `docs/architecture/celltype-cli-comp.md` | celltype-cli vs agenticCRE: Architecture Comparison & Improvement Roadmap | **Date**: February 2025 |
| `docs/architecture/execution-model.md` | AgenticCRE Execution Model | How a design task is distributed across the login node and SLURM compute nodes. |
| `docs/architecture/hook-ipc-modes.md` | Hook IPC Modes | How the `AgenticCREAgent` captures reasoning traces and audit logs, and why |
| `docs/architecture/sdk-architecture.md` | Agent SDK Architecture | > Current system architecture after the Claude Agent SDK migration (Mar 2026). |
| `docs/architecture/spatialagent-lessons.md` | SpatialAgent — Architectural Lessons for agenticCRE | **Written:** 2026-05-01. |
| `docs/auto-design/STATUS.md` | AutoDesign — Project Status | **Last updated:** 2026-03-21 |
| `docs/auto-design/autodesign-improvement.md` | AutoDesign: Retrospective & Improvement Plan | **Target**: Synthetic 200bp MHB promoter @ 16hpf, zebrafish |
| `docs/auto-design/autodesign_run_report_v2.md` | AutoDesign Run Report v2: MHB Fanout Evaluation | **Run ID:** `55e0bd30d99f` |
| `docs/auto-design/plan.md` | AutoDesign with Fanout: Competitive Strategy Search | **Date**: 2026-03-18 |
| `docs/auto-design/v2_v3_conclusions.md` | AutoDesign V2 & V3 — Conclusions | --- |
| `docs/auto-design/v4_brainstorm.md` | AutoDesign v4 — Brainstorm | *Written during Run 3 (job 28696842). These are ideas for the next iteration.* |
| `docs/auto-design/v4_design.md` | AutoDesign V4 — Design Document | *Written after Run 3 results. Builds on learnings from Runs 1–3.* |
| `docs/auto-design/v4_plan_autoresearch.md` | AutoDesign V4 — Autoresearch-Style Design | *Written after Run 3. Builds on the karpathy/autoresearch paradigm.* |
| `docs/auto-design/v4_run_log.md` | AutoDesign V4 Run Log — MHB @ 16hpf | **Loop job**: SLURM 28882887 (`loop_20260323_095423`) |
| `docs/auto-design/v4_v5_v6_report.md` | AutoDesign V4 / V5 / V6 — Comprehensive Report | **Target**: Synthetic 200bp MHB promoter @ 16hpf, zebrafish |
| `docs/design/LLM_BACKEND_ABSTRACTION.md` | LLM Backend Abstraction Layer | **Status:** Proposed |
| `docs/design/P0_IMPROVEMENT_PLAN.md` | P0 Improvement Plan for agenticCRE | **Based on**: Architecture analysis comparing protein-design-skills and agenticCRE |
| `docs/design/auto-design-brainstorm.md` | AutoDesign: Autonomous CRE Design via LLM-Guided Experiment Loops | **Date**: 2026-03-16 |
| `docs/design/coda_implementation.md` | CODA/Malinois Model Integration Plan | Integrate the CODA/Malinois model (from boda2 repository) into agenticCRE as a new tool module. This enables human MPRA-based sequence-to-function predictions for K562, HepG2, and  |
| `docs/design/cross-locus-ism-comparison.md` | Cross-Locus ISM Comparison: pIGLET Safe Harbor Sites vs. chr4 | All ISM optimization experiments to date used a single genomic locus (chr4:29480218, "MHB_default"). Since Decima uses a 524kb genomic window for prediction, the flanking sequence  |
| `docs/design/pareto-analysis-mhb.md` | Pareto Front Analysis: MHB Seed Exploration | **Date**: Mar 2026 |
| `docs/design/peak-seed-analysis.md` | ATAC Peak Seeds for DanioDecima ISM | All current CRE design starts from random 200bp seeds or a handful of endogenous promoters. The zebrahub-multiome peak UMAP (640K ATAC-seq peaks, 28 cell types, 6 timepoints) conta |
| `docs/design/per-gene-design-plan.md` | Per-Gene CRE Design — Implementation Plan | **Date**: 2026-03-03 |
| `docs/design/polygraph-ood-analysis.md` | Polygraph OOD Analysis for Designed CRE Sequences | After ISM optimization produces designed CRE sequences, we need to know: |
| `docs/design/sequence-optimization-algorithms-survey.md` | Scalable algorithms for DNA enhancer design beyond ISM | **The computational bottleneck of in silico mutagenesis (ISM) for regulatory sequence design has spawned a rich algorithmic landscape.** Gradient-based methods like FastSeqProp ach |
| `docs/guides/GENOME_WIDE_ANALYSIS.md` | Genome-Wide Promoter Activity Analysis | This module implements a complete pipeline for genome-wide promoter activity prediction and clustering using the DanioDecima model. |
| `docs/guides/HOW_TO_RUN_AGENT.md` | How to Run the AgenticCRE Agent | Quick reference guide for running the AgenticCRE command-line agent. |
| `docs/guides/HOW_TO_RUN_EXPERIMENTS.md` | How to Design a Muscle Enhancer for 14-19 hpf | This guide shows you how to run the agent to design a synthetic muscle enhancer active at 14-19 hours post fertilization (hpf) in zebrafish. |
| `docs/guides/QUICK_START.md` | Quick Start: Meta-Agent Reasoning System | **🎯 Goal:** Design regulatory elements using natural language - no manual scripting needed! |
| `docs/guides/REASONING_SYSTEM_GUIDE.md` | Meta-Agent Reasoning System - Implementation Guide | **Status:** ✅ Complete - Ready to use |
| `docs/guides/SDK_HOOKS.md` | SDK Hooks - Observability for AgenticCREClient | **Status:** Implemented in `src/agenticcre/sdk/client.py` |
| `docs/guides/SEQUENCE_EVALUATION_GUIDE.md` | Sequence Evaluation Pipeline: TF Motif Scanning & Biological Interpretation | **Author**: Yang-Joon Kim |
| `docs/guides/WORKFLOW.md` | AgenticCRE: Complete Workflow Documentation | **3-Phase Pipeline for Cell-Type-Specific Regulatory Element Design and Analysis** |
| `docs/lessons/objective-function-evaluation-protocol.md` | Objective Function Evaluation Protocol | **Status**: MANDATORY for all CRE design objective function evaluations |
| `docs/reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md` | Zebrafish Celltype Tissue Grouping Validation Report | **Date**: 2025-12-08 |
| `docs/reference/ORGANISM_NAMING_CLARIFICATION.md` | Organism Naming Clarification: Human vs. Zebrafish | **TL;DR:** The checkpoint is called "Human_Decima_0" but the model actually predicts **zebrafish** regulatory activity. You are designing sequences for **zebrafish**, not human. |
| `docs/reference/ZEBRAFISH_DECIMA_OPTION.md` | Zebrafish-Specific Decima Option | **Date:** 2025-11-19 |
| `docs/reference/decima-checkpoints.md` | Model Checkpoints for Directed Evolution | This document explains the model checkpoints used in the directed evolution pipeline (`9_design/`) and clarifies the relationship between pretrained weights and fine-tuned checkpoi |
| `docs/reference/decima_zebrahub_finetuned_checkpoint.md` | Decima ZebraHub Fine-tuned Checkpoint Documentation | **Date Created:** December 1, 2025 |
| `docs/research/MHB-benchmark.md` | MHB Objective Function Benchmark: 8-Way Comparison | **Date**: 2026-02-27 (initial), **Updated**: 2026-03-03 (Round 2: CODA-inspired + log-gap) |
| `docs/research/fastseqprop-sweep.md` | FastSeqProp Hyperparameter Sweep Report | **Date**: 2026-03-08 |
| `docs/research/motif-scan-mhb.md` | Motif Scanning Analysis — MHB ISM-Optimized Sequences (pIGLET24b) | **Date:** 2026-04-03 |
| `docs/research/objective-function-for-lightsheet.md` | Objective Function Selection for Lightsheet Imaging of Synthetic CREs | **Date**: 2026-03-13 |
| `docs/research/objective-function-lit-search.md` | Literature Review: Objective Functions for CRE / Enhancer Sequence Design | **Date**: 2026-02-28 |
| `docs/research/objective-functions/MATHEMATICAL_RATIONALE.md` | Mathematical Rationale: Why Log-Gap Wins | > Deep dive into the gradient structure and failure modes of each objective function family. |
| `docs/research/objective-functions/MULTI_TISSUE_LOSS_PLAN.md` | Multi-Tissue Loss Function Implementation Plan | Implement `MultiTissueLoss` class that enables targeting multiple tissue groups with configurable weights for CRE design. |
| `docs/research/objective-functions/OBJECTIVE_FUNCTION_REFERENCE.md` | Objective Function Reference Guide | > Consolidated reference for all 9 ISM objective modes in `optimize_sequence()`. |
| `docs/research/objective-functions/README.md` | Objective Functions for CRE Design | This directory contains documentation for objective functions used in sequence optimization. |
| `docs/research/objective-functions/TEMPORAL_OBJECTIVE_IMPLEMENTATION.md` | Temporal Objective Function Implementation | **Branch**: `obj-functions` |
| `docs/research/reproduce_daniodecima/README.md` | Reproducing Danio Decima Sequence Design | This directory documents how to reproduce Mathias Voges's directed evolution |
| `docs/research/reproduce_daniodecima/analysis_summary.md` | Directed Evolution Sequence Design: Comprehensive Analysis | > Analysis of Mathias Voges's directed evolution experiments for cell-type-specific |
| `docs/research/seed-exploration.md` | Seed Sequence Exploration for Directed Evolution | **Branch**: `seed-seq-init` |
| `docs/research/sequence-length-report.md` | Sequence Length Concatenation: Simple-Gap vs Log-Gap Comparison | **Date:** 2026-03-06 |
| `skills/atac-peaks/SKILL.md` | ATAC Peaks Analysis | Analyze chromatin accessibility (ATAC-seq) data to identify open chromatin regions near gene transcription start sites. This helps refine promoter boundaries to focus on truly acce |
| `skills/atlas-search/SKILL.md` | Atlas Search | Search the curated registry of single-cell atlases to find appropriate data sources for your analysis. Supports zebrafish, human, and mouse atlases. |
| `skills/compute-setup/SKILL.md` | Compute Setup - HPC Configuration | Setup guide for running AgenticCRE on SLURM/HPC systems. |
| `skills/cre-design/SKILL.md` | CRE Design - Natural Language Interface | Design cell-type-specific regulatory elements by describing your biological goal in natural language. |
| `skills/cre-design/references/zebrafish-celltypes.md` | Zebrafish Cell Types Reference | Complete reference of cell types available in the Decima zebrafish model across developmental timepoints. |
| `skills/cre-pipeline/SKILL.md` | CRE Pipeline - Full Automated Workflow | Complete CRE design pipeline with multi-agent orchestration. |
| `skills/de-analysis/SKILL.md` | Differential Expression Analysis | Identify genes that are differentially expressed in a target cell type compared to all other cell types at the same developmental timepoint. |
| `skills/decima-filter-tasks/SKILL.md` | Decima Filter Tasks - Cell Type Filtering | Filter prediction tasks by cell type and timepoint. |
| `skills/decima-list-celltypes/SKILL.md` | Decima List Cell Types - Discovery | Discover available cell types at developmental timepoints. |
| `skills/decima-optimize/SKILL.md` | Decima Optimize - Directed Evolution | Optimize DNA sequences for cell-type-specific regulatory activity. |
| `skills/decima-optimize/references/optimization-params.md` | Optimization Parameters Reference | Detailed guide for tuning Decima optimization parameters. |
| `skills/decima-predict/SKILL.md` | Decima Predict - Activity Prediction | Predict regulatory element activity across 304 zebrafish cell types. |
| `skills/jaspar-scan/SKILL.md` | JASPAR Motif Scanning | Scan DNA sequences against the JASPAR database to identify potential transcription factor binding sites. This reveals which TFs might bind to your designed sequence. |
| `skills/motif-validate/SKILL.md` | Motif Validation | Cross-reference discovered TF motifs with known cell-type markers from biological databases (ZFIN for zebrafish). This validates that your designed sequence contains biologically r |
| `skills/multi-init-optimize/SKILL.md` | Multi-Initialization Optimization | Run ISM optimization from multiple starting sequences in parallel. This increases the chance of finding high-quality designs by exploring different regions of sequence space. |
| `skills/polygraph-score/SKILL.md` | Polygraph Naturalness Scoring | Score how "natural" a designed DNA sequence is by comparing it to embeddings of real promoter/enhancer sequences. Synthetic sequences that are too different from natural sequences  |
| `skills/promoter-extract/SKILL.md` | Promoter Sequence Extraction | Extract DNA sequences from promoter regions (around TSS) for a list of genes. These sequences can be used as starting points for optimization. |
| `skills/promoter-pipeline/SKILL.md` | Promoter Design Pipeline | Orchestrate the complete promoter design workflow from atlas discovery through validated, cell-type-specific sequences. This skill coordinates multiple tools to produce biologicall |
| `skills/random-sequence/SKILL.md` | Random Sequence - Sequence Generation | Generate random DNA sequences for baseline and control experiments. |
| `skills/sequence-analysis/SKILL.md` | Sequence Analysis - Motif Scanning | Analyze designed sequences for TF binding motifs. |
| `skills/sequence-validation/SKILL.md` | Sequence Validation - Quality Control | Validate designed sequences for experimental readiness. |
| `skills/similarity-optimize/SKILL.md` | Similarity-Weighted Optimization | Optimize DNA sequences using ISM (In Silico Mutagenesis) with similarity-weighted loss. This penalizes off-target activity more heavily for cell types that are biologically dissimi |
| `skills/tfmodisco-discover/SKILL.md` | TFmodisco Motif Discovery | Discover de novo TF binding motifs from ISM (In Silico Mutagenesis) importance scores. Unlike JASPAR scanning which matches known motifs, TFmodisco can discover novel regulatory pa |

## Full Markdown Inventory

### `(top-level)` (8)

- `.worktree-context.md` — **Manual-Run Branch**
- `CLAUDE.md` — **AgenticCRE Development Context**
- `CONTRIBUTING.md` — **Contributing to AgenticCRE**
- `ONBOARDING.md` — **Welcome to Royer Lab**
- `README.md` — **AgenticCRE**
- `SECURITY.md` — **Security Policy**
- `knowledge_graph_summary.md` — **Knowledge Graph Summary**
- `report-outline-2026-03-24.md` — **Report Outline: Cross-Locus ISM Comparison — pIGLET Safe Harbor Sites vs. chr4**

### `.claude` (1)

- `.claude/skills/worktree-status/SKILL.md` — **Git Worktree Status Summary**

### `agent_test` (4)

- `agent_test/ledidi_vs_ism.md` — **Ledidi vs ISM Comparison Analysis**
- `agent_test/results/ledidi_fixed_20260212_100755/report_20260212_100755.md` — **Fixed Ledidi vs ISM Comparison Report**
- `agent_test/results/ledidi_vs_ism_20260210_145803/report_20260210_181548.md` — **Ledidi vs ISM Comparison Report**
- `agent_test/results/ledidi_vs_ism_20260211_001546/report_20260211_030729.md` — **Ledidi vs ISM Comparison Report**

### `auto_design` (7)

- `auto_design/benchmark/ism_adalead_mhb/adalead-mhb-80seeds-4obj.md` — **AdaLead with 80-Seed Multi-Objective Population: MHB @ 16hpf**
- `auto_design/benchmark/ism_adalead_mhb/report_ism_adalead.md` — **Two-Step ISM → AdaLead Benchmark: MHB @ 16hpf**
- `auto_design/program_mhb.md` — **AutoDesign Program: MHB Specificity @ 16hpf**
- `auto_design/v5/program_mhb.md` — **AutoDesign Program: MHB Specificity @ 16hpf**
- `auto_design/v6/program_mhb.md` — **AutoDesign Program: MHB Specificity @ 16hpf**
- `auto_design/v7/program_mhb.md` — **AutoDesign Program: MHB Specificity @ 16hpf**
- `auto_design/v8/program_mhb.md` — **AutoDesign V8 Program: MHB @ 16hpf**

### `benchmarks` (1)

- `benchmarks/README.md` — **Natural Enhancer Benchmark Suite**

### `docs/README.md` (1)

- `docs/README.md` — **AgenticCRE Documentation**

### `docs/analysis` (2)

- `docs/analysis/competitive-analysis-2026-05-02.md` — **AgenticCRE Competitive Analysis Plan**
- `docs/analysis/repo-status-2026-05-02.md` — **AgenticCRE Worktree / PR Status Audit**

### `docs/architecture` (5)

- `docs/architecture/celltype-cli-comp.md` — **celltype-cli vs agenticCRE: Architecture Comparison & Improvement Roadmap**
- `docs/architecture/execution-model.md` — **AgenticCRE Execution Model**
- `docs/architecture/hook-ipc-modes.md` — **Hook IPC Modes**
- `docs/architecture/sdk-architecture.md` — **Agent SDK Architecture**
- `docs/architecture/spatialagent-lessons.md` — **SpatialAgent — Architectural Lessons for agenticCRE**

### `docs/archive` (52)

- `docs/archive/AGENTIC_ARCHITECTURE_PROPOSAL.md` — **Agentic Architecture Proposal: True LLM-Orchestrated Design**
- `docs/archive/AGENT_IMPROVEMENT_V2.md` — **AgenticCRE Agent Improvement v2: Extended Workflow & New Skills**
- `docs/archive/CLAUDE_AGENT_SDK_MIGRATION_PLAN.md` — **AgenticCRE: Hybrid Claude Agent SDK Migration Plan**
- `docs/archive/E2E-test-ism-viewer.md` — **Multi-Seed ISM Viewer Integration Plan**
- `docs/archive/OBJECTIVE_FUNCTIONS.md` — **Objective Functions for Regulatory Sequence Design**
- `docs/archive/ORCHESTRATION_IMPROVEMENT_PLAN.md` — **Orchestration Agent Improvement Plan**
- `docs/archive/PHASE2_MOTIF_ANALYSIS_PLAN.md` — **[HISTORICAL DOCUMENT] Detailed Implementation Plan: Motif Scanning Pipeline**
- `docs/archive/REASONING_IMPROVEMENT_PLAN.md` — **Plan: Reasoning Infrastructure Improvement**
- `docs/archive/REASONING_PHILOSOPHY_COMPARISON.md` — **Reasoning Philosophy Comparison: Three Agentic Frameworks**
- `docs/archive/REWARD_FUNCTION_DESIGN_DEEP_DIVE.md` — **Reward Function Design: Deep Dive into Loss Functions for Regulatory Sequence Optimization**
- `docs/archive/SLURM_JOB_OFFLOADING.md` — **SLURM Job Offloading Implementation Plan**
- `docs/archive/TEMPORAL_OBJECTIVE_STRATEGIES.md` — **Temporal Dynamics in CRE Objective Functions**
- `docs/archive/TIERED_OPTIMIZATION_STRATEGY.md` — **Tiered Optimization Strategy for Enhancer Design**
- `docs/archive/agentic-workflow-debug.md` — **Agentic Workflow Debug Report**
- `docs/archive/claude_dev_guide_v1.md` — **AgenticCRE - Claude Code Project Guide**
- `docs/archive/core_architecture_design.md` — **AgenticCRE Core Architecture Design**
- `docs/archive/dissimilarity_fix_nov26.md` — **Dissimilarity-Based Penalization Fix Summary**
- `docs/archive/experiment-log.md` — **Experiment Log: Multi-Celltype Enhancer Design**
- `docs/archive/genome_wide_implementation_ready.md` — **Parallelized Genome-Wide Prediction - READY TO RUN! 🚀**
- `docs/archive/migration_to_agent_sdk.md` — **Migration to Claude Agent SDK: Analysis & Plan**
- `docs/archive/muscle_jobs_nov21.md` — **Muscle Enhancer Design Jobs - Submission Summary**
- `docs/archive/organism_naming_clarification.md` — **Organism Naming Clarification - Updates Summary**
- `docs/archive/pre-sdk-migration/agent_architecture_workflow_vs_true_agent.md` — **Agent Architecture: Workflow vs True Agent**
- `docs/archive/pre-sdk-migration/ARCHITECTURE.md` — **AgenticCRE: Technical Details & Architecture**
- `docs/archive/pre-sdk-migration/FRAMEWORK_COMPARISON.md` — **Agentic Framework Architecture Analysis**
- `docs/archive/pre-sdk-migration/ORCHESTRATION_IMPLEMENTATION.md` — **Orchestration Agent Improvement - Implementation Summary**
- `docs/archive/pre-sdk-migration/RICH_CLI_DESIGN.md` — **AgenticCRE Rich CLI Design**
- `docs/archive/pre-sdk-migration/agent_architecture.md` — **AgenticCRE Agent Architecture**
- `docs/archive/pre-sdk-migration/migration_to_agent_sdk_v2.md` — **Migration to Claude Agent SDK v2: Revised Architecture Plan**
- `docs/archive/priority3.5_completion.md` — **Priority 3.5 Completion Report**
- `docs/archive/priority3_completion.md` — **Minimal Agent System - Implementation Complete! ✅**
- `docs/archive/refactoring_v1_figures.md` — **Repository Refactoring v1: Figures Directory Organization**
- `docs/archive/resolved-investigations/DIRECTED_EVOLUTION_COMPARISON.md` — **Analysis Session: December 10, 2025**
- `docs/archive/resolved-investigations/ISM_weighted_MHB_example.md` — **Similarity-Weighted ISM for Midbrain Hindbrain Boundary (MHB)**
- `docs/archive/resolved-investigations/MATHIAS_DIRECTED_EVOLUTION_RESULTS_ANALYSIS.md` — **Analysis: Mathias Voges Directed Evolution Results**
- `docs/archive/resolved-investigations/MUSCLE_EXPERIMENT_COMPARISON.md` — **Why Did the Muscle Promoter Experiment Work So Well?**
- `docs/archive/resolved-investigations/SIMILARITY_WEIGHTED_PENALIZATION_EXPLAINED.md` — **Similarity-Weighted Penalization Schema Explained**
- `docs/archive/resolved-investigations/SIMPLE_VS_WEIGHTED_ANALYSIS_REPORT.md` — **Simple vs Weighted (Power=2) Analysis Report**
- `docs/archive/resolved-investigations/WEIGHT_COMPUTATION_EXPLAINED.md` — **How Weights Between Cell Types Are Computed**
- `docs/archive/resolved-investigations/muscle-enhancer-diagnosis.md` — **Diagnosis: muscle-enhancer-test vs Mathias' Myotome Optimization**
- `docs/archive/resolved-investigations/obj-function-variant-ideas-Feb2026.md` — **Objective Function Variants for CRE Specificity**
- `docs/archive/resolved-investigations/reproduce_mathias_ism.md` — **Reproduce Mathias' Directed Evolution (adaxial_cell)**
- `docs/archive/session-notes/2025-02-12_animated_cot_demo.md` — **Session Notes: Animated Chain-of-Thought Demo**
- `docs/archive/superseded-plans/CELLTYPE_CLUSTERING_PLAN.md` — **Semantic Celltype Clustering and Re-analysis Plan**
- `docs/archive/superseded-plans/COMPOSITE_SCORING_PLAN.md` — **Composite Scoring Framework: Implementation Plan**
- `docs/archive/superseded-plans/EVALUATION_FRAMEWORK_PLAN.md` — **Evaluation & Analysis Framework for AgenticCRE**
- `docs/archive/superseded-plans/SCORING_FRAMEWORK.md` — **Scoring Framework for Synthetic Regulatory Sequences**
- `docs/archive/superseded-plans/automation-opportunities.md` — **Automation Opportunities**
- `docs/archive/superseded-plans/e2e-validation-plan.md` — **E2E Validation Plan for AgenticCREAgent**
- `docs/archive/superseded-plans/plan-cns-v1-tissue.md` — **Plan: Design CNS Enhancer at 16hpf Using V1 Tissue-Level DanioDecima Model**
- `docs/archive/superseded-plans/seed-strategy-design.md` — **Gene Initialization & Seed Strategy Design**
- `docs/archive/superseded-plans/sequence-length-mhb-experiments.md` — **Plan: Sequence Length Effect on Specificity (Concatenation Experiment)**

### `docs/auto-design` (10)

- `docs/auto-design/STATUS.md` — **AutoDesign — Project Status**
- `docs/auto-design/autodesign-improvement.md` — **AutoDesign: Retrospective & Improvement Plan**
- `docs/auto-design/autodesign_run_report_v2.md` — **AutoDesign Run Report v2: MHB Fanout Evaluation**
- `docs/auto-design/plan.md` — **AutoDesign with Fanout: Competitive Strategy Search**
- `docs/auto-design/v2_v3_conclusions.md` — **AutoDesign V2 & V3 — Conclusions**
- `docs/auto-design/v4_brainstorm.md` — **AutoDesign v4 — Brainstorm**
- `docs/auto-design/v4_design.md` — **AutoDesign V4 — Design Document**
- `docs/auto-design/v4_plan_autoresearch.md` — **AutoDesign V4 — Autoresearch-Style Design**
- `docs/auto-design/v4_run_log.md` — **AutoDesign V4 Run Log — MHB @ 16hpf**
- `docs/auto-design/v4_v5_v6_report.md` — **AutoDesign V4 / V5 / V6 — Comprehensive Report**

### `docs/consolidation-plan-2026-04-14.md` (1)

- `docs/consolidation-plan-2026-04-14.md` — **AgenticCRE Consolidation Plan**

### `docs/design` (10)

- `docs/design/LLM_BACKEND_ABSTRACTION.md` — **LLM Backend Abstraction Layer**
- `docs/design/P0_IMPROVEMENT_PLAN.md` — **P0 Improvement Plan for agenticCRE**
- `docs/design/auto-design-brainstorm.md` — **AutoDesign: Autonomous CRE Design via LLM-Guided Experiment Loops**
- `docs/design/coda_implementation.md` — **CODA/Malinois Model Integration Plan**
- `docs/design/cross-locus-ism-comparison.md` — **Cross-Locus ISM Comparison: pIGLET Safe Harbor Sites vs. chr4**
- `docs/design/pareto-analysis-mhb.md` — **Pareto Front Analysis: MHB Seed Exploration**
- `docs/design/peak-seed-analysis.md` — **ATAC Peak Seeds for DanioDecima ISM**
- `docs/design/per-gene-design-plan.md` — **Per-Gene CRE Design — Implementation Plan**
- `docs/design/polygraph-ood-analysis.md` — **Polygraph OOD Analysis for Designed CRE Sequences**
- `docs/design/sequence-optimization-algorithms-survey.md` — **Scalable algorithms for DNA enhancer design beyond ISM**

### `docs/guides` (8)

- `docs/guides/GENOME_WIDE_ANALYSIS.md` — **Genome-Wide Promoter Activity Analysis**
- `docs/guides/HOW_TO_RUN_AGENT.md` — **How to Run the AgenticCRE Agent**
- `docs/guides/HOW_TO_RUN_EXPERIMENTS.md` — **How to Design a Muscle Enhancer for 14-19 hpf**
- `docs/guides/QUICK_START.md` — **Quick Start: Meta-Agent Reasoning System**
- `docs/guides/REASONING_SYSTEM_GUIDE.md` — **Meta-Agent Reasoning System - Implementation Guide**
- `docs/guides/SDK_HOOKS.md` — **SDK Hooks - Observability for AgenticCREClient**
- `docs/guides/SEQUENCE_EVALUATION_GUIDE.md` — **Sequence Evaluation Pipeline: TF Motif Scanning & Biological Interpretation**
- `docs/guides/WORKFLOW.md` — **AgenticCRE: Complete Workflow Documentation**

### `docs/lessons` (1)

- `docs/lessons/objective-function-evaluation-protocol.md` — **Objective Function Evaluation Protocol**

### `docs/project-positioning-strategy.md` (1)

- `docs/project-positioning-strategy.md` — **Project Positioning Strategy**

### `docs/reference` (5)

- `docs/reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md` — **Zebrafish Celltype Tissue Grouping Validation Report**
- `docs/reference/ORGANISM_NAMING_CLARIFICATION.md` — **Organism Naming Clarification: Human vs. Zebrafish**
- `docs/reference/ZEBRAFISH_DECIMA_OPTION.md` — **Zebrafish-Specific Decima Option**
- `docs/reference/decima-checkpoints.md` — **Model Checkpoints for Directed Evolution**
- `docs/reference/decima_zebrahub_finetuned_checkpoint.md` — **Decima ZebraHub Fine-tuned Checkpoint Documentation**

### `docs/research` (14)

- `docs/research/MHB-benchmark.md` — **MHB Objective Function Benchmark: 8-Way Comparison**
- `docs/research/fastseqprop-sweep.md` — **FastSeqProp Hyperparameter Sweep Report**
- `docs/research/motif-scan-mhb.md` — **Motif Scanning Analysis — MHB ISM-Optimized Sequences (pIGLET24b)**
- `docs/research/objective-function-for-lightsheet.md` — **Objective Function Selection for Lightsheet Imaging of Synthetic CREs**
- `docs/research/objective-function-lit-search.md` — **Literature Review: Objective Functions for CRE / Enhancer Sequence Design**
- `docs/research/objective-functions/MATHEMATICAL_RATIONALE.md` — **Mathematical Rationale: Why Log-Gap Wins**
- `docs/research/objective-functions/MULTI_TISSUE_LOSS_PLAN.md` — **Multi-Tissue Loss Function Implementation Plan**
- `docs/research/objective-functions/OBJECTIVE_FUNCTION_REFERENCE.md` — **Objective Function Reference Guide**
- `docs/research/objective-functions/README.md` — **Objective Functions for CRE Design**
- `docs/research/objective-functions/TEMPORAL_OBJECTIVE_IMPLEMENTATION.md` — **Temporal Objective Function Implementation**
- `docs/research/reproduce_daniodecima/README.md` — **Reproducing Danio Decima Sequence Design**
- `docs/research/reproduce_daniodecima/analysis_summary.md` — **Directed Evolution Sequence Design: Comprehensive Analysis**
- `docs/research/seed-exploration.md` — **Seed Sequence Exploration for Directed Evolution**
- `docs/research/sequence-length-report.md` — **Sequence Length Concatenation: Simple-Gap vs Log-Gap Comparison**

### `docs/slides` (1)

- `docs/slides/weekly-2026-03-16.md` — **AgenticCRE Weekly Update: Two Orthogonal Knobs for Synthetic Promoter Design**

### `docs/weekly` (8)

- `docs/weekly/2026-02-27.md` — **Weekly Development Review**
- `docs/weekly/2026-03-15.md` — **Weekly Development Review**
- `docs/weekly/2026-03-19.md` — **Weekly Development Review**
- `docs/weekly/2026-03-24.md` — **Weekly Development Review**
- `docs/weekly/2026-03-28.md` — **Weekly Development Review**
- `docs/weekly/pm-03222026-diagram.md` — **AgenticCRE Strategic Diagrams — 2026-03-22**
- `docs/weekly/pm-03222026.md` — **Project Manager Session — 2026-03-22 (Sprint 2026-W12)**
- `docs/weekly/pm-03302026.md` — **Project Manager Session — 2026-03-30 (Sprint 2026-W14)**

### `examples` (5)

- `examples/hematopoietic_vasculature_promoter/README.md` — **Example: Hematopoietic Vasculature Promoter Design**
- `examples/hematopoietic_vasculature_promoter/RESULTS.md` — **Results: Hematopoietic Vasculature Promoter Design**
- `examples/tbxta/design-schema-reasoning-tbxta.md` — **tbxta CRE Design — Reasoning Trace**
- `examples/tbxta/tbxta-design-plan.md` — **tbxta CRE Design Plan**
- `examples/tbxta/tbxta_knowledge.md` — **tbxta / notochord — Known Biology & Regulatory Elements**

### `figures` (1)

- `figures/all_promoters_analysis/README.md` — **All Promoters Analysis Figures**

### `prediction` (1)

- `prediction/README.md` — **DanioDecima DNA Element Prediction Workflow**

### `results` (48)

- `results/agent-daniodecima-v1-tissue-CNS/cns_v1_0fc51b59_20260218_151547.md` — **AgenticCRE Design Session Log - CNS V1 Tissue Model**
- `results/agent-daniodecima-v1-tissue-CNS/cns_v1_5964ae1e_20260219_083911.md` — **AgenticCRE Design Session Log - CNS V1 Tissue Model**
- `results/agent-daniodecima-v1-tissue-CNS/cns_v1_8c379eda_20260218_152813.md` — **AgenticCRE Design Session Log - CNS V1 Tissue Model**
- `results/agent-daniodecima-v1-tissue-CNS/cns_v1_b84eccd1_20260219_085605.md` — **AgenticCRE Design Session Log - CNS V1 Tissue Model**
- `results/agent-daniodecima-v1-tissue-CNS/cns_v1_fb8930e6_20260218_160523.md` — **AgenticCRE Design Session Log - CNS V1 Tissue Model**
- `results/agent-daniodecima-v1-tissue-CNS/cns_v1_multi_0d264b75_20260219_112803.md` — **AgenticCRE Design Session Log - CNS V1 Multi-Init**
- `results/agent-daniodecima-v1-tissue-CNS/optimization_code_map.md` — **Sequence Optimization Code Map**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260218_151435_0fc51b59/methods_summary.md` — **Methods Summary**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260218_151435_0fc51b59/transcript.md` — **Reasoning Transcript**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260218_152636_8c379eda/methods_summary.md` — **Methods Summary**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260218_152636_8c379eda/transcript.md` — **Reasoning Transcript**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260218_160410_fb8930e6/methods_summary.md` — **Methods Summary**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260218_160410_fb8930e6/transcript.md` — **Reasoning Transcript**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260219_083737_5964ae1e/methods_summary.md` — **Methods Summary**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260219_083737_5964ae1e/transcript.md` — **Reasoning Transcript**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260219_084057_b84eccd1/methods_summary.md` — **Methods Summary**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260219_084057_b84eccd1/transcript.md` — **Reasoning Transcript**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260219_095215_0d264b75/methods_summary.md` — **Methods Summary**
- `results/agent-daniodecima-v1-tissue-CNS/session_20260219_095215_0d264b75/transcript.md` — **Reasoning Transcript**
- `results/agent-daniodecima-v1-tissue-CNS/session_diagnosis.md` — **Comprehensive Diagnosis: CNS Enhancer Design Session**
- `results/agent-test-V6/TEST_SUMMARY.md` — **AgenticCRE V6 Test Summary**
- `results/agent-test-V6/session_20260201_004948_d6a9d8d1/methods_summary.md` — **Methods Summary**
- `results/agent-test-V6/session_20260201_004948_d6a9d8d1/transcript.md` — **Reasoning Transcript**
- `results/agent-test-V6/session_20260202_003136_5252d21b/methods_summary.md` — **Methods Summary**
- `results/agent-test-V6/session_20260202_003136_5252d21b/transcript.md` — **Reasoning Transcript**
- `results/all_promoters_200bp_analysis/AGGREGATION_COMPARISON.md` — **Aggregation Method Comparison**
- `results/all_promoters_200bp_analysis/CELLTYPE_CONSOLIDATION_PLAN.md` — **Zebrafish Developmental Lineage-Based Celltype Consolidation**
- `results/all_promoters_200bp_analysis/CELLTYPE_SEMANTIC_ANALYSIS.md` — **Celltype Naming and Semantic Analysis**
- `results/all_promoters_200bp_analysis/CLUSTERING_COMPARISON.md` — **Clustering Analysis Comparison**
- `results/all_promoters_200bp_analysis/OLFACTORY_DOMINANCE_ANALYSIS.md` — **Olfactory Dominance Analysis**
- `results/all_promoters_200bp_analysis/cluster-celltypes/CLUSTERING_ANALYSIS.md` — **Genome-Wide Gene Expression Clustering Analysis**
- `results/all_promoters_200bp_analysis/consolidated/CONSOLIDATION_REPORT.md` — **Celltype Consolidation Report**
- `results/all_promoters_200bp_analysis/consolidated-max/CONSOLIDATION_REPORT.md` — **Celltype Consolidation Report**
- `results/all_promoters_200bp_analysis/consolidated-median/CONSOLIDATION_REPORT.md` — **Celltype Consolidation Report**
- `results/all_promoters_200bp_analysis/gene_heatmaps/GENE_EXPRESSION_ANALYSIS.md` — **Genome-Wide Promoter Activity Analysis**
- `results/all_promoters_200bp_analysis/similarity_analysis/DanioDecima_gene_similarity_analysis_report_2025-01-22.md` — **Gene Similarity Analysis Report: DanioDecima Predictions**
- `results/directed_evo_celltypes_16hpf_OLD_weighted_broken_similarity_20251206_221945/APPROACH_COMPARISON_SUMMARY.md` — **Comprehensive Analysis: Simple vs Similarity-Weighted Approach**
- `results/directed_evo_celltypes_16hpf_OLD_weighted_broken_similarity_20251206_221945/ISM_DETERMINISM_ANALYSIS.md` — **Critical Finding: ISM Determinism Explains Convergent Results**
- `results/eye_enhancer_24hpf/design_log.md` — **Eye-Specific Enhancer Design Log**
- `results/eye_enhancer_24hpf_1kb/design_log.md` — **1000bp Eye Enhancer Design Log**
- `results/eye_enhancer_24hpf_SDK_v1/TOOL_FAILURES_LOG.md` — **Tool Failures Log - Eye Enhancer SDK v1**
- `results/eye_enhancer_24hpf_SDK_v4/summary_diagnosis.md` — **SDK v4 Diagnosis: Workflow vs Agent Analysis**
- `results/eye_enhancer_24hpf_SDK_v5/SUMMARY.md` — **Eye-Specific Enhancer Design - SDK v5 (TRUE AGENT)**
- `results/eye_enhancer_24hpf_agentV2/comparison/COMPARISON_SUMMARY.md` — **V1 vs V2 Eye Enhancer Comparison Summary**
- `results/eye_enhancer_24hpf_agentV2/comparison_v1_v2.md` — **Eye-Specific Enhancer Design Report (24hpf)**
- `results/motif_scan/mhb_piglet/motif_report.md` — **Motif Scan Report — midbrain hindbrain boundary**
- `results/muscle-enhancer-test/session_20260211_134050_ee85a0e1/methods_summary.md` — **Methods Summary**
- `results/muscle-enhancer-test/session_20260211_134050_ee85a0e1/transcript.md` — **Reasoning Transcript**

### `scripts` (1)

- `_archive/scripts-2026-05/experiments/agent-test-V6/bugs.md` — **AgenticCRE V6 Test - Bug Tracking**

### `skills` (23)

- `skills/atac-peaks/SKILL.md` — **ATAC Peaks Analysis**
- `skills/atlas-search/SKILL.md` — **Atlas Search**
- `skills/compute-setup/SKILL.md` — **Compute Setup - HPC Configuration**
- `skills/cre-design/SKILL.md` — **CRE Design - Natural Language Interface**
- `skills/cre-design/references/zebrafish-celltypes.md` — **Zebrafish Cell Types Reference**
- `skills/cre-pipeline/SKILL.md` — **CRE Pipeline - Full Automated Workflow**
- `skills/de-analysis/SKILL.md` — **Differential Expression Analysis**
- `skills/decima-filter-tasks/SKILL.md` — **Decima Filter Tasks - Cell Type Filtering**
- `skills/decima-list-celltypes/SKILL.md` — **Decima List Cell Types - Discovery**
- `skills/decima-optimize/SKILL.md` — **Decima Optimize - Directed Evolution**
- `skills/decima-optimize/references/optimization-params.md` — **Optimization Parameters Reference**
- `skills/decima-predict/SKILL.md` — **Decima Predict - Activity Prediction**
- `skills/jaspar-scan/SKILL.md` — **JASPAR Motif Scanning**
- `skills/motif-validate/SKILL.md` — **Motif Validation**
- `skills/multi-init-optimize/SKILL.md` — **Multi-Initialization Optimization**
- `skills/polygraph-score/SKILL.md` — **Polygraph Naturalness Scoring**
- `skills/promoter-extract/SKILL.md` — **Promoter Sequence Extraction**
- `skills/promoter-pipeline/SKILL.md` — **Promoter Design Pipeline**
- `skills/random-sequence/SKILL.md` — **Random Sequence - Sequence Generation**
- `skills/sequence-analysis/SKILL.md` — **Sequence Analysis - Motif Scanning**
- `skills/sequence-validation/SKILL.md` — **Sequence Validation - Quality Control**
- `skills/similarity-optimize/SKILL.md` — **Similarity-Weighted Optimization**
- `skills/tfmodisco-discover/SKILL.md` — **TFmodisco Motif Discovery**

### `tests` (1)

- `tests/README.md` — **AgenticCRE Test Suite**

