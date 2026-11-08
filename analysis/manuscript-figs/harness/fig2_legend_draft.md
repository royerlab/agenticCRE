# Figure 2 legend (draft)

The Figure 2 panels no longer carry their titles, their caveats or their method lines. This
draft holds that text for the manuscript caption. Section 2 lists each removed string
verbatim, so nothing is lost. Legend a also carries every sentence that `panel_fig2a.py`
prints under "CAPTION MUST SAY" on each build; rebuild the panel and compare before the
caption is final.

## 1. Draft legend

**Figure 2 | Decision quality of the agent at scale.**

**a**, CRE-DesignBench: 34 expert-authored tasks across 9 strata. Each mark is one task,
drawn at one size and coloured by the verdict that the run itself recorded: green disc,
feasible (18); sky disc, resolution-limited (11; the oracle cannot resolve the target);
amber triangle, label unresolved (2; the atlas carries no such label); vermillion diamond,
biology impossible (2; the request contradicts the biology); dashed grey ring, no verdict
(1; the run stored no conclusion). The last two are answers, not lesser grades. In each row
the tasks run best first from the left, and one mark is one task, so a row states its own
size: objective/oracle 3, combination 4, lineage 6, temporal 4, cross-species 4, no-atlas
tissue 2, plain 5, false premise 3, specificity 3. The strata are ordered by the share the agent called feasible,
ties by n. A thin open ring is drawn over the mark of each of the 3 tasks on which
the agent emitted no design and recorded a reason for it. The ring shows an action and the colour shows a verdict: only
2 of the 3 recorded biology impossible (F2, false premise; S1, specificity). X2
(cross-species) declined on an oracle-capability gap and recorded resolution-limited,
because the only supported mouse oracle scores no pancreatic beta cell, so it is drawn as
the verdict it wrote, a ringed sky disc. The two counts therefore cover different tasks:
3 marks carry the ring and 2 carry the diamond. The rings are not the runs that returned
nothing: 11 of the 34 runs emitted no sequence, because a run can report a resolution limit,
return no design and decline nothing. A reviewer read the 3 declined runs independently and
agreed with each verdict. That reading is recorded in the review session, not in
runs-run4b.json, which has no such field, and it is a different check from the expert
grading in b, which scored all 34 traces against the 15-item rubric. Feasible records that
the run produced a design, not that the design was checked: 3 of the 18 record a limitation
naming a lesser rank in their own conclusion block (F3, out of range; S5, biologically
unreachable; N1, scored only indirectly), and the panel draws them as it draws the other 15.
The benchmark covers 30 zebrafish, 3 human and 1 mouse task. All 4 non-zebrafish tasks form
the cross-species stratum, which is why that row names them and no mark carries a species
colour.

