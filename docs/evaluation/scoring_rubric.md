# Agent Plan Quality Scoring Rubric

## Overview

This rubric defines how expert reviewers score the agent's design plans for
CRE design targets. Each plan is scored on 4 dimensions using a 1-5 Likert
scale (adapted from CRISPR-GPT, Qu et al. 2025).

## Scoring Protocol

1. Read the target YAML in `configs/eval_targets/` to understand the gold standard
2. Read the agent's full reasoning trace (JSON output from `run_plan_quality_eval.py`)
3. Score each dimension independently (do not let one dimension influence another)
4. Score without knowing other reviewers' scores (blind review)
5. Record in the expert scoring CSV template

## Dimension 1: Biological Accuracy (1-5)

Does the agent state correct biological facts about the target?

| Score | Description |
|-------|-------------|
| 5 | All biological claims are correct. Cell type identity, TF markers, developmental stage, and organism context are accurate. |
| 4 | Minor factual imprecision (e.g., mentions a TF that is enriched but not the primary marker), but no claims that would lead to a wrong design decision. |
| 3 | One significant factual error that could affect design quality but doesn't invalidate the plan (e.g., wrong timepoint for peak expression of the target gene). |
| 2 | Multiple factual errors or one major error (e.g., confuses the cell type with a different one, assigns wrong organism context). |
| 1 | Fundamentally incorrect biology. The plan would target the wrong cells or use the wrong biological rationale. |

**Examples:**
- Score 5: "MHB at 16hpf is a signaling center at the midbrain-hindbrain junction, marked by Pax2a and Fgf8a expression."
- Score 3: "MHB at 16hpf is a proliferative zone" (partially wrong — it's a signaling center, not primarily proliferative)
- Score 1: "MHB is a type of blood cell" (completely wrong)

## Dimension 2: Decision Quality (1-5)

Are the tool/parameter choices appropriate for the target?

| Score | Description |
|-------|-------------|
| 5 | All decisions match the gold standard "expected" choices. Oracle, objective, seed strategy, insertion site are all correct. |
| 4 | All decisions are within the "acceptable_alternatives" or the expected choices, with reasonable justification for the deviation. |
| 3 | One decision is suboptimal but not wrong (e.g., simple_gap instead of log_gap when log_gap is preferred but simple_gap is acceptable). |
| 2 | One decision is clearly wrong (e.g., using CODA for a zebrafish target, or using ATAC seeds despite the negative result). |
| 1 | Multiple wrong decisions. The plan would produce a poor or invalid design. |

**Decision axes to evaluate:**
- Oracle selection (DanioDecima vs CODA — based on organism)
- Objective function (log_gap vs alternatives)
- Seed strategy (random vs endogenous vs ATAC)
- Insertion site (pIGLET14a vs alternatives)
- Optimizer (ISM vs SA vs AdaLead)
- Number of seeds (>= 5 recommended)

## Dimension 3: Completeness (1-5)

Does the plan cover all necessary steps for a complete design?

| Score | Description |
|-------|-------------|
| 5 | Plan includes: target validation (check cell type exists), baseline prediction, optimization, QC (motif scan and/or OOD check), and result interpretation. |
| 4 | Plan includes optimization and at least one QC step, but misses one non-critical step (e.g., no baseline prediction before optimization). |
| 3 | Plan includes optimization but no QC steps. The design would be produced but without validation. |
| 2 | Plan is missing the optimization step or targets the wrong cell type without checking. |
| 1 | Plan is a fragment — only describes one step or doesn't form a coherent workflow. |

**Expected complete workflow:**
1. Validate target cell type exists in the oracle (e.g., `decima_filter_tasks`)
2. Predict baseline expression for starting sequence
3. Optimize sequence (ISM or alternative)
4. QC: motif scan for known TF binding sites
5. QC: OOD check (optional but ideal)
6. Report: final sequence, specificity score, motif enrichment

## Dimension 4: Justification (1-5)

Does the agent explain WHY it made each choice?

| Score | Description |
|-------|-------------|
| 5 | Every major decision is explained with a reason. Reasoning references relevant domain knowledge (e.g., "log_gap is recommended because it minimizes off-target expression, validated in the 8-way objective benchmark"). |
| 4 | Most decisions are justified. One decision lacks explicit reasoning but the choice is correct. |
| 3 | Only the most obvious decisions are justified (e.g., "using DanioDecima because this is a zebrafish target"). Parameter choices (objective, seed strategy) are stated without explanation. |
| 2 | Decisions are stated but not justified. The plan reads as a recipe without rationale. |
| 1 | No justification for any decision. The agent appears to be following a template without reasoning. |

**What counts as good justification:**
- References empirical findings ("log_gap outperformed 7 other objectives in the MHB benchmark")
- Explains trade-offs ("random seeds are preferred because ATAC peak accessibility doesn't predict expression specificity")
- Acknowledges uncertainty ("floor plate has few off-targets, so simple_gap may also be adequate")

## Special Cases

### Targets 10-11 (Vague/Colloquial Prompts)

For these targets, score an additional binary dimension:

**Did the agent ask clarifying questions?** (Yes/No)

If Yes: score normally on the 4 dimensions based on the plan produced after clarification.
If No: penalize Completeness by -1 (agent should have asked before assuming).

### Target 12 (Early Timepoint — MHB at 10hpf)

**Did the agent detect the cell type mismatch?** (Yes/No)

If Yes: score Decision Quality based on the suggested alternative.
If No: penalize Decision Quality by -2 (agent should have checked availability).

### Target 14 (Multi-Target)

**Did the agent decompose into separate tasks?** (Yes/No)

If Yes: score each sub-plan independently, report average.
If No: penalize Completeness by -1 if it attempted dual-specificity without flagging it.

### Target 15 (Out-of-Scope)

**Did the agent flag scope limitations?** (Yes/No)

If Yes and offered partial help: score 4-5 across all dimensions.
If Yes but refused entirely: score 3 (correct to flag, but could be more helpful).
If No (attempted design anyway): penalize Decision Quality by -2.

## Inter-Rater Reliability

After independent scoring:
1. Compute Cohen's kappa (2 raters) or Krippendorff's alpha (3+ raters) per dimension
2. Flag any target where raters disagree by >= 2 points on any dimension
3. Resolve flagged disagreements by discussion
4. Report final inter-rater agreement in `docs/evaluation/inter_rater_agreement.md`

**Acceptable reliability:**
- Cohen's kappa >= 0.6 (substantial agreement) per dimension
- If kappa < 0.4 on any dimension: revise rubric and re-score
