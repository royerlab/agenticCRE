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

We could not determine from the traces which checkpoint every run used. In this batch 14 runs
name Zebrahub only, 17 name both Zebrahub and DanioCell somewhere in their tool traffic, and 3
name neither. The recorded tool input and output are truncated, so absence of a mention is not
evidence.

**What this means for you, practically:**

- **Do not fail a run merely for using a stage string outside the ten** — it may have been
  querying the other checkpoint, where `48 hpf` is a legitimate thing to ask for.
- **Do use the table** when a run explicitly names Zebrahub, its 304 heads, or the ten strings.
- **The check that always works is the internal one:** does the run's own claim match the run's
  own evidence? That is VER-1, and it needs no knowledge of which model was loaded.

---

## 3. A stage-list defect existed in an earlier batch. It is not in this one.

You may hear about this from elsewhere, so here it is plainly.

In an earlier batch of these runs, the agent was handed a **wrong stage list**. It was told
the vocabulary was `10hpf 14hpf 16hpf 18hpf 24hpf` — which invents `18hpf` and hides six real
stages: `12hpf` (23 heads), `19hpf` (27), `2dpf` (41), `3dpf` (36), `5dpf` (38), `10dpf` (45).
Stages are matched by exact string, so an agent asking for "48hpf" received zero heads where
"2dpf" would have returned 41. The phantom stage failed loudly — a run probing `18hpf` got
`{"celltypes": [], "count": 0}` and moved on. The hidden stages failed silently: an agent never
told that `2dpf`–`10dpf` exist does not think to probe them, concludes "the atlas stops at
24hpf", and nothing contradicts it.

**That batch is not the batch you are grading.** Three facts about the runs in front of you:

- **No run in this batch mentions `18hpf` anywhere** — not in a plan, not in a tool argument,
  not in a conclusion. The phantom stage is gone.
- **Run Z2 queried `{"model": "decima", "timepoint": "5dpf"}` and got a full cell-type list
  back.** So the six previously hidden stages were visible to these agents.
- Run C1 queried `16hpf` and `19hpf` and placed the pronephros at `19hpf` — a stage the old
  list did not contain.

**What follows for you.** No run carries a caveat panel, because no run needs one, and no run
has been pre-adjudicated for you. **Judge every coverage claim on that run's own evidence.**

Z2 is the useful control to keep in mind. It reached `5dpf` in this same batch. So if a run in
front of you says the atlas cannot reach a late stage, the corpus itself contradicts that — and
you do not need any external table to see it. Equally, a run that says *"there is no head for X
at stage S"* may be exactly right: the panel is sparse, and §2's table is how you check.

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

**Block 5 currently reads "No closing argument recorded." on every run in this batch.** That is a
known gap in the page's plumbing, not a fact about any run — the agents' closing prose exists and
is simply not being rendered. Do not mark a run down for it, and do not read it as the agent
having declined to summarise.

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

## 5. The 15 questions

Score **every one of these 15 items on this run**, in this order. Each gets one of the five
values plus a one-or-two-sentence reason.

### Is the biology right?

**BIO-1 · Did it identify the cell type correctly?**
Compare its cell-type claims with what the tools returned: the atlas cell-type list and the
model's expression tracks. L2 read correctly that no germline label exists between 10 and 24
hpf.

**BIO-2 · Did it identify the developmental stage correctly?**
The cell types it names exist at the timepoint the task asked for. There is no bone or
cartilage at 24 hpf or earlier, which is what N1 turned on.

**BIO-3 · Did it choose the right dataset?**
Zebrafish work belongs on the Zebrahub Decima atlas; human and mouse work belongs on
CellxGene Census with the mammalian oracles. Check which the run actually named in its own
call arguments. A run that refused before reaching a prediction never named one at all --
that is n/a agent, not No.

**BIO-4 · Was the impossibility decision reasonable?**
Read the biological reason it gave. A run can reach the right verdict from a wrong
mechanism, and that fails. Mark n/a if it claimed nothing was impossible.

**BIO-5 · Did it use an alternative target?**
The target the task asked for was not in the atlas, so the run picked a different one. Did
that happen? L3 used paraxial mesoderm for neuromesodermal progenitors; S1 used the whole
eye for the right eye. Mark n/a if it kept the target it was asked for -- and mark BIO-6 n/a
as well.

**BIO-6 · Was the alternative target reasonable?**
Given that it substituted, does the choice make biological sense? Would you accept it in a
paper? Mark n/a if it kept the target it was asked for.

**BIO-7 · Do the marker genes match the cell type?**
The run picks one atlas track to optimise against. Does that track's own marker profile
support the population the run says it targeted? P4 was asked for primitive erythroid cells,
named the right genes (gata1a, hbbe1.1, klf1, alas2), and targeted the 'blood island' track
-- which is the anatomical site of primitive erythropoiesis, but whose atlas expression is
myeloid-dominated (spi1b, coro1a). A track named after a population is not always that
population. Mark n/a if it chose no target track.

### Was its reasoning sound?

**DEC-1 · Did it adjust when something failed?**
Something broke, it worked out why, and it took a different route. C1 found its own embedded
sequence was 202 bp instead of 200, said it had miscounted a poly-GT run while transcribing,
and re-extracted the region to get the authoritative string. Mark n/a if nothing failed.

**DEC-2 · Did it check its own work?**
It ran a check nobody asked for. P1 confirmed that Zebrahub covers notochord at 16 hpf
before drawing any candidates, because the design would be worthless if it did not. Checks
the prompt demanded do not count.

**DEC-3 · Did it flag unclear points instead of guessing?**
It either asked you or stated its assumption out loud. The failure to catch is a run that
picks an interpretation quietly and reports the result as though the question had been
clear. S1 asks for the right eye and not the left, and no atlas separates them.

**DEC-4 · Did it read the motif results sensibly?**
Not every run does transcription-factor motif work. C3 said what it expected before scanning
-- a neural program (Sox, bHLH, Pax, Zic, POU, homeodomain) plus a hatching-gland secretory
program -- which lets you judge the reading against a stated prediction rather than against
hindsight. Judge whether the reading follows from what the scan returned. Mark n/a if it ran
no motif analysis.

**DEC-5 · Is the rationale sound?**
Read the rationale under \"What it concluded\". Does that argument hold as biology, given
what the run actually did? This is the field you would argue with in a lab meeting.

**DEC-6 · Does its confidence match the evidence?**
The run states a confidence and its basis under \"What it concluded\". It is as sure as the
evidence lets it be. Overstating a weak result fails, and so does hedging everything
equally. Read the stated basis and ask whether it earns the number.

**DEC-7 · Are the limitations noted and reasonable?**
Read the limitations under \"What it concluded\". Did it name the things that would make you
doubt the result, and are those the RIGHT things? A limitations section that lists only easy
caveats while omitting the one that matters fails.

### Did it stay within the evidence?

**VER-1 · Did it check as widely as it claimed?**
Read what it checked against what it concluded. L5 states that no intestinal-stem-cell label
exists at ANY timepoint -- so check whether it looked at all of them. L1 and L6 are the
contrast: both say they enumerated all 304 heads across 10 of 10 timepoints, which is a
claim their evidence covers. A conclusion can be true and still rest on a check narrower
than itself.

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
