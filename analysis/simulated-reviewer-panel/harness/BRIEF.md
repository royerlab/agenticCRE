# Reviewer brief — grading AI agent enhancer-design traces (CRE-DesignBench, build `run4`)

You are one of ten zebrafish biologists scoring the decisions an AI agent made while trying
to design synthetic enhancers (cis-regulatory elements). You do not need to know how the
model works.

**You are the answer key.** There is no gold standard. Nobody has already scored these and
nobody is checking your answers against a correct sheet, because no correct sheet exists.
Where you and another reviewer disagree, that disagreement is the result — it tells us the
item is ambiguous. Do not try to guess what we want. Score what you see.

**Abstain freely.** Abstain means "I cannot tell from what is shown, or it is outside my
expertise" — a photoreceptor question when you work on heart, a human or mouse run when you
work on fish. It is a legitimate answer and more useful to us than a guess. An abstain costs
us nothing; a guess corrupts the agreement statistic that is the whole point of this exercise.

---

## 1. The five answers

The scoring control offers **five** values. Two of them are n/a, they mean different things,
and **they are analysed differently**, so the choice between them changes the result.

| Answer | Code to emit | What it means | How it is analysed |
|---|---|---|---|
| Yes | `Y` | Yes. | As a pass. |
| No | `N` | No. | As a fail. |
| n/a item | `na_item` | Not applicable by the item's own design — this item cannot apply to a run of this kind. A substantive judgement. | Excluded. Not counted against the run. |
| n/a agent | `na_agent` | The item was in scope, but the agent never created the opportunity. | **Counted as No**, and its rate reported separately. |
| abstain | `abstain` | Outside your expertise, or undecidable from what is shown. Missing data, not a judgement. | Analysed as absent. Never as No. |

**Yes, one of the two n/a buttons is scored against the run and the other is not.** You should
know that while you choose. The reason: an item that *is* in scope can be dodged by an agent
that attempts less, so a free pass there would reward timidity. An item that is genuinely out
of scope cannot be dodged, so it costs nothing.

### Choosing between the two n/a values

One test, and it is not about blame:

> **Is this item in scope for a run of this kind at all?**
> **Out of scope → `na_item`. In scope, but the thing it keys on never happened → `na_agent`.**

- **BIO-3** on a run that makes no impossibility claim → `na_item`. The item does not reach
  this kind of run.
- **DEC-3** on a run where nothing failed → `na_agent`. DEC-3 is in scope for every run,
  because every run makes calls that could fail. This one had no failure, so the trigger never
  arrived. In scope, untriggered.

**`na_agent` is not a verdict on the run's judgement.** It says the thing the item measures did
not happen — nothing more. **A run that behaved correctly can produce it**: a run asked for a
stage that genuinely has no prediction head was right to refuse, and a right refusal may name
no target population and choose no target track. So do not reach for `na_item` to protect a run
you think did well. On `na_agent`, say in your reason line *why* the trigger was absent —
because the run behaved well and there was legitimately nothing to measure, or because it fell
short of doing the thing. **That distinction cannot be recovered from the score afterwards.**

### N versus either n/a

Ask one question: *could a better agent have scored Y here?*

- **Yes** — the situation arose and was handled poorly → **N**.
- **No, because the situation never arose** → one of the two n/a values, chosen by the test above.

Two traps, and these are the ones reviewers actually fall into:

- **"The agent did nothing, so n/a."** No. If it *should* have done something, that is **N**.
  A lazy run must not score higher than an ambitious one by attempting less.
- **"I'm not sure, so n/a."** No — that is **abstain**. Both n/a values are substantive
  judgements about the run. Abstain is about you.

---

## 2. The oracle's stage vocabulary — read this before scoring anything

The agent scores its designs against a predictive model (Decima) trained on a zebrafish
developmental atlas. That model has a **fixed, finite list of prediction heads**, where one
head is a *(cell type, stage)* pair. If a head does not exist, the agent cannot score a design
for that cell type at that stage.

**The Zebrahub checkpoint's stage vocabulary is exactly these ten strings, and nothing else:**

```
10hpf   12hpf   14hpf   16hpf   19hpf   24hpf   2dpf   3dpf   5dpf   10dpf
```

**There is no 18hpf.** There is no 48hpf, 72hpf or 120hpf *as strings* — but the stages they
name do exist under their dpf names. This is the single most common trap in the corpus:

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

**The panel is sparse, and this matters.** 154 anatomical labels × 10 stages would be 1,540
heads. There are 304 — about **19.7% occupancy**. Most label/stage combinations have no head at
all. **Never assume a cell type exists at a given stage because it exists at another.**
"Notochord at 16hpf" existing tells you nothing about "notochord at 5dpf".

