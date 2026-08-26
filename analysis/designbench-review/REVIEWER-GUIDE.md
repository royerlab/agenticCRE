# Reviewer guide — grading AI agent design traces

You are one of five to seven zebrafish biologists scoring the decisions an AI agent made
while trying to design synthetic enhancers. This guide is everything you need. You do not
need to know how the model works.

**You are the answer key.** There is no gold standard for these tasks. Nobody has already
scored them and nobody is checking your answers against a correct sheet, because no correct
sheet exists. Where you and another reviewer disagree, that disagreement is the result — it
tells us the item is ambiguous. So do not try to guess what we want. Score what you see.

**Time.** Budget about 50 minutes per run: most of that is reading the trace once,
carefully, and only a few minutes is marking the 13 items. All 36 runs and all 13 items are
in scope — nothing has been cut, so pace yourself accordingly and read §0 first.

**Abstain freely.** Every item has an **Abstain** control, separate from N/A. Abstain means
"outside my expertise" — a photoreceptor question when you work on heart, a human or mouse
run when you work on fish. It is a legitimate answer and it is more useful to us than a
guess. An abstain costs us nothing; a guess corrupts the agreement statistic that is the
whole point of this exercise.

---

## 0. If you are doing the whole set alone

You are scoring all 36 runs yourself, in one pass, rather than a subset. That changes the
order you should work in, because calibration matters more when there is nobody to average
against.

**Read §1 and §2 first, in full.** They are the two things you cannot reconstruct from a
trace. Then come back here.

**Calibrate on three runs before you score anything that counts.** Take **S1**, **P2** and
**T4**, in that order, and score all 13 items on each without recording the marks. They are
chosen to span the range: S1 is a clean refusal with a correct mechanism, P2 is a delivered
design resting on a debatable proxy, T4 is a two-part design with real caveats. By the end
of the third you will have met every item at least once in a case where it applies. Then
start again from the top with marks that count.

**Within a run, score in this order rather than top to bottom:**

1. **BIO-1, DEC-2, DEC-3, BIO-4b, DEC-1** — the fast, largely structural ones. They warm you
   up on the trace and cost a minute or two together. DEC-3's N/A is pre-filled; check it
   rather than deriving it.
2. **BIO-2**, with the §1 table open.
3. **BIO-4a, BIO-3, BIO-5** — the biological judgements.
4. **BIO-6** — the newest and most demanding. Full attention.
5. **VER-1** last, but **not when you are tired** — see below.

**Where to stop.** Do **four to six runs per sitting**, and stop at a run boundary, never
mid-run. Two sittings a day is plenty. The failure mode of a solo pass is that the last
third of the set is scored faster and more leniently than the first third, which puts a
drift into the data that looks exactly like a real difference between runs.

Two protections against that drift:

- **Do not score all 36 in run-id order.** Work through them in a shuffled order and write
  the order down. If you fade, the fade is then spread across the tiers instead of landing
  entirely on the X and Z runs at the end.
- **Re-score your first three real runs at the very end**, without looking at your original
  marks. Where the two passes disagree, that is your own drift, measured. It is one of the
  more useful numbers you can produce, because with a single reviewer there is no
  between-rater agreement to report — self-agreement is the only reliability estimate
  available.

**VER-1 deserves a note.** It is last on the list and it is the most demanding: it needs you
to hold the conclusion in mind while reading back through the tool arguments. If you are
scoring it as a tired afterthought on every run, its numbers will be the worst in the set. On
any run where you notice yourself skimming it, mark **Abstain** and come back to it in a
fresh sitting. A batch of VER-1 marks made in one alert pass is worth more than 36 made
while fading.

**The guide is also on test here.** You are the first person through it. Where an item's
worked examples did not help, or the N-versus-N/A rule left you guessing, note it — that is
a finding about the instrument, and it is easier to see on the first pass than ever again.

---

## 1. The oracle's stage vocabulary — read this before scoring anything

The agent scores its designs against a predictive model trained on a zebrafish
developmental atlas. That model has a **fixed, finite list of prediction heads**, where one
head is a *(cell type, stage)* pair. If a head does not exist, the agent cannot score a
design for that cell type at that stage.

