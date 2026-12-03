# FigS_simulated_eval: notes for the authors

Scope: this folder holds a draft figure for the authors' own information. Nobody has decided that it reaches the paper.
Reviewers appear only as E1 to E5 (human) and R1 to R10 (simulated). No file here contains a real name.

## Files

| file | content |
|---|---|
| `drafts/FigS_simulated_eval.png`, `.pdf` | the figure, 183.0 x 124.0 mm, editable text, Avenir Light |
| `CAPTION.md` | the caption, built by `build.py` from `NUMBERS.csv` |
| `NUMBERS.csv` | every numeral in the caption: value, source file, source field, frozen counterpart, how checked |
| `FigS_simulated_eval_source_data.csv` | every value the figure draws (counts, rates, alpha, AC1, intervals), both panels, 15 items plus pooled |
| `build.py` | assertions, figure, caption, tables. `--check-only` runs the assertions alone |
| `panelstats.py` | pass rates, alpha, AC1, bootstrap. Reference alpha and AC1 are copied from the human harness |
| `test_checks.py` | six damaged inputs. Each must fail an assertion. All six fail the intended check |
| `freeze_sources.py`, `sources_manifest.json`, `data/` | frozen inputs with sha256 sums. Free text is dropped |

Rebuild: `LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib /home/yang-joon.kim/.conda/envs/gReLu/bin/python build.py`

## The Pearson conflict: resolved

The data give r = 0.0118 over 15 items and r = 0.4773 over the 12 items left after BIO-5, BIO-6 and DEC-1. This matches the manuscript (0.012 and 0.477). It also matches `human_stats.json` (`vs_simulated.r_item_pass`, `r_item_pass_without_largest_gaps`).

The project record (0.018 and 0.481) belongs to the first parse of the human exports, 2026-10-05, which had 2,528 of 2,550 cells. I rebuilt that table by removing the 22 then-missing cells from the current table (`data/first_pass_missing_cells.json`). It gives r = 0.0175 and 0.4807, judged 0.853, brief 0.744 and AC1 0.572. The build asserts all five. The conflict is a version difference, not a computation difference.

Every first-pass number in the brief therefore describes a table that no longer exists. The current table has all 2,550 cells.

| quantity | brief (first pass) | current data | source |
|---|---|---|---|
| cells present | 2,528 (99.1%), 22 missing | 2,550 (100%) | `parse_report.json`, `human_marks.csv` |
| judged, pooled | 0.853 [0.826, 0.877] | 0.854 [0.827, 0.879] | `human_stats.json` |
| brief, pooled | 0.744 [0.703, 0.784] | 0.746 [0.705, 0.785] | `human_stats.json` |
| alpha, pooled | 0.303 [0.260, 0.341] | 0.303 [0.259, 0.342] | `human_stats.json` |
| AC1, pooled | 0.572 | 0.575 | `human_stats.json` |
| r(brief, na_agent count) | -0.856, R2 0.733 | -0.857, R2 0.735 | `human_stats.json`, recomputed |
| Pearson r, 15 items | 0.018 | 0.012 | recomputed both ways |
| Pearson r, 12 items | 0.481 | 0.477 | recomputed both ways |
| judged gap, three items | 34 to 38 points | 34 to 37 points | recomputed both ways |
| gap range, other 12 items | -14.7 to +11.5 | -14.7 to +11.4 | recomputed both ways |
| mean gap | 9.5 points | 9.4 points | recomputed both ways |

The manuscript paragraph "Agreement between panels" (`sections/methods.tex`) mixes the two versions. It uses the current r values and the first-pass "+11.5". The current value is +11.4 (11.42). I did not edit the manuscript.

Numbers from the brief that the data confirm: weakest items by pass rate (BIO-5 0.558, BIO-6 0.609, DEC-1 0.639), lowest alpha among them (0.274, 0.088, 0.081), 11 of 15 items more lenient, na_agent counts on DEC-1 (121 simulated, 39 human), brief-rule gaps 9, 27 and 18 points.

## Two statements in the manuscript paragraph that the data do not support

Both come from `methods.tex`, "Agreement between panels". The lead brief repeats the first one. I did not copy either into the caption.

1. "The two panels record not-applicable-by-agent at very different rates on exactly these items." Counts compare panels of different size (340 simulated marks per item, 170 human). Per mark (abstain left out), DEC-1 is 0.359 (simulated) against 0.229 (human), a ratio of 1.6, not 3.1. On the denominator the brief rule uses (Y+N+na_agent), the shares are:

   | item | human | simulated |
   |---|---|---|
   | BIO-5 | 0.236 | 0.447 |
   | BIO-6 | 0.462 | 0.372 |
   | DEC-1 | 0.287 | 0.359 |

   On BIO-6 the simulated panel records na_agent less often than the human panel, by count (45 against 55) and by share. On BIO-5 the shares of all marks are equal (0.206 and 0.209). Only DEC-1 fits the sentence.

2. "Changes the denominator rather than the marking." The brief rule gives brief = judged x (1 - na_agent share of in-scope marks). The gap narrows on all three items. The marking still differs where both panels judge: simulated judged pass rates are 0.932, 0.947 and 0.995 against 0.558, 0.609 and 0.639. The brief gaps (9, 27, 18 points) do not close.

Two further facts, both drawn in the figure:

- Under the brief rule the largest gap belongs to BIO-4 (43 points), not to a grey item. The human panel codes 0.417 of in-scope BIO-4 marks na_agent. The simulated panel codes 0.043 and uses na_item on 0.452 of its BIO-4 marks (152 of 336, abstain left out). This is the na_item / na_agent code ambiguity that the simulated study already recorded.
- On BIO-5 and BIO-6 the simulated panel judges few marks (88 of 340 and 76 of 340) because it uses na_item on 0.531 and 0.637 of its marks. The judged pass rates of the two panels rest on different sets of cells.

