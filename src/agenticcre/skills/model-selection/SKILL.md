---
role: ai-ml-scientist-agent
loaded_when: "ai-ml-scientist-agent (or the orchestrator on its behalf) needs to pick a model for predict_activity / optimize_sequence"
status: scaffold-pending-curation
spec_anchors:
  - DECISIONS.md D-1 (model-agnostic dispatchers; gReLU is a family, not a single oracle)
  - DECISIONS.md D-3 (stub Skills documented, not yet integrated — model-selection mentions them by status)
  - docs/reference/human-curation-review.md §4.2
curation_source: docs/design/skill-drafts/model-selection.md (PR #121, awaiting PI curation)
---

<!-- This file is a SCAFFOLD. The substantive decision tree is being -->
<!-- curated by the PI in docs/design/skill-drafts/model-selection.md -->
<!-- (PR #121). Until that draft moves here, the loader returns "" and -->
<!-- model selection falls back to per-organism defaults wired in -->
<!-- AI_ML_SCIENTIST_AGENT_PROMPT (sdk_agents.py). -->

# model-selection — SKILL

## 1. Role

A cross-cutting decision aid loaded into the AI/ML scientist's context
when a prediction or optimization call needs a model. Encodes:

- The decision tree for picking a model given organism + design constraint
- The trade-offs between models (context window, output dimensionality,
  speed, off-target audit fidelity)
- Worked examples per organism / experiment type
- Future-models paragraph per D-3 (Borzoi standalone, Enformer,
  AlphaGenome — currently ``status: not-yet-integrated`` stubs)

<!-- TODO: PI to curate this section. -->

## 2. Reasoning protocol

Before picking a model, state in plain language:

1. The organism (zebrafish / human / mouse).
2. The design output (RNA expression / chromatin accessibility / MPRA / etc.).
3. The construct constraint (200 bp insertion at a specific locus,
   AAVS1-flanked Borzoi window, etc.).
4. Which model the decision tree points to.
5. Whether you considered fallback models and why this one fits best.

<!-- TODO: PI to curate this section. -->

## 3. Decision questions

The model selection decision tree (preliminary form — PI to refine):

| Organism | Design output | Default model | Fallback |
|---|---|---|---|
| zebrafish | RNA expression in 304 celltypes × timepoints | ``decima`` (DanioDecima checkpoint) | none — only zebrafish model integrated |
| human | RNA + multi-track regulatory | ``grelu-borzoi`` | (Enformer, AlphaGenome — stubs only) |
| human | ATAC accessibility | ``grelu-catlas`` | ``grelu-borzoi`` (read-out one of 7611 tracks) |
| human | K562 / HepG2 / SKNSH MPRA | ``grelu-mpra-gosai`` | ``grelu-borzoi`` (less accurate for 200 bp MPRA) |
| mouse | RNA + regulatory | ``grelu-borzoi`` | none — only mouse model integrated |

<!-- TODO: PI to curate this section. Add MORE rows: mouse-cardiac, -->
<!-- zebrafish-temporal, etc. -->

## 4. Domain knowledge

Model-specific facts the curated content will encode:

- Decima vs DanioDecima: same architecture, zebrafish vs cross-species
  training. DanioDecima is the active checkpoint for zebrafish work.
- Borzoi context = 524 kb; effective receptive field ≈ 196 kb. Element
  must be flanked (AAVS1 / Rosa26) before a 200 bp insertion call.
- CATlas = 204 ATAC tracks, ~1 kb output bins, human only.
- MPRA-Gosai = 200 bp window, 3 cell lines, replaces CODA/Malinois.
- gReLU is a *family*: keep the prefix to disambiguate the model
  within the family (D-1).

<!-- TODO: PI to curate this section. -->

## 5. Pitfalls

- Treating "predicts well in benchmark" as "predicts well for design".
  In-distribution accuracy on natural sequences does not imply
  trustworthy ISM trajectories — Polygraph naturalness checks (the
  comp-biologist's Step 4) are the safeguard.
- Mixing models within a single design pipeline. The AI/ML scientist
  uses one model for the whole optimize-then-validate workflow; the
  comp-biologist re-predicts with the same model for off-target audit.
- Picking a model that needs flanking (Borzoi) but passing a bare
  200 bp input. Check ``predict_activity`` input requirements before
  the call.

<!-- TODO: PI to curate this section. -->

## 6. Worked example

Example: "Design a hepatocyte-specific 200 bp enhancer for human
HepG2 readout." The decision tree resolves to ``grelu-mpra-gosai``
(200 bp window, HepG2 native). Fallback to ``grelu-borzoi`` would
require AAVS1 flanking and read-out a less-targeted track.

<!-- TODO: PI to curate this section with at least 3 worked examples -->
<!-- spanning the three organisms. -->

## 7. Ambiguity protocol

If the organism is ambiguous, defer to the orchestrator's
``CLARIFICATION_AT_START`` gate. If the experiment is ambiguous
(e.g. user says "human design" without specifying RNA / ATAC / MPRA),
the AI/ML scientist agent should clarify via the orchestrator before
picking a model.

<!-- TODO: PI to curate this section. -->

## 8. Future models (D-3)

Per D-3, three models are documented but not yet integrated:

| Model | Status | Skill | Reason not integrated |
|---|---|---|---|
| Borzoi (standalone) | not-yet-integrated | ``borzoi/SKILL.md`` | Wrapped via gReLU; the gReLU-Borzoi integration is the active path. The standalone Skill exists as a forward-looking blueprint. |
| Enformer | not-yet-integrated | ``enformer/SKILL.md`` | 200 kb context model; integration deferred behind the decoupled-locus design. Skill exists as a blueprint. |
| AlphaGenome | not-yet-integrated | ``alphagenome/SKILL.md`` | Released after the design freeze for the NeurIPS / Nature Methods milestone. Skill exists as a blueprint. |

The agent must NOT route to these stubs at runtime. If a user prompt
explicitly requests one of them, the agent acknowledges the request
and falls back to the closest production-status model with a note in
``MLPredictionReport.notes`` explaining the substitution.

<!-- TODO: PI to refine the substitution policy as part of curation. -->

---

> **Anti-recipe disclaimer (M1-domain contract).** The decision tree
> in §3 guides routing; deviate when the design constraint warrants
> (e.g. cross-species transfer test, ablation studies). Always document
> the deviation in ``MLPredictionReport.model_used`` plus
> ``MLPredictionReport.notes``.
