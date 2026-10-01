---
role: ai-ml-scientist-agent
loaded_when: "ai-ml-scientist-agent picks model='grelu-borzoi' for human/mouse RNA + multi-track regulatory prediction"
status: production
spec_anchors:
  - DECISIONS.md D-1 (gReLU is a family; the prefix is required)
---

# grelu-borzoi — SKILL

gReLU's wrapper around the **Borzoi** model (Calico's successor to
Enformer) — a multi-task track predictor for human and mouse with a
524 kb context window and 7611 prediction tracks spanning RNA-seq,
CAGE, ATAC, ChIP, DNase, and other regulatory readouts.

This is the **default predictor for human / mouse design** in this
project. For human ATAC-only designs see ``grelu-catlas/SKILL.md``;
for human MPRA designs see ``grelu-mpra-gosai/SKILL.md``.

## Inputs

- **Sequence length:** 200 bp design slot, embedded in a 524 kb
  context window. The element is wrapped in flanking sequence from
  the construct registry (AAVS1 for human, Rosa26 for mouse) before
  the model call. **Bare 200 bp inputs are rejected** by
  ``predict_activity(model="grelu-borzoi")``.
- **Organism:** human (hg38, AAVS1 default flank) or mouse (mm10,
  Rosa26 default flank). Construct registry (PR #90) ships both
  insertion sites with full chromosome / coordinate metadata.
- **Cell-type / track names:** must match gReLU's track index.
  ``list_celltypes(model="grelu-borzoi")`` returns the canonical
  taxonomy.

## Outputs

- **7611 tracks**, each a per-locus signal across the full 524 kb
  receptive field. The relevant slice for design is the central
  bin around the insertion site.
- **Track families** (subsets of the 7611):
  - RNA-seq tracks (CAGE + RNA, ENCODE / FANTOM)
  - DNase / ATAC accessibility tracks
  - ChIP-seq tracks (histone marks + TF binding)
  - 3' / 5' UTR specific tracks (Borzoi-specific addition over Enformer)
- **Composite metrics** the agent reports:
  - ``target_mean`` — mean signal in target tracks (per
    ``filter_celltypes`` track filter).
  - ``background_mean`` — optimizer uses the maximum non-target track within the same
    family (e.g. RNA-vs-RNA, not RNA-vs-ATAC).
  - ``difference = target_mean - max_off_target`` — within-family
    specificity is the meaningful score; cross-family comparisons
    require explicit normalization.

Legacy `objective="log_gap"` is a deprecated alias for the same native-output
`difference`; preserve the returned objective provenance rather than calling it
a logarithmic ratio. Zebrafish Decima's `log_gap` is a different objective.

## Default parameters

| Parameter | Default | Notes |
|---|---|---|
| ``flank_construct`` | ``AAVS1_human`` (hg38 chr19:55,627,143) | mouse: ``Rosa26_mouse`` (mm10 chr6:113,076,028); see ``configs/constructs.yaml``. |
| ``max_iterations`` (ISM) | 100 | Same heuristic as Decima; gReLU's effective receptive field (~196 kb) means a 200 bp ISM step has comparable signal-to-noise. |
| ``objective`` | ``difference`` | Native-output target mean minus maximum off-target; no epsilon. |
| ``conda env`` | ``gReLu`` | gReLU's HuggingFace zoo loads the Borzoi weights on first call. |
| ``GPU memory`` | ~24 GB forward | H200 / A100 sufficient; A40 is tight. |

## Tool integration

Borzoi is dispatched via the model-agnostic MCP tools:

- ``mcp__prediction__predict_activity(model="grelu-borzoi", sequence=..., target_celltype=...)``
- ``mcp__prediction__filter_celltypes(model="grelu-borzoi", target_celltype=...)``
- ``mcp__prediction__list_celltypes(model="grelu-borzoi")``
- ``mcp__optimization__optimize_sequence(model="grelu-borzoi", target_celltype=..., objective="difference", max_iterations=100, ...)``

Legacy ``grelu_predict`` / ``grelu_optimize`` aliases are retained for
backward compat per PR-C migration; they emit ``DeprecationWarning``.

## Trade-offs

| When to pick gReLU-Borzoi | When to pick something else |
|---|---|
| Human / mouse general-purpose design | Use this. |
| Need RNA + ATAC + ChIP joint prediction | Borzoi covers all three families. |
| Pure ATAC accessibility (human only) | Switch to ``grelu-catlas`` (~1 kb output, ATAC-specific). |
| K562 / HepG2 / SKNSH MPRA | Switch to ``grelu-mpra-gosai`` (200 bp native window, MPRA-trained). |
| Need per-celltype × timepoint resolution | Borzoi has tracks per cell line / tissue but NOT zebrafish-style developmental timepoints. Use Decima for zebrafish. |

## Known failure modes

- **Bare 200 bp inputs are rejected.** The construct registry
  (``build_construct``) is mandatory. The ``predict_activity`` call
  raises a clear error when the input is unflanked.
- **Cross-family score comparisons are misleading.** Comparing a 200 bp
  optimization against an RNA target to ATAC track means is not a
  meaningful specificity score. Stick to within-family comparisons
  (filter_celltypes restricted to one family).
- **Track naming drift.** gReLU's HuggingFace zoo updates may rename
  or reindex tracks. Always re-fetch ``list_celltypes`` for a session
  rather than caching names across runs.
- **Effective receptive field.** Borzoi's nominal context is 524 kb
  but the effective receptive field is ~196 kb. Insertions outside
  this window contribute weakly to predictions.

## Citation

> Linder, J., Srivastava, D., Yuan, H., Agarwal, V., Kelley, D.R.
> *"Predicting RNA-seq coverage from DNA sequence as a unifying model
> of gene regulation."* Nature Genetics (2025). gReLU wrapper:
> https://genentech.github.io/gReLU/ (Genentech).

---

> **Anti-recipe disclaimer (M1-domain contract).** Defaults reflect
> the gReLU 1.0.x line and the Borzoi v1 weights. Newer gReLU releases
> may shift defaults; verify with the gReLU changelog before treating
> these as canonical for new lab benchmarks.
