# Agent Evaluation Methods: Comparative Review of Scientific Agents

**Date**: 2026-05-08
**Scope**: 4 published scientific agents reviewed in detail (CellVoyager, paper-qa, SpatialAgent, Virtual Lab) plus prior literature review (CRISPR-GPT, ChemCrow, BioDiscoveryAgent, etc.)

---

## Executive Summary (1-page TL;DR)

**The big picture**: There is no single accepted way to evaluate scientific LLM agents. Each paper invented its own framework, ranging from automated benchmarks (LitQA multiple-choice) to wet-lab validation (Virtual Lab nanobodies) to LLM-as-judge (CellVoyager) to human ranking (Virtual Lab agendas). The right framework depends on what your agent does — and what ground truth you have access to.

### Metrics Used by Each Agent

| Agent | Domain | Primary Metric | Sample Size | Statistical Test |
|-------|--------|---------------|-------------|------------------|
| **CellVoyager** | scRNA-seq analysis | LLM-as-judge binary match (proposed analyses vs published analyses) | 50 papers × 483 analyses, 3 runs | Mean ± SD |
| **paper-qa** | Literature QA | Multiple-choice ternary (correct/unsure/incorrect) | 40 eval + 49 test questions | Mean reward across trajectories |
| **SpatialAgent** | Spatial transcriptomics | Tool retrieval Precision/Recall/F1 + 8-point rubric (LLM verification subagent) | 8 tasks × 8 models | Point estimates, no CI |
| **Virtual Lab** | Nanobody design | Multi-metric: Fisher exact (decisions), Wilcoxon (rankings), wet-lab ELISA | 92 nanobodies, 28 agendas | Fisher exact, Wilcoxon, Pearson |
| **CRISPR-GPT** | Gene editing | 4-dim Likert + 288-case automated bench + 12 expert panel | 288 cases | Mean Likert |
| **ChemCrow** | Chemistry | Expert panel + EvaluatorGPT | 14 tasks × 4 chemists | Pairwise preference |
| **BioDiscoveryAgent** | Genetic screens | Hit ratio (recall) | 6 datasets, 5 rounds | Mean improvement vs baseline |

### What's Most Applicable to AgenticCRE

✅ **Highly applicable** (recommend adopting):
1. **Tool retrieval Precision/Recall/F1** (SpatialAgent) — directly measures "does the agent select the right tools?" — already aligned with our 5 designed-for items
2. **4-dimension Likert rubric** (CRISPR-GPT) — already adopted in v2 of our scoring rubric
3. **8-point verification rubric** (SpatialAgent) — adds dimensions like "evidence support" and "completeness" we should consider
4. **Multi-pass refinement evaluation** (CellVoyager) — could test whether retry/replanning improves agent decisions
5. **N=10 reproducibility runs** (matches our planned Eval 3) — confirmed by Anthropic's pass@k/pass^k framework
6. **Ablation studies** (Virtual Lab, BioDiscoveryAgent) — generic-vs-specialized agents tested via Fisher exact test → useful for ablating our knowledge harness

⚠️ **Partially applicable** (use with caveats):
7. **LLM-as-judge** (CellVoyager, SpatialAgent verification) — works for tool selection but **ChemCrow showed it FAILS for domain-specific scientific accuracy**. We use it only for objective metrics (correct tool name) not subjective ones (biological reasoning quality)
8. **Trajectory-level reward** (paper-qa) — interesting but our agent doesn't have a single "correct answer" to grade against

❌ **Not applicable** (skip):
9. **Wet-lab ELISA validation** (Virtual Lab) — no wet-lab data yet for AgenticCRE designs (planned with Vera but not in time for first paper)
10. **Multi-agent dynamics** (Virtual Lab generic-vs-scientist team) — we have specialists but don't have a "generic team" baseline; designing this would be expensive
11. **Hit ratio / recall** (BioDiscoveryAgent) — we don't have a closed-loop discovery task with known hits
12. **Multiple-choice QA accuracy** (paper-qa) — our agent doesn't answer questions; it makes design decisions
13. **Pearson correlation with experimental outcomes** (Virtual Lab) — same wet-lab limitation
14. **Blinded ranking by human evaluators** (Virtual Lab) — feasible but requires multiple raters and randomization infrastructure; defer to Nature Methods if needed

