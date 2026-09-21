# Compiling the reviewer scorecards

What to do when the CSVs come back. Written for the organiser. Every command
runs from `analysis/designbench-review`.

The examples below come from a synthetic two-reviewer dry run, so the numbers
are made up. The shapes are real.

---

## 1. Run it

Put every returned CSV in `testrun/inbox/`, then:

```bash
bash testrun/collect.sh
```

That is the whole procedure. The script finds the metadata itself: each
exported row carries a `build` column, so run4b scorecards load
`runs-run4b.json`. If the CSVs name a build whose export is missing, it stops
with exit 2 and says which build, rather than scoring against the wrong
corpus.

To report on a subset, name the files:

```bash
bash testrun/collect.sh testrun/inbox/kim.csv testrun/inbox/reviewer-a.csv
```

Paths are relative to `analysis/designbench-review`, not to `inbox/`. Bare
filenames exit 2.

Or call the tool directly, which is the same thing with the metadata explicit:

```bash
python3 score_report.py --meta runs-run4b.json testrun/inbox/*.csv
```

Exit codes follow the convention used across this directory: **0** the report
ran, **1** it failed, **2** you gave it nothing to do or nothing it could use.
A 2 is not a pass.

---

## 2. Check section 0 before reading anything else

Section 0 lists one line per file. Read it first, because everything after it
inherits any mistake here.

```
kim.csv     reviewer Yang-Joon Kim   45 marks, 0 notes, 0 flags | prescore: display
reviewer-a.csv    reviewer Reviewer-A    45 marks, 0 notes, 0 flags | prescore: display
rubric: 15 items | run set: 34 runs | metadata: runs-run4b.json
```

Three things to confirm:

- **One line per person, each with a distinct name.** Reviewers are identified
  by the name they typed, not by a slot. Two files showing the same name
  collapse into one reviewer and their marks overwrite each other silently.
  This is not hypothetical: it is why the slots were removed.
- **The metadata line names `runs-run4b.json`.** If it says `none`, the caveat
  and pre-fill context is missing and sections 4 and 5 will be wrong.
- **`prescore: display`.** Any other value means that reviewer's build entered
  pre-filled answers as real marks, which changes what section 4 means.

A file with no `_META` row is reported as "mode not recorded". Nothing is
assumed from the filename.

---

## 3. Section by section

### 1. Completeness

Marks present out of 510 per reviewer, then the unfinished runs. Use it to
chase people, and to decide whether a reviewer has enough coverage to enter
the agreement analysis at all.

### 2. Per-item distribution

One row per rubric item, across all reviewers:

```
item        Y    N   NA*  ABSTAIN    blank  marks   note
BIO-1       4    0     2        0        0      6
DEC-2       3    0     3        0        0      6    [6 pre-filled]
```

`NA*` pools `NA-item` and `NA-agent`. They are kept separate everywhere it
matters, and this column is a summary, not the analysis.

An item that is almost all `Y` is not necessarily a well-behaved item. It may
be an item that cannot discriminate. Read it alongside section 5.

### 3. Per-run summary

The same counts per run. A run where every reviewer answered `n/a` on most
items usually means the run produced nothing to grade, not that the reviewers
were lazy.

### 4. Pre-filled versus reviewer-made

Some cells ship with a pre-filled value shown as guidance. In `display` mode
it is never written into a mark, so every mark is the reviewer's own work.

They are still reported apart from the headline agreement, and the reason
matters: a mark a reviewer authored after seeing a suggested answer is real
work, but it is not independent evidence of agreement. Every reviewer saw the
same suggestion, so the anchoring does not cancel out between them.

The most useful thing in this section is the override list:

```
Reviewers who OVERRODE a pre-filled value (5) -- these are real findings:
   Yang-Joon Kim  L5/DEC-2  pre-filled Y -> marked NA-item
   Reviewer-A   P1/DEC-3  pre-filled NA-agent -> marked Y
```

A reviewer who looked at a suggested answer and disagreed has told you
something specific. Read those cells by hand.