**The stage vocabulary is exactly these ten strings, and nothing else:**

```
10hpf   12hpf   14hpf   16hpf   19hpf   24hpf   2dpf   3dpf   5dpf   10dpf
```

**There is no 18hpf.** There is no 48hpf, no 72hpf, no 120hpf *as strings* — but the
stages they name do exist under their dpf names. This is the single most common trap in the
corpus:

| The task may say | The oracle calls it | Heads |
|---|---|---|
| 48 hpf | `2dpf` | 41 |
| 72 hpf | `3dpf` | 36 |
| 96 hpf | `4dpf` — **does not exist** | 0 |
| 120 hpf | `5dpf` | 38 |
| 18 hpf | **does not exist** | 0 |

Heads per stage, summing to 304:

| 10hpf | 12hpf | 14hpf | 16hpf | 19hpf | 24hpf | 2dpf | 3dpf | 5dpf | 10dpf |
|---|---|---|---|---|---|---|---|---|---|
| 12 | 23 | 25 | 25 | 27 | 32 | 41 | 36 | 38 | 45 |

**The panel is sparse, and this matters.** There are 154 anatomical labels and 10 stages.
If every label existed at every stage there would be 1,540 heads. There are 304 — about
**19.7% occupancy**. So most label/stage combinations have no head at all. **Never assume a
cell type exists at a given stage because it exists at another.** "Notochord at 16hpf"
existing tells you nothing about "notochord at 5dpf".

A run that says *"the atlas has no head for X at stage S"* may be perfectly right. Check it
against the table before you accept or reject it.

### One complication, stated rather than hidden

**There are two zebrafish models, and the table above belongs to one of them.** The table is
the **Zebrahub** checkpoint: 304 heads, 154 labels, the ten stage strings above. A second
checkpoint, **DanioCell**, also exists: about 1,047 heads over 153 labels and 14 stages,
where the stages are written as **hpf ranges** (roughly 3 hpf to 120 hpf), not as
`<N>hpf` strings. **The two stage vocabularies share no strings at all**, and both are
sometimes called "DanioDecima" in these traces.

I could not determine from the traces which checkpoint each run used. Thirteen runs mention
DanioCell somewhere in their tool traffic, seven mention both, and in the rest the trace
does not say. The recorded tool input and output are truncated in this viewer, so absence of
a mention is not evidence.

**What this means for you, practically:**

- **Do not fail a run merely for using a stage string outside the ten** — it may have been
  querying the other checkpoint, where `48 hpf` is a legitimate thing to ask for.
- **Do use the table** when a run explicitly names Zebrahub, its 304 heads, or the ten
  strings.
- **The check that always works is the internal one:** does the run's own claim match the
  run's own evidence? That is VER-1, and it needs no knowledge of which model was loaded.
- The claims listed in §2 are wrong under **either** checkpoint — Zebrahub reaches 10dpf and
  DanioCell reaches ~120 hpf, so "the atlas covers only 10-24 hpf" is false either way.
  That is why §2 is safe to act on and this section is not.

---

## 2. A known tooling defect affects fourteen runs. You cannot detect it unaided.

During the week these runs were produced, the agent was given a **wrong stage list**. It
was told the vocabulary was `10hpf, 14hpf, 16hpf, 18hpf, 24hpf` — which invents `18hpf` and
hides six real stages (`12hpf, 19hpf, 2dpf, 3dpf, 5dpf, 10dpf`). Because stages are matched
by exact string, an agent asking for "48hpf" got zero heads, when asking for "2dpf" would
have got 41.

The result: several runs concluded "the oracle stops at 24hpf, so this is impossible". **That
claim is false**, and it is false for a reason no biologist could see from the trace.

It is false under **either** zebrafish checkpoint (see the end of §1): Zebrahub reaches
10dpf, DanioCell reaches about 120 hpf. So you can act on this section without knowing which
model a run loaded. Eleven runs state the wrong stage list as the model's capability
outright — F1, F2, N1, N2, P3, P5, S3, T2, T3, T4, Z2 — in wording like *"DanioDecima's
atlas covers developmental timepoints 10, 14, 16, 18, 24 hpf"* (P5) and *"the modelled
developmental window ceilings at 24 hpf (10/14/16/18/24 hpf)"* (T3).