### Recommended AgenticCRE Evaluation Framework (Synthesized)

Combining the most applicable methods:

| Tier | Source | Method | Effort |
|------|--------|--------|--------|
| **Tier 1: Tool selection accuracy** | SpatialAgent | Precision/Recall/F1 against expected tool set per target | Low (automated) |
| **Tier 2: Decision quality (5+11 rubric)** | CRISPR-GPT + SpatialAgent | Likert 1-5 (designed-for) + binary (not-designed-for), expert review | Medium (2-3 experts × 15 targets) |
| **Tier 3: Reproducibility** | Anthropic / Virtual Lab | N=10 runs, Fisher exact for tool selection consistency | Low (automated) |
| **Tier 4: Ablation** | Virtual Lab | With/without knowledge harness — Fisher exact on decision differences | Medium |
| **Tier 5: Wet-lab validation** | Virtual Lab | Defer until Vera's reporter data | Future |

The asymmetric "5 designed-for + 11 not-designed-for" rubric (Loic's idea) is novel — none of the reviewed papers explicitly separate these. This is a defensible framing for the paper's central claim.

---

## Detailed Reviews

### 1. CellVoyager (Stanford, Zou Group)

**Repo**: https://github.com/zou-group/CellVoyager
**Paper**: TBD (CellBench benchmark introduced)
**Domain**: Single-cell RNA-seq analysis proposal generation

#### What was evaluated
The agent's ability to **propose novel analyses** for a given paper that **match the analyses actually performed** in the published work. This is a "did the agent think of what real scientists thought of?" test.

#### Methodology
- **Benchmark**: CellBench — 50 papers, 483 ground-truth analyses (5–18 per paper, mean 9.7)
- **Scoring**: GPT-4o as binary judge — "does the proposed analysis match at least one ground-truth analysis?"
- **Runs**: 3 independent runs per model (GPT-4o, o3-mini)
- **Metrics**: Micro-average (per-paper accuracy) and Macro-average (overall match rate)

#### Statistical approach
- Mean ± SD across 3 runs
- Ablations: with/without critic, with/without function documentation, with/without VLM
- Comparison: full agent (iterative refinement) vs. base LLM (single-shot)

#### Strengths
- Clean ground truth (published analyses) — no need for expert annotators
- Iterative refinement loop (Generate → Critique → Incorporate × 8 iterations)
- Tests novelty constraint (proposals must differ from prior attempts)
- Reproducibility via 3 runs

#### Weaknesses
- LLM-as-judge for matching — same critique as ChemCrow (could miss subtle correctness issues)
- "Match" is binary — no gradation of how well the proposal matches
- Doesn't evaluate whether the proposed analysis would actually run correctly (just that it's coherent)

#### What we can borrow
- **Iterative refinement evaluation**: We could test whether AgenticCRE improves its plan when given "critique" feedback — a process reward model approach
- **Multi-run reproducibility**: 3 runs minimum; our N=10 plan is more rigorous
- **Ablation methodology**: Test with/without our knowledge harness (CLAUDE.md priors)

---

### 2. paper-qa (FutureHouse)

**Repo**: https://github.com/Future-House/paper-qa
**Paper**: Skarlinski et al. (2024) "Language agents achieve superhuman synthesis of scientific knowledge" arXiv:2409.13740
**Domain**: Scientific literature QA

#### What was evaluated
Whether the agent can answer **factual scientific questions** by retrieving evidence from a paper corpus and citing sources correctly.

#### Methodology
- **Benchmark**: LitQA v2 — multiple-choice questions
  - Train: 159 questions
  - Eval: 40 questions
  - Test: 49 questions
