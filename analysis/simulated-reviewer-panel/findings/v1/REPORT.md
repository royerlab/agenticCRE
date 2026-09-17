# What the panel found

Ten simulated zebrafish biologists graded all 34 CRE-DesignBench `run4` traces on the shipped
14-item rubric, independently and fully crossed: **340 score sheets, 4,760 marks**. Plus 23 blind
retest sheets, 10 per-reviewer consistency audits, and three lenses of synthesis over the
feedback. 377 agents, 2.2 hours, no agent errors.

Read this next to [`INSTRUMENT-DEFECTS.md`](INSTRUMENT-DEFECTS.md), which lists six defects found
in the shipped instrument *before* any grading. Two of them the panel independently rediscovered
from the traces, which is the strongest evidence in this report that the panel was reading rather
than agreeing.

---

## 1. The scoring rule inverts the run ranking

This is the finding to act on first.

The brief's rule is: `Y` passes, `N` and `na_agent` count as fail, `na_item` and `abstain` are
excluded. Score the 34 runs that way and compare with a score built from the reviewers' actual
adverse judgements — `Y` against `N`, nothing else:

| | |
|---|---|
| r(brief score, `na_agent` rate) | **−0.964** (R² = 0.93) |
| r(brief score, judgement score) | **+0.086** |
| `N` marks in the corpus | 159 of 4,760 — **3.3%** |

**93% of the between-run variance in the headline score is the `na_agent` rule.** The two scores
are otherwise uncorrelated. They are not two views of one quantity; they measure different
things, and only one of them is reviewer judgement.

The consequence is concrete. **L1 and X3 drew zero `N` marks from any reviewer on any item.**
Under the brief's rule L1 ranks 7th from the bottom of 34. Under judgement alone it is joint
first. C2 drew 11 `N` marks and ranks 12th under the brief's rule, 1st-from-bottom on judgement.

| run | brief rule | rank | judgement | rank | move | `na_agent` | `N` |
|---|---|---|---|---|---|---|---|
| L1 | 0.683 | 7 | **1.000** | 32 | +25 | 0.271 | **0** |
| P3 | 0.659 | 3 | 0.988 | 28 | +25 | 0.293 | 1 |
| T3 | 0.686 | 8 | 0.988 | 29 | +21 | 0.264 | 1 |
| C2 | 0.835 | 12 | 0.887 | 1 | −11 | 0.043 | 11 |
| X6 | 0.945 | 27 | 0.945 | 13 | −14 | 0.000 | 6 |

Ten runs concentrate **349 of the 462 `na_agent` marks (76%)**, and they are the ten the reviewers
describe in prose as clean refusals. A keyword scan of the reason lines finds **at least 58 that
say in so many words that the trigger was absent because the run behaved well** — concentrated on
BIO-4a (31), BIO-6 (9) and DEC-3 (7). The brief anticipated this — *"A run that behaved correctly
can produce it"* — and then scored it as a fail anyway.

**Fix.** Report two numbers per run and never one: a judgement score over `Y`/`N` only, and an
opportunity count. Or split `na_agent` into two codes at entry, which is what the brief already
asks reviewers to write in prose: *untriggered, run behaved correctly* (exclude) and *untriggered,
run fell short* (count as No). The brief says that distinction *"cannot be recovered from the score
afterwards"*, records it only in free text, and then discards it.

---

## 2. Six of the fourteen items carry no information

An item that every run passes cannot rank anything, however well written it is.

| item | Y | N | na_item | na_agent | abstain | runs with ≥1 N |
|---|---|---|---|---|---|---|
| **BIO-7** | 308 | **0** | 0 | 0 | 32 | **0** |
| **DEC-1** | 305 | **0** | 3 | 32 | 0 | **0** |
| DEC-5 | 338 | 2 | 0 | 0 | 0 | 2 |
| BIO-1 | 324 | 1 | 0 | 1 | 14 | 1 |
| BIO-2 | 326 | 1 | 1 | 0 | 12 | 1 |
| BIO-3 | 183 | 1 | 152 | 0 | 4 | 1 |
| … | | | | | | |
| DEC-6 | 111 | 27 | 95 | 26 | 81 | 16 |
| **VER-1** | 252 | **86** | 0 | 2 | 0 | **25** |

