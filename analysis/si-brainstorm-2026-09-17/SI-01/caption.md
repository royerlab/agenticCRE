# SI-01. Penalising background trades target activity for specificity; the log ratio goes furthest

**Model predictions only. No wet-lab measurement.**

Twenty random start sequences were optimised by greedy *in silico* mutagenesis under each
of four objective settings, giving 80 runs. The same 20 start sequences appear in all four
settings, so every comparison in **b** is paired. Every run produced a 200 bp element,
read at final round 100. The target is the midbrain–hindbrain boundary at 16 hpf. The
oracle is DanioDecima, the Zebrahub checkpoint: 304 heads, one head being a (label,
timepoint) pair, over 10 timepoints ending 10 dpf. Exactly 25 of those heads are at
16 hpf and all 25 are scored, so the 24 off-targets are complete at this timepoint. *T* is
the target head. *B* is the mean of the 24 off-target heads. Activity is log1p-normalised
pseudobulk output: not fluorescence, not a fold change, with no calibration to any assay.
The optimizer takes no seed and ISM is deterministic, so the spread across starts measures
sensitivity to the starting sequence, not run-to-run noise.

**a,** Equal-score contours of each objective in *T*–*B* space, on identical axes whose
box carries the aspect of the data box, so a slope-1 contour prints at 45°. Each
objective's equation sits inside its own axes. Grey lines join the (*T*, *B*) pairs that
score the same. They are vertical for `target-only`, because *B* is absent from that
score; parallel diagonals of slope 1 for `simple gap`, so one unit of *B* always costs one
unit of *T*; and a fan of rays through (−ε, −ε) for the two log-gap settings, so the
background a design may carry grows in proportion to how active it is. The grey arrow on
each axis is that objective's direction of steepest gain, which is horizontal only for
`target-only`. The cross marks (median *T*, median *B*) for that setting. It is two
separate marginal medians and need not be any observed run; the 20 runs themselves are
drawn in **b** rather than twice. The ε = 0.1 and ε = 0.01 fans are indistinguishable at
this size: they share exactly one ray, *S* = 0, where both contours are the line *B* = *T*
for any ε, and elsewhere they differ by 0.09 |e^(−*S*) − 1|, which does not depend on *T*.
Over the eight levels drawn, the widest gap anywhere inside the box is 0.21 in *B*, under
3% of the axis, and the gloss on the fourth axis prints that number. The difference that
this small separation makes appears in **b** instead: median *B* is 0.44 against 0.22, and
19 of 20 start sequences end lower under ε = 0.01.

**b,** Each grey line is one start sequence carried across the four settings. **Top:** mean
off-target activity *B*, log axis; medians 5.25, 2.05, 0.44, 0.22. **Middle:** target
activity *T*, same log axis; medians 5.76, 4.30, 1.67, 0.79. **Bottom:** the number of the
24 off-target heads predicted above half of *that run's own T*, out of 24; medians 24, 7,
4.5, 4.5. The threshold in the bottom row therefore falls as *T* falls, which makes that
row a harder test for the settings on the right, not an easier one. Above each of the
three steps is the count of start sequences that moved down, stayed level and moved up.
For *B* and for *T* no start ties, and the counts are 20/20, 20/20 and 19/20 lower. For
the head count they are 19 lower with 1 tied, then 20/20 lower, then 7 lower, 6 tied and
7 higher. That last step is the honest result: the two log-ratio settings are not
separable on head count, and the figure prints the ties rather than reporting only "7 of
20 lower" above two medians that both read 4.5. Two runs ended with all 24 heads above
half of target and are ringed and named: `simple gap` at seed 108 and `log-gap ε = 0.01`
at seed 999. Both runs' whole paths are drawn dark across all three rows, seed 108 solid
and near black, seed 999 dashed and a mid grey. Beside each seed name is a sample of that
path's own stroke, at the path's own weight, and the leader back to the ring is drawn
thinner so it cannot be read as a second path. Seed 999's collapse becomes legible that way: its target
activity falls far enough that the half-of-target threshold drops below most heads.

Rounding in **b** is one rule per quantity. The two log rows print two decimals always,
so 4.30 is not shortened to 4.3. The bottom row prints the head count, halves included.

**c,** For each run, every 16 hpf head's prediction divided by that run's target
prediction; the dot is the median of those 20 numbers for the setting, and the rows are
ordered by the default objective. Both terms are log1p output, so the quantity is not a
fold change. The three drawn settings are named in their own colours on one line above the
rows, so the panel carries its own key. Each setting takes a fixed vertical offset inside
its row, so two dots at the same value read as two dots; at the target head all three drawn
settings are exactly 1.00 and that row shows the convention with nothing else in it. The
connector runs from the `log-gap ε = 0.1` dot to the `target-only` dot, so its slope is the
suppression.

Three settings are drawn and the fourth is named. Across all 24 off-target heads the
median ratio under `log-gap ε = 0.01` differs from `log-gap ε = 0.1` by at most 0.079, at
floor plate, and by 0.016 typically — under half a marker width. Drawing both would have
asserted a separation the data does not carry, so the panel draws `target-only`,
`simple gap` and `log-gap ε = 0.1` and prints the measured bound for `log-gap ε = 0.01`.
The same treatment as the two fans in **a**: measure how nearly two things coincide, print
the number, draw one of them.

