---
model: grelu-catlas
title: gReLU ATAC-CATlas (human, chromatin accessibility)
status: production
organism: human
genome: hg38
loaded_when: ai-ml-scientist consults model-selection/SKILL.md and selects model="catlas" — when the user wants open-chromatin / ATAC accessibility readout
spec_anchors:
  - src/agenticcre/sdk/tools/grelu_tools.py
  - docs/reference/grelu-doc.md
---

# gReLU ATAC-CATlas — chromatin accessibility predictor (human)

A focused gReLU sub-model: predicts binary ATAC accessibility across
204 human cell types, taking a 200 bp element directly. **Human-only.**

## What this model does

Predicts whether a 200 bp DNA sequence drives open chromatin in each
of 204 cell types. Output is per-celltype accessibility — useful when
the user's design goal is "this should be ATAC-accessible in cell type
X" rather than "this should drive RNA expression in cell type X."

This complements Borzoi (which predicts broad regulatory activity
including RNA) and MPRA-Gosai (which predicts MPRA log2FC). CATlas
is the right pick when the readout is chromatin state, not
transcriptional output.

## Inputs

| Field | Default | Notes |
|---|---|---|
| `sequence` | required | **200 bp element directly.** No insertion-site wrapping needed. |
| `organism` | `"human"` | Human-only. The tool layer rejects `organism="mouse"`. |
| `model` | `"catlas"` | |
| `celltypes` | None | Optional substring-match list against the 204 cell types in CATlas. |
| `aggregate_length` | `"sum"` | Aggregation for length axis. |

CATlas uses a much shorter context than Borzoi (~1 kb effective
window vs Borzoi's 524 kb), so the 200 bp element provides enough
information directly. **No genomic flanks required.**

## Outputs

| Field | Type | Notes |
|---|---|---|
| `summary` | dict | `{mean, max, min, std}` across all 204 tracks. |
| `filtered` | dict | Per-celltype accessibility scores for queried celltypes. |
| `total_tracks` | int | 204. |

Units: ATAC peak signal scaled to a binary-ish accessibility score.
Comparable across designs in CATlas; not comparable to Borzoi RNA or
MPRA-Gosai log2FC.

## Default parameters for ISM (`grelu_optimize`)

| Parameter | Default | Notes |
|---|---|---|
| `max_iterations` | 100 | Same as Decima / Borzoi. |
| `objective` | `"log_gap"` | gReLU's `Specificity` transform. |
| `element_length` | 200 | Direct element. |

ISM runs faster than Borzoi because the input window is much
smaller — wall time on H200 ~15-20 min for 100 iterations.

## Tool integration

```python
from agenticcre.sdk.tools.grelu_tools import grelu_predict, grelu_optimize, grelu_list_celltypes

# Forward inference - 200bp directly, no wrapping
result = grelu_predict(
    sequence=designed_element_200bp,
    organism="human",
    model="catlas",
    celltypes=["GM12878", "K562"],          # substring match
)

# ISM
result = grelu_optimize(
    target_celltype="GM12878",
    organism="human",
    model="catlas",
    max_iterations=100,
    objective="log_gap",
)
```

Post PR-C:

```python
predict_activity(sequence=..., model="grelu-catlas", organism="human")
optimize_sequence(target_celltype=..., model="grelu-catlas", organism="human", objective_mode="log_gap")
```

## Insertion sites

CATlas operates on the 200 bp element directly, so the insertion-site
choice does NOT affect predictions in this model. However, if the
user's downstream construct will be inserted at a specific safe-harbor
locus (AAVS1 etc.), record this in the `MLPredictionReport` for the
comp-biologist's downstream analysis — they may want to consider
locus-specific chromatin context separately from CATlas.

## Known limits and quirks

- **Human-only.** Mouse is NOT supported. The tool layer rejects
  `organism="mouse"` for `model="catlas"`. If the user asks for mouse
  ATAC-equivalent, the workaround is gReLU Borzoi-mouse's ATAC tracks
  via `grelu_list_celltypes(organism="mouse", model="borzoi",
  assay="ATAC")`.
- **204 cell types is broad but not complete.** Some specific subtypes
  may be absent. Always run `grelu_list_celltypes(model="catlas",
  contains="...")` first to confirm coverage.
- **Binary-ish output, not continuous expression.** A high CATlas score
  means "likely accessible chromatin," not "high transcription." If the
  user actually wants expression, Borzoi (RNA tracks) is the right
  pick.
- **Cross-celltype off-target check is comparatively easy.** Only 204
  cell types — much smaller search space than Borzoi's 7,611 tracks.
  Default `off_target_celltypes` (all non-target) is reasonable.

## Worked invocation — design for GM12878 accessibility

```python
# Step 1 - confirm GM12878 is in the model
tracks = grelu_list_celltypes(
    organism="human",
    model="catlas",
    contains="GM12878",
)
# tracks["tracks"] should include the GM12878 entry

# Step 2 - run ISM directly (no wrapping)
result = grelu_optimize(
    target_celltype="GM12878",
    organism="human",
    model="catlas",
    start_sequence=None,                     # random 200bp init
    max_iterations=100,
    objective="log_gap",
)
# result["best_sequence"] -> 200bp string with maximized GM12878-specific accessibility
```

## When NOT to use CATlas

- **Designing for transcriptional output (RNA expression).** Use
  Borzoi (`model="borzoi"`) — it has RNA tracks; CATlas only has
  ATAC.
- **Designing for K562 / HepG2 / SKNSH MPRA.** Use MPRA-Gosai
  (`model="mpra-gosai"`) — purpose-built for those three lines.
- **Designing for mouse.** Not supported. Use Borzoi-mouse's ATAC
  tracks instead.
- **Designing for zebrafish.** Use Decima.

## References

- gReLU package: `https://github.com/Genentech/gReLU`.
- ATAC-CATlas paper: Zhang et al. (the underlying chromatin atlas).
- AgenticCRE integration reference: `docs/reference/grelu-doc.md`.