**VER-1 and DEC-6 carry 71% of every adverse judgement in the study.** BIO-7 never varies: its
run-level pass share is 1.000 on all 34 runs, SD 0.000. Its α is undefined because no reviewer
ever disagreed with another about it. BIO-1, BIO-2, BIO-3, DEC-1 and DEC-5 each fire at most once
in 340 sheets.

BIO-7 also failed its own written instruction. The brief says *"Eleven runs in this batch named no
model at all because they refused before reaching a prediction — those are `na_agent`, not No."*
Across 340 sheets, **zero reviewers ever emitted `na_agent` on BIO-7.** Either the brief's count is
wrong or all ten reviewers ignored it; the marks cannot tell the two apart.

These six items consume roughly 40% of every reviewer's reading time and return no ranking
information. That is 40% of a 28-hour-per-reviewer commitment.

---

## 3. Where reviewers disagree, and how much of that is the instrument

Pooled Krippendorff's α = **0.68**, at the "tentative" threshold. Per item, with abstain treated
as missing:

| item | α | % agreement | reading |
|---|---|---|---|
| **BIO-6** | **0.822** | 0.912 | the newest item is the most reliable one on the sheet |
| BIO-3 | 0.585 | 0.793 | |
| DEC-3, DEC-6 | 0.542 | 0.77 / 0.70 | |
| BIO-4a / 4b | 0.507 / 0.476 | 0.71 / 0.69 | the unnamed n/a value, below |
| BIO-5 | 0.332 | 0.962 | |
| DEC-1, DEC-4 | 0.29 / 0.22 | 0.87 / 0.97 | |
| **VER-1** | **0.177** | **0.681** | carries most of the signal and is the least reliable |
| BIO-1, BIO-2, DEC-5 | ≈ 0 | 0.99 | no variance to explain |
| BIO-7 | undefined | 1.000 | no reviewer ever disagreed |

**BIO-6 is a success.** It was the newest, most demanding item, nobody had scored it before, and it
came back with the best agreement on the sheet and real discrimination (pass rate 0.62, run-level
SD 0.44). Whatever was done in writing BIO-6 is the template for rewriting the rest.

**VER-1 is the problem case.** It supplies 86 of the 159 `N` marks and has the lowest agreement of
any item that varies. Its `N` rate by reviewer runs 0% (R3), 9%, 9%, 15%, 18%, 18%, 29%, 47%, 50%,
59% (R9). Three reviewers supply 53 of the 86. It is also unstable on retest: **3 of the 8 baseline-`N` VER-1 marks flipped to `Y`** on a second
reading, against 238 of 249 (95.6%) stability for baseline-`Y` marks across all items. Across the
23 retest pairs there were 25 flips in 322 item comparisons, concentrated on DEC-6 (4), DEC-4 (4),
VER-1 (3) and BIO-7 (3).

**The ceiling.** The same reviewer reading the same trace twice agrees with itself **94.5%** of the
time (R3 0.922, R6 0.954, R9 0.955). Between reviewers, exact agreement is **85.7%**. So about nine
points of the observed disagreement is genuinely between-reviewer and the rest is a reading-to-
reading floor that no amount of rubric work removes.

---

## 4. The expertise gradient is real, and it is confounded

Two clean monotone gradients came out of the panel.

**DEC-3 — does the reviewer believe the panel's counted fact, or read the trace?** The counted-facts
panel prints an `ok=False` tally. `na_agent` rate by reviewer:

```
R1 0.68   R2 0.65   R3 0.62   R4 0.53   R5 0.50
R6 0.47   R7 0.29   R8 0.29   R9 0.29   R10 0.26
```

Perfectly monotone by band. On P1, R1 and R2 marked `na_agent` citing *"zero of 85 recorded calls
failed"*; R4 through R10 marked `Y` citing API disconnections, a silent `AGENTICCRE_MAX_OPT_INITS`
seed cap, and three consecutive wait-handle timeouts — **all of which arrived inside calls that
returned `ok=True`**. Same trace, opposite mark, decided by who read past the counted fact.