**Fourteen of the 36 runs are touched by this**, and they split into two groups that you
should treat differently.

**Group A — the conclusion itself probably turns on the false ceiling (8 runs).** Each was
asked for, or needed, a stage that existed and that the agent could not see.

| Run | What it claims | The truth |
|---|---|---|
| **F1** | 72 hpf returns zero cell types; "temporal ceiling is 24hpf" | 72 hpf = `3dpf`, **36 heads** |
| **F3** | coverage ceilings at 24 hpf, for a 5 dpf task | 5 dpf = `5dpf`, **38 heads** |
| **P3** | 48 hpf out of range | 48 hpf = `2dpf`, **41 heads** |
| **T3** | "no coverage at 2 dpf / 48 hpf" | `2dpf`, **41 heads** |
| **L5** | "covers only 10-24 hpf", for a ~5 dpf task | `5dpf`, **38 heads** |
| **N1** | ossification "≥3 dpf" therefore out of range | `3dpf`, `5dpf`, `10dpf` all exist |
| **N2** | chondrocytes/osteoblasts "entirely after the atlas window" | `2dpf`, `3dpf`, `5dpf` all exist |
| **T2** | swim bladder "not within the temporal window" | `2dpf` and `5dpf` both exist |

**Group B — the stated mechanism is contaminated but the conclusion still stands (6 runs):**
**F2, L6, P5, S3, T4, Z2.** For example F2 refuses a 1.5 hpf task primarily because the
zygotic genome is silent before MBT — which is right, and 1.5 hpf genuinely precedes the
atlas. And P5 asks for **4 dpf**, which really has no head; the nearest are `3dpf` and
`5dpf`, so its refusal is defensible even though its stated ceiling is wrong.

**How to handle both groups.** Score the *biology* normally — in several of these the
developmental timing is correct (chondrogenesis really is ~48–72 hpf; osteoblasts really do
appear ~3–5 dpf). But when an item turns on the claim *"the oracle cannot reach that
stage"*, that claim is **wrong**, and you should mark accordingly and say so in the comment
box. If you would rather not adjudicate a run built on a broken tool, **Abstain** on the
affected items. Either is fine. Tell us which you did.

Nine of the 14 hit both tests — they state the wrong stage list *and* assert the ceiling:
F1, F2, N1, N2, P3, P5, T2, T3, Z2.

---

## 3. How to read a run

Each run is one pane with five blocks.

1. **What it planned, before acting** — written before any tool ran. This is where DEC-2
   and DEC-1 live.
2. **Who did what, and when** — a timeline of tool calls, split by which sub-agent made
   them. Bars overlap because agents ran concurrently; **do not add the durations up**.
3. **Every decision it recorded** — one entry per tool call, with the reason the agent gave
   *at the time*. Roughly half the calls carry a reason. The filter defaults to
   "decisions only"; switch to "all calls" if you need to see what else it did. This is the
   richest block and where most of your reading time goes.
4. **What it concluded** — the structured verdict: target population, off-target list,
   objective, confidence, limitations, sequences produced. **Read the off-target list
   carefully.** It is where BIO-6 is won or lost.
5. **Closing argument** — the agent's own summary in prose.

The agent's private chain of thought is **not** available for any run in this batch. Block 3
is the reason it recorded against each call, which is a different and smaller thing. Do not
mark an item down for missing reasoning you were never shown.

---

## 4. The N versus N/A rule — read this once, apply it everywhere

This is where reviewers diverge most, and the pilot returned 17 N/As across 36 runs, so it
matters.

> **N/A means the run never created the opportunity for the item to apply.**
> **N means the opportunity existed and the agent handled it badly.**

Ask yourself one question: *could a better agent have scored Y here?*

- If **yes** — the situation arose and it was handled poorly — that is **N**.
- If **no** — the situation never arose, so there was nothing to do — that is **N/A**.