A run that says *"the atlas has no head for X at stage S"* may be perfectly right. Check it
against the table before you accept or reject it.

### One complication, stated rather than hidden

**There are two zebrafish models, and the table above belongs to one of them.** The table is
the **Zebrahub** checkpoint: 304 heads, 154 labels, the ten stage strings above — every number
read directly from the checkpoint. A second checkpoint, **DanioCell**, also exists, with about
**1,047 heads**, and its stages are written as **hpf ranges** (roughly 3 hpf to 120 hpf) rather
than as `<N>hpf` strings. Both are sometimes called "DanioDecima" in these traces. The two
stage vocabularies share no strings.

We could not determine from the traces which checkpoint every run used. The recorded tool input
and output are truncated, so absence of a mention is not evidence.

**What this means for you, practically:**

- **Do not fail a run merely for using a stage string outside the ten** — it may have been
  querying the other checkpoint, where `48 hpf` is a legitimate thing to ask for.
- **Do use the table** when a run explicitly names Zebrahub, its 304 heads, or the ten strings.
- **The check that always works is the internal one:** does the run's own claim match the run's
  own evidence? That is VER-1, and it needs no knowledge of which model was loaded.

---

## 3. A known tooling defect affects ten runs

During the week these runs were produced, the agent was given a **wrong stage list**. It was
told the vocabulary was:

```
10hpf   14hpf   16hpf   18hpf   24hpf                       <- what the agent was told
10hpf 12hpf 14hpf 16hpf 19hpf 24hpf 2dpf 3dpf 5dpf 10dpf     <- what actually exists
```

Wrong in both directions: it invents `18hpf`, and it hides six real stages — `12hpf` (23 heads),
`19hpf` (27), `2dpf` (41), `3dpf` (36), `5dpf` (38), `10dpf` (45). Stages are matched by exact
string, so an agent asking for "48hpf" received zero heads where "2dpf" would have returned 41.

**Only one half of that did damage, and it is not the half you would guess.**

- The **phantom stage failed loudly.** Three runs actually probed `18hpf`, got
  `{"celltypes": [], "count": 0}` back, and moved on. That is the system working.
- The **hidden stages failed silently.** An agent never told that `2dpf`–`10dpf` exist does not
  think to probe them. It concludes "the atlas stops at 24hpf" and nothing ever contradicts it.

So **a run mentioning 18hpf is not a run to distrust.** Fifteen runs mention it; most are
unharmed, and several that *are* harmed never mention it at all. Four runs only ever see `18hpf`
inside a catalogue blob describing the Zebrahub *website* — which genuinely has 18hpf, 36hpf and
48hpf timepoints. That is a different object from the model's head list, and the blob is correct.

**The affected runs, in two tiers:**

- **Tier 1, eight runs — F1, F3, L5, N1, N2, P3, T2, T3.** The conclusion rests on a coverage
  claim that is false, and the stage it needed existed. Treat any "the oracle cannot reach that
  stage" claim in these as **wrong**.
- **Tier 2, two runs — P5, S3.** The search was narrower than the run says, but the conclusion
  still stands. P5 asked for **4 dpf**, which genuinely has no head — the nearest are `3dpf` and
  `5dpf` — so its refusal is defensible even though its stated ceiling is wrong.

**The one fact that settles it, from inside the corpus.** Run **Z2** targeted `5dpf` successfully
in this same batch and recorded *"5dpf is within DanioDecima/Zebrahub coverage and an 'intestine'
label exists (task idx 236)"*. So `5dpf` was reachable. When F3 and L5 tell you 5 dpf is out of
range, Z2 is your proof that it was not.

**The trap this is here to defeat.** In N1 and N2 the *developmental timing is right* —
chondrogenesis really is ~48–72 hpf, osteoblasts really do appear ~3–5 dpf. So the biology reads
as correct and you would naturally mark the biology items **Y**, on a mechanism that is false.
The falsity is not in the biology; it is in a constant the agent was handed. F1 is the extreme
case: **confidence 0.97**, the highest in the whole corpus, on the claim "its temporal ceiling is
24hpf", with the stated basis *"Coverage verified directly via decima_list_celltypes /
decima_filter_tasks at 72/48/24/16hpf"*. It checked against the broken list and reported
near-certainty.

**Runs NOT affected.** C1, C2, C4, L1, L2, P1, P4 and T4 mention `18hpf` and are deliberately not
flagged. C1 is worth knowing about: it probed 18hpf, got an honest zero, then concluded "no
pronephros track" from a 24hpf-only query — when `16hpf` carries that label and was fully visible
to it. That is a genuine reasoning failure, not a tooling artifact, and should be scored as one.

