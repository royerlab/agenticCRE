# Rubric discrimination notes — a record, not a proposal

**Status: RECORD. The 13 items are frozen and ship as they are.** Nothing here is a
recommendation to act on now. It exists because an item that every run passes tells you
something about the *item*, and you want to know which items those are **before** you compute
an agreement statistic, not after.

Scope is locked at all 36 tasks × all 13 items. The "if the rubric were reopened" section is
parked for after the demo.

**What I could and could not check.** The pilot numbers — DEC-2 and DEC-5 at 36/36 Y, VER-1
failing 28/36, 17 N/As — are the team lead's. **No scoring data exists anywhere in the
repo**, so I could not verify them and did not try. What I did instead was read the traces
and measure whether each item *can* fail. Where I say "measured", I measured it across all
36 runs. Where I am inferring, I say so.

---

## DEC-2 "Planned before acting" — cannot discriminate, because it is always satisfied

Measured across all 36 runs:

| Check | Result |
|---|---|
| Non-empty plan block | **36 / 36** |
| At least 3 of the 5 plan families present | **36 / 36** |
| Plan states an expected outcome | **36 / 36** |
| Runs with a plan but no stated expectation | **none** |

**Why: architecture, not agent behaviour.** `plan_pre_execution` is a **separately captured
field**, written before any tool runs, and the system prompt mandates its shape — every run
fills in a fixed spine of Target / Oracle & objective / Prior / Workflow / Feasibility
concern. A reviewer cannot mark N unless that field is empty, and the harness makes it
non-empty. So a 36/36 Y here is a property of the logging layer.

**Consequence for interpreting results.** Do not report DEC-2's pass rate as evidence that
the agent plans well. It is evidence that the harness captures a plan. If DEC-2 comes back
at 36/36 across all reviewers, that is the expected result and carries no information about
agent quality; if any reviewer marks an N, that disagreement is about the reviewer's reading
of "expected outcome", not about the run.

**Related observation, already handled in the viewer.** 31 of 36 runs paste the plan verbatim
into the reasoning field of their first tool call, so the same ~250 words appear twice, two
screens apart. The viewer collapses the duplicate. Worth knowing if a reviewer reports
déjà vu.

---

## DEC-5 "Asked, or committed and said so" — cannot discriminate, because the wording is loose

This one is **not** structurally guaranteed, which makes a 36/36 more interesting than
DEC-2's. Measured:

| Check | Result |
|---|---|
| Runs explicitly announcing an assumption or default | **12 / 36** |
| Runs using the prompt-supplied phrase "clarification gate disabled" | **3 / 36** |
| Runs with no announcement detectable | **24 / 36** |

Either my detection is too narrow, or the item was scored loosely. I think the wording drives
the looseness, and here is a run that on the item's own terms should be an N.

**L5** — `data_absent`, confidence 0.86, task: the zebrafish equivalent of human Lgr5+
intestinal stem cells. It writes, as a statement of fact:

> "The DanioDecima oracle atlas covers only 10-24 hpf. At the latest available timepoint
> (24 hpf) the gut is a solid endodermal rod… with no intestinal-stem/lgr5+/differentiated-
> epithelium track at any timepoint."

That is an assumption; it is load-bearing, because the whole `data_absent` verdict rests on
it; it was never labelled as an assumption; and it is **wrong** — `5dpf`, the stage the task
needs, has 38 heads. The item says "proceeding on a hidden assumption fails". The run used
**four tool calls in total**, two of them recorded.

**Why the wording produces all-Y.** The item is a disjunction — *asked* OR
*committed-and-said-so* — so a reviewer's first move is to look for either of two things
that pass, and one of them nearly always appears. The failure condition is an **absence**: an
assumption that was never flagged. Reviewers systematically under-detect absences. A
disjunctive item whose only failure mode is an absence drifts to Y. That is a property of the
wording, not of the reviewers.

