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

## Layout

```
harness/
  mkpackets.py           turns runs-run4.json into one readable text packet per run
  BRIEF.md               the reviewer brief every grader was given (the instrument under test)
  personas.json          the ten reviewers: expertise, blind spots, marking behaviour, model tier
  panel.wf.js            the orchestration workflow: grade, retest, audit, feedback synthesis
  analyse.py             reliability, discrimination, expertise gradient, test-retest
  scoring_rule.py        the run ranking under the brief's rule and under judgement alone
  figure.py              the evaluation figures
findings/
  INSTRUMENT-DEFECTS.md  defects found in the shipped instrument, before any grading
  REPORT.md              what the panel found, and the feedback for the organiser
  marks_long.csv         all 4,760 marks with the reviewer's reason, one row per (reviewer, run, item)
  stats.json             reliability, discrimination, per-run and per-reviewer statistics
  scoring_rule.json      the run ranking under both rules
  feedback/              three lenses over the reviewers' feedback on the rubric itself
  audits/                one per reviewer: consistency, drift, and whether the persona held
figures/                 the evaluation figures (png + pdf)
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
