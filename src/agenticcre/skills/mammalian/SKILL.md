---
role: mammalian-design-blueprint
loaded_when: "reference blueprint for human/mouse CRE workflows; not appended to agent prompts yet"
status: not-yet-integrated
spec_anchors:
  - mammalian parallel track
  - PR stack (annotations, atlas helpers, SDK wrappers, Decima-HF loader)
---

# mammalian — SKILL blueprint

This directory documents the mammalian design workflows for **human**
and **mouse** CRE design. The file is intentionally marked
``not-yet-integrated``: the SDK skill loader discovers it, but ``load_skill``
returns an empty string until mammalian skills are wired into the agent prompts.

## Available workflow documents

- ``design-human-cre.md`` — human CRE design workflow using Census,
  gReLU models, known-CRE annotations, and AAVS1 reporting.
- ``design-mouse-cre.md`` — mouse CRE design workflow using Census,
  Borzoi, known-CRE annotations, and Rosa26 reporting.
- ``model-selection-mammalian.md`` — decision tree for Borzoi vs CATlas
  vs MPRA-Gosai vs human Decima.

## Current tool surface

The SDK wrappers live under ``agenticcre.sdk.tools.mammalian_tools``:

- ``mammalian_predict``
- ``mammalian_optimize``
- ``mammalian_known_cres``
- ``mammalian_list_celltypes``

`src/agenticcre/mcp/mammalian_server.py` serves these four tools (`mammalian_predict`, `mammalian_optimize`, `mammalian_list_celltypes`, `mammalian_known_cres`).
These docs are workflow guidance for developers and reviewers, not prompt text
loaded into an active agent.

## Guardrails

- Only human and mouse are in scope.
- Human Decima is prediction-only in v1 and requires ``gReLu-decima-hf``.
- Mouse Decima is out of scope; use Borzoi for mouse.
- CATlas and MPRA-Gosai are human-only.
- Borzoi requires a full 524 kb context sequence; do not pass bare 200 bp
  elements to Borzoi prediction/optimization.
