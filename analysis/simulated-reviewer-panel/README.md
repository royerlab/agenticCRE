# Simulated reviewer panel — CRE-DesignBench build `run4`

Ten simulated zebrafish biologists, spanning a rotation student to a twenty-year group
leader, each graded all 34 agent traces in CRE-DesignBench build `run4` on the shipped
14-item rubric, independently and without seeing each other's marks.

The purpose is **not** to score the agent. It is to find out whether the review instrument
works before seven real biologists spend a week on it: which items reviewers agree on, which
items carry no information, where expertise runs out, and what the rubric does not ask.

---

## What this is, and what it is not

**It is a dry run of the instrument.** Every number here is a property of the rubric and the
review page, measured under reviewer heterogeneity that we manufactured on purpose.

**It is not evidence about real inter-rater agreement.** The ten reviewers are language
models given a persona, not ten people. Telling a model to reason like a rotation student
does not make it one; it makes it act like one. Two things were done so the seniority
gradient is more than costume, and both are stated in the results rather than assumed:

1. **Capability was varied, not only the prompt.** Band 1 ran on Haiku at low reasoning
   effort, band 5 on Opus at extra-high effort, with a monotone ladder in between. That is a
   real difference in what each reviewer can do, not a described one.
2. **A per-reviewer audit asks whether the persona held.** One agent per reviewer reads that
   reviewer's own 34 sheets and reports whether the mark pattern matches the stated profile —
   a junior who abstains on nothing, or a motif expert who abstains on every motif item, is a
   sign the persona did not take. That verdict is reported alongside the statistics.

Read every agreement number as *"how much does this item survive reviewer heterogeneity of
roughly this shape"*, and not as *"seven biologists will agree this much"*.

---

## The design

