# Manuscript Figure 2 — decision quality at scale: CRE-DesignBench

This directory builds the manuscript's Figure 2 from one build script: a five-panel
composite (a-e) plus five standalone panels, each in PNG, SVG, and PDF.

| Composite | Shows | Standalone file | Source |
|---|---|---|---|
| **a** | CRE-DesignBench composition: 34 tasks, 9 strata, species split, outcome verdicts | `2a_benchmark_overview` | `runs-run4b.json` |
| **b** | Calibrated abstention: the 3 tasks where the agent correctly withholds a design | `2b_calibrated_abstention` | same file, `conclusion.{verdict,why,sequences}` |
| **c** | How each trace was graded: 15 rubric items in 3 families, 5 answers, 2 panels, the pass-rate rule | `rubric_schematic` | `rubric15.json` + both `marks_long.csv` |
| **d** | Human per-item pass rate (5 experts). Identical to analysis panel 01 | none here; see `analysis/expert-reviewer-panel/figures/01_*` | human-panel `stats.json` |
| **e** | Human vs. AI-graded (10 simulated reviewers) pass rate, same traces, same item order | `2d_human_vs_ai_concordance` | `stats.json` + simulated-panel `marks_long.csv` |
| — | Simulated panel's per-item pass rate (standalone only) | `2c_ai_graded_eval` | simulated-panel `marks_long.csv` |

The standalone file names keep their earlier letters so existing references do not break.

## Style

The figures follow the figure-style skill with the manuscript panel spec:

- Widths on an 85 / 170 mm grid. The composite and 2a/2b are 170 mm; the others are 85 mm.
  The canvas is saved whole (`savefig.bbox = "standard"`), so each width is exact.
- 8 pt for titles and axis labels; 6 pt for ticks, legends, annotations, and footers.
- Editable text: live SVG text (`svg.fonttype: none`) and TrueType in the PDF (`pdf.fonttype: 42`).
- Font chain: Avenir Light, Avenir, Nunito Sans Light, Arial. Avenir is licensed. Install it per
  user in `~/.local/share/fonts/` and never commit it. Without it, the build falls back to
  Nunito Sans Light. To edit the PDF text in Avenir, the editing machine needs Avenir installed.

## Rebuild

```bash
cd harness
/home/yang-joon.kim/.conda/envs/litemind_env/bin/python build_fig2.py            # parallel, up to 4 workers
/home/yang-joon.kim/.conda/envs/litemind_env/bin/python build_fig2.py --serial   # one figure at a time
```

Writes 6 figures × 3 formats (18 files) to `../figures/`. Needs `matplotlib` and `numpy`;
the `litemind_env` conda environment has both plus `openpyxl`, which some of the upstream
data steps need. Bootstrap CIs are cached in `~/.cache/agenticcre/`. The cache key covers the
marks file's bytes, the seed, the resample count, and the source of the CI functions.

The build stops if any of these checks fails:

- Panel d equals `stats.json` and panel 01 point for point, and `figures.py`'s panel 01 code
  has not changed.
- Panels d and e use panel 01's item order, the `stats.json` error bars, and the 0.3-1.0 axis.
- Every count in panel c is read from `rubric15.json` and both `marks_long.csv` files.
- Text in panels b, c, and e stays inside its column and the canvas.

**This script reads from three other repos by absolute path**, hardcoded at the top of
`harness/build_fig2.py` (`CDB`, `SIM`, `HUM`, `STATS`, `FIGURES_PY`). It only runs on a machine
where all three exist at those exact paths:

- `agenticCRE-cre-designbench` (the `run4b` task/verdict data)
- `agenticCRE` (the simulated-panel marks)
- `agenticCRE-expert-eval` (the human-panel marks, `stats.json`, and panel 01's `figures.py`)

If any of those worktrees move or get pruned, update the path constants before
rerunning. This is a real portability limit, not an oversight — the alternative (vendoring
copies of the source data into this directory) would duplicate data that's already the
source of truth somewhere else, and risks silently drifting from it.

## Why every number here is re-derived, not copied

The script loads the three raw source files itself and recomputes every statistic
(pass rates, bootstrap CIs, the verdict taxonomy, the decline causes) at run time — nothing
is pasted in from a prior report. Panel 2b goes one step further: each decline's one-line
cause is checked at build time against a substring of `run4b`'s own `conclusion.why` text
(see `CLEAN_DECLINES` in the script), so if the underlying data ever changes, the build
fails loudly instead of shipping a caption that no longer matches the source.

## run4b, not run3 — read this before touching panel 2a or 2b

`run4b` (34 tasks) and `run3` (37 tasks) are **two separate executions of the same task
ids**, not one dataset with a later subset. Some tasks got different verdicts in the two
runs — for example `C4` and `L2` are `biology_impossible` in `run3` but `feasible` in
`run4b`. Panels 2a and 2b use `run4b` exclusively, because that is the build the human and
simulated review panels actually graded. **Never backfill a number from `run3`** into this
figure, even one that looks like it should be the same fact (task count, verdict, species
split) — verify it against `run4b`'s own files first. This mistake was made once already in
an earlier draft of this figure (see git history) and cost a full panel-2a/2b rebuild to fix.

## Locked color encoding — do not reassign without checking the whole set

Defined once in `harness/build_fig2.py`, reused across every panel:

- **Rubric family** (c, d, and standalone 2c): BIO = blue, DEC = purple, VER = vermillion
- **Species** (2a only): zebrafish = green, human = amber, mouse = sky — deliberately a
  *different* three colors than the family set, so the same hue never means two different
  things across panels of the same figure
- **Outcome taxonomy** (2a right panel): a plain grey ramp, not a categorical palette —
  this dimension doesn't need color discrimination, just visual ranking
- **Panel identity** (e only): black circle = human panel, amber square = simulated panel.
  This is a different encoding than the family colors and is intentional. Panel e shows
  which panel a point came from, not which rubric family the item belongs to

If you add a panel or a new category, pick a color outside these three sets, or reuse one
only if it means the same thing it already means elsewhere in the figure.

## Known open items

- **Three editorial decisions, not yet resolved** (from a manuscript-editor review pass,
  2026-10-07): (1) the project plan named `k=3` human raters (the paper's authors); the
  panel that actually ran has `k=5`, external, pseudonymised — needs a decision on which
  the paper states and whether author-as-rater grading is a separate round. (2) Whether
  pooled Krippendorff's α and Gwet's AC1 belong in the Results paragraph or only in Methods
  — recommendation is Methods, with an optional one-clause mention in Results. (3) Whether
  the run4b-vs-run3 distinction (see above) needs a sentence in the manuscript body text,
  not only in this figure's caption — recommendation is one sentence in Methods.
- **Open design decisions (2026-10-09)**: tick marks on every panel or none; wrap the long
  item labels in d and e onto two lines; more vertical room for panel c (about 3 pt between
  its stages now). The figure caption and the Results text still use the old c/d lettering:
  the old (c) and (d) are now d and e.
- **Panel 2b's framing is deliberately narrow.** An earlier draft of this panel claimed 14
  declines across three causes, including a "zero fabricated designs" headline. That
  breakdown came from a withdrawn analysis (a timepoint-vocabulary harness bug invalidated
  most of it) and has been replaced with only the 3 declines independently verified against
  `run4b`'s own recorded conclusion. Do not restore the larger claim without a fresh,
  verified re-derivation.

## Related documents

- `analysis/expert-reviewer-panel/findings/HUMAN-PANEL-REPORT.md` (in `agenticCRE-expert-eval`)
  — the full human-panel write-up that panels d and e draw from.
- `analysis/simulated-reviewer-panel/` (in `agenticCRE`) — the simulated panel's own harness
  and findings.
