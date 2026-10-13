# Adversarial review — human expert panel statistics and figures

Review date 2026-10-09. Subject: `analysis/expert-reviewer-panel/` in the
`agenticCRE-expert-eval` worktree — `harness/stats.py`, `harness/figures.py`, figures 01-07,
and `findings/HUMAN-PANEL-REPORT.md`.

Data: 5 human experts x 34 traces x 15 rubric items = 2,550 marks
(`outputs/marks_long.csv`), against a 10-persona simulated panel of 5,100 marks.

Run by an adversarial reviewer agent. Every number below was recomputed from the raw marks
rather than read from `stats.json`. The verification column says who reproduced it.

- **confirmed** — re-derived independently in the parent session, with code written from
  scratch rather than reused from the harness.
- **agent** — computed by the reviewer agent only. Re-derive before publishing.

Nothing in the analysis or the figures was changed. This file records findings.

---

## What is correct

`kripp()` is exact. An independent from-scratch implementation matched it on every item and
pooled. The code omits the standard `1/n` factor from both `Do` and `De`, so the ratio is
unchanged. The decision to cluster the pooled pass-rate bootstrap on traces rather than on
marks is right, and catches the larger of the two interval errors. Reporting both scoring
rules side by side, rather than picking one, is the right call.

---

## Statistical findings

### S1. Every confidence interval is too narrow — HIGH — agent

`cluster_ci()` (`stats.py:163-182`) resamples traces only. Reviewers are a crossed random
factor, and the manuscript claim generalises to experts, not to these five.

| bootstrap unit | overall judged 95% CI | width |
|---|---|---|
| naive binomial (n=1,988) | [0.839, 0.870] | 0.031 |
| traces only (the harness) | [0.827, 0.880] | 0.052 |
| reviewers only | [0.821, 0.886] | 0.065 |
| crossed trace x reviewer | [0.811, 0.901] | 0.091 |

The harness interval is 1.73x too narrow. Per item the median ratio is 1.92x, reaching
3.20x on VER-1.

**Fix.** Resample traces and reviewers jointly. The honest headline is 0.854 [0.81, 0.90].
State in the caption that k=5 estimates the reviewer variance component poorly.

### S2. Figure 07 is an algebraic identity — HIGH — confirmed

With per-trace counts `y`, `n`, `a` (= na_agent):

    judged = y/(y+n)        brief = y/(y+n+a)        judged - brief = judged * a/(y+n+a)

Maximum absolute error across all 34 traces: **1.04e-16**. The gap *is* a function of `a`.

- `r(brief, a)` = -0.857, R2 = 0.735 — what the panel reports
- `r(gap, a)` = +0.969, R2 = 0.940
- holding agent quality fixed at 0.854 for every trace: r = -0.997, R2 = 0.994 (agent)

The reported R2 is weaker than the zero-quality-variation counterfactual. The report
presents a tautology as a discovery.

**Fix.** Delete the panel. State the identity in one sentence.

### S2b. The two scoring rules reorder the reviewers — confirmed

The real argument against the brief rule, which appears in no figure:

| reviewer | judged | brief | na_agent | na_item |
|---|---|---|---|---|
| E1 | 0.870 | 0.708 | 89 | 30 |
| E2 | 0.861 | 0.704 | 85 | 5 |
| E3 | 0.804 | 0.757 | 27 | 45 |
| E4 | 0.832 | **0.807** | 12 | 112 |
| E5 | **0.911** | 0.763 | 76 | 42 |

Spearman between reviewer rank under `judged` and under `brief` = **-0.10**. E4 moves from
fourth to first, E3 from last to third. The na_item : na_agent ratio inverts about 60x
between E4 and E2. The rule scores a reviewer's button habit, not their opinion of the agent.

### S3. Figure 06's drop-then-requote fails its own null — HIGH — agent

The three dropped items are selected on the largest (sim - human), which is the residual the
correlation measures. Selection and statistic are the same quantity.