## What I changed from the brief, and why

- Panel b shows the brief-rule pass rate for all 15 items, with the three divergent items banded. A three-item panel would have hidden BIO-4. The numbers beside panels a and b give simulated minus human for the three banded items.
- Panel d has two columns. The first is the na_agent share of in-scope marks. I chose that denominator because the brief rule uses it. The second is the na_item share of all marks, because BIO-5 and BIO-6 differ most there.
- Panel c shows both panels and both statistics, with intervals. The simulated panel has 10 raters and the human panel has 5, so the two alpha values are not strictly comparable.
- Colours: human is a black circle and simulated is an amber square, as in the human panel's own figures (`figures.py`, `PANEL`). Both Okabe-Ito.
- I draw no band or seniority effect. The caption names the confound (band 1 is Haiku, bands 2 and 3 are Sonnet, bands 4 and 5 are Opus, and the build asserts this map).

## Checks run

- Pilot on 3 items chosen from different strata before the full pass: BIO-5 (divergent), BIO-3 (ceiling), DEC-4 (reverse gap, abstain-heavy). I read the full rows. The pilot showed that the BIO-5 na_agent shares are equal per mark, which changed panel d.
- Vectorised alpha and AC1 equal the copied reference code to 1e-9 on all 30 panel-item pairs (the simulated BIO-1 pair is undefined in both).
- Counts per item equal the `dist` fields in `human_stats.json` and `sim_stats.json`. Pooled values equal the frozen values to 1e-9. Item values in `human_stats.json` (judged, brief, alpha, AC1) are matched to 1e-9.
- Expected values are typed as literals in `EXPECT`. 31 one-name edits of `ITEMS` and `DIVERGENT` each fail a check. `test_checks.py` damages one human mark, one simulated mark, one deleted mark, one reviewer and two literals. All six are caught.
- The caption passes an automatic scan: no sentence over 25 words (longest 22), none of the banned strings, and every numeral (86 tokens, structural codes excluded) has a `NUMBERS.csv` row. The reverse also holds. The scan raises if it finds fewer than 30 sentences or 40 numerals.
- Figure quality checks (`figure_helpers.verify_figure`): 15 of 17 pass. The 2 warnings are expected. There is no y-axis label because the figure labels the rows with item names. The checker also wants a lower-case x label, which would break the proper names Krippendorff and Gwet.
- I read the PNG after every render (four). Render 1 clipped the simulated markers in the pooled row. Render 2 fixed that and moved the title code so that the 8 pt check sees it. Render 3 moved the columns 2.5 mm left, and I read two zoomed crops for clipping and overlap. Render 4 is the final file. Text ink keeps 2.5 mm from the left edge and 2.7 mm from the right edge.

## What I could not verify

- Trace identity between the panels. `runs-run4.json` and `runs-run4b.json` differ in the `prescore` field only, for all 34 runs. The simulated panel read the page `designbench-review-v2.html`. The human panel used the v3 page with `runs-run4b.json` (from the project memory). I did not diff the two pages. The 15 rubric labels are identical across `rubric15.json` and `runs-run4b.json`. The hints are identical for all 15, apart from escaped quotation marks in DEC-5, DEC-6 and DEC-7.
- Model identifiers of the simulated reviewers. `sim_marks.csv` records only `haiku`, `sonnet` and `opus`. The human report lists specific identifiers. I did not check them, so the caption names tiers only.
- The cause of the higher simulated agreement (alpha 0.635 against 0.303, AC1 0.812 against 0.575). The data cannot separate a shared model prior from the persona design. The caption states the numbers and makes no claim about the cause.
- Which cells the humans re-exported. The report says one or two cells came from a reviewer message. The 2026-11-30 `parse_report.json` lists one (E2, L2, VER-1). The two marks tables agree on all 2,550 values and differ in one comment (E1, P2, VER-1). The values do not depend on this.
- Contaminated pairs. The 12 (run, item) pairs whose hint names the run stay in every number here, as in both frozen stats files. Removing them moves a simulated judged pass rate by at most 0.012 (BIO-5), a simulated item AC1 by at most 0.020 and a simulated item alpha by at most 0.041 (VER-1). I computed these maxima over all items. The manuscript line about excluding them is commented out in `methods.tex`.
- Intervals. My bootstrap uses a different random stream from `stats.py`, so the drawn human intervals differ from `human_stats.json` by at most 0.03 per item and 0.006 pooled (both asserted). The caption prints the frozen human pooled intervals.

## Defects found on the way

- `outputs/` is absent from the main worktree (`.gitignore` excludes it). I read the 2026-10-06 outputs in the `agenticCRE-expert-eval` worktree. The `agenticCRE-reviewer-key` worktree holds a copy regenerated on 2026-11-30. Both carry identical values.
- Two gitignored files in those worktrees contain reviewers' real names inside file-path strings: `outputs/parse_report.json` (key `files`, reviewer-key worktree) and `outputs/verify/reference_claims.json` (expert-eval worktree). Neither is tracked. Do not copy either into a tracked file. `freeze_sources.py` reads neither.
- The comment column of `marks_long.csv` is free text from named people. `freeze_sources.py` drops it, with the timestamps.
- `HUMAN-PANEL-REPORT.md` says two cells were recovered from messages. The current `parse_report.json` counts one.
- The 12-item correlation is selected on the outcome. The three dropped items are the three largest gaps, so r = 0.477 is biased upward. Its Fisher interval [-0.13, 0.83] includes zero (p = 0.117). The caption says so.
