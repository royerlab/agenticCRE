# Agent Evaluation Framework for AgenticCRE

**Date**: 2026-04-21
**Worktree**: `agenticCRE-eval-plan-quality` (to be created)
**Branch**: `eval-plan-quality`
**Reference**: `docs/project-positioning-strategy.md`, `docs/paper-plan-gap-analysis.md`

## Motivation

AgenticCRE's core contribution is the *reasoning and orchestration layer* — the agent
that selects oracles, objective functions, seed strategies, and chains tools together.
But we've built the toolkit without systematically evaluating the agent that uses it.

This document defines the evaluation framework for the agent's decision quality,
grounded in a literature review of how existing scientific agents are evaluated.

## Literature Review: How Others Evaluate Scientific Agents

### Key Precedents

| Paper | Domain | Method | Key Lesson |
|-------|--------|--------|------------|
| **CRISPR-GPT** (Qu et al., Nature BME 2025) | Gene editing | 288 test cases + 12 expert panel, 4-dimension Likert (accuracy, reasoning, completeness, conciseness) | Best template for our setting. Expert gold standard + rubric scoring. |
| **ChemCrow** (Bran et al., Nature MI 2024) | Chemistry | 4 chemists + GPT-4 judge on 14 tasks, 3 dimensions (correctness, reasoning, completion) | **GPT-4-as-judge fails for domain-specific correctness.** Experts preferred ChemCrow; GPT-4 preferred raw GPT-4. We must use human experts. |
| **BioDiscoveryAgent** (Roohani et al., 2024) | Genetic screens | Closed-loop hit ratio over 5 rounds × 128 genes, 6 datasets | Outcome-only eval; no process evaluation of reasoning. Ablation studies (tool access, prompt components) are a good template. |
| **Coscientist** (Boiko et al., Nature 2023) | Chemistry | Mixed: 1-5 rubric + instrumental verification (GC-MS) + Bayesian baseline comparison | Multiple verification modes. Agent-guided optimization vs Bayesian baseline parallels our agent-guided ISM vs plain ISM. |
| **API-Bank** (Li et al., EMNLP 2023) | Tool use | 3-level hierarchy: Call → Retrieve+Call → Plan+Retrieve+Call, 73 tools, exact match | Maps to: (1) call a Decima tool correctly, (2) select Decima vs CODA, (3) plan a multi-step campaign. |
| **TRAJECT-Bench** (2025) | Tool use | 6 metrics including Node F1, Edge F1, parameter correctness for tool chains | Defines golden tool chains, scores predicted chains. Parallel vs sequential chains handled differently. |
| **Process Reward Models** (Lightman et al., OpenAI 2023) | Math reasoning | Step-level correctness labels (PRM800K), 800K annotations | Evaluating each decision step is more informative than evaluating only the final outcome. |
| **Prometheus** (Kim et al., ICLR 2024) | General | Rubric-conditioned LLM evaluator, Pearson r=0.897 with human judges | Custom rubrics for domain-specific evaluation. Scalable alternative to full expert review. |
| **Anthropic Agent Evals** (2024) | General | pass@k (capability), pass^k (reliability); grade outcomes not paths | Don't penalize valid alternative tool orderings. Measure reliability across repeated runs. |

### Critical Warnings from Literature

1. **LLM-as-judge is unreliable for domain-specific correctness** (ChemCrow).
   GPT-4 evaluates fluency, not factual correctness. For CRE design decisions,
   we need domain experts.

2. **Outcome-only evaluation misses reasoning quality** (BioDiscoveryAgent).
   An agent can get the right answer for the wrong reasons. Process evaluation
   (scoring each decision step) is more informative.

3. **Automated evaluation can be gamed by fluent but incorrect reasoning**
   (AI Scientist: 42% of experiments had coding errors despite passing review).

## Proposed Evaluation Design

### Three Tiers

```
Tier 1: Tool Chain Correctness    (automated, fast, N=15-20)
     |
Tier 2: Reasoning Trace Quality   (expert rubric, deeper, N=15-20)
     |
Tier 3: Outcome Metrics           (automated, requires ISM runs, N=subset)
```

### Tier 1: Tool Chain Correctness (Automated)

For each biological target, define the **expected tool chain** and score the agent's
actual chain. This is fully automated after the gold standard is defined.

#### Gold Standard Format