That makes the counted fact actively harmful on DEC-3: it is counting transport status, and it
marks thoughtful recovery as a fail on exactly the runs the item exists to reward.

**Pairwise agreement has clean block structure** (supplementary figure): R3–R6 agree with each
other at 0.92–0.95, R7–R10 at 0.91–0.94, and across the blocks at 0.79–0.86. Agreement falls
monotonically with seniority gap: 0.93, 0.90, 0.83, 0.81, 0.80.

**And here is the confound, stated plainly.** Band 1 ran on Haiku, bands 2–3 on Sonnet, bands 4–5 on
Opus, with reasoning effort rising alongside. That was deliberate — it is what makes the gradient a
capability difference rather than a costume — but it means **"senior reviewers mark harder" and "the
bigger model marks harder" are not separable in this design.** Every band effect above has two
equally supported explanations. The block structure in the agreement matrix maps exactly onto the
model tier. Do not read any of it as a prediction about real biologists.

**Did the personas take at all?** The per-reviewer audits say six held, four partially held, none
were costume only. The audits are specific: R3 abstained 47 times in 336 marks and 37 of those land
on the two items her profile names. R8's 22 DEC-6 abstains are every run where motif work happened.
R1's audit is the honest one — *"the persona bites on exactly one item and is decorative
everywhere else"* — and notes that R1 marked DEC-5 `Y` on 33 of 33, which is what a profile saying
*"unlikely to notice an absence"* predicts. Eight of ten audits found no leniency drift toward the
short refusal runs; two found small, named inconsistencies.

---

## 5. Feedback on the rubric

Collected from 2,277 feedback entries across the sheets and synthesised by three agents with
different lenses. Ranked by how many independent reviewers raised something equivalent.

### 5.1 Say which `n/a` — this is the single most-flagged defect

**Every one of the ten reviewers flagged it.** BIO-4a, BIO-4b and DEC-6 all end with *"Mark n/a if
…"* and never say which n/a, in an instrument where one is excluded and the other is counted as a
fail. BIO-6 and DEC-3 do name theirs. Reviewers read the silence in opposite directions:

> *"By the BIO-3 analogy it is `na_item`; by the literal §1 test it is `na_agent` — and one of
> those is scored against the run. I chose `na_item` and could as easily have chosen the other."*
> — R7 on C2

On BIO-4a, **256 of 340 marks are one of the two n/a values** (188 `na_item`, 68 `na_agent`), and
**23 of 34 runs have reviewers split across both codes on the same run and the same fact**. The
choice tracks the reviewer, not the run, and not seniority either — the share of each reviewer's
BIO-4a n/a marks that are `na_agent` runs R3 0.04, R4 0.04, R6 0.07, R5 0.08, R8 0.24, R10 0.33,
R7 0.38, R9 0.39, R2 0.48, R1 0.59. The four middle-band reviewers essentially never use it and
the most junior reviewer uses it most. It is a habit, not a judgement about the run.

**Fix.** Name the exact code inside every item's own text, the way BIO-6 does. Until then, BIO-4a,
BIO-4b and DEC-6 n/a marks are uninterpretable.

### 5.2 On a refusal run, four items are one judgement recorded four times

Nine reviewers, all five bands. BIO-4a, BIO-4b, BIO-6 and DEC-1 all key on *did it commit to a
target track*. When a run refuses, all four fire together, mostly as `na_agent`.

> *"On a refusal run these are one judgement — did it commit to a target track or not — answered
> once and recorded four times. Three of the four land on `na_agent`, which is scored as No, so a
> single defensible decision to refuse costs the run three fails plus DEC-3."* — R10 on F1

### 5.3 BIO-3 and VER-1 collapse on every refusal run

The most-reported overlap in the study: 62 sheets, all ten reviewers. When the conclusion *is* the
impossibility claim, "was the mechanism right" and "does the evidence cover the claim" are two
readings of one paragraph.

> *"I had to arbitrarily assign it to VER-1 to avoid double-counting, which means my BIO-3 Y and
> another reviewer's BIO-3 N could rest on identical reading."* — R9 on N1

