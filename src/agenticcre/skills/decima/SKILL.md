---
role: ai-ml-scientist-agent
loaded_when: "ai-ml-scientist-agent picks model='decima' for predict_activity / optimize_sequence (zebrafish default)"
status: production
spec_anchors:
  - DECISIONS.md D-1 (model-agnostic dispatchers; Decima is the default for zebrafish)
---

# decima — SKILL

Decima is the **default predictor for zebrafish design**. It is a
deep-learning model trained on the Zebrahub multiome to predict per-cell-type
× per-timepoint expression for a 200 bp regulatory element embedded in
a 524 kb genomic context window.

The active checkpoint for this project is **DanioDecima** — a
zebrafish-specific training of the Decima architecture maintained at
``/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/...``
(see ``daniodecima/SKILL.md`` for checkpoint provenance and the exact
artifact path).

## Inputs

- **Sequence length:** 200 bp design slot, embedded in a 524 kb genomic
  context window. The ``predict_activity`` and ``optimize_sequence``
  tools handle the embedding via the construct registry; the agent
  passes a bare 200 bp string.
- **Organism:** zebrafish only. For human / mouse, use ``grelu-borzoi``,
  ``grelu-catlas``, or ``grelu-mpra-gosai``.
- **Cargo / construct (default updated 2026-07-03):** the default models the
  real wet-lab reporter — the enhancer is optimized **upstream of a mouse
  β-globin minimal promoter** (which is the TSS) driving **mNeonGreen + SV40
  polyA**, integrated at **pIGLET14a** (chr14:32826253, φC31 attP). ISM mutates
  **only the enhancer**; the minimal promoter + reporter are fixed context. Per
  ``configs/constructs.yaml``, pIGLET24b (chr24:26386749) is the alternate
  safe-harbor site; cross-locus transfer is **not** reliable — optimize at the
  intended insertion site. Reproduce the legacy chr4/EBFP-at-TSS model with
  ``decima_optimize(insertion_site='MHB_default', legacy_scaffold=True)``.
- **Cell type names:** must match ``decima_list_celltypes()``
  canonical taxonomy (304 celltype × timepoint pairs derived from
  Zebrahub). Names that don't round-trip through ``filter_celltypes``
  are unusable.

## Outputs

- **Per-celltype × timepoint expression** — vector of length 304
  (number of celltype × timepoint cells in the Zebrahub atlas at the
  current checkpoint).
- **Interpretation:** higher value ⇒ higher predicted RNA expression
  for that cell type at that timepoint. The composite metrics the
  agent reports:
  - ``target_mean`` — mean predicted expression in target celltypes
    (per ``filter_celltypes``).
  - ``background_mean`` — mean over all non-target celltypes.
  - ``log_gap = log(target_mean / background_mean)`` — the canonical
    specificity score for lightsheet imaging / transgenic reporters.
  - ``most_active_celltype`` — argmax over the 304-vector.

## Default parameters

| Parameter | Default | Notes |
|---|---|---|
| ``max_iterations`` (ISM) | 100 | 25 = quick screen; 200 = thorough. AutoDesign V3-V9 used 100. |
| ``epsilon`` (log_gap) | 0.01 | ε=0.1 plateaus ~5x lower than ε=0.01 at the same seed (V3 benchmark). |
| ``batch_size`` (forward) | 1 | Decima's tokenizer is non-trivial; ``predict_activity_batch`` (V9) batches 32 sequences for SA / SHC. |
| ``conda env`` | ``gReLu`` | Required for HuggingFace zoo + DanioDecima; do NOT pip install ``decima`` package (pins gReLU ≤ 1.0.10 and breaks zoo loading). |
| ``GPU memory`` | ~16 GB for forward; ~24 GB for ISM 100-step batch | H200 / A100 sufficient. |

## Tool integration

Decima is dispatched via the model-agnostic MCP tools:

- ``mcp__prediction__predict_activity(model="decima", sequence=..., target_celltype=...)``
- ``mcp__prediction__filter_celltypes(model="decima", target_celltype=...)``
- ``mcp__prediction__list_celltypes(model="decima")``
- ``mcp__optimization__optimize_sequence(model="decima", target_celltype=..., objective="log_gap", max_iterations=100, ...)``

Legacy aliases (``decima_predict``, ``decima_optimize``,
``decima_filter_tasks``, ``decima_list_celltypes``) emit
``DeprecationWarning`` and remain functional for one release per the
PR-C migration plan (D-1).

For multi-seed ISM use ``decima_optimize_seeds`` /
``decima_optimize_seeds_wait`` (these are intentionally outside the
standard SLURM dispatch — they manage their own SLURM submission).

## Trade-offs

| When to pick Decima | When to pick something else |
|---|---|
| Zebrafish target | Use Decima (only zebrafish model integrated). |
| Human / mouse | Switch to gReLU family. |
| Need 304 × timepoint resolution | Decima is the only model with this granularity. |
| Need short context (< 1 kb) | Decima's 524 kb window is unavoidable; CATlas (~1 kb output bins) is human-only. |
| Need fast forward inference (~50 ms) | Decima's per-call cost is ~50 s unbatched; use ``predict_activity_batch`` for SA / SHC. |

## Known failure modes

- **Cross-locus transfer fails.** Optimizing at chr4 then transferring
  to pIGLET14a yields ~54% identity (near random) and locus-specific
  rankings (Spearman ρ ≈ 0). Always optimize at the intended insertion
  site.
- **ATAC accessibility ≠ Decima expression.** Top ATAC peaks for MHB
  show NEGATIVE Decima log-gap (peak-seed-analysis.md). Don't use
  ATAC seeds as a shortcut to skip ISM.
- **524 kb context dilutes signal.** A 200 bp element is 0.04% of the
  input window; minor non-design context shifts can move predictions.
  Always re-predict on the final ISM sequence (the comp-biologist's
  Step 3) rather than trust the trajectory CSV's last row.

## Citation

> Lal, A., Garfield, D., Biancalani, T., Eraslan, G., et al. *"Decima:
> a deep-learning framework for cell-type-resolved gene expression
> prediction."* (2024). Project checkpoint: DanioDecima, trained on
> Zebrahub multiome. Lab artifact path:
> ``/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/``.

---

> **Anti-recipe disclaimer (M1-domain contract).** Defaults above
> reflect the V3-V9 AutoDesign benchmark and PR #110 Pareto-master
> analysis. They are guidance, not a recipe — deviate when the design
> constraint warrants (e.g. cross-species ablation, longer ISM for
> hard-to-design tissues) and document the deviation in
> ``MLPredictionReport.notes``.
