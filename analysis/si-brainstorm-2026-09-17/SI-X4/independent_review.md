# Independent computational biology review — SI-X4

Reviewed 2026-09-17. **Suitable for discussion-draft review.** The existing four panels support the bounded claim in the draft: strong discrimination of gross low complexity, weaker discrimination of composition-preserving controls, and pooled AUROC below the source experiment's approximate 0.8 criterion. They do not establish functional quality or certify individual designed sequences.

## Checks completed

- Read `build.py`, `audit.md`, `caption.md`, `metadata.json`, the preserved source README and full original generator; visually inspected `SI-X4.png` and extracted `SI-X4.pdf` text.
- All four files frozen under `data/` are byte-identical to their documented originals at git revision `6ceb266`. Original and draft PDFs each contain one page. The PDF assembly merges the original PDF content; the PNG/SVG preview correctly declares its raster origin.
- Source README reports catalog AUROC 0.7644 and full-window AUROC 0.7503. Original plot titles round these to 0.76 and 0.75, consistently. Negative-type AUROCs are 0.6800/0.6143/0.9989 and 0.6414/0.6098/0.9997. No uncertainty intervals have been fabricated.
- The generator constructs one negative per positive for each of three control types. With the 500 positives shown in the original render, each reference comparison comprises 500 natural positives plus 1,500 constructed negatives. The pooled ROC uses OOD/negative as label 1 and natural/in-distribution as label 0. Its pooled AUROC is consistent with the mean of equally sized negative-group AUROCs, allowing rounding.
- The rendered query distribution contains 146 sequences and is not included in the ROC labels. This draft does not inherit the source README's unsupported claim that all query sequences share one insertion locus.
- Layout is legible at full-page view, with no visible framing collisions or cropped curves. Original small legends will need attention at final journal column sizing; adequate for the present review packet.

## Small clarifications applied

The caption now distinguishes holdout from the cached OOD reference embedding from holdout of expression-model training, particularly for Decima training windows. It also states the 2,000 labelled sequences per reference. The audit now explains that the preserved generator copy assumes its original repository location when resolving input paths.

## Scope and limits

This was a bounded provenance and interpretation review, not an independent score recomputation. Reference/genome inputs, per-sequence score arrays, train/test sequence uniqueness and the reported three-sequence wrapper fidelity check were not independently re-executed. The source README records the precise four-decimal AUROCs; the preserved render corroborates them to its displayed two decimals. Constructed negative controls are recorded experiment inputs, distinct from fabricated brainstorming placeholders. No experiments, redesign or new biological claims were added.
