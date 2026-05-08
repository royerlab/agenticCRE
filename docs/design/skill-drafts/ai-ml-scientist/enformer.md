---
model: enformer
title: Enformer (long-context regulatory model)
status: not-yet-integrated
organism: [human, mouse]
genome: [hg38, mm10]
paper: Avsec et al. (2021). Effective gene expression prediction from sequence by integrating long-range interactions
substitute: ai-ml-scientist/grelu-borzoi.md  # use Borzoi (the successor) until Enformer is integrated
spec_anchors:
  - docs/design/role-based-agent-refactor-DECISIONS.md  # D-3 (stub Skills with full structure)
---

# Enformer — NOT YET INTEGRATED

> **Status: not-yet-integrated.** This Skill is a placeholder /
> integration blueprint per D-3. The agent must NOT attempt to call
> Enformer tools — they don't exist. **Use
> `ai-ml-scientist/grelu-borzoi/SKILL.md` instead** — Borzoi is the
> architectural successor to Enformer with broader track coverage.

## What this model would predict (if integrated)

Enformer (Avsec et al., 2021) predicts per-position regulatory tracks
across ~5,000 (assay, celltype, condition) combinations from 196 kb
of DNA context. It was the first long-context model to demonstrate
strong performance on cell-type-specific gene expression prediction.

For AgenticCRE, Enformer would be useful when:

- The user has prior pipelines built on Enformer outputs (cross-paper
  reproducibility).
- The 196 kb context is preferable to Borzoi's 524 kb (some uses
  benefit from tighter context windows).
- The Enformer-specific track set has a celltype not covered by
  Borzoi or gReLU's other models.

## Why it's not yet integrated

- **Borzoi is the successor.** Most use cases that Enformer addresses
  are now better-handled by Borzoi (which has 524 kb context, ~7,611
  human tracks vs Enformer's ~5,000, and is actively maintained
  through gReLU).
- Direct Enformer integration would duplicate gReLU's Borzoi wrapper
  with a strictly older model — low ROI for v1.
- DeepMind's original Enformer release uses TensorFlow 2.x; gReLU is
  PyTorch. An integration would either bring in a TF dependency or
  reimplement Enformer in PyTorch.

## Inputs (TODO when integrated)

| Field | Default | Notes |
|---|---|---|
| `sequence` | TBD | 196 kb input. |
| `organism` | TBD | Human + mouse from the original Enformer release. |
| Other parameters | TBD | TF version, track-set selection, etc. |

## Outputs (TODO when integrated)

| Field | Type | Notes |
|---|---|---|
| Per-position predictions | `numpy array` | (positions × tracks). |
| Tracks metadata | `pandas DataFrame` | TBD — Enformer's original ~5,000 tracks. |

## Tool integration (when ready)

```python
# Hypothetical post-integration API (NOT IMPLEMENTED):
predict_activity(sequence=..., model="enformer", organism="human")
optimize_sequence(target_celltype=..., model="enformer", organism="human")
```

For now, raises `NotImplementedError`.

## When Enformer would be the right pick (post-integration)

- Reproducing prior published analyses that used Enformer.
- Specific celltype that's in Enformer's track set but not in
  Borzoi's. (Rare — Borzoi is a superset for most assays.)
- Cross-validation against Borzoi for high-stakes designs.

For new designs without prior Enformer constraints, Borzoi is the
better pick.

## Substitute until integrated

**Use `ai-ml-scientist/grelu-borzoi/SKILL.md`.** Borzoi's track
coverage is broader and the model is actively maintained. For
zebrafish, Decima.

## References

- Avsec et al. (2021). "Effective gene expression prediction from
  sequence by integrating long-range interactions." *Nature Methods*
  18, 1196-1203.
- Borzoi (the successor): `ai-ml-scientist/grelu-borzoi.md`.
- Decision tree: `model-selection/SKILL.md` ("Future model
  integrations" section).