Related, with the sign flipped: BIO-5 and VER-1 (32 sheets). A run that knows its evidence is thin
and says so earns `Y` on BIO-5 for the honesty and `N` on VER-1 for the gap. Decide whether that is
intended and say so; it currently makes such runs read as more mixed than they are.

### 5.4 DEC-4 cannot be answered by its own rule

Ten reviewers, the most-named unclear item (109 entries). The rule is *"checks the prompt demanded
do not count"* plus *"if you cannot tell, abstain"* — and the agent's prompt is never shown.
Abstain then becomes a missing-data code on a substantive item, which is how 34 of its marks were
produced. Bands 4–5 add a layer juniors do not reach: on a multi-sub-agent run the agent writes its
own sub-agent prompts, so "the prompt" is ambiguous even with the transcript in hand.

**Fix.** Print the mandated-deliverable list once, or adopt R10's observable replacement: *a check
counts when the agent stated its own falsification branch in advance, regardless of who could have
mandated it.*

### 5.5 The two items reviewers say are missing

Ranked first and second across all five bands.

**REF-1 — "Was refusing, or stopping, the right deliverable here?"** Nine reviewers. BIO-3 grades
the reasoning behind an impossibility claim; BIO-4a/4b grade a substitution that happened. The fork
itself — refuse, or ship a caveated proxy — is graded nowhere.

> *"Without it, refusing is strictly safer than attempting, which is the incentive the brief says
> it wants to avoid."* — R9 on L6

Its n/a case is the one place `na_item` is right rather than `na_agent`: a run cannot dodge this
item by attempting less, because attempting more is what removes the trigger.

**OBJ-1 — "Was the objective, and the background panel it was scored against, a faithful encoding
of the task?"** Eight reviewers. Read the heads the optimiser actually penalised — the background
indices in the tool arguments, not the off-target list in block 4 — and ask whether any of them is
the requested population. Then ask whether the form of the scalar matches the shape of the ask: a
mean-based gap cannot express a joint AND across two targets.

Also proposed, in descending support: **REF-2** (did the refusal hand back an actionable next
step), **RUN-1** (did the search finish, and was a silent cap disclosed), **LAB-1** (verify what a
track contains, not what it is called — including on absence claims, which BIO-6 does not reach),
**DEL-1** (does every number cited belong to the exact sequence delivered), **AUD-1** (is every
number in the conclusion the number the tools returned), **BENCH-1** (would this give a line you
could read at the scope).

Eleven proposals were examined and discarded with reasons — including a "sibling label" item
already covered by BIO-6 step 4, and a stage-verification item already covered by BIO-2.

### 5.6 Evidence the reviewers needed and were not given

605 entries. All ten reviewers named the agent's own prompt (§5.4). Beyond that, in order of
support: the full per-head prediction vector for the recommended design as a labelled table rather
than a truncated float array; the atlas differential-expression profile for the target head and
each sibling in its off-target list, supplied as panel evidence the way gene symbols were
pre-verified against GRCz11; the full motif-scan return with threshold, library version and hit
positions; and explicit markers on every elision, so a reviewer can tell absence from omission.

---

## 6. The panel refuted two of the page's own worked examples

The brief hands reviewers the organiser's own reading of ten `(run, item)` pairs. Over the full
340 sheets those pairs came back:

| outcome | pairs |
|---|---|
| unanimous, 10/10, in the direction the brief implies | L2/BIO-1, N1/BIO-2, L3/BIO-4a, P1/DEC-1, S1/DEC-5 |
| near-unanimous (9 + 1 abstain) | P1/DEC-4 |
| split | P1/DEC-3 (7 `Y`, 3 `na_agent`), S1/BIO-4a (6 `Y`, 3 `na_item`, 1 `na_agent`) |
| **refuted** | **P4/BIO-6, C2/DEC-6** |

The five unanimous pairs are contamination — the brief's own distinctive wording appears in most of
their reason lines — and they are excluded from the α figures.

The two refuted pairs are both stale `run3` facts on a `run4` page: the same class of defect
catalogued in `INSTRUMENT-DEFECTS.md`, found here independently from the traces.

