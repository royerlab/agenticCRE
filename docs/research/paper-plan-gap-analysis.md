# Paper Plan: Gap Analysis and Execution Plan

**Date**: 2026-04-17
**Reference**: `docs/project-positioning-strategy.md`

## Critical Assessment: Where We Are vs. the Strategic Plan

### Status Matrix

| Item | What's Needed | Status | Completeness |
|------|---------------|--------|-------------|
| **Eval 1: Plan Quality** | N=10-20 targets, expert gold standard, score oracle/objective/seed choices | NOT STARTED | 0% |
| **Eval 2: Clarifying Dialogue** | Score question relevance/completeness for underspecified prompts | NOT STARTED | 0% |
| **Eval 3: Reproducibility** | N=10 same prompt, plan consistency + sequence similarity + specificity variance | NOT STARTED | 0% |
| **Cross-Oracle Demo** | Same target through DanioDecima AND second oracle, show agent adapts | PARTIAL | 30% |
| **Figure 1: Architecture** | 3-layer diagram + example dialogue | NOT STARTED | 0% |
| **Figure 2: Objective Benchmark** | 8-way MHB comparison with per-celltype profiles | DONE | 95% |
| **Figure 3: Agent Eval** | Plan quality scores + cross-oracle + reproducibility | NOT STARTED | 0% |

### What We've Actually Built (Honest Inventory)

#### Strong / Done

- **Objective function benchmark** (8-way MHB, log-gap recommendation) — paper-ready
  - `docs/research/MHB-benchmark.md`, publication plot scripts in `scripts/visualization/publication/`
- **Seed exploration** (MHB 16 conditions + adaxial 8 conditions) — results exist
  - `agenticCRE-seed-exploration/results/seed-exploration-log-gap-*/`
- **Polygraph OOD module** — rigorous statistical validation of reference sets
  - `agenticCRE-polygraph` branch, PR #83 (merged) + PR #88
  - 3-way reference comparison: ATAC, DanioDecima TSS, systematic full-window
  - Key finding: ISM doesn't push sequences OOD; all reference sets concordant (r>0.93)
- **DanioCell model support** (uncommitted in ISM-design-daniocell worktree)
  - `identity.super` and `stage.group` column support in `zebrafish_decima_tools.py`
- **ISM/SA/AdaLead optimizer benchmark** (seed42_mhb: 3 optimizers compared)
  - `agenticCRE-ISM-design-daniocell/auto_design/benchmark/seed42_mhb/`
- **AdaLead Pareto experiments** (80-seed, recombination sweep, negative result)
  - `agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/`
- **3 tissue-type design examples started** (LPM/drl, notochord/tbxta, hematopoietic)
  - `agenticCRE-design-seq-examples/examples/{drl,tbxta,hematopoietic_vasculature_promoter}/`
- **Cross-locus ISM comparison** (chr4 vs pIGLET14a/24b)
  - Key finding: scores consistent, sequences diverge to ~54% identity
- **Motif scanning pipeline** (FIMO + TF cross-reference + enrichment)
  - `scripts/motif_scan/motif_scanner.py`, `tf_cross_reference.py`
- **Full SDK infrastructure** (41 MCP tools, 4 servers, SLURM routing)
  - `src/agenticcre/mcp/`, `src/agenticcre/sdk/tools/`
