# Abstract

**Status.** Stub (one sentence drafted in `main.tex`).

**Target length.** Nature Methods Brief Communication abstract: ~75 words (single
paragraph, no headings).

## Current draft (in main.tex)

> We introduce AgenticCRE, an agentic framework to design synthetic regulatory DNA
> elements with cell-type and timepoint-specificity.

## What it should cover (positioning-strategy-doc-driven)

1. **Problem.** Designing CREs with precise cell-type and temporal specificity is an
   inverse problem; existing approaches are siloed (biologists vs. ML methods).
2. **Approach.** Agentic framework: LLM elicits intent → generates a design plan →
   coordinates oracle/optimizer/seed/evaluation tools → returns a reviewable design
   with full audit trail.
3. **Key claim.** Model- and data-agnostic orchestration: the framework remains valid
   as oracles, optimizers, and atlases improve.
4. **Evaluation.** Plan-quality vs. expert gold standard (N targets); reproducibility
   across same-prompt runs; cross-oracle demonstration (DanioDecima ↔ CODA on
   homologous cell types) — all three condensed into Fig 2.
5. **Significance.** Reasoning layer — not any specific model — is the stable
   contribution; biologist-in-the-loop review is responsible agentic design.

## Open questions

- Which evaluation result is the headline number?
- How prominent should wet-lab validation be (if any) in the abstract?