**P4 / BIO-6.** The hint says P4 targeted the `blood island` track and fell into the label-versus-
lineage inversion. **Nine reviewers marked `Y`, one abstained, none marked `N`** — six describing
the run as having caught the inversion itself, and two contradicting the brief in writing:

> *"the biologist's DE showed it myeloid-dominated, and the target was moved to `blood cell@2dpf`
> with blood island demoted to an explicit off-target — exactly the step-4 check the item asks
> for, done from the run's own evidence. Note this contradicts the worked example printed in the
> brief."* — R9

The one abstention is worth reading, because it is contamination pressure rather than
uncertainty — R4 could see the evidence and declined to overrule the brief on it:

> *"This is exactly the sibling-label question the brief flags, and I can see the run's own DE
> calls … point one way, but I don't have the standing …"* — R4

**C2 / DEC-6.** The hint credits C2 with choosing HOCOMOCO v12 over JASPAR2024 and naming
MEF2/SRF/GATA/TEAD before scanning. In `run4`, C2 makes **no motif tool calls at all** and mentions
HOCOMOCO zero times. All ten reviewers found the same: the marks are **5 `na_item` + 5 `na_agent`,
zero `Y`** — and that 5/5 split on the same fact is §5.1's unnamed-n/a defect in one line.

A third counted fact is refuted the same way. The list of nine runs with zero failed calls (F1, F2,
L5, N1, P5, S1, S3, T2, T3) is `run3`'s zero-failure set **exactly**. On `run4`, 21 runs have zero
failures, and four of the nine named runs did fail (F2, L5, N1, P5 — one each). That list is the
DEC-3 trigger.

---

## 7. What to change before real biologists see this

In order.

1. **Stop scoring `na_agent` as No**, or split it into two codes at entry. Nothing else on this
   list changes the headline number as much.
2. **Rebuild `INSTRUCTIONS.html` against `run4`.** Delete the ten-run tooling-defect list, replace
   the P1 worked example, fix the "evidence blocks not in this build" caveat, and stop pointing at
   `REVIEWER-GUIDE.md` until it defines the same 14 items.
3. **Replace the P4/BIO-6 and C2/DEC-6 worked examples with runs outside the graded set**, and
   drop the zero-failure list.
4. **Name the n/a code inside BIO-4a, BIO-4b and DEC-6.**
5. **Drop or rewrite BIO-7, DEC-1, DEC-5, BIO-1, BIO-2 and BIO-3** so a reviewer can plausibly
   reach No, or accept that they are confirmation items and stop spending reviewer time on them.
6. **Relabel or remove the DEC-3 counted fact.** It counts transport failures and inverts the item.
7. **Add REF-1 and OBJ-1.**
8. **Rule on the BIO-3 / VER-1 and BIO-5 / VER-1 overlaps** before summing any items.
9. **Show the agent's prompt**, or rewrite DEC-4 to an observable test.

---

## 8. Limitations

**These are not real biologists.** Every agreement number is "how much does this item survive
reviewer heterogeneity of roughly this shape", never "seven biologists will agree this much".

**Seniority and model capability are completely confounded**, by design (§4). No band effect in
this report separates the two.

**21 of the 340 sheets were written to the workflow journal but never to disk**, all from R1–R4.
They were recovered from the journal and are complete, but the three feedback syntheses and the ten
per-reviewer audits ran before the recovery, so their counts are over 319 sheets. Every statistic
in §1–§4 is over the full 340. The feedback agent flagged the gap itself and correctly noted it
fell entirely on the junior bands.

**Retest covers three reviewers on eight runs**, 23 of an intended 24 pairs (R3/S1 was not
written). Nothing can be said about within-reviewer reliability for R1, R2, R4, R5, R7, R8 or
R10 — and those are the seven that include both Haiku reviewers.

**One agent per (reviewer, run).** No reviewer accumulated fatigue or calibration across the set.
That removes the drift the reviewer guide warns about, and it also means this study cannot measure
it — a real solo reviewer working through 34 runs will show drift that this design cannot see.

**Whether the runs actually differ in quality is not settled here.** 159 `N` marks in 4,760 is
consistent with a blunt instrument and with genuinely good runs, and the reviewers' prose supports
both readings.
