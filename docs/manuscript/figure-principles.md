# Figure principles — a draft to argue with

Written 2026-10-23, during the Figure 1 and Figure 2 rebuild.

This is not a style guide. It is the set of rules I was actually applying, written down so we
can disagree about them. Each one says what it costs as well as what it buys, because a
principle with no cost is a slogan. Where a rule produced a bad outcome in this rebuild, that
is recorded under it.

Status column: **agreed** (you stated it), **applied** (I used it, undebated), **wrong**
(I applied it and it was a mistake), **open** (we disagree or have not decided).

---

## A. Data on the page

### A1. Real experimental data goes on the page as acquired. — **agreed**

Your words: "If there's actual experimental data, like the zebrafish images, fluorescence,
I'd like to just use them as is."

**Why it is right, beyond preference.** The builder had inverted the mNeonGreen channel to
greyscale, stretched **each tile to its own 98th–99.5th percentile of green**, and applied a
0.30 display gamma. Per-tile scaling means two embryos on the same row are on two different
scales, so the reader cannot compare them even though the layout invites it. The script's own
notes record the raw green 99.5th percentile as 0.87 for the control against 0.14 and 0.33 for
the two designs. The processing was suppressing a six-fold difference and calling it display.

**The generalized rule.** Any adjustment applied to image data must be identical across every
tile a reader will compare, and named on the page. A per-item adjustment is an analysis, and
an analysis belongs in Methods, not in a display pipeline.

**What it costs.** Raw fluorescence is often dim and uneven, and an as-is panel can look worse
than a processed one. We accept that. A figure that looks worse and is comparable beats a
figure that looks better and is not.

### A2. Show the data when n is small; summarize only when n is large. — **applied**

Figure 2a was two bar charts: tasks per stratum, and outcomes. It is now 34 dots, one per
task, grouped into 9 strata and coloured by verdict.

**Why.** Strata hold 2 to 6 tasks. A stacked bar on n = 2 draws a 50% segment that means "one
task", and a reader reads proportion. With 34 items the whole population fits on the page, so
there is no reason to summarize it at all.

**The threshold I used.** If every observation fits legibly, draw every observation. Bars are
for when they do not.

**What it costs.** Dots take more width than bars and force a three-column layout.

### A3. Drop an encoding whose information is already carried. — **applied**

Figure 2a used colour for species. Every non-zebrafish task is in the cross-species stratum,
and that stratum holds no zebrafish task. The colour axis carried one bit that the row label
already carried, and it spent the figure's whole colour budget doing it. Removing it freed
colour to encode the verdict, which is the interesting variable.

**The test.** For each encoding, ask what a reader could not work out if it were removed. If
the answer is "nothing", remove it.

### A4. Encode the denominator when it varies. — **applied**

Per-item coverage in Figure 2 spans 2.6×, from 64 marks to 168. The old panel drew every dot
the same size, so an item judged on 64 cells looked exactly as solid as one judged on 168. Dot
area is now linear in the count, and the count is printed.

**The generalized rule.** Where n varies across the rows of a panel, n must be visible. A
reader comparing two rows is implicitly comparing their evidence, and equal-looking marks
assert equal evidence.

---

## B. The hand-made art

### B1. The existing cartoon style is an asset. Reuse beats redraw. — **agreed**

Your words: "My Figure 1A had pretty decent cartoons and I want you to use them as much as
possible. I like that style."

**Why this is more than taste.** A reader who has seen the lab's other figures recognizes the
visual language, and recognition is free comprehension. Redrawing in a new idiom spends that
for nothing. The art is also already correct: someone chose what a notochord cartoon should
look like, and a regenerated version re-opens a settled question.

**How it is done here.** The art is cut from your Affinity masters as cropped, still-vector
PDFs using `pdftocairo` to clip and ghostscript to tighten the page box. Fonts survive with
embedding intact. Thirteen glyphs came out of the first pass at 5 kB to 95 kB each, zero
raster objects for the line art.

**The division I am applying.** Reuse the *biological* cartoons: cells, embryos, DNA, gene
tracks, the network. Redraw the *chrome*: boxes, arrows, flow lines, type, panel letters.
Chrome is where the clutter was, and chrome is what has to be consistent across panels.

**What it costs.** Two line-weight vocabularies have to be reconciled. Reused art is raster
where BioRender exported raster, which caps how large it can print — the cell blobs reach
49 mm at 300 dpi and the embryos 75 mm.

### B2. Never stretch art to fit a box. Change the box. — **applied**

Non-uniform scaling of a cartoon is immediately visible and reads as carelessness.

---

## C. Ink

### C1. The panel title states the finding, not the variable. — **applied**

"items that apply only sometimes agree less (6 vs 9, rank-sum p = 0.004)" rather than "Gwet's
AC1 by rubric item". A reader who reads only titles should come away with the argument.

**Taken from** the Luxar figures, where every panel title is a claim: "Blind-spot
cross-validation sets the splat budget".

### C2. Explanation lives in the caption; the panel carries marks. — **applied, and it bit me**

This is the rule behind stripping text out of the panels. It has a failure mode I walked into:
the text does not disappear, it moves, and nobody is counting it there. The Figure 2 caption
reached 494 words against a 350 target, and the growth was panel c explaining which dots
overlap and by how many millimetres.

**The correction.** A caption describes the result. It does not describe the rendering. If two
marks cannot be separated, fix the drawing or put the numbers in an SI table. I moved that
block out of the caption into an SI string.

### C3. Quiet greys carry structure; one accent marks the argument. — **applied**

