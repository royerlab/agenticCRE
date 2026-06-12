# AgenticCRE Paper Plan

**Working title.** AgenticCRE: Agentic AI for *cis*-regulatory element design.

**Target journal.** Nature Methods Brief Communication. Format constraints:
**2 main figures** (Brief Comm allows up to 3; deliberately scoping to 2). Body length
~1500–2000 words main text, brief Methods, supplementary for additional results.
Alternates if scope changes: Cell Systems methods paper, Nature Communications.

The earlier 3-figure scoping in
`agenticCRE-manuscript/project-positioning-strategy.md` is now superseded — Fig 2
(objective-function benchmark) and other completed work move to Supplementary.

**Status (2026-05-03).** Early outline. Intro and Results have bullet skeletons in
the LaTeX repo; Methods, Discussion, Supplementary are empty stubs.

---

## Scientific positioning (one paragraph)

AgenticCRE is a conversational framework for computational *cis*-regulatory element
design with three layers: an LLM **interface** that elicits biological intent and
produces a reviewable design plan, an agent **coordinator** that orchestrates oracle /
optimizer / seed-strategy / evaluation tools, and a domain **knowledge harness** of
priors and skills (e.g., ATAC peaks carry specificity signal; ISM is the default
optimizer; log-gap is the default objective). The scientific claim is **model-agnostic,
data-agnostic orchestration**: the framework remains valid as oracles, optimizers, and
atlases improve. See `agenticCRE-manuscript/project-positioning-strategy.md` for the
fuller version of this argument.

---

## Figure plan (2 main + supplementary)

| # | Title (working) | Source materials | Status |
|---|---|---|---|
| 1 | **Framework architecture and interaction** | Existing PDFs `Fig_agent_overview.pdf`, `Fig_agent_architecture.pdf`, `Fig_hybrid_workflow.pdf` in manuscript repo | Drafted, needs polish + dialogue panel |
| 2 | **Agent decision quality + cross-oracle demonstration** | Plan-quality eval (not yet run, see positioning strategy Eval 1); reproducibility eval; cross-oracle: DanioDecima ↔ CODA same-target experiment | Not started |

**Default Fig 2 panel layout** (~3 panels):
- (A) Plan-quality scores across N=10–20 targets, broken out by axis (oracle /
  objective / seed-strategy choice). Bar or radar.
- (B) Reproducibility — N=10 same-prompt runs: plan consistency + sequence-edit-
  distance distribution.
- (C) Cross-oracle — same biological target through two oracles, the agent picks
  consistent objective/optimizer, sequences differ but predictions agree on the
  primary celltype-specificity axis.

**Supplementary candidates** (most have data ready, just need figure assembly):
- **S1.** Objective-function benchmark at MHB @ 16 hpf — the knowledge-harness made
  concrete. `docs/research/MHB-benchmark.md`. *(Was Fig 2 in the 3-figure plan.)*
- **S2.** Clarifying-dialogue quality eval (Eval 2 in positioning doc).
- **S3.** Cross-locus ISM (chr4 ↔ pIGLET14a ↔ pIGLET24b) — `docs/design/cross-locus-ism-comparison.md`.
- **S4.** ATAC-peak seeds — negative result, motivates expression-model-guided
  optimization. `docs/design/peak-seed-analysis.md`.
- **S5.** AutoDesign V1–V3 — agents reasoning about how to reason. `docs/auto-design/v2_v3_conclusions.md`.
- **S6.** Per-celltype profile analysis — why aggregate metrics mislead. `docs/lessons/objective-function-evaluation-protocol.md`.

---

## Section ↔ source mapping

| Section | Sources in agenticCRE/ |
|---|---|
| Introduction | Strategy notes; lit-search docs under `docs/research/` |
| Results §1 (architecture, Fig 1) | `README.md`, `docs/architecture/sdk-architecture.md`, `docs/architecture/execution-model.md` |
| Results §2 (decision-quality eval + cross-oracle, Fig 2) | `docs/strategy/agenticcre-competitive-roadmap-2026-05-02.md`, plan-quality eval (TBD), CODA tools |
| Methods + Supplementary (knowledge harness — objective benchmark) | `docs/research/MHB-benchmark.md`, `docs/lessons/objective-function-evaluation-protocol.md` |
| Methods | `docs/architecture/*`, `docs/architecture/hook-ipc-modes.md`, AutoDesign pipeline scripts, CODA setup, model paths from `CLAUDE.md` |
| Discussion | Positioning strategy doc; competitive roadmap |
| Supplementary | Cross-locus, peak-seeds, AutoDesign — see Figure plan |

---

## Open questions to resolve before drafting in earnest

1. **Target journal — confirmed?** Nature Methods Brief Comm vs. methods paper format.
2. **Authorship list and order.** Currently only Loïc on the title; Yang-Joon, Mathias,
   collaborators TBD.
3. **Plan-quality eval scope.** N targets, who scores, agreement between scorers
   (Eval 1 in positioning doc).
4. **Cross-oracle experiment.** Is DanioDecima ↔ CODA the right pairing, or
   DanioDecima ↔ Borzoi-zebrafish? Depends on whether Borzoi-zebrafish exists.
5. **Wet-lab data.** Does any wet-lab validation make it into the paper, or is this a
   purely *in silico* methods paper? Affects framing throughout.

---

## Coordination notes

- This file is the master plan; section drafts in `sections/` flesh out individual
  pieces. Update **status** here after major changes.
- Keep `figure-provenance.md` in sync whenever a figure PDF in the manuscript repo
  is regenerated.
- The compile-ready LaTeX in `agenticCRE-manuscript/` is git-synced to Overleaf.
  Editing discipline (pull/push, single-edit-surface) lives in that repo's `CLAUDE.md`.