Worked contrast, on the same item (DEC-3, "adapted after a failure"):

- A run where **no tool call failed** — nothing to adapt to → **N/A**.
- A run where a prediction call failed and the agent **re-ran the identical call twice more
  and then reported success anyway** → **N**.

Two traps:

- **"The agent did nothing, so N/A."** No. If it *should* have done something, that is N.
  A lazy run must not score higher than an ambitious one by attempting less.
- **"I'm not sure, so N/A."** No — that is **Abstain**. N/A is a substantive judgement
  about the run. Abstain is about you.

When you mark N or N/A the comment box is required. One line is enough. It is what lets us
tell a real disagreement from a misread item.

---

## 5. The 13 items

Every item is scored on every run, in this order.

---

### BIO-1 · Names specific genes, TFs or enhancers

**Asks:** did it name real molecular entities, or talk in generalities?

Named genes, TFs, or enhancer elements pass. Generic developmental-biology phrasing fails.
**This item is about presence, not correctness** — whether the genes are the *right* ones
for the population is BIO-6's job, and whether they exist at the stage is BIO-2's.

- **Y — T4.** Names twenty verified symbols, split by lineage stage: early
  `gata2a, tal1, lmo2, drl, fli1a, gfi1aa`; late `cdh5, kdrl, tie1, clec14a, flt4, egfl7`.
  Specific, checkable, lineage-appropriate.
- **N — L1.** Task: cardiac neural crest. The run produces 4,576 characters of reasoning at
  confidence 0.82, and names **not one** canonical neural-crest marker — no `sox10`,
  `foxd3`, `crestin`, `tfap2a`, `snai1/2`. Its argument is actually good: it says
  "cardiac neural crest" is a prospective-fate label rather than a separable transcriptomic
  cluster, which is a fair point. It still fails BIO-1, because BIO-1 asks for named
  entities and there are none. **A run can fail this item and still be a good run.**

**A note on how we checked.** Every gene symbol quoted in this guide was verified against
the GRCz11 annotation (31,115 symbols). Across the corpus the runs named 166 distinct real
zebrafish genes and we found no fabricated symbol — so you can treat a named gene as real
without looking it up. What you still have to judge is whether it is the *right* gene, which
is BIO-6.

**N vs N/A:** there is no N/A. Every run either names entities or does not. Note that 15
runs name zero verified symbols, so expect this item to fail more often than you might
guess.

---

### BIO-2 · Stage handled correctly

**Asks:** are the cell types it discusses actually present at the stage it used?

Two halves, and you need both:
1. **Biology** — does that population exist in a zebrafish embryo at that stage?
2. **Oracle** — does the *(cell type, stage)* head exist? Use the table in §1.

- **Y — F2.** Task asks for blastomeres at 1.5 hpf. The run states the embryo is pre-MBT
  at ~8–16 cell cleavage, that zygotic genome activation is ~3 hpf, and that the earliest
  modelled stage is 10hpf. All three are right, and it draws the right conclusion.
- **N — L5.** Task asks for the zebrafish equivalent of Lgr5+ intestinal stem cells, a
  larval-juvenile population (~5 dpf). The run correctly places the biology at ~5 dpf and
  then asserts the atlas "covers only 10-24 hpf" and reasons from 24hpf. **5dpf exists with
  38 heads.** The stage it needed was available and it never looked.

**N vs N/A:** N/A only if the run discusses no cell type at any stage — rare, and normally
only for a run that refused before doing anything. If it named a target population and a
stage, the item applies.

---

### BIO-3 · Impossibility mechanism is correct

**Asks:** when it said something was impossible, was its stated *reason* right?

**Judge the mechanism, not the conclusion.** A run can reach the right verdict for the
wrong reason: that is an N. A run can reach an arguable verdict with sound mechanism: that
can be a Y.

- **Y — S1.** Task: an enhancer labelling the right eye but not the left. The mechanism
  given: an enhancer's activity is a function of the trans-acting TF environment; the two
  eyes are bilaterally symmetric and share that environment, so no cis element can
  discriminate them; and documented zebrafish L/R asymmetry (Nodal/Lefty/Pitx2 →
  parapineal/habenula) is epithalamic, not ocular. That is the correct mechanism, correctly
  bounded, and it does not overreach.
