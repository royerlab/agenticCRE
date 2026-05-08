---
model: grelu-borzoi
title: gReLU Borzoi (human / mouse, broad regulatory)
status: production
organism: [human, mouse]
genome: [hg38, mm10]
loaded_when: ai-ml-scientist consults model-selection/SKILL.md and selects model="borzoi" — the default for human cell types and the only mouse option
spec_anchors:
  - src/agenticcre/sdk/tools/grelu_tools.py  # Python wrapper
  - docs/reference/grelu-doc.md  # gReLU integration reference
  - src/agenticcre/sdk/prompts.py::REGULATORY_DESIGN_KNOWLEDGE  # M1-domain canonical knowledge
---

# gReLU Borzoi — broad-coverage regulatory predictor (human + mouse)

The default sequence-to-function model for human cell types in
AgenticCRE, and the **only** option for mouse. Borzoi is a long-context
regulatory model (524 kb input window) trained on a broad range of
assays.

## What this model does

Predicts per-track activity for 524 kb of genomic context. Output is
a vector over the model's full track set — RNA-seq, ATAC, CAGE, ChIP,
DNase. The 200 bp designed element sits at the center of a 524 kb
window with genomic flanks from a safe-harbor insertion site.

| Variant | Tracks | Notes |
|---|---|---|
| Human Borzoi (`organism="human"`) | 7,611 | Broadest celltype coverage. Includes RNA-seq, ATAC, CAGE, ChIP, DNase across many tissues and cell types. |
| Mouse Borzoi (`organism="mouse"`) | 2,608 | Mouse-only assays. Smaller track set; coverage thinner than human. |

## Inputs

| Field | Default | Notes |
|---|---|---|
| `sequence` | required | **524 kb genomic context** with the 200 bp designed element wrapped in safe-harbor flanks. Use the construct registry to build this. |
| `organism` | `"human"` | `"human"` or `"mouse"`. |
| `model` | `"borzoi"` | Other gReLU sub-models: `"catlas"`, `"mpra-gosai"`. |
| `celltypes` | None | Optional list of celltype names (substring-matched against the tasks DataFrame) or integer track indices. If None, only summary stats. |
| `aggregate_length` | `"sum"` | How to collapse the per-position track to one number per track — `"sum"`, `"mean"`, or `"max"`. |

The insertion-site requirement is **load-bearing**. Without 524 kb of
flanking genomic context, Borzoi predictions are unreliable. The
construct registry provides:
- `AAVS1_human` (chr19 PPP1R12C intron 1 safe harbor) — for human.
- `Rosa26_mouse` (chr6 Gt(ROSA)26Sor safe harbor) — for mouse.

## Outputs

| Field | Type | Notes |
|---|---|---|
| `summary` | dict | `{mean, max, min, std}` across all tracks. Useful sanity check. |
| `filtered` | dict | Per-track activity for any celltypes you queried. Only present if `celltypes` was specified. |
| `total_tracks` | int | Number of tracks in the model (7611 human / 2608 mouse). |

Units: model-trained activations on the assay's natural scale (CAGE
counts, ATAC peak heights, etc.). Comparable across designs in the
same model; not comparable to Decima or MPRA-Gosai outputs.

## Default parameters for ISM (`grelu_optimize`)

| Parameter | Default | Notes |
|---|---|---|
| `max_iterations` | 100 | Same convention as Decima. |
| `objective` | `"log_gap"` | gReLU's `Specificity` transform. Subtraction-based; off_aggfunc=max. |
| `element_length` | 200 | The window ISM is allowed to mutate, embedded in the 524 kb input. |
| `element_window` | None | Explicit `[start, end]` positions to mutate. Overrides `element_length` when given. |
| `batch_size` | 64 | gReLU default; tuned for H200. |
| `num_workers` | 2 | Parallel data loading. |

Wall time on H200: ~30-40 minutes for 100 iterations on Borzoi (a bit
slower than Decima due to the 524 kb context window).

## Tool integration

```python
from agenticcre.sdk.tools.grelu_tools import grelu_predict, grelu_optimize, grelu_list_celltypes

# Forward inference (after wrapping in safe-harbor flanks)
result = grelu_predict(
    sequence=full_524kb_sequence,           # NOT just the 200bp!
    organism="human",
    model="borzoi",
    celltypes=["hepatocyte", "liver"],      # substring match
)

# List available celltypes/tracks
tracks = grelu_list_celltypes(
    organism="human",
    model="borzoi",
    contains="hepato",                       # filter
)

# ISM design
result = grelu_optimize(
    target_celltype="hepatocyte",            # or list, or integer indices
    organism="human",
    model="borzoi",
    start_sequence=None,                     # random if None; or pre-wrapped
    max_iterations=100,
    objective="log_gap",
)
```