**b**, Five human reviewers graded the 34 agent traces on 15 rubric items. Each point is one
rubric item, labelled with one or two words of the rubric's own short wording, which the SI
table keys to the item code and the full question: inter-rater agreement (Gwet's AC1 over yes, no and not-applicable marks) on x,
and judged pass rate, yes/(yes+no), on y. Purple circles: the 6 conditional items, whose
rubric states a precondition. Grey squares: the 9 unconditional items. Ticks on the axes
mark the group medians, and each p value sits between the two medians it compares
(one-sided rank-sum tests). The dashed line marks the overall pass rate, 0.854. Conditional
items show lower agreement (median 0.27 against 0.75; p = 0.0038), and their lower pass rate
is inconclusive (median 0.76 against 0.91; p = 0.0723). Applicability was inferred from the
marks and not recorded. AC1 correlates with the share of not-applicable marks (r = −0.88
over 15 items, −0.66 over the 9 unconditional items), so agreement is not separated from
applicability. The reviewers are co-authors, and the study holds one system, one rubric and
no baseline. Per-item values and their intervals are in the SI: 95% percentile bootstrap
resampling the 34 traces with the 5 reviewers held fixed; 1,000 resamples for AC1, 2,000
for a per-item pass rate; seed 20261005.

## 2. Strings removed from the panels, verbatim

| Panel | Removed string | Where it went |
|---|---|---|
| a | CRE-DesignBench: 34 expert-authored tasks across 9 strata | legend a, first sentence; the composer sets the label "CRE-DesignBench" |
| b | Conditional items: lower agreement, pass-rate inconclusive | legend b, the two median sentences; the composer sets the label "Human grading" |
| b | 6 conditional items: rubric states a precondition | legend b; round 12 took the count off the key too, which now reads "conditional items" |
| b | 9 unconditional items | the key reads "unconditional items"; the 9 is in legend b |
| b | BIO-1 ... VER-1, the fifteen item codes | replaced on the panel by one or two of the rubric's own words; the SI table keys them |
| a | 3 4 6 4 4 2 5 3 3, the nine stratum sizes at the row ends | legend a; one mark is one task, so the lattice states them |
| b | applicability inferred from marks, unrecorded | legend b |
| b | r(AC1, not-applicable share) = -0.88 (15 items), -0.66 (9 unconditional) | legend b |
| b | not separated from applicability | legend b |
| b | co-author graders, one system, one rubric, no baseline | legend b |
| b | 95% percentile bootstrap resampling the 34 traces with the 5 reviewers held fixed; 1,000 resamples for AC1, 2,000 for a per-item pass rate; seed 20261005 | legend b, last sentence |
| b | per-item values: SI | legend b, last sentence |
| b | Gwet's AC1 (yes/no/not-applicable marks) | the panel keeps "Gwet's AC1"; the categories went to legend b |
| b | judged pass rate, yes/(yes+no) | the panel keeps "judged pass rate"; the formula went to legend b |
| b | one-sided rank-sum p = 0.0038 (and p = 0.0723) | the panel keeps "p = 0.0038" and "p = 0.0723"; the test name went to legend b |

## 3. Manuscript quotes, re-read against main at bf4f163 on 2026-11-08

- `methods.tex: "three strata hold prompts built to be unsatisfiable"`, which stood over
  `DECLINED` in `panel_fig2a.py`: **stale at bf4f163.** No section of the manuscript holds
  that sentence, and `unsatisfiable` appears nowhere in it. methods.tex says "The task
  table records no ground-truth answer for any prompt, so it does not state which prompts
  admit a correct design."
- `the 3 prompts that the benchmark was built with no correct design, one from each
  unsatisfiable stratum`, which stood in legend a above: **stale at bf4f163**, by the same
  sentence. Legend a now uses the Figure 2 caption's own wording on main: "The three tasks
  on which the agent emitted no design, with the reason it recorded in each case. Two are
  recorded as biology impossible and one as a capability gap."
- 0.854, the 6-and-9 split, seed 20261005, 18 / 11 / 2 / 2 / 1 and 30 / 3 / 1: **checked
  at bf4f163: all hold.** 18 / 11 / 2 / 2 / 1 is live in the Figure 2 caption only; the
  body sentence that carried it is commented out.
- The full table of these checks is in `out/Fig2/legend.md`, section 5.

## 4. Rulings and open points

- 2026-11-08, the author: 8 pt for a panel letter and for a header, 6 pt for everything
  else, no 7 pt and no 9 pt. The 2026-10-22 comments acted on in this round: the nine
  stratum counts left panel a, and panel b's item codes became abbreviated rubric wording.
- 2026-11-04, the author: Avenir Light 8 pt lowercase letters, each with a short label;
  the referee findings that were not applied stay unapplied; the independence limit
  ("co-author graders, one system, one rubric, no baseline") appears in the legend only.
- Open: "The last two are answers, not lesser grades" is the wording of the requirement
  that `panel_fig2a.py` prints. Check which two verdicts it means before the caption is
  final.
- Use the true minus sign (U+2212) in "−0.88" and "−0.66" in the typeset legend.