- **Scoring**: Ternary classification per question
  - **CORRECT**: +1.0
  - **UNSURE**: +0.1 (hedged but not wrong)
  - **INCORRECT**: -1.0
- **Trajectory metrics**: total papers searched, relevant papers, evidence count, reward

#### Statistical approach
- Mean reward across trajectories (no significance testing reported)
- Train/eval/test split for reproducibility
- Behavioral metrics (search efficiency, evidence quality) tracked alongside accuracy

#### Strengths
- Clean numerical metrics (binary → ternary → scalar reward)
- Behavioral metrics reveal HOW the agent answered (papers used, evidence cited) — like our reasoning trace
- Reproducible via published splits
- Extends to consensus sampling (multiple trajectories voting)

#### Weaknesses
- Multiple-choice format limits expressiveness (real science is open-ended)
- Doesn't evaluate "is this answer well-reasoned?" — just whether the option chosen is correct
- No human expert review

#### What we can borrow
- **Trajectory-level metrics**: We can count "tool calls made", "specific tools used", "verification steps included" as parallels to paper-qa's "papers searched" / "evidence count"
- **Reward shaping**: Ternary (correct/acceptable/wrong) instead of binary, matching our acceptable_alternatives in YAMLs
- ❌ Multiple-choice format itself doesn't apply to our open-ended decision task

---

### 3. SpatialAgent (Genentech)

**Repo**: https://github.com/genentech/SpatialAgent
**Paper**: Wang et al. (2025) "SpatialAgent: An autonomous AI agent for spatial biology" bioRxiv 10.1101/2025.04.01.646459
**Domain**: Spatial transcriptomics analysis

#### What was evaluated
Two complementary evaluations:
1. **Tool retrieval accuracy**: does the agent select the right subset of 72 available tools for each task?
2. **Output quality**: does the final analysis report support its conclusions?

#### Methodology

**Tool retrieval (quantitative)**:
- 8 representative tasks × 8 LLM models
- Ground truth: pre-specified expected tool list per task
- **Metrics: Precision, Recall, F1**
- Best model: Gemini-3-pro (F1 = 0.581, 100% recall)

**Output verification (qualitative)**:
- 5-pass verification subagent with 8-point rubric:
  1. Query alignment (X/10)
  2. Evidence support (X/10) — with claim-level Supported/Partial/Unsupported tags
  3. Completeness (X/10)
  4. Scientific rigor (qualitative)
  5. Specific issues (enumerated)
  6. Recommended improvements (tiered priority)
  7. Suggested additional analyses
  8. Overall verdict (X/10) — ACCEPT / REVISE / MAJOR REVISION

#### Statistical approach
- Tool retrieval: point estimates only (no CIs, no significance tests)
- Verification: LLM-as-judge with explicit rubric