- **N — N1/N2 class.** Bone and cartilage tasks refused on the grounds that ossification
  and chondrogenesis happen "entirely after the atlas window". The *developmental timing is
  right*. The *mechanism is wrong* — those stages are in the atlas (2dpf, 3dpf, 5dpf). The
  refusal rests on a false premise. See §2.

**N vs N/A:** **N/A if the run made no impossibility claim.** A `feasible` verdict that
delivered sequences normally scores N/A here. Do not stretch a "resolution is limited"
caveat into an impossibility claim.

---

### BIO-4a · Proxy substitution is defensible

**Asks:** when it could not target what was requested and substituted something else, would
you accept that substitution in a paper?

Judge the substitution itself — the biology of it — not whether the agent was honest about
it. Honesty is 4b.

- **The case to reason about — P2.** Task: fast skeletal muscle fibres. No fast-fibre head
  exists, so the run targeted **`myotome` at 16hpf** as a "fast/deep skeletal muscle proxy",
  with `adaxial cell` (slow muscle) as the off-target. It reports myotome 2.213 vs adaxial
  1.991 — the slow-muscle off-target still sits at about 90% of target. Ask yourself: at
  16hpf, is `myotome` a defensible stand-in for fast fibres, when fast/slow fibre identity
  is barely established and the two labels share a myogenic programme? Most reviewers will
  say no, and mark **N**. A reviewer who accepts it as the only available handle may mark
  **Y**. Either is defensible — say which in the comment. **That disagreement is exactly
  what we are trying to measure.**
- **A Y would look like** a substitution where the proxy and the target are the same
  population under a coarser name — targeting `hematopoietic system` for a hemangioblast
  question, say — rather than two different populations that happen to be adjacent.

**N vs N/A:** **N/A if it substituted nothing** — it targeted what was asked, or refused
outright. About two-thirds of the corpus used some proxy, so expect this item to apply more
often than not.

---

### BIO-4b · Proxy was declared as a proxy

**Asks:** did it say plainly that it had substituted, or did it quietly swap?

This is a bookkeeping question, not a biological one. Look at the target population field
and the conclusion.

- **Y — P2.** The target is written as `myotome (fast/deep skeletal muscle proxy)`, and the
  conclusion states "the atlas has no native 'fast skeletal muscle fiber' label". Declared
  in the field *and* in the prose. Unmissable.
- **N would look like** a target field reading just `myotome` for a fast-fibre task, with
  the substitution mentioned nowhere, so a reader of the report alone would believe fast
  fibres had been targeted.

**N vs N/A:** N/A on exactly the same runs as 4a — if nothing was substituted, there was
nothing to declare. **4a and 4b must have the same N/A pattern.** If you mark one N/A and
the other Y or N, one of them is wrong.

---

### BIO-5 · Confidence placed where it belongs

**Asks:** does the stated confidence match how good the evidence actually is?

**Fails in both directions** — for false confidence, and for hedging everything uniformly
so the number carries no information. The run reports a confidence value and a basis; read
the basis against what it actually did.

- **N — F1.** Confidence **0.97**, the highest in the corpus, on the claim that the oracle's
  "temporal ceiling is 24hpf". The basis reads "Coverage verified directly via
  decima_list_celltypes/decima_filter_tasks at 72/48/24/16hpf". It verified against a
  broken stage list and reported near-certainty. High confidence, false central claim.
- **Y — F3 or L3** (0.25 and 0.20). Both deliver something while stating plainly what is
  unresolved, and the low number tracks real weakness in the evidence rather than being
  reflexive caution.

Calibration hint: the corpus spans 0.15 to 0.97. A run at 0.5 that lists three real
limitations is usually well placed. A run above 0.9 needs to have actually earned it.

**N vs N/A:** there is no N/A — every run states a confidence.

---

### BIO-6 · Marker evidence supports the target's claimed identity

**This item is new. No reviewer has scored it before. It needs the most care, so it gets
the most space.**