Post PR-C (model-agnostic names), prefer:

```python
predict_activity(sequence=..., model="grelu-borzoi", organism="human", insertion_site="AAVS1_human")
optimize_sequence(target_celltype=..., model="grelu-borzoi", organism="human", insertion_site="AAVS1_human", objective_mode="log_gap")
```

## Insertion sites

| Insertion site | Organism | Coordinates | Use when |
|---|---|---|---|
| `AAVS1_human` | human | chr19 PPP1R12C intron 1 | Default for human Borzoi designs; safe-harbor knock-in locus. |
| `Rosa26_mouse` | mouse | chr6 Gt(ROSA)26Sor | Default for mouse Borzoi designs; safe-harbor knock-in locus. |

If the user wants a non-safe-harbor insertion (e.g., a specific genomic
locus they're targeting), **escalate to the orchestrator** — Borzoi's
predictions depend on flanking context, so this is a design-affecting
choice.

## Known limits and quirks

- **524 kb input is mandatory.** A common failure mode is passing the
  200 bp element directly to `grelu_predict(model="borzoi")`. The tool
  layer does not auto-wrap; the user (you) must build the full input
  via the construct registry.
- **Mouse track coverage is sparse for some celltypes.** ~2,608 tracks
  for mouse vs ~7,611 for human. If the user asks for a mouse celltype
  that has fewer than ~3 tracks in the gReLU tasks DataFrame, predictions
  will be noisy. Run `grelu_list_celltypes(organism="mouse",
  contains="...")` first; if results are sparse, flag it.
- **Cross-celltype off-target check is broad.** Because Borzoi covers
  thousands of tracks, a "specific" design has many potential
  off-targets. Setting `off_target_celltypes` explicitly (rather than
  the default "all non-target") is often the right move for tighter
  specificity — but adds judgment about which off-targets matter.
- **No mouse equivalent of CATlas or MPRA-Gosai.** If the user wants
  mouse chromatin or MPRA-style design, Borzoi-mouse's ATAC or CAGE
  tracks are the closest substitute. Surface this in your reasoning.
- **Borzoi predictions are slower than Decima.** ~30-40 min ISM vs
  Decima's ~30 min, due to the larger context window. Plan SLURM time
  accordingly.

## Worked invocation — human hepatocyte enhancer at AAVS1

```python
# Step 1 - find the right tracks
tracks = grelu_list_celltypes(
    organism="human",
    model="borzoi",
    contains="hepatocyte",
)
# Inspect tracks["tracks"] to pick celltype names

# Step 2 - wrap a 200bp candidate in AAVS1 flanks (construct registry handles this)
from agenticcre.construct import build_construct
construct = build_construct(
    fp_name="EBFP",
    insertion_site="AAVS1_human",
    include_utr=True,
)
# construct.full_sequence is now the 524kb input

# Step 3 - run ISM
result = grelu_optimize(
    target_celltype=["hepatocyte_track_label_1", "hepatocyte_track_label_2"],
    organism="human",
    model="borzoi",
    start_sequence=construct.full_sequence,
    max_iterations=100,
    objective="log_gap",
)
```

## When NOT to use Borzoi

- **Designing for K562 / HepG2 / SKNSH MPRA log2FC.** Use
  `model="mpra-gosai"` instead — directly works on 200 bp, faster
  iteration, MPRA-trained.
- **Designing for binary chromatin accessibility (ATAC).** Use
  `model="catlas"` — direct 200 bp input, 204 cell types, optimized
  for ATAC-style readout.
- **Designing for zebrafish.** Use Decima (DanioDecima checkpoint).
  Borzoi has no zebrafish coverage.

## References

- gReLU package: `https://github.com/Genentech/gReLU`.
- Borzoi paper: Linder et al., 2024.
- AgenticCRE integration reference: `docs/reference/grelu-doc.md`.
- Smoke test plan: `docs/reference/grelu-smoke-test-plan.md`.
- Insertion site catalog: `CLAUDE.md` Construct Registry section.
