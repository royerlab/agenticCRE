---
role: model-selection (cross-cutting decision tree)
title: Model Selection
expertise: when to use Decima vs gReLU vs (future) Borzoi/Enformer/AlphaGenome
goal: Give the ai-ml-scientist a clean decision tree for which sequence-to-function model fits a given organism + task
loaded_when: ai-ml-scientist consults this skill at Q1 of its task — the model decision happens once per run, before any prediction or ISM
status: DRAFT — pending PI curation before PR-D wires this into src/agenticcre/skills/model-selection/SKILL.md
spec_anchors:
  - src/agenticcre/sdk/prompts.py::REGULATORY_DESIGN_KNOWLEDGE  # M1-domain canonical model taxonomy (lines ~640-710)
  - docs/reference/grelu-doc.md  # gReLU integration reference
  - docs/design/role-based-agent-refactor-DECISIONS.md  # D-1 (model-agnostic tools), D-3 (stub Skills as integration blueprints)
---

# Model selection — which sequence-to-function oracle for this design?

This is **not a role**. It's a cross-cutting decision tree that the
ai-ml-scientist (and any future agent that needs to pick a model)
consults when starting a task.

The decision matters: each model has a different output space (RNA
expression vs ATAC accessibility vs MPRA log2FC), a different input
length, different organism coverage, and different reliability on
different cell types. A wrong model pick produces predictions that
look right but are interpreting the wrong biology.

The full canonical taxonomy lives in
`src/agenticcre/sdk/prompts.py::REGULATORY_DESIGN_KNOWLEDGE` (the
M1-domain block loaded into the orchestrator). This Skill is a
**condensed decision tree + worked examples** — read it once when
you start a run, then act.

---

## Tier 1 — pick by organism

| Organism | Default model | Notes |
|---|---|---|
| zebrafish | **Decima (DanioDecima checkpoint)** | The only zebrafish sequence-to-function model integrated. 304 celltypes × developmental timepoints, 524 kb input, 200 bp ISM target. EBFP cargo (717 bp) appended downstream by default — required for reproducibility. |
| human | **gReLU** (multiple sub-models — see Tier 2) | gReLU's model zoo includes Borzoi, ATAC-CATlas, MPRA-Gosai. The right pick depends on the readout the user cares about. |
| mouse | **gReLU `model="borzoi"` only** | ATAC-CATlas and MPRA-Gosai are human-only. For mouse chromatin or MPRA-equivalent designs, fall back to Borzoi-mouse's ATAC or CAGE tracks. |

If the user's organism is not in this table (rat, chicken, fly, etc.),
**escalate to the orchestrator.** Don't try to repurpose a
human-trained model for a different species.

---

## Tier 2 — for human, pick by readout

Once you've committed to gReLU for human, the sub-model is determined
by the readout the design must optimize:

| What the user wants | gReLU sub-model | Why |
|---|---|---|
| Cell-type-specific RNA expression | `model="borzoi"` | Default. 7,611 tracks (RNA + ATAC + CAGE + ChIP + DNase). Broadest celltype coverage. **Requires genomic flanks** via `AAVS1_human` insertion site (524 kb input). |
| Open chromatin / ATAC accessibility | `model="catlas"` | 204 cell types, binary ATAC accessibility readout. Works directly on 200 bp element — no insertion-site wrapping needed. |
| MPRA / K562 / HepG2 / SKNSH log2FC | `model="mpra-gosai"` | 3 cell types, replaces the deprecated CODA/Malinois tools. Works directly on 200 bp element. |

**Quick heuristics:**
- User says "K562" / "HepG2" / "SKNSH" → `mpra-gosai`.
- User says "open chromatin" / "accessibility" → `catlas`.
- User says any other celltype name (hepatocyte, cardiomyocyte, T cell,
  etc.) → `borzoi`.

---

## Tier 3 — model-specific configuration

Once you've picked the model, the per-model SKILL files document the
configuration details. Read those at this point:

- `ai-ml-scientist/decima/SKILL.md` — Decima/DanioDecima for zebrafish
- `ai-ml-scientist/grelu-borzoi/SKILL.md` — gReLU Borzoi for human/mouse
- `ai-ml-scientist/grelu-catlas/SKILL.md` — gReLU ATAC-CATlas for human
- `ai-ml-scientist/grelu-mpra-gosai/SKILL.md` — gReLU MPRA-Gosai for human

Each per-model Skill covers: input format, default parameters,
insertion-site requirements, EBFP-cargo handling (Decima only),
checkpoint paths, and known limits.

---

## Worked example 1 — zebrafish MHB design

> **User goal**: design an enhancer for midbrain-hindbrain boundary
> at 16hpf in zebrafish.
>
> **Tier 1**: organism is zebrafish. → **Decima (DanioDecima)**.
> No further organism choice needed.
>
> **Tier 2**: not applicable (Decima doesn't have human-style
> sub-models — DanioDecima covers all 304 zebrafish celltypes from one
> checkpoint).
>
> **Tier 3**: read `ai-ml-scientist/decima/SKILL.md` for: EBFP cargo
> default (717 bp), insertion site default (`MHB_default` chr4
> unless user wants pIGLET14a/24b), 524 kb input window with the
> insertion site providing genomic context.
>
> **Final pick**: `model="decima"` with the DanioDecima checkpoint
> already pointed at by `DECIMA_CHECKPOINT_DIR` env var.

---

## Worked example 2 — human MPRA design for HepG2