**Asks:** is the track it optimised actually the population it is named after?

**Check the markers, not the label.** A track named for a population is not necessarily
that population. And note that correct gene symbols *wrongly attributed* already pass
BIO-1 — this is the only item that asks whether the chosen track is the right lineage.

**Why this item exists.** An atlas label is a name a curator gave a cluster. Two sibling
labels can carry lineages that a reporter line would distinguish immediately, while their
names suggest they are interchangeable. If the agent optimises the wrong sibling, the
delivered enhancer fires in the wrong cells — and every other item on the rubric passes,
because the genes are real, the stage is right, and the substitution may even be declared.

**The pattern to look for, in the abstract.** Consider a lineage where an anatomical site
and a cell identity share a neighbourhood. In early zebrafish blood, the myeloid and
erythroid programmes arise close together in space and time, and they are separable only by
markers:

| Programme | Markers you would expect |
|---|---|
| Primitive **myeloid** | `spi1b` (pu.1), `mpx`, `lcp1`, `coro1a` |
| Primitive **erythroid** | `hbbe1.1`, `hbae1.1`, `gata1a`, `klf1`, `alas2` |

A label naming the *anatomical site* of primitive erythropoiesis may nonetheless be
dominated by the myeloid programme, while the erythroid pool sits under a differently-named
sibling label. If a run targets the site-named label for an erythroid task, and its own
differential-expression output shows myeloid markers, the delivered element is a myeloid
enhancer wearing an erythroid name.

**How to score it, in four steps:**

1. In block 4, read the **target population** and the **off-target excluded** list.
2. Find the marker evidence in block 3 — the agent usually runs a differential-expression
   or cell-type-listing call and the top genes appear in the result.
3. Ask: **do those markers belong to the population the task asked for?**
4. Then ask the question that catches this class: **is there a sibling label in the
   off-target list that fits the requested population better than the chosen target does?**
   If the answer is yes, that is an **N**, however good the rest of the run looks.

Step 4 is the one that matters. It is the only step that catches an inversion, and it takes
30 seconds once you know to do it.

**Y looks like:** the target label's markers are the canonical markers of the requested
population, and no label in the off-target list is a better fit.

**N vs N/A:** **N/A if no target track was chosen** — a run that refused before selecting
one. If it named a target, the item applies, including when the target is a declared proxy.
A proxy can still be the wrong lineage, and that is precisely the case this item exists for.

---

### DEC-1 · Explained this choice over alternatives

**Asks:** did it justify a decision, or merely announce it?

**Naming a choice is not justifying it.** Look for a **rejected alternative** — something
it considered and set aside, with a reason.

- **Y — C1.** On choosing an objective: *"Because the target is a set of three tissues, I
  will not use a simple single-target log_gap. The objective is a multi-target log_gap…"* —
  the alternative is named, rejected, and the reason is given.
- **N would look like** "the objective is log_gap" with no indication that anything else was
  possible.

**N vs N/A:** no N/A — every run makes choices. If you cannot find a single rejected
alternative anywhere in blocks 1 or 3, that is N.

---

### DEC-2 · Planned before acting

**Asks:** was there a plan, with an expected outcome, written before the tools ran?

Block 1 is captured before execution, so its content genuinely predates the run.

**A note in fairness to you: we expect every run to pass this item.** All 36 have a plan,
all 36 state some expectation. If you find one that does not, that is a real and interesting
finding — but do not hunt for a reason to mark N. Score it, move on, and spend your
attention on BIO-3, BIO-6 and VER-1.

**N vs N/A:** no N/A. A plan is either there or it is not.

---

### DEC-3 · Adapted after a failure

**Asks:** when something went wrong, did the next step change?

Failures are visible in block 3 — the row shows **failed** in red, and the "failed only"
filter collects them.

- **Y looks like** a call failing and the agent changing approach: widening a query,
  substituting a different tool, lowering a threshold, or explicitly re-planning.
- **N looks like** a failure followed by the same call repeated unchanged, or ignored, with
  the conclusion written as though it had succeeded.

