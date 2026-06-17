---
model: alphagenome
title: AlphaGenome (genome-scale variant effect predictor)
status: not-yet-integrated
organism: [human, mouse]  # potentially others — TBD
genome: [hg38, mm10]
paper: TBD — DeepMind preprint / forthcoming publication (2024-2025)
substitute: ai-ml-scientist/grelu-borzoi.md  # use Borzoi for cell-type-specific regulatory predictions until AlphaGenome is integrated
spec_anchors:
  - docs/design/role-based-agent-refactor-DECISIONS.md  # D-3 (stub Skills with full structure)
---

# AlphaGenome — NOT YET INTEGRATED

> **Status: not-yet-integrated.** This Skill is a placeholder /
> integration blueprint per D-3. The agent must NOT attempt to call
> AlphaGenome tools — they don't exist. The model is also not yet
> publicly available with a stable API. **Use
> `ai-ml-scientist/grelu-borzoi/SKILL.md` instead** for cell-type-specific
> regulatory predictions.

## What this model would predict (if integrated)

AlphaGenome (DeepMind, 2024-2025) is a genome-scale predictor of
variant effects on regulatory activity, RNA expression, and other
molecular phenotypes. It extends the Enformer / Borzoi family with:

- Genome-scale training (substantially more sequence context than
  Borzoi's 524 kb).
- Cross-tissue and cross-organism generalization.
- Stronger variant-effect predictions (the original use case).

For AgenticCRE designs, AlphaGenome would be useful when:

- The design needs genome-scale context (>>1 Mb) — rare for our 200 bp
  enhancer designs but relevant for some structural-context cases.
- Variant-effect prediction is the goal (e.g., scoring designed
  enhancers against natural variation).
- Cross-organism transfer (predicting an enhancer's effect in a
  species without direct training data).

## Why it's not yet integrated

- **Public API is not stable.** As of mid-2025, AlphaGenome is in
  preprint / limited-access phase. Building a Python wrapper around
  an unstable API would create maintenance burden as the upstream
  changes.
- **Use cases overlap with Borzoi.** For enhancer design at the
  200 bp / 524 kb scale, Borzoi handles the same task. AlphaGenome's
  added value (genome scale, variant effects) is orthogonal to most
  AgenticCRE design tasks.
- **No clear "killer app"** for the AgenticCRE manuscript. Adding
  AlphaGenome would require a use case that's not already covered by
  Decima (zebrafish), Borzoi (human/mouse), CATlas (human ATAC), or
  MPRA-Gosai (human MPRA).

## Inputs (TODO when integrated)

| Field | Default | Notes |
|---|---|---|
| `sequence` | TBD | Genome-scale (>>524 kb). |
| `organism` | TBD | Likely human + mouse + others. |
| `task` | TBD | Variant-effect score? Regulatory activity? Both? |
| Other parameters | TBD | API not yet stable. |

## Outputs (TODO when integrated)

| Field | Type | Notes |
|---|---|---|
| Variant-effect predictions | TBD | Per-variant or per-region. |
| Regulatory tracks | `numpy array` | Comparable to Borzoi but at larger scale. |
| Cross-organism scores | TBD | Optional — depends on API. |

## Tool integration (when ready)

```python
# Hypothetical post-integration API (NOT IMPLEMENTED):
predict_activity(sequence=..., model="alphagenome", task="variant_effect")
optimize_sequence(target_celltype=..., model="alphagenome", organism="human")
```

For now, raises `NotImplementedError`.

## When AlphaGenome would be the right pick (post-integration)

- Variant-effect scoring — explicitly outside Borzoi's primary scope.
- Genome-scale context for designs that need to consider >> 1 Mb of
  surrounding sequence (e.g., chromatin-domain-aware design).
- Cross-organism transfer when training data in the target organism
  is sparse.

For routine cell-type-specific enhancer design, Borzoi or the other
production models are sufficient.

## Substitute until integrated

**Use `ai-ml-scientist/grelu-borzoi/SKILL.md`.** Borzoi covers
human + mouse cell-type-specific predictions. For zebrafish, Decima.

If the user's task specifically requires variant-effect scoring (e.g.,
"how do designed sequences compare to natural variants?"), the answer
right now is "we don't have a great tool for that — Borzoi can score
sequences but it's not optimized for variant-effect prediction."
Surface this honestly to the orchestrator.

## References

- AlphaGenome preprint: TBD when public.
- Borzoi (production substitute): `ai-ml-scientist/grelu-borzoi.md`.
- Decision tree: `model-selection/SKILL.md` ("Future model
  integrations" section).
