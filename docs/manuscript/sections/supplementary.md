# Supplementary

**Status.** Empty stub. The corresponding `supplementary.tex` in the manuscript repo
is empty.

## Candidate supplementary sections

### S1 — Cross-locus ISM comparison (chr4 ↔ pIGLET14a ↔ pIGLET24b)

- **Headline.** Scores transfer across loci (~0.2 log-gap consistency); sequences do
  not (~54% identity, near-random).
- **Implication.** Wet-lab constructs should be optimized at the intended insertion
  site; ISM finds *an* optimum, not *the* optimum.
- **Source.** `agenticCRE/docs/design/cross-locus-ism-comparison.md`,
  `agenticCRE/report-outline-2026-03-24.md` (already a 10-slide narrative).
- **Figures available.** panel_A_slope, rank_stability, panel_B_seqdiv, panel_C_venn,
  panel_D_score_vs_identity (MHB and adaxial variants).

### S2 — ATAC-peak seeds — negative result

- **Headline.** ATAC accessibility specificity does NOT predict DanioDecima expression
  specificity.
- **Why include.** Important negative control; motivates expression-model-guided
  optimization (ISM) over naive ATAC seed transfer.
- **Source.** `agenticCRE/docs/design/peak-seed-analysis.md`.

### S3 — AutoDesign V1–V3 (LLM-proposed strategy fanout)

- **Headline.** Two-level optimization (LLM proposes ISM strategy → ISM evaluates).
  V3 reaches 73% of hand-tuned baseline.
- **Why include.** Demonstrates the *meta* level of agent reasoning — agents reasoning
  about how to reason. Useful for the model-agnostic argument.
- **Source.** `agenticCRE/docs/auto-design/v2_v3_conclusions.md`,
  `agenticCRE/docs/auto-design/STATUS.md`.

### S4 — Reproducibility eval (N=10 same-prompt runs)

- **Headline.** Plan consistency, score variance, sequence edit-distance distribution.
- **Source.** Eval 3 in `agenticCRE-manuscript/project-positioning-strategy.md`.
- **Status.** Not yet run.

### S5 — Per-celltype profile analysis for the objective benchmark

- **Headline.** Why aggregate metrics mislead — bent_mean_gap looks fine on aggregate
  but fails on per-celltype inspection.
- **Source.** `agenticCRE/docs/lessons/objective-function-evaluation-protocol.md`.

### S6 — Tool inventory and risk classification

- **Headline.** Full table of MCP tools across the 4 servers (prediction, optimization,
  analysis, discovery) with risk classification.
- **Source.** `src/agenticcre/sdk/prompts.py` (TOOL_RISK_CLASSIFICATION).

### S7 — Compute and reproducibility

- SLURM job templates, GPU-hour budgets per experiment, resource-monitoring memory
  file (`agenticCRE/slurm-resources.md`).

## TODOs

- [ ] Decide which supplementary sections make the cut for the chosen journal format.
- [ ] Recompile cross-locus figures for S1 once main figure plan is locked.
- [ ] Run reproducibility eval (S4).
