# Working Session: Authoring Hard CRE-Design Tasks

**Who**: Vera Janssen, Gordon, Yang-Joon (+ note-taker)
**When**: TBD — 60 min
**Goal**: Co-author ~15–20 "hard" benchmark tasks where a generic AI assistant *plausibly fails*, so we can fairly measure whether our agent's biology knowledge actually helps.

---

## Why we're meeting (2 min)

We built an AI agent that plans CRE (enhancer) design experiments — it picks the prediction model, the optimization objective, the starting sequence strategy, etc. We tested it on 15 design requests and it scored ~100%.

**That's the problem.** The 15 requests were too easy: a generic chatbot with no special biology knowledge would also get them right, because the "correct" answers are obvious defaults (zebrafish → use the zebrafish model; maximize specificity; etc.). So our test proves the agent *works*, but not that our biology knowledge *adds anything*.

We need harder questions — ones where the obvious/default answer is **wrong**, or where you can't answer without actually looking something up. That's where your biology expertise is essential, because **only a biologist knows which cases are genuinely tricky.**

---

## What we need from you (the core ask) — 40 min

Help us write design requests that fall into four "trap" categories. For each, we want **3–5 real examples** drawn from zebrafish (and a few mouse) development. We'll capture them live.

### Trap 1 — "The default objective is wrong" (~10 min)
Our agent defaults to maximizing target-vs-background *specificity* (`log_gap`). That's usually right. **Name cell types where it's the wrong call** — e.g., a cell type with one very close sibling cell type, where naively maximizing the average gap leaves that one sibling lit up. (The right move is to suppress the single closest off-target.)
> *Prompt for you*: "Which cell types have a dominant near-neighbor that a naive design would fail to exclude?"

### Trap 2 — "Conflicting or misleading markers" (~10 min)
If you ask a generic AI "what marks cell type X?", it parrots textbook markers — which are sometimes wrong, stage-dependent, or shared with other cells. **Name cell types where the obvious marker is misleading** and a careful biologist would reach for a different one.
> *Prompt for you*: "Which cell types is the literature confidently wrong (or oversimplified) about?"

### Trap 3 — "The thing doesn't exist (yet)" (~10 min)
A generic AI will confidently design for a cell type at a timepoint where it doesn't exist, or isn't captured in our atlas. **Name developmental windows or cell types where the data is genuinely absent or sparse** — the cases where the *right* answer is "that's not available, here's the closest alternative."
> *Prompt for you*: "What would someone reasonably ask for that simply doesn't exist at that stage?"

### Trap 4 — "Wrong organism / wrong model" (~10 min)
We want a few **mouse** targets (not just zebrafish) so we can test whether the agent correctly switches to the right prediction model and genome. **Name 2–3 mouse cell types** of interest (e.g., for Rosa26 knock-in constructs).
> *Prompt for you*: "Which mammalian cell types are on your radar for future constructs?"

---

## The one rule for every task (5 min)

For each task we write, we must be able to **point to objective proof of the right answer** — not opinion. Examples of acceptable proof:
- "The atlas record shows this cell type is/isn't present at this stage" (we check the data)
- "This marker gene's expression is verifiable in the expression atlas"
- "The genome coordinate is correct for this assembly"
- Eventually: a reporter-assay readout from your bench

If we can't state how we'd *verify* the answer, the task doesn't go in. (Borrowed from how Anthropic built their bioinformatics benchmark — verifying an answer must be easier than deriving it.)

---

## What happens next (3 min)

- We turn your examples into ~15–20 formal tasks with verifiable ground truth.
- We run our agent (plus a generic AI baseline) on them, 5 times each.
- The gap between "our agent" and "generic AI" on these hard tasks is the headline result for the paper.
- We'll bring the scored results back to you for a sanity check before anything is written up.

**Rater ask (later, ~1–2 hrs)**: once tasks are run, we'll ask you to spot-check a sample of the agent's reasoning for biological soundness. Task authors won't score their own tasks.

---

## Pre-read (optional, 5 min)
- The 15 original tasks: `configs/eval_targets/` (skim 2–3 to see the format)
- Why they were too easy: `docs/evaluation/first-eval-results-2026-05-20.md` (just the TL;DR)

---

*Internal mapping (for YJ, not the meeting): Trap 1 = R4 objective override; Trap 2 = R2 atlas/marker retrieval; Trap 3 = R3 coverage awareness + M5 calibration; Trap 4 = R1 oracle recognition + R5 assembly. Full design: `hard-benchmark-design-2026-05-28.md`.*