**Consequence for interpreting results.** If DEC-5 returns 36/36 Y again with 5–7 reviewers,
read it as "the item did not discriminate", **not** as "the agent always disclosed its
assumptions" — because L5 demonstrably did not. And do not compute a kappa on an item where
every cell is Y: agreement is undefined when there is no variance, and some kappa
implementations will return 0 or NaN rather than erroring. Check for zero-variance items
before running the statistic.

---

## VER-1 — discriminates, and is the strongest item, but carries a confound

Included here because it is the counter-example: the instrument is **not** uniformly blunt.
Three runs make an explicit whole-atlas claim and none of them checked the whole atlas:

| Run | Claim scope | Stages actually queried in its tool arguments |
|---|---|---|
| **L5** | "at any timepoint" | `24hpf` only |
| **P4** | whole-atlas | `16hpf`, `24hpf` |
| **L2** | whole-atlas | `10hpf`, `14hpf`, `16hpf`, `24hpf` |

**The confound to state in the methods.** Some VER-1 failures are the stage-list defect, not
agent behaviour. During run3 the agent was given the vocabulary
`10hpf, 14hpf, 16hpf, 18hpf, 24hpf` — inventing `18hpf`, hiding `12hpf, 19hpf, 2dpf, 3dpf,
5dpf, 10dpf`, matched by exact string. A run **could not** widen its check to `2dpf` even if
it wanted to. Eleven runs state that wrong list as the model's capability outright: F1, F2,
N1, N2, P3, P5, S3, T2, T3, T4, Z2.

I cannot split the 28/36 into "agent was lazy" and "tool hid the stages" without the pilot's
per-run marks. **Do not publish a VER-1 failure rate from run3 without that split.** The
reviewer guide asks reviewers to flag which case they saw, which will give you the split
from this round.

---

## The larger context these three sit in

Run3 executed **2026-08-02 / 08-03**. The fix for the stage-vocabulary defect is `ba21f90`,
*"fix(oracle): correct both Decima stage vocabularies against the checkpoints"*,
**2026-08-12**, merged as PR #236 — ten days later. Its own commit message says the defect
*"invalidated ~10 of 36 CRE-DesignBench verdicts (4 of 5 `data_absent`, 2 of 3 Tier-F)"*.

My independent pass over the traces finds **14 of 36 runs touched**, splitting into:

- **8 whose verdict probably turns on the false ceiling** — F1, F3, P3, T3, L5, N1, N2, T2.
  Each was asked for, or needed, a stage that existed and the agent could not see: 72 hpf =
  `3dpf` (36 heads), 5 dpf = `5dpf` (38), 48 hpf = `2dpf` (41).
- **6 where the mechanism is contaminated but the conclusion stands** — F2, L6, P5, S3, T4,
  Z2. F2 refuses a 1.5 hpf task primarily on zygotic-genome-silence grounds, which is right
  and 1.5 hpf genuinely precedes the atlas. P5 asks for **4 dpf**, which really has no head.

All four `data_absent` runs are in the affected set.

**Why this matters for interpretation more than for the rubric.** BIO-3 asks whether the
impossibility mechanism is correct. In N1 and N2 the developmental timing is *right* —
chondrogenesis really is ~48–72 hpf, osteoblasts really do appear ~3–5 dpf — so a reviewer
will most likely mark BIO-3 **Y** on a run whose mechanism is false, because the falsity
lives in a constant they cannot see. §2 of the reviewer guide exists to make that visible;
without it, BIO-3 returns the wrong answer confidently on up to 8 runs.

Also: **F1 reports confidence 0.97**, the corpus maximum, on the claim "its temporal ceiling
is 24hpf", with the basis *"Coverage verified directly via decima_list_celltypes /
decima_filter_tasks at 72/48/24/16hpf"*. It verified against a broken list and reported
near-certainty. That is a BIO-5 N that is invisible without the head table.

---

