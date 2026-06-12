# Results

**Status.** Two subsection headers in `main.tex` with placeholder bullets.

**Target length.** ~1500–2000 words main text for Brief Communication, divided
across 2 subsections mapping to 2 figures. Knowledge-harness benchmarks live in
Methods + Supplementary, briefly summarized in Results §1.

## Structure (proposed — anchored to 2-figure plan)

### §1 — Synthetic regulatory sequence design as a reasoning process (Fig 1)

- *Existing header in main.tex: "Synthetic regulatory sequence design is a multi-step
  process that uses chain-of-thought."*
- Frame the design loop: clarify intent → propose plan → coordinate tools → review
  candidates → finalize.
- Show example dialogue: underspecified prompt → clarifying questions → reviewable
  plan → user approval → launch (Fig 1B).
- Three-layer architecture (Fig 1A): interface / coordinator / knowledge harness.
- **Briefly** mention that the knowledge harness encodes benchmarked defaults
  (log_gap objective, ISM optimizer, ATAC-peak seeding); details + the 8-way
  objective benchmark go to Supp §S1 + Methods.
- Sources: `docs/architecture/sdk-architecture.md`, `docs/architecture/execution-model.md`,
  `docs/research/MHB-benchmark.md`.

### §2 — Agent decision quality and model-agnosticism (Fig 2)

- **Eval 1 (plan quality, N targets).** For each of N=10–20 biological targets, the
  agent generates a design plan; score oracle / objective / seed-strategy choices
  against expert gold standard. Report accuracy.
- **Eval 2 (clarifying-dialogue quality).** Underspecified prompts → does the agent
  ask the biologically critical questions? Score relevance and completeness.
- **Eval 3 (reproducibility).** Same prompt × N=10 runs; plan consistency, score
  variance, sequence edit-distance distribution. Answers the LLM-non-determinism
  reviewer concern.
- **Cross-oracle demonstration.** Run the same target through DanioDecima vs.
  CODA/Borzoi on a homologous cell type; show the agent selects the same objective
  function and adapts the seed strategy appropriately. Demonstrates (does not assert)
  model-agnosticism.
- Sources: `docs/strategy/agenticcre-competitive-roadmap-2026-05-02.md`, plan-quality
  eval scripts (TBD), CODA tools in `src/agenticcre/sdk/tools/coda_tools.py`.

## Status of underlying experiments

| Experiment | State | Doc |
|---|---|---|
| 8-way objective benchmark (MHB) | Done | `docs/research/MHB-benchmark.md` |
| Cross-locus ISM (chr4 ↔ pIGLET) | Done | `docs/design/cross-locus-ism-comparison.md` (likely Supplementary) |
| ATAC-peak seeds (negative result) | Done | `docs/design/peak-seed-analysis.md` (Supplementary or §2) |
| AutoDesign V1–V3 | Done | `docs/auto-design/v2_v3_conclusions.md` (Supplementary) |
| Plan-quality eval (N targets) | Not run | scoring rubric TBD |
| Clarifying-dialogue eval | Not run | prompt set TBD |
| Reproducibility eval (N=10 runs) | Not run | infra exists |
| Cross-oracle demo | Not run | tools exist (CODA) |

## Drafting notes

- Lead each subsection with the **claim**, then evidence, then mechanism.
- Where possible: use endogenous regulatory regions as the comparison baseline
  (already standard in the lab's reports).
- Cross-locus result has a strong narrative ("scores transfer, sequences don't") —
  consider whether it strengthens or distracts from the main argument. Default:
  Supplementary, reference briefly in §2.

## TODOs

- [ ] PI sign-off on the 3-figure plan and what goes Supplementary.
- [ ] Decide cross-oracle pairing: CODA (human cell line) vs. Borzoi-zebrafish (if it
  exists at submission time).
- [ ] Run plan-quality eval (Eval 1) — gates Fig 3A.
- [ ] First prose pass once experiments above are run.
