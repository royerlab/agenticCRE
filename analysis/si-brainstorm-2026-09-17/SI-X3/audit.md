# Real-scaffold temporal audit — 2026-09-17

The source CSV, `plot_temporal.py`, README, and `figures/noto_temporal_specificity.{pdf,png}` exist and are tracked in si-figures commit 6ceb266. The original generator reads an absolute scratch path and imports a user-specific figure-style helper. This draft freezes the 30-row CSV and reimplements the three-panel presentation in standalone matplotlib. No new inference was performed.

Exact source paths relative to the worktree:
- `analysis/scaffold-campaigns/sequences/noto_temporal_daniocell.csv`
- `analysis/scaffold-campaigns/plot_temporal.py`
- `analysis/scaffold-campaigns/README.md`
- `analysis/scaffold-campaigns/figures/noto_temporal_specificity.{pdf,png}`

Frozen CSV, original script, and documentation are under `data/`. The source README is retained for provenance, not as an approved scientific interpretation: it overstates model predictions as validation and contains historical QC claims. The builder asserts three designs × ten bins, unique design/bin pairs and exact rounded percentages from the counts. Axes include the full data range (largest burden 57.1%).

This figure excludes the Polygraph and QC columns entirely; it does not repair contaminated ranked CSVs, approve the historical selection of leads, or recommend a design. Those are still publication work. Its narrow evidence is temporal prediction for the three already selected sequences. The source report's ‘3–120 hpf’ wording is not reused: actual recorded bins begin at 7–9 hpf. There are ten DanioCell bins ending at 120 hpf = 5 dpf, distinct from the Zebrahub endpoint.

Regenerate: `python build.py` from this folder with numpy, pandas and matplotlib. Inputs are local; CPU only. No synthetic data.