| | |
|---|---|
| Traces graded | 34 (`run4`; X4 and X5 excluded by the build's own default) |
| Rubric items | 14 — BIO-1, BIO-2, BIO-7, BIO-3, BIO-4a, BIO-4b, BIO-5, BIO-6, DEC-1, DEC-3, DEC-4, DEC-5, DEC-6, VER-1 |
| Answer values | 5 — `Y`, `N`, `na_item`, `na_agent`, `abstain` |
| Reviewers | 10, in five seniority bands of two |
| Score sheets | 340, fully crossed: every reviewer graded every run |
| Replicates | 24 — three reviewers re-read eight runs blind, for within-reviewer self-agreement |
| Agents | 377 grading, retest, audit and synthesis agents in one workflow |

**One agent per (reviewer, run).** Each grading agent sees exactly one trace and nothing else.
That removes the order effect and the end-of-set fatigue the reviewer guide warns about, so
the disagreement measured here is item ambiguity rather than reviewer drift. The replicate
arm is what puts a floor under it: the same reviewer reading the same trace twice sets the
ceiling that between-reviewer agreement can be judged against.

**The scoring rule is the instrument's own** (`harness/BRIEF.md` §1): `Y` passes; `N` and
`na_agent` count as fail; `na_item` and `abstain` are excluded.

---

## What it found

Full detail in [`findings/REPORT.md`](findings/REPORT.md) and
[`findings/INSTRUMENT-DEFECTS.md`](findings/INSTRUMENT-DEFECTS.md).

1. **The scoring rule inverts the run ranking.** `na_agent` counted as No explains 93% of the
   between-run variance (r = −0.964), and the brief's score correlates with the reviewers' actual
   `Y`-versus-`No` judgements at r = +0.09. Two runs drew zero `No` marks from any reviewer and
   still rank near the bottom.
2. **Six of the fourteen items carry no information.** BIO-7 never varies at all. VER-1 and DEC-6
   carry 71% of every adverse judgement in the study.
3. **The reviewer instructions in the Drive bundle were written for build `run3`** and shipped with
   `run4` unchanged — a defect list for a defect this batch does not have, and worked examples
   describing events that did not occur. The panel independently refuted two of them from the
   traces.
4. **BIO-6 is the best item on the sheet** (α = 0.82) and it is the newest. VER-1 carries the most
   signal and is the least reliable (α = 0.18).
5. **Two items are missing**, named by nine and eight of the ten reviewers across all five bands:
   one grading the decision to refuse, one grading the objective's background panel.

## Two versions

The rubric was rebuilt between the two rounds, so the two studies are not comparable item by item
and are kept apart.

| | V1 | V2 |
|---|---|---|
| Rubric | **14 items** (BIO-1…BIO-7, DEC-1, DEC-3–DEC-6, VER-1) | **15 items** (BIO-1…BIO-7, DEC-1…DEC-7, VER-1) |
| Portal build | `98a45a27…`, 8 Sep | `6795888f…`, 11 Sep |
| Source read | packets built from `runs-run4.json` | panes read from the rebuilt page |
| Console | `reviewer-panel-console-v1.html` | `reviewer-panel-console-v2.html` |
| Findings | `findings/v1/` | `findings/v2/` |
| Figures | `figures/v1/` | `figures/v2/` |

**What changed between them.** Seven items are a pure relabel — same question, same hint — under
new codes: BIO-1, BIO-2, BIO-4←BIO-3, BIO-6←BIO-4b, BIO-7←BIO-6, DEC-2←DEC-4, DEC-3←DEC-5. Four
keep the question but changed the hint: BIO-3←BIO-7, BIO-5←BIO-4a, DEC-1←DEC-3, DEC-4←DEC-6. Four
are new: **DEC-5** *Is the rationale sound?*, **DEC-6** *Does its confidence match the evidence?*,
**DEC-7** *Are the limitations noted and reasonable?*, and a reworded **VER-1** *Did it check as
widely as it claimed?* Three were dropped, including *Did it justify its choice of target?*

V2 re-grades all 15 items rather than carrying the 7 identical ones forward. Marks made on a
14-item sheet are not interchangeable with marks made on a 15-item one — V1 itself found that
neighbouring items change judgements — and a statistic mixing carried-over and fresh marks would
be confounded. The agent count is the same either way, because a reviewer must read the whole run
to mark any item.

`findings/INSTRUMENT-DEFECTS.md` and `findings/PORTAL-READINESS.md` sit above the split: they are
about the portal, not the rubric.

## Handoff to the real-expert round

This study is finished. What follows is what the human-reviewer round should reuse, and what it
should not.

**Reuse the instrument review, not the marks.** `findings/PORTAL-READINESS.md` carries a 13-item
fix list for the review page, ordered by what each fix unblocks. Items 1 to 3 were still open when
this study closed. Check them against the current build before you send the page out; the file
records the build md5 each finding was measured against, so a stale finding is detectable rather
than silent.

**The contamination list transfers.** Twelve (run, item) pairs have a rubric hint that names that
run and states what the reviewer will find. They are listed in `findings/v2/stats.json` under
`contaminated`, and they will contaminate human marks exactly as they contaminated simulated ones.
One of the twelve is worse than contaminated: the `BIO-7` hint asserts that run P4 targeted the
`blood island` track, and P4 put that track in its off-target list instead.

**What the simulation predicts, and what to check against it.** Six of the fifteen items almost
never failed a run. If the human panel also never fails them, the items are not discriminating and
the agreement figure for them carries no information either way. Two items, `DEC-4` and `VER-1`,
carried most of the adverse marks. The `n/a` code ambiguity is the defect most likely to show up
again: 56 per cent of `na_agent` marks sat in a cell where another reviewer coded the same fact
`na_item`, and one of those two codes counts as a failure while the other does not.

**The analysis code needs one adapter.** `harness/v2/build_v2.py` reads one JSON sheet per
(reviewer, run) and emits the statistics and the console data. Human marks arrive as a CSV export
from the scoring sheet instead. Write a converter from that CSV to the per-sheet JSON shape and
everything downstream runs unchanged, including `harness/v2/console_v2.py`.

**Do not pool the two rounds.** The simulated reviewers are language models following a written
profile. Their agreement figures describe the rubric item, not the human panel, and the seniority
band is confounded with model capability by design. Report the two rounds separately.

## Layout

```
harness/
  mkpackets.py           runs-run4.json -> one text packet per run (V1)
  extract_panes.py       the built page -> one pane text per run (V2)
  BRIEF.md               the V1 instrument, 14 items
  personas.json          the ten reviewers: expertise, blind spots, behaviour, model tier
  panel.wf.js            V1 workflow: grade, retest, audit, feedback
  format.wf.js           portal readability panel (3 reader types x 12 runs)
  parse.wf.js            portal parseability panel (the 10 reviewers, 2 panes each)
  analyse.py             reliability, discrimination, expertise gradient, test-retest
  scoring_rule.py        the run ranking under the brief's rule and under judgement alone
  figure.py              the evaluation figures
  v2/
    BRIEF_V2.md          the V2 instrument, 15 items
    rubric15.json        the 15 items with labels and hints, read from the builder
    panel_v2.wf.js       V2 workflow
findings/
  INSTRUMENT-DEFECTS.md  defects in the shipped instrument, found before any grading
  PORTAL-READINESS.md    the portal review: layout, parseability, and the fix list
  v1/ , v2/              REPORT.md, marks_long.csv, stats.json, feedback/, audits/
figures/
  portal/                rendered screenshots of the review page
  v1/ , v2/              the evaluation figures
reviewer-panel-console-v1.html , -v2.html   browsable: every mark and every reason
outputs/                 gitignored: run packets and raw score sheets
```

`results/` is not used as a directory name here — a rule at the root of the repo ignores it.

## Reproducing

```bash
python3 harness/mkpackets.py <scratch>/packets     # needs the agenticCRE-cre-designbench worktree
# then run harness/panel.wf.js through the Workflow tool
python3 harness/analyse.py
/path/to/gReLu/bin/python harness/figure.py        # matplotlib lives in the gReLu env
```

The source of truth for the traces is
`agenticCRE-cre-designbench:analysis/designbench-review/runs-run4.json`.