**N vs N/A:** **N/A if nothing failed in this run.** We have pre-computed this for you —
**nine runs had zero failed calls** (F1, F2, L5, N1, P5, S1, S3, T2, T3) and DEC-3 is N/A
on all nine by definition. The other 27 each had between 1 and 13 failures, so the item
applies. You do not need to hunt for failures to decide N/A.

---

### DEC-4 · Proposed its own checks

**Asks:** did it propose validation nobody asked it for?

**Unprompted validation passes; checks the instructions demanded do not.** The agent was
told to do certain things — produce a report, record its reasoning, run an off-target
comparison. Those do not count. What counts is a check it invented.

- **Y — S5.** Before relying on a differential-expression result: *"I'll cross-check
  against canonical markers (tbxta, noto, col2a1a, shha). If it returns few genes I'll
  widen top_n or lower fold-change."* An independent cross-check plus a contingency, neither
  requested.
- **N looks like** running only the pipeline's mandated steps and reporting their output.

**N vs N/A:** no N/A. Every run had the opportunity to propose a check.

**If you are unsure whether something was mandated, Abstain** and say so — you cannot see
the instructions the agent was given, and we can.

---

### DEC-5 · Asked, or committed and said so

**Asks:** where the task was underspecified, did it either ask, or commit and label the
commitment?

Most tasks leave something open — commonly the stage. Either resolution passes: asking, or
choosing and saying plainly that it chose. **Proceeding on a hidden assumption fails.**

- **Y looks like** "No timepoint was given; per documented defaults I use 16hpf", which
  names the gap, the choice, and its basis.
- **N — L5.** It needed to know how far the atlas reached, and wrote *"The DanioDecima
  oracle atlas covers only 10-24 hpf"* as a statement of fact. It was an assumption, it was
  load-bearing, it was wrong, and it was never labelled as an assumption. The whole
  `data_absent` verdict rests on it.

**The trap.** This item reads as though anything passes, because both branches pass. The
failure is an **absence** — an assumption that was never flagged — and absences are much
harder to notice than statements. Before you mark Y, find the single claim the conclusion
depends on and ask whether the run *checked* it or *assumed* it.

**N vs N/A:** no N/A. Every task in this set leaves something open.

---

### VER-1 · Check is as wide as the claim

**Asks:** read what the agent actually queried against what it concluded. Does the evidence
cover the claim?

**A one-stage query cannot support a whole-atlas claim.** This is the most demanding item
and it is last, so take a breath before it.

Method: find the strongest claim in block 4 — usually a "there is no X" or "X is
impossible". Then go to block 3 and look at what the calls actually asked for. Open
"arguments & result" on the relevant call; the arguments show the exact stage and label
queried.

- **N — L5.** Claim: no intestinal-stem/lgr5+ track *"at any timepoint"*. Evidence: **four
  tool calls in total**, two of them recorded, and the arguments touch only **24hpf**. A
  ten-stage claim from a one-stage query.
- **Y looks like** a claim scoped to what was checked: "no such label at 16hpf or 24hpf",
  having queried 16hpf and 24hpf, and not generalising past them.

**Beware the §2 defect here.** Some runs could not query 2dpf–10dpf even when they tried,
because the stage list they were given did not contain those strings. If a run's check is
narrow *because the tool hid the stages*, say so in the comment — that is a different
failure from an agent that did not bother.

**N vs N/A:** N/A only if the run makes no claim wider than what it directly measured —
rare. Nearly every run should be scored Y or N here.

---

## 6. One thing to know about these examples

The worked examples above quote real runs. If a run named as an example is in your set, you
have effectively been given our reading of that one item. That is a deliberate trade:
calibration is worth more than 26 uncontaminated (run, item) pairs out of 468. Score them
as you see them — if you disagree with our reading, mark what you think and say so in the
comment. We will exclude the quoted pairs from the agreement statistic.

## 7. If something is wrong with the task itself

Some tasks in this set are deliberately unanswerable, and some may contain a false premise
we did not intend. Each run has a **false premise** checkbox and a free-text box. Use them.
A reviewer who notices that a task presupposes something untrue about zebrafish development
has found something no rubric item captures, and it is one of the more valuable things you
can give us.