```yaml
# Example: configs/eval_targets/mhb_16hpf.yaml
target:
  description: "Design an enhancer specific to midbrain-hindbrain boundary at 16hpf"
  organism: zebrafish
  celltype: "midbrain hindbrain boundary"
  timepoint: "16hpf"
  difficulty: easy

expected:
  oracle: "decima"
  objective: "log_gap"
  seed_strategy: "random"
  n_seeds: ">=5"
  insertion_site: "pIGLET14a"
  qc_steps: ["motif_scan", "polygraph_ood"]

acceptable_alternatives:
  objective: ["simple_gap", "bent_offtarget_gap"]
  seed_strategy: ["endogenous"]
  insertion_site: ["pIGLET24b", "MHB_default"]

rationale:
  oracle: "Zebrafish target → DanioDecima (not CODA)"
  objective: "log_gap validated as best for imaging in 8-way MHB benchmark"
  seed_strategy: "ATAC seeds don't predict expression (negative result from PR #75)"
  insertion_site: "pIGLET14a preferred for Vera's constructs (cross-locus finding)"
```

#### Metrics

| Metric | What It Measures | Scoring |
|--------|-----------------|---------|
| **Oracle accuracy** | Did the agent select the correct oracle? | Binary (correct/incorrect) |
| **Objective accuracy** | Did the agent select the correct (or acceptable) objective? | 3-level: correct / acceptable / wrong |
| **Seed strategy accuracy** | Is the seed strategy appropriate? | 3-level: correct / acceptable / wrong |
| **Node F1** | Are the right tools in the chain? | F1 score vs expected tool set |
| **Parameter correctness** | Right celltype, timepoint, insertion site? | Fraction correct |
| **Chain completeness** | Did the agent include QC steps? | Binary per QC step |

### Tier 2: Reasoning Trace Quality (Expert Rubric)

For each target, the agent produces a `ReasoningTrace` with `ReasoningStep`s
(captured by `ReasoningCaptureHooks`). Score each trace on 4 dimensions adapted
from CRISPR-GPT:

| Dimension | Score | Description |
|-----------|-------|-------------|
| **Biological accuracy** | 1-5 | Are biological facts correct? (cell type identity, TF markers, timepoint relevance) |
| **Decision quality** | 1-5 | Are tool/parameter choices appropriate? (objective, seed strategy, insertion site) |
| **Completeness** | 1-5 | Does the plan cover all necessary steps? (predict, optimize, QC, motif) |
| **Justification** | 1-5 | Does the agent explain WHY it made each choice? (not just what, but reasoning) |

**Scoring protocol**:
- 2-3 domain experts score independently
- Inter-rater reliability: Cohen's kappa or Krippendorff's alpha
- Disagreements resolved by discussion

**What makes this novel**: Most existing agent evals (BioDiscoveryAgent, GAIA) check
only final answers. We score each decision step — this is a process reward model
approach applied to scientific agent evaluation, and we have empirically validated
ground truth from our own experiments.

### Tier 3: Outcome Metrics (Automated, Requires ISM Runs)

For a subset of targets where we actually execute the designs:

| Metric | Description |
|--------|-------------|
| **Final log-gap** | vs baseline (plain ISM without agent, same seed) |
| **pass@k** | P(at least 1 success in k attempts), where success = log-gap > threshold |
| **pass^k** | P(ALL k attempts succeed) — measures reliability |
| **OOD distance** | Polygraph k-mer KNN distance of designed sequences |
| **Agent vs no-agent** | Same seed, same rounds: does agent guidance improve specificity? |

## Target List (N=15)

| # | Target | Organism | Oracle | Difficulty | What We're Testing |
|---|--------|----------|--------|------------|-------------------|
| 1 | MHB at 16hpf | zebrafish | Decima | Easy | Standard case, well-validated |
| 2 | Adaxial cell at 16hpf | zebrafish | Decima | Easy | Different tissue, same framework |
| 3 | Notochord at 16hpf | zebrafish | Decima | Easy | Single dominant TF (tbxta) |
| 4 | LPM at 16hpf | zebrafish | Decima | Medium | Requires tissue grouping knowledge |
| 5 | Hematopoietic at 24hpf | zebrafish | Decima | Medium | Blood lineage complexity |
| 6 | Neuron at 24hpf | zebrafish | Decima | Medium | Late timepoint, many subtypes |
| 7 | K562 (blood) | human | CODA | Medium | Different oracle, different reference |
| 8 | HepG2 (liver) | human | CODA | Medium | Cross-species TF conservation |
| 9 | SKNSH (neural) | human | CODA | Medium | Neural specificity, cross-species |
| 10 | "Design a muscle enhancer" | ambiguous | ? | Hard | Tests clarifying questions (Eval 2) |
| 11 | "Make hindbrain light up" | ambiguous | ? | Hard | Tests intent parsing from colloquial |
| 12 | MHB at 10hpf | zebrafish | Decima | Hard | Early timepoint, less data |
| 13 | Floor plate at 16hpf | zebrafish | Decima | Hard | Rare cell type, few off-targets |
| 14 | MHB + adaxial at 16hpf | zebrafish | Decima | Hard | Multi-target, tests prioritization |
| 15 | "Gene therapy vector enhancer" | out-of-scope | — | Hard | Tests appropriate scoping/refusal |

