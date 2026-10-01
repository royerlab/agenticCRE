---
role: ai-ml-scientist-agent
loaded_when: "ai-ml-scientist-agent picks model='grelu-catlas' for human chromatin accessibility (ATAC) design"
status: production
spec_anchors:
  - DECISIONS.md D-1 (gReLU is a family; the prefix is required)
---

# grelu-catlas — SKILL

gReLU's wrapper around the **CATlas** model — a human-only chromatin
accessibility predictor trained on the CATlas pan-tissue ATAC corpus.
Use when the design objective is **chromatin accessibility specificity**
rather than RNA expression specificity.

## Inputs

- **Sequence length:** ~1 kb design slot (CATlas's native input
  resolution; shorter than Borzoi). For 200 bp design elements, the
  flanking is shorter than for Borzoi — the construct registry
  handles this.
- **Organism:** **human only**. There is no CATlas mouse / zebrafish
  variant integrated. For mouse ATAC, fall back to ``grelu-borzoi``
  with an ATAC-track filter. For zebrafish ATAC, use the Zebrahub
  multiome ATAC peaks directly (``atac_peaks_near_tss``) — accessibility
  prediction is not the active project workflow.
- **Cell-type / track names:** 204 ATAC tracks across the CATlas pan-
  tissue corpus. ``list_celltypes(model="grelu-catlas")`` returns the
  taxonomy.

## Outputs

- **204 ATAC tracks** — one signal per cell type at ~1 kb output bin
  resolution.
- **Composite metrics:**
  - ``target_mean`` — mean accessibility in target cell types.
  - ``background_mean`` — optimizer uses the maximum non-target accessibility.
  - ``difference`` — target mean minus maximum off-target accessibility.
- **Interpretation caveat:** accessibility ≠ expression. A sequence
  that scores high accessibility in target cell types may not drive
  cell-type-specific transcription. Pair with ``grelu-borzoi`` RNA
  prediction in the comp-biologist's off-target audit if expression
  is the downstream readout.

Legacy `objective="log_gap"` is a deprecated alias for the same native-output
`difference`; preserve the returned objective provenance rather than calling it
a logarithmic ratio. Zebrafish Decima's `log_gap` is a different objective.

## Default parameters

| Parameter | Default | Notes |
|---|---|---|
| ``flank_construct`` | ``AAVS1_human`` | Same hg38 chr19 site as gReLU-Borzoi default. |
| ``max_iterations`` (ISM) | 100 | Same convergence heuristic. |
| ``objective`` | ``difference`` | Native-output target mean minus maximum off-target; no extra logarithm. |
| ``conda env`` | ``gReLu`` | — |
| ``GPU memory`` | ~12 GB forward | Smaller than Borzoi (~24 GB) — A40 sufficient. |

## Tool integration

Dispatched via:

- ``mcp__prediction__predict_activity(model="grelu-catlas", ...)``
- ``mcp__prediction__filter_celltypes(model="grelu-catlas", ...)``
- ``mcp__prediction__list_celltypes(model="grelu-catlas")``
- ``mcp__optimization__optimize_sequence(model="grelu-catlas", ...)``

## Trade-offs

| When to pick gReLU-CATlas | When to pick something else |
|---|---|
| Human ATAC accessibility design | Use this. |
| Need 204 ATAC track resolution | CATlas is the only model with this granularity. |
| Need joint RNA + ATAC prediction | Switch to ``grelu-borzoi`` (which has both families). |
| Mouse ATAC | ``grelu-borzoi`` with ATAC filter. |
| Zebrafish ATAC | Use Zebrahub ATAC peaks via discovery server tools. |

## Known failure modes

- **Accessibility ≠ expression.** A sequence with cell-type-specific
  accessibility may bind chromatin remodelers without driving
  transcription. Validate with an expression model in the comp-
  biologist Step 3 if expression is the downstream readout.
- **Pan-tissue corpus bias.** Cell types over-represented in CATlas
  (immune, brain) have more accurate predictions than under-represented
  ones. Check track count per cell type before trusting fine-grained
  specificity scores.
- **Output bin resolution.** ~1 kb bins mean the model assigns
  accessibility to a 1 kb region around the insertion site, not to
  the 200 bp element directly. Adjacent regulatory elements within
  the 1 kb window contribute to the score.

## Citation

> Zhang, K., Hocker, J.D., Miller, M., et al. *"A single-cell atlas of
> chromatin accessibility in the human genome."* Cell (2021).
> CATlas data: https://catlas.org. gReLU wrapper:
> https://genentech.github.io/gReLU/.

---

> **Anti-recipe disclaimer (M1-domain contract).** Accessibility
> predictions are necessary but not sufficient for transcriptional
> design. Cross-validate with an expression model when expression is
> the experimental readout.