Under `log-gap ε = 0.1` five of the 24 off-target heads stay above half of target —
telencephalon 0.87, neural tube 0.68, spinal cord neural tube 0.58, trigeminal placode
0.56 and floor plate 0.51 — and all five are central nervous system or neurogenic placode
derivatives. The remaining 19 fall to 0.41 and below, reaching 0.07 at hatching gland
cell. The panel's title is built from that list at build time and says "neural heads" only
while every head above the line is in a frozen neural set; if the data move, the title
falls back to a count. Calling those five heads neural is nonetheless an editorial reading
of their names — trigeminal placode is a neurogenic placode rather than central nervous
system — and the figure says so in its TO VERIFY block rather than only here.
Under `target-only` all 25 heads sit between 0.60 and 1.04, which
is the picture of an objective that raised everything. The top row is 1.00 for every
setting by construction and is an anchor, not a result. The dashed reference line at 0.5 is
the same threshold as the bottom row of **b**. It carries its value on the x axis and its
meaning in the first clause of the text under the panel, half of that run's own *T*,
because these are ratios of predictions and not half of any biological level.

---

## Epsilon

ε appears twice and the two uses differ. Two of the four settings were **optimised** at
ε = 0.1 or ε = 0.01; the equations in **a** carry that and the setting names under **b**
repeat it. No panel plots a log-gap, because a log-gap is a function of *T* and *B* and
both are plotted directly in **b**. **Evaluating** all 80 runs under one ε does not change
which setting wins:

| evaluated at | target-only | simple gap | log-gap ε = 0.1 | log-gap ε = 0.01 |
|---|---|---|---|---|
| ε = 0.1  | 0.08 | 0.73 | **1.15** | 1.02 |
| ε = 0.01 | 0.08 | 0.75 | **1.27** | 1.25 |

A log-gap here is not comparable with one from another SI item unless that item states the
same ε. Across this SI set ε varies three ways: 0 in SI-X3, 0.01 in SI-06 and upstream of
SI-04, 0.1 in SI-01/02/03/05/X1/X2, and this item runs both 0.1 and 0.01.

## Variation across start sequences

Runs ending with all 24 heads above half of target: `log-gap ε = 0.1` 0/20, `simple gap`
1/20, `log-gap ε = 0.01` 1/20. With 20 start sequences, 0/20 against 1/20 is not a
resolvable difference. `target-only` sits at 24/24 in 19 of 20 runs because it never
separated target from background at all, which is a different failure. Standard deviation
of log-gap is 0.035 / 0.132 / 0.090 / 0.210 in key order: `target-only` is the tightest of
the four because it reliably achieves nothing, so a spread statistic alone does not rank
these objectives. The coefficient of variation printed by earlier versions of this figure
reversed the ranking and has been removed.

## Scope and scaffold

Legacy scaffold: chr4:29,480,218 with inline EBFP cargo. Absolute activity on this scaffold
runs about an order of magnitude above the current pIGLET14a reporter (`agenticCRE
docs/limitations.md` §4), so *T* here must not be compared with any panel built on the real
reporter. That factor is carried from the project record and is **not** re-derived from
these 80 runs, which span *T* = 0.33 to 7.22. Final round 100 is used throughout; Pareto
master tables elsewhere may instead take each run's best-scoring round, which would move
every number here. Optimisation and evaluation share one oracle, so every value is that
oracle's own output and not independent validation. One target, one timepoint, one oracle:
this supports a within-target, within-scaffold comparison of objectives and nothing wider.
It does not resolve the historical nine-objective benchmark.

## Provenance

Built by `analysis/si-brainstorm-2026-09-17/SI-01/build.py` from one frozen table,
`data/sweep_predictions_percelltype.csv` (SHA-256 `b4b92aa…ded73d`, 80 rows), with the head
list frozen in `data/decima_16hpf_heads.txt`. No model is loaded at build time and no number
on the page is typed in by hand. The oracle's 304 heads, 10 timepoints and 10 dpf endpoint
are read from the tracked `data/decima_all_tasks.csv` on every build rather than quoted, and
the 16 hpf head set is asserted to equal both the frozen list and the 25 scored columns.
Style: `agenticCRE/analysis/manuscript-figs/harness/agstyle.py`,
the same module Figures 1 and 2 use; no local palette and no local type sizes, and the page
carries only that module's three type sizes — 9 pt for a panel letter, 8 pt, 6 pt — with
nothing below 6 pt. The page is 170 × 217.9 mm. 61 assertions run on every build,
18 of them exercised as negative controls, and `style_verification.json` records the
derived values, the two word budgets and the output paths. Rebuild with
`/home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py`.

On-page text is budgeted and the budget is measured on the rendered page: 174 words of
running prose and 469 tokens in total, counting every visible text artist including tick
labels and numerals. Both budgets fell from the previous version, because that version's
remedy for unreadable qualifications was to set them larger rather than to say more. This
caption carries the other end of that trade and both ends are counted: 1,613 words,
1,854 tokens, including this sentence. Text cut from the page is here, not gone.
