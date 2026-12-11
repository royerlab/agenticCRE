---
role: ai-ml-scientist-agent
loaded_when: "ai-ml-scientist-agent (or the orchestrator on its behalf) needs to pick a model for predict_activity / optimize_sequence"
status: scaffold-pending-curation
spec_anchors:
  - docs/design/role-based-agent-refactor-DECISIONS.md D-1 (model-agnostic dispatchers; gReLU is a family, not a single oracle)
  - docs/design/role-based-agent-refactor-DECISIONS.md D-3 (stub Skills documented, not yet integrated — model-selection mentions them by status)
  - docs/reference/human-curation-review.md §4.2
curation_source: docs/design/skill-drafts/model-selection.md (PR #121, awaiting PI curation)
---

<!-- This file is a SCAFFOLD. The substantive decision tree is being -->
<!-- curated by the PI in docs/design/skill-drafts/model-selection.md -->
<!-- (PR #121). Until that draft moves here, the loader returns "" and -->
<!-- model selection falls back to per-organism defaults wired in -->
<!-- AI_ML_SCIENTIST_AGENT_PROMPT (sdk_agents.py). Human / mouse -->
<!-- routing at runtime therefore comes from the "Organism -> Tool -->
<!-- Mapping" block in sdk/prompts.py, NOT from section 3 below. Do -->
<!-- not read a run's model choice as compliance with this file: at -->
<!-- scaffold-pending-curation status this file never enters any -->
<!-- agent's prompt (sdk_agents.py is the only caller, and it appends -->
<!-- only a non-empty body). Section 3 below is a reviewer aid only. -->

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
| zebrafish | RNA expression per (cell type, stage) head | ``decima`` — the checkpoint ``paths.require("decima_checkpoint")`` resolves; see ``daniodecima/SKILL.md`` for which one and how to confirm it | none — only zebrafish model integrated |
| human | RNA + multi-track regulatory | ``grelu-borzoi`` (needs the flank prerequisite in §5 — check ``needs_insertion_site`` first) | ``grelu-catlas`` — accessibility proxy, not expression; requires an explicit ``off_target_celltypes`` panel (§5). Enformer / AlphaGenome are not-yet-integrated stubs — never route to them. |
| human | cell-type-specific activity, generic cell type (no MPRA cell line named, no explicit ATAC ask) | ``grelu-catlas`` — accessibility proxy, not expression; requires an explicit ``off_target_celltypes`` panel (§5) | ``grelu-borzoi`` for a true RNA read-out, once the flank prerequisite in §5 is met |
| human | ATAC accessibility | ``grelu-catlas`` — requires an explicit ``off_target_celltypes`` panel (§5) | ``grelu-borzoi`` (read-out one of 7611 tracks; flank prerequisite in §5) |
| human | K562 / HepG2 / SKNSH MPRA | ``grelu-mpra-gosai`` | ``grelu-borzoi`` (less accurate for 200 bp MPRA; flank prerequisite in §5) |
| mouse | RNA + regulatory | ``grelu-borzoi`` | none — only mouse model integrated |

<!-- TODO: PI to curate this section. Add MORE rows: mouse-cardiac, -->
<!-- zebrafish-temporal, etc. -->

**Decision-policy note (added with the CATlas fallback row above).**
The new "generic cell type" row makes an accessibility oracle
(``grelu-catlas``) the documented default for a human design whose
readout is really expression. That is a real substitution, not a free
one: CATlas predicts chromatin accessibility, not RNA expression.
Record the substitution in ``MLPredictionReport.notes`` and name it a
proxy. Because this file is ``status: scaffold-pending-curation``, the
row above is not yet live agent routing — ``load_skill("model-selection")``
returns ``""``. It becomes live routing only if the PI flips the status
to ``production``, and that flip is not part of this edit.

## 4. Domain knowledge

Model-specific facts the curated content will encode:

- Decima vs DanioDecima: same architecture, one Decima-family model
  loaded under two different zebrafish-tuned checkpoints. The
  checkpoint that ``model="decima"`` resolves to is chosen by
  ``paths.require("decima_checkpoint")``
  (``sdk/tools/decima_tools.py``) from ``DECIMA_CHECKPOINT_DIR`` or
  ``configs/paths.yaml`` — not by the bare name "DanioDecima". The
  committed ``legacy_default`` points at the Zebrahub checkpoint. See
  ``daniodecima/SKILL.md`` for the two-checkpoint distinction and how
  to confirm which one loaded.
- Borzoi context = 524 kb; effective receptive field ≈ 196 kb. Element
  must be flanked (AAVS1 / Rosa26) before a 200 bp insertion call.
  ``needs_insertion_site`` in ``MODEL_REGISTRY`` (``tools/grelu_tools.py``)
  is the flag that decides this per model; see §5.
- CATlas = 204 ATAC tracks, ~1 kb output bins, human only. Passing no
  explicit ``off_target_celltypes`` expands the background to every
  other track — see §5.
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
  200 bp input. Check ``needs_insertion_site`` in ``MODEL_REGISTRY``
  (``tools/grelu_tools.py``) before the call — this is what §3's
  "flank prerequisite" note refers to. When it is unmet, substitute
  ``grelu-catlas`` and say so in ``MLPredictionReport.notes``.
- Calling ``grelu-catlas`` with ``off_target_celltypes`` left at its
  default (``None``). The call still succeeds — it silently expands
  the off-target set to every other track. On the project's own
  record this returns a near-zero score (target and background both
  saturate near 1.0) as an apparent success, with no error. Always
  pass an explicit off-target panel with ``grelu-catlas``.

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
| AlphaGenome | not-yet-integrated | ``alphagenome/SKILL.md`` | Released after this project's design freeze. Skill exists as a blueprint. |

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