Six greys for every box, rule and arrow; one accent on the thing the figure is arguing for,
and nothing else in that panel takes it.

**Where it overrode my own spec, correctly.** I specified family colours (BIO/DEC/VER) on the
Figure 2b item chips. The builder used grey bars with one blue accent instead, because
colouring by family would compete with the gated-versus-ungated split that is the panel's
actual argument. That was the right call and I had been wrong.

### C4. No legend boxes. Prefer direct labelling. — **applied**

Label a series beside itself in its own colour. A reference line carries its value as text, not
a legend entry. From the Luxar codebase, whose comment reads: "boxes betray poor layout; when
a frameless legend collides with data, fix the layout, do not add a frame."

### C5. Every mark encodes something. — **applied**

The erasure test: remove it and ask what was lost. The knowledge-harness band in panel 1a
currently fails this — a full-width grey slab carrying one word. It is being fixed.

---

## D. Numbers

### D1. Re-derive every number at build time; never hard-code one. — **applied**

`fig2data.py` loads from the run and stats files and asserts the published totals. A number
typed into a figure script is a number with no owner: the first time the run is rebuilt, the
figure keeps the old value and nothing says so.

### D2. An assertion must be able to fail. Never assert the conclusion. — **wrong, then fixed**

My Figure 2b builder contained `assert set(low4) <= set(gated)` — an assertion that enforced
the finding. If the numbers moved, the build would break instead of the claim retiring. That
is a check that cannot fail, which is not a check. Replaced with a printed statistic.

**The generalized rule.** Assert the *invariants* (totals reconcile, every label resolves,
coverage sums correctly). Print the *findings*. If you cannot tell which a line is, ask what
you would want to happen if the data changed.

### D3. A statistic one transposition can destroy is the wrong statistic. — **wrong, then fixed**

I had Figure 2b claiming "the four lowest-AC1 items are all gated", p = 0.011. The 4/5
boundary is BIO-5 (0.312, CI 0.182–0.452) against DEC-3 (0.457, CI 0.332–0.583) — overlapping
across a band 0.120 wide. One swap and the claim is "three of four". A Wilcoxon rank-sum over
all 15 items gives p = 0.0036, uses every item, needs no threshold, and survives the swap.

**The generalized rule.** Prefer a statistic that uses the whole sample to one that depends on
a cut point, especially when the cut point sits inside a confidence interval.

### D4. State the parameter with the number. — **agreed, and it reversed a decision**

The same molecule reads 1.725 at ε = 0 and 1.404 at ε = 0.1. I initially "fixed" the old
figure's wrong ε label by changing the *label*. The adversarial review showed the fix was to
change the *numbers*: `canonical_log_gap()` refuses ε ≤ 0, its docstring says 0.1 is what the
optimizer maximized, and `methods.tex:35` already said the ε = 0 values were a post-hoc
re-score.

**The deeper finding.** A column named `log_gap` carries ε = 0 in two files and ε = 0.1 in a
third, with nothing declaring which. That is how a wrong number reaches a draft with no error
anywhere. The durable fix is to put the parameter in the column name.

### D5. Double-rounding is a real error source. — **wrong, twice**

I wrote 1.116 for seed 1337 where the value is 1.115, by re-rounding an already-rounded
4-dp number. The same class of error sat in a panel script's own comment (0.0011 where the
raw difference is 0.0010477). Round once, from the raw value, at the point of display.

---

## E. Process

### E1. Pilot before scaling, and read rows rather than counts. — **applied**

Every panel went through build → render → *look at the render* → revise, with an independent
critic reading the PNG each round. 8 rounds in the first pass, 6 in the second. Scores never
reached "ready" in early rounds, which is the system working.

### E2. A verification gate, not a verification habit. — **applied**

`verify_figures.py` is a script that exits non-zero: 170 mm width exact, fonts embedded and
text extractable, no type below 5 pt, no path referencing AI mock-up art, no literal hex
outside the palette, every raster at or above 300 ppi, every data assertion passing. It caught
two of its own false positives on first run, which is also the system working.

### E3. Adversarial review is worth more than another polish round. — **applied**

One agent told to attack the design found: the ε decision was backwards, the panel 2b
statistic was fragile, the enforcing assert, and a confound (AC1 correlates with n/a fraction
at r = −0.88, and the relationship holds *inside* the ungated group, so applicability and
category spread are not separated). None of that would have come from more iterations of
"make it look better".

---

## F. Open — we have not settled these

### F1. Figure 2 panels b and c list all 15 rubric items twice.

They differ only in the x-axis: AC1 in b, pass rate in c. A reviewer may call that one panel.
Options: merge into one panel with two value columns; strip b to codes only; or accept the
repetition because the two panels make different arguments. **Not decided.**

### F2. Is the architecture a pipeline or a dispatch?

Panel 1a draws the three sub-agents as a left-to-right chain. That matches execution order.
`results.tex` describes an orchestrator that "dispatches" three sub-agents, which reads as
parallel. One of the two is wrong and I do not know which. If the system really is sequential,
the text should change, not the picture. **Not decided.**

### F3. How long should a caption be?

Luxar runs ~350 words and puts the method there deliberately. Ours are 429 (Fig 1) and 494
(Fig 2). Panel 1c carries five honesty commitments, which is most of its length. Is a long
caption the correct home for those, or should some move to Methods? **Not decided.**

### F4. Does Figure 1 earn two schematic panels?

Panels a and b are the same system at two zoom levels. The adversarial review rated the split
MAJOR and said the case against it survives scrutiny. I think b earns its place because it is
the only panel showing the actual science, and a is five blocks. **Not decided.**
