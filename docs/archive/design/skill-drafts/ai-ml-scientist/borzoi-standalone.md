---
model: borzoi-standalone
title: Borzoi (standalone, beyond gReLU's wrapper)
status: not-yet-integrated
organism: [human, mouse]
genome: [hg38, mm10]
paper: Linder et al. (2024). Predicting RNA-seq coverage from DNA sequence as a unifying model of gene regulation
substitute: ai-ml-scientist/grelu-borzoi.md  # use the gReLU wrapper instead
spec_anchors:
  - docs/design/role-based-agent-refactor-DECISIONS.md  # D-3 (stub Skills with full structure)
---

# Borzoi (standalone) — NOT YET INTEGRATED

> **Status: not-yet-integrated.** This Skill is a placeholder /
> integration blueprint per D-3. The agent must NOT attempt to call
> Borzoi standalone tools — they don't exist. **Use
> `ai-ml-scientist/grelu-borzoi/SKILL.md` instead** — that wrapper
> covers Borzoi's functionality through gReLU's API.

## What this model would predict (if integrated)

The full Borzoi architecture (Linder et al., 2024) predicts RNA-seq
coverage from DNA sequence. Output is per-position coverage tracks
across thousands of (assay, celltype, condition) combinations.

Borzoi is the underlying architecture that powers gReLU's
`model="borzoi"`. The "standalone" version would be a direct
PyTorch wrapper without the gReLU layer — useful for:

- Custom training / fine-tuning beyond what gReLU supports.
- Direct access to per-position predictions (gReLU aggregates by
  default).
- Integration with non-gReLU pipelines (e.g., upstream feature
  extraction for a downstream model).

## Why it's not yet integrated

- gReLU's `model="borzoi"` wrapper covers >95% of use cases for
  AgenticCRE designs. The standalone version adds complexity without
  clear payoff for the v1 paper.
- Custom fine-tuning is a separate workstream (cf. DanioDecima for
  zebrafish — that was a custom Borzoi-derived model trained outside
  gReLU).
- A standalone integration would duplicate gReLU's track
  registration and tasks DataFrame — maintenance burden.

## Inputs (TODO when integrated)

| Field | Default | Notes |
|---|---|---|
| `sequence` | TBD | Likely 524 kb (matches gReLU Borzoi). |
| `organism` | TBD | Likely human + mouse. |
| Other parameters | TBD | Track-set selection, output aggregation, etc. |

## Outputs (TODO when integrated)

| Field | Type | Notes |
|---|---|---|
| Per-position predictions | `numpy array` | Matrix of (positions × tracks). |
| Aggregated per-track | `numpy array (n_tracks,)` | Optional summary. |
| Tracks metadata | `pandas DataFrame` | TBD — likely subset of gReLU's tasks. |

## Tool integration (when ready)

```python
# Hypothetical post-integration API (NOT IMPLEMENTED):
from agenticcre.sdk.tools.borzoi_tools import borzoi_predict, borzoi_optimize
# OR via the model-agnostic dispatcher:
# predict_activity(sequence=..., model="borzoi-standalone", ...)
```

For now, `predict_activity(model="borzoi-standalone", ...)` would
raise `NotImplementedError`. The agent should fall back to
`grelu-borzoi`.

## When Borzoi standalone would be the right pick (post-integration)

- Custom track sets not in gReLU's wrapper.
- Per-position analyses (gReLU's default aggregation discards
  position).
- Direct PyTorch ops (gradients, activation extraction).
- Cross-checking gReLU's wrapper against the underlying model.

For all general regulatory-design use cases, gReLU's wrapper is
sufficient.

## Substitute until integrated

**Use `ai-ml-scientist/grelu-borzoi/SKILL.md`.** The gReLU wrapper
exposes Borzoi's predictions for human (7611 tracks) and mouse (2608
tracks). For 99% of design tasks, this is what you want.

## References

- Linder et al. (2024). "Predicting RNA-seq coverage from DNA
  sequence as a unifying model of gene regulation." *bioRxiv* /
  forthcoming.
- gReLU integration: `ai-ml-scientist/grelu-borzoi.md`.
- Decision tree: `model-selection/SKILL.md` ("Future model
  integrations" section).
