# AutoDesign: Autonomous CRE Design via LLM-Guided Experiment Loops

**Date**: 2026-03-16
**Status**: Brainstorm / Design Proposal
**Inspiration**: [Karpathy's autoresearch](https://github.com/karpathy/autoresearch)

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [The Autoresearch Paradigm](#2-the-autoresearch-paradigm)
3. [Why AutoDesign Is Different (and Harder)](#3-why-autodesign-is-different-and-harder)
4. [Problem Formulation](#4-problem-formulation)
5. [Architecture Design](#5-architecture-design)
6. [The Experiment Loop](#6-the-experiment-loop)
7. [Strategy Space: What Can the Agent Change?](#7-strategy-space-what-can-the-agent-change)
8. [Evaluation Framework](#8-evaluation-framework)
9. [Multi-Level AutoDesign](#9-multi-level-autodesign)
10. [Literature-Grounded Design Decisions](#10-literature-grounded-design-decisions)
11. [Concrete Implementation Plan](#11-concrete-implementation-plan)
12. [Risk Analysis & Failure Modes](#12-risk-analysis--failure-modes)
13. [Expected Outcomes](#13-expected-outcomes)
14. [References](#14-references)

---

## 1. Executive Summary

**Core idea**: Instead of a human scientist manually choosing optimization strategies (ISM vs gradient, objective function, seed selection, hyperparameters), let an LLM agent autonomously propose, execute, and evaluate CRE design experiments in a tight loop — discovering better design strategies through systematic exploration.

**The analogy to autoresearch**:
- Autoresearch: LLM modifies `train.py` → trains for 5 min → checks `val_bpb` → keep/discard → repeat ~100x overnight
- AutoDesign: LLM modifies `design_strategy.py` → runs CRE optimization → checks specificity + quality metrics → keep/discard → repeat ~50x overnight

**What we gain**: Discovery of non-obvious design strategies that a human might never try — novel combinations of objectives, seed strategies, optimization schedules, and post-processing steps that emerge from systematic exploration.

---

## 2. The Autoresearch Paradigm

### 2.1 Architecture (Three Primitives)

Karpathy's autoresearch is elegantly minimal:

| Primitive | Implementation | Role |
|-----------|---------------|------|
| **Editable asset** | `train.py` (~630 lines) | The thing the agent modifies |
| **Scalar metric** | `val_bpb` (bits per byte) | Ground truth, lower = better |
| **Time-boxed cycle** | 5 min wall-clock training | Fixed budget per experiment |

### 2.2 The Loop

```
LOOP FOREVER:
  1. Agent examines experiment history (results.tsv + git log)
  2. Agent proposes a modification to train.py
  3. git commit the change
  4. Run training (5 min, fixed budget)
  5. Parse metric from output
  6. If metric improved → keep commit
  7. If metric worsened or crashed → git reset (revert)
  8. Record result in TSV log
  → Next experiment
```

### 2.3 Why It Works

1. **Tight feedback loop**: 5-minute cycles = 12 experiments/hour = ~100 overnight
2. **Immutable evaluation**: `prepare.py` (eval harness) never changes — can't game the metric
3. **Transparent audit trail**: Every experiment is a git commit (reviewable diffs)
4. **No human bottleneck**: Agent runs autonomously while you sleep
5. **Simplicity bias**: Instructions favor simpler solutions ("deletions valued as highly as improvements")
6. **Karpathy's results**: ~700 experiments over 2 days, ~20 additive improvements, 11% efficiency gain that transferred to larger models

---

## 3. Why AutoDesign Is Different (and Harder)

### 3.1 Key Differences from LLM Training Optimization

| Dimension | Autoresearch (LLM training) | AutoDesign (CRE optimization) |
|-----------|---------------------------|------------------------------|
| **Output** | A better `train.py` | Better *design strategies* that produce better *sequences* |
| **Metric** | Single scalar (val_bpb) | Multi-dimensional (specificity, naturalness, motifs, diversity) |
| **Search space** | Continuous HP space + architecture | Discrete sequence space (4^200) + strategy meta-space |
| **Time per cycle** | 5 min (GPU training) | 5-30 min (ISM ~100 rounds on GPU) |
| **Stochasticity** | Low (fixed seed, deterministic) | Medium (random seeds, ISM greedy choices) |
| **Ground truth** | Held-out validation set | No ground truth — model predictions are the oracle |
| **Transferability** | Improvements transfer to larger models | Strategies must transfer across cell types |

### 3.2 The Meta-Optimization Challenge

Autoresearch optimizes **one thing**: training code for one dataset.
AutoDesign must operate at **two levels**:

```
Level 1 (Inner loop): Given a strategy, optimize a CRE sequence
  → This is what ISM/gradient tools already do

Level 2 (Outer loop): Find better strategies for Level 1
  → This is what the LLM agent explores
```

This "strategy search" is the real innovation. The agent doesn't directly edit DNA sequences — it edits the *recipe* for designing DNA sequences.

### 3.3 The Oracle Problem

In autoresearch, `val_bpb` on held-out data is ground truth. In AutoDesign, our "ground truth" is a model prediction (Decima/CODA). This creates a risk: **the agent might discover sequences that exploit model weaknesses rather than genuine biological activity.**

Mitigations:
- Multi-metric evaluation (not just prediction score)
- Naturalness checks (polygraph, k-mer profiles)
- Motif validation (are the right TFs enriched?)
- Diversity constraints (avoid mode collapse to one adversarial pattern)

---

## 4. Problem Formulation

### 4.1 The Design Task

**Input**: Target cell type `c`, developmental timepoint `t`, organism `o`
**Output**: A DNA sequence `s` (200bp) that:
1. **Maximizes** predicted expression in cell type `c` at timepoint `t`
2. **Minimizes** predicted expression in all other cell types (specificity)
3. **Resembles** natural regulatory DNA (naturalness)
4. **Contains** biologically relevant TF binding sites for `c`
5. **Is synthesizable** (reasonable GC content, no extreme repeats)

### 4.2 What Gets Optimized at Each Level

**Level 1 (Inner — fixed per experiment)**: The DNA sequence itself
- Tools: ISM, FastSeqProp, Ledidi, hybrid approaches
- Already implemented in agenticCRE

**Level 2 (Outer — what the agent explores)**: The design strategy
- Which optimization algorithm?
- Which objective function?
- What seed sequence strategy?
- What hyperparameters?
- What post-processing / quality filtering?
- What multi-stage pipeline?

### 4.3 The "Strategy" as Editable Asset

Just as autoresearch has `train.py` as the editable file, AutoDesign has a **strategy configuration** — a structured description of how to design a CRE:

```python
# design_strategy.py — The agent modifies THIS
STRATEGY = {
    # Stage 1: Seed selection
    "seed_method": "endogenous",     # endogenous | random | library | hybrid
    "seed_gene": "myod1",            # if endogenous: which gene's promoter
    "seed_region": "upstream_500",   # region around TSS

    # Stage 2: Optimization
    "optimizer": "ism",              # ism | gradient | ledidi | hybrid
    "objective": "log_gap",          # simple | log_gap | min_gap | bent_* | custom
    "n_rounds": 100,                 # ISM rounds
    "early_stopping": 10,            # patience

    # Stage 3: Refinement (optional)
    "refine_method": "ledidi",       # None | ledidi | gradient_polish
    "refine_rounds": 50,

    # Stage 4: Quality control
    "min_naturalness": 0.3,          # polygraph threshold
    "require_markers": True,         # must contain cell-type marker TFs
    "max_gc_deviation": 0.15,        # from 0.5

    # Stage 5: Multi-start
    "n_starts": 3,                   # parallel starting points
    "selection": "pareto",           # best | pareto | diverse

    # Custom objective (if objective == "custom")
    "custom_objective_code": None,   # Python code string for novel objectives
}
```

---

## 5. Architecture Design

### 5.1 System Overview

```
┌─────────────────────────────────────────────────────────┐
│                    AutoDesign Outer Loop                  │
│                    (LLM Agent + program.md)               │
│                                                           │
│  ┌─────────┐   ┌──────────┐   ┌──────────┐   ┌───────┐ │
│  │ Propose  │──▶│ Execute  │──▶│ Evaluate │──▶│Decide │ │
│  │ Strategy │   │ Strategy │   │ Results  │   │Keep/  │ │
│  │          │   │(SLURM)   │   │          │   │Discard│ │
│  └─────────┘   └──────────┘   └──────────┘   └───────┘ │
│       ▲                                           │      │
│       └───────────────────────────────────────────┘      │
│                   (read experiment history)               │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│                    Inner Loop (per experiment)            │
│                    (Fixed execution engine)               │
│                                                           │
│  ┌──────────┐  ┌───────────┐  ┌──────────┐  ┌────────┐ │
│  │ Generate  │─▶│ Optimize  │─▶│ Analyze  │─▶│ Score  │ │
│  │ Seeds     │  │ Sequences │  │ Motifs   │  │ Multi- │ │
│  │           │  │ (ISM/Grad)│  │ Quality  │  │ Metric │ │
│  └──────────┘  └───────────┘  └──────────┘  └────────┘ │
└─────────────────────────────────────────────────────────┘
```

### 5.2 The Three Files (Autoresearch Analogy)

| Autoresearch | AutoDesign | Purpose |
|-------------|------------|---------|
| `train.py` | `design_strategy.py` | Editable by agent — defines the design recipe |
| `prepare.py` | `evaluate_strategy.py` | Immutable — runs the strategy and computes metrics |
| `program.md` | `program.md` | Human instructions to the agent |
| `results.tsv` | `results.tsv` | Experiment log (untracked) |

### 5.3 File Responsibilities

**`design_strategy.py`** (Agent edits this):
- Strategy configuration dict
- Optional custom objective function code
- Optional custom post-processing code
- Must be a valid Python module that exports `STRATEGY` dict

**`evaluate_strategy.py`** (Immutable harness):
- Loads `design_strategy.py`
- Executes the strategy using agenticCRE tools
- Computes multi-dimensional metrics
- Outputs structured results (JSON + TSV line)
- Fixed evaluation on a **benchmark panel** of cell types

**`program.md`** (Human instructions):
- Defines the experiment loop protocol
- Lists constraints and guardrails
- Specifies what the agent can/cannot change
- Describes the evaluation metrics and how to interpret them

---

## 6. The Experiment Loop

### 6.1 Detailed Loop Protocol

```
SETUP:
  1. Agent reads program.md, evaluate_strategy.py, design_strategy.py
  2. Verify benchmark panel (e.g., 5 cell types × 1 timepoint)
  3. Run baseline strategy (unmodified design_strategy.py)
  4. Record baseline scores in results.tsv

LOOP FOREVER:
  1. Read experiment history (results.tsv + git log)
  2. Analyze patterns:
     - Which strategies improved scores?
     - Which dimensions (specificity, naturalness, motifs) are weakest?
     - What hasn't been tried yet?
  3. Propose a strategy modification:
     - Modify design_strategy.py
     - Write a descriptive commit message explaining the hypothesis
  4. git commit the change
  5. Run: python evaluate_strategy.py > run.log 2>&1
     (submits SLURM job, waits for completion, ~10-30 min)
  6. Parse results from run.log:
     - composite_score (primary metric)
     - specificity_score, naturalness_score, motif_score (components)
     - per_celltype breakdown
  7. Decision:
     - If composite_score improved → keep commit
     - If composite_score worsened → git reset --hard HEAD~1
     - If crashed → log error, git reset, try different approach
  8. Record in results.tsv:
     commit | composite | specificity | naturalness | motifs | status | description
  → Next experiment
```

### 6.2 Time Budget

| Component | Time | Notes |
|-----------|------|-------|
| Strategy generation (LLM) | ~30 sec | Agent thinks + edits file |
| SLURM job submission | ~10 sec | Queue + allocation |
| Inner loop optimization | 5-20 min | Depends on method (ISM slower, gradient faster) |
| Analysis (motifs, naturalness) | 1-3 min | CPU-bound |
| Results parsing + decision | ~10 sec | Agent reads output |
| **Total per experiment** | **~10-25 min** | |
| **Experiments per 8 hours** | **~20-50** | |

### 6.3 Benchmark Panel

Instead of optimizing for one cell type (which could overfit the strategy), evaluate each strategy on a **panel**:

```python
BENCHMARK_PANEL = [
    # Easy targets (high-specificity natural enhancers exist)
    {"celltype": "myotome", "timepoint": "16hpf", "difficulty": "easy"},
    {"celltype": "neural_crest", "timepoint": "16hpf", "difficulty": "easy"},

    # Medium targets
    {"celltype": "MHB", "timepoint": "16hpf", "difficulty": "medium"},
    {"celltype": "hepatocyte", "timepoint": "48hpf", "difficulty": "medium"},

    # Hard targets (many similar cell types, low natural specificity)
    {"celltype": "adaxial_cell", "timepoint": "16hpf", "difficulty": "hard"},
]
```

This prevents strategies that work for one cell type but fail generally.

---

## 7. Strategy Space: What Can the Agent Change?

### 7.1 Seed Selection Strategies

| Strategy | Description | When useful |
|----------|-------------|-------------|
| **endogenous** | Promoter of a cell-type marker gene | Known gene → good initial motifs |
| **random** | Random 200bp sequence | Unbiased exploration, avoids local optima |
| **library** | Sample from ATAC-seq open chromatin regions | Biologically plausible starting points |
| **consensus** | Average motif pattern for cell type | Data-driven, may find novel enhancers |
| **hybrid** | Start endogenous, restart from random at round N | Combines benefits of both |
| **evolved** | Start from best sequence of previous experiment | Hill-climbing across experiments |

### 7.2 Optimization Algorithms

| Algorithm | Strengths | When to try |
|-----------|-----------|-------------|
| **ISM** (greedy) | Reliable, ~100% of oracle capacity | Default; slow but thorough |
| **FastSeqProp** (STE gradient) | ~70% of ISM, 10x faster | When speed matters, or as warm-start |
| **Ledidi** (Gumbel gradient) | Targeted edits, preserves context | Refining existing good sequences |
| **Hybrid ISM→gradient** | ISM for coarse search, gradient for polish | Best of both worlds |
| **Multi-start** | N parallel optimizations, take best | Escape local optima |
| **Adaptive** | Switch algorithm based on convergence | Novel — let agent discover the schedule |

### 7.3 Objective Functions

Already benchmarked 8 variants (see `MHB_objective_function_benchmark.md`):

| Objective | Best for | Notes |
|-----------|----------|-------|
| **log_gap** | Lightsheet imaging | Current recommended default |
| **simple** | Maximizing raw expression | May sacrifice specificity |
| **min_gap** | Ensuring no off-target exceeds threshold | Conservative |
| **bent_min_gap** | Penalizing close off-targets | More aggressive specificity |
| **custom** | Novel objectives the agent invents | The exciting part |

**Novel objectives the agent might discover**:
- Weighted log_gap with cell-type-specific weights
- Phased objectives (maximize target first, then penalize off-targets)
- Curriculum objectives (easy specificity → hard specificity)
- Motif-aware objectives (bonus for containing target TF motifs)
- Diversity-regularized objectives (penalize similarity to previous designs)

### 7.4 Hyperparameters

| Parameter | Typical range | Notes |
|-----------|-------------|-------|
| `n_rounds` (ISM) | 50-200 | More rounds = better but slower |
| `learning_rate` (gradient) | 0.01-1.0 | Method-dependent |
| `temperature` (Gumbel) | 0.1-2.0 | Controls exploration |
| `early_stopping_patience` | 5-20 | Stop when converged |
| `batch_size` (gradient) | 1-32 | Memory vs variance tradeoff |
| `anneal_rate` | 0.99-1.0 | Temperature decay |
| `n_starts` (multi-init) | 1-10 | Parallel starting points |

### 7.5 Post-Processing & Quality Control

| Step | Description | Agent can tune |
|------|-------------|---------------|
| **GC filter** | Reject sequences with extreme GC | Threshold (0.3-0.7) |
| **Motif validation** | Check for cell-type marker TFs | Required vs optional |
| **Naturalness filter** | Polygraph score threshold | Minimum score |
| **Diversity** | Ensure multiple distinct solutions | Minimum edit distance |
| **Re-ranking** | Multi-criteria ranking of candidates | Weight vector |

### 7.6 Multi-Stage Pipelines

The most powerful strategies chain multiple stages:

```python
# Example: a 3-stage pipeline the agent might discover
STRATEGY = {
    "stages": [
        {
            "name": "coarse_search",
            "optimizer": "gradient",
            "objective": "simple",
            "n_rounds": 50,
            "n_starts": 5,
        },
        {
            "name": "specificity_refinement",
            "optimizer": "ism",
            "objective": "log_gap",
            "n_rounds": 50,
            "seed_from": "coarse_search",  # best from stage 1
        },
        {
            "name": "motif_polish",
            "optimizer": "ledidi",
            "objective": "log_gap",
            "n_rounds": 30,
            "max_edits": 10,  # minimal targeted edits
            "seed_from": "specificity_refinement",
        },
    ],
    "selection": "pareto",
    "quality_filters": {...},
}
```

---

## 8. Evaluation Framework

### 8.1 Composite Score (Primary Metric)

Unlike autoresearch's single `val_bpb`, we need a composite score that captures multiple dimensions:

```python
def composite_score(results: dict) -> float:
    """
    Weighted combination of design quality metrics.
    Higher is better. Range: 0-10.
    """
    w = {
        "specificity": 0.40,   # Most important
        "expression": 0.20,    # Target must be expressed
        "naturalness": 0.15,   # Must look like real DNA
        "motif_quality": 0.15, # Must contain relevant TFs
        "diversity": 0.10,     # Multiple distinct solutions
    }

    scores = {
        "specificity": compute_specificity_score(results),   # 0-10
        "expression": compute_expression_score(results),     # 0-10
        "naturalness": compute_naturalness_score(results),   # 0-10
        "motif_quality": compute_motif_score(results),       # 0-10
        "diversity": compute_diversity_score(results),        # 0-10
    }

    return sum(w[k] * scores[k] for k in w)
```

### 8.2 Component Metrics

#### Specificity Score (40% weight)

```python
def compute_specificity_score(results: dict) -> float:
    """
    Based on log_gap objective and per-celltype analysis.

    Scoring rubric:
    - 10: log_gap > 3.0, no off-target > 20% of target
    - 8:  log_gap > 2.0, no off-target > 30% of target
    - 6:  log_gap > 1.5, ≤2 off-targets > 50% of target
    - 4:  log_gap > 1.0, ≤4 off-targets > 50% of target
    - 2:  log_gap > 0.5
    - 0:  log_gap ≤ 0.5 or off-target exceeds target
    """
```

#### Expression Score (20% weight)

```python
def compute_expression_score(results: dict) -> float:
    """
    Target cell type must be adequately expressed.

    Scoring rubric:
    - 10: target_mean > 90th percentile of training data
    - 8:  target_mean > 75th percentile
    - 6:  target_mean > 50th percentile
    - 4:  target_mean > 25th percentile
    - 2:  target_mean > 10th percentile
    - 0:  target_mean < 10th percentile (too weak to detect)
    """
```

#### Naturalness Score (15% weight)

```python
def compute_naturalness_score(results: dict) -> float:
    """
    Polygraph-based naturalness assessment.

    Components:
    - GC content similarity to reference (0-3 points)
    - K-mer frequency correlation with reference (0-3 points)
    - No extreme homopolymers (0-2 points)
    - No forbidden restriction sites (0-2 points)

    Bonus: +1 if indistinguishable from natural by SVM classifier
    """
```

#### Motif Quality Score (15% weight)

```python
def compute_motif_score(results: dict) -> float:
    """
    Are biologically relevant TFs present?

    Components:
    - Contains ≥1 known marker TF for target cell type (0-4 points)
    - Does NOT contain strong off-target TF motifs (0-3 points)
    - Motif density within natural range (0-3 points)

    Uses JASPAR scanning + marker validation from agenticCRE.
    """
```

#### Diversity Score (10% weight)

```python
def compute_diversity_score(results: dict) -> float:
    """
    Multiple distinct high-quality solutions (not mode collapse).

    For multi-start strategies:
    - Mean pairwise edit distance among top-3 candidates (0-5 points)
    - All top-3 candidates pass quality filters (0-5 points)

    For single-start: Score based on difference from previous experiments.
    """
```

### 8.3 Per-Cell-Type Breakdown

Critical lesson from objective function benchmark: **always analyze per cell type, not just aggregates**.

```
results.tsv format:
commit | composite | spec | expr | nat | motif | div | MHB_gap | adax_gap | myo_gap | neural_gap | hepat_gap | status | description
```

### 8.4 Keep/Discard Decision

```python
def should_keep(current: dict, previous_best: dict) -> bool:
    """
    Decision rule: keep if composite improves OR if it improves
    on the weakest dimension without degrading others significantly.
    """
    # Primary: composite score improvement
    if current["composite"] > previous_best["composite"]:
        return True

    # Secondary: Pareto improvement on any dimension
    # (improves one metric without worsening any by >5%)
    for metric in ["specificity", "expression", "naturalness", "motif_quality", "diversity"]:
        if current[metric] > previous_best[metric]:
            others_ok = all(
                current[m] >= previous_best[m] * 0.95
                for m in ["specificity", "expression", "naturalness", "motif_quality", "diversity"]
                if m != metric
            )
            if others_ok:
                return True

    return False
```

---

## 9. Multi-Level AutoDesign

### 9.1 Level 0: Infrastructure Tuning (Easiest, Start Here)

**What the agent optimizes**: Hyperparameters of existing tools.
**What stays fixed**: Algorithm choice, objective function, pipeline structure.

```
Agent edits: n_rounds, learning_rate, early_stopping, temperature, n_starts
Metric: composite_score on benchmark panel
Cycle time: ~10 min (single optimization run)
Expected yield: 10-20% score improvement via HP tuning
```

This is closest to autoresearch — straightforward parameter search.

### 9.2 Level 1: Algorithm Selection (Medium)

**What the agent optimizes**: Which optimizer, which objective, seed strategy.
**What stays fixed**: The implementation of each algorithm.

```
Agent edits: optimizer choice, objective function, seed method, pipeline stages
Metric: composite_score on benchmark panel
Cycle time: ~15 min (may try multiple configurations)
Expected yield: Discover best algorithm per cell-type difficulty class
```

### 9.3 Level 2: Novel Strategies (Hardest, Most Exciting)

**What the agent optimizes**: Custom objective functions, novel pipeline stages, new post-processing steps.
**What stays fixed**: The oracle model (Decima/CODA), the evaluation harness.

```
Agent edits: Custom Python code for objectives, novel combination strategies
Metric: composite_score on benchmark panel
Cycle time: ~20-30 min (agent writes + tests custom code)
Expected yield: Novel strategies humans wouldn't think of
```

Examples of Level 2 discoveries the agent might make:
- **Curriculum optimization**: Start with easy specificity target, progressively tighten
- **Motif-seeded ISM**: Place known TF motifs first, then ISM to optimize context
- **Anti-off-target rounds**: Dedicate ISM rounds to specifically destroying off-target motifs
- **Cross-cell-type transfer**: Use sequence optimized for cell type A as seed for cell type B
- **Ensemble objectives**: Average multiple objectives for robustness
- **Rejection sampling**: Generate many random candidates, score, evolve the best ones

### 9.4 Level 3: Meta-Learning (Future / Ambitious)

**What the agent optimizes**: The evaluation metric weights themselves.
**What stays fixed**: Nothing — the agent can propose changes to the scoring rubric.

This level requires human-in-the-loop validation (wetlab MPRA or zebrafish imaging).

---

## 10. Literature-Grounded Design Decisions

### 10.1 Iterative DBTL Cycles Work for CRE Design

**Evidence**: Yin et al. (Cell Systems, 2025) demonstrated that iterative design-build-test-learn cycles dramatically improve enhancer specificity:
- Round 0 (natural sequences): ~10x differential expression
- Round 1 (first design cycle): ~10x differential expression
- Round 2 (model retrained on R1 data): **~46x differential expression**

**Lesson for AutoDesign**: Even without wet-lab retraining, iterating on design *strategies* (not just sequences) should yield compounding improvements. Our "model retraining" is the agent learning which strategies work from experiment history.

### 10.2 Constrained Optimization > Unconstrained

**Evidence**: Ctrl-DNA (Chen et al., NeurIPS 2025) showed that explicitly formulating specificity as a constraint (maximize target subject to off-target bounds) outperforms unconstrained multi-objective optimization.

**Lesson for AutoDesign**: Our log_gap objective already captures this. The agent should explore Lagrangian-style objectives where off-target penalties are adaptively tuned.

### 10.3 AdaBeam Outperforms ISM on Most Tasks

**Evidence**: NucleoBench (Google Research, 2025) benchmarked 9 algorithms across 16 biological tasks. AdaBeam (adaptive beam search) won 11/16, including Malinois (our CODA model).

**Lesson for AutoDesign**: The agent should be able to try AdaBeam-style beam search as an alternative to ISM. This could be a Level 2 discovery if we implement beam search as an available algorithm.

### 10.4 Sequence Naturalness Predicts Experimental Success

**Evidence**: Polygraph (Lal et al., Genome Biology, 2025) showed sequences with unnatural k-mer profiles and extreme GC content are more likely to fail experimentally. regLM (Lal et al., 2024) demonstrated that language model priors naturally enforce realism.

**Lesson for AutoDesign**: Naturalness is not optional — it should be a hard filter, not just a soft score component. Agent should discover this (or we hardcode it as a floor constraint).

### 10.5 Seed Selection Matters More Than Expected

**Evidence**: Our own seed exploration (Feb 2026) found that random seeds overtake endogenous seeds by round 50-100, but seed rankings are cell-type dependent.

**Lesson for AutoDesign**: Seed strategy should be part of the exploration space. The agent might discover cell-type-specific seed strategies (e.g., "use endogenous for easy targets, random for hard targets").

### 10.6 Mode Collapse Is a Real Risk

**Evidence**: MODIFY (Yang et al., Nature Communications, 2024) showed that optimizing fitness alone leads to mode collapse — all designs converge to the same sequence. Co-optimizing fitness and diversity is essential.

**Lesson for AutoDesign**: The diversity component in our composite score prevents this. The agent should also try explicit diversity regularization in objectives.

### 10.7 LLM Agents Can Propose Valid Biological Experiments

**Evidence**: BioDiscoveryAgent (Roohani et al., NeurIPS 2024) showed that LLMs improve 21% over Bayesian baselines for genetic perturbation experiment design, without requiring trained surrogate models.

**Lesson for AutoDesign**: The LLM agent can meaningfully reason about which design strategies to try next — it's not just random search with extra steps.

### 10.8 Autonomous Research Loops Scale

**Evidence**: The AI Scientist v2 (Sakana AI, 2025) used agentic tree search to produce ML research papers, including the first AI-generated paper accepted at a peer-reviewed workshop.

**Lesson for AutoDesign**: The feedback-driven exploration loop is a validated paradigm. Our domain (CRE design) is actually more tractable than open-ended ML research because we have clearly defined metrics.

---

## 11. Concrete Implementation Plan

### Phase 1: Minimal Viable AutoDesign (1-2 weeks)

**Goal**: Replicate the autoresearch loop for CRE design HP tuning (Level 0).

#### Files to create:

**`auto_design/program.md`** — Agent instructions:
```markdown
# AutoDesign: Autonomous CRE Design Strategy Optimization

## Your Mission
You are an autonomous CRE design researcher. Your job is to find the best
strategy for designing cell-type-specific regulatory DNA sequences.

## The Setup
- `design_strategy.py`: You modify this. It defines the design recipe.
- `evaluate_strategy.py`: DO NOT MODIFY. It runs the strategy and scores it.
- `results.tsv`: Your experiment log. DO NOT commit to git.

## The Loop
1. Read results.tsv to see what's been tried
2. Modify design_strategy.py with your hypothesis
3. git commit -m "descriptive hypothesis"
4. Run: sbatch evaluate_strategy.sh (wait for SLURM completion)
5. Parse results from output
6. If composite_score improved: keep commit
7. If worsened/crashed: git reset --hard HEAD~1
8. Record in results.tsv
9. NEVER STOP. Keep experimenting.

## Constraints
- DO NOT modify evaluate_strategy.py
- Each experiment runs on the benchmark panel (5 cell types)
- Budget: ~15 min per experiment (SLURM with 1 GPU)
- If a run crashes, log it and try something different
- Prefer simpler strategies over complex ones at equal performance
```

**`auto_design/design_strategy.py`** — Editable by agent:
```python
"""
AutoDesign Strategy Configuration.
The LLM agent modifies this file to explore different CRE design strategies.
"""

STRATEGY = {
    # Seed selection
    "seed_method": "random",
    "element_length": 200,

    # Optimization
    "optimizer": "ism",
    "objective": "log_gap",
    "n_rounds": 100,
    "early_stopping_patience": 10,

    # Quality filters
    "min_naturalness": 0.3,
    "gc_range": (0.35, 0.65),
    "require_marker_motifs": True,

    # Multi-start
    "n_starts": 1,
    "selection_method": "best_composite",
}
```

**`auto_design/evaluate_strategy.py`** — Immutable harness:
```python
"""
Evaluation harness for AutoDesign experiments.
DO NOT MODIFY. This ensures fair comparison across strategies.
"""
import json, sys, time
from design_strategy import STRATEGY
from agenticcre.sdk.tools.decima_tools import decima_predict, decima_optimize
from agenticcre.sdk.tools.jaspar_tools import jaspar_scan
from agenticcre.sdk.tools.motif_validate_tools import validate_motifs
from agenticcre.sdk.tools.polygraph_tools import polygraph_score

BENCHMARK_PANEL = [
    {"celltype": "myotome", "timepoint": "16hpf"},
    {"celltype": "neural_crest", "timepoint": "16hpf"},
    {"celltype": "MHB", "timepoint": "16hpf"},
    {"celltype": "hepatocyte", "timepoint": "48hpf"},
    {"celltype": "adaxial_cell", "timepoint": "16hpf"},
]

def run_strategy(strategy, celltype_config):
    """Execute one strategy on one cell type. Returns metrics dict."""
    # ... (implementation using agenticCRE tools)

def evaluate_all(strategy):
    """Run strategy on full benchmark panel. Returns composite score."""
    results = {}
    for config in BENCHMARK_PANEL:
        results[config["celltype"]] = run_strategy(strategy, config)

    composite = compute_composite_score(results)
    return {"composite": composite, "per_celltype": results}

if __name__ == "__main__":
    start = time.time()
    results = evaluate_all(STRATEGY)
    elapsed = time.time() - start

    # Output in parseable format (like autoresearch)
    print(f"---")
    print(f"composite_score: {results['composite']:.4f}")
    for ct, r in results["per_celltype"].items():
        print(f"{ct}_specificity: {r['specificity']:.4f}")
        print(f"{ct}_naturalness: {r['naturalness']:.4f}")
    print(f"elapsed_seconds: {elapsed:.1f}")
```

**`auto_design/evaluate_strategy.sh`** — SLURM wrapper:
```bash
#!/bin/bash
#SBATCH --job-name=autodesign
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=00:30:00
#SBATCH --output=run.log

module load anaconda data.science
conda activate gReLu

cd /path/to/auto_design
python evaluate_strategy.py
```

### Phase 2: Strategy Exploration (Level 1, weeks 3-4)

Expand the strategy space:
1. Add algorithm switching (ISM, gradient, Ledidi, hybrid)
2. Add seed strategy options (endogenous, random, library, hybrid)
3. Add multi-stage pipeline support
4. Add objective function selection
5. Allow the agent to combine stages (e.g., gradient warm-start → ISM refinement)

### Phase 3: Novel Strategy Discovery (Level 2, weeks 5-8)

Enable the agent to write custom code:
1. Custom objective function code (agent writes Python in `design_strategy.py`)
2. Custom post-processing steps
3. Custom seed generation logic
4. Novel pipeline structures

### Phase 4: Cross-Cell-Type Generalization (ongoing)

Test discovered strategies across:
1. Different cell types (easy → hard)
2. Different timepoints (16hpf, 24hpf, 48hpf)
3. Different organisms (zebrafish → human via CODA)
4. Different sequence lengths

---

## 12. Risk Analysis & Failure Modes

### 12.1 Oracle Exploitation (High Risk)

**Problem**: Agent discovers sequences that maximize Decima prediction scores by exploiting model artifacts rather than genuine regulatory logic.

**Symptoms**:
- Very high specificity scores but unnatural k-mer profiles
- Extreme GC content (>70% or <30%)
- Missing expected TF motifs
- Repetitive sequence patterns

**Mitigations**:
- Naturalness score as hard floor (reject if <0.3)
- Motif validation as required check
- GC content bounds
- Diversity requirement (can't keep converging to same pattern)
- Periodic human review of top-scoring strategies

### 12.2 Mode Collapse (Medium Risk)

**Problem**: All experiments converge to the same strategy, exploring only a narrow region of strategy space.

**Symptoms**:
- Low diversity scores
- All recent experiments are minor HP tweaks
- No qualitative strategy changes

**Mitigations**:
- Explicit diversity reward in composite score
- Agent instruction to "try qualitatively different approaches every 5th experiment"
- Temperature/randomness in agent's strategy proposals
- Periodically reset to baseline and explore different branch

### 12.3 SLURM Resource Waste (Medium Risk)

**Problem**: Agent submits many SLURM jobs that crash or timeout, wasting GPU hours.

**Symptoms**:
- High crash rate (>30%)
- Many OOM failures
- Queue congestion

**Mitigations**:
- Pre-validate strategy configuration before submission
- Track crash patterns in results.tsv
- Agent should learn from crashes (same mistake ≤2 times)
- SLURM time limit (30 min hard cap)
- Budget limit: max 100 experiments per session

### 12.4 Metric Gaming (Low Risk)

**Problem**: Agent finds ways to inflate composite score without genuine improvement.

**Symptoms**:
- High composite but human inspection shows poor sequences
- Improvement concentrated in easy-to-game metrics

**Mitigations**:
- Composite score uses multiple independent metrics
- Per-cell-type breakdown prevents hiding bad results
- Human reviews top strategies periodically

### 12.5 Combinatorial Explosion (Low Risk)

**Problem**: Strategy space is too large for the agent to explore meaningfully in 50 experiments.

**Mitigations**:
- Start with Level 0 (HP tuning only) — small, manageable space
- Agent can read literature (in program.md) for prior knowledge about promising directions
- Structure exploration as ablation studies (change one thing at a time)

---

## 13. Expected Outcomes

### 13.1 Quantitative Goals

| Metric | Baseline | Target (Phase 1) | Target (Phase 3) |
|--------|----------|------------------|------------------|
| Composite score (avg across panel) | ~5.0 | ~6.5 | ~7.5 |
| Specificity (log_gap) | ~2.0 | ~2.5 | ~3.0 |
| Naturalness | ~0.5 | ~0.6 | ~0.7 |
| Experiments to converge | - | ~20 | ~40 |
| Strategy diversity explored | - | ~10 qualitative variants | ~25+ |

### 13.2 Qualitative Goals

1. **Discover cell-type-specific strategies**: Different cell types may need different optimization approaches — agent should find this automatically
2. **Novel objective functions**: Custom objectives that outperform log_gap on specific cell types
3. **Optimal pipeline structures**: Multi-stage pipelines that combine coarse and fine optimization
4. **Transferable insights**: Strategies that work across organisms (zebrafish → human)
5. **Publication-ready audit trail**: Complete experiment history for methods section

### 13.3 Comparison to Existing Approaches

| Approach | Specificity | Speed | Novelty | Automation |
|----------|------------|-------|---------|------------|
| Manual ISM tuning | Good | Slow (human time) | Low | None |
| Fixed pipeline (current) | Good | Fast | None | High |
| AutoDesign (Level 0) | Better | Fast | Low | Full |
| AutoDesign (Level 2) | Best? | Medium | High | Full |
| Wet-lab DBTL (Yin et al.) | Excellent | Very slow (weeks) | Medium | Partial |

---

## 14. References

### Core Inspiration

1. **Karpathy, A.** (2026). autoresearch: autonomous LLM hyperparameter optimization overnight. [github.com/karpathy/autoresearch](https://github.com/karpathy/autoresearch)

### AI Scientist Systems

2. **Lu, C., et al.** (2025). The AI Scientist: Towards Fully Automated Open-Ended Scientific Discovery. *ICLR 2025*.
3. **Yamada, Y., et al.** (2025). AI Scientist v2: Workshop-Level Automated Scientific Discovery via Agentic Tree Search. *arXiv:2504.08066*.
4. **DOLPHIN** (2025). Closed-Loop Auto-Research Framework. *ACL 2025*. arXiv:2501.03916.

### Biology-Specific AI Agents

5. **Roohani, Y., et al.** (2024). BioDiscoveryAgent: An AI Agent for Designing Genetic Perturbation Experiments. *NeurIPS 2024*.
6. **Huang, Z., et al.** (2025). Biomni: A General-Purpose Biomedical AI Agent. *Stanford/SNAP Lab*.
7. **Ghafarollahi, A. & Buehler, M.J.** (2024). ProtAgents: Protein discovery via large language model multi-agent collaborations. *Digital Discovery*.

### Iterative CRE Design

8. **Yin, C., et al.** (2025). Iterative deep learning design of human enhancers identifies cell-type-specific regulatory programs. *Cell Systems*.
9. **Clark-ElSayed, C., et al.** (2025). Rethinking the DBTL cycle: front-loading learning with cell-free systems. *Nature Communications*.
10. **Gosai, S.J., et al.** (2024). Machine-guided design of cell-type-targeting cis-regulatory elements. *Nature* 634, 1211-1220.

### Design Algorithms

11. **NucleoBench** (2025). Smarter Nucleic Acid Design with NucleoBench and AdaBeam. *Google Research*.
12. **Yang, Z., et al.** (2025). TACO: Regulatory DNA Sequence Design with RL. *ICLR 2025*.
13. **Chen, Y., et al.** (2025). Ctrl-DNA: Constrained RL for Cell-Type-Specific Regulatory DNA Design. *NeurIPS 2025 Spotlight*.
14. **DNA-Diffusion** (2025). *Nature Genetics*.

### Generative Models

15. **Lal, A., et al.** (2024). regLM: Designing Realistic Regulatory DNA with Autoregressive Language Models. *Genome Research*.
16. **Nguyen, E., et al.** (2026). Evo 2: 40B-Parameter DNA Foundation Model. *Nature*.

### Quality Metrics

17. **Lal, A., et al.** (2025). Polygraph: A Software Framework for the Systematic Assessment of Synthetic Regulatory DNA Elements. *Genome Biology*.
18. **Yang, K.K., et al.** (2024). MODIFY: Machine learning algorithm to co-optimize fitness and diversity. *Nature Communications*.

### Cell-Type-Specific Design

19. **Taskiran, I.I., et al.** (2024). Cell-type-directed design of synthetic enhancers. *Nature*.
20. **Gonzalez-Blas, C.B., et al.** (2025). Design principles of cell-state-specific enhancers in hematopoiesis. *Cell*.

### Self-Driving Labs

21. **SAMPLE** (2024). Self-driving Autonomous Machines for Protein Landscape Exploration. *Nature Chemical Engineering*.
22. **Autonomous Enzyme Engineering** (2025). *Nature Communications*.

---

## Appendix A: Comparison with Related Systems

### A.1 AutoDesign vs. Autoresearch

```
                    autoresearch              AutoDesign
                    ────────────              ──────────
Editable:           train.py                  design_strategy.py
Metric:             val_bpb                   composite_score
Cycle:              5 min                     15-30 min
Oracle:             held-out data             Decima/CODA model
Output:             better train.py           better design strategies → better sequences
Verification:       loss on val set           multi-metric + naturalness + motifs
Experiments/night:  ~100                      ~20-50
Code changes:       model architecture, HPs   strategy config, custom objectives
Risk:               overfitting               oracle exploitation
```

### A.2 AutoDesign vs. Yin et al. Iterative DBTL

```
                    Yin et al.                AutoDesign
                    ──────────                ──────────
Oracle:             CNN + wet-lab MPRA        Decima/CODA (no wet lab)
Rounds:             2-3 (weeks each)          20-50 (minutes each)
Model retraining:   Yes (on MPRA data)        No (fixed oracle)
Designs per round:  ~1000 sequences           ~5 sequences per cell type
Cost:               $$$$ (MPRA, synthesis)     $ (GPU compute only)
Ground truth:       Experimental measurement   Model prediction
Specificity:        46x differential expr      TBD (model-predicted)
```

### A.3 AutoDesign vs. Ctrl-DNA

```
                    Ctrl-DNA                  AutoDesign
                    ────────                  ──────────
Method:             Constrained RL            LLM-guided strategy search
Pre-training:       Autoregressive DNA LM     None (uses existing tools)
Specificity:        Lagrangian constraint      log_gap objective (agent can change)
Diversity:          Implicit (LM sampling)     Explicit (diversity score)
Meta-learning:      No                         Yes (learns strategy preferences)
Cell types:         Fixed model per type       Same model, strategy varies
```

---

## Appendix B: Open Questions

1. **Should we implement AdaBeam?** NucleoBench shows it beats ISM on most tasks. Adding it to the tool suite would give the agent a powerful new option.

2. **How to handle stochasticity?** ISM with different random seeds gives different results. Should each experiment be run 3x and averaged? (Triples cycle time but reduces noise.)

3. **What's the minimum viable benchmark panel?** 5 cell types seems good, but could start with 3 for faster iteration.

4. **Should the agent have access to the literature?** We could embed key findings (from this document) in `program.md`, or let the agent search papers via WebSearch.

5. **How to transition from in-silico to wet-lab?** Once AutoDesign finds promising strategies, the top sequences should go through MPRA validation. The MPRA results could then retrain the oracle (like Yin et al.).

6. **Can we use Evo 2 as a naturalness oracle?** Evo 2's likelihood scores could replace or augment polygraph for naturalness assessment.

7. **Should we explore RL-based approaches (TACO/Ctrl-DNA)?** These require pre-trained DNA language models we don't currently have, but could be powerful additions.

8. **Multi-timepoint strategies?** Our Decima model predicts across timepoints. The agent could discover temporal optimization strategies (e.g., "optimize for 16hpf specificity, then refine for temporal persistence").

---

## Appendix C: Quick Start Guide (for implementing Phase 1)

```bash
# 1. Create the worktree (already done)
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design

# 2. Create the auto_design directory
mkdir -p auto_design

# 3. Create the three core files
#    program.md, design_strategy.py, evaluate_strategy.py

# 4. Run baseline
sbatch auto_design/evaluate_strategy.sh

# 5. Start the agent loop (in a Claude Code session)
#    The agent reads program.md and begins autonomous exploration

# 6. Check progress (next morning)
cat auto_design/results.tsv
git log --oneline  # see kept experiments
```
