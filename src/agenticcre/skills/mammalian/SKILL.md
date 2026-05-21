---
role: mammalian-design-blueprint
loaded_when: "reference blueprint for human/mouse CRE workflows; not appended to agent prompts yet"
status: not-yet-integrated
spec_anchors:
  - mammalian parallel track Phase 6
  - PR stack Phases 2-5 (annotations, atlas helpers, SDK wrappers, Decima-HF loader)
---

# mammalian — SKILL blueprint

This directory documents the Phase 6 mammalian design workflows for **human**
and **mouse** CRE design. The file is intentionally marked
``not-yet-integrated``: the SDK skill loader discovers it, but ``load_skill``
returns an empty string until we explicitly wire mammalian skills into the
agent after the zebrafish wet-lab handoff.

## Available workflow documents

- ``design-human-cre.md`` — human CRE design workflow using Census,
  gReLU models, known-CRE annotations, and AAVS1 reporting.
- ``design-mouse-cre.md`` — mouse CRE design workflow using Census,
  Borzoi, known-CRE annotations, and Rosa26 reporting.
- ``model-selection-mammalian.md`` — decision tree for Borzoi vs CATlas
  vs MPRA-Gosai vs human Decima.

## Current tool surface

Phase 4 added SDK wrappers under ``agenticcre.sdk.tools.mammalian_tools``:

- ``mammalian_predict``
- ``mammalian_optimize``
- ``mammalian_known_cres``
- ``mammalian_list_celltypes``

Phase 7 will expose these through a dedicated mammalian MCP server. Until then,
these docs are workflow guidance for developers and reviewers, not prompt text
loaded into an active agent.

## Guardrails

- Only human and mouse are in scope.
- Human Decima is prediction-only in v1 and requires ``gReLu-decima-hf``.
- Mouse Decima is out of scope; use Borzoi for mouse.
- CATlas and MPRA-Gosai are human-only.
- Borzoi requires a full 524 kb context sequence; do not pass bare 200 bp
  elements to Borzoi prediction/optimization.