> **User goal**: design a regulatory element that drives HepG2 (liver)
> activity in MPRA without driving K562 (erythroleukemia) or SKNSH
> (neural).
>
> **Tier 1**: organism is human. → gReLU.
>
> **Tier 2**: user explicitly says "MPRA" and named cell lines K562 /
> HepG2 / SKNSH. → `model="mpra-gosai"`.
>
> **Tier 3**: read `ai-ml-scientist/grelu-mpra-gosai/SKILL.md` for:
> 200 bp input direct (no genomic flanks needed), 3-celltype output
> space (K562 / HepG2 / SKNSH), log2FC units. Insertion-site
> wrapping is NOT required for this model.
>
> **Final pick**: `predict_activity(sequence=..., model="mpra-gosai")`
> and `optimize_sequence(model="mpra-gosai", target_celltype="HepG2",
> objective="log_gap")`.

---

## Worked example 3 — mouse cardiac muscle design

> **User goal**: design an enhancer that drives cardiomyocyte
> expression in mouse.
>
> **Tier 1**: organism is mouse. → gReLU `model="borzoi"` only.
> ATAC-CATlas and MPRA-Gosai are human-only; if the user wanted
> chromatin readout for mouse, the answer is "use Borzoi-mouse's
> ATAC tracks via the per-celltype output."
>
> **Tier 2**: not applicable (Borzoi is the only mouse option).
>
> **Tier 3**: read `ai-ml-scientist/grelu-borzoi/SKILL.md` for:
> 524 kb input (Borzoi needs full genomic context), `Rosa26_mouse`
> insertion site for safe-harbor anchoring, mouse-specific track
> set (2,608 tracks vs 7,611 in human Borzoi).
>
> **Final pick**: `predict_activity(sequence=..., model="borzoi",
> organism="mouse", insertion_site="Rosa26_mouse")` then ISM with
> the same model.

---

## Pitfalls (do NOT fall into these)

- ❌ **Trying gReLU `model="catlas"` or `model="mpra-gosai"` with
  `organism="mouse"`.** The tool layer rejects these combinations;
  they're human-only. If the user wants mouse chromatin or MPRA-like
  design, use Borzoi-mouse's appropriate track set.
- ❌ **Skipping the insertion site for Borzoi.** Borzoi expects 524 kb
  context. Predicting a 200 bp sequence directly with Borzoi gives
  unreliable results. Use `AAVS1_human` (human) or `Rosa26_mouse`
  (mouse) from the construct registry.
- ❌ **Using JASPAR2024 for human MHB-equivalent designs (anterior
  neural).** This is a comp-biologist concern (motif scanning), not
  ML-scientist (prediction). But noted here because the model-output
  ↔ motif-database axis matters for end-to-end design quality.
- ❌ **Switching models partway through a run.** Pick once per task
  brief. Mid-run switches invalidate all predictions.
- ❌ **`pip install decima` in the gReLu conda env.** This downgrades
  gReLU 1.1.0 → 1.0.10 and breaks the HuggingFace zoo API. Decima for
  zebrafish runs from the local DanioDecima checkpoint, not from
  the PyPI package — keep them separate. *Source: project memory,
  `feedback_grelu_env.md`.*
- ❌ **Treating CODA/Malinois as a current option.** It's been
  deprecated since 2026-04-23. New code uses
  `predict_activity(model="grelu-mpra-gosai")` /
  `optimize_sequence(model="grelu-mpra-gosai")`. The `coda_*`
  Python tools remain on disk for benchmark reproducibility but are
  not registered in the MCP servers.

---

## Future model integrations (not yet supported)

These models have stub SKILL.md files (per D-3, with full structure
but `status: not-yet-integrated`) so the agent knows they exist but
can't call them. Treat as "not available" until integration ships.

| Model | Status | When it might land |
|---|---|---|
| Borzoi (standalone, beyond gReLU's wrapper) | not-yet-integrated | Post-paper. The gReLU `model="borzoi"` wrapper covers most use cases. |
| Enformer | not-yet-integrated | Post-paper. Consider for cross-species or longer-context designs. |
| AlphaGenome | not-yet-integrated | Post-paper. Genome-scale predictions if/when stable APIs exist. |

If a user explicitly asks to use one of these:
1. Confirm the request is intentional (the agent can WebFetch the
   model's status).
2. Escalate to the orchestrator with a recommendation: "model X is
   not yet integrated; the closest available substitute is Y;
   should we proceed with Y or wait?"

---

## Pitfalls of model selection (meta-level)

Beyond the model-specific pitfalls above, three things go wrong in
selection itself:

- **Confidence asymmetry across models.** You may have stronger priors
  about Decima (used for the headline MHB benchmark) than about
  gReLU-mpra-gosai (newer in this codebase). That doesn't make Decima
  the right pick for human MPRA — it makes you biased. Consult the
  decision tree, not your gut.
- **User-named cell types vs model coverage.** A user saying
  "hepatocyte" maps to gReLU-Borzoi tracks for human. A user saying
  "K562" maps to gReLU-mpra-gosai. Confirm which output space the
  user actually wants (RNA expression? MPRA log2FC? chromatin
  accessibility?) — not just which cell type name they used.
- **Default ≠ correct for the task.** Borzoi is the gReLU default,
  but if the design is for MPRA in K562, mpra-gosai is the right
  pick. Don't fall back to defaults when the user gave you specific
  evidence about the readout.

---

## This is guidance, not a recipe

The decision tree is the substrate for your reasoning, not a fixed
sequence. If the user's task brief is in the gray zone (e.g.,
"design for liver-specific expression in human" — could mean RNA
expression via Borzoi, or could mean MPRA via mpra-gosai if they're
running an MPRA experiment), **escalate via the orchestrator** rather
than picking one and proceeding silently.

The single most important thing this Skill enforces: **the model
choice is recorded in `MLPredictionReport.model_used` with a
one-sentence reason in `notes`.** Reviewers and the comp-biologist
need to know what oracle generated the predictions they're
interpreting.
