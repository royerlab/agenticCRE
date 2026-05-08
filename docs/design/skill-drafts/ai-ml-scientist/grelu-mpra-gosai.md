---
model: grelu-mpra-gosai
title: gReLU MPRA-Gosai (human, K562 / HepG2 / SKNSH)
status: production
organism: human
genome: hg38
loaded_when: ai-ml-scientist consults model-selection/SKILL.md and selects model="mpra-gosai" — when the user wants MPRA log2FC for K562 / HepG2 / SKNSH (replaces deprecated CODA/Malinois)
spec_anchors:
  - src/agenticcre/sdk/tools/grelu_tools.py
  - docs/reference/grelu-doc.md
  - src/agenticcre/sdk/tools/coda_tools.py  # DEPRECATED 2026-04-23 — replaced by this Skill
---

# gReLU MPRA-Gosai — MPRA log2FC predictor (human K562 / HepG2 / SKNSH)

A focused gReLU sub-model for the three cell lines used in the Gosai
et al. (2024) MPRA: K562 (erythroleukemia), HepG2 (liver), SKNSH
(neural). **Replaces the deprecated CODA / Malinois tools** — same
training data, integrated through the unified gReLU API.

## What this model does

Predicts MPRA log2 fold-change for a 200 bp regulatory element in three
human cell lines. Output is a 3-vector — one log2FC per cell line.

This is the **right pick** when the user's design is destined for an
MPRA experiment and they specifically named K562, HepG2, or SKNSH.
For other human cell types or other readouts, see Borzoi or CATlas.

## Inputs

| Field | Default | Notes |
|---|---|---|
| `sequence` | required | **200 bp element directly.** No insertion-site wrapping. |
| `organism` | `"human"` | Human-only. Tool layer rejects `organism="mouse"`. |
| `model` | `"mpra-gosai"` | |
| `celltypes` | None | Optional list — but only 3 valid: `"K562"`, `"HepG2"`, `"SKNSH"`. |
| `aggregate_length` | `"sum"` | Aggregation for length axis. |

## Outputs

| Field | Type | Notes |
|---|---|---|
| `summary` | dict | `{mean, max, min, std}` across the 3 tracks. |
| `filtered` | dict | Per-celltype log2FC for queried celltypes. |
| `total_tracks` | int | 3. |

Units: MPRA log2FC (log fold-change vs background MPRA library).
Comparable across designs in MPRA-Gosai; not comparable to Borzoi RNA
or CATlas ATAC.

## Default parameters for ISM (`grelu_optimize`)

| Parameter | Default | Notes |
|---|---|---|
| `max_iterations` | 100 | Same convention. |
| `objective` | `"log_gap"` | gReLU's `Specificity` transform. |
| `element_length` | 200 | Direct element. |

ISM is **fast** for this model — 200 bp input + 3-track output means
each iteration is cheap. Wall time on H200 ~10-15 min for 100
iterations.

## Tool integration

```python
from agenticcre.sdk.tools.grelu_tools import grelu_predict, grelu_optimize, grelu_list_celltypes

# Forward inference - 200bp directly
result = grelu_predict(
    sequence=designed_element_200bp,
    organism="human",
    model="mpra-gosai",
    celltypes=["HepG2"],                     # or ["K562"] or ["SKNSH"]
)

# List celltypes (always returns 3)
tracks = grelu_list_celltypes(
    organism="human",
    model="mpra-gosai",
)

# ISM
result = grelu_optimize(
    target_celltype="HepG2",
    organism="human",
    model="mpra-gosai",
    max_iterations=100,
    objective="log_gap",
)
```

Post PR-C:

```python
predict_activity(sequence=..., model="grelu-mpra-gosai", organism="human")
optimize_sequence(target_celltype=..., model="grelu-mpra-gosai", organism="human", objective_mode="log_gap")
```

## CODA / Malinois deprecation

Pre-2026-04-23, this functionality lived in `src/agenticcre/sdk/tools/coda_tools.py`.
That module is **deprecated and not registered** in the MCP servers.
The legacy function names emit `DeprecationWarning` post PR-C:

| Legacy | Replacement |
|---|---|
| `coda_predict(sequence, ...)` | `grelu_predict(sequence, model="mpra-gosai", organism="human", ...)` |
| `coda_optimize(target_celltype, ...)` | `grelu_optimize(target_celltype, model="mpra-gosai", organism="human", ...)` |
| `coda_list_celltypes()` | `grelu_list_celltypes(model="mpra-gosai", organism="human")` |

If a user (or older script) references `coda_*`, transparently
substitute the gReLU equivalent. The training data is the same; the
implementation is more maintained on the gReLU path.

## Insertion sites

MPRA-Gosai operates on the 200 bp element directly. **Insertion-site
choice does NOT affect predictions** in this model. The MPRA assay
itself doesn't depend on genomic insertion context — it tests the
element in episomal MPRA constructs.

For wet-lab follow-through, the user may still want a safe-harbor
landing pad (`AAVS1_human`); record this in `MLPredictionReport.notes`
but it's a downstream concern.

## Known limits and quirks

- **Human-only, 3 cell types only.** No mouse, no other human cell
  types. If the user wants any other readout, this is the wrong
  model.
- **Smaller training corpus than Borzoi or CATlas.** MPRA assays
  cover specific cell-line x condition combinations; predictions for
  out-of-distribution sequences may be less reliable. The Polygraph
  naturalness check (downstream comp-biologist concern) helps flag
  this.
- **MPRA log2FC is not the same as RNA expression.** A high MPRA
  score for HepG2 means "this element drives reporter activity in
  HepG2 MPRA," not necessarily "this element drives endogenous
  expression in HepG2." Wet-lab interpretation matters.
- **No native MPRA assay for zebrafish.** If the user wants
  zebrafish-equivalent designs, switch to Decima — but warn that
  the readout (RNA expression in scRNA-seq atlas) is different from
  MPRA log2FC.

## Worked invocation — HepG2 specific design

```python
# ISM for HepG2 specificity
result = grelu_optimize(
    target_celltype="HepG2",                 # the target line
    organism="human",
    model="mpra-gosai",
    off_target_celltypes=["K562", "SKNSH"],  # explicit off-targets (the other 2 lines)
    start_sequence=None,                     # random 200bp init
    max_iterations=100,
    objective="log_gap",
    seed=42,                                  # for reproducibility
)
# result["best_sequence"]    -> 200bp string with maximized HepG2 log2FC
# result["target_mean_final"]-> final HepG2 log2FC
# result["background_mean_final"] -> max(K562, SKNSH) log2FC
```

For multi-cell-type designs (e.g., specific to BOTH K562 AND HepG2,
suppressing only SKNSH):

```python
result = grelu_optimize(
    target_celltype=["K562", "HepG2"],       # multiple targets
    organism="human",
    model="mpra-gosai",
    off_target_celltypes=["SKNSH"],
    max_iterations=100,
    objective="log_gap",
)
```

## When NOT to use MPRA-Gosai

- **Designing for any non-K562/HepG2/SKNSH human celltype.** Use
  Borzoi (`model="borzoi"`) — has thousands of human celltypes.
- **Designing for chromatin / ATAC accessibility.** Use CATlas
  (`model="catlas"`).
- **Designing for mouse.** Not supported. The closest mouse equivalent
  doesn't exist in gReLU's zoo; consider whether MPRA is even the
  right assay choice.
- **Designing for zebrafish.** Use Decima.

## References

- Gosai et al. (2024). "Machine-guided design of cell-type-targeting
  cis-regulatory elements." *Nature* 634, 1211-1220. The original
  MPRA dataset that trained both CODA/Malinois and the gReLU
  mpra-gosai sub-model.
- gReLU package: `https://github.com/Genentech/gReLU`.
- AgenticCRE integration reference: `docs/reference/grelu-doc.md`.
- CODA deprecation: `src/agenticcre/sdk/tools/coda_tools.py` header
  (2026-04-23).
