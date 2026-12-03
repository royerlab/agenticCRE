# Inputs held back from this copy

This directory is the first draft of the simulated-panel SI figure (183 x 124 mm, six
columns). It was copied from the `agenticCRE-si-objective-family` worktree on 2026-12-02
for issue #592. The figure that goes forward is built by
`analysis/manuscript-figs/harness/panel_si_sim.py`.

Three inputs of `build.py` are not in this copy, because each one holds marks or statistics
per human reviewer:

| file | content |
|---|---|
| `data/human_marks.csv` | one row per expert mark, 2,550 rows, reviewers E1 to E5 |
| `data/human_stats.json` | statistics of the expert panel, with a block per reviewer |
| `data/first_pass_missing_cells.json` | the cells each expert left empty on the first pass |

`build.py`, `panelstats.py` and `test_checks.py` therefore do not run from this copy.
`freeze_sources.py` and `sources_manifest.json` name the source of each file and its digest.
The source is `analysis/expert-reviewer-panel/outputs/` in the `agenticCRE-expert-eval`
worktree.

The pooled values of the expert panel are in `NUMBERS.csv` and
`FigS_simulated_eval_source_data.csv`. Neither file has a row per reviewer.