### 5. Agreement

Split in two, deliberately.

**Headline, unanchored items** counts cells with two or more judgements and
lists the disagreements, worst first, with an even split ranking above a lone
dissenter. This is the number to quote.

**Fleiss kappa, per item** comes second, and needs care:

```
Kappa scope: 3 anchor run(s) (derived: the runs with complete overlap)
Fleiss kappa, per item:
   BIO-1     kappa -0.333   (3 subjects x 2 raters)
```

Read the `(subjects x raters)` on every line before reading the kappa. With
three subjects and two raters the statistic is unstable and can be strongly
negative from ordinary noise, which is what produced the figure above in a
synthetic run. **Negative kappa at small N means the sample is too small, not
that your reviewers are anti-correlated.** Do not put a per-item kappa in a
paper until the anchor set is large enough to carry it, and state the anchor
size next to any kappa you do print.

The anchor set defaults to the runs every reviewer scored. Override it when
you want a specific overlap:

```bash
python3 score_report.py --meta runs-run4b.json --anchor C1,P1,L5 testrun/inbox/*.csv
```

### 6. Free text and false-premise flags

Runs a reviewer marked as resting on a false premise, plus any note rows. A
false-premise flag is a claim about the **task**, not the agent, so treat it as
a possible defect in the benchmark. Two reviewers independently flagging the
same run is a strong signal to drop or rewrite that prompt.

### 7. Instrument feedback

Flags about the rubric and the page rather than the runs. An empty section
means either that nobody found the instrument at fault or that nobody used the
control. You cannot tell which from the report, so ask.

### 8. Marks with no comment, where the comment carries the meaning

Counts bare `N` and `n/a` marks. The costly ones are bare **n/a agent**:
nothing in the data then separates "nothing to measure, and rightly so" from
"the agent should have done this and did not". If that count is high, go back
to the reviewers while they still remember.

---

## 4. One decision the tool will not make for you

`NA-agent` means the agent never did the thing. Whether that counts as a
failure is a scientific judgement, so it is off by default:

```bash
python3 score_report.py --meta runs-run4b.json --na-agent-as-no testrun/inbox/*.csv
```

It changes **section 5 only**, by treating `NA-agent` as `N` when comparing
reviewers. Sections 2 and 3 keep the raw counts either way, so the
distribution tables do not move. In the synthetic dry run it took the headline
from 24 disagreements to 23, because cells where one reviewer said `NA-agent`
and the other said `N` stop counting as disagreements.

Run the report both ways. If the two disagree on your headline claim, say so in
the paper rather than picking the flattering one.

---

## 5. Before anything is published

The scorecards carry the **reviewer's real name**, because that is how files
are told apart. A supplement needs pseudonyms instead.

There is no mapping step yet. Add one to `score_report.py` when you have real
files to test it against, so `Yang-Joon Kim` becomes `R1` on the way in. Do not
hand-edit the CSVs: the name appears in every row, and a partial rename
produces two reviewers out of one, which is the failure this instrument was
changed to prevent.

For the page itself, build the scrubbed copy rather than the internal one:

```bash
DBRV2_SCRUB=1 DBRV2_OUT=designbench-review-v3.html python3 make_review_v2.py
```

The internal build quotes real shell transcripts, so it carries our filesystem
paths, our usernames and a colleague's home directory in reviewer-visible
markup.

---

## 6. If a reviewer says they lost work

Marks live in that reviewer's browser under `designbench:run4b:<slot>`, not in
the file. Ask them to check DevTools, Application, Local Storage on the page.

What is recoverable: a closed tab, a quit browser, a reboot, a moved file. All
verified in Chrome.

What is not: a different computer, a different browser, a private window, or
cleared site data. In those cases the only copy is whatever CSV they already
exported, which is why the email asks them to export at the end of every
sitting.

Chrome is the only browser this was tested in. If a reviewer on Safari or
Firefox reports anything odd about saving, believe them.