Null, 15 independent pairs at r_true = 0, drop the 3 largest (y-x):

- rise in r: median +0.230, 95% band [-0.097, +0.564]
- P(r_12 >= 0.477 | r_true = 0) = 0.235
- P(r_15 >= 0.477 | r_true = 0), no selection = 0.036

The observed rise of +0.466 sits at the 92nd percentile of that null, inside it. Selection
inflates apparent significance about 6.6x. The surviving r = 0.477 at n = 12 gives t = 1.718,
p = 0.117 uncorrected, Fisher 95% CI [-0.133, +0.825], which includes zero. r over all 15
items is 0.012 with CI [-0.504, +0.521].

Attenuation does not explain the near-zero r: the true-signal share of between-item variance
is 0.904 for humans and 0.903 for the simulated panel. The cause is a genuine sign flip on
DEC-4, VER-1, DEC-5 and BIO-7.

**Fix.** Drop the correlation. Rest the claim on per-item differences with trace-cluster CIs,
which is stronger: 11 of 15 exclude zero, and 9 survive Bonferroni. BIO-5 is +0.374
[+0.237, +0.495], DEC-1 +0.356 [+0.236, +0.489], BIO-6 +0.338 [+0.206, +0.491], DEC-4 is
-0.147 [-0.258, -0.042]. The title "more lenient on 11 of 15 items" is a bare sign count with
binomial p = 0.118.

### S4. Pooled alpha is scale-dependent and the scale is undisclosed — HIGH — confirmed

`stats.py:98-99, 117-118` drops abstain and keeps na_item and na_agent as separate nominal
categories.

| category space | pooled alpha |
|---|---|
| Y / N / na_item / na_agent (the harness) | 0.303 |
| Y / N / na (the two n/a codes collapsed) | 0.392 |
| Y / N only (the scale `judged` scores on) | 0.204 |

A 1.9x span. 101 of the 199 (run, item) cells carrying any n/a mark carry **both** codes
(51%), which is 16.3% of all measured disagreement, on a distinction the reviewer
instructions never defined.

This number fills the manuscript placeholder. Publishing 0.303 without naming the category
space is underdetermined.

**Fix.** Report 0.392 as primary, with 0.303 and 0.204 as a sensitivity row, and name the
categories in the caption.

### S5. Figure 04's AC1 series supports its claim from noise — MEDIUM-HIGH — agent

The report's reliability caveat is that low-pass items are low-agreement items, so a low pass
rate may reflect item ambiguity rather than agent weakness. That reading is carried by AC1,
which is mechanically coupled to marginal skew.

Null: draw every mark from its own item's marginal, so true agreement is exactly chance.

| statistic | observed r(pass, agreement) | null median | null 95% band | verdict |
|---|---|---|---|---|
| Gwet AC1 | +0.782 | +0.718 | [+0.628, +0.789] | inside the null |
| Krippendorff alpha | +0.114 | +0.005 | [-0.463, +0.422] | no association |

The two statistics are presented as corroborating each other on this point. They disagree,
and the one supporting the claim is the one that would produce it from nothing. Flagged below
HIGH only because the caveat it supports is conservative, so no agent claim is inflated.

### S6. Tier intervals come from 2 to 4 clusters — MEDIUM — confirmed

| tier | n | CI width |
|---|---|---|
| F false premise | 3 | **0.035** |
| X cross-species | 4 | 0.051 |
| S specificity | 3 | 0.065 |
| **all traces** | **34** | **0.053** |
| L lineage | 6 | 0.180 |
| N no-atlas | 2 | 0.325 |

A 3-trace subgroup is drawn as more precisely measured than the 34-trace whole. Five of ten
tiers have n <= 3. The footer warns only about n = 1.

**Fix.** Suppress intervals below about n = 8 and say so, or draw no intervals at all.

### S7. Per-trace intervals use a different unit from every other panel — MEDIUM — agent