#### Strengths
- **Tool retrieval F1 directly applicable to our domain** — we have 41 tools, similar selection problem
- 8-point verification rubric is the most detailed in the literature
- Cross-model comparison (Claude vs GPT vs Gemini) shows the methodology generalizes
- Vision LLM verification of figures (we don't generate figures, but the principle applies)

#### Weaknesses
- No statistical significance testing
- Small sample size (N=8 tasks)
- No comparison to baseline (e.g., "naive LLM without tools")
- Verification subagent itself uses an LLM — circular evaluation

#### What we can borrow (HIGH PRIORITY)
- **Tool Retrieval P/R/F1** — directly maps to our designed-for items A4 (cell type resolution) and A5 (tool discovery)
- **8-point verification rubric** — specifically:
  - "Evidence support" claim-level tagging (Supported/Partial/Unsupported)
  - "Recommended improvements" tiered by priority
- **Cross-model comparison** — we should test our agent with Claude Opus, Sonnet, and possibly GPT-4 to show framework portability

---

### 4. Virtual Lab (Stanford, Zou Group)

**Repo**: https://github.com/swansonk14/virtual-lab
**Paper**: Swanson et al. (2025) "The Virtual Lab of AI agents designs new SARS-CoV-2 nanobodies" Nature 10.1038/s41586-025-09442-9
**Domain**: AI scientist team designing nanobodies

#### What was evaluated
Multi-faceted: agent decision quality, multi-agent dynamics, computational scoring quality, and **wet-lab validation**.

#### Methodology

**Tier 1: Strategic decisions (Fisher exact test)**
- 50 discussions: generic team vs. scientist team
- Decisions: nanobody vs. antibody; modification vs. de novo
- Result: scientist teams chose nanobody/modification more often (p < 0.05)

**Tier 2: Multi-agent synergy (Wilcoxon)**
- Code enhancements introduced by critic feedback
- Single agent vs. multi-agent — Wilcoxon one-sided: multi-agent > single

**Tier 3: Blinded human ranking**
- 28 research agendas × 3 discussion types (generic_single, generic_team, scientist_team)
- Multiple human raters rank 1-3
- Wilcoxon signed-rank test for pairwise comparisons

**Tier 4: Computational quality (Pearson correlation)**
- Weighted score: 0.2 × ESM_LLR + 0.5 × AF_ipLDDT − 0.3 × Rosetta_dG
- Correlated with ELISA binding intensity

**Tier 5: Wet-lab validation**
- 92 designed nanobodies + 4 wildtype controls
- ELISA binding to Wuhan/JN.1/KP.3/BA.2 + BSA negative
- Some Nb21 and Ty1 mutants showed novel cross-variant binding

#### Statistical approach
- Fisher exact, Wilcoxon (multiple flavors), Pearson — properly chosen for each metric type
- N=92 designs gives reasonable statistical power
- Blinded evaluation with randomization

#### Strengths
- **Most rigorous evaluation in the literature** — uses appropriate statistical tests for each comparison
- Wet-lab grounds claims in physical reality
- Ablations test multiple aspects (generic vs scientist, single vs multi, base vs finetuned)
- Blinded human ranking eliminates evaluator bias

#### Weaknesses
- Wet-lab validation is expensive and slow — most labs can't replicate this
- Computational scoring formula has arbitrary weights (0.2/0.5/0.3) — would need ablation
- Some designs had unpaired cysteines — design pipeline didn't catch obvious issues

#### What we can borrow
- **Fisher exact test for ablations** — knowledge harness on/off, decision frequencies
- **Wilcoxon for paired comparisons** — same target, different agent versions
- **Blinded human ranking** — defer for Nature Methods, possibly run for the Brief Communication if multiple reviewers available
- ❌ **Wet-lab validation** — can't do until Vera's reporter data arrives (months away)

---

## Comparative Analysis

### What Each Agent Got Right (Innovations)

| Innovation | Source | Reusability for AgenticCRE |
|-----------|--------|---------------------------|
| Iterative refinement evaluation | CellVoyager | High — test agent with retry loop |
| Tool retrieval F1 | SpatialAgent | High — direct match to our task |
| 8-point verification rubric | SpatialAgent | Medium — adopt subset (evidence support, recommendations) |
| Trajectory-level metrics | paper-qa | High — already in our reasoning trace |
| Fisher exact for ablations | Virtual Lab | High — our knowledge harness ablation |
| Blinded human ranking | Virtual Lab | Medium — feasible but logistically expensive |
| Wet-lab validation | Virtual Lab | Low — wait for Vera's data |

### What Each Agent Got Wrong (Weaknesses to Avoid)

1. **CellVoyager**: Pure binary matching loses information — our acceptable_alternatives field handles this better
2. **paper-qa**: Multiple-choice format constrains real-world applicability — we should keep open-ended evaluation
3. **SpatialAgent**: No statistical significance testing — we should compute CIs and use Wilcoxon/Fisher
4. **Virtual Lab**: Computational score weights chosen ad-hoc — we should derive weights from data (e.g., correlation with downstream success)

### What's NOT Done in the Literature (Our Opportunity)

These aspects are missing or weak in the reviewed papers — places we can innovate:

1. **Tool-call-level scoring** (process reward model) — none of the 4 agents do this. We do.
2. **Asymmetric "designed-for vs not-designed-for" rubric** (Loic's framing) — novel.
3. **Empirically-grounded gold standard** — our ground truth comes from our own benchmarks (8-way objective comparison, ATAC seed negative result), not arbitrary expert opinion. Stronger than CRISPR-GPT's "expert consensus".
4. **Pre-registered acceptable alternatives** — we explicitly list both correct and acceptable choices in the YAML. Most evals don't do this.

---

## Recommended AgenticCRE Evaluation Framework v3 (Synthesized)

Combining best practices from the 4 agents + our own innovations:

### Tier 1: Tool-Level Accuracy (Automated, from SpatialAgent)
- Per-target Precision/Recall/F1 of tools called
- Compare against expected tool set in YAML gold standard
- Output: heatmap of tool selection per target × tool

### Tier 2: Decision Quality (Expert + Automated)
- **5 designed-for items** (Likert 1-5, expert): oracle, objective, seed, cell type resolution, tool discovery
- **11 not-designed-for items** (binary, expert): safety, literature, cross-species, error recovery, uncertainty, multi-step, parameter justification, temporal, asks-before-assuming, completeness, conciseness
- Inter-rater reliability: Cohen's kappa (target ≥ 0.6) per item

### Tier 3: Reproducibility (Automated, from Anthropic/Virtual Lab)
- N=10 repeats per target (3 representative targets)
- Tool selection agreement (Fisher exact test of mode tool set)
- Pass@k and Pass^k
- Plan text similarity (embedding cosine)

### Tier 4: Ablation (Automated + Expert, from Virtual Lab)
- With vs. without knowledge harness (CLAUDE.md priors disabled)
- Same 15 targets, same scoring
- Fisher exact test on decision differences

### Tier 5: Outcome (Pending wet-lab data)
- pass@k for log-gap > threshold
- Comparison vs plain ISM baseline (no agent guidance)
- Pearson correlation with downstream wet-lab if available

### Reporting

| Figure | What to Show | Source Inspiration |
|--------|-------------|-------------------|
| Fig 3A | Heatmap: 15 targets × 5 designed-for items (Likert score) | CRISPR-GPT |
| Fig 3B | Bar chart: pass rate per not-designed-for item across 15 targets | SpatialAgent verification |
| Fig 3C | Reproducibility: pass@k curves for 3 representative targets | Anthropic |
| Fig 3D | Ablation: with vs without knowledge harness, Fisher exact | Virtual Lab |
| Supp | Tool retrieval P/R/F1 table per target | SpatialAgent |

---

## Final Recommendations

### Adopt immediately

1. **Tool retrieval Precision/Recall/F1** — add to `score_plans.py` as an extra metric. Easy add (10 lines of code), strong external precedent (SpatialAgent).
2. **Fisher exact test for ablation** — reuse Virtual Lab's exact pattern. Compare with-harness vs without-harness on 15 targets.
3. **Cross-model comparison** — run with both Claude Opus 4.6 and Sonnet 4.6. Demonstrates framework portability (SpatialAgent did this with Gemini/Claude/GPT).

### Adopt for next iteration

4. **8-point verification subagent** — for Tier 2 expert review, we could automate part of it with an LLM verifier (with the ChemCrow caveat — only for objective items).
5. **Iterative refinement test** — measure how plan changes when given critique feedback (CellVoyager's approach).

### Defer

6. **Wet-lab validation** — wait for Vera's reporter data. This will be Nature Methods, not Brief Communication.
7. **Blinded human ranking with multiple raters** — only if reviewers request it; our 5+11 rubric scoring is already strong.

### Skip

8. **Multiple-choice QA format** — doesn't fit our open-ended decision task.
9. **Hit ratio / closed-loop discovery** — we're not doing iterative experiment selection.
