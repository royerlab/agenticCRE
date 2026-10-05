# SI-1 audit and discussion draft

Audited 2026-09-17 in `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17` at revision `6ceb266edf707e4be27a51208d9f4f07f1a412be`.

## Verdict

**REAL_DATA: regenerate now, no GPU experiment needed for this narrower claim.** The August 4 plan is obsolete for SI-1: the branch contains a committed 80-run prediction table and two committed publication plotting scripts. The sibling `agenticCRE-si-figures` worktree contains a composed August 10 six-panel PDF/PNG/SVG. This draft adapts that composition, freezes the exact committed input locally, and supplies a standalone matplotlib build. No fake empirical panels were needed. Analytic objective curves are explicitly identified as illustrations.

This resolves the surviving three-mode / four-setting comparison, **not** the historical nine-objective benchmark. The latter’s missing-data conclusion was not re-audited across all 66 historical worktrees; no such missing experiment is implied to have been recovered here.

## Available raw materials and code

Paths below are relative to the audited worktree unless absolute. All tracked-state entries were checked with `git ls-files`.

| Source | State |
|---|---|
| `analysis/seed-exploration/data/pareto-sweep-mhb/sweep_predictions_percelltype.csv` | tracked; present |
| `scripts/visualization/publication/plot_si1_figure.py` | tracked; present |
| `scripts/visualization/publication/plot_si1_pareto_sweep.py` | tracked; present |
| `analysis/seed-exploration/figures/si1-pareto-sweep/README.md` | tracked; present |
| `docs/archive/design/pareto-analysis-mhb.md` | tracked; present |
| `_archive/scripts-2026-05/seed_exploration/08_submit_pareto_sweep.sh` | tracked; present |
| `_archive/scripts-2026-05/seed_exploration/09_analyze_pareto_sweep.py` | tracked; present |
| `_archive/scripts-2026-05/seed_exploration/14_pareto_diagnosis.py` | tracked; present |
| `auto_design/benchmark/ism_adalead_mhb/pareto80_sequences.json` | tracked; present |
| `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si-figures/analysis/seed-exploration/figures/si1-pareto-sweep/figS1_objective_choice.{pdf,png,svg}` | all present; generated renders are deliberately gitignored |
| `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/pareto-sweep-midbrain_hindbrain_boundary` | present; 80 CSV files under objective/seed directories; untracked results |

The frozen input is `data/sweep_predictions_percelltype.csv` (71,135 bytes), copied byte-for-byte. SHA-256: `b4b92aaa85195033f0a29aad1f6f8dd4c6a22c2f4051d4479046fb2df0ded73d`. The source file’s latest commit is `6e16981` (vector objective × seed panels and corrected leaker claim). All 80 rows use final round 100, 20 common seed IDs in each setting and 25 cell-type columns including the target. The alternate committed JSON is available but is not used to build this draft. We did not independently rerun model inference or compare every trajectory against the table.

Original scripts discover `figure_helpers.py` through a user-specific figure-style plugin. The adapted `build.py` carries the needed styling and helper code locally and depends only on numpy, pandas and matplotlib, making this packet self-contained. Original scripts were not edited. Changes to presentation include visible discussion/scaffold notices, replacing “reproducibility” with seed variation, replacing “predicts leakage” with “covary”, and correcting the analytic gloss on smaller ε.

## Verification and material interpretation

`build.py` asserts 80 rows, 20 matched seeds per arm, round=100, 24 off-target columns, exact target-column correspondence, and numerical agreement of mean background, log-gap and leakage with the per-cell-type predictions. It exports `data/summary_rederived.csv` and `data/panel_f_selected_designs.csv` during regeneration. All assertions passed. The PNG was visually inspected; all six panels and discussion/scaffold notices are visible. The PDF is a one-page vector figure, and the SVG retains editable text.

The surviving comparison supports mean target/background of 1.568/0.443 and 18.13% mean off-target leakage for log-gap ε=0.1 versus 4.148/2.042 and 37.29% for simple gap. Those are different claims and sample definitions from the August plan’s single-run 3.74× and 4/24 statements; this draft does not recycle those numbers.

## Limits and decisions for colleagues

- Legacy chr4:29,480,218 + inline EBFP scaffold; absolute values are not comparable to current pIGLET reporter designs.
- One target (midbrain-hindbrain boundary), one timepoint (16 hpf), one Zebrahub DanioDecima oracle; all values are model predictions, not wet-lab measurements.
- Three objective modes at four settings, not the historical nine-objective comparison.
- Final round 100 is used; Pareto master tables may instead use each run’s best-scoring round.
- Seeds measure variation across random initialisations, not independent biological replicates or assay uncertainty.
- Panel f is deliberately selected: five final-round designs per setting ranked by their own objective.
- The pooled log-gap/leakage association is descriptive and shares underlying predictions; it is not independent validation.
- Original raw trajectories are untracked in a sibling worktree; the frozen committed final-prediction table is sufficient to reproduce this draft.

The main discussion decision is whether this matched-seed, narrower comparison should replace the unavailable nine-objective figure. A supplementary table can preserve documented historical benchmark claims separately if their provenance is considered sufficient. An additional next experiment would repeat selected objectives on the current reporter scaffold and more targets; it is not needed to render this existing evidence.

## Reproduce

From this directory:

```bash
LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib /home/yang-joon.kim/.conda/envs/gReLu/bin/python build.py
```

Or use any environment with Python, numpy, pandas and matplotlib. Outputs are `SI-01.pdf`, `SI-01.png`, `SI-01.svg`; the build uses only `data/sweep_predictions_percelltype.csv` and runs on CPU. No original source assets or scripts are modified.


## Style iteration — 2026-10-05 (v02, awaiting review)

Applied the user-requested [figure-style plugin](https://github.com/yangjun9095/claude-plugins/tree/main/plugins/figure-style), already installed in the Claude Code environment. Its helper and mplstyle files are frozen without modification in `../style/`; their Git blob hashes were verified against upstream main. This keeps regeneration independent of a user-specific plugin installation. Attribution and pinned-source hashes are stored alongside them.

The proposed profile uses 8 pt titles, 6 pt body text, normal weight, Arial through the plugin's documented font fallback, thin axes, no gridlines, 300 DPI PNG, editable-text PDF, and editable-text SVG. Definition names, equations, and glosses have fixed point offsets, with measured gaps of at least 6.05 pt within a definition and 7.25 pt between definitions. The heatmap keeps the same data, ordering, color map, and 0–1 saturation; its colorbar is rectangular and labels the saturated endpoint ≥1.0. The explanatory glosses were shortened without changing the objective equations.

All 18 plugin checks pass, including text overlap and PDF editability; `style_verification.json` records the results. The 80-row source input and the derived metrics/exemplar selection are unchanged. Previous renders are retained locally in `revisions/v01/` and remain gitignored. This is an S1 style proposal; applying it to the other SI figures awaits user agreement.


## Layout iteration — 2026-10-05 (v03, awaiting review)

Following review of v02, panel b starts 0.80 in farther left, reducing the gap from the objective definitions. Each of its four plot areas is now 1.30 × 1.30 in, a 1:1 physical aspect ratio, with the original axis limits preserved. Placement is independent of the c–e columns. Panel f and its colorbar move 0.60 in left together; the heatmap dimensions and square cells remain the same.

Typography, definition spacing, colors, rectangular colorbar, data, and exemplar selection are unchanged. All 18 style checks pass, and the rendered page was visually reviewed for clipping and crowding. This layout is preserved locally as `revisions/v03/`; v01 and v02 remain available for comparison. Other SI figures await agreement on the shared style.