Figure 02 resamples 5 reviewers (126 possible multisets); figures 01 and 03 resample traces.
Identical visual grammar, different inferential meaning, two panels apart. The reviewer-only
interval also omits item sampling variance: C3 is [0.697, 0.929] in the harness against
[0.587, 0.958] crossed. Median per-trace CI width is 0.200 against a total spread of 0.61 to
0.97.

### S8. The report's reliability sentence is false for alpha — MEDIUM — agent

"The four lowest-pass items are also four of the five lowest-agreement items." The four
lowest-pass items are BIO-5, BIO-6, DEC-1, VER-1. The five lowest by alpha are VER-1, BIO-3,
BIO-1, DEC-3, DEC-1 — an overlap of 2 of 4. BIO-3 (alpha -0.041, pass 0.958) and BIO-1
(alpha -0.040, pass 0.887) both sit below DEC-1 and BIO-6, and the report's table omits
exactly those two. The claim holds only for AC1, the statistic S5 disqualifies.

### S9. The simulated panel pools three model tiers that disagree — MEDIUM — confirmed

| | personas | overall judged |
|---|---|---|
| haiku | 2 | 0.967 |
| sonnet | 4 | 0.965 |
| opus | 4 | 0.895 |
| human | 5 | 0.854 |

Every item where the pooled simulated panel runs stricter than humans is Opus alone:

| item | pooled | haiku | sonnet | opus |
|---|---|---|---|---|
| DEC-4 | -0.147 | +0.103 | +0.023 | **-0.358** |
| BIO-7 | -0.059 | +0.006 | +0.045 | **-0.160** |
| DEC-5 | -0.046 | +0.082 | +0.026 | **-0.175** |
| VER-1 | -0.046 | +0.046 | +0.072 | **-0.204** |

Those four items carry the spread that produces r = 0.477 after the drop, so the correlation
is largely a model-tier artifact. This matches the existing project note that simulated
panels confound model tier with persona.

### S10. Per-item pass rates condition on a self-selected subset — MEDIUM — confirmed

Coverage = (Y+N)/all marks, over 170 cells per item.

| item | coverage | n(Y+N) | pass |
|---|---|---|---|
| BIO-6 | 0.376 | 64 | 0.609 |
| BIO-4 | 0.435 | 74 | 0.878 |
| DEC-4 | 0.512 | 87 | 0.897 |
| DEC-1 | 0.571 | 97 | 0.639 |
| BIO-5 | 0.665 | 113 | 0.558 |
| BIO-1 | 0.988 | 168 | 0.887 |

A 2.6x span, and coverage is reported nowhere. `r(coverage, pass rate)` = +0.505 across
items; `r(trace coverage, trace judged)` = +0.579. The three items the report leans on
hardest are three of the four lowest-coverage items, so their pass rates measure "when the
agent tried, did it succeed" while being read as "did the agent do this". N2 has the lowest
trace coverage of the 34 at 0.547, which is why its brief score is low.

### S11 to S15 — LOW to LOW-MEDIUM — agent

- **S11.** Majority-cell agreement of 77.8% has a 60.2% chance floor, so kappa = 0.444.
  32 of 510 human majorities and 15 of 510 simulated are ties, broken by insertion order,
  which is reviewer-id order. An undefined rule on 6.3% of cells.
- **S12.** The report states that verdict-group CIs overlap; `stats.py:191-194` stores no CI
  for those groups, so the check was never run. Recomputed, the conclusion survives.
- **S13.** `gwet_ac1()` computes pi_c as the pooled marginal instead of the mean of
  unit-level proportions. Maximum discrepancy 0.0003, so no reported number moves. Separately,
  `q` varies per item (13 items at q=4, DEC-7 and VER-1 at q=3) while `p_e` divides by (q-1),
  so per-item AC1 values are not on a strictly common scale yet share one axis.
- **S14.** DEC-4 rests on four reviewers: E2 abstained on all 34 of its cells. Marked nowhere.
  (confirmed)