- **FastSeqProp sweep** (28 configs, negative result: can't match ISM)
  - `docs/research/fastseqprop-sweep.md`
- **Sequence length study** (200-800bp stable, 1000bp forward collapses)
  - `docs/research/sequence-length-report.md`

#### Partial / In Progress

- **Cross-species CODA comparison** — script exists (`_archive/scripts-2026-05/cross-species/test_cross_species_transfer.py`),
  cell type mappings defined (HepG2→liver, SKNSH→neuron, K562→blood), but not run as a
  systematic paper figure
- **Design examples for 5 tissue types** — 3 started (LPM, notochord, hematopoietic),
  2 missing (adaxial #64, neuron #65)
- **AutoDesign V9** — phase 1 complete (28 seeds screened), phase 2 running
  - `docs/auto-design/v9_phase1_results.md`
  - Best: seed_008 log_spec=2.073

#### Not Started (Critical for Paper)

- **All 3 evaluation suites** (Eval 1: plan quality, Eval 2: dialogue, Eval 3: reproducibility)
- **Figure 1** (architecture diagram + dialogue example)
- **Figure 3** (agent decision quality eval panels)
- **The "agnostic" claim demonstration** with formal two-oracle comparison

### The Hard Truth

The positioning document describes a **methods/framework paper** (Brief Communication,
3 figures). The core contribution is the *reasoning and orchestration layer*, not any
specific designed sequence. But we've spent most effort on the **tool layer** (optimizers,
oracles, benchmarks) and almost none on evaluating the **agent layer** (plan quality,
dialogue quality, reproducibility).

**The gap: we've built a powerful toolkit but haven't systematically evaluated the agent
that uses it.**

The objective function benchmark (Figure 2) is strong and paper-ready. But Figures 1 and 3
— which make the case for the *agent* contribution — don't exist yet.

---

## Execution Plan: 4 Worktrees

### 1. `eval-plan-quality` — Eval 1: Plan Quality Against Expert Gold Standard

**Priority**: MOST CRITICAL — defines the paper's central claim
**Estimated effort**: ~1 week
**Branch**: `eval-plan-quality`

**What to do**:
1. Define 15 biological targets spanning:
   - Multiple cell types (MHB, adaxial, neuron, LPM, hematopoietic, hepatocyte, notochord)
   - Multiple timepoints (10hpf, 16hpf, 24hpf)
   - Multiple organisms (zebrafish DanioDecima, human CODA)
   - Edge cases (ambiguous cell type names, multi-timepoint requests, conflicting goals)

2. Create expert gold standard (`configs/eval_gold_standard.yaml`):
   - For each target: the correct oracle, objective function, seed strategy, and rationale
   - Score axes: oracle selection (correct/incorrect), objective choice (correct/acceptable/wrong),
     seed strategy (appropriate/suboptimal/wrong)

3. Run the agent on each target (plan generation only, no ISM execution):
   - Capture the full plan: which tools selected, which parameters proposed
   - Use `AgenticCREAgent` with a plan-only mode or intercept before execution

4. Score plans against gold standard:
   - Per-target accuracy on 3 axes
   - Aggregate accuracy (fraction correct per axis)
   - Confusion matrix: what does the agent get wrong?

5. **Output**: Figure 3A (bar chart or heatmap of plan quality scores), CSV of all plans + scores

**Key files to create**:
- `configs/eval_targets.yaml` — 15 target definitions
- `configs/eval_gold_standard.yaml` — expert ground truth
- `scripts/evaluation/run_plan_quality_eval.py` — evaluation runner
- `scripts/evaluation/score_plans.py` — scoring against gold standard

### 2. `eval-cross-oracle` — Cross-Oracle Demonstration

**Priority**: HIGH — demonstrates the "model-agnostic" claim
**Estimated effort**: ~1 week
**Branch**: `eval-cross-oracle`

**What to do**:
1. Formalize the two-oracle comparison:
   - Oracle A: DanioDecima (zebrafish) — MHB at 16hpf
   - Oracle B: CODA/Malinois (human) — SKNSH (neural), HepG2 (liver), K562 (blood)

2. Run the agent end-to-end for each oracle:
   - Same biological intent (e.g., "design a neural-specific enhancer")
   - Agent selects oracle based on organism context
   - Agent selects objective function and seed strategy

3. Compare agent behavior:
   - Does the agent select the same objective function for both oracles? (Expected: yes, log-gap)
   - Does the agent adapt seed strategy appropriately? (ATAC peaks vs MPRA library)
   - Are the predicted specificities comparable?

4. Cross-species transfer validation:
   - Take CODA-designed human sequences, predict with DanioDecima
   - Report: conserved TFs, cross-species specificity

5. **Output**: Figure 3B (side-by-side agent behavior for two oracles), table of cross-oracle results

**Key files to create**:
- `scripts/evaluation/run_cross_oracle_eval.py` — end-to-end comparison
- `scripts/evaluation/plot_cross_oracle.py` — figure generation

### 3. `eval-reproducibility` — Eval 3: Reproducibility Across Runs

**Priority**: MEDIUM — answers reviewer concern about LLM non-determinism
**Estimated effort**: ~3 days
**Branch**: `eval-reproducibility`

**What to do**:
1. Pick 3 representative targets:
   - Easy: MHB at 16hpf (well-studied, clear tool selection)
   - Medium: adaxial cell at 16hpf (fewer off-targets, different seed dynamics)
   - Hard: neural at 24hpf (many subtypes, ambiguous grouping)

2. Run agent 10x each with identical prompt (temperature=default, no seed fixing)

3. Measure consistency:
   - **Plan consistency**: fraction of runs selecting same oracle, objective, seed strategy
   - **Specificity variance**: std of predicted log-gap across 10 runs
   - **Sequence similarity**: pairwise edit distance distribution of final designs

4. **Output**: Figure 3C (consistency metrics across 3 targets), variance table

**Key files to create**:
- `scripts/evaluation/run_reproducibility_eval.py` — N=10 runner
- `scripts/evaluation/analyze_reproducibility.py` — metrics computation
- `scripts/evaluation/plot_reproducibility.py` — figure generation

### 4. `paper-figures` — Figure Assembly

**Priority**: FINAL STEP — depends on all above
**Estimated effort**: ~3 days
**Branch**: `paper-figures`

**What to do**:
1. **Figure 1: Framework Architecture and Interaction Design**
   - Panel A: 3-layer architecture diagram (BioRender or programmatic)
     - Interface layer (LLM reasoning) → Coordination layer (agent) → Toolkit (41 tools)
   - Panel B: Example dialogue transcript
     - Underspecified prompt → clarifying questions → design plan → user approval → result

2. **Figure 2: Objective Function Benchmark** (mostly done)
   - Clean up existing 8-way MHB comparison from `scripts/visualization/publication/`
   - Add per-celltype expression profile panel
   - Include log-gap recommendation callout

3. **Figure 3: Agent Decision Quality**
   - Panel A: Plan quality scores from `eval-plan-quality` (Eval 1)
   - Panel B: Cross-oracle comparison from `eval-cross-oracle`
   - Panel C: Reproducibility metrics from `eval-reproducibility` (Eval 3)

**Key files to create**:
- `scripts/visualization/paper/figure1_architecture.py`
- `scripts/visualization/paper/figure2_objective_benchmark.py`
- `scripts/visualization/paper/figure3_agent_eval.py`

---

## Execution Order and Dependencies

```
eval-plan-quality (~1 week)     eval-cross-oracle (~1 week)
        |                               |
        |   eval-reproducibility (~3d)  |
        |           |                   |
        v           v                   v
              paper-figures (~3 days)
```

`eval-plan-quality` and `eval-cross-oracle` can run in parallel.
`eval-reproducibility` can start immediately (independent).
`paper-figures` waits for all three evals.

**Total estimated time: ~2.5 weeks** (with parallelism)

---

## Supplementary / Nice-to-Have (Not Critical Path)

These are already done or in progress and can be included as supplementary:

| Item | Status | Potential Use |
|------|--------|--------------|
| Polygraph OOD analysis | Done (PR #83, #88) | Supp. figure: designed sequences are in-distribution |
| Saturation analysis | Done | Supp. figure: N=5K reference sufficient |
| Seed exploration | Done (MHB + adaxial) | Supp. figure: seed rankings, endogenous vs random |
| Cross-locus comparison | Done (chr4 vs pIGLET) | Supp. figure: locus-specific optimization needed |
| FastSeqProp benchmark | Done (negative result) | Supp. table: ISM >> FastSeqProp |
| AdaLead Pareto | Done (negative result) | Supp. figure: recombination doesn't help |
| AutoDesign V9 | Phase 1 done | Supp. figure: autonomous strategy selection |
| Motif scanning | Done | Supp. table: TF enrichment in designed sequences |
| Sequence length study | Done | Supp. figure: 200-800bp stable |

---

## Eval 2 (Clarifying Dialogue) — Deferred

Eval 2 is conceptually interesting but has the weakest signal-to-effort ratio for a
Brief Communication. The dialogue quality eval requires:
- A rubric for "biologically critical questions"
- Multiple expert annotators for inter-rater reliability
- A corpus of deliberately underspecified prompts

This is better suited for a full Nature Methods paper or a follow-up. For the Brief
Communication, Evals 1 + 3 + cross-oracle are sufficient to make the case.

If time permits, a simplified version (5 underspecified prompts, single expert scoring)
could be included as supplementary material.