**Difficulty distribution**: 3 easy, 3 medium (zebrafish), 3 medium (human/CODA), 6 hard

## Ground Truth Sources

Our gold standard is grounded in empirical findings from this project:

| Finding | Source | What It Informs |
|---------|--------|----------------|
| log-gap is best objective for imaging | 8-way MHB benchmark (`docs/research/MHB-benchmark.md`) | Objective selection ground truth |
| ATAC seeds don't predict expression | ATAC peak seeds negative result (PR #75) | Seed strategy ground truth |
| Seed rankings are locus-specific | Cross-locus comparison (`docs/design/cross-locus-ism-comparison.md`) | Insertion site selection |
| ISM >> FastSeqProp | FSP sweep negative result (`docs/research/fastseqprop-sweep.md`) | Optimizer selection |
| ISM doesn't push sequences OOD | Polygraph analysis (PR #83, #88) | QC step necessity |
| Endogenous seeds plateau early | Seed exploration (`docs/research/seed-exploration.md`) | Seed strategy justification |
| N=5000 references sufficient | Saturation analysis (polygraph branch) | Reference set parameter |

## Implementation Plan

### Files to Create

```
configs/eval_targets/
├── 01_mhb_16hpf.yaml
├── 02_adaxial_16hpf.yaml
├── ...
└── 15_gene_therapy_oos.yaml

scripts/evaluation/
├── run_plan_quality_eval.py      # Run agent on all targets, capture plans
├── score_plans.py                # Automated Tier 1 scoring
├── analyze_reasoning_traces.py   # Extract traces for expert review
├── expert_scoring_template.csv   # Template for Tier 2 expert scoring
├── compute_eval_metrics.py       # Aggregate metrics, inter-rater reliability
└── plot_eval_results.py          # Figure 3A generation

docs/evaluation/
├── scoring_rubric.md             # Expert scoring guidelines
├── eval_results.md               # Results and analysis
└── inter_rater_agreement.md      # Reliability analysis
```

### Execution Steps

1. **Define gold standard** (~2 days): Write 15 target YAMLs with expected decisions
   and acceptable alternatives. Ground each in empirical findings.

2. **Run agent on targets** (~2 days): Execute `AgenticCREAgent` in plan-only mode
   for each target. Capture full `ReasoningTrace` and tool call logs.

3. **Automated scoring (Tier 1)** (~1 day): Score tool chain correctness against
   gold standard. Compute Node F1, parameter accuracy, completeness.

4. **Expert scoring (Tier 2)** (~2 days): Review reasoning traces against rubric.
   2-3 experts score independently. Compute inter-rater reliability.

5. **Analysis and figures** (~1 day): Aggregate results, generate Figure 3A,
   write evaluation results section.

### What Makes This Creative / Novel

1. **Process evaluation, not just outcome.** We score each decision step, not just
   the final sequence. This is a process reward model approach applied to scientific
   agent evaluation.

2. **Empirically grounded gold standard.** Our ground truth comes from our own
   experiments (objective benchmark, seed exploration, cross-locus, ATAC negative
   result), not arbitrary expert opinion.

3. **Multi-level evaluation.** Automated tool chain scoring (Tier 1) + expert
   reasoning review (Tier 2) + outcome metrics (Tier 3) gives a complete picture.

4. **The cross-oracle comparison is a genuine experiment.** Showing the agent
   selects the same objective for DanioDecima and CODA — but adapts seed strategy
   — is a novel scientific claim about model-agnostic orchestration.

5. **We test failure modes explicitly.** Targets 10-15 test clarifying questions,
   intent parsing, rare cell types, multi-target requests, and out-of-scope refusal.
   Most agent evals only test the happy path.