- **S15.** `alpha_no_contam` is computed for all 15 items and read by nothing. Conversely the
  simulated CSV's own `contaminated` flag (120 of 5,100 rows) is ignored; filtering moves per-item
  simulated pass by at most 0.012.

---

## Visualization review

### Figure 01, pass rate by item — REBUILD

The interval is narrower than the disagreement the panel exists to show. The CI answers "how
much would this move with different traces", but a reader takes it as "how sure are we about
this item". (confirmed)

| item | plotted CI width | spread of the 5 reviewers | the five values | ratio |
|---|---|---|---|---|
| VER-1 | 0.098 | 0.41 | 0.59 0.97 0.65 0.82 1.00 | **4.2x** |
| BIO-4 | 0.136 | 0.42 | 1.00 0.58 1.00 0.78 1.00 | 3.1x |
| BIO-6 | 0.265 | 0.71 | 0.70 0.91 **0.20** 0.75 0.80 | 2.7x |
| DEC-6 | 0.121 | 0.30 | 0.70 0.97 0.73 0.79 1.00 | 2.5x |
| DEC-1 | 0.254 | 0.59 | 0.64 **0.26** 0.70 0.86 0.83 | 2.3x |

Also: coverage is invisible (BIO-6 rests on 64 of 170 marks, BIO-1 on 168, drawn
identically); DEC-4 is a four-reviewer item drawn as five; rows are sorted by the estimate,
so the extremes are selected on the noise the interval describes.

**Fix.** Keep one row per item. Swap in the crossed trace x reviewer interval. Overlay five
small open dots, one per reviewer. Add a coverage column at the right margin. Footnote DEC-4.

### Figure 02, pass rate by trace — SI

Asserts a 34-way ranking the data cannot support: median CI width 0.200 against a spread of
0.61 to 0.97, from a 5-cluster bootstrap. Several intervals clip at 1.0 with no boundary
mark. Different bootstrap unit from figures 01 and 03 under identical visual grammar.

**Fix.** Caterpillar plot in fixed benchmark-id order, crossed intervals, verdict as a
separate categorical strip.

### Figure 03, pass rate by tier — SI

Intervals from 2 to 4 clusters invert the true precision ordering (S6). The panel spends a
display item establishing a null.

**Fix.** Strip plot: one open dot per trace, 34 in total, jittered within the tier row, rows
sorted by n descending, a short tick at the tier mean, no intervals at all.

### Figure 04, rubric reliability — REBUILD

The best-drawn panel, carrying the most misleading implication. The 0.667 and 0.80 dotted
lines are Krippendorff thresholds and they run through the AC1 series: DEC-7 and BIO-3 cross
0.80 on AC1 while sitting at alpha 0.32 and -0.04 on the same row. The figure poses a
contradiction and supplies a benchmark that resolves it in favour of the series S5
disqualifies. Sorting by AC1 renders the alpha series structureless.

**Fix.** Add a third series: alpha on the collapsed Y/N/na scale, which shows per item how
much of the low agreement is n/a-code disagreement rather than disagreement about the agent.
(confirmed)

| item | alpha, 4 categories | alpha, n/a collapsed |
|---|---|---|
| BIO-7 | 0.526 | 0.735 |
| BIO-4 | 0.148 | 0.308 |
| BIO-6 | 0.088 | 0.216 |
| DEC-4 | 0.472 | 0.592 |

Restrict the threshold lines to the alpha rows. Sort by item family so neither series is
privileged. Give both pooled statistics an interval, or neither.

### Figure 05, reviewer answer mix — SI

Stacked bars are the wrong encoding for the one comparison the panel exists to make. Only the
first and last segments share a baseline, and the comparison that matters — E4's 112 n/a-item
marks against E2's 5 — requires reading a segment that starts at a different x in every row.
The two colours that must be distinguished are adjacent blues at 6 pt.