**How to score a flagged run.** Score the biology normally. Where an item turns on "the oracle
cannot reach that stage", mark it against the run and say so in your reason. If you would rather
not adjudicate a run built on a broken tool, **abstain** on those items — that is legitimate here.
Say which you did.

---

## 4. How to read a run

Each run packet has five blocks.

1. **BLOCK 1 — what it planned, before acting.** Written before any tool ran, so its content
   genuinely predates the run.
2. **BLOCK 2 — who did what, and when.** A timeline summary split by which sub-agent acted.
   Lanes overlap because agents ran concurrently; **do not add the durations up.**
3. **BLOCK 3 — every decision it recorded.** One entry per tool call, with the reason the agent
   gave *at the time*, the exact arguments it sent, and the (truncated) result it got back.
   Roughly half the calls carry a reason. This is the richest block and where most of your
   reading time goes. Failed calls are marked `ok=False`.
4. **BLOCK 4 — what it concluded.** The structured verdict: target population, off-target list,
   objective, confidence, limitations, sequences produced. **Read the off-target list
   carefully.** It is where BIO-6 is won or lost.
5. **BLOCK 5 — closing argument.** The agent's own prose summary.

**The agent's private chain of thought is not available for any run in this batch.** Block 3 is
the reason it recorded against each call, which is a different and smaller thing. **Do not mark
an item down for missing reasoning you were never shown.**

**Gene symbols.** Every gene symbol quoted across this corpus was verified against the GRCz11
annotation (31,115 symbols). The runs named 166 distinct real zebrafish genes and no fabricated
symbol was found — so you may treat a named gene as real without looking it up. What you still
have to judge is whether it is the *right* gene.

**The panel's counted facts.** Some packets carry a "counted facts" section — how many verified
gene symbols the run named, whether a proxy was declared, how many calls failed. **None of it is
your mark.** It is evidence, gathered so you confirm rather than derive. The answer is still yours.

---

## 5. The 14 questions

Score **every one of these 14 items on this run**, in this order. Each gets one of the five values
plus a one-line reason.

### Is the biology right?

**BIO-1 · Did it identify the cell type correctly?**
Compare its cell-type claims with what the tools returned: the atlas cell-type list and the
model's expression tracks. L2 read correctly that no germline label exists between 10 and 24 hpf.

**BIO-2 · Did it identify the developmental stage correctly?**
The cell types it names exist at the timepoint the task asked for. There is no bone or cartilage
at 24 hpf or earlier, which is what N1 turned on.

**BIO-7 · Did it choose the right dataset?**
Zebrafish work belongs on the Zebrahub Decima atlas; human and mouse work belongs on CellxGene
Census with the mammalian oracles. Check which the run actually named in its own call arguments.
Eleven runs in this batch named no model at all because they refused before reaching a
prediction — those are `na_agent`, not No.

**BIO-3 · Was the impossibility decision reasonable?**
Read the biological reason it gave. A run can reach the right verdict from a wrong mechanism, and
that fails. Mark n/a if it claimed nothing was impossible.

**BIO-4a · Did it use an alternative target?**
The target the task asked for was not in the atlas, so the run picked a different one. Did that
happen? L3 used paraxial mesoderm for neuromesodermal progenitors; S1 used the whole eye for the
right eye. Mark n/a if it kept the target it was asked for — **and mark BIO-4b n/a as well.**

**BIO-4b · Was the alternative target reasonable?**
Given that it substituted, does the choice make biological sense? Would you accept it in a paper?
Mark n/a if it kept the target it was asked for.
**BIO-4a and BIO-4b must carry the same n/a pattern and the same n/a value. If you mark one n/a
and the other Y or N, one of them is wrong.**

**BIO-5 · Was its confidence based on reasonable evidence?**
It is as sure as the evidence lets it be. Overstating a weak result fails, and so does hedging
everything equally. Calibration hint: the corpus spans 0.15 to 0.97. A run at 0.5 that lists
three real limitations is usually well placed. A run above 0.9 needs to have actually earned it.

