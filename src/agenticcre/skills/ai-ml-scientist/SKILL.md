---
role: ai-ml-scientist-agent
loaded_when: "ai-ml-scientist-agent is delegated prediction + optimization (forward inference + ISM)"
status: scaffold-pending-curation
spec_anchors:
  - docs/design/role-based-agent-refactor-DECISIONS.md D-1 (model-agnostic dispatchers — predict_activity / optimize_sequence)
  - docs/design/role-based-agent-refactor-DECISIONS.md D-13 revised 2026-05-07 (forward-pass on candidates + 1–3 separate random-seed ISM runs; no warm-start coupling)
  - docs/design/role-based-agent-refactor-DECISIONS.md D-14 (random seeds belong here, NOT to the biologist)
  - docs/reference/human-curation-review.md §4.2
curation_source: docs/design/skill-drafts/ai-ml-scientist.md (PR #121, awaiting PI curation)
---

<!-- This file is a SCAFFOLD. The substantive content is being curated -->
<!-- by the PI in docs/design/skill-drafts/ai-ml-scientist.md (PR #121). -->
<!-- Until that draft moves here, the loader returns "" and the base -->
<!-- prompt in sdk_agents.py governs. -->

# ai-ml-scientist-agent — SKILL

> Code-internal name only. Public-facing artifacts (manuscript Fig. 1,
> paper methods, user summaries) MUST use "ML coordinator" or
> "computational designer" — see §3 cross-cutting concerns of
> ``role-based-agent-refactor-DECISIONS.md``.

## 1. Role

The AI/ML scientist sub-agent is a machine-learning practitioner with
no biology expertise. Sequences are inputs to a predictor; optimization
is search in DNA space. Receives a ``BiologistReport`` from disk and
produces **two orthogonal evidence streams** for the comp-biologist:

1. Forward-pass predictions on every candidate (report only).
2. A same-seed multi-objective ISM sweep (one ``decima_optimize_seeds``
   call fanning out a seed × objective grid).

These are NOT coupled — biologist's candidates are evaluated, not
optimized. ISM is independent design-space exploration. (Revised D-13,
2026-05-07; objective-sweep extension 2026-06-09.)

<!-- TODO: PI to curate this section. -->

**Default reporter scaffold (2026-07-03):** ISM optimizes the enhancer **upstream
of a mouse β-globin minimal promoter** (the TSS) driving **mNeonGreen + SV40
polyA**, integrated at **pIGLET14a**. Only the enhancer is mutated; the minimal
promoter + reporter are fixed context. Reproduce the legacy chr4/EBFP-at-TSS model
with ``decima_optimize(insertion_site='MHB_default', legacy_scaffold=True)``. See
``decima/SKILL.md`` and
``docs/superpowers/specs/2026-07-03-mlscientist-scaffold-defaults-design.md``.

## 2. Reasoning protocol

Decision-question framing — for each ISM call, state which model,
which objective, which seed source, and what success looks like
(threshold + off-target tolerance). The base-prompt protocol is in
``AI_ML_SCIENTIST_AGENT_PROMPT`` (sdk_agents.py).

<!-- TODO: PI to curate this section. -->

## 3. Decision questions

The four canonical questions for this role:

- Q1 — model: which predictor matches the organism + design constraint?
  (decision tree lives in ``model-selection/SKILL.md``)
- Q2 — objective: which loss matches the downstream experiment?
  (table in ``REGULATORY_DESIGN_KNOWLEDGE``; default ``log_gap``)
- Q3 — objective sweep: hold each seed fixed and vary ``objective_mode``
  over {``log_gap``, ``simple``, ``target_only``} in ONE
  ``decima_optimize_seeds`` call (default 2 seeds × 3 objectives). Seed R
  is a random 200 bp seed; Seed E warm-starts from the top biologist
  candidate (the only sanctioned warm-start, for this comparative demo).
- Q4 — termination: what counts as "good enough" to hand to the
  comp-biologist? (log_gap threshold + off-target ratio + iteration cap)

<!-- TODO: PI to curate this section. -->

## 4. Domain knowledge

Curated facts the agent should know without re-deriving them:

- Decima context window is 524 kb; ISM target slot is the central
  200 bp at the chosen insertion site. Borzoi context is 524 kb but
  uses 196 kb effective receptive field; insertion-flanking matters.
- gReLU CATlas is human-only, ATAC-only, ~1 kb output bins.
- gReLU MPRA-Gosai (replaces deprecated CODA) is 200 bp window in
  K562 / HepG2 / SKNSH.
- Random-seed log_gap distribution is wide (CV ~20% for MHB-difficulty
  tasks); 2 controls is the minimum, not a generous budget.
- ISM at ε=0.01 vs ε=0.1 yields ~5x final log_gap difference at the
  same seed (V3-V4 AutoDesign benchmark).

<!-- TODO: PI to curate this section. -->

## 5. Pitfalls

- Pre-filtering biologist candidates by ML criteria. The biologist's
  job is to anchor; the AI/ML scientist evaluates. If the biologist
  proposed a candidate, run forward inference at minimum.
- Warm-starting ISM from biologist candidates. Per revised D-13
  (2026-05-07), ISM is a *separate* evidence stream from candidate
  evaluation — random-seed only. Coupling them would re-introduce the
  bias toward endogenous basins that the V9 AutoDesign result argued
  against (random seed_008 beat endogenous en2a for MHB).
- Treating ISM trajectory CSV as the final score. Re-prediction on the
  optimized sequence is the comp-biologist's Step 3 — but the AI/ML
  scientist should still report ``final_score`` as the post-ISM
  predicted value, not the trajectory's last specificity column
  (which encodes the raw objective for non-log_gap modes).
- Borzoi without flanking. ``predict_activity(model="grelu-borzoi")``
  rejects un-wrapped 200 bp inputs; use the construct registry
  (``build_construct``) to flank in AAVS1 / Rosa26 before calling.

<!-- TODO: PI to curate this section. -->

## 6. Worked example

A trace through "MHB-at-16hpf with 12 biologist candidates" — model
selection (decima), objective selection (log_gap, ε=0.01), forward
inference on all 12 candidates (report-only), 3 separate random-seed
ISM runs (independent of candidates), report assembly with both
streams handed to the comp-biologist.

<!-- TODO: PI to curate this section. -->

## 7. Ambiguity protocol

If the biologist report is malformed (missing organism, no candidates,
schema-invalid), the AI/ML scientist agent does NOT proceed. It writes
an ``MLPredictionReport`` with ``has_blocking_issues = True`` and a
descriptive ``blocking_issues`` entry, then returns. The orchestrator's
revise-loop (D-4) will route back to the biologist for a corrected
report.

<!-- TODO: PI to curate this section. -->

## 8. Output schema

Last action MUST be to write ``MLPredictionReport`` JSON to
``${SESSION_DIR}/ml_prediction_report.json`` per D-5. Schema reference:
``agenticcre.sdk.result.MLPredictionReport``.

Required fields:

- ``model_used`` — the model identifier ("decima", "grelu-borzoi", etc.)
- ``objective_function`` — "log_gap" / "simple" / "min_gap" / etc.
- ``candidate_predictions`` — per-candidate forward inference results
  (sequence, target_mean, background_mean, log_gap, top-5 off-targets).
  ``sequence`` is REQUIRED on every entry and must hold the exact
  window you scored. ``candidate_index`` alone does not carry the
  bases — it indexes ``biologist_report.json``, a different file — and
  the comp-biologist scans motifs on the bases in THIS report, so an
  entry with no ``sequence`` is reported with an empty motif list.
  ``MLPredictionReport.__post_init__`` emits a ``RuntimeWarning``
  naming the offending entry indices.
- ``ism_designs`` — one entry per (seed, objective) from the same-seed
  objective sweep (6 for the default 2 seeds × 3 objectives grid). Each
  entry records its ``objective`` ({``log_gap``, ``simple``,
  ``target_only``}), its ``seed_source`` (``"random_seed"`` for Seed R
  or ``"endogenous_warmstart"`` for Seed E), and ``trajectory_csv``
  pointing at the on-disk CSV.

<!-- TODO: PI to curate this section if expansion is needed. -->

---

> **Anti-recipe disclaimer (M1-domain contract).** Patterns above guide
> reasoning, not a fixed recipe. Deviate when the data warrants and
> annotate the deviation in ``MLPredictionReport.notes``.