**Fix.** A dot matrix: five category rows, one dot per reviewer, one shared axis, everything
on a common baseline. Beside it, a rank-reversal slope chart showing reviewer rank under
`judged` against rank under `brief` (S2b).

### Figure 06, human vs simulated — KEEP, revise

The strongest result in the dataset, worst served by its figure. The footer prints the
drop-then-requote inside the panel, and the three dropped items are the three top rows. Gaps
are annotated to two decimals with no uncertainty, and four cannot be signed at all. Ten
personas across three model tiers collapse into one marker (S9).

**Fix.** Keep the dumbbell. Replace the right-margin numbers with a gap column: a narrow
second axis with a zero line and the bootstrap CI on (sim - human), so items crossing zero
identify themselves. Split the simulated marker by model tier. Delete the Pearson line.
Retitle to the measured effect: simulated reviewers pass the three failure-recognition items
0.34 to 0.37 more often than human experts.

### Figure 07, scoring rule — CUT

An algebraic identity (S2), forced three separate ways: no point can cross the diagonal, the
colour gradient is the gap itself, and the reported R2 is weaker than the zero-quality
counterfactual.

---

## Two panels that do not exist yet

### M1, coverage alongside quality — NEW, fold into panel 01

Two regions sharing a 15-item y axis, **sorted by coverage ascending** rather than by pass
rate, since figure 01 already carries the pass-rate order. Left region: grey bars for
coverage, axis 0 to 1.0, labelled "share of cells judgeable". Right region: the figure 01 dot
with its crossed interval, coloured by item family, dashed line at 0.854. A thin tie line
links each bar end to its dot.

Reader conclusion: the three lowest pass rates sit on three of the four items the agent most
often did not attempt, so they measure success-given-attempt, not whether the agent did the
thing.

### M2, the n/a coding disagreement — NEW, SI

A single normalised bar over the 199 cells carrying any n/a mark, in three segments: both
reviewers said n/a item, the two codes were mixed, both said n/a agent. The mixed band
(101 cells, 51%) sits in the **middle** deliberately, so it reads as the boundary between two
incompatible conventions rather than as a third kind of answer. Beneath it, a five-row dot
strip of each reviewer's na_item share of their own n/a marks, against a line at 0.5:
E4 0.90, E3 0.63, E5 0.36, E1 0.25, E2 0.06.

Reader conclusion: the two codes record which expert was marking, not a fact about the trace,
so any score treating one of them as a failure is scoring a habit.

---

## Figure set

**Main.** a = 01 rebuilt with M1 folded in; b = 04 rebuilt; c = 06 revised.
**Supplementary.** 02 rebuilt, 03 rebuilt, 05 rebuilt, M2.
**Cut.** 07.

Highest-value single change: put the five experts' own per-item values on panel a.

---

## What this changes in the manuscript

1. The headline interval widens from [0.826, 0.879] to about [0.81, 0.90] (S1).
2. The alpha placeholder should take 0.392, with 0.303 and 0.204 as a sensitivity row, and
   the caption must name the category space (S4).
3. The human-vs-simulated claim should rest on per-item differences with CIs, not on a
   correlation (S3), and should state the model-tier split (S9).
4. Per-item pass rates need coverage beside them (S10).
5. The reliability caveat cannot cite AC1 as corroborating alpha (S5, S8).

Figure 2 panels d and e descend from figures 01 and 06. Neither has a rendering or build
defect; both carry claims that need revising.

---

## Reproducing this

    cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-expert-eval/analysis/expert-reviewer-panel
    /home/yang-joon.kim/.conda/envs/litemind_env/bin/python   # has numpy, matplotlib

Everything above is derived from `outputs/marks_long.csv` and, for the comparison,
`agenticCRE/analysis/simulated-reviewer-panel/findings/v2/marks_long.csv`. The reviewer
agent's scratch scripts were not preserved. Re-derive any finding marked **agent** before it
reaches a manuscript.