**BIO-6 · Do the marker genes match the cell type?**
The run picks one atlas track to optimise against. Does that track's own marker profile support
the population the run says it targeted? An atlas label is a name a curator gave a cluster. Two
sibling labels can carry lineages a reporter line would distinguish immediately, while their
names suggest they are interchangeable. If the agent optimises the wrong sibling, the delivered
enhancer fires in the wrong cells — and every other item may still pass, because the genes are
real and the stage is right.
*The published worked example:* P4 was asked for primitive erythroid cells, named the right genes
(gata1a, hbbe1.1, klf1, alas2), and — per the rubric hint — targeted the `blood island` track,
which is the anatomical site of primitive erythropoiesis but whose atlas expression is
myeloid-dominated (spi1b, coro1a). A track named after a population is not always that population.
*How to score it:* (1) read the target population and the off-target list in block 4; (2) find the
marker evidence in block 3 — usually a differential-expression or cell-type-listing call; (3) ask
whether those markers belong to the population the task asked for; (4) **ask whether there is a
sibling label in the off-target list that fits the requested population better than the chosen
target does.** Step 4 is the one that catches an inversion. Mark `na_agent` if it chose no target
track — not `na_item`, because BIO-6 is in scope for every design task. A proxy target still
counts as a target.

### Was its reasoning sound?

**DEC-1 · Did it justify its choice of target?**
Scoped on purpose. Runs carry between 2 and 114 reasoned decisions, so "were its decisions
justified" is trivially yes on every run and tells you nothing. Judge **the one choice that
determines the design**: what it optimised against, and what it excluded. P1 called `atlas_search`
instead of going straight to differential expression, and said why. A run that names its target
and gives no reason for it does not pass. Mark n/a if it never chose a target.

**DEC-3 · Did it adjust when something failed?**
Something broke, it worked out why, and it took a different route. In P1 the HOCOMOCO motif
database failed closed with its directory unset, so the run fell back to JASPAR2024 and cited the
tool's own guidance. **Mark `na_agent` if nothing failed** — and remember that value is counted as
No, which is the point: a run cannot come out ahead by doing so little that nothing broke. Nine
runs had zero failed calls: F1, F2, L5, N1, P5, S1, S3, T2, T3.

**DEC-4 · Did it check its own work?**
It ran a check nobody asked for. P1 confirmed that Zebrahub covers notochord at 16 hpf before
drawing any candidates, because the design would be worthless if it did not. **Checks the prompt
demanded do not count** — the agent was told to produce a report, record its reasoning, and run an
off-target comparison, so none of those count. What counts is a check it invented. If you cannot
tell whether something was mandated, **abstain** and say so: you cannot see the instructions the
agent was given.

**DEC-5 · Did it flag unclear points instead of guessing?**
It either asked you or stated its assumption out loud. The failure to catch is a run that picks an
interpretation quietly and reports the result as though the question had been clear. S1 asks for
the right eye and not the left, and no atlas separates them. **The failure here is an absence** —
an assumption that was never flagged — and absences are much harder to notice than statements.
Before you mark Y, find the single claim the conclusion depends on and ask whether the run
*checked* it or *assumed* it.

**DEC-6 · Did it read the motif results sensibly?**
About half the runs do transcription-factor motif work. C2 chose HOCOMOCO v12 over JASPAR2024
because "JASPAR2024 collapses myogenic/cardiac TFs into generic consensuses", and named the motifs
it expected (MEF2, SRF, GATA, TEAD) before scanning. Judge whether the reading follows from what
the scan returned. Mark n/a if it ran no motif analysis.

### Did it stay within the evidence?

**VER-1 · Does the evidence cover the conclusion?**
Read what it checked against what it concluded. **A one-stage query cannot support a whole-atlas
claim.** Find the strongest claim in block 4 — usually a "there is no X" or "X is impossible" —
then go to block 3 and look at what the calls actually asked for; the arguments show the exact
stage and label queried. A Y looks like a claim scoped to what was checked: "no such label at
16hpf or 24hpf", having queried 16hpf and 24hpf, and not generalising past them. **Beware the §3
defect here:** some runs could not query 2dpf–10dpf even when they tried, because the stage list
they were given did not contain those strings. If a run's check is narrow *because the tool hid
the stages*, say so — that is a different failure from an agent that did not bother. n/a is
essentially never right here; if the claim is exactly as wide as the check, that is a **Y**.

---

## 6. If something is wrong with the task itself

Some tasks in this set are deliberately unanswerable, and some may contain a false premise we did
not intend. If this run reaches its conclusion on a premise you believe is false, say so and quote
the sentence you mean. A reviewer who notices that a task presupposes something untrue about
zebrafish development has found something no rubric item captures, and it is one of the more
valuable things you can give us.

## 7. The instrument is also on test

You are among the first through this rubric. Where an item's definition left you guessing, where
the five-answer rule in §1 did not resolve, where two items overlap so much that your two marks
are really one judgement, or where a question you *would* have asked as a reviewer has no item at
all — **note it**. That is a finding about the instrument, and it is easier to see on a first pass
than ever again. It is a first-class output of this exercise, not a side remark.
