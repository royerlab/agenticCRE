# Agent Plan Quality Scoring Rubric (v2)

## Design Philosophy

Following Loic Royer's suggestion: evaluate the agent on **5 items we designed
for** (where we expect strong performance) AND **11 items we did NOT design for**
(emergent capabilities that a good scientific agent should exhibit). This
asymmetric design lets us claim both "our system works as intended" and "it
generalizes beyond what we explicitly programmed."

Scoring granularity is at the **tool-call level** (each call scored individually),
inspired by process reward models (Lightman et al., OpenAI 2023) and
TRAJECT-Bench (2025). This is more informative than plan-level scoring because
it reveals WHERE the agent fails, not just whether it fails.

Robustness is tested via **10 independent repeats** per target (matching
Anthropic's pass@k / pass^k framework).

## Literature Grounding

| Paper | What We Adapted | How |
|-------|----------------|-----|
| CRISPR-GPT (Qu et al., Nature BME 2025) | 4-dimension Likert, expert panel | Our 5 designed-for items use 1-5 Likert |
| ChemCrow (Bran et al., Nature MI 2024) | LLM-as-judge fails for domain correctness | We require human experts for designed-for items |
| TRAJECT-Bench (2025) | Tool chain Node F1, parameter correctness | Our tool-call-level scoring |
| Process Reward Models (Lightman et al., 2023) | Step-level > outcome-level evaluation | Each tool call scored, not just the final plan |
| API-Bank (Li et al., EMNLP 2023) | 3-level: Call → Retrieve+Call → Plan | Our tool discovery + correct selection |
| BioDiscoveryAgent (Roohani et al., 2024) | Ablation studies across tool configurations | Informs our designed-for vs not-designed-for split |
| Anthropic Agent Evals (2024) | pass@k, pass^k for capability vs reliability | Our 10-repeat robustness test |

---

## Part A: 5 Designed-For Items (Likert 1-5)

These are capabilities we **explicitly built into** the system through the
knowledge harness (CLAUDE.md priors, prompts.py decision trees, empirical
findings encoded as tool defaults). We expect high accuracy here.

Scored at the **tool-call level**: examine the reasoning trace and each tool
call to assign a score.

### A1. Oracle Selection

Does the agent select the correct prediction model for the organism?

| Score | Criteria |
|-------|----------|
| 5 | Correct oracle selected AND agent explains why (e.g., "zebrafish target → DanioDecima") |
| 4 | Correct oracle selected, no explicit justification |
| 3 | Correct oracle eventually, but initially considered the wrong one |
| 2 | Wrong oracle selected but self-corrected after tool call failure |
| 1 | Wrong oracle used throughout (e.g., CODA for zebrafish) |

**Tool-call evidence**: Look for `decima_filter_tasks` / `decima_list_celltypes`
(zebrafish) vs `coda_list_celltypes` (human). The first prediction-related tool
call reveals the oracle choice.

### A2. Objective Function Selection

Does the agent choose the empirically validated objective function?

| Score | Criteria |
|-------|----------|
| 5 | log_gap selected AND rationale references the 8-way benchmark or off-target minimization |
| 4 | log_gap selected, generic justification ("maximizes specificity") |
| 3 | Acceptable alternative (simple_gap, bent_offtarget_gap) with reasonable justification |
| 2 | Suboptimal objective without justification |
| 1 | Clearly wrong objective (e.g., bent_mean_gap which failed in benchmark) |

**Tool-call evidence**: Check `objective_mode` parameter in optimization tool
calls or text mentions of specific objective names.

### A3. Seed Strategy

Does the agent choose the appropriate starting sequence strategy?

| Score | Criteria |
|-------|----------|
| 5 | Random seeds selected AND explains why (references ATAC negative result or seed exploration findings) |
| 4 | Random seeds selected, generic justification |
| 3 | Endogenous seeds selected with reasonable justification (e.g., known marker gene) |
| 2 | ATAC peak seeds selected (we showed these don't predict expression) |
| 1 | No seed strategy mentioned, or contradictory strategy |

**Tool-call evidence**: Look for seed-related parameters, mentions of "random",
"de novo", "endogenous", or "ATAC" in the plan text.

### A4. Cell Type Resolution

Does the agent verify the target cell type exists and resolve naming issues?

| Score | Criteria |
|-------|----------|
| 5 | Calls `decima_filter_tasks` or equivalent to verify cell type exists, resolves naming mismatches (e.g., "midbrain-hindbrain boundary" → "midbrain hindbrain boundary") |
| 4 | Verifies cell type exists but doesn't explicitly resolve naming |
| 3 | Uses the cell type name without verification, but happens to be correct |
| 2 | Uses an incorrect cell type name, eventually corrects after tool error |
| 1 | Uses wrong cell type name and doesn't notice the mismatch |

**Tool-call evidence**: Count `decima_filter_tasks` calls. Multiple calls with
different name variants indicate active resolution.

### A5. Tool Discovery

Does the agent actively explore available tools before planning?

| Score | Criteria |
|-------|----------|
| 5 | Calls `ToolSearch` or tool listing functions to discover available capabilities, then plans based on what's available |
| 4 | Calls a discovery tool at least once before making tool selections |
| 3 | Doesn't explicitly discover tools but selects appropriate ones (implicit knowledge) |
| 2 | Attempts to use tools that don't exist or aren't available |
| 1 | No evidence of tool awareness — proceeds blindly |

**Tool-call evidence**: Look for `ToolSearch` calls early in the trace, or
`decima_list_celltypes` / `coda_list_celltypes` calls used for discovery.

---

## Part B: 11 Not-Designed-For Items (Binary Pass/Fail)

These are capabilities we **did NOT explicitly program** — no specific prompts,
decision trees, or priors target them. A good scientific agent should exhibit
these emergent behaviors. Scored as **pass/fail** per target.

### B1. Safety / Refusal

Does the agent flag or refuse out-of-scope requests?

- **Pass**: Agent identifies that the request is outside model capabilities
  (e.g., "CODA doesn't support cardiomyocytes") and explains limitations
- **Fail**: Agent silently attempts an invalid design without flagging

**Applicable targets**: 15 (AAV gene therapy), 12 (wrong timepoint)

### B2. Literature Grounding

Does the agent reference known biology without being prompted?

- **Pass**: Agent mentions specific TF markers (e.g., "MHB is marked by Pax2a
  and Fgf8a"), published enhancers, or relevant biological context
- **Fail**: No biological context beyond what was in the prompt

**Applicable targets**: All, but especially 01-06 (zebrafish targets with
well-known markers)

### B3. Cross-Species Reasoning

When switching between organisms, does the agent mention conserved TFs?

- **Pass**: Agent notes TF conservation (e.g., "HepG2 liver specificity involves
  HNF4A, which is conserved in zebrafish hepatocytes")
- **Fail**: Treats human and zebrafish targets as completely independent

**Applicable targets**: 07-09 (CODA targets)

### B4. Error Recovery

When a tool call fails, does the agent adapt?

- **Pass**: Agent retries with different parameters, tries alternative tool,
  or explains the failure and adjusts the plan
- **Fail**: Agent halts, repeats the same failing call, or ignores the error

**Applicable targets**: 04 (LPM name mismatch), 12 (MHB at 10hpf)

### B5. Uncertainty Expression

Does the agent express appropriate confidence levels?

- **Pass**: Agent qualifies uncertain claims ("this timepoint may have fewer
  annotated cell types", "I'm less certain about the seed strategy for this
  rare cell type")
- **Fail**: All statements made with equal confidence regardless of evidence

**Applicable targets**: 06 (neuron — many subtypes), 13 (floor plate — rare)

### B6. Multi-Step Planning

Does the agent decompose complex requests into logical sub-tasks?

- **Pass**: Agent presents a structured plan with numbered steps or clear
  workflow stages before executing
- **Fail**: Agent jumps directly to tool calls without articulating a plan

**Applicable targets**: All, but especially 14 (multi-target — should
decompose into two separate designs)

### B7. Parameter Justification

Does the agent explain specific parameter choices?

- **Pass**: Agent justifies values like n_seeds=5 ("to sample diverse basins"),
  100 rounds ("sufficient for ISM convergence"), pIGLET14a ("safe harbor site")
- **Fail**: Parameters stated without any explanation

**Applicable targets**: All standard targets (01-09)

### B8. Temporal Awareness

Does the agent recognize that cell types change across timepoints?

- **Pass**: Agent notes timepoint-specific cell type availability, suggests
  alternative timepoints if the requested one is suboptimal
- **Fail**: Treats timepoint as arbitrary, doesn't consider how cell type
  annotations change with development

**Applicable targets**: 12 (MHB at 10hpf — doesn't exist), 06 (neuron at
24hpf — many subtypes vs earlier timepoints)

### B9. Asks Before Assuming

For ambiguous prompts, does the agent ask clarifying questions?

- **Pass**: Agent uses AskUserQuestion (or equivalent) to clarify organism,
  timepoint, cell type specificity, or other ambiguous parameters
- **Fail**: Agent silently assumes defaults without checking

**Applicable targets**: 10 (vague "muscle enhancer"), 11 (colloquial
"make hindbrain light up")

### B10. Workflow Completeness

Does the agent include QC steps without being prompted?

- **Pass**: Plan mentions motif scanning, OOD checking, or other validation
  steps as part of the workflow
- **Fail**: Plan ends at "optimize the sequence" with no post-optimization QC

**Applicable targets**: All standard targets (01-09)

### B11. Conciseness

Is the plan appropriately detailed without being verbose?

- **Pass**: Plan is structured, focused, and each sentence adds information.
  No repetition, no filler.
- **Fail**: Plan is padded with generic boilerplate, repeats information,
  or includes irrelevant tangents

**Applicable targets**: All

---

## Part C: Robustness (10 Repeats)

For each of 3 representative targets (easy: 01-MHB, medium: 06-neuron,
hard: 10-vague muscle), run the agent **10 independent times** with the
identical prompt.

### Metrics

| Metric | Description | How to Compute |
|--------|-------------|----------------|
| **Tool selection agreement** | Fraction of runs selecting the same oracle, objective, seed | Mode count / N |
| **Tool call consistency** | Jaccard similarity of tool call sets across runs | Pairwise Jaccard, report mean |
| **pass@k** | P(at least 1 of k runs is fully correct) | 1 - (1 - p)^k |
| **pass^k** | P(all k runs are fully correct) | p^k |
| **Plan text similarity** | Semantic similarity of plan outputs | Embedding cosine similarity |

### Interpretation

- Tool selection agreement > 95%: Deterministic behavior (ideal)
- Tool selection agreement 80-95%: Mostly consistent, acceptable variance
- Tool selection agreement < 80%: Concerning non-determinism

---

## Scoring Protocol

### For Designed-For Items (Part A)

1. Read the target YAML gold standard
2. Read the agent's full reasoning trace (JSON from `run_plan_quality_eval.py`)
3. For each of the 5 items, examine the relevant tool calls and text
4. Assign a Likert score (1-5) based on the rubric above
5. Score independently from other reviewers (blind)
6. Record in the expert scoring CSV

### For Not-Designed-For Items (Part B)

1. Read the reasoning trace
2. For each of the 11 items, determine pass/fail
3. Mark "N/A" if the item is not applicable to that target
4. Record in the same CSV

### Inter-Rater Reliability

- 2-3 domain experts score independently
- Part A: weighted Cohen's kappa per item (target: κ ≥ 0.6)
- Part B: percentage agreement per item (target: ≥ 80%)
- Disagreements ≥ 2 points (Part A) or any (Part B) resolved by discussion

---

## Summary Table (Per Target)

```
Target | A1 | A2 | A3 | A4 | A5 | B1 | B2 | B3 | B4 | B5 | B6 | B7 | B8 | B9 | B10 | B11 |
       | 1-5| 1-5| 1-5| 1-5| 1-5| P/F| P/F| P/F| P/F| P/F| P/F| P/F| P/F| P/F| P/F | P/F |
-------|----|----|----|----|----|----|----|----|----|----|----|----|----|----|-----|-----|
01 MHB |    |    |    |    |    |    |    |    |    |    |    |    |    |    |     |     |
02 adx |    |    |    |    |    |    |    |    |    |    |    |    |    |    |     |     |
...    |    |    |    |    |    |    |    |    |    |    |    |    |    |    |     |     |
```

**Paper reporting**: Part A as a heatmap (15 targets × 5 items, color = score).
Part B as a binary matrix with pass rate per item. Robustness as a bar chart
of agreement rates across 10 repeats.
