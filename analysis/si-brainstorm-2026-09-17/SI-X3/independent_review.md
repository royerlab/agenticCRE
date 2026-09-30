# Independent scientific review — SI-X3

Reviewed 2026-09-17 by the delegated computational-biology reviewer. **Adequate for the discussion packet; no substantive correction or rerender required.**

- Checked `build.py`, caption, metadata, audit, all 30 source rows and the rendered PNG. The frozen CSV is byte-identical to `analysis/scaffold-campaigns/sequences/noto_temporal_daniocell.csv`.
- Verified three distinct designs, each with the same ten unique stage bins. These start at 7–9 hpf and end at 120 hpf (5 dpf). Equal visual spacing is explicitly identified as categorical, and the caption distinguishes DanioCell evaluation from Zebrahub design.
- Panel B uses `target_mean` directly (range 0.0255–2.9146 model units). Panel C uses `frac_50pct` (range 4.1–57.1%); all 30 values equal `100 × n_above_50pct / n_celltypes_bg`, rounded to one decimal. Denominators are consistent between designs within a bin and vary across bins: 14, 12, 73, 90, 95, 105, 104, 111, 109 and 89. This changing coverage is disclosed and limits temporal comparison.
- The conceptual construct matches the recorded scaffold documentation: 200-bp CRE, 129-bp mouse β-globin minimal promoter, 711-bp mNeonGreen, SV40 polyA and pIGLET14a integration context. This check verifies agreement with repository provenance; it does not independently reconstruct the historical inference input.
- No naturalness, Polygraph, composite QC, pass/fail or lead-ranking field enters either plot. The caption and footer preserve the unresolved historical contamination caveat. Source README interpretations such as wet-lab validation, a preferred lead and a 3-hpf start are not adopted.
- Rendered labels, legend and plotted ranges are readable without clipping. Lines identify designs, not biological replicates; no statistical uncertainty or experimental validation is implied.

Publication prerequisite remains historical inference/scaffold and lead-selection provenance review, as recorded in the existing audit. This independent check adds no new model inference or experiment.