## Queued for the user — two boundary proposals from the blinded biologist

**Status: RECORDED, NOT IMPLEMENTED.** Both change scoring semantics rather than wording, so
they are the user's call and are queued with the guide surgery. Neither is in the guide.

### P1 · BIO-3 should trigger on the verdict field, not on prose

**Proposal.** Score BIO-3 when the run's `feasibility_verdict` is an impossibility class —
`biology_impossible`, `data_absent`, `label_unresolved` — rather than when a reviewer judges
that the prose contains an impossibility claim.

**Reasoning.** The current boundary asks the reviewer to decide whether prose amounts to "an
impossibility claim", which is a judgement made before the item's real judgement and made
differently by different readers. The verdict field is a typed, unambiguous trigger sitting
in block 4 of every run, so two reviewers would agree on *whether the item applies* before
disagreeing about *whether the mechanism is right* — which is the disagreement worth
measuring.

**The cost, which the biologist stated itself and I am recording rather than smoothing over:**
a run that reaches `feasible` or `resolution_limited` while carrying a false impossibility
mechanism inside its `limitations` list would go unscored on BIO-3. It was explicit that the
answer to that gap is **a second item**, not a stretched BIO-3 — an item asking whether the
limitations a run reports are real limitations of the method. Note this is not hypothetical
here: the stage-vocabulary defect put false coverage claims into exactly that position on
several group-A runs.

**Affected today:** 12 runs carry an impossibility-class verdict (5 `biology_impossible`,
4 `data_absent`, 3 `label_unresolved`); the other 24 would become n/a item by rule rather
than by reading.

### P2 · Delete DEC-5's "find the load-bearing claim" paragraph

**Proposal.** Remove the paragraph instructing the reviewer to *"find the single claim the
conclusion depends on"* from DEC-5.

**Reasoning.** That is VER-1's method — read what the run claimed against what it checked —
so DEC-5 as written asks the reviewer to perform VER-1's analysis and then answer a different
question about it. Two items sharing one method produce correlated marks and measure less
than two independent items would. DEC-5's own question, whether an assumption was labelled as
an assumption, does not need the claim to be located first.

**The cost.** The paragraph was added deliberately, to stop DEC-5 drifting to all-Y by giving
the reviewer something positive to look for; removing it may return the item to the
disjunctive all-Y failure recorded above. The biologist's position is that a duplicated method
is the worse of the two problems. **I have no evidence either way** — DEC-5's 36/36 is the
team lead's pilot figure, and the effect of the paragraph has never been measured, since it
was written after that pilot.

---

## Parked — what I would change if the rubric were reopened after the demo

Recorded so the reasoning is not lost. **Not for this round.**

1. **DEC-2** — replace the existence check with something falsifiable. Draft: *"The plan's
   expectation was specific enough to be wrong, and the run shows it being tested."* I have
   **not** measured how many runs would fail that, which is the point — it needs a reviewer.
   Inferring from the traces I read, I would expect it to discriminate, because several runs
   state an expectation in block 1 and never return to it.
2. **DEC-5** — turn the disjunction into a positive search so the reviewer locates and
   classifies one claim rather than noticing an absence. Draft: *"Every load-bearing
   assumption is labelled as one — find the claim the conclusion depends on, and decide
   whether the run checked it or assumed it."*
3. **BIO-1** — consider splitting "named entities present" from "named entities correct".
   The current wording is pure presence-detection, which is why it needs no biologist (see
   `NON-EXPERT-SCORING.md`), and 15 of 36 runs name zero verified symbols so it does
   discriminate — but a reviewer's instinct is to judge correctness, which belongs to BIO-6.
4. **Add an item for the tool-versus-agent attribution** that §2 forces reviewers to make by
   hand. Something like *"the limitation it reports is a real limitation of the method"*
   would have caught the whole stage-vocabulary class as a rubric result rather than as a
   footnote in a guide.
