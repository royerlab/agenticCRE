# Polygraph validation audit — 2026-09-17

All four used source assets exist and are tracked in the SI branch at 6ceb266:
- `analysis/polygraph-validation/ood_discrimination_validation.pdf`
- `analysis/polygraph-validation/ood_discrimination_validation.png`
- `analysis/polygraph-validation/README.md`
- `analysis/polygraph-validation/run_validation.py`

These are frozen under `data/`. The existing 2×2 composite already supplies ROC curves and distributions. The original generator loads reference datasets and the genome and computes scores in memory before plotting; it does not export a figure-backing per-sequence score table. We have not run fresh scoring or exhaustively searched all worktrees for alternative saved arrays. The available `fig_embed.json` alternative was deliberately NOT used: it supports other schematics and is not the raw ROC score data.

This draft preserves the original PDF vector content and adds an explicit, conservative interpretation. PNG and SVG use the original raster figure; only the added SVG framing is editable. The caption's four-decimal pooled AUROCs come from the tracked source README, while the existing plots round these to 0.76 and 0.75. No intervals or replicate uncertainty have been invented.

The August plan's phrase ‘affirmative evidence’ needs qualification: both pooled scores fail its stated 0.8 discrimination bar. GC-matched and dinucleotide-shuffled negatives are weakly discriminated; homopolymer/low-complexity controls drive strong separation. The 146 ISM/AutoDesign sequences are not labelled positives or negatives. Constructed negative controls are real inputs to the recorded validation experiment, distinct from synthetic brainstorming plots.

Regenerate the assembly with `python build.py` (matplotlib, pypdf). Full restyling of ROC/distribution curves requires rerunning the original generator at `analysis/polygraph-validation/run_validation.py` with its reference/genome/project dependencies or locating the original score arrays. The frozen `data/original_run_validation.py` is a provenance copy: its `parents[2]` root resolution assumes the original repository location and must be adjusted if executing the copied file. The current preserved figure is sufficient for layout review. No new experiment or score recomputation was run.
