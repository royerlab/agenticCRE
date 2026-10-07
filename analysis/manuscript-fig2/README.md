# Manuscript Figure 2 — decision quality at scale: CRE-DesignBench

This directory builds the manuscript's Figure 2: four panels on one build script, each
saved standalone and as a combined composite, in PNG, SVG, and PDF.

| Panel | Shows | Source |
|---|---|---|
| **2a** | CRE-DesignBench composition: 34 tasks, 9 strata, species split, outcome taxonomy | `runs-run4b.json` |
| **2b** | Calibrated abstention: the 3 tasks where the agent correctly withholds a design | same file, `conclusion.{verdict,why,sequences}` |
| **2c** | AI-graded evaluation: a 10-reviewer simulated panel, pooled pass rate | simulated-panel `marks_long.csv` |
| **2d** | Human-graded evaluation vs. panel c, same traces, same item order | human-panel `marks_long.csv` |

## Rebuild

```bash
cd harness
/home/yang-joon.kim/.conda/envs/litemind_env/bin/python build_fig2.py
```

Writes 5 figures × 3 formats (15 files) to `../figures/`. Needs `matplotlib` and `numpy`;
the `litemind_env` conda environment has both plus `openpyxl`, which some of the upstream
data steps need.

**This script reads from three other repos by absolute path**, hardcoded at the top of
`harness/build_fig2.py` (`CDB`, `SIM`, `HUM`). It only runs on a machine where all three
exist at those exact paths:

- `agenticCRE-cre-designbench` (the `run4b` task/verdict data)
- `agenticCRE` (the simulated-panel marks)
- `agenticCRE-expert-eval` (the human-panel marks)

If any of those worktrees move or get pruned, update the three path constants before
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

- **Rubric family** (2c, 2d only): BIO = blue, DEC = purple, VER = vermillion
- **Species** (2a only): zebrafish = green, human = amber, mouse = sky — deliberately a
  *different* three colors than the family set, so the same hue never means two different
  things across panels of the same figure
- **Outcome taxonomy** (2a right panel): a plain grey ramp, not a categorical palette —
  this dimension doesn't need color discrimination, just visual ranking
- **Panel identity** (2d only): black circle = human panel, amber square = simulated panel
  (panel c). This is a different encoding than the family colors and is intentional — 2d's
  job is to show which panel a point came from, not which rubric family the item belongs to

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
- **Cosmetic, unresolved**: `build_fig2.py` prints `UserWarning: constrained_layout not
  applied because axes sizes collapsed to zero` during panel 2a's save step. Doesn't
  visibly affect the output (checked) and wasn't chased down since it isn't breaking
  anything — worth a look if panel 2a's layout ever needs other changes anyway.
- **Panel 2b's framing is deliberately narrow.** An earlier draft of this panel claimed 14
  declines across three causes, including a "zero fabricated designs" headline. That
  breakdown came from a withdrawn analysis (a timepoint-vocabulary harness bug invalidated
  most of it) and has been replaced with only the 3 declines independently verified against
  `run4b`'s own recorded conclusion. Do not restore the larger claim without a fresh,
  verified re-derivation.

## Related documents

- `analysis/expert-reviewer-panel/findings/HUMAN-PANEL-REPORT.md` (in `agenticCRE-expert-eval`)
  — the full human-panel write-up panels 2d and part of 2c's comparison draw from.
- `analysis/simulated-reviewer-panel/` (in `agenticCRE`) — the simulated panel's own harness
  and findings.
